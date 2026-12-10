# NHDPlus HR catchments, hydrologic region 18 (California)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-catchment/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The piece of land that drains to each flowline, as a polygon. Together they tile region 18, summing to 421,954 square kilometres, so almost every square metre of California's surface belongs to the local drainage area of some reach, or, for 1,865 of them, of a sink point. That is what makes this the table a rainfall, land-cover or population raster gets summarised against.

1,829,200 rows. Produced by [U.S. Geological Survey](https://www.usgs.gov/national-hydrography). The data starts at 2025-02-01 and has no stated end; the current snapshot was committed 2026-12-09.

**Licence:** `other`. The [publisher's own terms](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits) are the licence.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

A catchment is the answer to "where does rain that falls here go first". NHDPlus derives one for each flowline by running a flow-direction grid off a digital elevation model and collecting every cell that drains into that reach before any other. The result is the smallest unit of the national water accounting system: upstream drainage area in `nhdplus-flowline-vaa` is a sum of these polygons, and the modelled runoff in `nhdplus-eromma` is computed per catchment and routed downstream.

The polygons are small, 0.23 square kilometres on average, and there are 1.8 million of them in this region alone. That is why this is by far the largest table in the group on disk even though the flowlines have more rows.

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-catchment/table/metadata/c4ae10b9-444e-4ada-83f2-bd0574c6bffb.metadata.json) to a reader that takes one. Neither needs a credential.

## Quickstart

### What the catchments were generated from

Two groups over 1.8 million rows, reading one column: Parquet column pruning means the 2 GB of geometry is never fetched.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT "SourceFC", count(*) AS catchments
FROM hydro.nhdplus_hr.nhdplus_catchment
GROUP BY 1
ORDER BY catchments DESC, 1;
```

Returns 2 rows; the first is SourceFC = NHDPlusBurnLineEvent, catchments = 1827335.

## Schema

8 columns. The geometry is in `geometry`, `proj:code` `EPSG:4269`.

Every description below was read from [pubs.usgs.gov: sir20255031.pdf](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `NHDPlusID` | `long` | The identifier shared with the NHDFlowline (SourceFC=NHDPlusBurnLineEvent) or NHDPlusSink (SourceFC=NHDPlusSink) feature this catchment drains to; not unique here because a few catchments were split after it was assigned. |
| `SourceFC` | `string` | Which kind of feature this catchment was generated from. |
| `GridCode` | `int` | A numeric identifier for this catchment, compacted and unique only within its VPU (not nationally unique); matches the GridCode of the NHDPlusSink or flowline it was generated from, and the cat.tif raster's pixel values. |
| `AreaSqKm` | `double` | The catchment's area, in square kilometers. |
| `VPUID` | `string` | The NHDPlus HR vector-processing unit (VPU) this row was processed in; matches a wbd-hu4 HUC4 code (one of the ten HU4 units making up hydrologic region 18). |
| `SHAPE_Length` | `double` | The length of the feature's boundary or line as stored, in the units of its coordinate reference system (NAD83 geographic, so decimal degrees, not metres). |
| `SHAPE_Area` | `double` | The area of the polygon as stored, in the units of its coordinate reference system squared (NAD83 geographic, so square degrees, not square metres). |
| `geometry` | `geometry(EPSG:4269)` | The feature's multipolygon geometry, in NAD83 (EPSG:4269) as the source NHDPlus HR geodatabase has it; not reprojected. Renamed here from the source's `Shape`/`SHAPE` to a single consistent `geometry` name across all 11 spatial tables in the group. |

`VPUID`, `SHAPE_Length`, `SHAPE_Area`: read from [www.usgs.gov: national-hydrography-dataset-nhd-data-dictionary-feature-classes](https://www.usgs.gov/ngp-standards-and-specifications/national-hydrography-dataset-nhd-data-dictionary-feature-classes).

`geometry`: read from the data, and the query is below.

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`SourceFC` ([Table 4 (NHDPlusCatchment)](https://pubs.usgs.gov/sir/2025/5031/sir20255031.pdf)):

- `NHDPlusBurnLineEvent`: Generated from a flowline event (an ordinary flowline catchment); 1,827,335 rows here.
- `NHDPlusSink`: Generated from a sink point; 1,865 rows here.

### Columns read from the data

No page opened defines these; the query beside each one is where its description comes from.

`geometry`: Measured: DESCRIBE against the published table gives the column name and geometry(EPSG:4269); the rename from the source's Shape/SHAPE and the forcing to 2D are this repository's own, in scripts/prepare_hydro.py.

```text
SELECT column_name, column_type FROM (DESCRIBE hydro.nhdplus_hr.nhdplus_catchment) WHERE column_name = 'geometry'
```

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `polygons`, `large`, `california`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- 3,746 of the 1,829,200 geometries fail `ST_IsValid` in DuckDB 2.0.1, because the source has them so. Nothing was repaired. `ST_MakeValid` before any overlay, or the overlay will drop or double-count those polygons.
- `NHDPlusID` is not unique here. A few catchments were split after the identifier was assigned, so the same value appears on more than one polygon. A join from the flowlines is one-to-many, not one-to-one.
- 115,730 flowlines have no catchment at all. A left join is the honest one; an inner join silently drops them.
- `GridCode` is unique only within its processing unit, not across region 18 and not nationally.

## Suggested uses

- Aggregating a raster or a point layer to the local drainage area of each flowline, which is what the catchment is.
- Testing a reader on 1,829,200 polygons with 3,746 invalid geometries among them.

## Uses this data does not support

- Treating a catchment as a watershed. It is the local area draining to one flowline, not everything upstream; `nhdplus-flow` is how you accumulate.
- Computing area from the polygon in degrees. `AreaSqKm` is the published figure.

## Sources

- [Moore and others, 2025, User's Guide for the NHDPlus HR, table 4 (NHDPlusCatchment)](https://doi.org/10.3133/sir20255031). Defines NHDPlusID, SourceFC, GridCode and AreaSqKm on this feature class.
