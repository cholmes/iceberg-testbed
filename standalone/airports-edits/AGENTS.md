# Aerodromes (OpenStreetMap): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/table/metadata/v10.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `versioned`, `snapshots`, `time-travel`, `append`, `delete`, `update`, `schema-evolution`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `pmtiles` | visual | [OpenStreetMap aerodromes, PMTiles (layer: osm-aerodromes)](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/osm-aerodromes.pmtiles) | 67.1 MB |
| `style-class` | style, default | [Overture aerodrome class](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/class.json) | 3.9 kB |
| `style-codes` | style | [Codes tagged in OpenStreetMap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/codes.json) | 3.3 kB |
| `style-ourairports-match` | style | [Matched to OurAirports](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/ourairports-match.json) | 3.2 kB |
| `style-mapped-as` | style | [Mapped as outline or point](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/mapped-as.json) | 2.8 kB |
| `style-last-edited` | style | [Year last edited in OpenStreetMap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/last-edited.json) | 3.2 kB |
| `style-unmatched` | style | [In OpenStreetMap but not in OurAirports](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/styles/unmatched.json) | 4.2 kB |
| `thumbnail` | thumbnail | [Thumbnail rendered from the default style](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/thumbnail.png) | 185.2 kB |

## Provenance

[Overture Maps base theme, infrastructure type, subtype airport (from OpenStreetMap) (original source)](https://docs.overturemaps.org/guides/base/infrastructure/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.airports_edits`, Iceberg format version 3, current snapshot `2381349815093578897`.
