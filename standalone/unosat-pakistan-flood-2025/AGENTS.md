# Water extent: Flood, Pakistan, 30 June 2025 (FL20250630PAK): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/table/metadata/6eaacac9-a516-4022-973f-512ca1a6df2d.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `huge-geometries`, `timestamptz`, `few-rows`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `fl20250630pak-water-extent-tiles` | visual | [Vector tiles (PMTiles)](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/fl20250630pak-water-extent.pmtiles) | 136.1 MB |
| `styles/default` | style, default | [Water extent by Water_Class](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/styles/default.json) | 887 B |
| `thumbnail` | thumbnail | [Thumbnail](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/fl20250630pak-water-extent.thumb.jpg) | 129.0 kB |

## Provenance

[Original source](https://data.humdata.org/dataset/satellite-detected-flood-extent-in-punjab-province-pakistan-10-july-2025).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.unosat_pakistan_flood_2025`, Iceberg format version 3, current snapshot `3299161927176703741`.
