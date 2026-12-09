# Tables

Measured from the tables as written, 2026-12-08. Rebuild with `scripts/build_catalog.py`.

| Table | Group | Rows | Data files | Row groups | Size | CRS | Geometry | Snapshots | What it tests |
| ----- | ----- | ---: | ---------: | ---------: | ---: | --- | -------- | --------: | ------------- |
| [`ch-aerodromes`](standalone/ch-aerodromes/collection.json) | standalone | 87 | 1 | 1 | 30.3 kB | OGC:CRS84 | point | 1 | points, tiny, one-row-group |
| [`gem-oil-ngl-pipelines`](standalone/gem-oil-ngl-pipelines/collection.json) | standalone | 1,926 | 1 | 1 | 18.6 MB | OGC:CRS84 | multilinestring | 1 | lines, multilinestring, wide-schema, date, boolean |
| [`east-hampton-flood-zones`](standalone/east-hampton-flood-zones/collection.json) | standalone | 4,796 | 1 | 9 | 21.2 MB | EPSG:2263 | polygon | 1 | polygons, projected-crs, epsg-2263, us-survey-foot |
| [`sandy-parcels`](standalone/sandy-parcels/collection.json) | standalone | 106,087 | 1 | 48 | 21.9 MB | EPSG:3566 | multipolygon, polygon | 1 | polygons, projected-crs, epsg-3566, wide-schema |
| [`geoboundaries-adm0`](standalone/geoboundaries-adm0/collection.json) | standalone | 218 | 3 | 31 | 94.0 MB | OGC:CRS84 | multipolygon, polygon | 1 | polygons, huge-geometries, few-rows, antimeridian |
| [`geoboundaries-adm2`](standalone/geoboundaries-adm2/collection.json) | standalone | 49,349 | 4 | 54 | 98.2 MB | OGC:CRS84 | multipolygon, polygon | 1 | polygons, global, medium |
| [`osm-airfield-features`](standalone/osm-airfield-features/collection.json) | standalone | 527,293 | 3 | 91 | 85.7 MB | OGC:CRS84 | linestring, multipolygon, point, polygon | 1 | mixed-geometry, map-column, timestamp, share-alike |
| [`census-blocks-ca`](standalone/census-blocks-ca/collection.json) | standalone | 519,723 | 10 | 167 | 307.9 MB | OGC:CRS84 | multipolygon, polygon | 1 | polygons, large, dense |
| [`unosat-pakistan-flood-2025`](standalone/unosat-pakistan-flood-2025/collection.json) | standalone | 45 | 13 | 31 | 553.7 MB | OGC:CRS84 | multipolygon | 1 | polygons, huge-geometries, timestamptz, few-rows |
| [`firms-detections-2025`](standalone/firms-detections-2025/collection.json) | standalone | 58,352,900 | 18 | 1584 | 1,156.9 MB | OGC:CRS84 | point | 1 | points, very-large, timestamp, date |
| [`airports-edits`](standalone/airports-edits/collection.json) | standalone | 2,290 | 5 | 5 | 2.5 MB | OGC:CRS84 | multipolygon, point, polygon | 6 | snapshots, time-travel, append, delete, update, schema-evolution |
| [`mangrove-extent-annual`](standalone/mangrove-extent-annual/collection.json) | standalone | 1,551,714 | 25 | 341 | 616.6 MB | EPSG:4326 | polygon | 3 | snapshots, time-travel, overwrite, polygons, annual-releases |
| [`firms-detections-live`](standalone/firms-detections-live/collection.json) | standalone | 281,201 | — | — | — | OGC:CRS84 | Point | 1 | snapshots, time-travel, append-only, points, growing, scheduled |
