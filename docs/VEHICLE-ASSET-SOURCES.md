# Vehicle model sources

The traffic scene loads these original CC0 3D assets as GLB files from their published, pinned URLs. They are not redistributed in this repository.

| In-game role | Asset | Source | License |
|---|---|---|---|
| City/local bus | Low-Floor City Bus (LOD0) | https://tevy.dev/models/city-bus | CC0 1.0 |
| Intercity coach | Coach Tour Bus | https://mint.gg/free-3d-models/coach-tour-bus | CC0 1.0 |
| Heavy truck / trailer traffic | Semi Truck and Trailer (LOD1) | https://tevy.dev/models/semi-truck | CC0 1.0 |

## Runtime notes

- Three.js GLTFLoader loads the GLB assets on demand and caches each model template.
- A failed or blocked cross-origin request leaves the procedural traffic fallback active.
- Models are fitted to the target vehicle dimensions and grounded using their computed bounding boxes.
- Named wheel nodes are collected for runtime wheel rotation when the source model exposes wheel nodes.
- Verify CORS headers, source availability, model facing direction and wheel pivots in the deployed browser before treating the models as production-ready.

CC0 source pages and license information should be rechecked before any future replacement or republishing of the asset files.
