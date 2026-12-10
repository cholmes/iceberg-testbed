#!/usr/bin/env python3
"""The standalone group's own tiles, styles and thumbnail framing.

Ten of the thirteen standalone tables are the whole of the collection they
were converted from, so the tiles, styles and thumbnail that collection
publishes show exactly these rows and are referenced in place. Six are not,
and this module is what the six get instead:

* `census-blocks-ca` is one state of a national table, and the tileset it
  borrowed covered every state;
* `airports-edits` is a 2,290-row edit history of three European regions,
  and the tileset it borrowed showed every OpenStreetMap aerodrome on earth;
* `firms-detections-2025` and `firms-detections-live` borrowed the same
  tileset, the same three styles and the same thumbnail from the same
  upstream collection -- so the pair was indistinguishable, and neither
  picture was of the rows the table holds;
* `mangrove-extent-annual` borrowed a tileset holding every annual release
  from 1985 to 2025, where this table's current snapshot is 2025 alone;
* `osm-airfield-features` holds the same rows as its source, but that
  collection's tileset starts at zoom 6 over global bounds, so the first
  view of the collection in a browser was an empty map.

Each entry carries three decisions that are really one: which rows and
columns are tiled (`TILING`), what zoom range the archive was cut to
(`TILE_ZOOM`), and how the style draws what came out (`SPECS`). The
machinery is in `visuals.py`, shared with every other group.

    python scripts/tile_source.py --group standalone     # the rows to tile
    python scripts/tiles.py --group standalone            # cut, style, install
    python scripts/thumbs.py --group standalone --port 13681
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import visuals  # noqa: E402

#: The group these specs describe.
GROUP = "standalone"

#: These archives are cut by tippecanoe over the rows `tile_source.py`
#: writes, not by `portolan add`: see `tiles.py` for why.
CUTTER = "tippecanoe"

OTHER = visuals.OTHER
_zoom_width = visuals.zoom_width
_match = visuals.match_expression
_step = visuals.step_expression


#: The zoom range each archive was cut to. `tiles.py` refuses an archive
#: whose header disagrees with this, and `visuals.check_tile_zoom()` reports
#: a disagreement in any working tree that holds the archives.
#:
#: Chosen per table against two limits: the top zoom has to be deep enough
#: that a reader can see individual features, and the archive has to stay
#: small enough to publish through a gateway that fails on very large
#: multipart uploads. Where the two collided the rows were thinned in SQL
#: (`TILING`) rather than the top zoom lowered, because a reader who zooms
#: in and finds nothing has been told something false, while a reader looking
#: at a stated sample has not.
TILE_ZOOM: dict[str, tuple[int, int]] = {
    "osm-airfield-features": (0, 11),
    "census-blocks-ca": (0, 11),
    "firms-detections-2025": (0, 6),
    "airports-edits": (0, 10),
    "mangrove-extent-annual": (0, 8),
    "firms-detections-live": (0, 6),
}

#: One in how many rows of `firms-detections-2025` is tiled. The table holds
#: 58,352,900 detections for the year; a uniform 1-in-20 sample is 2.9
#: million, which cuts to an archive of a few tens of megabytes and draws the
#: same picture at every zoom this archive reaches. The sample is taken by
#: hashing six measured columns rather than by `USING SAMPLE`, so the same
#: rows come out of every run and the archive does not churn.
FIRMS_SAMPLE = 20

#: The newest acquisition date in the `firms-detections-live` snapshot the
#: tiles were cut from. The style steps on the age of a detection against it,
#: so the legend says what it means in days rather than in dates that mean
#: nothing a month later -- and the asset description says which snapshot.
LIVE_NEWEST = "2026-12-08"


def _firms_month_colours() -> list[tuple[int, str]]:
    """Twelve months, cold blue in winter through red at the August peak.

    A cyclic hue ramp rather than a sequential one: a year of fire has two
    hemispheres' seasons in it, and a reader asking "when did this burn"
    needs to tell January from July, not to rank them.
    """
    return [
        (1, "#2c7bb6"), (2, "#4196bc"), (3, "#5bb2c3"), (4, "#8fcfae"),
        (5, "#c6e59a"), (6, "#f1f0a0"), (7, "#fdd778"), (8, "#f98e52"),
        (9, "#ea5c3d"), (10, "#d7342c"), (11, "#a51f28"), (12, "#6e1b2d"),
    ]


def _airfield_layers(name: str) -> list[dict]:
    """Airfield features by what kind of airfield feature they are.

    One `class` column, eight populated values, and three geometry kinds in
    one tile layer: a runway is a line, an apron a polygon, a helipad often a
    single node. So the same `match` paints a fill, a line and a circle
    layer, drawn in that order -- aprons under the lines that cross them,
    nodes on top -- and the width ramp keeps a runway visible as a hairline
    at zoom 0 and a drawn strip by zoom 11.
    """
    colour = _match(
        "class",
        [
            ("runway", "#1b3a5c"),       # the feature everything else serves
            ("taxiway", "#3f7fa6"),
            ("taxilane", "#7fb2cc"),
            ("apron", "#c2a06a"),
            ("airport_gate", "#8c6bb1"),
            ("helipad", "#d94f3d"),
            ("stopway", "#4f8c5a"),
            ("launchpad", "#111111"),
        ],
        OTHER,
    )
    weight = _match(
        "class",
        [("runway", 1.0), ("taxiway", 0.5), ("taxilane", 0.4), ("stopway", 0.6)],
        0.5,
    )
    return [
        {
            "id": "airfield-areas",
            "type": "fill",
            "source": "data",
            "source-layer": name,
            "filter": ["==", ["geometry-type"], "Polygon"],
            "paint": {"fill-color": colour, "fill-opacity": 0.55},
        },
        {
            "id": "airfield-lines",
            "type": "line",
            "source": "data",
            "source-layer": name,
            "filter": ["==", ["geometry-type"], "LineString"],
            "layout": {"line-cap": "butt", "line-join": "round"},
            "paint": {
                "line-color": colour,
                "line-width": visuals.zoom_scaled(
                    [(0, 0.4), (4, 0.6), (8, 1.4), (11, 4.0)], weight
                ),
                "line-opacity": 0.95,
            },
        },
        {
            "id": "airfield-points",
            "type": "circle",
            "source": "data",
            "source-layer": name,
            "filter": ["==", ["geometry-type"], "Point"],
            "paint": {
                "circle-color": colour,
                "circle-radius": _zoom_width([(0, 0.6), (6, 1.6), (11, 4.5)]),
                "circle-stroke-width": 0.3,
                "circle-stroke-color": "#ffffff",
                "circle-opacity": 0.9,
            },
        },
    ]


def _census_layers(name: str) -> list[dict]:
    """Blocks by how many people live in each square kilometre of them.

    The breaks are the quartiles of `pop_density` over the populated blocks
    (1,459, 3,867, 6,444 and 9,093 people per km2), and the first class is
    the 142,132 blocks with nobody in them at all, which a sequential ramp
    starting at its palest tone would otherwise hide: they are drawn in grey
    instead, outside the ramp. A single-hue purple ramp above that, and a
    thin outline in the darkest tone so a city block too small to fill a
    pixel still draws.
    """
    fill = _step(
        "pop_density",
        "#d8d8d4",  # no population: outside the ramp, and stated as such
        [
            (0.0001, "#efedf5"),
            (1459.5, "#dadaeb"),
            (3866.5, "#bcbddc"),
            (6443.9, "#9e9ac8"),
            (9093.2, "#756bb1"),
            (16532.0, "#4a1486"),
        ],
    )
    return [
        {
            "id": "blocks-fill",
            "type": "fill",
            "source": "data",
            "source-layer": name,
            "paint": {"fill-color": fill, "fill-opacity": 0.85},
        },
        {
            "id": "blocks-outline",
            "type": "line",
            "source": "data",
            "source-layer": name,
            "paint": {
                "line-color": "#4a1486",
                "line-width": _zoom_width([(0, 0.05), (8, 0.15), (11, 0.5)]),
                "line-opacity": 0.5,
            },
        },
    ]


def _firms_2025_layers(name: str) -> list[dict]:
    """A year of fire detections, coloured by the month each was acquired.

    The whole of 2025 is in one archive, so what a reader wants from it is
    *when*: the monsoon-season fires of central Africa in January are a
    different event from the boreal August the same picture holds. `month`
    is an integer 1-12 in the tiles, and the `match` over it is the legend.
    """
    return [
        {
            "id": "detections",
            "type": "circle",
            "source": "data",
            "source-layer": name,
            "paint": {
                "circle-color": _match("month", _firms_month_colours(), OTHER),
                # A sampled year is sparse: at the zoom that holds a
                # continent, a 0.35 px dot is a dot nobody sees.
                "circle-radius": _zoom_width([(0, 0.7), (3, 1.6), (6, 3.0)]),
                "circle-opacity": 0.75,
            },
        }
    ]


def _firms_live_layers(name: str) -> list[dict]:
    """The rolling window, coloured by how old each detection is.

    The sibling 2025 table is a finished year and is coloured by month. This
    one is a window that moves, and the only question a reader has about a
    moving window is which end of it a detection came from, so `age_days` --
    days before the newest acquisition in the snapshot the tiles were cut
    from -- is what the colour says. Five days per class, and the newest
    class is drawn largest and last so the leading edge of the window is
    what the eye finds first.
    """
    colour = _step(
        "age_days",
        "#7f0000",
        [(5, "#d7301f"), (10, "#fc8d59"), (15, "#fdcc8a")],
    )
    return [
        {
            "id": "detections-older",
            "type": "circle",
            "source": "data",
            "source-layer": name,
            "filter": [">=", ["get", "age_days"], 5],
            "paint": {
                "circle-color": colour,
                "circle-radius": _zoom_width([(0, 0.35), (3, 0.9), (6, 2.0)]),
                "circle-opacity": 0.7,
            },
        },
        {
            "id": "detections-newest",
            "type": "circle",
            "source": "data",
            "source-layer": name,
            "filter": ["<", ["get", "age_days"], 5],
            "paint": {
                "circle-color": colour,
                "circle-radius": _zoom_width([(0, 0.6), (3, 1.4), (6, 3.0)]),
                "circle-opacity": 0.9,
            },
        },
    ]


def _airports_edits_layers(name: str) -> list[dict]:
    """The edited aerodromes, by the class each was tagged with.

    2,290 features in three European regions, two thirds of them polygons
    and the rest nodes, so a fill layer and a circle layer share one
    `match`. Paul Tol's bright set: eight classes that stay apart from each
    other and from the hydrography siblings' palettes.
    """
    colour = _match(
        "class",
        [
            ("international_airport", "#4477AA"),
            ("airport", "#66CCEE"),
            ("regional_airport", "#228833"),
            ("municipal_airport", "#CCBB44"),
            ("private_airport", "#EE6677"),
            ("military_airport", "#AA3377"),
            ("airstrip", "#BBBBBB"),
            ("heliport", "#EE8866"),
        ],
        OTHER,
    )
    return [
        {
            "id": "aerodrome-areas",
            "type": "fill",
            "source": "data",
            "source-layer": name,
            "filter": ["==", ["geometry-type"], "Polygon"],
            "paint": {"fill-color": colour, "fill-opacity": 0.7},
        },
        {
            "id": "aerodrome-area-outline",
            "type": "line",
            "source": "data",
            "source-layer": name,
            "filter": ["==", ["geometry-type"], "Polygon"],
            "paint": {"line-color": colour, "line-width": 0.8, "line-opacity": 0.9},
        },
        {
            "id": "aerodrome-points",
            "type": "circle",
            "source": "data",
            "source-layer": name,
            "filter": ["==", ["geometry-type"], "Point"],
            "paint": {
                "circle-color": colour,
                # Large enough at the zoom that holds all three regions for
                # the class colours to be told apart, which is the whole
                # point of colouring by class.
                "circle-radius": _zoom_width([(0, 1.6), (5, 4.0), (10, 8.0)]),
                "circle-stroke-width": 0.5,
                "circle-stroke-color": "#ffffff",
            },
        },
    ]


def _mangrove_layers(name: str) -> list[dict]:
    """The 2025 mangrove extent, by how large each patch is.

    1,551,714 polygons, almost all of them small: a mangrove patch is a
    coastal fringe a few hundred metres wide, and `area_ha` runs over five
    orders of magnitude. The fill steps on it at 1, 10, 100 and 1,000
    hectares -- a teal-to-dark-green ramp, so the great deltas read as the
    dark cores they are -- and every patch carries an outline, which is what
    keeps a fringe narrower than a pixel from vanishing at low zoom.
    """
    fill = _step(
        "area_ha",
        "#c7e9b4",
        [(1, "#7fcdbb"), (10, "#41b6c4"), (100, "#1d7b6e"), (1000, "#0b4d3c")],
    )
    return [
        {
            "id": "mangrove-fill",
            "type": "fill",
            "source": "data",
            "source-layer": name,
            "paint": {"fill-color": fill, "fill-opacity": 0.9},
        },
        {
            "id": "mangrove-outline",
            "type": "line",
            "source": "data",
            "source-layer": name,
            "paint": {
                "line-color": fill,
                "line-width": _zoom_width([(0, 0.35), (4, 0.5), (8, 1.0)]),
                "line-opacity": 0.95,
            },
        },
    ]


#: Per collection: the style's own name, the fields it reads, the sentence
#: `build_catalog.py` publishes as the style asset's description (the legend
#: in words), and the function that builds its layers.
SPECS: dict[str, dict] = {
    "osm-airfield-features": {
        "name": "Airfield features by class",
        "fields": ["class"],
        "legend": (
            "Colour is the `class` column, all eight values populated: dark navy runways "
            "(66,758), mid-blue taxiways (295,291, the bulk of the table), pale blue "
            "taxilanes (19,725), sand aprons (48,791), purple airport gates (21,707), red "
            "helipads (71,079), green stopways (3,864) and black launchpads (78). The "
            "class also sets the line width, so a runway stays visible as a hairline at "
            "zoom 0 where a taxilane does not. One `match` paints all three geometry "
            "kinds the column mixes: polygons, lines and nodes."
        ),
        "layers": _airfield_layers,
    },
    "census-blocks-ca": {
        "name": "Blocks by population density",
        "fields": ["pop_density"],
        "legend": (
            "Fill steps on `pop_density`, people per square kilometre of land, at the "
            "quartiles of the populated blocks: 1,459, 3,867, 6,444 and 9,093, with a "
            "sixth class above 16,532. The 142,132 blocks of 519,723 with no population "
            "at all are grey rather than the palest tone of the ramp, because an empty "
            "block and a nearly empty one are different answers. Every block is outlined "
            "as well as filled, so a city block too small to cover a pixel still draws."
        ),
        "layers": _census_layers,
    },
    "firms-detections-2025": {
        "name": "Detections by month of 2025",
        "fields": ["month"],
        "legend": (
            "A point per detection, coloured by `month`, 1 to 12: cold blue in January "
            "through to dark red in December, with the warm tones on the August peak "
            "(8,403,769 detections, against 3,367,317 in December). A year of fire has "
            "both hemispheres' seasons in it, so the ramp is cyclic rather than ordered. "
            "The archive holds a stated uniform sample of the table, not all 58,352,900 "
            "rows: the asset description says which."
        ),
        "layers": _firms_2025_layers,
    },
    "airports-edits": {
        "name": "Edited aerodromes by class",
        "fields": ["class"],
        "legend": (
            "Fill and node colour are the `class` tag, all eight values populated: blue "
            "international airports (114), light blue airports (1,555), green regional "
            "(34), yellow municipal (14), red private (17), magenta military (119), grey "
            "airstrips (326) and orange heliports (111). Polygons are filled and "
            "outlined, nodes are drawn as circles, which is the two geometry kinds this "
            "edit history holds."
        ),
        "layers": _airports_edits_layers,
    },
    "mangrove-extent-annual": {
        "name": "Mangrove patches by area",
        "fields": ["area_ha"],
        "legend": (
            "Fill and outline step on `area_ha`, the patch's own area in hectares, at 1, "
            "10, 100 and 1,000 -- pale teal for the smallest fringes through to dark "
            "green for the great delta forests. The tiles hold the 1,551,714 polygons of "
            "the current snapshot, which is the 2025 release alone; the earlier releases "
            "are earlier snapshots of the table and are not in this archive."
        ),
        "layers": _mangrove_layers,
    },
    "firms-detections-live": {
        "name": "Detections by age in the window",
        "fields": ["age_days"],
        "legend": (
            "A point per detection, coloured by `age_days` -- days before the newest "
            f"acquisition in the snapshot the tiles were cut from, {LIVE_NEWEST} -- "
            "stepped every five days: pale amber at the trailing edge of the window, "
            "dark red for the newest five days, which are also drawn largest and on top. "
            "The sibling `firms-detections-2025` is a finished year and is coloured by "
            "month; this table is a window that moves, and its colour says which end of "
            "the window a detection came from."
        ),
        "layers": _firms_live_layers,
    },
}


#: Which rows and columns reach the tiles, and the tippecanoe flags that cut
#: them. `{table}` is substituted by `tile_source.py` with an
#: `iceberg_scan()` of the table; `source: "published"` reads the published
#: table instead of the local build, which is what `firms-detections-live`
#: needs -- a scheduled job appends to it, so the local build is whatever was
#: last built here while the published table is what the collection
#: describes.
#:
#: Only the columns a style reads are tiled. An archive carrying a column no
#: style uses is paid for on every tile request a reader makes.
TILING: dict[str, dict] = {
    "osm-airfield-features": {
        "holds": (
            "It is cut from every row of the table, from zoom 0 -- which is the whole "
            "reason it exists: the tileset this collection used to borrow starts at "
            "zoom 6 over global bounds, so a reader who opened the collection at its "
            "own extent saw an empty map."
        ),
        "sql": """
            SELECT class, geometry AS geom
            FROM {table}
        """,
        # Half a million features, three geometry kinds, global. Zoom 11 is
        # where an apron reads as an apron; `--drop-densest-as-needed` is
        # what keeps the low zooms inside a tile's byte budget, and
        # `--no-tile-size-limit` is deliberately not passed: a tile nobody
        # can download is not a tile.
        "tippecanoe": [
            "-Z0", "-z11",
            "--drop-densest-as-needed",
            "--simplification=4",
            "--hilbert",
        ],
    },
    "census-blocks-ca": {
        "holds": (
            "It is cut from all 519,723 blocks of this table, which is California alone; the "
            "tileset this collection used to borrow covered every state."
        ),
        "sql": """
            -- A block with no land area -- the water blocks that tile the
            -- coast and the rivers -- has a null density, because its
            -- population is divided by zero. Nobody lives in one, so it
            -- belongs in the style's "no population" class rather than
            -- reaching the `step` as a null, which MapLibre cannot
            -- evaluate and paints opaque black.
            SELECT coalesce(pop_density, 0.0) AS pop_density, geometry AS geom
            FROM {table}
        """,
        # A continuous fabric: blocks tile California edge to edge with no
        # gaps, so `--coalesce-densest-as-needed` (which merges neighbours
        # rather than dropping them) keeps the fabric whole at low zoom
        # where dropping would punch holes in it.
        "tippecanoe": [
            "-Z0", "-z11",
            "--coalesce-densest-as-needed",
            "--simplification=6",
            "--hilbert",
        ],
    },
    "firms-detections-2025": {
        "holds": (
            f"Not every row: a uniform 1-in-{FIRMS_SAMPLE} sample of the table's "
            "58,352,900 detections, taken by hashing six measured columns so the same "
            "rows come out of every run. Tiling the whole year would make an archive no reader "
            "could load; a sample a reader has been told about is not a picture of "
            "other data."
        ),
        "sql": f"""
            SELECT month(acq_date)::INTEGER AS month, geometry AS geom
            FROM {{table}}
            WHERE abs(hash(acq_datetime, brightness, bright_t31, scan, track, frp))
                  % {FIRMS_SAMPLE} = 0
        """,
        "tippecanoe": ["-Z0", "-z6", "--drop-densest-as-needed", "--hilbert"],
    },
    "airports-edits": {
        "holds": (
            "It is cut from all 2,290 rows of this edit history and keeps every one of "
            "them at every zoom; the tileset this collection used to borrow showed every "
            "OpenStreetMap aerodrome on earth."
        ),
        "sql": """
            SELECT class, geometry AS geom
            FROM {table}
        """,
        # 2,290 features: nothing to thin, and `-r1` keeps every one of them
        # at every zoom rather than thinning the low ones by density.
        "tippecanoe": ["-Z0", "-z10", "-r1", "--hilbert"],
    },
    "mangrove-extent-annual": {
        "holds": (
            "It is cut from the 1,551,714 polygons of the table's current snapshot, which is "
            "the 2025 release alone. The earlier annual releases are earlier snapshots "
            "of this table; the tileset this collection used to borrow held every "
            "release from 1985 to 2025 at once."
        ),
        "sql": """
            SELECT round(ST_Area_Spheroid(geom) / 10000.0, 4) AS area_ha,
                   geom
            FROM {table}
        """,
        # 1.55 million coastal polygons, most of them a few hectares. Zoom 8
        # is where a fringe is a shape rather than a dot, and the gamma
        # setting keeps the small polygons rather than letting the drop
        # thin out the whole fringe.
        "tippecanoe": [
            "-Z0", "-z8",
            "--drop-densest-as-needed",
            "--simplification=6",
            "--hilbert",
        ],
    },
    "firms-detections-live": {
        "holds": (
            f"It is cut from all 953,577 detections the published table carried on "
            f"{LIVE_NEWEST}: a dated picture of a table that grows, not a live feed. "
            "Those rows are the acquisition days 2026-11-19 to 2026-11-21 and "
            "2026-12-01 to 2026-12-08 -- what the appends have put there, gap and "
            "all. A scheduled job appends a newer snapshot of the source's 7-day "
            "window every day and does not re-cut these tiles."
        ),
        "source": "published",
        "sql": f"""
            SELECT date_diff('day', acq_date, DATE '{LIVE_NEWEST}')::INTEGER AS age_days,
                   geometry AS geom
            FROM {{table}}
        """,
        "tippecanoe": ["-Z0", "-z6", "--drop-densest-as-needed", "--hilbert"],
    },
}


#: How each thumbnail is framed, and why. Strategy A is the collection's full
#: extent reshaped to 3:2; strategy B is a 3:2 window at a named centre and
#: zoom, for a table whose full extent is mostly empty ocean.
#:
#: The two FIRMS collections are framed differently on purpose as well as
#: styled differently: the finished year is shown whole, because a year of
#: fire is a global picture, and the moving window is shown over the one
#: region burning through it, where the recency ramp is legible.
FRAMING: dict[str, dict] = {
    # Not Los Angeles, dense as its helipads are: `census-blocks-ca` is
    # framed there, and two cards on the same ground are two cards that look
    # alike -- which `tests/test_thumbs.py` refuses.
    "osm-airfield-features": {
        "strategy": "B", "center": (-97.1, 32.85), "zoom": 10,
        "where": "the Dallas-Fort Worth metroplex: DFW's seven parallel runways, "
                 "Love Field, Alliance, Meacham and the general-aviation fields "
                 "between them",
    },
    "census-blocks-ca": {
        "strategy": "B", "center": (-118.2437, 34.0522), "zoom": 11,
        "where": "central Los Angeles, where the density ramp uses its whole range",
    },
    # Not the table's full extent: a year of global detections reaches
    # both poles, and a 3:2 frame around that is the whole world at zoom
    # 0.5 -- two Australias, an Antarctica, and fire too small to see.
    # This window is also well clear of the one the live sibling is framed
    # on, and the months in it run right round the ramp: Indochina burns
    # in spring, Indonesia in autumn, northern Australia towards the end
    # of the year.
    "firms-detections-2025": {
        "strategy": "B", "center": (115.0, 0.0), "zoom": 2.4,
        "where": "maritime and mainland South-East Asia with northern "
                 "Australia, where one year holds three burning seasons in "
                 "three different months",
    },
    "airports-edits": {"strategy": "A"},
    "mangrove-extent-annual": {
        "strategy": "B", "center": (89.1, 21.95), "zoom": 8,
        "where": "the Sundarbans, the largest contiguous mangrove forest in the data",
    },
    "firms-detections-live": {
        # The densest ground in this snapshot is the Sahel, but the
        # sibling's frame reaches across Africa and no two cards in this
        # catalog may show the same ground. Central South America is the
        # next densest -- 75,053 of the 953,577 detections -- and is well
        # clear of it.
        "strategy": "B", "center": (-58.0, -15.0), "zoom": 4,
        "where": "central Brazil, Bolivia and Paraguay, the most active region in "
                 "this window that the 2025 sibling's frame does not reach",
    },
}


def names() -> list[str]:
    """The six standalone collections whose visuals are cut here."""
    return visuals.names(GROUP)
