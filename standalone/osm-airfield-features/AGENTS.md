# Runways, taxiways and aprons (OpenStreetMap): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/table/metadata/0755361d-4cfa-4b1d-a9d9-1e946162945d.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `mixed-geometry`, `map-column`, `timestamp`, `share-alike`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `pmtiles` | visual | [OpenStreetMap airfield features, PMTiles (layer: osm-airfield-features)](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/osm-airfield-features.pmtiles) | 131.5 MB |
| `style-class` | style, default | [Feature type](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/styles/class.json) | 4.9 kB |
| `style-surface` | style | [Surface (paved or unpaved)](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/styles/surface.json) | 4.4 kB |
| `style-runways-surface` | style | [Runways only, by surface](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/styles/runways-surface.json) | 5.0 kB |
| `style-linked` | style | [Inside a mapped aerodrome outline](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/styles/linked.json) | 4.1 kB |
| `style-last-edited` | style | [Year last edited in OpenStreetMap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/styles/last-edited.json) | 4.4 kB |
| `thumbnail` | thumbnail | [Thumbnail rendered from the default style](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/thumbnail.png) | 60.7 kB |

## Provenance

[Overture Maps base theme, infrastructure type, subtype airport (from OpenStreetMap) (original source)](https://docs.overturemaps.org/guides/base/infrastructure/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.osm_airfield_features`, Iceberg format version 3, current snapshot `6410760095484626917`.
