# Annual mangrove extent, vector: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/table/metadata/v3.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `EPSG:4326`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `versioned`, `snapshots`, `time-travel`, `overwrite`, `polygons`, `annual-releases`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `extent-1985-2025-tiles` | visual | [Vector tiles of the 1985 and 2025 extent](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/extent-1985-2025.pmtiles) | 428.5 MB |
| `styles/default` | style, default | [Mangroves in 1985 and 2025](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/styles/default.json) | 716 B |
| `thumbnail` | thumbnail | [Thumbnail](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/thumbnail.png) | 136.5 kB |

## Provenance

[Original source](https://zenodo.org/records/21346457).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.mangrove_extent_annual`, Iceberg format version 3, current snapshot `3028697894555241263`.
