# 2020 Census Counts — Blocks: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/table/metadata/dec4d723-3072-4e55-ae41-fd6eb23e0635.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**Zero population is a value, not a gap.** Over a quarter of the rows hold a real zero. Treating zero as missing removes most of California's land area; treating the NULL `pct_*` columns as zero invents a demographic composition for blocks that have no people.

**Density is computed and can explode.** `pop_density` has no ceiling because `aland_sqkm` has no floor. Any ranking by density needs a minimum land area or a minimum population to be about anything real.

**The whole table cannot be drawn.** Half a million polygons in ten data files and 167 row groups. A client has to prune to the view: a bounding box over San Francisco reaches 6,284 blocks, which is a bit over 1% of the table.

## Recipes

Each one was run against the published table and states what it returned.

### How many blocks have no people

The zero-population blocks, and the rows where the percentage columns are NULL. They are the same rows.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT count(*) AS blocks,
       count(*) FILTER (WHERE pop_total = 0) AS empty_blocks,
       count(*) FILTER (WHERE pct_hispanic IS NULL) AS null_pct
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/table');
```

Returns 1 row; the first is blocks = 519723, empty_blocks = 142132, null_pct = 142132.

### The densest blocks, and why the figure is an artefact

Ordered by `pop_density` among populated blocks. The first row is 30 people on a sliver of recorded land area, which is how a block reaches three million people per square kilometre.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT geoid, pop_total, round(pop_density, 1) AS people_per_sq_km
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/table')
WHERE pop_total > 0
ORDER BY pop_density DESC, geoid
LIMIT 3;
```

Returns 3 rows; the first is geoid = 060375439051000, pop_total = 30, people_per_sq_km = 3000000.0.

### Population inside a bounding box

A box over San Francisco, which is the way to use this table: the predicate prunes row groups, and the sum is over whole blocks that intersect the box rather than a clipped area.

```sql
INSTALL iceberg; LOAD iceberg; INSTALL spatial; LOAD spatial;

SELECT count(*) AS blocks, sum(pop_total) AS people
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/census-blocks-ca/table')
WHERE ST_Intersects(geometry, ST_MakeEnvelope(-122.52, 37.70, -122.35, 37.84));
```

Returns 1 row; the first is blocks = 6284, people = 912682.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `large`, `dense`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `thumbnail` | thumbnail | [2020 Census Counts — Blocks rendered with the default style](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/thumbnail.png) | 90.0 kB |
| `blocks-tiles` | visual | [2020 Census Counts — Blocks (PMTiles)](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/blocks.pmtiles) | 7,067.1 MB |
| `styles/black-share` | style | [Black share](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/styles/black-share.json) | 2.1 kB |
| `styles/default` | style, default | [Population density](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/styles/default.json) | 1.9 kB |
| `styles/hispanic-share` | style | [Hispanic or Latino share](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/styles/hispanic-share.json) | 2.2 kB |
| `styles/vacancy` | style | [Vacant housing units](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/styles/vacancy.json) | 2.2 kB |
| `styles/white-share` | style | [White, non-Hispanic share](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/styles/white-share.json) | 2.2 kB |

## Provenance

[data.census.gov — the authoritative source for this data](https://data.census.gov/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/us-census-catalog/blocks/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.census_blocks_ca`, Iceberg format version 3, current snapshot `5419901601665271419`.
