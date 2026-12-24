# Vehicle model sources

Traffic vehicle meshes are loaded as GLB from the source publisher's pinned public asset URLs. The meshes remain hosted by the publisher; this repository stores the integration code and source register, not duplicate binary downloads.

| In-game role | Model | Source page | License |
|---|---|---|---|
| City bus | City Transit Bus | https://mint.gg/free-3d-models/city-transit-bus | CC0 1.0 |
| Intercity coach | Coach Tour Bus | https://mint.gg/free-3d-models/coach-tour-bus | CC0 1.0 |
| Sleeper coach | Luxury Sleeper Bus | https://mint.gg/free-3d-models/luxury-sleeper-bus | CC0 1.0 |
| Minibus / local bus | Passenger Minibus | https://mint.gg/free-3d-models/passenger-minibus | CC0 1.0 |
| Double-decker | Red Double-Decker Bus | https://mint.gg/free-3d-models/red-double-decker-bus | CC0 1.0 |
| Cargo truck | Red Cargo Truck | https://mint.gg/free-3d-models/red-cargo-truck | CC0 1.0 |
| Heavy tractor truck | Semi Truck Tractor | https://mint.gg/free-3d-models/semi-truck-tractor | CC0 1.0 |
| Container / long trailer truck | Container Truck | https://mint.gg/free-3d-models/container-truck | CC0 1.0 |
| Pickup | Single Cab Pickup Truck | https://mint.gg/free-3d-models/single-cab-pickup-truck | CC0 1.0 |
| Car | Realistic Modern Car | https://mint.gg/free-3d-models/realistic-modern-car | CC0 1.0 |

The source pages describe the listed models as CC0 1.0 and suitable for commercial use. Check the publisher's current source page before replacing or redistributing an asset.

## Bangladesh skins

- Bus operator palettes cover HANIF, SHYAMOLI, ENA, AKOTA, SR, EAGLE, SHAH FATEH ALI, ALHAMRA, SAKURA and LOCAL.
- Truck, pickup and car traffic receive separate Bangladesh-themed paint palettes.
- Skinning modifies light and painted regions in the source base-colour texture while preserving dark glass, tyres and much of the original surface detail. Texture-atlas layouts differ by model, so each final livery still needs visual review in the running game.

## Runtime notes

- Three.js GLTFLoader fetches and caches each model template on demand.
- A failed or blocked cross-origin request leaves the procedural traffic fallback active.
- Models are fitted to their category's target bounds and grounded from computed bounding boxes.
- Most selected source meshes are static single-mesh GLBs; they do not expose individually animated wheel nodes. Traffic wheel animation is therefore not guaranteed for these assets.
- Verify CORS, source availability, model orientation, skin texture appearance and mobile performance in the deployed browser before treating the assets as production-ready.
