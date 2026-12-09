# NHDPlus HR catchments, hydrologic region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-catchment/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-catchment/table/metadata/c4ae10b9-444e-4ada-83f2-bd0574c6bffb.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

No column of this table measured unique, so nothing here identifies a row on its own. The joins below still hold; they just do not promise one match.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `nhd-flowline` | ManyToOne | `nhd_flowline."NHDPlusID" = nhdplus_catchment."NHDPlusID"` |
| `nhdplus-sink` | ManyToOne | `nhdplus_sink."NHDPlusID" = nhdplus_catchment."NHDPlusID"` |
| `wbd-hu4` | ManyToOne | `nhdplus_catchment."VPUID" = wbd_hu4."HUC4"` |

This table is `nhdplus_catchment` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**Two kinds of catchment in one table.** `SourceFC` says which. 1,827,335 rows were generated from a flowline (`NHDPlusBurnLineEvent`) and 1,865 from a sink point (`NHDPlusSink`). A sink catchment drains to a point with no outlet, not to a reach, so joining this table to `nhd-flowline` on `NHDPlusID` will never match those rows.

**SHAPE_Length and SHAPE_Area are in degrees.** They are the Esri shape fields as stored, in the units of the coordinate system, which here is NAD83 geographic. They are not metres and their ratio is not a shape index. `AreaSqKm` is the real area and is what to use.

**The column names are shouted.** `SHAPE_Length` and `SHAPE_Area` on this table, `Shape_Length` and `Shape_Area` on the flowlines and waterbodies. That is how the source geodatabase spells them and it was not normalised, because a client that trusts a case-insensitive match would then be surprised somewhere else. Quote them as written.

## Recipes

Each one was run against the published table and states what it returned.

### The catchment of a named reach

The join this table exists for, run the safe way round: pick the flowlines first, then match. Note that the result can hold more rows than the subquery, because `NHDPlusID` repeats here.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

WITH reach AS (
  SELECT "NHDPlusID", "GNIS_Name"
  FROM hydro.nhdplus_hr.nhd_flowline
  WHERE "GNIS_Name" = 'Cache Creek'
  ORDER BY "NHDPlusID"
  LIMIT 3
)
SELECT r."GNIS_Name", c."SourceFC", round(c."AreaSqKm", 4) AS area_sq_km
FROM reach r
JOIN hydro.nhdplus_hr.nhdplus_catchment c ON c."NHDPlusID" = r."NHDPlusID"
ORDER BY area_sq_km DESC, c."NHDPlusID", c."SourceFC", c."GridCode";
```

Returns 3 rows; the first is GNIS_Name = Cache Creek, SourceFC = NHDPlusBurnLineEvent, area_sq_km = 3.1198.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `large`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `nhdplus-catchment-tiles` | visual | [NHDPlus HR catchments, hydrologic region 18 (California): vector tiles](./nhdplus-catchment.pmtiles) | 1,244.8 MB |
| `styles/default` | style, default | [Catchments by drainage area (NHDPlus HR catchments, hydrologic region 18 (California))](./styles/default.json) | 1.2 kB |
| `thumbnail` | thumbnail | [NHDPlus HR catchments, hydrologic region 18 (California): thumbnail](./nhdplus-catchment.thumb.jpg) | 490.8 kB |

## Related collections

- [NHDPlus HR flowlines, hydrologic region 18 (California)](../nhd-flowline/collection.json)
- [NHDPlus HR sinks, hydrologic region 18 (California)](../nhdplus-sink/collection.json)
- [Watershed Boundary Dataset HU4 subregions, region 18 (California)](../wbd-hu4/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.nhdplus_catchment`, Iceberg format version 3, current snapshot `7468659974548177183`.
