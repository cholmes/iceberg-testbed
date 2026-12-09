# Runways, taxiways and aprons (OpenStreetMap)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

The inside of the world's airfields as OpenStreetMap mappers have drawn it: runways, taxiways, taxilanes, stopways, aprons, helipads, gates and launch pads, in one table whose geometry column holds points, lines and polygons together.

527,293 rows. Produced by [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The data covers 2007-04-14 to 2026-11-18; the current snapshot was committed 2026-12-03.

**Licence:** `ODbL-1.0`. The [publisher's own terms](https://opendatacommons.org/licenses/odbl/1-0/) are the licence. OpenStreetMap data, "(c) OpenStreetMap contributors", under the Open Database License 1.0, whose share-alike terms can extend to a derived database.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the quirks, more queries, why this table is in the catalog and what is published beside it.

## What this describes

One row is one OSM way, relation or node that a mapper tagged as part of an airfield's surface, taken from the Overture Maps base theme's monthly republication of OSM rather than from an OSM extract directly. A runway is one row, the taxiway beside it is another, and the apron they meet is a third; what groups them into an airfield is the aerodrome link, `aerodrome_osm_id` with `aerodrome_name` and `ourairports_id` beside it, pointing at the aerodrome outline the feature falls inside. It is null on 125,817 features, which are the ones no aerodrome polygon contains.

Because it is OSM, the table is a record of mapper attention as much as of pavement. A feature exists here if somebody drew it, carries a surface if somebody tagged it, and carries a width if somebody measured it. Absence in this table is not absence on the ground.

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/table/metadata/0755361d-4cfa-4b1d-a9d9-1e946162945d.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Quickstart

### Read the first rows

No catalog server and no credential: DuckDB follows the `metadata.json` to the manifests and reads one row group of one data file by range request.

```sql
INSTALL iceberg; LOAD iceberg;
SELECT "id", "osm_type", "osm_id"
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/table/metadata/0755361d-4cfa-4b1d-a9d9-1e946162945d.metadata.json')
LIMIT 3;
```

Returns 3 rows; the first is id = 1b966072-1b2e-32e6-8762-0bd4b0db2490, osm_type = way, osm_id = 53846501.

## Schema

29 columns. The geometry is in `geometry`, `proj:code` `OGC:CRS84`.

Every description below was read from [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json), except where it says otherwise.

| Column | Type | What it holds |
| --- | --- | --- |
| `id` | `string` | Overture feature id. Not yet stable across releases for base-theme features; prefer osm_type + osm_id. |
| `osm_type` | `string` | Derived. node, way or relation, from Overture's sources[1].record_id. |
| `osm_id` | `long` | Derived. OpenStreetMap element id. |
| `osm_version` | `int` | Derived. OpenStreetMap element version Overture read. |
| `osm_url` | `string` | Derived. Link to the element on openstreetmap.org. |
| `osm_updated` | `timestamp` | When the element was last edited in OSM (Overture sources[1].update_time). |
| `class` | `string` | Overture class: `runway`: [aeroway=runway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Drunway): the strip aircraft take off from and land on; a line along the centreline, or an area. `stopway`: [aeroway=stopway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dstopway): the area beyond a runway end for an aborted take-off. `taxiway`: [aeroway=taxiway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dtaxiway): the path between runways and aprons. `taxilane`: [aeroway=taxilane](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dtaxilane): a taxi path inside an apron, leading to stands. `apron`: [aeroway=apron](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dapron): where aircraft park, load and refuel. `helipad`: [aeroway=helipad](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dhelipad): a landing area for helicopters. `airport_gate`: [aeroway=gate](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dgate): a boarding gate, usually a point. `launchpad`: A launch pad; Overture classifies these under airport infrastructure (OSM aeroway=launchpad or similar). |
| `aeroway` | `string` | The OSM aeroway tag. [Key:aeroway](https://wiki.openstreetmap.org/wiki/Key:aeroway). |
| `name` | `string` | Overture names.primary (OSM name). |
| `ref` | `string` | OSM `ref`: for a runway, its designator such as `09L/27R`; for a taxiway its letter; for a gate its number. |
| `surface` | `string` | Overture `surface`, else the OSM `surface` tag. [Key:surface](https://wiki.openstreetmap.org/wiki/Key:surface). |
| `width` | `string` | OSM `width` tag, metres by OSM convention; free text. |
| `length` | `string` | OSM `length` tag, where mapped; free text. |
| `ele` | `string` | OSM `ele` tag. |
| `operator` | `string` | OSM `operator` tag. |
| `level` | `int` | Overture `level`: relative vertical order (bridges, roofs). |
| `source_tags` | `map` | OSM tags Overture passed through, as a key-value map. |
| `surface_class` | `string` | Derived. paved, unpaved, water, other or 'not tagged', grouping OSM surface values as the [Key:surface](https://wiki.openstreetmap.org/wiki/Key:surface) page does into paved and unpaved: paved = asphalt, concrete, paved, concrete_plates, paving_stones, bitumen, sett, metal, chipseal and similar; unpaved = grass, unpaved, ground, dirt, gravel, compacted, sand, earth, fine_gravel, mud, salt, ice, snow, clay, laterite, coral and similar. |
| `geometry_kind` | `string` | Derived. 'line', 'area' or 'point'. |
| `length_m` | `double` | Derived. Length of a line on the WGS84 ellipsoid (ST_Length_Spheroid), metres. Null for areas and points. |
| `area_m2` | `double` | Derived. Area of an area feature on the WGS84 ellipsoid, m². Null otherwise. |
| `edit_year` | `int` | Derived. Year of osm_updated. |
| `aerodrome_osm_type` | `string` | Derived. osm_type of the OSM aerodrome outline (from osm-aerodromes) this feature intersects; when it intersects several, the smallest. |
| `aerodrome_osm_id` | `long` | Derived. osm_id of that aerodrome. |
| `aerodrome_name` | `string` | Derived. Name of that aerodrome. |
| `ourairports_id` | `long` | Derived. The aerodrome's OurAirports id, carried over from osm-aerodromes. |
| `class_rank` | `int` | Derived. Drawing order: runway 8, stopway 7, apron 6, taxiway 5, helipad 4, taxilane 3, airport_gate 2, launchpad 1. |
| `geometry` | `geometry(OGC:CRS84)` | The OSM element's geometry as Overture publishes it (OGC:CRS84). |
| `bbox` | `struct` | Derived. GeoParquet 1.1 bounding-box covering column. |

### Coded columns

The values these columns hold, as the publisher's code list defines them.

`class` ([https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json)):

- `airport_gate`: 21707
- `apron`: 48791
- `helipad`: 71079
- `launchpad`: 78
- `runway`: 66758
- `stopway`: 3864
- `taxilane`: 19725
- `taxiway`: 295291

`surface_class` ([https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json)):

- `not tagged`: 408659
- `other`: 979
- `paved`: 76904
- `unpaved`: 40658
- `water`: 93

`geometry_kind` ([https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json)):

- `area`: 114971
- `line`: 380880
- `point`: 31442

## What this table exercises

The collection's own `keywords`: `single-snapshot`, `mixed-geometry`, `map-column`, `timestamp`, `share-alike`. They name the reader properties this table was chosen for, so a client that fails here fails on one of them.

## Known limitations

- `surface_class` is `not tagged` on 408,659 of the 527,293 features, which is most of them. That is a gap in OSM tagging and not something the conversion lost: `paved` accounts for 76,904, `unpaved` for 40,658, `other` for 979 and `water` for 93.
- `width`, `length` and `ele` are text, not numbers. OSM accepts "30", "30 m" and "100 ft" in the same key, so casting them is the reader's problem and the conversion did not guess. `length_m` and `area_m2` are the computed geometry measurements and are numeric.
- The geometry column mixes linestring, polygon, multipolygon and point. `ST_Area` is meaningless on the 380,880 line features and `ST_Length` is meaningless on the 114,971 areas, so a predicate or an aggregate has to filter `geometry_kind` first.
- `source_tags` is the OSM tag set Overture passed through, promoted keys included: `aeroway` is in the map on every row, and `ref`, `surface`, `width` and `length` are in it as well as in a column of their own. Which keys Overture passes through is its decision, so an absent key in the map does not mean an absent tag in OSM.

## Suggested uses

- Testing a reader against mixed geometry types in one column, and against a `MAP(string, string)` column, on a table large enough that row-group pruning matters.
- Mapping the layout of a particular airfield: filter on `aerodrome_osm_id` or a bounding box and draw what comes back.
- Measuring OSM tagging coverage, which is what `surface_class` and the text `width` and `length` columns actually record.

## Uses this data does not support

- Aviation use. These are volunteer map edits republished monthly, not aeronautical data, and the runway designators and surfaces are neither checked nor current.
- Treating the row count as a census of runways. A feature is here if a mapper drew it, and coverage varies by region for that reason.
- Aggregating geometry without filtering `geometry_kind`. Lines and areas share the column and `ST_Area` over both returns a number that means nothing.

## Sources

- [Overture Maps: base theme, infrastructure](https://docs.overturemaps.org/guides/base/infrastructure/). The monthly republication of OpenStreetMap this table was taken from.
- [OpenStreetMap: copyright and licence](https://www.openstreetmap.org/copyright)
- [The source collection this table was converted from](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json). Documents all 29 columns. It describes `source_tags` only as the OSM tags Overture passed through, and does not list the keys.

<!-- claim-check: Every row carries a tags map rather than a null.
SELECT count(*) AS rows_missing_a_tags_map
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/table')
WHERE source_tags IS NULL
HAVING count(*) > 0;
-->
