# Runways, taxiways and aprons (OpenStreetMap)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

527,293 rows. Produced by [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The data covers 2007-04-14 to 2026-11-18; the current snapshot was committed 2026-12-03.

**Licence:** `ODbL-1.0`. The [publisher's own terms](https://opendatacommons.org/licenses/odbl/1-0/) are the licence. OpenStreetMap data, "(c) OpenStreetMap contributors", under the Open Database License 1.0, whose share-alike terms can extend to a derived database.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries the join keys, the quirks and the recipes.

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

| Column | Type | What it holds | Read from |
| --- | --- | --- | --- |
| `id` | `string` | Overture feature id. Not yet stable across releases for base-theme features; prefer osm_type + osm_id. | [table:columns.id](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `osm_type` | `string` | Derived. node, way or relation, from Overture's sources[1].record_id. | [table:columns.osm_type](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `osm_id` | `long` | Derived. OpenStreetMap element id. | [table:columns.osm_id](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `osm_version` | `int` | Derived. OpenStreetMap element version Overture read. | [table:columns.osm_version](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `osm_url` | `string` | Derived. Link to the element on openstreetmap.org. | [table:columns.osm_url](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `osm_updated` | `timestamp` | When the element was last edited in OSM (Overture sources[1].update_time). | [table:columns.osm_updated](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `class` | `string` | Overture class: `runway`: [aeroway=runway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Drunway): the strip aircraft take off from and land on; a line along the centreline, or an area. `stopway`: [aeroway=stopway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dstopway): the area beyond a runway end for an aborted take-off. `taxiway`: [aeroway=taxiway](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dtaxiway): the path between runways and aprons. `taxilane`: [aeroway=taxilane](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dtaxilane): a taxi path inside an apron, leading to stands. `apron`: [aeroway=apron](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dapron): where aircraft park, load and refuel. `helipad`: [aeroway=helipad](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dhelipad): a landing area for helicopters. `airport_gate`: [aeroway=gate](https://wiki.openstreetmap.org/wiki/Tag:aeroway%3Dgate): a boarding gate, usually a point. `launchpad`: A launch pad; Overture classifies these under airport infrastructure (OSM aeroway=launchpad or similar). | [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `aeroway` | `string` | The OSM aeroway tag. [Key:aeroway](https://wiki.openstreetmap.org/wiki/Key:aeroway). | [table:columns.aeroway](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `name` | `string` | Overture names.primary (OSM name). | [table:columns.name](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `ref` | `string` | OSM `ref`: for a runway, its designator such as `09L/27R`; for a taxiway its letter; for a gate its number. | [table:columns.ref](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `surface` | `string` | Overture `surface`, else the OSM `surface` tag. [Key:surface](https://wiki.openstreetmap.org/wiki/Key:surface). | [table:columns.surface](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `width` | `string` | OSM `width` tag, metres by OSM convention; free text. | [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `length` | `string` | OSM `length` tag, where mapped; free text. | [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `ele` | `string` | OSM `ele` tag. | [table:columns.ele](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `operator` | `string` | OSM `operator` tag. | [table:columns.operator](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `level` | `int` | Overture `level`: relative vertical order (bridges, roofs). | [table:columns.level](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `source_tags` | `map` | OSM tags Overture passed through, as a key-value map. | [table:columns.source_tags](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `surface_class` | `string` | Derived. paved, unpaved, water, other or 'not tagged', grouping OSM surface values as the [Key:surface](https://wiki.openstreetmap.org/wiki/Key:surface) page does into paved and unpaved: paved = asphalt, concrete, paved, concrete_plates, paving_stones, bitumen, sett, metal, chipseal and similar; unpaved = grass, unpaved, ground, dirt, gravel, compacted, sand, earth, fine_gravel, mud, salt, ice, snow, clay, laterite, coral and similar. | [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `geometry_kind` | `string` | Derived. 'line', 'area' or 'point'. | [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `length_m` | `double` | Derived. Length of a line on the WGS84 ellipsoid (ST_Length_Spheroid), metres. Null for areas and points. | [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `area_m2` | `double` | Derived. Area of an area feature on the WGS84 ellipsoid, m². Null otherwise. | [data.source.coop: openstreetmap](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `edit_year` | `int` | Derived. Year of osm_updated. | [table:columns.edit_year](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `aerodrome_osm_type` | `string` | Derived. osm_type of the OSM aerodrome outline (from osm-aerodromes) this feature intersects; when it intersects several, the smallest. | [table:columns.aerodrome_osm_type](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `aerodrome_osm_id` | `long` | Derived. osm_id of that aerodrome. | [table:columns.aerodrome_osm_id](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `aerodrome_name` | `string` | Derived. Name of that aerodrome. | [table:columns.aerodrome_name](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `ourairports_id` | `long` | Derived. The aerodrome's OurAirports id, carried over from osm-aerodromes. | [table:columns.ourairports_id](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `class_rank` | `int` | Derived. Drawing order: runway 8, stopway 7, apron 6, taxiway 5, helipad 4, taxilane 3, airport_gate 2, launchpad 1. | [table:columns.class_rank](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `geometry` | `geometry(OGC:CRS84)` | The OSM element's geometry as Overture publishes it (OGC:CRS84). | [table:columns.geometry](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |
| `bbox` | `struct` | Derived. GeoParquet 1.1 bounding-box covering column. | [table:columns.bbox](https://data.source.coop/portolan-mirrors/global-airports-catalog/openstreetmap/osm-airfield-features/collection.json) |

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
