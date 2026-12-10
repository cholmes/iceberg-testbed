# Watershed Boundary Dataset HU10 watersheds, region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu10/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu10/table/metadata/dea675ca-8683-4492-9e4e-dd9b8e6f2995.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

`HUC10` is unique over this table, so it identifies a row.

Joins that need an expression rather than a column:

- `huc8`: `SUBSTRING(HUC10, 1, 8)`. The HUC8 the watershed code begins with.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `wbd-hu12` | ManyToOne | `SUBSTRING(wbd_hu12."HUC12", 1, 10) = wbd_hu10."HUC10"` |
| `wbd-hu8` | ManyToOne | `SUBSTRING(wbd_hu10."HUC10", 1, 8) = wbd_hu8."HUC8"` |

This table is `wbd_hu10` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**HUMod is a list in a string.** One field, comma-separated when a unit has more than one modification, for example `AW,NC`. Comparing it for equality against a single code finds only the units with exactly that one modification; split it or match a substring.

**HUType and HUMod appear here and at HU12, nowhere above.** `wbd-hu2`, `wbd-hu4`, `wbd-hu6` and `wbd-hu8` have neither column in this release. A query that wants either has to work at this level or finer.

## Recipes

Each one was run against the published table and states what it returned.

### The modification codes in use, one row per token

Equality against a single code finds only the units with exactly that one modification, so counting tokens means splitting the field first. `AW` in this result is "artificial waterway", which table 6 of the guideline's fifth edition added and which the superseded first edition, where the rest of this release's codes come from, has no entry for.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT token, count(*) AS watersheds
FROM (
  SELECT unnest(string_split("HUMod", ',')) AS token
  FROM hydro.nhdplus_hr.wbd_hu10
  WHERE "HUMod" IS NOT NULL
)
GROUP BY 1
ORDER BY watersheds DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is token = AW, watersheds = 16.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `small`, `watershed-boundary`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `wbd-hu10-tiles` | visual | [Watershed Boundary Dataset HU10 watersheds, region 18 (California): vector tiles](./wbd-hu10.pmtiles) | 11.0 MB |
| `styles/default` | style, default | [Watershed boundaries by area (Watershed Boundary Dataset HU10 watersheds, region 18 (California))](./styles/default.json) | 1.2 kB |
| `thumbnail` | thumbnail | [Watershed Boundary Dataset HU10 watersheds, region 18 (California): thumbnail](./wbd-hu10.thumb.jpg) | 95.2 kB |

## Related collections

- [Watershed Boundary Dataset HU12 subwatersheds, region 18 (California)](../wbd-hu12/collection.json)
- [Watershed Boundary Dataset HU8 subbasins, region 18 (California)](../wbd-hu8/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.wbd_hu10`, Iceberg format version 3, current snapshot `5490455611185710448`.
