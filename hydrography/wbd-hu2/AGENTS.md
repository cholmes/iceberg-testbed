# Watershed Boundary Dataset HU2 regions touching region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu2/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/wbd-hu2/table/metadata/193414e0-9123-4315-b594-c71837d7c97d.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

`HUC2` is unique over this table, so it identifies a row.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `wbd-hu4` | ManyToOne | `SUBSTRING(wbd_hu4."HUC4", 1, 2) = wbd_hu2."HUC2"` |

This table is `wbd_hu2` in the attached catalog.

## Coordinate reference system

`proj:code` is `EPSG:4269`.
Longitude and latitude on NAD83, not WGS 84. The two agree to about a metre over the conterminous United States, which is below the resolution of this data but above the tolerance of an exact spatial join against a WGS 84 layer. A bbox filter is in degrees; an area or a length is not.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**This is the only WBD level here with a populated GNIS_ID.** All three rows carry a non-null, distinct `GNIS_ID`. Every row of `wbd-hu4`, `wbd-hu6`, `wbd-hu8`, `wbd-hu10` and `wbd-hu12` in this release has `GNIS_ID = NULL`, which is consistent with the WBD data dictionary: it lists the field for the HU2, HU4 and HU8 classes only, and records that it was removed from the WBD as of the 2.3 schema. The claim check below is both halves.

**HUC2 is a string, not a number.** `'18'`, not `18`. Every HUC in the WBD is a fixed-width zero-padded string, and casting one to an integer loses the leading zero that the region 01 through 09 codes depend on.

## Recipes

Each one was run against the published table and states what it returned.

### Climb the hierarchy from the subregions

The prefix join that every WBD level uses, here from `wbd-hu4` up to this table. The same shape works at any two adjacent levels.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT r."Name" AS region, count(*) AS subregions
FROM hydro.nhdplus_hr.wbd_hu4 s
JOIN hydro.nhdplus_hr.wbd_hu2 r ON SUBSTRING(s."HUC4", 1, 2) = r."HUC2"
GROUP BY 1
ORDER BY subregions DESC, 1;
```

Returns 3 rows; the first is region = California Region, subregions = 10.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `tiny`, `watershed-boundary`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |
| `wbd-hu2-tiles` | visual | [Watershed Boundary Dataset HU2 regions touching region 18 (California): vector tiles](./wbd-hu2.pmtiles) | 1.5 MB |
| `styles/default` | style, default | [Region boundaries by area (Watershed Boundary Dataset HU2 regions touching region 18 (California))](./styles/default.json) | 1.1 kB |
| `thumbnail` | thumbnail | [Watershed Boundary Dataset HU2 regions touching region 18 (California): thumbnail](./wbd-hu2.thumb.jpg) | 47.5 kB |

## Related collections

- [Watershed Boundary Dataset HU4 subregions, region 18 (California)](../wbd-hu4/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.wbd_hu2`, Iceberg format version 3, current snapshot `8326475817423815813`.
