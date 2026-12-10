# Active Fire Detections, a growing table of appended snapshots (MODIS and VIIRS): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table, and no metadata file worth naming here: a scheduled job publishes a new one on every run. A reader hands [the table's directory](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/table) to DuckDB's `iceberg_scan()`, which follows the `version-hint.text` beside the metadata to the current snapshot. A client that insists on a metadata location -- PyIceberg's `StaticTable`, for one -- should read that hint first, or take `iceberg:metadata_location` from the collection JSON beside this document, which the same job keeps current. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**Read the directory, not the metadata file.** `iceberg:metadata_location` names the metadata file that was current at publication and goes stale. Handing `iceberg_scan` the table's directory follows `version-hint.text` and always lands on the current snapshot. Every published example here does that.

**Pin a snapshot for a repeatable answer.** `snapshot_from_id` makes a query reproducible on a table that grows. The seed snapshot `3062601579892459924` is the oldest and holds the first three days of the rolling window, Hilbert-ordered; it will not change. A query against the current snapshot answers a different question tomorrow, which is the point of the table but no basis for a stated result.

**Old files are never rewritten.** Each run appends new data files and a new metadata file. Nothing already published is touched, so a client holding an older `metadata.json` keeps reading a complete, consistent, older table rather than breaking.

**What separates this from the 2025 table.** Same source and the same 19 columns. This one is append-only, a snapshot per run, all near-real-time, and small enough to scan whole; `firms-detections-2025` is a closed year of 58 million rows in one snapshot, holding science-quality rows, where every query has to prune. Use this table to test snapshot discovery, time travel and growth; use the other to test scale.

## Recipes

Each one was run against the published table and states what it returned.

### Detections per day in the seed snapshot

Pinned to the oldest snapshot, so the answer is the same tomorrow. The three days are the rolling window as it stood when the table was seeded.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT acq_date, count(*) AS detections
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/table',
                  snapshot_from_id => 3062601579892459924)
GROUP BY 1
ORDER BY 1
LIMIT 5;
```

Returns 3 rows; the first is acq_date = 2026-11-19, detections = 85309.

### Every row is near-real-time, and so has no type

The seed snapshot grouped by `quality`. `type_attributed` counts the rows that carry a fire type, which is none of them, and two `version` strings occur among near-real-time rows alone.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT quality, count(*) AS detections, count(type) AS type_attributed,
       count(DISTINCT version) AS version_strings
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/table',
                  snapshot_from_id => 3062601579892459924)
GROUP BY 1;
```

Returns 1 row; the first is quality = nrt, detections = 281201, type_attributed = 0, version_strings = 2.

### The newest detections in the table as it stands

The query a reader actually wants, and the one no document can state a result for: it answers differently after every run. Run it yourself.

```text
INSTALL iceberg; LOAD iceberg;

SELECT acq_datetime, satellite, round(frp, 1) AS fire_power
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/table')
ORDER BY acq_datetime DESC
LIMIT 5;
```

## Why this table is in the catalog

It was converted to exercise `versioned`, `snapshots`, `time-travel`, `append-only`, `points`, `growing`, `scheduled`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `firms-detections-live-tiles` | visual | [Active Fire Detections, a growing table of appended snapshots (MODIS and VIIRS): vector tiles](./firms-detections-live.pmtiles) | 6.4 MB |
| `styles/default` | style, default | [Detections by age in the window (Active Fire Detections, a growing table of appended snapshots (MODIS and VIIRS))](./styles/default.json) | 1.8 kB |
| `thumbnail` | thumbnail | [Active Fire Detections, a growing table of appended snapshots (MODIS and VIIRS): thumbnail](./firms-detections-live.thumb.jpg) | 63.0 kB |

## Provenance

[NASA FIRMS (upstream source)](https://firms.modaps.eosdis.nasa.gov/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.firms_detections_live`, Iceberg format version 3; `version-hint.text` beside its metadata names the snapshot that is current now, and the collection JSON beside this document names the one the last append left.
