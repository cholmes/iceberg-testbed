# Iceberg testbed

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/catalog.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

A fixture for testing Iceberg clients: real published datasets, converted to Apache Iceberg v3 and served from object storage. Nothing here needs a catalog server, a credential or a running service.

28 static Apache Iceberg v3 tables, 71,518,820 rows in all, for testing Iceberg support in Portolan and in browser clients. Each table is real published data, hosted on Source Cooperative, and none of them needs a catalog server to read. The 13 tables in `standalone` are unrelated to each other and each is read from its own `metadata.json` URL; there is no catalog over them. The 15 tables in `hydrography` are NHDPlus HR tables that join to each other, so besides their own `metadata.json` URLs they are also reachable through a static Iceberg REST catalog at `https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest`: a tree of JSON files that answers the protocol's read endpoints, so one `ATTACH` with no credentials and no running service reaches all of them. Their keys and the joins between them are written down in an Apache Ossie semantic model that every collection in the group links to. The tables are chosen to differ: 3 rows to 58,352,900, points, lines and polygons, 4 attribute tables with no geometry at all, 5 distinct `proj:code` values, and 3 tables with snapshot histories, 1 of which a scheduled job appends a new snapshot to whenever it runs; its growing row count is left out of the total above. Every count above is of this catalog's own tables. The root also carries a `related` link to one further Iceberg catalog that this repository neither maintains nor counts here: Iceberg v3 geospatial test fixtures (c-loftus/iceberg-geo-test-fixtures, written with iceberg-go).

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the attach recipes and what a client needs to know before reading the tables.

## What is in it

Geospatial Iceberg tables that a browser or a notebook can reach are still rare, and the ones that exist are usually behind a catalog service with credentials. That makes it hard to find out what a reader actually supports. This catalog is the fixture: the tables span points, multipolygons and mixed geometry in one column, geographic and projected coordinate systems, tables with one snapshot and tables with an edit history, and two different writers. If a client fails on one of them, the collection's `keywords` say which property it failed on.

The `hydrography` tables are the other half of the point. They are one dataset cut into related tables, and they sit behind a static Iceberg REST catalog built from stored JSON files, so one `ATTACH` reaches all of them and the joins between them are written down. Attaching to a catalog, resolving a namespace and joining across discovered tables is a different test from reading one file.

## Contents

| Title | Metadata | Documents | Size |
| --- | --- | --- | ---: |
| [Standalone tables](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/catalog.json) | [catalog.json](standalone/catalog.json) | [README](standalone/README.md) · [AGENTS](standalone/AGENTS.md) | 13 collections |
| [Hydrography: NHDPlus HR for California](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/catalog.json) | [catalog.json](hydrography/catalog.json) | [README](hydrography/README.md) · [AGENTS](hydrography/AGENTS.md) | 15 collections |

## Quickstart

### Read a table with no catalog and no credential

87 Swiss aerodromes, one point each: few enough rows that the whole table arrives in a single read. DuckDB autoloads the iceberg extension, follows the `metadata.json` to the manifest list, and reads one row group by range request. The catalog's fewest-row table is wbd-hu2, at 3 rows.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT icao, name, round(elevation) AS elevation
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table')
ORDER BY elevation DESC NULLS LAST, icao
LIMIT 5;
```

Returns 5 rows; the first is icao = LSWL, name = Lauberhorn, elevation = 2230.0.

## The logo

The logo is the Apache Iceberg mark, from the project's official logo ([iceberg.apache.org](https://iceberg.apache.org), Apache-2.0). Apache Iceberg and its logo are trademarks of the Apache Software Foundation; this catalog is not an ASF project.

## What is not in the counts

The root carries a `related` link to one further Iceberg catalog that this repository neither maintains nor validates: the `c-loftus/iceberg-geo-test-fixtures` repository's Iceberg v3 geospatial test fixtures, written with iceberg-go. It is linked because it is useful to a reader testing a client, and it is `related` rather than `child` so that a crawler does not count its collections as this catalog's.

## Where to go next

Each group's README is a table of contents and each group's AGENTS.md has the recipes for that group. A collection's AGENTS.md has its join keys, its coordinate reference system, its quirks and queries that run; its README has the schema with a source on every column.

## Known limitations

- Every geometry in the catalog is 2D. DuckDB 2.0.1 wrote an M-bearing geometry as an untyped `BLOB` that GeoParquet metadata does not list as a geometry column at all, so the build forced 2D everywhere. The cost is linear referencing on the NHD flowlines, which is stated on the collections that lost it.
- The `standalone` group's visuals come two ways. 6 of its 13 collections carry PMTiles, a style and a thumbnail cut from the table itself and published here; the other 7 reference the source catalog's own files in place rather than copying them. Either way each asset's description says what it shows and where it came from, which is where to look before reading a picture as the table.
- Each table keeps the licence of its source. They range from CC0 through CC-BY-4.0 and ODbL to `other`, and `other` means no SPDX identifier fits, not that the data is unrestricted. All 28 collections link the publisher's own terms as well, and the build fails if one of them does not.
- This is a testbed. The tables are real published data and were not repaired, so some of them carry invalid geometries, sentinel values and coverage gaps on purpose. The collections say which.

## Suggested uses

- Testing an Iceberg reader: format version 3, deletion vectors, snapshot history, geometry types, projected coordinate systems, a `MAP` column, a 58,352,900 row table, and a table a scheduled job appends new snapshots to.
- Testing a catalog client: a static Iceberg REST catalog with no server behind it, anonymous, read only.
- Testing cross-table work: the hydrography group declares 26 joins and publishes them in an Apache Ossie semantic model.

## Uses this data does not support

- Using any of this as the authoritative copy of the data. Each table is a mirror of somebody else's dataset, converted, and the `via` link on each collection names the original, with a `canonical` link to it as well on the `standalone` tables. Go there for anything that matters.
- Benchmarking object storage or Iceberg performance. The tables were written to exercise reader features, not to be representative, and the file layouts differ from table to table on purpose.

## Sources

- [The repository that builds this catalog](https://github.com/cholmes/iceberg-testbed). Every table here is produced by the scripts in it, and its README records what each conversion did.
- [This catalog on Source Cooperative](https://source.coop/portolan-mirrors/iceberg-testbed)
- [Apache Iceberg](https://iceberg.apache.org)
