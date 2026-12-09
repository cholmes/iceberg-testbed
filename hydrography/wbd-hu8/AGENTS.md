# Watershed Boundary Dataset HU8 subbasins, region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu8/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu8/table/metadata/af7f6205-cdd7-4fe3-bdda-aa9d6836c4a8.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

`HUC8` is unique over this table, so it identifies a row.

Joins that need an expression rather than a column:

- `huc6`: `SUBSTRING(HUC8, 1, 6)`. The HUC6 the subbasin code begins with.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `nhd-flowline` | ManyToOne | `SUBSTRING(nhd_flowline."ReachCode", 1, 8) = wbd_hu8."HUC8"` |
| `nhd-waterbody` | ManyToOne | `SUBSTRING(nhd_waterbody."ReachCode", 1, 8) = wbd_hu8."HUC8"` where `ReachCode IS NOT NULL` |
| `wbd-hu10` | ManyToOne | `SUBSTRING(wbd_hu10."HUC10", 1, 8) = wbd_hu8."HUC8"` |
| `wbd-hu6` | ManyToOne | `SUBSTRING(wbd_hu8."HUC8", 1, 6) = wbd_hu6."HUC6"` |

This table is `wbd_hu8` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**The eight-character prefix is the join, not a column.** Neither `nhd-flowline` nor `nhd-waterbody` has a HUC8 column. The join is `SUBSTRING(ReachCode, 1, 8) = HUC8`, which this group declares as a derived column in its semantic model so a client does not have to rediscover it.

**It is small enough to broadcast.** The whole table is 13 MB, almost all of it geometry. A query that joins millions of flowlines to this table should put this one on the build side; selecting only `HUC8` and `Name` leaves the geometry unread.

## Recipes

Each one was run against the published table and states what it returned.

### Which subbasins hold the most waterbodies

The reach-code prefix join, from the waterbodies this time rather than the flowlines. Same predicate, different table.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT b."Name" AS subbasin, count(*) AS waterbodies
FROM hydro.nhdplus_hr.nhd_waterbody w
JOIN hydro.nhdplus_hr.wbd_hu8 b ON SUBSTRING(w."ReachCode", 1, 8) = b."HUC8"
GROUP BY 1
ORDER BY waterbodies DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is subbasin = Middle San Joaquin-Lower Chowchilla, waterbodies = 3869.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `small`, `watershed-boundary`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `wbd-hu8-tiles` | visual | [Watershed Boundary Dataset HU8 subbasins, region 18 (California): vector tiles](./wbd-hu8.pmtiles) | 4.1 MB |
| `styles/default` | style, default | [Subbasin boundaries by area (Watershed Boundary Dataset HU8 subbasins, region 18 (California))](./styles/default.json) | 1.2 kB |
| `thumbnail` | thumbnail | [Watershed Boundary Dataset HU8 subbasins, region 18 (California): thumbnail](./wbd-hu8.thumb.jpg) | 71.8 kB |

## Related collections

- [NHDPlus HR flowlines, hydrologic region 18 (California)](../nhd-flowline/collection.json)
- [NHD waterbodies, hydrologic region 18 (California)](../nhd-waterbody/collection.json)
- [Watershed Boundary Dataset HU10 watersheds, region 18 (California)](../wbd-hu10/collection.json)
- [Watershed Boundary Dataset HU6 basins, region 18 (California)](../wbd-hu6/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.wbd_hu8`, Iceberg format version 3, current snapshot `5004298333115531421`.
