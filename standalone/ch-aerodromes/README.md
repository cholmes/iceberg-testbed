# Aerodromes of Switzerland (FOCA)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

87 rows. Produced by [Federal Office of Civil Aviation FOCA (BAZL)](https://www.bazl.admin.ch/bazl/en/home.html). The data is dated 2026-03-19; the current snapshot was committed 2026-12-03.

**Licence:** `other`. The [publisher's own terms](https://opendata.swiss/en/terms-of-use/) are the licence. The catalog field is `other` because no SPDX identifier fits. opendata.swiss states the terms as "Open use. Source must be provided."

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table/metadata/70be7d33-0674-4262-b65f-a35d66842364.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "icao", "name", "type_d"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table/metadata/70be7d33-0674-4262-b65f-a35d66842364.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is icao = LSGG, name = Genève, type_d = Flugplatz, dem öffentlichen Luftverkehr dienend.

## Schema

24 columns. The geometry is in `geometry`, `proj:code` `OGC:CRS84`.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `icao` | `string` | Source column `ICAO`. Four-letter location code, filled for every row and unique. Includes private fields and heliports, which OurAirports often lists under other codes. FOCA publishes no data dictionary for this layer; the meaning is read from the values. | [table:columns.icao](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `name` | `string` | Source column `NAME`. Name of the aerodrome or heliport. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; description is read from the column name and values, as the source collection itself states. | [table:columns.name](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `type_d` | `string` | Source column `TYPE_D`. Type in German. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). | [table:columns.type_d](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `type_f` | `string` | Source column `TYPE_F`. Type in French. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). | [table:columns.type_f](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `type_i` | `string` | Source column `TYPE_I`. Type in Italian. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). | [table:columns.type_i](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `type_e` | `string` | Source column `TYPE_E`. Type in English, e.g. 'Airfield (private); Paved runway'. A category, then after a semicolon a runway surface where one is given. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). | [table:columns.type_e](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `location` | `string` | Source column `LOCATION`. Place name associated with the aerodrome. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). | [table:columns.location](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `canton` | `string` | Source column `CANTON`. Two-letter canton abbreviation. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). | [table:columns.canton](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `elevation` | `double` | Source column `ELEVATION`. Elevation; null for some rows. The unit is not documented; values (197 to 2,230) read as metres above sea level. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA's layer states no unit for this column. Values observed in the data run 197 to 2,230 with 5 nulls, consistent with metres above sea level for Swiss aerodrome/heliport elevations, but this is not confirmed by FOCA documentation. | [table:columns.elevation](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `arp_east` | `double` | Source column `ARP_EAST`. Easting in the Swiss LV95 grid (EPSG:2056); the name suggests the aerodrome reference point. FOCA publishes no data dictionary for this layer; the meaning is read from the values. | [table:columns.arp_east](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `arp_north` | `double` | Source column `ARP_NORTH`. Northing in LV95 (EPSG:2056). FOCA publishes no data dictionary for this layer; the meaning is read from the values. | [table:columns.arp_north](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `type_class` | `string` | Derived. The part of `type_e` before the first semicolon: Heliport, 'Airfield (private)', 'Aerodrome, available for public use', Military, 'Civil and military, joint', 'Civil and military, joint, available for public use' or Wateraerodrome. | [table:columns.type_class](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `runway_surface` | `string` | Derived. 'Paved' or 'Unpaved' from the text after the semicolon in `type_e` ('Paved runway', 'Unpaved runway'); 'Not stated' where there is none (heliports, public-use aerodromes). | [table:columns.runway_surface](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `access` | `string` | Derived from `type_e` wording: 'Available for public use' (text contains 'available for public use'), 'Private' ('private'), 'Military' (starts with 'Military'), 'Civil and military (joint)', or 'Not stated' (heliports and water aerodromes). | [table:columns.access](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `is_heliport` | `boolean` | Derived. True where `type_e` is 'Heliport'. | [table:columns.is_heliport](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `point_lon` | `double` | Derived. Longitude (CRS84) of the point, from the layer's EPSG:2056 geometry. | [table:columns.point_lon](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `point_lat` | `double` | Derived. Latitude (CRS84) of the point. | [table:columns.point_lat](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `ourairports_id` | `long` | Derived. `id` of the matched OurAirports airport, or null. Rule: `icao` equals the OurAirports ident, icao_code or gps_code; else an OurAirports point of a compatible type (heliport with heliport, anything else with non-heliports) within 150 m; else the nearest compatible point within 5 km. An OurAirports row is used once by the position rules. | [Keys](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/AGENTS.md) |
| `ourairports_ident` | `string` | Derived. `ident` of the matched OurAirports airport. | [Keys](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/AGENTS.md) |
| `ourairports_match` | `string` | Derived. Which rule matched: 'icao code', 'within 150 m', 'nearest within 5 km', or null. | [table:columns.ourairports_match](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `ourairports_distance_m` | `double` | Derived. Distance in metres from the matched OurAirports point (for code matches, how far the two sources put the same code apart). | [table:columns.ourairports_distance_m](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `ourairports_type` | `string` | Derived. OurAirports `type` of the matched airport. | [table:columns.ourairports_type](https://ourairports.com/help/data-dictionary.html) |
| `geometry` | `geometry(OGC:CRS84)` | Derived. Point (WKB, OGC:CRS84), the source EPSG:2056 point reprojected. | [table:columns.geometry](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |
| `bbox` | `struct` | Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax). | [table:columns.bbox](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json) |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`type_class` ([table:columns.type_class](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json)):

- `Aerodrome, available for public use`: 12
- `Airfield (private)`: 43
- `Civil and military, joint`: 3
- `Civil and military, joint, available for public use`: 1
- `Heliport`: 23
- `Military`: 4
- `Wateraerodrome`: 1

`runway_surface` ([table:columns.runway_surface](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json)):

- `Not stated`: 36
- `Paved`: 26
- `Unpaved`: 25

`access` ([table:columns.access](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json)):

- `Available for public use`: 13
- `Civil and military (joint)`: 3
- `Military`: 4
- `Not stated`: 24
- `Private`: 43

`is_heliport` ([table:columns.is_heliport](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json)):

- `false`: 64
- `true`: 23

`ourairports_match` ([table:columns.ourairports_match](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json)):

- `icao code`: 75
- `nearest within 5 km`: 2
- `null (no match)`: 7
- `within 150 m`: 3

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `points`, `tiny`, `one-row-group`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.
