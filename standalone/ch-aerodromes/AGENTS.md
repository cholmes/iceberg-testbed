# Aerodromes of Switzerland (FOCA): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table/metadata/70be7d33-0674-4262-b65f-a35d66842364.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `points`, `tiny`, `one-row-group`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `pmtiles` | visual | [FOCA aerodromes, PMTiles (layer: ch-foca-aerodromes)](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/ch-foca-aerodromes.pmtiles) | 83.7 kB |
| `style-type` | style, default | [Type of aerodrome](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/styles/type.json) | 2.3 kB |
| `style-runway-surface` | style | [Runway surface](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/styles/runway-surface.json) | 1.7 kB |
| `style-access` | style | [Public, private or military](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/styles/access.json) | 1.9 kB |
| `style-elevation` | style | [Elevation (metres, unit undocumented)](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/styles/elevation.json) | 2.5 kB |
| `style-ourairports-match` | style | [Match to OurAirports](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/styles/ourairports-match.json) | 2.4 kB |
| `thumbnail` | thumbnail | [Thumbnail rendered from the default style](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/thumbnail.png) | 24.7 kB |

## Provenance

[FOCA (BAZL) Civil and military aerodromes, geo.admin.ch (original source)](https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.ch_aerodromes`, Iceberg format version 3, current snapshot `7026158470797148354`.
