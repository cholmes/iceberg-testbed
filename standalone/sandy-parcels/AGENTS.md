# Parcels: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/table/metadata/a3faca47-3d53-4cca-8288-b77975166bc8.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `EPSG:3566`.
A projected system, so coordinates are in its own linear unit rather than in degrees. A bbox read from the manifest bounds is in that unit too, and reprojecting is the consumer's job: DuckDB's `ST_Transform` with the spatial extension loaded does it.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `projected-crs`, `epsg-3566`, `wide-schema`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `tiles` | visual | [Parcels (vector tiles, Web Mercator)](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/parcels.pmtiles) | 10.7 MB |
| `style-default` | style, default | [Default](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/styles/default.json) | 571 B |
| `style-property-type` | style | [Property type](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/styles/property-type.json) | 913 B |
| `style-parcel-size` | style | [Parcel size (acres)](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/styles/parcel-size.json) | 892 B |
| `style-building-age` | style | [Year built](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/styles/building-age.json) | 925 B |
| `thumbnail` | thumbnail | [Parcels thumbnail](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/thumbnail.png) | 647.4 kB |

## Provenance

[Sandy City GIS, the publisher of this layer](https://gis.sandy.utah.gov/WebApplications/gismaps.html).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.sandy_parcels`, Iceberg format version 3, current snapshot `2874924367116714727`.
