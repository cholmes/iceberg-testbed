# CGAZ ADM0 - Country Boundaries: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm0/table/metadata/7880e4da-1ebb-40ee-971a-17441ce683d2.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `huge-geometries`, `few-rows`, `antimeridian`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `pmtiles` | visual, data | [Country Boundaries, vector tiles to zoom 6](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/adm0.pmtiles) | 7.1 MB |
| `style-default` | style, default | [Country area](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/styles/default.json) | 1.0 kB |
| `style-status` | style | [Recognized boundary or disputed area](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/styles/status.json) | 843 B |
| `style-adm1-units` | style | [First-level units per country](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/styles/adm1-units.json) | 968 B |
| `style-compactness` | style | [Outline compactness](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/styles/compactness.json) | 966 B |
| `thumbnail` | thumbnail | [Country Boundaries, rendered from the default style](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/adm0.thumb.png) | 201.2 kB |

## Provenance

[geoBoundaries CGAZ downloads (upstream source)](https://www.geoboundaries.org/globalDownloads.html).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm0/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.geoboundaries_adm0`, Iceberg format version 3, current snapshot `3506319276217092881`.
