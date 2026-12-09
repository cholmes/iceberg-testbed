# FEMA Flood Zones, 2009: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/east-hampton-flood-zones/table/metadata/cb53f4b7-634b-4247-8180-63a48e49f158.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `EPSG:2263`.
A projected system, so coordinates are in its own linear unit rather than in degrees. A bbox read from the manifest bounds is in that unit too, and reprojecting is the consumer's job: DuckDB's `ST_Transform` with the spatial extension loaded does it.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `projected-crs`, `epsg-2263`, `us-survey-foot`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `flood-zones-tiles` | visual, data | [flood-zones (vector tiles)](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/flood-zones.pmtiles) | 5.5 MB |
| `styles/default` | style, default | [FEMA Flood Zones, 2009 by flood zone](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/styles/default.json) | 1.2 kB |
| `styles/sfha` | style | [FEMA Flood Zones, 2009: special flood hazard area](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/styles/sfha.json) | 924 B |
| `thumbnail` | thumbnail | [FEMA Flood Zones, 2009: thumbnail](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/flood-zones.thumb.jpg) | 78.7 kB |

## Provenance

[Original source](https://eh-gis.ehamptonny.gov/arcgis/rest/services/MapServiceForOpenGov/MapServer/36).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/east-hampton-catalog/fema-dfirm-2009/flood-zones/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.east_hampton_flood_zones`, Iceberg format version 3, current snapshot `8333191250042570717`.
