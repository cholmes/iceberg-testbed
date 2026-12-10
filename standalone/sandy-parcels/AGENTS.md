# Parcels: agent guide

[Open in data browser](https://browser.portolan-sdi.org/#/external/data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/collection.json) · [Source repository](https://github.com/cholmes/iceberg-testbed) · [Report a problem](https://github.com/cholmes/iceberg-testbed/issues) · [Hosting repository](https://source.coop/portolan-mirrors/iceberg-testbed)

There is no catalog server over this table. A reader takes [its `metadata.json`](https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/table/metadata/a3faca47-3d53-4cca-8288-b77975166bc8.metadata.json) directly: DuckDB's `iceberg_scan()`, PyIceberg's `StaticTable`, or any client that accepts a metadata location. No credential is involved.

## Coordinate reference system

`proj:code` is `EPSG:3566`.
A projected system, so coordinates are in its own linear unit rather than in degrees. A bbox read from the manifest bounds is in that unit too, and reprojecting is the consumer's job: DuckDB's `ST_Transform` with the spatial extension loaded does it.
The geometry is 2D. No table in this catalog carries a Z or an M coordinate: the writer is the reason, and the catalog root's README says what it costs.

## Quirks

**The coordinates are feet on a different state plane.** `proj:code` is `EPSG:3566`, NAD83(HARN) / Utah Central in US survey feet. The x range of this table runs from about 1,508,891 to 1,572,026 and the y from about 7,349,985 to 7,405,666. `east-hampton-flood-zones` is also in feet but on `EPSG:2263`, so the two cannot be compared without projecting both.

**84 columns, and a query should touch few.** At 84 columns this is sandy-parcels, the catalog's widest table, and the one where column pruning is most visible: naming three columns reads three column chunks out of 48 row groups in a single 21.8 MB file.

**The simple property type is not the property type.** `property_type` is the county's code, `Property_Type_Desc` its text, and `Property_Type_Simple_Desc` a rolled-up grouping. The rolled-up column is the one to group by, and it holds a category the upstream guide omits.

## Recipes

Each one was run against the published table and states what it returned.

### Parcels by rolled-up property type

The three categories a reader is most likely to get wrong: condos and land, and `Multi-Housing`, which the source mirror's guide does not list among its five categories.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT "Property_Type_Simple_Desc" AS kind, count(*) AS parcels
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/table')
WHERE "Property_Type_Simple_Desc" IN ('Multi-Housing', 'Condos', 'Land')
GROUP BY 1
ORDER BY 2 DESC, 1;
```

Returns 3 rows; the first is kind = Condos, parcels = 5747.

### How absence is spelled in one column

`exempt_type` counted three ways. The single space is the common case and neither a null nor an empty string.

```sql
INSTALL iceberg; LOAD iceberg;

SELECT count(*) AS parcels,
       count(*) FILTER (WHERE exempt_type = ' ') AS single_space,
       count(*) FILTER (WHERE exempt_type = '') AS empty_string,
       count(exempt_type) AS not_null
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/table');
```

Returns 1 row; the first is parcels = 106087, single_space = 99944, empty_string = 0, not_null = 104952.

### The coordinate range, which is feet

The extent of the geometry in its own CRS. Read these as longitude and latitude and the parcels land nowhere.

```sql
INSTALL iceberg; LOAD iceberg; INSTALL spatial; LOAD spatial;

SELECT round(min(ST_XMin(geometry)), 1) AS xmin,
       round(max(ST_XMax(geometry)), 1) AS xmax,
       round(min(ST_YMin(geometry)), 1) AS ymin,
       round(max(ST_YMax(geometry)), 1) AS ymax
FROM iceberg_scan('https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/sandy-parcels/table');
```

Returns 1 row; the first is xmin = 1508891.5, xmax = 1572026.4, ymin = 7349985.1, ymax = 7405666.5.

## Why this table is in the catalog

It was converted to exercise `single-snapshot`, `polygons`, `projected-crs`, `epsg-3566`, `wide-schema`. A client that reads it reads those; a client that fails on it fails on one of them.

## Published beside the table

| Asset | Roles | What it is | Size |
| --- | --- | --- | ---: |
| `tiles` | visual | [Parcels (vector tiles, Web Mercator)](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/parcels.pmtiles) | 10.7 MB |
| `style-default` | style, default | [Default](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/styles/default.json) | 571 B |
| `style-property-type` | style | [Property type](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/styles/property-type.json) | 913 B |
| `style-parcel-size` | style | [Parcel size (acres)](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/styles/parcel-size.json) | 892 B |
| `style-building-age` | style | [Year built](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/styles/building-age.json) | 925 B |
| `thumbnail` | thumbnail | [Parcels thumbnail](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/thumbnail.png) | 647.4 kB |

## Provenance

[Sandy City GIS, the publisher of this layer](https://gis.sandy.utah.gov/WebApplications/gismaps.html).
Converted from [the collection this table mirrors](https://data.source.coop/portolan-mirrors/sandy-utah-catalog/property-and-land-use/parcels/collection.json), on another Portolan catalog.
The conversion is in [this catalog's repository](https://github.com/cholmes/iceberg-testbed); the collection's own `description` states the writer, the dropped and cast columns and the file layout.
The table is `testbed.sandy_parcels`, Iceberg format version 3, current snapshot `2874924367116714727`.
