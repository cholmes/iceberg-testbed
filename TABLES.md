# Tables

Measured from the tables as written, 2026-12-04. Rebuild with `scripts/build_catalog.py`.

| Table | Group | Rows | Data files | Row groups | Size | CRS | Geometry | Snapshots | What it tests |
| ----- | ----- | ---: | ---------: | ---------: | ---: | --- | -------- | --------: | ------------- |
| [`ch-aerodromes`](single-snapshot/ch-aerodromes/collection.json) | single-snapshot | 87 | 1 | 1 | 28.1 kB | OGC:CRS84 | point | 1 | points, tiny, one-row-group |
| [`gem-oil-ngl-pipelines`](single-snapshot/gem-oil-ngl-pipelines/collection.json) | single-snapshot | 1,926 | 1 | 1 | 18.6 MB | OGC:CRS84 | multilinestring | 1 | lines, multilinestring, wide-schema, date, boolean |
| [`east-hampton-flood-zones`](single-snapshot/east-hampton-flood-zones/collection.json) | single-snapshot | 4,796 | 1 | 9 | 21.2 MB | EPSG:2263 | polygon | 1 | polygons, projected-crs, epsg-2263, us-survey-foot |
| [`sandy-parcels`](single-snapshot/sandy-parcels/collection.json) | single-snapshot | 106,087 | 1 | 48 | 21.8 MB | EPSG:3566 | multipolygon, polygon | 1 | polygons, projected-crs, epsg-3566, wide-schema |
| [`geoboundaries-adm0`](single-snapshot/geoboundaries-adm0/collection.json) | single-snapshot | 218 | 3 | 31 | 94.0 MB | OGC:CRS84 | multipolygon, polygon | 1 | polygons, huge-geometries, few-rows, antimeridian |
| [`geoboundaries-adm2`](single-snapshot/geoboundaries-adm2/collection.json) | single-snapshot | 49,349 | 4 | 54 | 98.2 MB | OGC:CRS84 | multipolygon, polygon | 1 | polygons, global, medium |
| [`osm-airfield-features`](single-snapshot/osm-airfield-features/collection.json) | single-snapshot | 527,293 | 3 | 91 | 85.7 MB | OGC:CRS84 | linestring, multipolygon, point, polygon | 1 | mixed-geometry, map-column, timestamp, share-alike |
| [`census-blocks-ca`](single-snapshot/census-blocks-ca/collection.json) | single-snapshot | 519,723 | 10 | 167 | 307.9 MB | OGC:CRS84 | multipolygon, polygon | 1 | polygons, large, dense |
| [`unosat-pakistan-flood-2025`](single-snapshot/unosat-pakistan-flood-2025/collection.json) | single-snapshot | 45 | 13 | 31 | 553.6 MB | OGC:CRS84 | multipolygon | 1 | polygons, huge-geometries, timestamptz, few-rows |
| [`firms-detections-2025`](single-snapshot/firms-detections-2025/collection.json) | single-snapshot | 58,352,900 | 18 | 1584 | 1,156.9 MB | OGC:CRS84 | point | 1 | points, very-large, timestamp, date |
| [`airports-edits`](versioned/airports-edits/collection.json) | versioned | 2,290 | 5 | 5 | 2.5 MB | OGC:CRS84 | multipolygon, point, polygon | 6 | snapshots, time-travel, append, delete, update, schema-evolution |
| [`mangrove-extent-annual`](versioned/mangrove-extent-annual/collection.json) | versioned | 1,551,714 | 25 | 341 | 616.6 MB | EPSG:4326 | polygon | 3 | snapshots, time-travel, overwrite, polygons, annual-releases |
| [`firms-detections-live`](versioned/firms-detections-live/collection.json) | versioned | 281,201 | 1 | 65 | 9.3 MB | OGC:CRS84 | point | 1 | snapshots, time-travel, append-only, points, growing, scheduled |
