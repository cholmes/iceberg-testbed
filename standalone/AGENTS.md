# Standalone tables: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/catalog.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

No catalog, no credential, one URL per table. Each collection's `iceberg:metadata_location` is the file to hand a reader; its README's quickstart is that query, already run. Three of the 13 have more than one snapshot, and one of those is still being appended to.

## Recipes

Each one was run against the published tables and states what it returned.

### Read an earlier snapshot of a versioned table

`airports-edits` has six snapshots: three appends, a delete and two overwrites. Iceberg's snapshot history is what makes the older state readable; the version given here is the table's current snapshot, so the result matches the collection's `table:row_count`.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT count(*) AS rows_in_the_current_snapshot
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/table');
```

Returns 2290.

### Find five rows in a 58 million row table

firms-detections-2025, the catalog's largest table by rows at 58,352,900. The predicate is on a column the table is ordered by, so row-group statistics skip most of the file and only one day's row groups are read. The `ORDER BY` covers every column selected, which is what lets this state a result: dropping it would return whichever five rows the parallel scan reached first, and those differ from run to run.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT acq_datetime, satellite, confidence, frp
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/firms-detections-2025/table')
WHERE acq_date = DATE '2025-08-15'
ORDER BY acq_datetime, satellite, confidence, frp
LIMIT 5;
```

Returns 5 rows; the first is acq_datetime = 2025-08-15 00:04:00, satellite = Terra, confidence = 65, frp = 10.7.

## What will surprise a client

**Summing record_count overstates a versioned table.** `airports-edits` is format version 3 with a deletion vector: its data files hold 3,006 rows and the table has 2,290. A reader that adds up `record_count` across data files without applying the deletes gets the larger number, and nothing errors.

**Two tables are in US survey feet.** `east-hampton-flood-zones` is `EPSG:2263` and `sandy-parcels` is `EPSG:3566`. Their manifest bounds are in US survey feet, not degrees, with eastings in the hundreds of thousands and past a million, so a client that reads the bounds as longitude and latitude puts them outside any valid extent.

**One table changes under you.** `firms-detections-live` gains a snapshot each time its scheduled job runs. Its `iceberg:metadata_location` names the current metadata file and changes with it; reading the table's directory instead follows `version-hint.text` and does not go stale. Previously published files are never rewritten, so an old snapshot stays readable.

**The visuals come two ways.** 6 of the 13 collections here carry PMTiles, a style and a thumbnail cut from the table itself with tippecanoe and published in this bucket beside the table. The other 7 reference the PMTiles, styles and thumbnail of the collection they were converted from, in place on the source catalog rather than copied. Either way the asset's own description says what it shows and how it was made, and a borrowed file's stated size is the size it served when the catalog was built rather than one this repository controls.
