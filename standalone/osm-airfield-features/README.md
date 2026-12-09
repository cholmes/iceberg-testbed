# Runways, taxiways and aprons (OpenStreetMap)

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/osm-airfield-features/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

527,293 rows. Produced by [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). The data covers 2007-04-14 to 2026-11-18; the current snapshot was committed 2026-12-03.

**Licence:** `ODbL-1.0`. The [publisher's own terms](https://opendatacommons.org/licenses/odbl/1-0/) are the licence. OpenStreetMap data, "(c) OpenStreetMap contributors", under the Open Database License 1.0, whose share-alike terms can extend to a derived database.

The machine guide beside this one, [AGENTS.md](AGENTS.md), carries why this table is in the catalog and what is published beside it.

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
