# Watershed Boundary Dataset HU12 subwatersheds, region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu12/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The finest level of the watershed hierarchy, the one that carries where each unit drains to, and the only WBD table here that shares an identifier with an NHDPlus table.

4,453 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

A twelve-digit hydrologic unit here has a median area of 76 square kilometres, small enough that a farm, a town or a reservoir sits inside one rather than spanning twenty. It is the level at which conservation programmes are targeted and at which a nutrient or sediment budget is usually computed.

What makes this table different from the five coarser ones is `ToHUC`: each subwatershed names the subwatershed it drains into. That turns the WBD from a nested classification into a network of its own, parallel to the flowline network in `nhdplus-flow` and much coarser. Where the two disagree is where a boundary has been drawn through terrain the flowlines do not resolve.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu12/table/metadata/b7998f48-49c3-4f96-8b85-fd4540bb8525.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### Where the subwatersheds drain to

The sentinels and the real codes in one count, which is the first thing to know before joining on `ToHUC`.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT CASE WHEN "ToHUC" IN ('OCEAN', 'CLOSED BASIN') THEN "ToHUC"
            ELSE 'a HUC12' END AS drains_to,
       count(*) AS subwatersheds
FROM hydro.nhdplus_hr.wbd_hu12
GROUP BY 1
ORDER BY subwatersheds DESC, 1;
```

Returns 3 rows; the first is drains_to = a HUC12, subwatersheds = 4236.

## Schema

22 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

Every description below was read from [www.usgs.gov: watershed-boundary-dataset-wbd-data-dictionary](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `TNMID` | `string` | A unique 38-character brace-wrapped GUID for this element in The National Map database. |
| `MetaSourceID` | `string` | The identifier of the WBD metadata record describing this feature's lineage; generated and assigned automatically, and shared by every feature that record covers rather than unique per feature. |
| `SourceDataDesc` | `string` | A free-text description of the base data used to update or change this polygon. |
| `SourceOriginator` | `string` | The agency that created the base data used to improve this polygon. |
| `SourceFeatureID` | `string` | A unique code identifying the parent feature if this polygon resulted from a split or merge of an earlier one. |
| `LoadDate` | `timestamp` | The date this record was loaded into the official USGS WBD database. |
| `NonContributingAreaAcres` | `double` | The drainage area, in acres, within this subwatershed that does not contribute surface-water runoff to its outlet (for example an internally-drained playa). 0 for most rows; non-zero for 161 of 4,453 here. |
| `NonContributingAreaSqKm` | `double` | The same noncontributing drainage area, in square kilometers. |
| `AreaSqKm` | `double` | The hydrologic unit's area, in square kilometers, including any noncontributing area, calculated from the polygon's intrinsic GIS area. |
| `AreaAcres` | `double` | The hydrologic unit's area, in acres, including any noncontributing area. |
| `GNIS_ID` | `int` | The GNIS feature-name identifier this hydrologic unit's name is drawn from, when it has one. |
| `Name` | `string` | The hydrologic unit's officially-recognized name, built from GNIS feature names following the WBD naming protocol. |
| `States` | `string` | The two-letter postal abbreviation(s) of the U.S. state(s), or bordering country, this hydrologic unit falls within or touches, comma-separated when more than one (for example CA,NV,OR or CA,MX). |
| `HUC12` | `string` | The unique 12-digit hydrologic unit code identifying this subwatershed. |
| `HUType` | `string` | The single-letter abbreviation for this subwatershed's type (same domain as wbd-hu10.HUType). |
| `HUMod` | `string` | Two-character abbreviation(s), comma-separated when more than one (most-to-least predominant), for a modification to natural overland flow affecting this subwatershed's boundary, or a special condition; 548 distinct combinations occur in this release. |
| `ToHUC` | `string` | The 12-digit HUC12 downstream of and receiving most of this subwatershed's flow, or one of three special values confirmed in this release's data: OCEAN, CLOSED BASIN (74 and 143 rows respectively), or (per the source) CANADA/MEXICO where applicable. |
| `Shape_Length` | `double` | The length of the feature's boundary or line as stored, in the units of its coordinate reference system (NAD83 geographic, so decimal degrees, not metres). |
| `Shape_Area` | `double` | The area of the polygon as stored, in the units of its coordinate reference system squared (NAD83 geographic, so square degrees, not square metres). |
| `NHDPlusID` | `long` | An NHDPlus-assigned identifier for this WBDHU12 polygon, distinct from a flowline's NHDPlusID and unique per row here. It is the identifier used when this HU12's minimum point or centroid is recorded as an 'SH' sink in nhdplus-sink: the 18 sinks with PurpCode=SH all carry an identifier from this column, and those 18 carry 15 distinct values, so they point at 15 of this release's 4,453 HU12 polygons. Not confirmed: Neither the NHD data dictionary nor the WBD data dictionary and TM 11-A3 define an NHDPlusID on a WBDHU12 feature. The NHDPlus HR User's Guide comes closest: its table 30 lists the SH purpose code against the WBD HU12 feature class, and its hydroenforcement step for a closed HU12 records the sink's FeatureID as the HU12 polygon's NHDPlusID. That the sinks' own NHDPlusID matches this column, and the counts above, were measured by querying the published tables. |
| `VPUID` | `string` | The NHDPlus HR vector-processing unit this WBDHU12 polygon is associated with, matching a wbd-hu4 HUC4 code; present on wbd-hu12 but not on wbd-hu2/4/6/8/10 in this release. Not confirmed: VPUID is documented generically for NHDPlus HR feature classes, but neither the User's Guide nor the WBD documentation says WBDHU12 (a WBD, not NHDPlus, feature class) carries it; likely added by the NHDPlus HR production process when WBDHU12 is distributed inside the HU4 geodatabase. |
| `geometry` | `geometry(EPSG:4269)` | The feature's multipolygon geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. |

`HUType`, `HUMod`: read from [pubs.usgs.gov: tm11-a3_5ed.pdf](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_5ed.pdf).

`ToHUC`: read from [pubs.usgs.gov: tm11-a3_1ed.pdf](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf).

`Shape_Length`, `Shape_Area`, `VPUID`: read from [www.usgs.gov: national-hydrography-dataset-nhd-data-dictionary-feature-classes](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes).

`NHDPlusID`, `geometry`: read from the data, and the query is below.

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

`ToHUC` ([Section 6.2.11, 12-Digit Hydrologic Unit Code of Downstream Subwatershed (HU_12_DS)](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf)):

- `CANADA`: Drains into Canada (documented in the source; not observed in this California-only region)
- `CLOSED BASIN`: Internally drained, no downstream subwatershed (143 rows here)
- `MEXICO`: Drains into Mexico (documented in the source; not observed in this California-only region)
- `OCEAN`: Drains to the ocean or Gulf of Mexico (74 rows here)

### Columns read from the data

No page opened defines these; the query beside each one is where its description comes from.

`NHDPlusID`: Measured against the published tables: the identifier is unique per row, matches no nhd-flowline NHDPlusID, and matches exactly the 18 nhdplus-sink rows whose PurpCode is SH, which the NHDPlus HR User's Guide (SIR 2025-5031, table 30) defines as the HU12 polygon's minimum point or centroid.

```text
SELECT count(*) AS hu12_matching_sh_sinks FROM hydro.nhdplus_hr.wbd_hu12 w JOIN hydro.nhdplus_hr.nhdplus_sink s ON s."NHDPlusID" = w."NHDPlusID" WHERE s."PurpCode" = 'SH'
```

`geometry`: Measured: DESCRIBE against the published table gives the column name and geometry(EPSG:4269); the rename from the source's Shape/SHAPE and the forcing to 2D are this repository's own, in scripts/prepare_hydro.py.

```text
SELECT column_name, column_type FROM (DESCRIBE hydro.nhdplus_hr.wbd_hu12) WHERE column_name = 'geometry'
```

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `medium`, `watershed-boundary`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- `ToHUC` is not always a HUC12. 74 rows carry `OCEAN` and 143 carry `CLOSED BASIN`. TM 11-A3 also documents `CANADA` and `MEXICO`, which do not occur in this California-only region. A join on `ToHUC` has to exclude the sentinels or it silently drops the coast and the closed basins, which is most of what is hydrologically interesting here.
- `NHDPlusID` on this table is not defined in the WBD data dictionary or in TM 11-A3. The NHDPlus HR User's Guide comes closest: its table 30 lists the `SH` purpose code against the WBD HU12 feature class, and its hydroenforcement steps record a sink's `FeatureID` as the HU12 polygon's `NHDPlusID`. In this release the sinks' `FeatureID` matches no row here, so the join that works is `NHDPlusID` to `NHDPlusID`, which was found by running it rather than read anywhere.
- `HUMod` carries the same `AW` token as `wbd-hu10`: "artificial waterway", added by the fifth edition of TM 11-A3, alongside codes the same edition retired into it. The schema table says which is which.
- `NonContributingAreaSqKm` is the part of the unit that does not drain to the outlet. Subtracting it from `AreaSqKm` gives the contributing area, and ignoring it overstates the drainage of every closed-basin unit.

## Suggested uses

- Working at the scale conservation programmes and nutrient budgets use, and following `ToHUC` as a coarse drainage network.
- Joining to `nhdplus-sink` on `NHDPlusID` for the subwatersheds that are also sink reference points.

## Uses this data does not support

- Joining on `ToHUC` without excluding `OCEAN` and `CLOSED BASIN`. That silently drops the coast and the closed basins.
- Reading `AreaSqKm` as drainage area. Subtract `NonContributingAreaSqKm` first.

## Sources

- [USGS Techniques and Methods 11-A3, federal guidelines for the WBD](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf). Documents ToHUC and its OCEAN, CLOSED BASIN, CANADA and MEXICO values.
- [Moore and others, 2025, User's Guide for the NHDPlus HR, table 30](https://doi.org/10.3133/sir20255031). Defines the SH purpose code as the HU12 polygon's minimum point or centroid.
- [Watershed Boundary Dataset Data Dictionary](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary). Defines the NonContributingArea columns.

<!-- claim-check: Every nhdplus-sink row that matches a wbd-hu12 NHDPlusID has PurpCode SH, which is what that identifier means here.
SELECT s."NHDPlusID", s."PurpCode"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-sink/table') s
JOIN iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu12/table') w
  ON w."NHDPlusID" = s."NHDPlusID"
WHERE s."PurpCode" <> 'SH';
-->

<!-- claim-check: The 18 SH sinks carry 15 distinct NHDPlusID values, and those point at 15 of the 4,453 subwatersheds here.
SELECT count(*) AS sh_sinks,
       count(DISTINCT s."NHDPlusID") AS distinct_ids
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-sink/table') s
WHERE s."PurpCode" = 'SH'
HAVING sh_sinks <> 18 OR distinct_ids <> 15;
-->

<!-- claim-check: The median published area of a subwatershed here is 76 square kilometres.
SELECT round(median("AreaSqKm")) AS median_sq_km
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu12/table')
HAVING median_sq_km <> 76;
-->

<!-- claim-check: No NHDPlusID in this table is a flowline NHDPlusID.
SELECT w."NHDPlusID"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu12/table') w
WHERE w."NHDPlusID" IN (
  SELECT "NHDPlusID"
  FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/table')
)
LIMIT 5;
-->
