# NHD area features, hydrologic region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-area/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Water that is too wide to draw as a line and is not a lake: braided channels, wide river beds, inundation areas, rapids, dam faces and the flats around them.

13,245 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

Where a river in the Central Valley spreads across a gravel bed hundreds of metres wide, a single line through the middle of it is a poor description. NHD draws those stretches as polygons instead and keeps the flowline through them as an artificial path. The same treatment covers features that are water-adjacent rather than water: the structure of a dam, a levee-protected inundation area, the wash below a rapid.

It is the smallest of the three NHD feature tables, smaller than `nhd-waterbody` and far smaller than `nhd-flowline`, and in practice it is consulted rather than analysed: a flowline that names an area feature in `WBArea_Permanent_Identifier` is telling a map renderer to draw the polygon and not the line.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-area/table/metadata/7078876c-bf0e-4d02-abbc-978ca475a6fb.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### What the area features are

Every row grouped by its decoded feature code. Two narrow columns move: column pruning leaves the geometry on the server.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT c."Description", count(*) AS features
FROM hydro.nhdplus_hr.nhd_area a
JOIN hydro.nhdplus_hr.nhd_fcode c ON c."FCode" = a."FCode"
GROUP BY 1
ORDER BY features DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is Description = Wash, features = 6232.

## Schema

15 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

Every description below was read from [www.usgs.gov: national-hydrography-dataset-nhd-data-dictionary-feature-classes](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `Permanent_Identifier` | `string` | USGS's globally-unique identifier for this areal water feature, stored as a brace-wrapped 38-character GUID on some rows and as a short numeric id on others; not unique here because features split across a VPU boundary share one identifier. |
| `FDate` | `timestamp` | The date USGS last modified this feature's attribution. |
| `Resolution` | `int` | The nominal source scale this feature was captured or maintained at. Every flowline, waterbody and area feature in this release is Resolution=2 (High), consistent with this being the NHD *High Resolution* product. |
| `GNIS_ID` | `string` | The permanent, unique number assigned by the Geographic Names Information System (GNIS) to the name applied to this feature, null when the feature has no GNIS name. |
| `GNIS_Name` | `string` | The GNIS-recognized proper name of this feature (for example a named creek, lake or canal), null when the feature has no official name. |
| `AreaSqKm` | `double` | The area feature's area, in square kilometers, based on an Albers Equal Area projection (not the geometry as delivered here). |
| `Elevation` | `double` | The feature's elevation, relative to the vertical datum used for the source DEM, null when not surveyed. Non-null on 160 of 13,245 rows: 159 InundationArea features and the single AreaToBeSubmerged feature. Not confirmed: Unit not stated on the domain page; not confirmed in a source opened for this column. |
| `FType` | `int` | The 3-digit feature-type group this area feature's FCode belongs to. |
| `FCode` | `int` | The 5-digit feature code classifying this area feature (for example a specific kind of stream, canal, pipeline, lake or reservoir). Decoded in full, including the attributes it implies (construction material, hydrographic category, and so on), by the nhd-fcode lookup table. |
| `VisibilityFilter` | `int` | The coarsest map scale at which USGS cartography still draws this feature; a larger number is a smaller-scale (more zoomed-out) map. 11,797 of 13,245 area features here are VisibilityFilter=0 (not evaluated). |
| `Shape_Length` | `double` | The length of the feature's boundary or line as stored, in the units of its coordinate reference system (NAD83 geographic, so decimal degrees, not metres). |
| `Shape_Area` | `double` | The area of the polygon as stored, in the units of its coordinate reference system squared (NAD83 geographic, so square degrees, not square metres). |
| `NHDPlusID` | `long` | The identifier shared with this area feature's NHDPlus HR record. |
| `VPUID` | `string` | The NHDPlus HR vector-processing unit (VPU) this row was processed in; matches a wbd-hu4 HUC4 code (one of the ten HU4 units making up hydrologic region 18). |
| `geometry` | `geometry(EPSG:4269)` | The feature's multipolygon geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. |

`Resolution`, `Elevation`, `FType`, `VisibilityFilter`: read from [www.usgs.gov: national-hydrography-dataset-nhd-data-dictionary-feature-domains](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains).

`geometry`: read from the data, and the query is below.

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`Resolution` ([NHD Data Dictionary — Feature Domains, Resolution domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `1`: Local (source scale finer than 1:12,000)
- `2`: High (source scale 1:24,000 to 1:12,000)
- `3`: Medium (source scale 1:100,000)

`FType` ([NHD Data Dictionary — Feature Domains, FType groups](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `307`: AreaToBeSubmerged
- `312`: BayInlet
- `318`: Bridge
- `336`: CanalDitch
- `343`: DamWeir
- `364`: Foreshore
- `398`: LockChamber
- `403`: InundationArea
- `431`: Rapids
- `445`: SeaOcean
- `455`: Spillway
- `460`: StreamRiver
- `461`: SubmergedStream
- `484`: Wash
- `485`: WaterIntakeOutflow
- `537`: AreaOfComplexChannels
- `568`: Levee

`VisibilityFilter` ([NHD Data Dictionary — Feature Domains, VisibilityFilter domain](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-domains)):

- `0`: Not evaluated (no visibility scale has been assigned)
- `100000`: Visible at 1:100,000 or larger scale
- `1000000`: Visible at 1:1,000,000 or larger scale
- `2000000`: Visible at 1:2,000,000 or larger scale
- `24000`: Visible at 1:24,000 or larger scale
- `250000`: Visible at 1:250,000 or larger scale
- `50000`: Visible at 1:50,000 or larger scale
- `500000`: Visible at 1:500,000 or larger scale
- `5000000`: Visible at 1:5,000,000 or larger scale

### Columns read from the data

No page opened defines these; the query beside each one is where its description comes from.

`geometry`: Measured: DESCRIBE against the published table gives the column name and geometry(EPSG:4269); the rename from the source's Shape/SHAPE and the forcing to 2D are this repository's own, in scripts/prepare_hydro.py.

```text
SELECT column_name, column_type FROM (DESCRIBE hydro.nhdplus_hr.nhd_area) WHERE column_name = 'geometry'
```

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `medium`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- 12 of the 13,245 geometries fail `ST_IsValid` in DuckDB 2.0.1, as published. Nothing was repaired.
- `Elevation` is non-null on 160 of the 13,245 rows: 159 controlled inundation areas, FCode 40309, whose own code text reads `Stage = Flood Elevation`, and the single area-to-be-submerged feature, FCode 30700. The column is empty for every other kind of area feature, and its unit is undocumented in any USGS page opened for it. The claim check below is the split.
- This table has no `AreaSqKm` worth trusting for small features: it is present, but these polygons are a mixture of water surface and structure, so an area sum over them is not a water-surface area.

## Suggested uses

- Mapping the areal extent of features that are lines elsewhere in NHD: wide river reaches, washes, dam structures, the ocean.
- Testing a reader on a small mixed-feature polygon table with 12 invalid geometries.

## Uses this data does not support

- Using it in place of `nhd-waterbody`. The two hold different feature kinds and overlap only in part; the feature codes say which.
- Summing areas to get water coverage. The Pacific Ocean polygon is in here and dominates any such sum.

## Sources

- [NHD Data Dictionary: feature classes (NHDArea)](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes)

<!-- claim-check: Elevation is non-null on 160 rows: 159 of FCode 40309 and one of 30700.
SELECT count(*) FILTER (WHERE "Elevation" IS NOT NULL) AS populated,
       count(*) FILTER (WHERE "Elevation" IS NOT NULL AND "FCode" = 40309) AS inundation,
       count(*) FILTER (WHERE "Elevation" IS NOT NULL AND "FCode" = 30700) AS submerged
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-area/table')
HAVING populated <> 160 OR inundation <> 159 OR submerged <> 1;
-->
