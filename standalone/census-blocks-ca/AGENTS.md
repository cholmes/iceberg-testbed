# 2020 Census Counts — Blocks: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/table/metadata/dec4d723-3072-4e55-ae41-fd6eb23e0635.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `large`, `dense`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `thumbnail` | thumbnail | [2020 Census Counts — Blocks rendered with the default style](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/thumbnail.png) | 90.0 kB |
| `blocks-tiles` | visual | [2020 Census Counts — Blocks (PMTiles)](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/blocks.pmtiles) | 7,067.1 MB |
| `styles/black-share` | style | [Black share](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/styles/black-share.json) | 2.1 kB |
| `styles/default` | style, default | [Population density](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/styles/default.json) | 1.9 kB |
| `styles/hispanic-share` | style | [Hispanic or Latino share](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/styles/hispanic-share.json) | 2.2 kB |
| `styles/vacancy` | style | [Vacant housing units](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/styles/vacancy.json) | 2.2 kB |
| `styles/white-share` | style | [White, non-Hispanic share](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/styles/white-share.json) | 2.2 kB |

## Provenance

[data.census.gov — the authoritative source for this data](https://data.census.gov/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.census_blocks_ca`, Iceberg format version 3, current snapshot `5419901601665271419`.
