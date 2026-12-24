# Bangladesh Railway Geometry — Source Evaluation

Status: **candidate-source research only; no railway geometry imported into the game**.

## Preferred authoritative source

Bangladesh Railway is the preferred authority for operational railway alignment, station locations, gauge, junctions, bridges and level crossings. A GIZ climate-data catalogue describes Bangladesh Railway as holding field-measured East Zone and West Zone GIS data, with access by request and formats including GIS shapefile. The catalogue is historical, so current availability, coverage, fees and reuse permission must be confirmed directly with Bangladesh Railway before production use.

## Public candidate layers (not approved for shipping)

1. **LGED / Bangladesh GIS Base Data — railways layer**
   - ArcGIS FeatureServer layer: `Bangladesh_GIS_Base_Data/FeatureServer/11`
   - Dataset label: `bgd_trs_railways_lged`
   - Public service metadata identifies a polyline railway layer.
   - Coordinate reference system of the parent service is Web Mercator (EPSG:3857).
   - Coverage and date need validation; licensing/reuse terms were not established during this review.
   - Do not ship until owner, license, attribution and update date are confirmed.

2. **BIWTA_Topo — Railroads layer**
   - ArcGIS FeatureServer layer: `BIWTA_Topo/FeatureServer/5`
   - Metadata describes a Bangladesh railroad polyline layer with name and length-related attributes.
   - Spatial reference is Web Mercator (EPSG:3857).
   - Data lineage, positional accuracy, completeness and license remain unverified. Treat as a comparison/reference candidate only.

3. **ICIMOD Bangladesh Basemap — Railroad layer**
   - ArcGIS MapServer layer: `Bangladesh/Basemap/MapServer/3`
   - Metadata identifies a polyline railroad layer in EPSG:4326.
   - The visible extent is partial and does not prove complete national coverage. License and update date require confirmation.

4. **Survey of Bangladesh / Global Map Bangladesh (2016)**
   - A catalogued railway line dataset exists, but its stated terms allow academic and other non-commercial use and disallow redistribution or commercial use without permission.
   - This is not approved for a commercial game without written permission.

## Production acceptance checklist

- Obtain current Bangladesh Railway or other rights-holder confirmation for commercial game use and redistribution in a downloadable game.
- Record source name, publisher, dataset version/date, CRS, license text, attribution wording and retrieval date.
- Validate network topology against current official route/station information; do not invent links between disconnected lines.
- Check station, junction, bridge and level-crossing positions independently.
- Convert to WGS84 GeoJSON, then run the repository road/rail chunk compiler only after license approval.
- Store rail geometry in streamed chunks; detailed 3D near the player and at stations/bridges/crossings, simplified LOD farther away.
- Keep the optional bus-on-track mechanic explicitly fictional and isolated from real-world driving guidance.

## Current implementation boundary

The game currently has no verified nationwide railway geometry. This document records candidate sources only. A public ArcGIS endpoint being queryable does **not** grant permission to redistribute its data in the game.
