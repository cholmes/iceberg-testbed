# NHDPlus HR sinks, hydrologic region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-sink/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Points where the flow network stops without reaching a flowline: a sinkhole, a closed basin floor, a place the mapping ends.

29,270 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

Most of a drainage network eventually reaches the sea. In the south east of region 18 much of it does not: the Amargosa drains into Death Valley, the Mojave into a dry lake, and smaller washes into their own basins. NHDPlus marks each of those terminations with a sink point, so that the flow-direction grid has somewhere to send the water and the catchment delineation has an outlet to work towards.

`PurpCode` says why a sink is there, and the mixture tells you something about the terrain: 27,302 are simply where the mapped network ends, 1,925 are playas, 17 are closed lakes, 3 are topographic depressions, and 18 are HU12 reference points, which are not hydrologic features at all but a processing device. The domain's karst-sinkhole code does not occur in region 18.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-sink/table/metadata/d76951b7-6bb3-4787-bbd1-d536fbe31140.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### Why each sink is there

One column, grouped over the whole table. The whole table is two row groups.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "PurpCode", count(*) AS sinks
FROM hydro.nhdplus_hr.nhdplus_sink
GROUP BY 1
ORDER BY sinks DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is PurpCode = SE, sinks = 27302.

## Schema

11 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

Every description below was read from [pubs.usgs.gov: sir20255031.pdf](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `NHDPlusID` | `long` | The identifier shared with the catchment the sink drains into, when one exists; not unique because a few sinks were assigned a duplicate NHDPlusID. |
| `GridCode` | `int` | A compacted numeric identifier of the sink's catchment, unique within its VPU (not nationally unique). |
| `PurpCode` | `string` | A 2-letter code describing why this point was created as a sink. |
| `FeatureID` | `double` | The identifier of the related feature named by SourceFC (for example a flowline's or waterbody's own identifier); stored as a double because it is copied directly from that feature's identifier field. |
| `SourceFC` | `string` | Which feature class FeatureID refers into. |
| `RPUID` | `string` | The raster-processing unit (a subdivision of the VPU used for the DEM/hydro-enforcement rasters) this sink was processed in. |
| `StatusFlag` | `string` | A flag reserved for the NHDPlus HR production process. Every one of the 29,270 sinks here is StatusFlag=N. |
| `Catchment` | `int` | Whether this sink feature receives its own catchment polygon. Every one of the 29,270 sinks here is Catchment=1. |
| `Burn` | `int` | Whether this sink feature was hydro-enforced (burned into the DEM used to derive flow direction). Every one of the 29,270 sinks here is Burn=1. |
| `VPUID` | `string` | The NHDPlus HR vector-processing unit (VPU) this row was processed in; matches a wbd-hu4 HUC4 code (one of the ten HU4 units making up hydrologic region 18). |
| `geometry` | `geometry(EPSG:4269)` | The feature's point geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. |

`VPUID`: read from [www.usgs.gov: national-hydrography-dataset-nhd-data-dictionary-feature-classes](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes).

`geometry`: read from the data, and the query is below.

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`PurpCode` ([Table 30 (Purpose code domains)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `SC`: NHDWaterbody closed lake (17 rows here)
- `SD`: Topographic depression (3 rows here)
- `SE`: Network end (27,302 rows here)
- `SH`: 12-digit hydrologic unit (HU12) polygon minimum point or centroid (18 rows here)
- `SO`: Other sink (5 rows here)
- `SP`: NHDWaterbody playa (1,925 rows here)

`SourceFC` ([Table 8 (NHDPlusSink)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `BurnWaterbody`: FeatureID refers to an NHDPlusBurnWaterbody feature (1,942 rows here)
- `NHDFlowline`: FeatureID refers to an NHDFlowline feature (27,302 rows here)
- `WBDHUC12 ElevMin`: FeatureID refers to a WBDHU12 polygon's minimum-elevation point (18 rows here)

`StatusFlag` ([Table 31 (StatusFlag domain)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `A`: Add
- `C`: Change
- `D`: Delete
- `N`: Not set

`Catchment` ([Table 8 (NHDPlusSink)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: No catchment
- `1`: Receives a catchment

`Burn` ([Table 8 (NHDPlusSink)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: Not hydro-enforced
- `1`: Hydro-enforced

### Columns read from the data

No page opened defines these; the query beside each one is where its description comes from.

`geometry`: Measured: DESCRIBE against the published table gives the column name and geometry(EPSG:4269); the rename from the source's Shape/SHAPE and the forcing to 2D are this repository's own, in scripts/prepare_hydro.py.

```text
SELECT column_name, column_type FROM (DESCRIBE hydro.nhdplus_hr.nhdplus_sink) WHERE column_name = 'geometry'
```

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `points`, `medium`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- A sink's catchment is in `nhdplus-catchment` with `SourceFC = 'NHDPlusSink'`, 1,865 rows. Joining this table to `nhd-flowline` on `NHDPlusID` matches 27,302 of the 29,270 sinks: every `PurpCode = 'SE'` sink carries the identifier of the flowline whose network ends there. The other 1,968, the playas, closed lakes, depressions and HU12 points, match no flowline. The claim check below is that split.
- `FeatureID` is stored as DOUBLE in the source and was left as DOUBLE here, unlike `NHDPlusID`, which was cast to BIGINT after checking every row. Comparing a `FeatureID` for equality is comparing floating point.
- This is region 18 only, so a sink here is a termination within California's hydrologic boundary, not necessarily a termination of the national network.

## Suggested uses

- Finding where NHDPlus HR decided surface water leaves the network: playas, closed basins, HU12 outlets.
- Joining to `wbd-hu12` on `NHDPlusID` for the 18 sinks that are HU12 reference points.

## Uses this data does not support

- Treating a sink as a physical feature. Most are a modelling decision recorded as a point, and `PurpCode` says which kind.
- Reading the flowline a sink joins to as the sink's outlet. Most sinks share an `NHDPlusID` with the flowline whose network ends there, but the sink is the termination, not a reach the water flows on into.

## Sources

- [Moore and others, 2025, User's Guide for the NHDPlus HR, tables 8 and 30](https://doi.org/10.3133/sir20255031). Table 8 is the NHDPlusSink feature class; table 30 is the PurpCode domain.

<!-- claim-check: 27,302 sinks carry a flowline's NHDPlusID and are exactly the SE sinks; the other 1,968 match no flowline.
WITH s AS (
  SELECT "NHDPlusID", "PurpCode" FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-sink/table')
), f AS (
  SELECT DISTINCT "NHDPlusID" FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/table')
), j AS (
  SELECT s."PurpCode" AS purpose, f."NHDPlusID" IS NOT NULL AS matched
  FROM s LEFT JOIN f USING ("NHDPlusID")
)
SELECT count(*) FILTER (WHERE matched) AS matched_sinks,
       count(*) FILTER (WHERE matched AND purpose <> 'SE') AS matched_not_se,
       count(*) FILTER (WHERE NOT matched AND purpose = 'SE') AS se_unmatched
FROM j
HAVING matched_sinks <> 27302 OR matched_not_se <> 0 OR se_unmatched <> 0;
-->
