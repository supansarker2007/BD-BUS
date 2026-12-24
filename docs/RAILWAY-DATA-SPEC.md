# Bangladesh railway network data specification

## Purpose
Build the full Bangladesh railway network as streamed infrastructure without loading the whole country into memory.

## Required source evidence
- Bangladesh Railway route, station, junction, bridge and level-crossing records.
- Properly licensed GIS centerlines with explicit attribution.
- Validation of topology and track attributes against authoritative railway records.

## Chunk format
- Geographic chunk bounds and a stable chunk ID.
- Ordered track centerlines; do not connect stations with straight lines.
- Track attributes: route ID, gauge, track count, electrification status where verified, and source reference.
- Point features: stations, junctions and level crossings.
- Structure features: rail bridges and tunnels where verified.
- Source license, attribution, source date and validation status.

## Runtime rules
- Load chunks around the player and a short travel-direction look-ahead.
- Render nearby tracks and important railway structures in 3D.
- Use lightweight LOD for distant corridors.
- Unload chunks outside the active window.
- Keep the full-country network out of RAM and GPU memory.

## Optional gameplay
A separate, opt-in fictional game mode may allow the player's bus to travel along railway tracks. It must be clearly identified as a game mechanic only.

## Release gate
No track geometry is playable until its source license, route continuity, topology and position have been checked. The current manifest is intentionally empty; it does not claim that Bangladesh's railway network has already been imported.
