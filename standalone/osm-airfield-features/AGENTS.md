# Runways, taxiways and aprons (OpenStreetMap): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/table/metadata/0755361d-4cfa-4b1d-a9d9-1e946162945d.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Provenance

[Overture Maps base theme, infrastructure type, subtype airport (from OpenStreetMap) (original source)](https://docs.overturemaps.org/guides/base/infrastructure/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.osm_airfield_features`, Iceberg format version 3, current snapshot `6410760095484626917`.
