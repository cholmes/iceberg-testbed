# Water extent: Flood, Pakistan, 30 June 2025 (FL20250630PAK)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/unosat-pakistan-flood-2025/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

45 rows. Produced by [United Nations Satellite Centre (UNOSAT), UNITAR](https://unosat.org). The data covers 2025-07-03 to 2025-08-01; the current snapshot was committed 2026-12-03.

**Licence:** `other`. The [publisher's own terms](https://opendefinition.org/licenses/cc-by-sa/) are the licence. The catalog field is `other`, which is not a valid SPDX identifier. The collection's licence link points at the CC-BY-SA definition and HDX lists these datasets as CC-BY-SA; the HDX pages themselves refuse automated fetches, so this is corroborated through the source catalog's citation rather than from a page opened here.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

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

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `OBJECTID` | `long` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: The mirror's own collection.json carries no description for this column (it is a 10-character-truncated shapefile-era duplicate of a longer-named column, e.g. Water_Clas instead of Water_Class). Meaning inferred from the longer column it pairs with and from the data; not separately documented by the publisher. | [table:columns.OBJECTID](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Water_Class` | `int` | Coded value. The source geodatabase domain gives: 0 = Archive Water Extent / Pre-Flood Water; 1 = Flood Water; 2 = Satellite Detected Water / Possible Saturated Soil; 3 = Probable Flash Flood-Affected Land; 4 = Aquaculture; 5 = Possible Satuated, wet soil; 6 = Tsunami-Affected Land; 7 = Maximum Satellite Observed Water (Cumulative); 8 = Swamp / Marsh / Mangrove; 9 = Snow Cover. The decoded text is in `Water_Class_label`. | [table:columns.Water_Class](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Sensor_ID` | `string` | Coded value. The source geodatabase domain gives dozens of satellite names keyed by integer code (1 = WorldView-1 ... 63 = BlackSky, and more). The decoded text is in `Sensor_ID_label`. | [table:columns.Sensor_ID](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Sensor_Date` | `timestamptz` | Acquisition date of the satellite image the feature was mapped from. | [table:columns.Sensor_Date](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Confidence_ID` | `int` | Coded value. The source geodatabase domain gives: 1 = Very High; 2 = Medium; 3 = Uncertain; 4 = To Be Evaluated. The decoded text is in `Confidence_ID_label`. | [table:columns.Confidence_ID](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Field_Validation` | `int` | Coded value. The source geodatabase domain gives: 0 = Not yet field validated; 1 = Validated (correct); 2 = Validated (not correct); 3 = Site Not Identified in Image. The decoded text is in `Field_Validation_label`. | [table:columns.Field_Validation](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Water_StatusID` | `int` | Coded value. The source geodatabase domain gives: 1 = New Water / Water Increase; 2 = No water change / Static Level; 3 = No water / Water levels decreased. The decoded text is in `Water_StatusID_label`. | [table:columns.Water_StatusID](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Notes` | `string` | Free-text notes by the analyst. | [table:columns.Notes](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Area_m2` | `double` | Area in square metres, as UNOSAT computed it. | [table:columns.Area_m2](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Area_ha` | `double` | Area in hectares, as UNOSAT computed it. | [table:columns.Area_ha](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `SenorID_old` | `int` | Coded value. The source geodatabase domain gives: 1 = MODIS; 2 = ASAR WSM; 3 = ASAR IMP; 4 = Radarsat; 5 = DMC; 6 = SPOT5; 7 = ALOS Palsar WB1; 8 = ASAR APP. The decoded text is in `SenorID_old_label`. | [table:columns.SenorID_old](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `SHAPE_Length` | `double` | Computed by ArcGIS in the units of the source layer's CRS (degrees for EPSG:4326), so it is not a metric measure. | [table:columns.SHAPE_Length](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `SHAPE_Area` | `double` | Computed by ArcGIS in the units of the source layer's CRS (degrees for EPSG:4326), so it is not a metric measure. | [table:columns.SHAPE_Area](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `StaffID` | `string` | Coded value. The source geodatabase domain gives staff initials keyed by integer code (11 = EB ... 1000 = Unknown). The decoded text is in `StaffID_label`. | [table:columns.StaffID](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `EventCode` | `string` | UNOSAT event code (or a Copernicus EMSR id), as recorded on the feature. It does not always equal the code of the event subcatalog. | [table:columns.EventCode](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Confidence_ID_label` | `string` | `Confidence_ID` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. | [table:columns.Confidence_ID_label](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Field_Validation_label` | `string` | `Field_Validation` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. | [table:columns.Field_Validation_label](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `SenorID_old_label` | `string` | `SenorID_old` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. | [table:columns.SenorID_old_label](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Sensor_ID_label` | `string` | `Sensor_ID` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. | [table:columns.Sensor_ID_label](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `StaffID_label` | `string` | `StaffID` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. | [table:columns.StaffID_label](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Water_Class_label` | `string` | `Water_Class` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. | [table:columns.Water_Class_label](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Water_StatusID_label` | `string` | `Water_StatusID` decoded with the coded-value domain of the source geodatabase. Null where the source had no domain or the code is not in it. | [table:columns.Water_StatusID_label](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `geometry` | `geometry(OGC:CRS84)` | Feature geometry, as UNOSAT published it (not repaired). | [table:columns.geometry](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `source_layer` | `string` | Name of the layer in the source file that this row came from. | [table:columns.source_layer](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `source_file` | `string` | Name of the file downloaded from HDX that this row came from. | [table:columns.source_file](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Water_Clas` | `string` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: 10-character shapefile field name for the same concept as Water_Class, from a different, older source layer. Measured values in this table: null (42 rows), 'Reference Water' (3 rows) -- 'Reference Water' is not in the Water_Class domain quoted in the mirror's documentation, so its meaning could not be confirmed against a published code list. | [table:columns.Water_Clas](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Sensor_Dat` | `timestamptz` | Acquisition date of the satellite image the feature was mapped from. | [table:columns.Sensor_Dat](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Confidence` | `string` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: 10-character shapefile field name holding confidence as free text rather than a code, from an older source layer. Measured value where populated: 'To be evaluated' (3 rows); null otherwise. | [table:columns.Confidence](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Field_Vali` | `string` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: 10-character shapefile field name holding field-validation status as free text. Measured value where populated: 'Not yet field validated' (3 rows); null otherwise. | [table:columns.Field_Vali](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `Water_Stat` | `string` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: 10-character shapefile field name holding water-status text. Measured: empty string on the 3 rows where the paired truncated columns are populated; null otherwise. | [table:columns.Water_Stat](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `SenorID_ol` | `string` | Shapefile-truncated counterpart of the longer-named column it pairs with (10-character field-name limit of the older source layer). Not confirmed: 10-character shapefile field name paired with SenorID_old. Measured: null on all 45 rows. | [table:columns.SenorID_ol](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |
| `bbox` | `struct` | Bounding box of the geometry (xmin, ymin, xmax, ymax), added for spatial filtering. | [table:columns.bbox](https://data.source.coop/portolan-mirrors/unosat/floods/2025/fl20250630pak/fl20250630pak-water-extent/collection.json) |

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
