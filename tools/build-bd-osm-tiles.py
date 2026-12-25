#!/usr/bin/env python3
"""Build small static OSM tiles for BD BUS from a Geofabrik Bangladesh PBF.
Requires: pip install osmium. Output is generated at build time, not committed.
"""
import json, math, os, sqlite3, sys
from pathlib import Path
import osmium

PBF = sys.argv[1] if len(sys.argv) > 1 else "bangladesh-latest.osm.pbf"
OUT = Path(sys.argv[2] if len(sys.argv) > 2 else "map-data")
TILE = 0.05
ROAD_CLASSES = {"motorway","trunk","primary","secondary","tertiary","unclassified","residential","living_street","service","road","motorway_link","trunk_link","primary_link","secondary_link","tertiary_link","track"}
DB = "osm-tiles.sqlite"
if os.path.exists(DB): os.remove(DB)
db = sqlite3.connect(DB)
db.execute("CREATE TABLE features (tile TEXT, payload TEXT)")
db.execute("CREATE INDEX tile_idx ON features(tile)")
count = 0

def tile_id(lat, lon): return f"{math.floor(lat/TILE)}_{math.floor(lon/TILE)}"
def touched_tiles(coords):
    seen = set()
    for a,b in zip(coords, coords[1:]):
        dist = math.hypot((b[0]-a[0])*111000, (b[1]-a[1])*100000)
        steps = max(1, math.ceil(dist/1200))
        for j in range(steps+1):
            t=j/steps
            seen.add(tile_id(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t))
    if len(coords)==1: seen.add(tile_id(*coords[0]))
    return seen

class Handler(osmium.SimpleHandler):
    def way(self, w):
        global count
        tags = dict(w.tags)
        highway = tags.get("highway")
        waterway = tags.get("waterway")
        building = tags.get("building")
        if not ((highway in ROAD_CLASSES) or (waterway in {"river","canal","stream"}) or building):
            return
        try:
            coords = [(n.location.lat, n.location.lon) for n in w.nodes if n.location.valid()]
        except Exception:
            return
        if len(coords) < 2: return
        # Keep only the supported Bangladesh bounding box.
        if not any(20.45 <= lat <= 26.8 and 87.9 <= lon <= 92.9 for lat,lon in coords): return
        if building:
            mid = coords[len(coords)//2]
            tiles = {tile_id(*mid)}
        else:
            tiles = touched_tiles(coords)
        feature = {"type":"way","id":w.id,"tags":tags,"geometry":[{"lat":lat,"lon":lon} for lat,lon in coords]}
        payload = json.dumps(feature, separators=(",",":"))
        db.executemany("INSERT INTO features(tile,payload) VALUES (?,?)", [(t,payload) for t in tiles])
        count += 1
        if count % 50000 == 0:
            db.commit()
            print(f"Processed {count} OSM ways", flush=True)

print("Reading Geofabrik Bangladesh extract…", flush=True)
Handler().apply_file(PBF, locations=True)
db.commit()
OUT.mkdir(parents=True, exist_ok=True)
tiles = [r[0] for r in db.execute("SELECT DISTINCT tile FROM features")]
print(f"Writing {len(tiles)} static map tiles from {count} ways…", flush=True)
for idx, tile in enumerate(tiles, 1):
    rows = [r[0] for r in db.execute("SELECT payload FROM features WHERE tile=?", (tile,))]
    (OUT / f"{tile}.json").write_text("[" + ",".join(rows) + "]", encoding="utf-8")
    if idx % 250 == 0: print(f"Wrote {idx}/{len(tiles)} tiles", flush=True)
manifest = {"source":"© OpenStreetMap contributors","license":"ODbL 1.0","tileDegrees":TILE,"tileCount":len(tiles),"wayCount":count,"generatedBy":"BD BUS OSM tile builder"}
(OUT / "manifest.json").write_text(json.dumps(manifest, indent=2)+"\n", encoding="utf-8")
db.close()
os.remove(DB)
print(json.dumps(manifest), flush=True)
