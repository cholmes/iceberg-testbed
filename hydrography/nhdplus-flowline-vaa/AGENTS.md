# NHDPlus HR flowline value-added attributes, hydrologic region 18 (California): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flowline-vaa/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

This table is reachable two ways. Through the group's static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`, namespace `nhdplus_hr`, which is how the joins below are written; or on its own, by handing [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-flowline-vaa/table/metadata/v1.metadata.json) to a reader that takes one. Neither needs a credential.

## Join keys

`NHDPlusID` is unique over this table, so it identifies a row.

Every declared join that touches this table. The predicate is written against the attached catalog's own table names, so it pastes into a query as it stands. The measured match counts are in this collection's `description` and in the [semantic model](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml).

| Other table | Cardinality | Predicate |
| --- | --- | --- |
| `nhd-flowline` | OneToOne | `nhdplus_flowline_vaa."NHDPlusID" = nhd_flowline."NHDPlusID"` |
| `wbd-hu4` | ManyToOne | `nhdplus_flowline_vaa."VPUID" = wbd_hu4."HUC4"` |

This table is `nhdplus_flowline_vaa` in the attached catalog.

## Coordinates

This table has no geometry column. To map it, join it to one that has (see the join keys above) and take the geometry from there.

## Quirks

**Minus nine is not a stream order.** Any aggregate over `StreamOrde`, `StreamCalc`, `RtnDiv` or `Thinner` has to exclude -9 or it is wrong by a small, systematic amount. The User's Guide attributes them to a processing unit finished before its downstream neighbour existed. Where they sit was not measured here.

**StreamOrde and StreamCalc differ on purpose.** On the minor path of a divergence, `StreamOrde` is held at the value of the divergence while `StreamCalc` is set lower. Use `StreamCalc` for display and for anything that must not double-count a braided reach.

**Drainage area comes in two flavours.** `TotDASqKm` is the total drainage area and `DivDASqKm` is the divergence routed version. They differ on 100,891 rows: the 64,514 divergence reaches themselves and, below 53,778 of them, reaches that inherit the routed area. The difference is the whole point of the pair.

## Recipes

Each one was run against the published table and states what it returned.

### The five reaches with the most land draining to them

The pattern that keeps a join from a 1.87 million row table to a 1.94 million row table cheap: reduce first, then join. The names come from `nhd-flowline`, which this table has none of.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

WITH top AS (
  SELECT "NHDPlusID", "TotDASqKm", "StreamOrde"
  FROM hydro.nhdplus_hr.nhdplus_flowline_vaa
  ORDER BY "TotDASqKm" DESC, "NHDPlusID"
  LIMIT 5
)
SELECT f."GNIS_Name", t."StreamOrde", round(t."TotDASqKm") AS drainage_sq_km
FROM top t
JOIN hydro.nhdplus_hr.nhd_flowline f ON f."NHDPlusID" = t."NHDPlusID"
ORDER BY drainage_sq_km DESC, t."NHDPlusID";
```

Returns 5 rows; the first is GNIS_Name = Sacramento River, StreamOrde = 10, drainage_sq_km = 61063.0.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `no-geometry`, `large`, `attribute-table`, `california`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `semantic-model` | osi, semantic-model | [Apache Ossie semantic model for the group](https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhdplus-hr.osi.yaml) | 26.9 kB |

## Related collections

- [NHDPlus HR flowlines, hydrologic region 18 (California)](../nhd-flowline/collection.json)
- [Watershed Boundary Dataset HU4 subregions, region 18 (California)](../wbd-hu4/collection.json)

## Provenance

[The publisher's page for this data](https://www.usgs.gov/national-hydrography/nhdplus-high-resolution).
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `nhdplus_hr.nhdplus_flowline_vaa`, Iceberg format version 3, current snapshot `938802888327839981`.
