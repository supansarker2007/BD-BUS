#!/usr/bin/env python3
"""Build compact, clipped, simplified Bangladesh road tiles from Geofabrik OSM."""
import gzip
import hashlib
import json
import math
import os
import sqlite3
import sys
import time
from pathlib import Path

import osmium

PBF = sys.argv[1] if len(sys.argv) > 1 else "bangladesh-latest.osm.pbf"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "map-data")
TILE = 0.05
SOUTH, NORTH, WEST, EAST = 20.45, 26.80, 87.90, 92.90
DP_TOLERANCE_M = 4.0
MAX_SAMPLE_M = 28.0
ROAD_CLASSES = {
    "motorway", "trunk", "primary", "secondary", "tertiary",
    "motorway_link", "trunk_link", "primary_link", "secondary_link",
    "tertiary_link", "unclassified", "residential", "living_street",
    "service", "road", "track", "construction",
}
KEEP_TAGS = (
    "bridge", "layer", "tunnel", "covered", "bridge:name",
    "highway", "barrier", "junction", "surface", "tracktype", "smoothness", "construction", "access", "motor_vehicle", "lanes", "lanes:forward", "lanes:backward", "width", "est_width", "oneway", "waterway", "natural", "water",
    "ref", "name", "name:en",
)
FOOTWAY_CLASSES = {"footway", "pedestrian", "steps"}
ELEVATED_TAGS = ("bridge", "layer", "tunnel", "covered", "bridge:name")

def is_elevated_footway(tags):
    highway = tags.get("highway")
    bridge = tags.get("bridge") not in (None, "", "no", "0", "false")
    try:
        layer = float(tags.get("layer", "0") or 0)
    except (TypeError, ValueError):
        layer = 0
    return highway in FOOTWAY_CLASSES and (bridge or layer >= 1)

def is_road_feature(tags):
    return tags.get("highway") in ROAD_CLASSES or bool(tags.get("construction")) or is_elevated_footway(tags)

def is_water_feature(tags):
    return bool(tags.get("waterway")) or tags.get("natural") == "water" or bool(tags.get("water"))

POI_AMENITIES={"fuel","restaurant","fast_food","cafe","bank","atm","pharmacy","hospital","clinic","place_of_worship","school","college","university","marketplace","bus_station","police","fire_station","post_office","cinema","taxi","parking","toilets"}
POI_TAGS=("name","name:en","brand","operator","cuisine","religion","denomination","opening_hours")
BUILDING_TAGS=("building","building:levels","height","min_height","name","amenity","shop","tourism","office","leisure","religion")
LAND_TAGS=("landuse","natural","leisure","water","name")
LANDUSE_VALUES={"forest","grass","meadow","farmland","orchard","plantation","recreation_ground","cemetery","residential","commercial","industrial","retail","farmyard"}
NATURAL_POLYGONS={"wood","scrub","grassland","wetland","sand","water"}
LEISURE_POLYGONS={"park","garden","pitch","playground","golf_course"}
def poi_type(tags):
    for key,values in (("amenity",POI_AMENITIES),("tourism",{"hotel","guest_house","motel","museum"}),("leisure",{"park","playground","stadium","swimming_pool"})):
        if tags.get(key) in values:return key+"="+tags.get(key)
    if tags.get("shop"):return "shop="+tags.get("shop")
    if tags.get("highway") in ("rest_area","services","toll_gantry"):return "highway="+tags.get("highway")
    if tags.get("barrier")=="toll_booth":return "barrier=toll_booth"
    return None
def center_of(coords):
    pts=coords[:-1] if len(coords)>3 and coords[0]==coords[-1] else coords
    return (sum(p[0] for p in pts)/max(1,len(pts)),sum(p[1] for p in pts)/max(1,len(pts)))
def area_m2(coords):
    if len(coords)<4:return 0
    lat0=sum(p[0] for p in coords)/len(coords); sx=111320*math.cos(math.radians(lat0)); sy=110574
    xy=[(p[1]*sx,p[0]*sy) for p in coords]
    return abs(sum(xy[i][0]*xy[i+1][1]-xy[i+1][0]*xy[i][1] for i in range(len(xy)-1)))*.5

DB = "osm-road-tiles.sqlite"
started = time.monotonic()

if OUT.exists():
    for p in OUT.glob("*"):
        if p.is_file():
            p.unlink()
        elif p.is_dir():
            import shutil
            shutil.rmtree(p)
OUT.mkdir(parents=True, exist_ok=True)
if os.path.exists(DB):
    os.remove(DB)
db = sqlite3.connect(DB)
db.execute("CREATE TABLE features(tile TEXT NOT NULL, payload TEXT NOT NULL)")
db.execute("CREATE INDEX tile_idx ON features(tile)")
db.execute("CREATE TABLE buildings(tile TEXT NOT NULL, sortkey INTEGER NOT NULL, payload TEXT NOT NULL)")
db.execute("CREATE INDEX building_tile_idx ON buildings(tile)")
db.execute("CREATE TABLE pois(tile TEXT,payload TEXT)")
db.execute("CREATE INDEX poi_tile_idx ON pois(tile)")
db.execute("CREATE TABLE landcover(tile TEXT,payload TEXT)")
db.execute("CREATE INDEX land_tile_idx ON landcover(tile)")
db.execute("CREATE TABLE trees(tile TEXT,payload TEXT)")
db.execute("CREATE INDEX trees_tile_idx ON trees(tile)")
db.execute("CREATE TABLE tree_rows(tile TEXT,payload TEXT)")
db.execute("CREATE INDEX rows_tile_idx ON tree_rows(tile)")
unique_ways = set()
water_way_ids = set()
fragment_count = 0
building_way_count = 0
poi_count = 0
way_centers = {}
landcover_feature_count = 0
tree_count = 0
tree_row_count = 0
footbridge_way_ids = set()
bridge_way_ids = set()
flyover_way_ids = set()
processed = 0

def tile_id(lat, lon):
    return f"{math.floor(lat / TILE)}_{math.floor(lon / TILE)}"

def simplify_dp(points, tolerance_m):
    if len(points) <= 2:
        return points
    lat0 = sum(p[0] for p in points) / len(points)
    sx = 111320.0 * math.cos(math.radians(lat0))
    sy = 110574.0
    xy = [(p[1] * sx, p[0] * sy) for p in points]
    tol2 = tolerance_m * tolerance_m
    keep = {0, len(points) - 1}
    stack = [(0, len(points) - 1)]
    while stack:
        first, last = stack.pop()
        ax, ay = xy[first]
        bx, by = xy[last]
        dx, dy = bx - ax, by - ay
        denom = dx * dx + dy * dy
        best_i, best_d2 = None, tol2
        for i in range(first + 1, last):
            px, py = xy[i]
            if denom:
                t = max(0.0, min(1.0, ((px-ax)*dx + (py-ay)*dy) / denom))
                qx, qy = ax + t*dx, ay + t*dy
            else:
                qx, qy = ax, ay
            d2 = (px-qx)**2 + (py-qy)**2
            if d2 > best_d2:
                best_i, best_d2 = i, d2
        if best_i is not None:
            keep.add(best_i)
            stack.append((first, best_i))
            stack.append((best_i, last))
    return [points[i] for i in sorted(keep)]

def resample(points, max_m):
    if len(points) < 2:
        return points
    out = [points[0]]
    for a, b in zip(points, points[1:]):
        latm = (a[0] + b[0]) * 0.5
        dx = (b[1] - a[1]) * 111320.0 * math.cos(math.radians(latm))
        dy = (b[0] - a[0]) * 110574.0
        dist = math.hypot(dx, dy)
        steps = max(1, math.ceil(dist / max_m))
        for i in range(1, steps + 1):
            t = i / steps
            out.append((a[0] + (b[0]-a[0])*t, a[1] + (b[1]-a[1])*t))
    return out

def split_way_into_tiles(coords):
    """Clip every source segment at 0.05-degree grid/bounds; return tile fragments."""
    fragments = {}
    current_tile = None
    current = []

    def flush():
        nonlocal current_tile, current
        if current_tile is not None and len(current) >= 2:
            bucket = fragments.setdefault(current_tile, [])
            bucket.append(current)
        current_tile, current = None, []

    for a, b in zip(coords, coords[1:]):
        lat1, lon1 = a
        lat2, lon2 = b
        ts = [0.0, 1.0]
        if lat2 != lat1:
            lo, hi = sorted((lat1, lat2))
            k0 = math.floor(lo / TILE) + 1
            k1 = math.floor(hi / TILE)
            for k in range(k0, k1 + 1):
                t = (k*TILE - lat1) / (lat2-lat1)
                if 0 < t < 1: ts.append(t)
            for bound in (SOUTH, NORTH):
                t = (bound-lat1)/(lat2-lat1)
                if 0 < t < 1: ts.append(t)
        if lon2 != lon1:
            lo, hi = sorted((lon1, lon2))
            k0 = math.floor(lo / TILE) + 1
            k1 = math.floor(hi / TILE)
            for k in range(k0, k1 + 1):
                t = (k*TILE - lon1) / (lon2-lon1)
                if 0 < t < 1: ts.append(t)
            for bound in (WEST, EAST):
                t = (bound-lon1)/(lon2-lon1)
                if 0 < t < 1: ts.append(t)
        ts = sorted(set(ts))
        for t0, t1 in zip(ts, ts[1:]):
            mid = (t0+t1)*0.5
            mlat = lat1 + (lat2-lat1)*mid
            mlon = lon1 + (lon2-lon1)*mid
            if not (SOUTH <= mlat <= NORTH and WEST <= mlon <= EAST):
                flush()
                continue
            key = tile_id(mlat, mlon)
            p0 = (lat1+(lat2-lat1)*t0, lon1+(lon2-lon1)*t0)
            p1 = (lat1+(lat2-lat1)*t1, lon1+(lon2-lon1)*t1)
            if current_tile != key:
                flush()
                current_tile, current = key, [p0, p1]
            else:
                if abs(current[-1][0]-p0[0]) > 1e-9 or abs(current[-1][1]-p0[1]) > 1e-9:
                    flush()
                    current_tile, current = key, [p0, p1]
                else:
                    current.append(p1)
    flush()
    return fragments

def store_fragment(tile, way_id, part, tags, points):
    points = simplify_dp(points, DP_TOLERANCE_M)
    points = resample(points, MAX_SAMPLE_M)
    if len(points) < 2:
        return 0
    geom = [[round(lat, 6), round(lon, 6)] for lat, lon in points]
    feature = {
        "id": f"{way_id}:{part}",
        "tags": tags,
        "geometry": [{"lat": p[0], "lon": p[1]} for p in geom],
    }
    payload = json.dumps(feature, separators=(",", ":"), ensure_ascii=False)
    db.execute("INSERT INTO features(tile,payload) VALUES (?,?)", (tile, payload))
    return 1

class Handler(osmium.SimpleHandler):
    def relation(self,relation):
        global poi_count
        ptype=poi_type(relation.tags)
        if not ptype:return
        centers=[way_centers[m.ref] for m in relation.members if m.type=="w" and m.ref in way_centers]
        if not centers:return
        lat=sum(p[0] for p in centers)/len(centers);lon=sum(p[1] for p in centers)/len(centers)
        if not(SOUTH<=lat<=NORTH and WEST<=lon<=EAST):return
        t={"type":ptype};t.update({k:relation.tags[k] for k in POI_TAGS if relation.tags.get(k)})
        db.execute("INSERT INTO pois VALUES (?,?)",(tile_id(lat,lon),json.dumps({"lat":round(lat,6),"lon":round(lon,6),"t":t,"way":True},separators=(",",":"),ensure_ascii=False)));poi_count+=1
    def node(self,node):
        global poi_count,tree_count
        if not node.location.valid():return
        lat,lon=node.location.lat,node.location.lon
        if not(SOUTH<=lat<=NORTH and WEST<=lon<=EAST):return
        barrier_type=node.tags.get("barrier")
        is_road_barrier=barrier_type in {"gate","bollard","cycle_barrier","block","chain","cattle_grid","height_restrictor","jersey_barrier","yes"} or node.tags.get("highway")=="toll_gate" or node.tags.get("junction")=="checkpoint"
        if is_road_barrier:
            barrier_tags={k:node.tags[k] for k in ("barrier","highway","junction","access","locked","maxheight","maxwidth","operator","name") if node.tags.get(k)}
            payload=json.dumps({"id":f"barrier-node:{node.id}","tags":barrier_tags,"geometry":[{"lat":round(lat,6),"lon":round(lon,6)}]},separators=(",",":"),ensure_ascii=False)
            db.execute("INSERT INTO features(tile,payload) VALUES (?,?)",(tile_id(lat,lon),payload))
        ptype=poi_type(node.tags)
        if ptype:
            t={"type":ptype};t.update({k:node.tags[k] for k in POI_TAGS if node.tags.get(k)})
            db.execute("INSERT INTO pois VALUES (?,?)",(tile_id(lat,lon),json.dumps({"lat":round(lat,6),"lon":round(lon,6),"t":t,"node":True},separators=(",",":"),ensure_ascii=False)));poi_count+=1
        if node.tags.get("natural")=="tree":
            t={k:node.tags[k] for k in ("leaf_type","height") if node.tags.get(k)}
            db.execute("INSERT INTO trees VALUES (?,?)",(tile_id(lat,lon),json.dumps({"lat":round(lat,6),"lon":round(lon,6),"t":t},separators=(",",":"))));tree_count+=1
    def way(self, way):
        global processed, fragment_count
        highway = way.tags.get("highway")
        is_building=bool(way.tags.get("building")) and way.is_closed()
        ptype=poi_type(way.tags)
        if ptype and way.is_closed():
            way_centers[way.id]=center_of([(n.location.lat,n.location.lon) for n in way.nodes if n.location.valid()])
        is_land=way.is_closed() and (way.tags.get("landuse") in LANDUSE_VALUES or way.tags.get("natural") in NATURAL_POLYGONS or way.tags.get("leisure") in LEISURE_POLYGONS or way.tags.get("water") in ("pond","lake","riverbank"))
        is_tree_row=way.tags.get("natural")=="tree_row"
        if not is_road_feature(way.tags) and not is_water_feature(way.tags) and not is_building and not ptype and not is_land and not is_tree_row:
            return
        try:
            coords = [(n.location.lat, n.location.lon) for n in way.nodes if n.location.valid()]
        except Exception:
            return
        if len(coords) < (4 if is_building else 2):
            return
        if is_building:
            global building_way_count
            center_lat,center_lon=center_of(coords)
            if SOUTH<=center_lat<=NORTH and WEST<=center_lon<=EAST and area_m2(coords)>=6:
                btags={k:way.tags[k] for k in BUILDING_TAGS if way.tags.get(k)}
                bpoints=simplify_dp(coords,1.5)
                if len(bpoints)>=4:
                    payload=json.dumps({"t":btags,"g":[round(v,6) for p in bpoints for v in p]},separators=(",",":"),ensure_ascii=False)
                    sortkey=int(hashlib.sha1(str(way.id).encode()).hexdigest()[:8],16)
                    db.execute("INSERT INTO buildings(tile,sortkey,payload) VALUES (?,?,?)",(tile_id(center_lat,center_lon),sortkey,payload));building_way_count+=1
        if ptype:
            global poi_count
            lat,lon=center_of(coords);t={"type":ptype};t.update({k:way.tags[k] for k in POI_TAGS if way.tags.get(k)})
            db.execute("INSERT INTO pois VALUES (?,?)",(tile_id(lat,lon),json.dumps({"lat":round(lat,6),"lon":round(lon,6),"t":t,"way":True},separators=(",",":"),ensure_ascii=False)));poi_count+=1
        if is_land:
            global landcover_feature_count
            lat,lon=center_of(coords);poly=simplify_dp(coords,3.0);t={k:way.tags[k] for k in LAND_TAGS if way.tags.get(k)}
            if len(poly)>=4:
                db.execute("INSERT INTO landcover VALUES (?,?)",(tile_id(lat,lon),json.dumps({"t":t,"g":[round(v,6) for p in poly for v in p],"poly":True},separators=(",",":"),ensure_ascii=False)));landcover_feature_count+=1
        if is_tree_row:
            global tree_row_count
            lat,lon=center_of(coords);line=simplify_dp(coords,3.0)
            db.execute("INSERT INTO tree_rows VALUES (?,?)",(tile_id(lat,lon),json.dumps([round(v,6) for p in line for v in p],separators=(",",":"))));tree_row_count+=1
        is_water = is_water_feature(way.tags)
        if not is_road_feature(way.tags) and not is_water:
            return
        if not any(SOUTH <= lat <= NORTH and WEST <= lon <= EAST for lat, lon in coords):
            return
        tags = {k: way.tags[k] for k in KEEP_TAGS if way.tags.get(k) is not None and way.tags.get(k) != ""}
        if is_water:
            water_way_ids.add(way.id)
        is_footbridge = is_elevated_footway(way.tags)
        if is_footbridge:
            footbridge_way_ids.add(way.id)
        if not is_footbridge and way.tags.get("bridge") not in (None, "", "no", "0", "false"):
            bridge_way_ids.add(way.id)
        try:
            elevated_layer = float(way.tags.get("layer", "0") or 0) >= 1
        except (TypeError, ValueError):
            elevated_layer = False
        if not is_footbridge and (way.tags.get("bridge") in ("viaduct", "flyover") or elevated_layer):
            flyover_way_ids.add(way.id)
        parts = split_way_into_tiles(coords)
        if not parts:
            return
        if not is_water:
            unique_ways.add(way.id)
        part_no = 0
        for tile, pieces in parts.items():
            for piece in pieces:
                fragment_count += store_fragment(tile, way.id, part_no, tags, piece)
                part_no += 1
        processed += 1
        if processed % 25000 == 0:
            db.commit()
            print(f"Scanned {processed:,} road ways · retained {len(unique_ways):,} · fragments {fragment_count:,}", flush=True)

print("Reading Geofabrik Bangladesh PBF; roads only…", flush=True)
Handler().apply_file(PBF, locations=True)
db.commit()
tiles = [r[0] for r in db.execute("SELECT DISTINCT tile FROM features ORDER BY tile")]
print(f"Writing {len(tiles):,} clipped road tiles and separate building tiles…", flush=True)
(OUT / "buildings").mkdir(parents=True, exist_ok=True)
compressed_total = 0
plain_total = 0
for idx, tile in enumerate(tiles, 1):
    rows = [r[0] for r in db.execute("SELECT payload FROM features WHERE tile=? ORDER BY rowid", (tile,))]
    raw = ("[" + ",".join(rows) + "]").encode("utf-8")
    packed = gzip.compress(raw, compresslevel=9, mtime=0)
    (OUT / f"{tile}.json.gz").write_bytes(packed)
    compressed_total += len(packed)
    plain_total += len(raw)
    if idx % 300 == 0 or idx == len(tiles):
        print(f"Compressed {idx:,}/{len(tiles):,} tiles · {compressed_total/1024/1024:.1f} MiB gzip", flush=True)

building_tiles=[r[0] for r in db.execute("SELECT DISTINCT tile FROM buildings ORDER BY tile")]
for folder in ("buildings","poi","landcover","trees","tree-rows"):(OUT/folder).mkdir(parents=True,exist_ok=True)
building_file_count=building_feature_count=building_compressed_total=0;building_parts={}
for idx,tile in enumerate(building_tiles,1):
    rows=[r[0] for r in db.execute("SELECT payload FROM buildings WHERE tile=? ORDER BY sortkey",(tile,))]
    parts=[rows[i:i+1000] for i in range(0,len(rows),1000)];building_parts[tile]=len(parts)
    for part_no,part in enumerate(parts):
        raw=("["+",".join(part)+"]").encode();packed=gzip.compress(raw,compresslevel=9,mtime=0)
        suffix=f"_part{part_no}" if len(parts)>1 else ""
        (OUT/"buildings"/f"{tile}{suffix}.json.gz").write_bytes(packed);building_file_count+=1;building_feature_count+=len(part);building_compressed_total+=len(packed)
def write_layer(table,folder):
    count=total=0;tiles=db.execute(f"SELECT DISTINCT tile FROM {table} ORDER BY tile").fetchall()
    for (tile,) in tiles:
        rows=[r[0] for r in db.execute(f"SELECT payload FROM {table} WHERE tile=?",(tile,))]
        raw=("["+",".join(rows)+"]").encode();packed=gzip.compress(raw,compresslevel=8,mtime=0)
        (OUT/folder/f"{tile}.json.gz").write_bytes(packed);count+=len(rows);total+=len(packed)
    return len(tiles),count,total
poi_tile_count=poi_bytes=0
poi_tiles=db.execute("SELECT DISTINCT tile FROM pois ORDER BY tile").fetchall()
for (tile,) in poi_tiles:
    records=[json.loads(r[0]) for r in db.execute("SELECT payload FROM pois WHERE tile=?",(tile,))]
    ways=[p for p in records if p.get("way")]; kept=[]
    for p in records:
        if p.get("node"):
            pt=p["t"]; duplicate=False
            for w in ways:
                wt=w["t"]
                if pt.get("type")==wt.get("type") and pt.get("name","")==wt.get("name",""):
                    dx=(p["lon"]-w["lon"])*111320*math.cos(math.radians(p["lat"]));dy=(p["lat"]-w["lat"])*110574
                    if dx*dx+dy*dy<64:duplicate=True;break
            if duplicate:continue
        p.pop("node",None);p.pop("way",None);kept.append(p)
    raw=json.dumps(kept,separators=(",",":"),ensure_ascii=False).encode();packed=gzip.compress(raw,compresslevel=8,mtime=0)
    (OUT/"poi"/f"{tile}.json.gz").write_bytes(packed);poi_count+=len(kept);poi_bytes+=len(packed)
    poi_tile_count+=1
landcover_tiles=set(r[0] for r in db.execute("SELECT DISTINCT tile FROM landcover"))
landcover_tiles.update(r[0] for r in db.execute("SELECT DISTINCT tile FROM trees"))
landcover_tiles.update(r[0] for r in db.execute("SELECT DISTINCT tile FROM tree_rows"))
landcover_feature_count=tree_count=tree_row_count=landcover_bytes=0
for tile in sorted(landcover_tiles):
    polys=[json.loads(r[0]) for r in db.execute("SELECT payload FROM landcover WHERE tile=?",(tile,))]
    trees_here=[json.loads(r[0]) for r in db.execute("SELECT payload FROM trees WHERE tile=?",(tile,))]
    rows_here=[json.loads(r[0]) for r in db.execute("SELECT payload FROM tree_rows WHERE tile=?",(tile,))]
    raw=json.dumps({"p":polys,"tr":rows_here,"t":trees_here},separators=(",",":"),ensure_ascii=False).encode()
    packed=gzip.compress(raw,compresslevel=8,mtime=0);(OUT/"landcover"/f"{tile}.json.gz").write_bytes(packed)
    landcover_feature_count+=len(polys);tree_count+=len(trees_here);tree_row_count+=len(rows_here);landcover_bytes+=len(packed)
landcover_tile_count=len(landcover_tiles)
tree_bytes=0
tree_row_bytes=0


city_centers = {
    "Dhaka": (23.8103, 90.4125),
    "Chattogram": (22.3569, 91.7832),
    "Sylhet": (24.8949, 91.8687),
    "Khulna": (22.8456, 89.5403),
    "Rajshahi": (24.3745, 88.6042),
    "Rangpur": (25.7439, 89.2752),
}
city_checks = {}
for city, (lat, lon) in city_centers.items():
    key = tile_id(lat, lon)
    rows = [r[0] for r in db.execute("SELECT payload FROM features WHERE tile=?", (key,))]
    segment_count = 0
    footbridge_segment_count = 0
    for payload in rows:
        try:
            feature = json.loads(payload)
            feature_tags = feature.get("tags", {})
            highway = feature_tags.get("highway")
            is_footbridge = is_elevated_footway(feature_tags)
            if highway not in ROAD_CLASSES and not is_footbridge:
                continue
            geom = feature["geometry"]
            for a, b in zip(geom, geom[1:]):
                dx = (b["lon"]-a["lon"]) * 102000.0 * math.cos(math.radians(23.8103))
                dz = (b["lat"]-a["lat"]) * 111000.0
                if math.hypot(dx, dz) >= 0.5:
                    if is_footbridge:
                        footbridge_segment_count += 1
                    else:
                        segment_count += 1
        except (ValueError, KeyError, TypeError):
            pass
    city_checks[city] = {"tile": key, "roadFragments": len(rows), "roadSegments": segment_count, "footbridgeSegments": footbridge_segment_count}

elapsed = time.monotonic() - started
manifest = {
    "source": "© OpenStreetMap contributors",
    "license": "ODbL 1.0",
    "tileDegrees": TILE,
    "tileCount": len(tiles),
    "roadWayCount": len(unique_ways - footbridge_way_ids),
    "bridgeWayCount": len(bridge_way_ids),
    "footbridgeWayCount": len(footbridge_way_ids),
    "waterWayCount": len(water_way_ids),
    "flyoverWayCount": len(flyover_way_ids),
    "roadFragmentCount": fragment_count,
    "plainTileBytes": plain_total,
    "compressedTileBytes": compressed_total,
    "compressedRoadBytes": compressed_total,
    "buildingTileCount": len(building_tiles),
    "buildingPartFileCount": building_file_count,
    "buildingParts": building_parts,
    "buildingFeatureCount": building_feature_count,
    "buildingWayCount": building_way_count,
    "poiTileCount": poi_tile_count, "poiCount": poi_count,
    "landcoverTileCount": landcover_tile_count, "landcoverFeatureCount": landcover_feature_count,
    "treeCount": tree_count, "treeRowCount": tree_row_count,
    "compressedBuildingBytes": building_compressed_total,
    "poiCompressedBytes": poi_bytes,
    "landcoverCompressedBytes": landcover_bytes,
    "mapDataSizeBytes": compressed_total + building_compressed_total + poi_bytes + landcover_bytes + tree_bytes + tree_row_bytes,
    "defaultView": {"tile": tile_id(23.8103, 90.4125), "roadSegments": city_checks["Dhaka"]["roadSegments"]},
    "dpToleranceMeters": DP_TOLERANCE_M,
    "maxSampleMeters": MAX_SAMPLE_M,
    "roadClasses": sorted(ROAD_CLASSES),
    "elevatedFootwayClasses": sorted(FOOTWAY_CLASSES),
    "cityChecks": city_checks,
    "generatedBy": "BD BUS clipped road tile builder",
    "buildSeconds": round(elapsed, 2),
}
(OUT / "manifest.json").write_text(json.dumps(manifest, separators=(",", ":")) + "\n", encoding="utf-8")
db.close()
os.remove(DB)
print("BUILD SUMMARY " + json.dumps(manifest), flush=True)
total_compressed = compressed_total + building_compressed_total + poi_bytes + landcover_bytes + tree_bytes + tree_row_bytes
if total_compressed > 800 * 1024 * 1024:
    raise SystemExit(f"Compressed map-data exceeds 800 MiB: {total_compressed} bytes")
