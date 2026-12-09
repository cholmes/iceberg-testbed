# Active Fire Detections (MODIS and VIIRS): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/table/metadata/49c737ac-5884-460c-aa04-2f1fec9dfbea.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**Prune or wait.** Fifty-eight million rows in 1.1 GB and 1,584 row groups, read over HTTP. A filter on the geometry hits the row-group statistics, because the rows are ordered along a space-filling curve; a filter on `acq_date` alone prunes very little, so it still reads most of the table. Counting every detection on a single day takes minutes over HTTP; the same predicate with a `LIMIT 5` comes back several times faster, because the scan stops as soon as five rows match. Both depend on the link, so measure rather than quote a figure.

**A bbox predicate is the cheap filter, because of the Hilbert order.** Rows are sorted along a space-filling curve, so geographically close detections sit in the same row groups. A month-long window over a two-degree box answers in well under a minute against the full table, where an unfiltered aggregate reads all 1.1 GB. A filter on `satellite` or `confidence` prunes nothing, because those values are spread across every row group.

**What separates this from the live table.** Same source, same 19 columns, different contract. This table is a finished year: one snapshot, no further writes, both near-real-time and science-quality rows, and the size that makes pruning mandatory. `firms-detections-live` is a rolling window that gains a snapshot each time its schedule runs, holds only near-real-time rows, and is a small fraction of the row count. Use this one to query 2025 or to test scale; use the live one to test snapshot growth or to see what is burning now.

## Recipes

Each one was run against the published table and states what it returned.

### The MODIS confidence encoding

MODIS rows, where `confidence` is a number from 0 to 100 and `confidence_pct` repeats it numerically. `DISTINCT` and an `ORDER BY` over every column selected make the three rows the same on every run; a bare `LIMIT` hands back whichever rows the parallel scan reached first, which is no result to state.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT DISTINCT sensor, satellite, confidence, confidence_pct
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/table')
WHERE sensor = 'MODIS'
ORDER BY confidence_pct DESC, satellite, confidence, sensor
LIMIT 3;
```

Returns 3 rows; the first is sensor = MODIS, satellite = Aqua, confidence = 100, confidence_pct = 100.

### A month of detections over one two-degree box

August 2025 over the southern Aegean and the Peloponnese. The date range and the spatial predicate both prune row groups, which is why an aggregate over 58 million rows answers in seconds. The VIIRS platforms dominate the count because their pixel is smaller; the MODIS rows carry the highest fire radiative power.

```sql
INSTALL iceberg; LOAD iceberg; INSTALL spatial; LOAD spatial;

SELECT satellite, count(*) AS detections, round(max(frp), 1) AS max_fire_power
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/table')
WHERE acq_date BETWEEN DATE '2025-08-01' AND DATE '2025-08-31'
  AND ST_Intersects(geometry, ST_MakeEnvelope(22.0, 37.0, 24.0, 39.0))
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is satellite = Suomi-NPP, detections = 90, max_fire_power = 24.7.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `points`, `very-large`, `timestamp`, `date`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `style-default` | style, default | [Fire detections, last 7 days (density)](https://data.source.coop/portolan-mirrors/firms-catalog/detections/styles/default.json) | 2.4 kB |
| `style-avg-frp` | style | [Fire radiative power, last 7 days (average)](https://data.source.coop/portolan-mirrors/firms-catalog/detections/styles/avg-frp.json) | 2.4 kB |
| `style-day-night` | style | [Day and night, last 7 days](https://data.source.coop/portolan-mirrors/firms-catalog/detections/styles/day-night.json) | 1.8 kB |
| `pmtiles` | visual, data | [Fire detections, aggregate bands plus raw points](https://data.source.coop/portolan-mirrors/firms-catalog/detections/fire-latest.pmtiles) | 34.2 MB |
| `thumbnail` | thumbnail | [Global fire detection density, rendered from the default style](https://data.source.coop/portolan-mirrors/firms-catalog/detections/detections.thumb.jpg) | 64.6 kB |

## Provenance

[NASA FIRMS (upstream source)](https://firms.modaps.eosdis.nasa.gov/).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.firms_detections_2025`, Iceberg format version 3, current snapshot `4124139310534706339`.
