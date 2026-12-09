# NHDPlus HR flow network (flowline to flowline), hydrologic region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flow/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The network itself: one row per connection, saying which flowline flows into which.

2,726,386 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

## What this describes

Everything else in this group describes a piece of the drainage. This table describes the wiring. Each row is a directed edge from one reach to another, so a query that follows `ToNHDPID` repeatedly walks downstream, and one that follows `FromNHDPID` walks up. A reach with no upstream edge is a headwater and a reach with no downstream edge is an outlet, and the table marks both by putting 0 on the missing side rather than leaving the row out.

It has more rows than there are flowlines because a divergence has more than one downstream edge: where a river splits around an island or a distributary leaves the main stem, both paths are recorded.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flow/table/metadata/v1.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### Headwaters, outlets and edges

One pass over two columns answers all three: the rows with no upstream reach, the rows with no downstream reach, and the total.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT count(*) FILTER (WHERE "FromNHDPID" = 0) AS headwater_edges,
       count(*) FILTER (WHERE "ToNHDPID" = 0)   AS outlet_edges,
       count(*)                                 AS edges
FROM hydro.nhdplus_hr.nhdplus_flow;
```

Returns 1 row; the first is headwater_edges = 819166, outlet_edges = 35489, edges = 2726386.

## Schema

11 columns and no geometry column: this table is mapped by joining it to one that has geometry.

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `FromNHDPID` | `long` | The NHDPlusID of the upstream flowline for this edge of the flow network; 0 marks a headwater with no upstream flowline. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `ToNHDPID` | `long` | The NHDPlusID of the downstream flowline for this edge of the flow network; 0 marks an outlet with no downstream flowline. The Guide notes ToNHDPID/ToVPUID/ToPermID values may be missing or temporary pending the National Release. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `NodeNumber` | `double` | The identifier of the network node between the FromNHDPID and ToNHDPID flowlines. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `DeltaLevel` | `int` | The numeric difference in stream level between the upstream and downstream flowlines, documented as 'not reliable in divergences'. Every one of the 2,726,386 rows here is DeltaLevel=0. Not confirmed: All-0 confirmed by querying the live table; it is not clear from the Guide whether 0 here reflects genuine equal stream levels or an unpopulated field for this release. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `Direction` | `int` | The kind of connection this flow-network edge represents. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `GapDistKm` | `double` | The distance between the two flowlines, in kilometers, when a geometric gap exists between them; null or 0 when they connect directly. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `HasGeo` | `int` | Whether this connection is a plain geometric one or a 'nongeometric connection' (a tabular patch used to repair network connectivity where the geometry does not actually touch; see the Guide's figure 4). Every one of the 2,726,386 rows here is HasGeo=1, meaning no nongeometric-connection repairs are recorded for region 18 in this release. Not confirmed: The alias name IsGeometricConnection and the all-1 result in this region both support reading 1=geometric/no-gap; the Guide's own column comment ('Flag if a gap exists, 0=no, 1=yes') is worded ambiguously and could be read either way. Flagged for caution rather than treated as fully resolved. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `FromVPUID` | `string` | The VPUID of the upstream flowline. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `ToVPUID` | `string` | The VPUID of the downstream flowline; may be missing or temporary, per the Guide's note on ToNHDPID. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `FromPermID` | `string` | The Permanent_Identifier of the upstream flowline. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |
| `ToPermID` | `string` | The Permanent_Identifier of the downstream flowline; may be missing or temporary, per the Guide's note on ToNHDPID. | [Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf) |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`Direction` ([Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `709`: Within network (1,867,000 rows here)
- `712`: Network start (819,135 rows here)
- `713`: Network end (35,456 rows here)
- `714`: Nonflowing (4,795 rows here)

`HasGeo` ([Table 13 (NHDPlusFlow)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `0`: Gap exists (nongeometric connection)
- `1`: No gap (ordinary geometric connection)

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `no-geometry`, `large`, `attribute-table`, `network`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- `HasGeo` is 1 on every one of the 2,726,386 rows, and the Guide's own wording for it reads backwards from its alias. Whichever reading is right, region 18 records no nongeometric-connection repairs, so the column distinguishes nothing here. This catalog publishes the ambiguity rather than picking a reading.
- `DeltaLevel` is 0 on every row. The Guide documents the field as "not reliable in divergences" and does not say whether an unpopulated field should read as 0, so the all-zero result is published as measured rather than interpreted.
- There is no geometry here and no length. The distance between two connected reaches is `GapDistKm`, which is non-zero only where the connection bridges a gap.
- The network is cut at the region boundary. A reach whose upstream neighbour is in Oregon has a 0 on that side here, which is indistinguishable from a true headwater.

## Sources

- [Moore and others, 2025, User's Guide for the NHDPlus HR, table 13 (NHDPlusFlow)](https://doi.org/10.3133/sir20255031). Defines FromNHDPID, ToNHDPID, Direction, GapDistKm, DeltaLevel and HasGeo, and figure 4 shows what a nongeometric connection is.
