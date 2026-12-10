# Aerodromes of Switzerland (FOCA): agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table/metadata/70be7d33-0674-4262-b65f-a35d66842364.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `OGC:CRS84`.
Longitude and latitude on WGS 84, so a bbox filter is in degrees and a distance in degrees is not a distance in metres: project before measuring.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**Two coordinate systems in one row, on purpose.** `geometry` was reprojected to CRS84, and `arp_east` and `arp_north` keep the original Swiss LV95 (EPSG:2056) easting and northing. They agree: reproject the geometry back to EPSG:2056 and the easting matches `arp_east` to the tenth of a metre. Neither column is stale, and a reader that wants metres can use the pair without a projection step.

**One data file, one row group.** The whole table is a single 16.8 kB Parquet file holding one row group. There is nothing to prune and no partition to pick: a reader either fetches it or does not. That is what this table is here to test.

**The type columns are free text in four languages.** `type_e` is a category, then a semicolon, then a runway surface where one is given, as in `Airfield (private); Paved runway`. The derived `type_class`, `runway_surface` and `access` columns are that string split up, and the schema's coded-column lists give every value and its count. Parse `type_e` only if the derived columns do not already answer the question.

## Recipes

Each one was run against the published table and states what it returned.

### Aerodromes and heliports per canton

The whole table in one small read, grouped by canton. `with_elevation` counts the rows that carry an elevation, which is not all of them.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT canton, count(*) AS aerodromes, count(elevation) AS with_elevation
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table')
GROUP BY 1
ORDER BY 2 DESC, 1
LIMIT 5;
```

Returns 5 rows; the first is canton = BE, aerodromes = 18, with_elevation = 17.

### The LV95 columns agree with the reprojected geometry

`arp_east` against the geometry transformed back to EPSG:2056. DuckDB 2.0 needs `geometry_always_xy` set before `ST_Transform` will accept a longitude-latitude input.

```sql
INSTALL iceberg; LOAD iceberg; INSTALL spatial; LOAD spatial;
SET geometry_always_xy = true;

SELECT icao,
       round(arp_east, 1) AS arp_east,
       round(ST_X(ST_Transform(geometry, 'OGC:CRS84', 'EPSG:2056')), 1) AS east_from_geometry
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table')
ORDER BY icao
LIMIT 3;
```

Returns 3 rows; the first is icao = LFSB, arp_east = 2606810.8, east_from_geometry = 2606810.8.

### Where the ICAO code matches but the position does not

Rows matched to OurAirports by code, ordered by how far apart the two sources place them. The largest gap is over a kilometre.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT icao, name, round(ourairports_distance_m, 1) AS metres_apart
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table')
WHERE ourairports_match = 'icao code'
ORDER BY ourairports_distance_m DESC, icao
LIMIT 3;
```

Returns 3 rows; the first is icao = LFSB, name = Basel-Mulhouse, metres_apart = 1326.6.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `points`, `tiny`, `one-row-group`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `pmtiles` | visual | [FOCA aerodromes, PMTiles (layer: ch-foca-aerodromes)](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/ch-foca-aerodromes.pmtiles) | 83.7 kB |
| `style-type` | style, default | [Type of aerodrome](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/styles/type.json) | 2.3 kB |
| `style-runway-surface` | style | [Runway surface](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/styles/runway-surface.json) | 1.7 kB |
| `style-access` | style | [Public, private or military](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/styles/access.json) | 1.9 kB |
| `style-elevation` | style | [Elevation (metres, unit undocumented)](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/styles/elevation.json) | 2.5 kB |
| `style-ourairports-match` | style | [Match to OurAirports](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/styles/ourairports-match.json) | 2.4 kB |
| `thumbnail` | thumbnail | [Thumbnail rendered from the default style](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/thumbnail.png) | 24.7 kB |

## Provenance

[FOCA (BAZL) Civil and military aerodromes, geo.admin.ch (original source)](https://opendata.swiss/en/dataset/zivile-und-militarische-flugplatze).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/global-airports-catalog/national/ch-foca-aerodromes/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.ch_aerodromes`, Iceberg format version 3, current snapshot `7026158470797148354`.
