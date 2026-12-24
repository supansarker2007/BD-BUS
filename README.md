# BD BUS
A mobile-first browser prototype for a Bangladesh bus driving simulator.

## Run
Open `index.html` in a modern browser with an internet connection. Three.js is loaded from jsDelivr.

## Current prototype
- Third-person coach bus placeholder
- Touch steering, accelerator and brake
- Keyboard controls
- Speed, gear and distance HUD
- Procedural road and mixed city traffic prototype
- Hybrid scenery prototype: nearby objects in 3D, distant tree lines and village silhouettes as 2D billboards
- Road-condition prototype: test potholes, repair patches, speed breakers, cones and temporary barriers
- Speed-aware map chunk preloading: increases look-ahead with bus speed and limits retained chunks
- Bangladesh railway network manifest and GIS chunk specification; track geometry remains pending verified licensed data
- Evidence-led road-condition profiles for Baipail and Gazipur are placeholders pending current segment-specific references
- First demo route label: Dhaka → Chattogram (N1)

## Important
This is an early gameplay prototype, not a geographically accurate N1 map. Road geometry, vehicle model, physics, traffic, weather, sounds, and real Bangladesh locations are planned for later stages.

## Deployment
Designed as a static website. It can be deployed from this repository using Render Static Sites.

## Map data pipeline
- `tools/compile-road-geojson.mjs` converts a licensed WGS84 GeoJSON road extract into compressed, approximately 3 km chunks.
- Example: `node tools/compile-road-geojson.mjs input.geojson public/map/n1 N1`
- The compiler preserves source features independently and does not invent road connections, lane counts or medians.
- Generated chunks remain marked as awaiting geographic validation; successful import does not mean the route is playable.
- See `docs/N1-GEOMETRY-IMPORT.md` for source, licensing, validation and attribution requirements.
