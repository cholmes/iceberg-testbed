# Aerodrome edit history, Nordics, Iberia and the Alps (OpenStreetMap)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

A table built to have a history. European aerodrome outlines from OpenStreetMap, loaded region by region and then edited, one kind of edit per snapshot: two appends, a delete, an update, a column addition and a rename-with-drop.

2,290 rows. Produced by [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The data covers 2008-07-20 to 2026-11-18; the current snapshot was committed 2026-12-03.

**Licence:** `ODbL-1.0`. The [publisher's own terms](https://opendatacommons.org/licenses/odbl/1-0/) are the licence. OpenStreetMap data, under the Open Database License 1.0, the same basis as the other OSM-derived table here. The edit history on top of it was built by this repository.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

One row is one aerodrome, airstrip or heliport outline as OSM mappers drew it, taken from the Overture Maps base theme: its name, its ICAO, IATA and local codes, its class, the OSM element id and edit date, and the area of the drawn polygon.

The rows are real OSM data. The history on top of them is staged. The snapshots were written by this repository to exercise Iceberg v3's write operations in order: Nordic aerodromes first, then Iberian ones appended, then private and seaplane strips and unnamed features retired with a deletion vector, then the military flag normalised as a delete-plus-insert, then two review columns added and Alpine aerodromes appended under the new schema, then `local_ref` renamed to `local_code`, `aeroway` dropped and review notes stamped on the ICAO-coded Nordic entries. Each snapshot's summary in the collection says which is which.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/table/metadata/v10.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "id", "osm_id", "name"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/table/metadata/v10.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is id = 0939a18a-c856-38bf-8805-c36326b4e6a8, osm_id = 272420297, name = Marinefliegergeschwader 5 - SAR Helgoland.

## Schema

16 columns. The geometry is in `geometry`, `proj:code` `OGC:CRS84`.

Every description below was read from [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `id` | `string` | Overture feature id (a GERS-format UUID). Overture does not yet register base-theme features in GERS, so do not rely on it staying the same across releases; prefer `osm_type` + `osm_id`. Source: [Overture schema](https://docs.overturemaps.org/schema/reference/base/infrastructure). |
| `osm_id` | `long` | Derived. The OpenStreetMap element id, from `sources[1].record_id`. |
| `name` | `string` | Overture `names.primary`, normally the OSM `name` tag. |
| `icao` | `string` | OSM `icao` tag: the ICAO location indicator. [Key:icao](https://wiki.openstreetmap.org/wiki/Key:icao). |
| `iata` | `string` | OSM `iata` tag. [Key:iata](https://wiki.openstreetmap.org/wiki/Key:iata). |
| `local_code` | `string` | OSM local_ref tag (a national or local aerodrome code, used in several countries): OSM `local_ref` tag: a national or local code (used in several countries for aerodrome codes). |
| `class` | `string` | Overture's classification: international_airport, regional_airport, municipal_airport, airport, private_airport, military_airport, seaplane_airport, airstrip, heliport. Overture says only that the class is derived from OSM tags and publishes no mapping table ([infrastructure class list](https://docs.overturemaps.org/schema/reference/base/types/infrastructure_class/)). This catalog's research dossier has a cross-tabulation of class against the aeroway, aerodrome:type, aerodrome and military tags; it is not a simple function of aerodrome:type. |
| `military` | `string` | OSM `military` tag (for example airfield). [Key:military](https://wiki.openstreetmap.org/wiki/Key:military). |
| `surface` | `string` | Overture `surface`, else the OSM `surface` tag. |
| `osm_updated` | `timestamp` | When the OpenStreetMap element was last edited, as Overture records it in `sources[1].update_time`. |
| `area_km2` | `double` | Derived. Area of the outline on the WGS84 ellipsoid (ST_Area_Spheroid), km². Null for points. |
| `source_tags` | `map` | Every OSM tag Overture passed through for this feature, as a key-value map. Overture passes a selection, not all tags. |
| `region` | `string` | Which of three hand-picked geographic windows this row's centroid falls in when the edit-history table was built: 'nordics' (Scandinavia, Finland, Iceland), 'iberia' (Spain, Portugal) or 'alps'. Not a source column -- added by this repository's own build script to stage the append-by-region snapshots. |
| `geometry` | `geometry(OGC:CRS84)` | The OSM element's geometry as Overture publishes it: Polygon/MultiPolygon for an outline, Point for a node (OGC:CRS84). |
| `review_note` | `string` | Free-text review annotation added by this table's 5th snapshot (schema evolution) and filled by its 6th snapshot's UPDATE, which stamps 'checked against ICAO code' on Nordic-region rows that carry an ICAO code. Not a source column -- a column this repository's own build script added to demonstrate schema evolution plus an UPDATE. |
| `reviewed_on` | `date` | Date paired with review_note; stamped 2026-12-01 on the same rows review_note is filled for, null elsewhere. Not a source column -- added by this repository's own build script. |

`region`, `review_note`, `reviewed_on`: read from [github.com: build_airports_edits.py](https://github.com/cholmes/iceberg-testbed/blob/main/scripts/build_airports_edits.py).

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`class` ([https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json)):

- `airport`: 1555
- `airstrip`: 326
- `heliport`: 111
- `international_airport`: 114
- `military_airport`: 119
- `municipal_airport`: 14
- `private_airport`: 17
- `regional_airport`: 34

`military` ([https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json)):

- `airfield`: 24
- `base`: 1
- `null`: 2169
- `yes`: 96

`surface` ([https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json)):

- `asphalt`: 5
- `compacted`: 1
- `concrete`: 1
- `grass`: 75
- `ground`: 2
- `null`: 2177
- `recreation_grass`: 25
- `unpaved`: 4

`region` ([https://github.com/cholmes/iceberg-testbed/blob/main/scripts/build_airports_edits.py](https://github.com/cholmes/iceberg-testbed/blob/main/scripts/build_airports_edits.py)):

- `alps`: 659
- `iberia`: 728
- `nordics`: 903

`review_note` ([https://github.com/cholmes/iceberg-testbed/blob/main/scripts/build_airports_edits.py](https://github.com/cholmes/iceberg-testbed/blob/main/scripts/build_airports_edits.py)):

- `checked against ICAO code`: 529
- `null`: 1761

## What this table exercises

The collection's own `keywords`: `versioned`, `snapshots`, `time-travel`, `append`, `delete`, `update`, `schema-evolution`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- This is a demonstration of edits, not a mirror of OSM. Rows were deleted and a flag was rewritten for the sake of having a delete and an update snapshot, so the current state is not what OSM says.
- The schema is reduced: `aeroway` was present through snapshot 5 and dropped in snapshot 6. The source OSM aerodromes collection still carries it, so a query written against the source does not run here unchanged.
- `local_code` is the column that was called `local_ref` for the first five snapshots. Reading an early snapshot by column name needs the old name.
- Coverage is three European regions (`nordics`, `iberia`, `alps`), not the world. The source collection has 52,487 aerodromes worldwide.
- `surface` is non-null on 113 rows and `military` on 121. Both gaps are OSM tagging coverage carried through from the source, except for the military values this table's own update rewrote.

## Suggested uses

- Testing snapshot history, time travel, deletion vectors and schema evolution against a table small enough to read whole at any snapshot.
- Checking that a reader applies delete files rather than summing `record_count`.
- Checking that a reader handles a renamed and a dropped column across snapshots, by field id rather than by name.

## Uses this data does not support

- Anything about real aerodromes. Rows were deleted and a flag rewritten to stage the history, and coverage is three regions.
- Aviation use, for the same reasons as the other OSM table here.
- Taking the current schema as the source schema. `aeroway` is gone and `local_ref` is renamed.

## Sources

- [Overture Maps: base theme, infrastructure](https://docs.overturemaps.org/guides/base/infrastructure/)
- [OpenStreetMap: copyright and licence](https://www.openstreetmap.org/copyright)
- [The source collection this table was converted from](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json). The worldwide aerodromes, 52,487 of them in one snapshot, from which three regions were taken.
- [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
