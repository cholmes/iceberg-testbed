# Active Fire Detections (MODIS and VIIRS): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/table/metadata/49c737ac-5884-460c-aa04-2f1fec9dfbea.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `points`, `very-large`, `timestamp`, `date`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `style-default` | style, default | [Fire detections, last 7 days (density)](https://data.source.coop/portolan-mirrors/firms-catalog/detections/styles/default.json) | 2.4 kB |
| `style-avg-frp` | style | [Fire radiative power, last 7 days (average)](https://data.source.coop/portolan-mirrors/firms-catalog/detections/styles/avg-frp.json) | 2.4 kB |
| `style-day-night` | style | [Day and night, last 7 days](https://data.source.coop/portolan-mirrors/firms-catalog/detections/styles/day-night.json) | 1.8 kB |
| `pmtiles` | visual, data | [Fire detections, aggregate bands plus raw points](https://data.source.coop/portolan-mirrors/firms-catalog/detections/fire-latest.pmtiles) | 34.2 MB |
| `thumbnail` | thumbnail | [Global fire detection density, rendered from the default style](https://data.source.coop/portolan-mirrors/firms-catalog/detections/detections.thumb.jpg) | 64.6 kB |

## Provenance

[NASA FIRMS (upstream source)](https://firms.modaps.eosdis.nasa.gov/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.firms_detections_2025`, Iceberg format version 3, current snapshot `4124139310534706339`.
