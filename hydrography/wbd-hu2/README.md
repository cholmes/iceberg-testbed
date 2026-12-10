# Watershed Boundary Dataset HU2 regions touching region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu2/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The coarsest level of the national watershed hierarchy, limited to the regions that region 18's downloads touch.

3 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

The Watershed Boundary Dataset splits the United States into nested drainage areas, each with a hydrologic unit code. Two digits is a region. This table holds the three a query over region 18 can run into: region 18 itself (California), plus 16 (Great Basin) and 17 (Pacific Northwest), which the HU4 geodatabases carry across the boundary.

Nothing joins to this table by identifier from the NHDPlus side. It is reached by taking the first two characters of any longer HUC, which is what makes the whole hierarchy work: a HUC12 contains its HUC10 contains its HUC8, all the way up, as string prefixes.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu2/table/metadata/193414e0-9123-4315-b594-c71837d7c97d.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### The three regions and the states they cover

Three rows. `States` is a comma-separated list, as the WBD publishes it.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "HUC2", "Name", "States", round("AreaAcres") AS area_acres
FROM hydro.nhdplus_hr.wbd_hu2
ORDER BY "HUC2";
```

Returns 3 rows; the first is HUC2 = 16, Name = Great Basin Region, States = CA,ID,NV,OR,UT,WY, area_acres = 90699698.0.

## Schema

15 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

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
| `HUC2` | `string` | The unique 2-digit hydrologic unit code identifying this region. |
| `Shape_Length` | `double` | The length of the feature's boundary or line as stored, in the units of its coordinate reference system (NAD83 geographic, so decimal degrees, not metres). |
| `Shape_Area` | `double` | The area of the polygon as stored, in the units of its coordinate reference system squared (NAD83 geographic, so square degrees, not square metres). |
| `geometry` | `geometry(EPSG:4269)` | The feature's multipolygon geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. |

`Shape_Length`, `Shape_Area`: read from [www.usgs.gov: national-hydrography-dataset-nhd-data-dictionary-feature-classes](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes).

`geometry`: read from the data, and the query is below.

### Columns read from the data

No page opened defines these; the query beside each one is where its description comes from.

`geometry`: Measured: DESCRIBE against the published table gives the column name and geometry(EPSG:4269); the rename from the source's Shape/SHAPE and the forcing to 2D are this repository's own, in scripts/prepare_hydro.py.

```text
SELECT column_name, column_type FROM (DESCRIBE hydro.nhdplus_hr.wbd_hu2) WHERE column_name = 'geometry'
```

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `tiny`, `watershed-boundary`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- The polygons are the whole regions, not the part inside California. The Pacific Northwest polygon in this table is 836,517 square kilometres, the figure the claim check below reads, and its drainage is the Columbia basin rather than anything in region 18. An area sum over this table is not the area of anything this catalog covers.
- Three rows is not a sample of the WBD. Use `wbd-hu8` or finer for any summary that is meant to describe region 18.

## Suggested uses

- Labelling a map by water resource region, and as the top of the prefix hierarchy the finer levels nest inside.
- Testing a reader on a three-row table with very large multipolygons.

## Uses this data does not support

- Treating the three rows as California. They are the three regions region 18's downloads reach into.
- Computing area from the polygon. `AreaSqKm` is the published figure and these coordinates are degrees.

## Sources

- [Watershed Boundary Dataset Data Dictionary](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary). Defines TNMID, the HUC columns, Name, States, AreaAcres and AreaSqKm.

<!-- claim-check: All three rows carry a distinct GNIS_ID, and no row of the five finer WBD levels carries one at all.
WITH here AS (
  SELECT count(*) AS rows_here,
         count("GNIS_ID") AS with_id,
         count(DISTINCT "GNIS_ID") AS distinct_ids
  FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu2/table')
), finer AS (
  SELECT count("GNIS_ID") AS populated FROM (
    SELECT "GNIS_ID" FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu4/table')
    UNION ALL SELECT "GNIS_ID" FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu6/table')
    UNION ALL SELECT "GNIS_ID" FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu8/table')
    UNION ALL SELECT "GNIS_ID" FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu10/table')
    UNION ALL SELECT "GNIS_ID" FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu12/table')
  )
)
SELECT * FROM here, finer
WHERE rows_here <> 3 OR with_id <> 3 OR distinct_ids <> 3 OR populated <> 0;
-->

<!-- claim-check: The Pacific Northwest polygon's published area is 836,517 square kilometres.
SELECT "HUC2", round("AreaSqKm") AS area_sq_km
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu2/table')
WHERE "HUC2" = '17' AND round("AreaSqKm") <> 836517;
-->
