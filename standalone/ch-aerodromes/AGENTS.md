# Aerodromes of Switzerland (FOCA): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table/metadata/70be7d33-0674-4262-b65f-a35d66842364.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Provenance

[FOCA (BAZL) Civil and military aerodromes, geo.admin.ch (original source)](https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.ch_aerodromes`, Iceberg format version 3, current snapshot `7026158470797148354`.
