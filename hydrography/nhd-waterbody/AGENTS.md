# NHD waterbodies, hydrologic region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-waterbody/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-waterbody/table/metadata/2227a25e-1f44-422b-b25c-b714fa2f247b.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

No column of this table measured unique, so nothing here identifies a row on its own. The joins below still hold; they just do not promise one match.

Joins that need an expression rather than a column:

- `huc8`: `SUBSTRING(ReachCode, 1, 8)`. The HUC8 the reach code begins with.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `nhd-flowline` | ManyToOne | `nhd_flowline."WBArea_Permanent_Identifier" = nhd_waterbody."Permanent_Identifier"` where `WBArea_Permanent_Identifier IS NOT NULL` |
| `nhd-fcode` | ManyToOne | `nhd_waterbody."FCode" = nhd_fcode."FCode"` |
| `wbd-hu8` | ManyToOne | `SUBSTRING(nhd_waterbody."ReachCode", 1, 8) = wbd_hu8."HUC8"` where `ReachCode IS NOT NULL` |
| `wbd-hu4` | ManyToOne | `nhd_waterbody."VPUID" = wbd_hu4."HUC4"` |

This table is `nhd_waterbody` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**Permanent_Identifier is the join key here, not NHDPlusID.** The flowlines reference a waterbody by `WBArea_Permanent_Identifier = nhd_waterbody."Permanent_Identifier"`, a string, while almost every other join in this group is on the integer `NHDPlusID`. Filter the flowline side on `WBArea_Permanent_Identifier IS NOT NULL` first: most flowlines do not run through a waterbody.

**AreaSqKm is computed, Shape_Area is not.** `AreaSqKm` is the area in square kilometres. `Shape_Area` is the Esri field in the units of the coordinate system, which here is degrees squared, and it is not comparable between a polygon in the north of the region and one in the south.

## Recipes

Each one was run against the published table and states what it returned.

### What kinds of waterbody there are

Grouping by the decoded feature code rather than by the integer, so the answer is readable without the domain in hand.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT c."Description", count(*) AS waterbodies
FROM hydro.nhdplus_hr.nhd_waterbody w
JOIN hydro.nhdplus_hr.nhd_fcode c ON c."FCode" = w."FCode"
GROUP BY 1
ORDER BY waterbodies DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is Description = Lake/Pond: Hydrographic Category = Perennial, waterbodies = 51204.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `medium`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `nhd-waterbody-tiles` | visual | [NHD waterbodies, hydrologic region 18 (California): vector tiles](./nhd-waterbody.pmtiles) | 51.7 MB |
| `styles/default` | style, default | [Water bodies by type (NHD waterbodies, hydrologic region 18 (California))](./styles/default.json) | 1.5 kB |
| `thumbnail` | thumbnail | [NHD waterbodies, hydrologic region 18 (California): thumbnail](./nhd-waterbody.thumb.jpg) | 123.6 kB |

## Related collections

- [NHDPlus HR flowlines, hydrologic region 18 (California)](../nhd-flowline/collection.json)
- [NHD feature code lookup](../nhd-fcode/collection.json)
- [Watershed Boundary Dataset HU8 subbasins, region 18 (California)](../wbd-hu8/collection.json)
- [Watershed Boundary Dataset HU4 subregions, region 18 (California)](../wbd-hu4/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.nhd_waterbody`, Iceberg format version 3, current snapshot `2542685865537064032`.
