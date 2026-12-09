# Aerodromes of Switzerland (FOCA)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Every aerodrome and heliport in Switzerland, as the federal civil aviation authority lists them: one point per facility, in a single 16.8 kB Parquet file holding one row group.

87 rows. Produced by [Federal Office of Civil Aviation FOCA (BAZL)](https://www.bazl.admin.ch/bazl/en/home.html). The data is dated 2026-03-19; the current snapshot was committed 2026-12-03.

**Licence:** `other`. The [publisher's own terms](https://opendata.swiss/en/terms-of-use/) are the licence. The catalog field is `other` because no SPDX identifier fits. The catalog field is `other` because no SPDX identifier fits. opendata.swiss publishes it under its OPEN BY term: "Open use. Must provide the source."

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

One row is one facility in FOCA's "Civil and military aerodromes" layer: Geneva and Zurich, the grass strips, the military fields, the alpine heliports and one water aerodrome. FOCA classifies each in German, French, Italian and English, and for airfields says whether the runway is paved. The English text is what the derived `type_class`, `runway_surface` and `access` columns were cut out of.

It is a register rather than a survey. A facility is here because FOCA licenses or lists it, so the table says what Switzerland recognises, not what can be landed on. FOCA states that the layer is not an official aeronautical data publication.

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

Every description below was read from [data.source.coop: national](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `icao` | `string` | Source column `ICAO`. Four-letter location code, filled for every row and unique. Includes private fields and heliports, which OurAirports often lists under other codes. FOCA publishes no data dictionary for this layer; the meaning is read from the values. |
| `name` | `string` | Source column `NAME`. Name of the aerodrome or heliport. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; description is read from the column name and values, as the source collection itself states. |
| `type_d` | `string` | Source column `TYPE_D`. Type in German. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). |
| `type_f` | `string` | Source column `TYPE_F`. Type in French. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). |
| `type_i` | `string` | Source column `TYPE_I`. Type in Italian. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). |
| `type_e` | `string` | Source column `TYPE_E`. Type in English, e.g. 'Airfield (private); Paved runway'. A category, then after a semicolon a runway surface where one is given. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). |
| `location` | `string` | Source column `LOCATION`. Place name associated with the aerodrome. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). |
| `canton` | `string` | Source column `CANTON`. Two-letter canton abbreviation. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA publishes no data dictionary for this layer; the meaning is read from the values (stated by the source collection). |
| `elevation` | `double` | Source column `ELEVATION`. Elevation; null for some rows. The unit is not documented; values (197 to 2,230) read as metres above sea level. FOCA publishes no data dictionary for this layer; the meaning is read from the values. Not confirmed: FOCA's layer states no unit for this column. Values observed in the data run 197 to 2,230 with 5 nulls, consistent with metres above sea level for Swiss aerodrome/heliport elevations, but this is not confirmed by FOCA documentation. |
| `arp_east` | `double` | Source column `ARP_EAST`. Easting in the Swiss LV95 grid (EPSG:2056); the name suggests the aerodrome reference point. FOCA publishes no data dictionary for this layer; the meaning is read from the values. |
| `arp_north` | `double` | Source column `ARP_NORTH`. Northing in LV95 (EPSG:2056). FOCA publishes no data dictionary for this layer; the meaning is read from the values. |
| `type_class` | `string` | Derived. The part of `type_e` before the first semicolon: Heliport, 'Airfield (private)', 'Aerodrome, available for public use', Military, 'Civil and military, joint', 'Civil and military, joint, available for public use' or Wateraerodrome. |
| `runway_surface` | `string` | Derived. 'Paved' or 'Unpaved' from the text after the semicolon in `type_e` ('Paved runway', 'Unpaved runway'); 'Not stated' where there is none (heliports, public-use aerodromes). |
| `access` | `string` | Derived from `type_e` wording: 'Available for public use' (text contains 'available for public use'), 'Private' ('private'), 'Military' (starts with 'Military'), 'Civil and military (joint)', or 'Not stated' (heliports and water aerodromes). |
| `is_heliport` | `boolean` | Derived. True where `type_e` is 'Heliport'. |
| `point_lon` | `double` | Derived. Longitude (CRS84) of the point, from the layer's EPSG:2056 geometry. |
| `point_lat` | `double` | Derived. Latitude (CRS84) of the point. |
| `ourairports_id` | `long` | Derived. `id` of the matched OurAirports airport, or null. Rule: `icao` equals the OurAirports ident, icao_code or gps_code; else an OurAirports point of a compatible type (heliport with heliport, anything else with non-heliports) within 150 m; else the nearest compatible point within 5 km. An OurAirports row is used once by the position rules. |
| `ourairports_ident` | `string` | Derived. `ident` of the matched OurAirports airport. |
| `ourairports_match` | `string` | Derived. Which rule matched: 'icao code', 'within 150 m', 'nearest within 5 km', or null. |
| `ourairports_distance_m` | `double` | Derived. Distance in metres from the matched OurAirports point (for code matches, how far the two sources put the same code apart). |
| `ourairports_type` | `string` | Derived. OurAirports `type` of the matched airport. |
| `geometry` | `geometry(OGC:CRS84)` | Derived. Point (WKB, OGC:CRS84), the source EPSG:2056 point reprojected. |
| `bbox` | `struct` | Derived. GeoParquet 1.1 bounding-box covering column (xmin, ymin, xmax, ymax). |

`ourairports_id`, `ourairports_ident`: read from [data.source.coop: national](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/AGENTS.md).

`ourairports_type`: read from [ourairports.com: data-dictionary.html](https://ourairports.com/help/data-dictionary.html).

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

## Known limitations

- `elevation` has no documented unit anywhere FOCA publishes. The values read as metres above sea level and nothing confirms it. 5 rows have no elevation at all.
- Eight of the 24 columns are marked unconfirmed in the schema, among them the four type columns, `location`, `canton`, `name` and `elevation`. FOCA publishes no data dictionary for this layer, so their meanings are read from the values.
- `ourairports_distance_m` is how far apart the two sources put the same facility. For `LFSB` (Basel-Mulhouse) that is 1,326.6 metres, so a match by ICAO code is not a match of position.
- The whole of Switzerland is 87 facilities, which makes this table useless for anything statistical and ideal for checking that a reader works at all.

## Suggested uses

- A first read against this catalog. It is one of the two cheapest tables here, 16.8 kB against `nhd-fcode`'s 5.9 kB, and one of the handful that are a single file with a single row group, so a reader can fetch it whole without thinking about pruning.
- Checking that a client handles a geometry column declared `OGC:CRS84` alongside plain numeric coordinate columns in another CRS.
- Looking up which Swiss facilities are public, private, military or heliports, from the derived `access` and `type_class` columns.

## Uses this data does not support

- Flight planning or navigation. FOCA states this layer is not an official aeronautical data publication, and nothing here is a current NOTAM, frequency or runway length.
- Arithmetic on `elevation` where the unit matters. No FOCA page states one.
- Benchmarking a reader's scale. One row group measures connection setup, not scan performance.

## Sources

- [FOCA (BAZL) Civil and military aerodromes, on opendata.swiss](https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze)
- [opendata.swiss terms of use](https://opendata.swiss/en/terms-of-use/). "Open use. Must provide the source.", the OPEN BY term, is the one that applies here.
- [The source collection this table was converted from](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json). Documents every column and states which ones FOCA does not define.
