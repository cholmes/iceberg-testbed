# NHDPlus HR flowline value-added attributes, hydrologic region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flowline-vaa/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The attributes that say where each flowline sits in the network: its stream order, how far upstream it is, how much land drains into it, how steep it is, and which reach is immediately above and below it.

1,871,527 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

## What this describes

A flowline on its own is a line with a name. What makes a drainage network usable is knowing, for each reach, what is upstream of it. NHDPlus computes that once, for the whole country, and stores it as these value-added attributes. `StreamOrde` is the Strahler order, so a 1 is a headwater; the highest in region 18 is 10, on the lower Sacramento. `TotDASqKm` is the total area draining to the downstream end of the reach, which is the number a hydrologist reaches for first. `HydroSeq` is a sort order with the property that a reach always has a higher value than everything downstream of it, which turns "walk the network" into "sort and scan".

None of it is mappable on its own. This table has no geometry; it joins to `nhd-flowline` one for one on `NHDPlusID`, and that is the join the group exists to demonstrate.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flowline-vaa/table/metadata/v1.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### How many reaches of each stream order

The placeholder rows are excluded, which is why the filter is there and not an afterthought.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "StreamOrde", count(*) AS flowlines
FROM hydro.nhdplus_hr.nhdplus_flowline_vaa
WHERE "StreamOrde" <> -9
GROUP BY 1
ORDER BY "StreamOrde" DESC
LIMIT 5;
```

Returns 5 rows; the first is StreamOrde = 10, flowlines = 127.

## Schema

42 columns and no geometry column: this table is mapped by joining it to one that has geometry.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `NHDPlusID` | `long` | The flowline this row of value-added attributes describes; joins one-to-one to nhd-flowline. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `StreamLeve` | `int` | Stream level: a measure of a flowline's position in the drainage hierarchy, with lower numbers for trunk streams. May be a temporary value; see Thinner/StreamOrde note. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `StreamOrde` | `int` | The modified Strahler stream order of this flowline (how many tributary confluences lie upstream). | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `StreamCalc` | `int` | A further modification of StreamOrde used for display and some calculations: StreamCalc differs from StreamOrde on minor paths of a divergence, where StreamOrde is held at the value of the divergence while StreamCalc is set lower. Not confirmed: 2,576 flowlines (StreamLeve=0, all other VPU-boundary attributes placeholder) carry temporary values here: the User's Guide explains that when a VPU is processed before its downstream VPU exists, several VAA fields are given temporary values pending a later national-release update; this release has not had that update applied. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `FromNode` | `long` | The NHDPlusID of the node at the upstream end of this flowline. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `ToNode` | `long` | The NHDPlusID of the node at the downstream end of this flowline. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `HydroSeq` | `long` | The hydrologic sequence number that places this flowline in hydrologic order: processing flowlines in ascending HydroSeq order moves from downstream to upstream, and descending moves upstream to downstream. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `LevelPathI` | `long` | The level-path identifier for this flowline: the HydroSeq of the most downstream flowline in the same level path (the unbranched trunk this flowline belongs to). May be a temporary value; see note. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `PathLength` | `double` | The distance downstream from this flowline to the end of its network, in kilometers. May be a temporary value; see note. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `TerminalPa` | `long` | The terminal-path identifier for this flowline: the HydroSeq of the terminal flowline of its drainage path. May be a temporary value; see note. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `ArbolateSu` | `double` | The arbolate sum: the total length of all digitized flowlines upstream from the downstream end of this flowline, in kilometers. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `Divergence` | `int` | Whether this flowline is on a divergence (a place where flow splits into more than one downstream path), and if so which path it is. | [Table 31 (Divergence domain)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `StartFlag` | `int` | Whether this flowline starts a headwater (has no flowline upstream of it). | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `TerminalFl` | `int` | Whether this flowline is the end of its network (has no flowline downstream of it). Matches exactly the 37,644 (of 37,674) rows where DnLevel=-1. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `UpLevelPat` | `long` | The level-path identifier of the main path immediately upstream of this flowline. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `UpHydroSeq` | `long` | The HydroSeq of the main-path flowline immediately upstream of this flowline. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `DnLevel` | `int` | The stream level of the flowline immediately downstream of this one on the main path. DnLevel=-1 marks a network end (there is no downstream flowline): confirmed here, 37,644 of the 37,674 rows with TerminalFl=1 are DnLevel=-1. May otherwise be a temporary value; see note. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `DnLevelPat` | `long` | The level-path identifier of the main-path flowline immediately downstream of this one. May be a temporary value; see note. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `DnHydroSeq` | `long` | The HydroSeq of the main-path flowline immediately downstream of this one. May be a temporary value; see note. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `DnMinorHyd` | `long` | The HydroSeq of a minor-path flowline immediately downstream of this one (at a divergence), when one exists. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `DnDrainCou` | `int` | The count of flowlines immediately downstream of this one (more than one at a divergence). May be a temporary value; see note. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `FromMeas` | `double` | The measure, as a percentage along the ReachCode's route (0 at the downstream end), at the upstream end of this flowline. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `ToMeas` | `double` | The measure, as a percentage along the ReachCode's route, at the downstream end of this flowline. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `ReachCode` | `string` | The 14-digit reach identifier of the flowline this VAA row belongs to, carried here as well as on nhd-flowline. | [NHD Data Dictionary — Feature Classes, ReachCode](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |
| `RtnDiv` | `int` | Whether one or more upstream divergences rejoin the network at the top of this flowline. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `Thinner` | `int` | A code reserved for thinning the flow network. Documented in the Guide as 'not in use'; the only non-null values here (-9, 2,576 rows) are the same VPU-boundary placeholder rows noted elsewhere in this table, and 1,868,951 rows are null. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `VPUIn` | `int` | Whether one or more flowlines from another VPU flow into this flowline. Almost always 0 within a single hydrologic region; only 2 of 1,871,527 rows here are 1, at the edges of region 18. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `VPUOut` | `int` | Whether this flowline flows out to another VPU. Almost always 0 within a single hydrologic region; only 4 of 1,871,527 rows here are 1. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `AreaSqKm` | `double` | The area of this flowline's own catchment, in square kilometers (the same value as nhdplus-catchment.AreaSqKm for its catchment, copied here for convenience). | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `TotDASqKm` | `double` | The total cumulative drainage area upstream of this flowline's downstream end, in square kilometers (Total Upstream Accumulation, not divergence-routed). | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `DivDASqKm` | `double` | The cumulative drainage area upstream of this flowline, in square kilometers, apportioned at divergences by the Divergence-Routed Accumulation method (so minor divergence paths that have not rejoined the network get a smaller share than TotDASqKm). | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `MaxElevRaw` | `double` | The unsmoothed elevation at the upstream end of this flowline, in centimeters. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `MinElevRaw` | `double` | The unsmoothed elevation at the downstream end of this flowline, in centimeters. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `MaxElevSmo` | `double` | The smoothed (hydrologically-conditioned, monotonically non-increasing downstream) elevation at the upstream end of this flowline, in centimeters. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `MinElevSmo` | `double` | The smoothed elevation at the downstream end of this flowline, in centimeters. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `Slope` | `double` | The slope of this flowline, computed from the smoothed elevations over SlopeLenKm; unitless (rise over run, not a percentage or degrees). | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `SlopeLenKm` | `double` | The flowline length actually used to calculate Slope, in kilometers; less than nhd-flowline.LengthKM when the flowline was trimmed during hydro-enforcement. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `ElevFixed` | `int` | Whether this flowline's downstream elevation was held fixed (not changed) during elevation smoothing. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `HWType` | `int` | For headwater flowlines (StartFlag=1) only, whether the headwater is real or an artifact of how the network was built; null for the 1,052,392 non-headwater rows, matching StartFlag=0 exactly. | [Table 31 (HeadwaterType domain)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `HWNodeSqKm` | `double` | The drainage area contributing to the headwater node of this flowline, in square kilometers. | [Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `StatusFlag` | `string` | A flag reserved for the NHDPlus HR production process. Every one of the 1,871,527 rows here is StatusFlag=A. | [Table 31 (StatusFlag domain)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `VPUID` | `string` | The NHDPlus HR vector-processing unit (VPU) this row was processed in; matches a wbd-hu4 HUC4 code (one of the ten HU4 units making up hydrologic region 18). | [NHD Data Dictionary — Feature Classes, VPUID](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes) |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`StreamOrde` ([Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `-9`: Placeholder: not yet computed for this flowline (2,576 rows here, all at VPU-processing boundaries; see note)

`StreamCalc` ([Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `-9`: Placeholder: not yet computed (2,576 rows here; see StreamOrde note)
- `0`: Flowline is a minor divergence path excluded from stream-order-based calculations (59,015 rows here)

`Divergence` ([Table 31 (Divergence domain)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: Not part of a divergence (1,807,013 rows here)
- `1`: Main path of a divergence (32,067 rows here)
- `2`: Minor path of a divergence (32,447 rows here)

`StartFlag` ([Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: Not a headwater start (1,052,361 rows here)
- `1`: Headwater start (819,166 rows here)

`TerminalFl` ([Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: Not a network end (1,833,853 rows here)
- `1`: Network end (37,674 rows here)

`RtnDiv` ([Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `-9`: Placeholder: not yet computed (2,576 rows here; see StreamOrde note)
- `0`: No returning divergence (1,841,665 rows here)
- `1`: One or more upstream divergences return here (27,286 rows here)

`VPUIn` ([Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: No VPU inflow (1,871,525 rows here)
- `1`: Has a VPU inflow (2 rows here)

`VPUOut` ([Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: No VPU outflow (1,871,523 rows here)
- `1`: Has a VPU outflow (4 rows here)

`ElevFixed` ([Table 16 (NHDPlusFlowlineVAA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: Not held stationary (1,055,006 rows here)
- `1`: Held stationary, unchanged by smoothing (813,945 rows here)

`HWType` ([Table 31 (HeadwaterType domain)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: Real headwater (819,135 rows here)
- `1`: Artificial headwater

`StatusFlag` ([Table 31 (StatusFlag domain)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `A`: Add
- `C`: Change
- `D`: Delete
- `N`: Not set

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `no-geometry`, `large`, `attribute-table`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- 2,576 of the 1,871,527 rows carry placeholder values across several columns at once: `StreamOrde`, `StreamCalc`, `RtnDiv` and `Thinner` are -9 and `StreamLeve` is 0. The User's Guide explains the mechanism (a processing unit finished before its downstream neighbour existed gets temporary values pending a national-release update) without ever stating the literal -9, which was found by querying this table. Filter them out before averaging anything.
- 71,538 flowlines have no row here at all.
- `DnLevel` is -1 on 37,644 of the 37,674 rows with `TerminalFl = 1`. The Guide documents `DnLevel` as the stream level of the downstream flowline and never states -1 as a terminal marker; this catalog publishes that reading as something measured rather than as a definition.
- `VPUIn` and `VPUOut` are 1 on only 2 and 4 rows respectively, because region 18's ten processing units were merged before publication. They mark the edge of the region, not the edges inside it.

## Sources

- [Moore and others, 2025, User's Guide for the NHDPlus HR, table 16 (NHDPlusFlowlineVAA)](https://doi.org/10.3133/sir20255031). Defines all 42 columns, and the temporary-value mechanism behind the placeholder rows.

<!-- claim-check: The placeholder rows are exactly the ones this README describes: every row with StreamOrde -9 also has StreamLeve 0.
SELECT "NHDPlusID", "StreamOrde", "StreamLeve"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flowline-vaa/table')
WHERE "StreamOrde" = -9 AND "StreamLeve" <> 0
LIMIT 5;
-->
