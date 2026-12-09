# Annual mangrove extent, vector: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/table/metadata/v3.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `EPSG:4326`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**An overwrite retires every row, and the files stay.** Each release replaced the whole table: the prior rows were retired by a deletion vector and the new year written fresh. Summing `record_count` across the data files reports 4,242,368 rows, against the live count the collection states: a factor of nearly three, with nothing erroring.

**Time travel is how you get an earlier year.** Filtering `year = 2023` against the current snapshot returns nothing, because the 2023 rows are deleted there. Read them by pinning `snapshot_from_id => 7565244709429661446`, the first snapshot, where `year` is 2023 on every row. One snapshot holds exactly one year.

**It is one snapshot per release, not per year.** Three snapshots, three releases, three years: 2023, 2024, 2025. The snapshot list in the collection says which is which and how many rows each loaded.

## Recipes

Each one was run against the published table and states what it returned.

### What year the current snapshot holds

One group, because an overwrite leaves exactly one release in place. The country count is of the 2025 release.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT year, count(*) AS polygons, count(DISTINCT cntry_id) AS countries
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/table')
GROUP BY 1
ORDER BY 1
LIMIT 5;
```

Returns 1 row; the first is year = 2025, polygons = 1551714, countries = 133.

### Which countries contribute the most polygons

Polygon counts, which are not areas: a more fragmented map yields more polygons for the same mangrove.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT cntry_name, count(*) AS polygons
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/table')
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 3;
```

Returns 3 rows; the first is cntry_name = Indonesia, polygons = 288686.

### The 2023 release, through time travel

The first snapshot, pinned by id. Its rows are the ones the later overwrites retired, and they are still readable.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT year, count(*) AS polygons
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/mangrove-extent-annual/table',
                  snapshot_from_id => 7565244709429661446)
GROUP BY 1;
```

Returns 1 row; the first is year = 2023, polygons = 1336854.

## Why this table is in the catalog

It was converted to exercise `versioned`, `snapshots`, `time-travel`, `overwrite`, `polygons`, `annual-releases`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `extent-1985-2025-tiles` | visual | [Vector tiles of the 1985 and 2025 extent](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/extent-1985-2025.pmtiles) | 428.5 MB |
| `styles/default` | style, default | [Mangroves in 1985 and 2025](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/styles/default.json) | 716 B |
| `thumbnail` | thumbnail | [Thumbnail](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/thumbnail.png) | 136.5 kB |

## Provenance

[Original source](https://zenodo.org/records/21346457).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-mangrove-watch/annual-extent/extent-vector/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.mangrove_extent_annual`, Iceberg format version 3, current snapshot `3028697894555241263`.
