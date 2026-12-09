# Watershed Boundary Dataset HU12 subwatersheds, region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu12/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The finest level of the watershed hierarchy, the one that carries where each unit drains to, and the only WBD table here that shares an identifier with an NHDPlus table.

4,453 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

## What this describes

A twelve-digit hydrologic unit is a few tens of square kilometres, small enough that a farm, a town or a reservoir sits inside one rather than spanning twenty. It is the level at which conservation programmes are targeted and at which a nutrient or sediment budget is usually computed.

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
ORDER BY subwatersheds DESC;
```

Returns 3 rows; the first is drains_to = a HUC12, subwatersheds = 4236.

## Schema

22 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `TNMID` | `string` | A unique 40-character identifier for this element in The National Map database. | [WBD Data Dictionary, TNMID](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `MetaSourceID` | `string` | A unique identifier linking this feature to the WBD metadata tables; generated and assigned automatically. | [WBD Data Dictionary, MetaSourceID](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `SourceDataDesc` | `string` | A free-text description of the base data used to update or change this polygon. | [WBD Data Dictionary, SourceDataDesc](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `SourceOriginator` | `string` | The agency that created the base data used to improve this polygon. | [WBD Data Dictionary, SourceOriginator](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `SourceFeatureID` | `string` | A unique code identifying the parent feature if this polygon resulted from a split or merge of an earlier one. | [WBD Data Dictionary, SourceFeatureID](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `LoadDate` | `timestamp` | The date this record was loaded into the official USGS WBD database. | [WBD Data Dictionary, LoadDate](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `NonContributingAreaAcres` | `double` | The drainage area, in acres, within this subwatershed that does not contribute surface-water runoff to its outlet (for example an internally-drained playa). 0 for most rows; non-zero for 161 of 4,453 here. | [WBD Data Dictionary, NonContributingAreaAcres](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `NonContributingAreaSqKm` | `double` | The same noncontributing drainage area, in square kilometers. | [WBD Data Dictionary, NonContributingAreaSqKm](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `AreaSqKm` | `double` | The hydrologic unit's area, in square kilometers, including any noncontributing area, calculated from the polygon's intrinsic GIS area. | [WBD Data Dictionary, AreaSqKm](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `AreaAcres` | `double` | The hydrologic unit's area, in acres, including any noncontributing area. | [WBD Data Dictionary, AreaAcres](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `GNIS_ID` | `int` | The GNIS feature-name identifier this hydrologic unit's name is drawn from, when it has one. | [WBD Data Dictionary, GNIS_ID](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `Name` | `string` | The hydrologic unit's officially-recognized name, built from GNIS feature names following the WBD naming protocol. | [WBD Data Dictionary, Name](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `States` | `string` | The two-letter postal abbreviation(s) of the U.S. state(s), or bordering country, this hydrologic unit falls within or touches, comma-separated when more than one (for example CA,NV,OR or CA,MX). | [WBD Data Dictionary, States](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `HUC12` | `string` | The unique 12-digit hydrologic unit code identifying this subwatershed. | [WBD Data Dictionary, HUC12](https://www.usgs.gov/ngp-standards-and-specifications/watershed-boundary-dataset-wbd-data-dictionary) |
| `HUType` | `string` | The single-letter abbreviation for this subwatershed's type (same domain as wbd-hu10.HUType). | [Section 6.2.14, Subwatershed Type (HU_12_TYPE)](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf) |
| `HUMod` | `string` | Two-character abbreviation(s), comma-separated when more than one (most-to-least predominant), for a modification to natural overland flow affecting this subwatershed's boundary, or a special condition; 548 distinct combinations occur in this release. Not confirmed: As with wbd-hu10.HUMod, the code 'AW' occurs in the data but is not in the TM 11-A3 1st-edition domain list; left undecoded rather than guessed. Other 2-letter tokens in the 548 combinations are all within the documented 27-code list above. | [Section 6.2.13, Subwatershed Modifications (HU_12_MOD)](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf) |
| `ToHUC` | `string` | The 12-digit HUC12 downstream of and receiving most of this subwatershed's flow, or one of three special values confirmed in this release's data: OCEAN, CLOSED BASIN (74 and 143 rows respectively), or (per the source) CANADA/MEXICO where applicable. | [Section 6.2.11, 12-Digit Hydrologic Unit Code of Downstream Subwatershed (HU_12_DS)](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf) |
| `Shape_Length` | `double` | The length of the feature's boundary or line as stored, in the units of its coordinate reference system (NAD83 geographic, so decimal degrees, not metres). | [NHD Data Dictionary — Feature Classes, Shape_Length](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `Shape_Area` | `double` | The area of the polygon as stored, in the units of its coordinate reference system squared (NAD83 geographic, so square degrees, not square metres). | [NHD Data Dictionary — Feature Classes, Shape_Area](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `NHDPlusID` | `long` | An NHDPlus-assigned identifier for this WBDHU12 polygon, distinct from a flowline's NHDPlusID and unique per row here. It is the identifier used when this HU12's minimum point or centroid is recorded as an 'SH' sink in nhdplus-sink: 18 of this release's 4,453 HU12 polygons have a matching nhdplus-sink row by this identifier, exactly the 18 sinks with PurpCode=SH. Not confirmed: This field is not documented in the NHDPlus HR User's Guide, the NHD data dictionary or the WBD data dictionary/TM 11-A3 — none of those sources mention an NHDPlusID on a WBDHU12 feature. The description above is derived entirely from querying the live tables (uniqueness, non-match to nhd-flowline, exact match to the 18 PurpCode=SH sinks) and from Table 30's definition of the SH purpose code. | measured, see below |
| `VPUID` | `string` | The NHDPlus HR vector-processing unit this WBDHU12 polygon is associated with, matching a wbd-hu4 HUC4 code; present on wbd-hu12 but not on wbd-hu2/4/6/8/10 in this release. Not confirmed: VPUID is documented generically for NHDPlus HR feature classes, but neither the User's Guide nor the WBD documentation says WBDHU12 (a WBD, not NHDPlus, feature class) carries it; likely added by the NHDPlus HR production process when WBDHU12 is distributed inside the HU4 geodatabase. | [NHD Data Dictionary — Feature Classes, VPUID (field reused here; its presence specifically on WBDHU12 is not called out in a source opened for this column)](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `geometry` | `geometry(EPSG:4269)` | The feature's multipolygon geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. | measured, see below |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`HUType` ([Section 6.2.14, Subwatershed Type (HU_12_TYPE)](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf)):

- `C`: Closed Basin
- `F`: Frontal
- `I`: Island
- `M`: Multiple Outlet
- `S`: Standard
- `U`: Unclassified
- `W`: Water

`HUMod` ([Section 6.2.13, Subwatershed Modifications (HU_12_MOD)](https://pubs.usgs.gov/tm/11/a3/pdf/tm11-a3_1ed.pdf)):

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
- `NHDPlusID` on this table is not documented by USGS anywhere checked: not the NHDPlus HR User's Guide, not the NHD data dictionary, not the WBD data dictionary, not TM 11-A3. What it is was worked out by querying the published tables, and the collection says so rather than asserting a definition.
- `HUMod` carries the same undocumented `AW` token as `wbd-hu10`.
- `NonContributingAreaSqKm` is the part of the unit that does not drain to the outlet. Subtracting it from `AreaSqKm` gives the contributing area, and ignoring it overstates the drainage of every closed-basin unit.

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
