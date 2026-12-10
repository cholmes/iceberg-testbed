# Watershed Boundary Dataset HU12 subwatersheds, region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu12/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu12/table/metadata/b7998f48-49c3-4f96-8b85-fd4540bb8525.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

`HUC12` is unique over this table, so it identifies a row.

Joins that need an expression rather than a column:

- `huc10`: `SUBSTRING(HUC12, 1, 10)`. The HUC10 the subwatershed code begins with.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `wbd-hu10` | ManyToOne | `SUBSTRING(wbd_hu12."HUC12", 1, 10) = wbd_hu10."HUC10"` |
| `wbd-hu4` | ManyToOne | `wbd_hu12."VPUID" = wbd_hu4."HUC4"` |

This table is `wbd_hu12` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**Fifteen of these polygons are also sink points.** Every `nhdplus-sink` row whose `PurpCode` is `SH` carries an `NHDPlusID` from this column, which the User's Guide table 30 defines as a HU12 polygon's minimum point or centroid. There are 18 such sinks and they share 15 distinct identifiers, so they point at 15 of the subwatersheds here. No `NHDPlusID` in this table matches `nhd-flowline`. That is the whole of what the column means, and it was found by joining rather than read anywhere. The claim checks below are both halves.

**VPUID is here and nowhere else in the WBD tables.** `wbd-hu2` through `wbd-hu10` have no `VPUID`. This table does, almost certainly because the NHDPlus HR production process distributes WBDHU12 inside the HU4 geodatabase, but no USGS page checked says so.

## Recipes

Each one was run against the published table and states what it returned.

### The subwatersheds that are also sinks

The join that explains this table's `NHDPlusID`. Every match has `PurpCode = 'SH'`. It is the group's one join between a WBD table and an NHDPlus table on a shared row identifier; the other WBD joins go through `VPUID` to a `HUC4`, which identifies a download rather than a feature.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT w."HUC12", w."Name", s."PurpCode"
FROM hydro.nhdplus_hr.wbd_hu12 w
JOIN hydro.nhdplus_hr.nhdplus_sink s ON s."NHDPlusID" = w."NHDPlusID"
ORDER BY w."HUC12", s."NHDPlusID", s."GridCode"
LIMIT 5;
```

Returns 5 rows; the first is HUC12 = 180200010500, Name = Goose Lake, PurpCode = SH.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `medium`, `watershed-boundary`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `wbd-hu12-tiles` | visual | [Watershed Boundary Dataset HU12 subwatersheds, region 18 (California): vector tiles](./wbd-hu12.pmtiles) | 23.6 MB |
| `styles/default` | style, default | [Subwatershed boundaries by area (Watershed Boundary Dataset HU12 subwatersheds, region 18 (California))](./styles/default.json) | 1.2 kB |
| `thumbnail` | thumbnail | [Watershed Boundary Dataset HU12 subwatersheds, region 18 (California): thumbnail](./wbd-hu12.thumb.jpg) | 98.7 kB |

## Related collections

- [Watershed Boundary Dataset HU10 watersheds, region 18 (California)](../wbd-hu10/collection.json)
- [Watershed Boundary Dataset HU4 subregions, region 18 (California)](../wbd-hu4/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.wbd_hu12`, Iceberg format version 3, current snapshot `8695938072342383115`.
