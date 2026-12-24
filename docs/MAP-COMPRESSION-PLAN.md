# BD BUS — Compact Bangladesh Map & Asset Plan

Status: architecture plan; not a claim that the full map is already built or compressed.

## Main objective
Fit the largest practical, geographically accurate Bangladesh road network into a small download and low runtime memory footprint. Preserve road layout accuracy; never reduce size by inventing straight roads, flattening real junctions, or forcing a fixed lane count.

## 1. Separate source data from runtime data
- Keep source/attribution records and high-resolution GIS inputs outside the shipped game bundle.
- Build a reproducible map compiler that converts licensed road-network sources into compact runtime chunks.
- Store source name, licence, attribution, version/date, and geometry validation status in a manifest.
- Do not derive or trace game geometry from Google Maps imagery. Google Maps Street View/Aerial may be used only within its permitted viewing terms; shipped geometry must come from appropriately licensed GIS/road data and independent verification.

## 2. Compact road representation
- Split roads into geographically ordered chunks (initial target: 2–5 km, adjusted at bridges, interchanges, junctions, and major road-type changes).
- Encode each chunk with a local origin and quantized delta coordinates rather than repeating full floating-point latitude/longitude values.
- Use integer centimetre/decimetre coordinates where source accuracy supports it; do not imply greater precision than the source.
- Store shared cross-section profiles once. Each road segment references a profile instead of repeating lane widths, shoulder widths, marking styles, and median dimensions.
- Store lane count, carriageway separation, physical median, painted centreline, roadside barriers, and U-turn openings as separate attributes.
- Use a road graph with stable node/edge IDs so junctions and alternate paths are connected correctly.
- Keep bridge, toll plaza, flyover, interchange, service road, and junction geometry as explicit special structures.
- Use compact integer enums and bit flags for repeated properties; use delta/varint encoding where useful.
- Apply Brotli or gzip transport compression and benchmark actual decoded size and CPU cost on target Android devices.

## 3. Stream the map instead of loading all Bangladesh
- Divide the country into spatial tiles/chunks with a small manifest and bounding boxes.
- Load the current chunk plus a short look-ahead/look-behind window around the bus.
- Unload distant road geometry and scenery; retain only small route graph metadata needed for navigation.
- Cache a limited number of recently used chunks on device. Never require the full country map in RAM.
- Keep multiplayer backend data limited to account ID, earnings, and progression; do not upload world geometry, replays, or large assets.

## 4. Hybrid rendering for low file size
- 3D: drivable road surface, markings, real medians where present, U-turns, shoulders, bridges, toll plazas, nearby roadside assets, and nearby landmarks.
- 2D/impostors: distant tree lines, fields, village silhouettes, far buildings, and hills.
- Generate repeated low-detail vegetation and minor roadside props deterministically from compact seeds and rules, constrained by observed local character.
- Use level-of-detail meshes and instancing; avoid thousands of unique repeated meshes.
- Use occlusion/frustum culling and adaptive view distance.
- Do not bake large Google imagery or satellite textures into the map.

## 5. Asset compression
- Static meshes: glTF/GLB with mesh quantization and meshopt compression; evaluate Draco only where it gives a better size/performance trade-off.
- Textures: KTX2/Basis Universal, mipmaps, sensible texture atlases, and resolution tiers.
- Audio: compressed streaming formats such as Opus where browser/device support is suitable.
- Reuse materials and meshes across bus/traffic/roadside props. Keep bus hero models higher quality than distant traffic.
- Avoid shipping unused source files, duplicate textures, development maps, and unreferenced assets.

## 6. Quality gates
- Measure total initial download, per-chunk download, decoded memory, GPU memory, CPU decode time, and frame time.
- Test on the minimum target Android device as well as stronger devices.
- Verify geometry against independent sources and dated ground-level references.
- Never infer lane count directly from carriageway width. Never add a physical median just because a road has a centre marking.
- Record uncertainty explicitly. Unverified segments remain marked pending rather than being presented as accurate.
- Keep visual fidelity and road correctness ahead of an arbitrary tiny-size target.

## 7. First implementation sequence
1. Complete the N1 route geometry source audit and licence/attribution record.
2. Build a small map compiler prototype for one verified N1 segment.
3. Compare raw GIS, compact binary, Brotli, and gzip sizes and decode times.
4. Load/unload that segment as streamed chunks in the Three.js prototype.
5. Add cross-section profiles and evidence-backed road attributes.
6. Expand to the rest of N1, then the national road network.

## Acceptance rule
A smaller file is only a win if road geometry, junction connectivity, lane layout, median placement, U-turn positions, and mobile performance remain correct.
