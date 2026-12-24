# N1 road geometry import workflow

## Candidate source records

1. **RHD GIS Portal** — official road-centerline source. A government map document identifies GPS road-centerline surveys from 2015–16 and 2019–20 and cites RHD field information. Portal: https://gis.rhd.gov.bd/portal/apps/webappviewer/index.html?id=e7e196a285bf4d789bb9d7dcbca7b0c1. A separately indexed ArcGIS layer candidate is `https://gis.rhd.gov.bd/server/rest/services/Hosted/RHD_Road_Single_Line/FeatureServer/0`; its live query/download access and redistribution terms still need direct confirmation.
2. **BBS ECDS road network** — the BBS road-network geometry is described as available under the BBS Data Release Policy 2026 with attribution. The published map data notes ODC Open Database License v1.0. Confirm the exact source package and its current terms before redistribution.
3. **RHD Online Road Network** — use official route identity, chainage, road width and reference points to validate imported geometry; these tables alone are not a substitute for centerline coordinates.

## Import sequence

1. Obtain a downloadable GIS/GeoJSON extract and retain its original source, download date, license, attribution and checksum.
2. Confirm the source coordinate reference system and the feature attributes used for N1.
3. Run:
   ```sh
   node tools/compile-road-geojson.mjs input.geojson public/map/n1 N1
   ```
4. Inspect the resulting chunks against the official RHD chainages and independent dated visual references.
5. Validate endpoint continuity, duplicate segments, missing gaps, route branches, bridge approaches and alignment before marking any chunk playable.
6. Only then connect the manifest to the runtime streaming loader.

## Compiler behavior

- Accepts GeoJSON LineString and MultiLineString features only.
- Selects features only when a string attribute explicitly matches the requested road reference.
- Splits each source feature into target 3 km pieces.
- Stores local metre offsets relative to each chunk origin and gzip-compresses each chunk.
- Preserves only a small allowlist of road attributes.
- Does not join separate features, invent missing geometry, infer lane counts, or create medians.
- Labels output as awaiting validation; successful conversion is not proof of geographic correctness.

## Licensing and attribution

Do not bundle a dataset until its license and redistribution obligations are confirmed. If using BBS data under ODC-ODbL, include the required attribution and comply with share-alike obligations for adapted database contents. Keep source-specific notices in the shipped credits.
