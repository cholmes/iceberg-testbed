# Watershed Boundary Dataset HU10 watersheds, region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu10/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The first level that carries the two WBD classification fields: `HUType`, what kind of hydrologic unit this is, and `HUMod`, what has been done to its boundary.

1,024 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

Below the subbasin, the hierarchy stops being a tidy subdivision of rivers. A ten-digit unit can be a standard drainage, but it can also be a closed basin with no outlet, a frontal unit draining straight to the coast, an island, or a stretch of water itself. `HUType` is the field that says which, and in a state with as much interior drainage and as much coastline as California the mixture is not incidental.

`HUMod` is the more interesting one. It records that the natural overland flow of a unit has been altered, and by what: a canal, a diversion, a levee, groundwater pumping. At this level it is populated on few units and only in two subregions; `wbd-hu12` is where it is populated throughout.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu10/table/metadata/dea675ca-8683-4492-9e4e-dd9b8e6f2995.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### What kinds of hydrologic unit these are

`HUType` decoded by table 5 of the current WBD guideline: S standard, F frontal, C closed, M multiple outlet, W water, I island, U urban, D indeterminant flow. The superseded first edition called `U` unclassified and had no `D`; the schema table in this README follows the current edition.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "HUType", count(*) AS watersheds
FROM hydro.nhdplus_hr.wbd_hu10
GROUP BY 1
ORDER BY watersheds DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is HUType = S, watersheds = 832.

## Schema

17 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

Every description below was read from [www.usgs.gov: watershed-boundary-dataset-wbd-data-dictionary](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `TNMID` | `string` | A unique 38-character brace-wrapped GUID for this element in The National Map database. |
| `MetaSourceID` | `string` | The identifier of the WBD metadata record describing this feature's lineage; generated and assigned automatically, and shared by every feature that record covers rather than unique per feature. |
| `SourceDataDesc` | `string` | A free-text description of the base data used to update or change this polygon. |
| `SourceOriginator` | `string` | The agency that created the base data used to improve this polygon. |
| `SourceFeatureID` | `string` | A unique code identifying the parent feature if this polygon resulted from a split or merge of an earlier one. |
| `LoadDate` | `timestamp` | The date this record was loaded into the official USGS WBD database. |
| `AreaSqKm` | `double` | The hydrologic unit's area, in square kilometers, including any noncontributing area, calculated from the polygon's intrinsic GIS area. |
| `AreaAcres` | `double` | The hydrologic unit's area, in acres, including any noncontributing area. |
| `GNIS_ID` | `int` | The GNIS feature-name identifier this hydrologic unit's name is drawn from, when it has one. |
| `Name` | `string` | The hydrologic unit's officially-recognized name, built from GNIS feature names following the WBD naming protocol. |
| `States` | `string` | The two-letter postal abbreviation(s) of the U.S. state(s), or bordering country, this hydrologic unit falls within or touches, comma-separated when more than one (for example CA,NV,OR or CA,MX). |
| `HUC10` | `string` | The unique 10-digit hydrologic unit code identifying this watershed. |
| `HUType` | `string` | The single-letter abbreviation for this watershed's type. |
| `HUMod` | `string` | Two-character abbreviation(s), comma-separated when more than one, for either a modification to natural overland flow that alters this watershed's boundary, or a special condition noted on it. |
| `Shape_Length` | `double` | The length of the feature's boundary or line as stored, in the units of its coordinate reference system (NAD83 geographic, so decimal degrees, not metres). |
| `Shape_Area` | `double` | The area of the polygon as stored, in the units of its coordinate reference system squared (NAD83 geographic, so square degrees, not square metres). |
| `geometry` | `geometry(EPSG:4269)` | The feature's multipolygon geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. |

`HUType`, `HUMod`: read from [pubs.usgs.gov: tm11-a3_5ed.pdf](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_5ed.pdf).

`Shape_Length`, `Shape_Area`: read from [www.usgs.gov: national-hydrography-dataset-nhd-data-dictionary-feature-classes](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes).

`geometry`: read from the data, and the query is below.

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`HUType` ([Table 5, hydrologic unit type domain](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_5ed.pdf)):

- `C`: Closed: an HU where no surface flow leaves through an outlet point
- `D`: Indeterminant flow: an HU in areas of complex terrain or hydrology where flow within and between units is uncertain or may change
- `F`: Frontal: an HU with more than one hydrologic feature discharging along the coastline of a lake, ocean, bay, playa or other receiving feature
- `I`: Island: an HU composed of one or more islands and adjacent water
- `M`: Multiple outlet: an HU with more than one natural outlet, for example an outlet on a stream with multiple channels
- `S`: Standard: an HU with drainage flowing to a single outlet point, excluding noncontributing areas
- `U`: Urban: an HU in urban areas that are altered by engineered surface and subsurface drainage systems
- `W`: Water: an HU that is predominantly water but may include small land areas, for example a lake, estuary or harbor

`HUMod` ([Table 6, polygon hydrologic unit modification codes](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_5ed.pdf)):

- `AD`: Aqueduct (retired into AW by the 5th edition; still present in this release)
- `AW`: Artificial waterway: a canal, ditch or drain transporting surface water that alters the natural flow out of the unit
- `BC`: Barge or navigation canal (retired into AW; still present)
- `CD`: Channel diversion (1st edition domain; still present)
- `DD`: Drainage ditch (retired into AW; still present)
- `DM`: Dam (1st edition polygon domain, and the current line domain; still present)
- `GC`: General canal or ditch (retired into AW; still present)
- `GF`: Groundwater or shallow subsurface flow: most of the runoff drains underground
- `GL`: Glacier
- `ID`: Irrigation ditch (retired into AW; still present)
- `IF`: Ice field
- `IT`: Interbasin transfer (retired into AW; still present)
- `KA`: Karst
- `LA`: Lava field
- `LE`: Levee (1st edition polygon domain, and the current line domain; still present)
- `MA`: Mining activity
- `NC`: Noncontributing area, for example a playa; groundwater flow excluded
- `NM`: No modifications
- `OC`: Overflow channel or flume
- `OF`: Overbank flow: the unit losing the flow and the unit receiving it both carry this code
- `OT`: Other (1st edition domain; still present)
- `PD`: Pipe diversion
- `PS`: Pumping station
- `RC`: Receiving: the unit receives diverted water
- `RS`: Reservoir
- `SC`: Stormwater or drainage canal (retired into AW)
- `SD`: Stormwater ditch (retired into AW; still present)
- `SI`: Siphon
- `TF`: Transportation feature (1st edition polygon domain, and the current line domain; still present)
- `UA`: Urban area: heavy modification of unit topography by urban development
- `WD`: Withdrawal: the unit water is diverted from

### Columns read from the data

No page opened defines these; the query beside each one is where its description comes from.

`geometry`: Measured: DESCRIBE against the published table gives the column name and geometry(EPSG:4269); the rename from the source's Shape/SHAPE and the forcing to 2D are this repository's own, in scripts/prepare_hydro.py.

```text
SELECT column_name, column_type FROM (DESCRIBE hydro.nhdplus_hr.wbd_hu10) WHERE column_name = 'geometry'
```

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `small`, `watershed-boundary`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- `HUMod` is populated on 32 of the 1,024 rows, all of them in HUC4 1807 and 1810, which the claim check below counts. No HU10 row in the Sacramento, San Joaquin or Tulare-Buena Vista subregions carries a modification code at all, so this level is not a map of where drainage has been altered. `wbd-hu12` is.
- `GNIS_ID` is null on every row.
- 1,024 rows covering three regions, not California alone.

## Suggested uses

- Finding the units whose natural drainage has been altered, and what kind of unit each one is.
- Testing a reader on a thousand-row polygon table with two coded columns, one of them multi-valued.

## Uses this data does not support

- Reading the codes against one edition of the guideline. This release mixes the current polygon domain with codes the current edition retired, and the schema table says which is which.
- Comparing `HUMod` with equality against a single code. The field is a comma-separated list.
- Reading `HUMod` here as a map of altered drainage. At this level it is populated in two subregions only.

## Sources

- [USGS Techniques and Methods 11-A3, 5th edition, federal standards for the WBD](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_5ed.pdf). Table 5 is the HUType domain and table 6 the polygon HUMod domain, including `AW` and the footnote listing the codes retired into it. This is the edition the USGS standards page links.
- [USGS Techniques and Methods 11-A3, 1st edition](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf). Where the retired codes this release still carries are defined, and the edition that called `U` unclassified rather than urban.
- [WBD 2.3.1 data model poster](https://d9-wret.s3.us-west-2.amazonaws.com/assets/palladium/production/s3fs-public/media/files/WBD_2.3.1_Model_Poster_01142022_ti2YGnV.pdf). Prints the HUType domain with its descriptions, which agrees with the fifth edition.

<!-- claim-check: HUMod is populated on 32 of the 1,024 rows, and every one of them is in HUC4 1807 or 1810.
SELECT count(*) FILTER (WHERE "HUMod" IS NOT NULL) AS populated,
       count(*) AS all_rows,
       count(*) FILTER (WHERE "HUMod" IS NOT NULL
                          AND substr("HUC10", 1, 4) NOT IN ('1807', '1810')) AS elsewhere
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu10/table')
HAVING populated <> 32 OR all_rows <> 1024 OR elsewhere <> 0;
-->

<!-- claim-check: GNIS_ID is null on every row of this table.
SELECT "HUC10"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu10/table')
WHERE "GNIS_ID" IS NOT NULL
LIMIT 5;
-->
