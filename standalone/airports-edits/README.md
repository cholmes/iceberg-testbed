# Aerodromes (OpenStreetMap)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/airports-edits/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

2,290 rows. Produced by [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The data covers 2008-07-20 to 2026-11-18; the current snapshot was committed 2026-12-03.

**Licence:** `ODbL-1.0`. The [publisher's own terms](https://opendatacommons.org/licenses/odbl/1-0/) are the licence. OpenStreetMap data, under the Open Database License 1.0, the same basis as the other OSM-derived table here. The edit history on top of it was built by this repository.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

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

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `id` | `string` | Overture feature id (a GERS-format UUID). Overture does not yet register base-theme features in GERS, so do not rely on it staying the same across releases; prefer `osm_type` + `osm_id`. Source: [Overture schema](https://docs.overturemaps.org/schema/reference/base/infrastructure). | [table:columns.id](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `osm_id` | `long` | Derived. The OpenStreetMap element id, from `sources[1].record_id`. | [table:columns.osm_id](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `name` | `string` | Overture `names.primary`, normally the OSM `name` tag. | [table:columns.name](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `icao` | `string` | OSM `icao` tag: the ICAO location indicator. [Key:icao](https://wiki.openstreetmap.org/wiki/Key:icao). | [table:columns.icao](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `iata` | `string` | OSM `iata` tag. [Key:iata](https://wiki.openstreetmap.org/wiki/Key:iata). | [table:columns.iata](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `local_code` | `string` | OSM local_ref tag (a national or local aerodrome code, used in several countries): OSM `local_ref` tag: a national or local code (used in several countries for aerodrome codes). | [table:columns.local_ref](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `class` | `string` | Overture's classification: international_airport, regional_airport, municipal_airport, airport, private_airport, military_airport, seaplane_airport, airstrip, heliport. Overture says only that the class is derived from OSM tags and publishes no mapping table ([infrastructure class list](https://docs.overturemaps.org/schema/reference/base/types/infrastructure_class/)). This catalog's research dossier has a cross-tabulation of class against the aeroway, aerodrome:type, aerodrome and military tags; it is not a simple function of aerodrome:type. | [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `military` | `string` | OSM `military` tag (for example airfield). [Key:military](https://wiki.openstreetmap.org/wiki/Key:military). | [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `surface` | `string` | Overture `surface`, else the OSM `surface` tag. | [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `osm_updated` | `timestamp` | When the OpenStreetMap element was last edited, as Overture records it in `sources[1].update_time`. | [table:columns.osm_updated](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `area_km2` | `double` | Derived. Area of the outline on the WGS84 ellipsoid (ST_Area_Spheroid), km². Null for points. | [table:columns.area_km2](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `source_tags` | `map` | Every OSM tag Overture passed through for this feature, as a key-value map. Overture passes a selection, not all tags. | [table:columns.source_tags](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `region` | `string` | Which of three hand-picked geographic windows this row's centroid falls in when the edit-history table was built: 'nordics' (Scandinavia, Finland, Iceland), 'iberia' (Spain, Portugal) or 'alps'. Not a source column -- added by this repository's own build script to stage the append-by-region snapshots. | [github.com: build_airports_edits.py](https://github.com/cholmes/iceberg-testbed/blob/main/scripts/build_airports_edits.py) |
| `geometry` | `geometry(OGC:CRS84)` | The OSM element's geometry as Overture publishes it: Polygon/MultiPolygon for an outline, Point for a node (OGC:CRS84). | [table:columns.geometry](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-aerodromes/collection.json) |
| `review_note` | `string` | Free-text review annotation added by this table's 5th snapshot (schema evolution) and filled by its 6th snapshot's UPDATE, which stamps 'checked against ICAO code' on Nordic-region rows that carry an ICAO code. Not a source column -- a column this repository's own build script added to demonstrate schema evolution plus an UPDATE. | [github.com: build_airports_edits.py](https://github.com/cholmes/iceberg-testbed/blob/main/scripts/build_airports_edits.py) |
| `reviewed_on` | `date` | Date paired with review_note; stamped 2026-12-01 on the same rows review_note is filled for, null elsewhere. Not a source column -- added by this repository's own build script. | [github.com: build_airports_edits.py](https://github.com/cholmes/iceberg-testbed/blob/main/scripts/build_airports_edits.py) |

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
