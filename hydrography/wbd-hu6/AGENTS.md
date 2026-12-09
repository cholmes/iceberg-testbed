# Watershed Boundary Dataset HU6 basins, region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu6/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu6/table/metadata/67ba0452-077e-424d-a298-4565dbf1b017.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

`HUC6` is unique over this table, so it identifies a row.

Joins that need an expression rather than a column:

- `huc4`: `SUBSTRING(HUC6, 1, 4)`. The HUC4 the basin code begins with.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `wbd-hu8` | ManyToOne | `SUBSTRING(wbd_hu8."HUC8", 1, 6) = wbd_hu6."HUC6"` |
| `wbd-hu4` | ManyToOne | `SUBSTRING(wbd_hu6."HUC6", 1, 4) = wbd_hu4."HUC4"` |

This table is `wbd_hu6` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Recipes

Each one was run against the published table and states what it returned.

### Basins with the subregion they belong to

Two WBD levels joined on the prefix, which is the pattern for every pair of adjacent levels in this group.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT s."Name" AS subregion, b."Name" AS basin, round(b."AreaSqKm") AS area_sq_km
FROM hydro.nhdplus_hr.wbd_hu6 b
JOIN hydro.nhdplus_hr.wbd_hu4 s ON s."HUC4" = SUBSTRING(b."HUC6", 1, 4)
ORDER BY area_sq_km DESC, b."HUC6"
LIMIT 5;
```

Returns 5 rows; the first is subregion = Northern Mojave-Mono Lake, basin = Northern Mojave, area_sq_km = 61937.0.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `tiny`, `watershed-boundary`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `wbd-hu6-tiles` | visual | [Watershed Boundary Dataset HU6 basins, region 18 (California): vector tiles](./wbd-hu6.pmtiles) | 1.8 MB |
| `styles/default` | style, default | [Basin boundaries by area (Watershed Boundary Dataset HU6 basins, region 18 (California))](./styles/default.json) | 1.2 kB |
| `thumbnail` | thumbnail | [Watershed Boundary Dataset HU6 basins, region 18 (California): thumbnail](./wbd-hu6.thumb.jpg) | 49.0 kB |

## Related collections

- [Watershed Boundary Dataset HU8 subbasins, region 18 (California)](../wbd-hu8/collection.json)
- [Watershed Boundary Dataset HU4 subregions, region 18 (California)](../wbd-hu4/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.wbd_hu6`, Iceberg format version 3, current snapshot `2972498692788670207`.
