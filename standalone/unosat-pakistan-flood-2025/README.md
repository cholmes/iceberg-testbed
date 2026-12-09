# Water extent: Flood, Pakistan, 30 June 2025 (FL20250630PAK)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Satellite-detected water extent for the Pakistan floods that began on 30 June 2025, as UNOSAT published it: 45 features holding more than 500 MB of multipolygons, which makes it the hardest per-row read in this catalog.

45 rows. Produced by [United Nations Satellite Centre (UNOSAT), UNITAR](https://unosat.org). Event FL20250630PAK. Sensor dates in the table run from June to August 2025; the collection's temporal extent states the published span.

**Licence:** `other`. The [publisher's own terms](https://opendefinition.org/licenses/cc-by-sa/) are the licence. The catalog field is `other`, which is not a valid SPDX identifier. The collection's licence link points at the CC-BY-SA definition and HDX lists these datasets as CC-BY-SA; the HDX pages themselves refuse automated fetches, so this is corroborated through the source catalog's citation rather than from a page opened here.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

One row is one water-extent polygon as a UNOSAT analyst delineated it from a Sentinel-1 or Sentinel-2 scene: the flooded area of a province on a given date, or the reference water body that was there before the flood. `source_layer` names the scene and area each row came from, so `S1_20250710_FloodExtent_Punjab` is Punjab from a Sentinel-1 acquisition on 10 July 2025 and holds 23 of the 45 features.

The collection states that the 45 features were merged from 23 source layers covering Sindh, Balochistan, Punjab and Khyber Pakhtunkhwa, originally published as separate datasets on the Humanitarian Data Exchange; 11 distinct `source_layer` values actually occur in the rows. The merge is why one table carries columns from several different geodatabase vintages.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/table/metadata/6eaacac9-a516-4022-973f-512ca1a6df2d.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "OBJECTID", "Water_Class", "Sensor_ID"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/table/metadata/6eaacac9-a516-4022-973f-512ca1a6df2d.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is OBJECTID = 1, Water_Class = 1, Sensor_ID = 44.

## Schema

32 columns. The geometry is in `geometry`, `proj:code` `OGC:CRS84`.

Every description below was read from [data.source.coop: fl20250630pak](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `OBJECTID` | `long` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: The mirror's own collection.json carries no description for this column (it is a 10-character-truncated shapefile-era duplicate of a longer-named column, e.g. Water_Clas instead of Water_Class). Meaning inferred from the longer column it pairs with and from the data; not separately documented by the publisher. |
| `Water_Class` | `int` | Coded value. The source geodatabase domain gives: 0 = Archive Water Extent / Pre-Flood Water; 1 = Flood Water; 2 = Satellite Detected Water / Possible Saturated Soil; 3 = Probable Flash Flood-Affected Land; 4 = Aquaculture; 5 = Possible Satuated, wet soil; 6 = Tsunami-Affected Land; 7 = Maximum Satellite Observed Water (Cumulative); 8 = Swamp / Marsh / Mangrove; 9 = Snow Cover. The decoded text is in `Water_Class_label`. |
| `Sensor_ID` | `string` | Coded value. The source geodatabase domain gives dozens of satellite names keyed by integer code (1 = WorldView-1 ... 63 = BlackSky, and more). The decoded text is in `Sensor_ID_label`. |
| `Sensor_Date` | `timestamptz` | Acquisition date of the satellite image the feature was mapped from. |
| `Confidence_ID` | `int` | Coded value. The source geodatabase domain gives: 1 = Very High; 2 = Medium; 3 = Uncertain; 4 = To Be Evaluated. The decoded text is in `Confidence_ID_label`. |
| `Field_Validation` | `int` | Coded value. The source geodatabase domain gives: 0 = Not yet field validated; 1 = Validated (correct); 2 = Validated (not correct); 3 = Site Not Identified in Image. The decoded text is in `Field_Validation_label`. |
| `Water_StatusID` | `int` | Coded value. The source geodatabase domain gives: 1 = New Water / Water Increase; 2 = No water change / Static Level; 3 = No water / Water levels decreased. The decoded text is in `Water_StatusID_label`. |
| `Notes` | `string` | Free-text notes by the analyst. |
| `Area_m2` | `double` | Area in square metres, as UNOSAT computed it. |
| `Area_ha` | `double` | Area in hectares, as UNOSAT computed it. |
| `SenorID_old` | `int` | Coded value. The source geodatabase domain gives: 1 = MODIS; 2 = ASAR WSM; 3 = ASAR IMP; 4 = Radarsat; 5 = DMC; 6 = SPOT5; 7 = ALOS Palsar WB1; 8 = ASAR APP. The decoded text is in `SenorID_old_label`. |
| `SHAPE_Length` | `double` | Computed by ArcGIS in the units of the source layer's CRS (degrees for EPSG:4326), so it is not a metric measure. |
| `SHAPE_Area` | `double` | Computed by ArcGIS in the units of the source layer's CRS (degrees for EPSG:4326), so it is not a metric measure. |
| `StaffID` | `string` | Coded value. The source geodatabase domain gives staff initials keyed by integer code (11 = EB ... 1000 = Unknown). The decoded text is in `StaffID_label`. |
| `EventCode` | `string` | UNOSAT event code (or a Copernicus EMSR id), as recorded on the feature. It does not always equal the code of the event subcatalog. |
| `Confidence_ID_label` | `string` | `Confidence_ID` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. |
| `Field_Validation_label` | `string` | `Field_Validation` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. |
| `SenorID_old_label` | `string` | `SenorID_old` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. |
| `Sensor_ID_label` | `string` | `Sensor_ID` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. |
| `StaffID_label` | `string` | `StaffID` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. |
| `Water_Class_label` | `string` | `Water_Class` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. |
| `Water_StatusID_label` | `string` | `Water_StatusID` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. |
| `geometry` | `geometry(OGC:CRS84)` | Feature geometry, as UNOSAT published it (not repaired). |
| `source_layer` | `string` | Name of the layer in the source file that this row came from. |
| `source_file` | `string` | Name of the file downloaded from HDX that this row came from. |
| `Water_Clas` | `string` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: 10-character shapefile field name for the same concept as Water_Class, from a different, older source layer. Measured values in this table: null (42 rows), 'Reference Water' (3 rows) -- 'Reference Water' is not in the Water_Class domain quoted in the mirror's documentation, so its meaning could not be confirmed against a published code list. |
| `Sensor_Dat` | `timestamptz` | Acquisition date of the satellite image the feature was mapped from. |
| `Confidence` | `string` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: 10-character shapefile field name holding confidence as free text rather than a code, from an older source layer. Measured value where populated: 'To be evaluated' (3 rows); null otherwise. |
| `Field_Vali` | `string` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: 10-character shapefile field name holding field-validation status as free text. Measured value where populated: 'Not yet field validated' (3 rows); null otherwise. |
| `Water_Stat` | `string` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: 10-character shapefile field name holding water-status text. Measured: empty string on the 3 rows where the paired truncated columns are populated; null otherwise. |
| `SenorID_ol` | `string` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: 10-character shapefile field name paired with SenorID_old. Measured: null on all 45 rows. |
| `bbox` | `struct` | Bounding box of the geometry (xmin, ymin, xmax, ymax), added for spatial filtering. |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`Water_Class` ([table:columns.Water_Class](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json)):

- `0`: Archive Water Extent / Pre-Flood Water
- `1`: Flood Water
- `2`: Satellite Detected Water / Possible Saturated Soil
- `3`: Probable Flash Flood-Affected Land
- `4`: Aquaculture
- `5`: Possible Saturated, wet soil
- `6`: Tsunami-Affected Land
- `7`: Maximum Satellite Observed Water (Cumulative)
- `8`: Swamp / Marsh / Mangrove
- `9`: Snow Cover

`Confidence_ID` ([table:columns.Confidence_ID](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json)):

- `1`: Very High
- `2`: Medium
- `3`: Uncertain
- `4`: To Be Evaluated

`Field_Validation` ([table:columns.Field_Validation](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json)):

- `0`: Not yet field validated
- `1`: Validated (correct)
- `2`: Validated (not correct)
- `3`: Site Not Identified in Image

`Water_StatusID` ([table:columns.Water_StatusID](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json)):

- `1`: New Water / Water Increase
- `2`: No water change / Static Level
- `3`: No water / Water levels decreased

`SenorID_old` ([table:columns.SenorID_old](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json)):

- `1`: MODIS
- `2`: ASAR WSM
- `3`: ASAR IMP
- `4`: Radarsat
- `5`: DMC
- `6`: SPOT5
- `7`: ALOS Palsar WB1
- `8`: ASAR APP

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `huge-geometries`, `timestamptz`, `few-rows`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- 44 of the 45 geometries fail `ST_IsValid` in DuckDB 2.0.1. The data is published exactly as UNOSAT wrote it; nothing was repaired. A predicate or an overlay over these polygons may error or may return a wrong answer, and `ST_MakeValid` on a 13 MB multipolygon is not cheap.
- Three columns are NULL on all 45 rows: `Confidence_ID`, `Water_StatusID` and `SenorID_old`. Each has a published code domain, quoted in the schema, and none of their codes occurs in this slice. The documentation is real and the data is empty.
- `Sensor_ID` and `StaffID` are VARCHAR columns that hold a code on some rows and a label on others. 42 of the rows carry `Sensor_ID` values `42` or `44`, whose `Sensor_ID_label` reads Sentinel-1 or Sentinel-2; the other 3 carry the string `Sentinel-2` in `Sensor_ID` itself and have no label. `StaffID` is `219` on 42 rows and `SS` on 3. Casting either column to a number fails on part of the table.
- `Field_Validation` is `0` on all 45 rows, which the schema's domain and `Field_Validation_label` both read as "Not yet field validated". Nothing here was checked on the ground.
- `Water_Class` is populated on 42 rows, all of them code 1, "Flood Water". The other 3 rows carry their classification in `Water_Clas`, the ten-character ArcGIS shapefile truncation of the same name, and its value "Reference Water" does not appear in the published `Water_Class` domain at all. That is a schema mismatch inherited from merging layers of different vintages, not a conversion error.
- Six column names are truncated twins of longer ones (`Water_Clas`, `Sensor_Dat`, `Confidence`, `Field_Vali`, `Water_Stat`, `SenorID_ol`). A reader matching columns by prefix will confuse them.
- `Area_m2`, `Area_ha`, `SHAPE_Length` and `SHAPE_Area` were computed upstream in whatever projection the source layer used, not from this table's CRS84 geometry.

## Suggested uses

- Testing a reader against very few rows holding very large geometries, and against invalid geometry it did not expect.
- Exercising `timestamptz` handling, which no other table here does.
- Looking at what a rapid-mapping product actually contains: merged layers, partly empty code columns, duplicated column names.

## Uses this data does not support

- Humanitarian or operational decisions. This is a mirror of a 2025 rapid mapping product, kept here as a format test; UNOSAT and HDX are where to get it with its own documentation and any corrections.
- Area statistics by summing `Area_ha` or the geometry. The same ground is mapped on several dates and in several layers.
- Spatial overlay without handling invalid geometry. 44 of 45 polygons fail `ST_IsValid`.

## Sources

- [UNOSAT, UNITAR](https://unosat.org)
- [The HDX dataset for the Punjab flood extent, 10 July 2025](https://data.humdata.org/dataset/satellite-detected-flood-extent-in-punjab-province-pakistan-10-july-2025). One of the five HDX datasets merged here. HDX returned HTTP 403 to automated fetches, so the licence was corroborated through the source catalog's own citation rather than from this page.
- [CC-BY-SA, as the collection's licence link defines it](https://opendefinition.org/licenses/cc-by-sa/)
- [The source collection this table was converted from](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json). Carries the geodatabase code domains quoted in the schema.

<!-- claim-check: No row populates both Water_Class and its truncated twin Water_Clas.
SELECT "OBJECTID", source_layer
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/table')
WHERE "Water_Class" IS NOT NULL AND "Water_Clas" IS NOT NULL;
-->
