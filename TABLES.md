# Tables

Measured from the tables as written, 2026-12-10. Rebuild with `scripts/build_catalog.py`.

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
| [`firms-detections-live`](standalone/firms-detections-live/collection.json) | standalone | grows | — | — | — | OGC:CRS84 | Point | grows | snapshots, time-travel, append-only, points, growing, scheduled |
| [`nhd-flowline`](hydrography/nhd-flowline/collection.json) | hydrography | 1,943,065 | 8 | 121 | 489.9 MB | EPSG:4269 | multilinestring | 1 | lines, large, california |
| [`nhdplus-catchment`](hydrography/nhdplus-catchment/collection.json) | hydrography | 1,829,200 | 31 | 513 | 1,984.1 MB | EPSG:4269 | multipolygon | 1 | polygons, large, california |
| [`nhd-waterbody`](hydrography/nhd-waterbody/collection.json) | hydrography | 112,407 | 2 | 22 | 53.1 MB | EPSG:4269 | multipolygon | 1 | polygons, medium, california |
| [`nhd-area`](hydrography/nhd-area/collection.json) | hydrography | 13,245 | 2 | 14 | 40.1 MB | EPSG:4269 | multipolygon | 1 | polygons, medium, california |
| [`nhdplus-sink`](hydrography/nhdplus-sink/collection.json) | hydrography | 29,270 | 1 | 2 | 0.6 MB | EPSG:4269 | point | 1 | points, medium, california |
| [`nhdplus-flowline-vaa`](hydrography/nhdplus-flowline-vaa/collection.json) | hydrography | 1,871,527 | 4 | 74 | 218.9 MB | — | — | 1 | no-geometry, large, attribute-table, california |
| [`nhdplus-flow`](hydrography/nhdplus-flow/collection.json) | hydrography | 2,726,386 | 2 | 42 | 95.6 MB | — | — | 1 | no-geometry, large, attribute-table, network, california |
| [`nhdplus-eromma`](hydrography/nhdplus-eromma/collection.json) | hydrography | 1,871,527 | 4 | 53 | 251.7 MB | — | — | 1 | no-geometry, large, attribute-table, california |
| [`nhd-fcode`](hydrography/nhd-fcode/collection.json) | hydrography | 122 | 1 | 1 | 15.8 kB | — | — | 1 | no-geometry, tiny, attribute-table, lookup-table |
| [`wbd-hu2`](hydrography/wbd-hu2/collection.json) | hydrography | 3 | 1 | 1 | 6.3 MB | EPSG:4269 | multipolygon | 1 | polygons, tiny, watershed-boundary, california |
| [`wbd-hu4`](hydrography/wbd-hu4/collection.json) | hydrography | 13 | 1 | 1 | 6.4 MB | EPSG:4269 | multipolygon | 1 | polygons, tiny, watershed-boundary, california |
| [`wbd-hu6`](hydrography/wbd-hu6/collection.json) | hydrography | 19 | 1 | 1 | 5.8 MB | EPSG:4269 | multipolygon | 1 | polygons, tiny, watershed-boundary, california |
| [`wbd-hu8`](hydrography/wbd-hu8/collection.json) | hydrography | 131 | 1 | 5 | 13.0 MB | EPSG:4269 | multipolygon | 1 | polygons, small, watershed-boundary, california |
| [`wbd-hu10`](hydrography/wbd-hu10/collection.json) | hydrography | 1,024 | 1 | 13 | 29.4 MB | EPSG:4269 | multipolygon | 1 | polygons, small, watershed-boundary, california |
| [`wbd-hu12`](hydrography/wbd-hu12/collection.json) | hydrography | 4,453 | 2 | 23 | 51.3 MB | EPSG:4269 | multipolygon | 1 | polygons, medium, watershed-boundary, california |

A `grows` cell is a table a scheduled job appends to, outside any run of this generator: `firms-detections-live`. Its row count and its snapshot list are in its own `collection.json`, which that job rewrites and republishes on every run.
