# Watershed Boundary Dataset HU10 watersheds, region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu10/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The first level that carries the two WBD classification fields: `HUType`, what kind of hydrologic unit this is, and `HUMod`, what has been done to its boundary.

1,024 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

## What this describes

Below the subbasin, the hierarchy stops being a tidy subdivision of rivers. A ten-digit unit can be a standard drainage, but it can also be a closed basin with no outlet, a frontal unit draining straight to the coast, an island, or a stretch of water itself. `HUType` is the field that says which, and in a state with as much interior drainage and as much coastline as California the mixture is not incidental.

`HUMod` is the more interesting one. It records that the natural overland flow of a unit has been altered, and by what: a canal, a diversion, a levee, groundwater pumping. In the Central Valley that field is close to a map of irrigated agriculture.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu10/table/metadata/dea675ca-8683-4492-9e4e-dd9b8e6f2995.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### What kinds of hydrologic unit these are

`HUType` decoded by the WBD guideline: S standard, C closed basin, F frontal, W water, I island, M multiple outlet, U unclassified, D drains to another unit.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "HUType", count(*) AS watersheds
FROM hydro.nhdplus_hr.wbd_hu10
GROUP BY 1
ORDER BY watersheds DESC
LIMIT 5;
```

Returns 5 rows; the first is HUType = S, watersheds = 832.

## Schema

17 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `TNMID` | `string` | A unique 40-character identifier for this element in The National Map database. | [WBD Data Dictionary, TNMID](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `MetaSourceID` | `string` | A unique identifier linking this feature to the WBD metadata tables; generated and assigned automatically. | [WBD Data Dictionary, MetaSourceID](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `SourceDataDesc` | `string` | A free-text description of the base data used to update or change this polygon. | [WBD Data Dictionary, SourceDataDesc](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `SourceOriginator` | `string` | The agency that created the base data used to improve this polygon. | [WBD Data Dictionary, SourceOriginator](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `SourceFeatureID` | `string` | A unique code identifying the parent feature if this polygon resulted from a split or merge of an earlier one. | [WBD Data Dictionary, SourceFeatureID](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `LoadDate` | `timestamp` | The date this record was loaded into the official USGS WBD database. | [WBD Data Dictionary, LoadDate](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `AreaSqKm` | `double` | The hydrologic unit's area, in square kilometers, including any noncontributing area, calculated from the polygon's intrinsic GIS area. | [WBD Data Dictionary, AreaSqKm](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `AreaAcres` | `double` | The hydrologic unit's area, in acres, including any noncontributing area. | [WBD Data Dictionary, AreaAcres](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `GNIS_ID` | `int` | The GNIS feature-name identifier this hydrologic unit's name is drawn from, when it has one. | [WBD Data Dictionary, GNIS_ID](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `Name` | `string` | The hydrologic unit's officially-recognized name, built from GNIS feature names following the WBD naming protocol. | [WBD Data Dictionary, Name](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `States` | `string` | The two-letter postal abbreviation(s) of the U.S. state(s), or bordering country, this hydrologic unit falls within or touches, comma-separated when more than one (for example CA,NV,OR or CA,MX). | [WBD Data Dictionary, States](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `HUC10` | `string` | The unique 10-digit hydrologic unit code identifying this watershed. | [WBD Data Dictionary, HUC10](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `HUType` | `string` | The single-letter abbreviation for this watershed's type. | [Section 6.2.10, Watershed Type (HU_10_TYPE)](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf) |
| `HUMod` | `string` | Two-character abbreviation(s), comma-separated when more than one, for either a modification to natural overland flow that alters this watershed's boundary, or a special condition noted on it. Not confirmed: The code 'AW' occurs in this release's data (for example 'AW,NC') but is not in the 27-code domain list given in TM 11-A3 1st edition, the only edition available to check against; TM 11-A3 itself warns that 'previous versions of this guideline did not provide the same number of modification choices', so AW is plausibly a code added in a later edition that was not located. Left undecoded rather than guessed. | [Section 6.2.9, Watershed Modifications (HU_10_MOD)](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf) |
| `Shape_Length` | `double` | The length of the feature's boundary or line as stored, in the units of its coordinate reference system (NAD83 geographic, so decimal degrees, not metres). | [NHD Data Dictionary — Feature Classes, Shape_Length](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `Shape_Area` | `double` | The area of the polygon as stored, in the units of its coordinate reference system squared (NAD83 geographic, so square degrees, not square metres). | [NHD Data Dictionary — Feature Classes, Shape_Area](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `geometry` | `geometry(EPSG:4269)` | The feature's multipolygon geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. | measured, see below |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`HUType` ([Section 6.2.10, Watershed Type (HU_10_TYPE)](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf)):

- `C`: Closed Basin: a drainage area that is 100 percent noncontributing (all surface flow is internal)
- `F`: Frontal: an area along a coastline with more than one outlet
- `I`: Island: one or more islands and adjacent water
- `M`: Multiple Outlet: an area with more than one natural outlet (used only in rare instances)
- `S`: Standard: drainage flowing to a single outlet point, excluding noncontributing areas
- `U`: Unclassified: does not fit any other type
- `W`: Water: predominantly water with adjacent land (for example a lake, estuary or harbor)

`HUMod` ([Section 6.2.9, Watershed Modifications (HU_10_MOD)](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf)):

- `AD`: Aqueduct
- `BC`: Barge Canal or Navigation Canal
- `CD`: Channel Diversion
- `DD`: Drainage Ditch
- `DM`: Dam
- `GC`: General Canal/Ditch
- `GF`: Ground-Water Flow (special condition)
- `GL`: Glacier (special condition)
- `ID`: Irrigation Ditch
- `IF`: Ice Field (special condition)
- `IT`: Interbasin Transfer (special condition)
- `KA`: Karst (special condition)
- `LE`: Levee
- `MA`: Mining Activity
- `NC`: Noncontributing Area (special condition)
- `NM`: No Modifications
- `OC`: Overflow Channel or Flume
- `OF`: Overbank Flow (special condition)
- `OT`: Other
- `PD`: Pipe Diversion
- `PS`: Pumping Station
- `RS`: Reservoir
- `SC`: Stormwater Canal or Drainage Canal
- `SD`: Stormwater Ditch
- `SI`: Siphon
- `TF`: Transportation Feature
- `UA`: Urban Area

### Columns read from the data

No page opened defines these; the query beside each one is where its description comes from.

`geometry`: Measured: DESCRIBE against the published table gives the column name and geometry(EPSG:4269); the rename from the source's Shape/SHAPE and the forcing to 2D are this repository's own, in scripts/prepare_hydro.py.

```text
SELECT column_name, column_type FROM (DESCRIBE hydro.nhdplus_hr.wbd_hu10) WHERE column_name = 'geometry'
```

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `small`, `watershed-boundary`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- `HUMod` contains the token `AW`, which is not among the 27 codes in USGS TM 11-A3 first edition, the only edition that could be located. TM 11-A3 warns that earlier versions of the guideline offered a different number of choices, so a later edition plausibly added it. This catalog leaves it undecoded rather than guessing.
- `GNIS_ID` is null on every row.
- 1,024 rows covering three regions, not California alone.

## Sources

- [USGS Techniques and Methods 11-A3, federal guidelines for the WBD](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf). Sections 6.2.9 to 6.2.14 hold the full HUType and HUMod domains, which neither the WBD data dictionary page nor the data model poster gives in full.
- [WBD 2.3.1 data model poster](https://d9-wret.s3.us-west-2.amazonaws.com/assets/palladium/production/s3fs-public/media/files/WBD_2.3.1_Model_Poster_01142022_ti2YGnV.pdf). Confirms the HUType letters independently of TM 11-A3.
