# Global Oil Infrastructure Tracker: oil and NGL pipelines (June 2026): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/gem-oil-ngl-pipelines/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/gem-oil-ngl-pipelines/table/metadata/7df9ffd9-0667-42b3-9b63-50c2cbd7ad72.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Provenance

[Global Oil Infrastructure Tracker, Global Energy Monitor (source page and download form)](https://globalenergymonitor.org/projects/global-oil-infrastructure-tracker/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-energy-monitor-catalog/oil-and-gas/oil-ngl-pipelines/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.gem_oil_ngl_pipelines`, Iceberg format version 3, current snapshot `2960612394375857618`.
