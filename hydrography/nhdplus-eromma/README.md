# NHDPlus HR EROM mean annual flow estimates, hydrologic region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-eromma/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

Modelled mean annual streamflow and velocity for every in-network flowline, 1,871,527 of the 1,943,065, from the Enhanced Runoff Method, in six successive versions of the estimate.

1,871,527 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

Most of California's streams have never been gauged. EROM fills the gap by modelling: it takes a runoff surface, routes it down the network using the same flowline connections as `nhdplus-flow`, and adjusts the result where a real gauge exists. The output is a mean annual flow in cubic feet per second for every reach in the country, including the ones nobody has ever measured.

The letters in the column names are the six stages of that calculation, in order: `QAMA` from catchment runoff alone, `QBMA` after subtracting excess evapotranspiration, `QCMA` after a reference-gage regression, `QDMA` after transfers and withdrawals, `QEMA` after gage adjustment, and `QFMA` from a gage-sequestration run. The User's Guide names `QEMA` the recommended estimate for most uses and says `QFMA` should not be used in applications: it exists to measure how good `QEMA` is. The `V` columns are the matching velocities and the `QIncr` columns are the increment this reach's own catchment contributes rather than the total flowing through.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-eromma/table/metadata/v1.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### The five largest modelled mean annual flows

A scan of one column over 1.87 million rows, returning the reaches with the most water in them.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "NHDPlusID", round("QEMA", 1) AS mean_annual_cfs
FROM hydro.nhdplus_hr.nhdplus_eromma
ORDER BY "QEMA" DESC, "NHDPlusID"
LIMIT 5;
```

Returns 5 rows; the first is NHDPlusID = 50000900133268, mean_annual_cfs = 38838.1.

## Schema

28 columns and no geometry column: this table is mapped by joining it to one that has geometry.

Every description below was read from [pubs.usgs.gov: sir20255031.pdf](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `NHDPlusID` | `long` | The flowline this row of modeled runoff and streamflow estimates (EROM) describes: one row per in-network flowline, joining to nhd-flowline on NHDPlusID. A flowline with InNetwork=0 has no row here. |
| `QAMA` | `double` | Mean annual flow estimated from catchment runoff alone (EROM step 1, before any adjustment). |
| `VAMA` | `double` | Mean annual flow velocity corresponding to QAMA, from the Jobson (1996) method. |
| `QIncrAMA` | `double` | The incremental (this catchment's own) contribution to QAMA, before accumulation downstream. |
| `QBMA` | `double` | Mean annual flow after subtracting estimated losses to excess evapotranspiration from QAMA (EROM step 2). |
| `VBMA` | `double` | Mean annual flow velocity corresponding to QBMA. |
| `QIncrBMA` | `double` | The incremental contribution to QBMA from excess evapotranspiration losses in this catchment. |
| `QCMA` | `double` | Mean annual flow after a reference-gage regression adjustment applied to QBMA (EROM step 3). |
| `VCMA` | `double` | Mean annual flow velocity corresponding to QCMA. |
| `QIncrCMA` | `double` | The incremental adjustment to QCMA made by subtracting the upstream QCMA value. |
| `QDMA` | `double` | Mean annual flow after applying the NHDPlusAdditionRemoval table of transfers, withdrawals and augmentations to QCMA (EROM step 4). As of this release that table is empty nationwide, so QDMA equals QCMA everywhere. |
| `VDMA` | `double` | Mean annual flow velocity corresponding to QDMA. |
| `QIncrDMA` | `double` | The incremental contribution to QDMA from the (currently empty) addition/removal step. |
| `QEMA` | `double` | Mean annual flow after gage adjustment applied to QDMA (EROM step 5); the recommended 'best' NHDPlus HR mean annual flow estimate for most uses. |
| `VEMA` | `double` | Mean annual flow velocity corresponding to QEMA; the recommended 'best' NHDPlus HR mean annual velocity estimate. |
| `QIncrEMA` | `double` | The incremental contribution to QEMA from gage adjustment. |
| `QFMA` | `double` | Mean annual flow from the gage-sequestration step (EROM step 6), in which about 20 percent of gages are randomly withheld from gage adjustment to estimate the accuracy of QEMA; included for quality assurance only. The Guide explicitly says QFMA should not be used in applications. |
| `QIncrFMA` | `double` | The incremental contribution to QFMA from the gage-sequestration step. |
| `ArQNavMA` | `double` | The portion of NHDPlusFlowAR (addition/removal) mean annual flow not available for this flowline. |
| `PETMA` | `double` | Potential evapotranspiration for mean annual conditions, averaged over this flowline's catchment. |
| `QLossMA` | `double` | Mean annual flow lost to excess evapotranspiration within this flowline's catchment. |
| `QGAdjMA` | `double` | Flow adjusted to match an appropriate streamgage's measured flow. |
| `QGNavMA` | `double` | The mean annual flow adjustment not available for the relevant gage on this flowline. |
| `GageAdjMA` | `int` | Whether this flowline's mean annual flow estimates are gage-adjusted. |
| `AvgQAdjMA` | `double` | The gage-adjusted flow, pro-rated to the downstream end (bottom) of this flowline. |
| `GageIDMA` | `string` | The NWIS identifier of the streamgage used for gage adjustment on this flowline; null when none was used. |
| `GageQMA` | `double` | The mean annual flow calculated directly from the gage's measured flows at this flowline, when a gage is on it. |
| `VPUID` | `string` | The NHDPlus HR vector-processing unit (VPU) this row was processed in; matches a wbd-hu4 HUC4 code (one of the ten HU4 units making up hydrologic region 18). |

`VPUID`: read from [www.usgs.gov: national-hydrography-dataset-nhd-data-dictionary-feature-classes](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes).

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`GageAdjMA` ([Table 17 (NHDPlusEROMMA)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: Not gage-adjusted (1,858,548 rows here)
- `1`: Gage-adjusted (12,979 rows here)

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `no-geometry`, `large`, `attribute-table`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- These are modelled values, not measurements. A reach with no gauge anywhere near it carries the same column as a reach below a gauged dam, and nothing in the row says which. `GageAdjMA` and `GageIDMA` are where a gauge was used.
- Flow is in cubic feet per second and velocity in feet per second, which is what the model publishes. Nothing in this table is metric, unlike `AreaSqKm` and `LengthKM` elsewhere in the group.
- The estimate is mean annual. In a state where most of the runoff arrives in four months, the mean describes no month of the year.
- 71,538 flowlines have no row here, the same ones missing from `nhdplus-flowline-vaa`.

## Suggested uses

- Reading the modelled mean annual flow and velocity of a reach, and the model's own error estimate beside it.
- Joining flow to geometry through `nhd-flowline` for a discharge map.

## Uses this data does not support

- Using it as a gauge record. It is a model output; `GageAdjMA` says whether a gauge was even involved.
- Comparing `QEMA` across regions produced in different NHDPlus runs.

## Accuracy

The model publishes its own accuracy check as data. `QFMA` is the flow computed with about 20 percent of gages randomly withheld from the gage adjustment, which is how USGS estimates the error in `QEMA`; the difference between the two columns on a gaged reach is that estimate, per reach, in the table. `GageAdjMA` says whether a reach was gage-adjusted at all. No single accuracy figure is published for the region and none is derived here.

## Sources

- [Moore and others, 2025, User's Guide for the NHDPlus HR, table 17 (NHDPlusEROMMA)](https://doi.org/10.3133/sir20255031). Defines every Q, V and QIncr column and the stage each letter stands for.

<!-- claim-check: Every EROM row matches a flowline, and 71,538 flowlines have no EROM row.
WITH f AS (
  SELECT "NHDPlusID" FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/table')
), e AS (
  SELECT "NHDPlusID" FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-eromma/table')
)
SELECT (SELECT count(*) FROM e WHERE "NHDPlusID" NOT IN (SELECT "NHDPlusID" FROM f)) AS erom_without_flowline,
       (SELECT count(*) FROM f WHERE "NHDPlusID" NOT IN (SELECT "NHDPlusID" FROM e)) AS flowlines_without_erom
HAVING erom_without_flowline <> 0 OR flowlines_without_erom <> 71538;
-->
