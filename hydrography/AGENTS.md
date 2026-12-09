# Hydrography: NHDPlus HR for California: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/catalog.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

15 Iceberg v3 tables behind one static Iceberg REST catalog. The attach below is the whole of the setup; after it, every table is `hydro.nhdplus_hr.<name>` with hyphens turned into underscores, and the joins are declared in each collection's AGENTS.md and in the Apache Ossie semantic model the group links from its `catalog.json`.

## Recipes

Each one was run against the published tables and states what it returned.

### Attach the catalog and count what is in it

One statement reaches all 15 tables, with no credential and no running service behind the URL.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT count(*) AS tables_in_the_namespace FROM (SHOW ALL TABLES);
```

Returns 15.

### Three tables at once

The five subbasins with the most kilometres of fifth-order or larger stream. It reads `LengthKM` from the flowlines, `StreamOrde` from the value-added attributes, and the subbasin's name from the watershed boundaries, joining on `NHDPlusID` and on the first eight characters of the reach code. This is the pattern the group exists for: none of the three tables answers the question alone.

```sql
INSTALL iceberg; LOAD iceberg;

ATTACH 'hydro' AS hydro (TYPE iceberg,
  ENDPOINT 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none');

SELECT w."Name"                    AS subbasin,
       count(*)                    AS flowlines,
       round(sum(f."LengthKM"), 1) AS km_of_stream
FROM hydro.nhdplus_hr.nhd_flowline f
JOIN hydro.nhdplus_hr.nhdplus_flowline_vaa v
  ON v."NHDPlusID" = f."NHDPlusID"
JOIN hydro.nhdplus_hr.wbd_hu8 w
  ON SUBSTRING(f."ReachCode", 1, 8) = w."HUC8"
WHERE v."StreamOrde" >= 5
GROUP BY 1
ORDER BY km_of_stream DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is subbasin = Salinas, flowlines = 3515, km_of_stream = 1263.0.

## What will surprise a client

**Use `ENDPOINT`, not `URI`.** DuckDB renamed the option. `URI` is the current spelling and 2.0.1 accepts it; DuckDB 1.5.6, which is what `pip install duckdb` gives today, rejects it with `Error: Unhandled options found: uri`. `ENDPOINT` is accepted by both, is deprecated on 2.0.1 rather than removed, and is what the recipes here use so they run on either. Giving both is an error: "Both 'uri' and deprecated 'endpoint' were provided".

**`AUTHORIZATION_TYPE 'none'` is required.** Without it DuckDB defaults to `oauth2`, asks for a secret, and given one issues a `POST /v1/oauth/tokens` that a tree of stored JSON files cannot answer. This catalog answers the protocol's read endpoints and nothing else: there is no commit path, no OAuth endpoint and no write of any kind.

**`SHOW TABLES` after `USE` answers 404.** Use `SHOW ALL TABLES`, or `SHOW TABLES FROM hydro.nhdplus_hr`. A bare `SHOW TABLES` after `USE hydro.nhdplus_hr` fails on DuckDB 2.0.1 for a reason that has nothing to do with this catalog: it resolves the internal name `duckdb_tables` as a table in the attached catalog, and that lookup 404s. A listing fetches no load-table response, so `SHOW ALL TABLES` reports every column type as `UNKNOWN`; a statement that touches a table fetches that table's load-table object, every time, with no caching.

**Do not pass `SUPPORT_NESTED_NAMESPACES true`.** With it, DuckDB walks `GET /v1/namespaces?parent=<ns>` recursively. Object storage ignores the query string and returns the same body every time, so the walk never terminates. The default is off and resolves everything this catalog holds.

**The base URI is not fetchable.** `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest` is the value to `ATTACH`, but it is a key prefix rather than an object, so a `GET` on it answers 404. The first document a client or a person can actually open is `v1/config` under it, which is what the group's `iceberg-rest-catalog` link points at.

## What the tables are for

Four of the 15 carry no geometry at all. They are not incomplete: NHDPlus keeps the attributes that describe a flowline's place in the network (`nhdplus-flowline-vaa`), the modelled flow through it (`nhdplus-eromma`), the network itself (`nhdplus-flow`) and the feature code lookup (`nhd-fcode`) in separate tables keyed by `NHDPlusID` or `FCode`. A client that wants to map any of them joins to `nhd-flowline`. That is the case this group exists to exercise.
