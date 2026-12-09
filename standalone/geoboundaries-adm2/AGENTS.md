# CGAZ ADM2 - Second-Level Administrative Boundaries: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/geoboundaries-adm2/table/metadata/3dc318a0-9acf-47ef-9bcb-d519dd110a60.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `global`, `medium`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `pmtiles` | visual, data | [Second-Level Administrative Boundaries, vector tiles to zoom 9](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/adm2.pmtiles) | 101.4 MB |
| `style-default` | style, default | [Second-level unit area](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/styles/default.json) | 1.0 kB |
| `style-units-per-country` | style | [Second-level units in this country](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/styles/units-per-country.json) | 981 B |
| `style-source-level` | style | [What each polygon really is](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/styles/source-level.json) | 912 B |
| `style-compactness` | style | [Outline compactness](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/styles/compactness.json) | 966 B |
| `thumbnail` | thumbnail | [Second-Level Administrative Boundaries, rendered from the default style](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/adm2.thumb.png) | 684.4 kB |

## Provenance

[geoBoundaries CGAZ downloads (upstream source)](https://www.geoboundaries.org/globalDownloads.html).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/geoboundaries-catalog/adm2/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.geoboundaries_adm2`, Iceberg format version 3, current snapshot `6004872539197687556`.
