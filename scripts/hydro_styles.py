#!/usr/bin/env python3
"""The MapLibre style and thumbnail framing of every spatial hydrography collection.

This module holds the hydrography group's own data and nothing generic: the
eleven `SPECS`, the zoom range each archive was cut to (`TILE_ZOOM`) and how
each thumbnail is framed (`FRAMING`). The machinery that turns a spec into a
style document, writes it and checks it against the archive lives in
`scripts/visuals.py`, which every group's spec module shares; the functions
below are kept as the names the rest of the repository already calls.

`portolan add --pmtiles` writes a placeholder style: one layer, one flat
`#3388ff`, the same on all eleven siblings. A catalog browser shows those
eleven as cards side by side and they read as one dataset; the thumbnails are
rendered from the same files, so the flat colour is published twice.

This module is the generator for `hydrography/<name>/styles/default.json`.
The styles are generated, never hand-edited: change `SPECS` here and re-run

    python scripts/visuals.py --group hydrography
    python scripts/visuals.py --group hydrography --check

`tiles.install()` calls `visuals.write()` instead of copying the style
`portolan add` produced, so cutting tiles and writing styles cannot disagree.

Every field a style reads is a field the PMTiles archive actually carries:
`fields_used()` names them and `tests/test_hydro_styles.py` checks each one
against the archive's own `vector_layers` metadata when the archive is on
disk. Two fields a reader would want are not in the archives and cannot be
added without re-cutting multi-gigabyte tiles:

* **Stream order.** `StreamOrde` lives in `nhdplus-flowline-vaa`, a separate
  table; `nhd-flowline`'s tiles never had it. Flowlines are therefore styled
  by feature type (`FType`), with the line width carrying the hierarchy that
  stream order would have carried.
* **A catchment's own attributes.** `nhdplus-catchment` tiles carry only
  `AreaSqKm`, `GridCode`, `NHDPlusID`, `SourceFC` and `VPUID`, so the style
  steps on drainage area.

Pure stdlib, like `layout.py`.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402
import visuals  # noqa: E402

#: The group these specs describe.
GROUP = "hydrography"

#: Which cutter makes these archives. `portolan add --pmtiles` chooses the
#: zoom range and the thinning itself, which was right for eleven tables of
#: one region and is why there is no `TILING` here; `tiles.py` explains why
#: the standalone group needed the other cutter.
CUTTER = "portolan"

#: The zoom range each archive was cut to, read back from the PMTiles headers
#: `scripts/tiles.py` produced. A style MUST declare it: without it
#: MapLibre assumes the source runs to zoom 22, asks for a tile the archive
#: does not hold, and draws nothing.
#:
#: `check_tile_zoom()` re-reads the header of any archive that is on disk and
#: says so when this disagrees, so the constant cannot drift from the tiles
#: in a working tree that holds them. The tiles are gitignored, so a clone
#: that holds none still writes the right styles.
TILE_ZOOM: dict[str, tuple[int, int]] = {
    "nhd-flowline": (0, 11),
    "nhd-waterbody": (0, 12),
    "nhd-area": (0, 12),
    "nhdplus-catchment": (0, 12),
    "nhdplus-sink": (0, 7),
    "wbd-hu2": (0, 10),
    "wbd-hu4": (0, 11),
    "wbd-hu6": (0, 10),
    "wbd-hu8": (0, 10),
    "wbd-hu10": (0, 10),
    "wbd-hu12": (0, 10),
}

#: The shared MapLibre expression helpers, under the names these specs use.
#: They live in `visuals.py` so two groups cannot disagree about what a
#: legend-bearing expression looks like.
OTHER = visuals.OTHER
_zoom_width = visuals.zoom_width
_zoom_scaled = visuals.zoom_scaled
_match = visuals.match_expression
_step = visuals.step_expression


# ---------------------------------------------------------------------------
# The eleven styles.
#
# Palettes are colour-blind safe: the categorical ones are Okabe-Ito
# (nhd-flowline, nhd-waterbody, nhdplus-sink) and Paul Tol's muted set
# (nhd-area), neither of which relies on a red/green distinction; the
# sequential ones are single-hue light-to-dark ramps, which stay ordered
# under every common form of colour vision deficiency. No fill is paler than
# roughly 15% ink, so nothing reads as blank over a white card, and every
# polygon layer carries an outline in a darker tone of its own hue so a
# feature too small to fill a pixel still draws a stroke.
#
# Siblings differ by hue family as well as by what they encode, so the eleven
# cards do not read as one dataset.
# ---------------------------------------------------------------------------


def _flowline_layers(name: str) -> list[dict]:
    """Flowlines by feature type, width by how much water the type carries.

    `StreamOrde` is in `nhdplus-flowline-vaa`, not in these tiles, so feature
    type stands in for the hierarchy: a mapped stream or river is drawn
    heaviest, an artificial path through a waterbody and a coastline lighter,
    and the engineered classes -- canal, pipeline, conduit, connector -- are
    drawn thinner and dashed so they read as infrastructure rather than
    rivers.
    """
    colour = _match(
        "FType",
        [
            (460, "#0072B2"),  # Stream/River
            (558, "#56B4E9"),  # Artificial Path
            (336, "#D55E00"),  # Canal/Ditch
            (428, "#CC79A7"),  # Pipeline
            (566, "#000000"),  # Coastline
            (334, "#E69F00"),  # Connector
            (420, "#009E73"),  # Underground Conduit
        ],
        OTHER,
    )
    weight = _match(
        "FType",
        [(460, 1.0), (558, 0.7), (336, 0.6), (428, 0.5), (566, 1.1), (334, 0.5), (420, 0.5)],
        0.5,
    )
    width = _zoom_scaled([(0, 0.35), (5, 0.7), (8, 1.3), (11, 2.6)], weight)
    return [
        {
            "id": "flowline-engineered",
            "type": "line",
            "source": "data",
            "source-layer": name,
            "filter": ["match", ["get", "FType"], [336, 428, 420, 334], True, False],
            "layout": {"line-cap": "round", "line-join": "round"},
            "paint": {
                "line-color": colour,
                "line-width": width,
                "line-dasharray": [3, 1.5],
                "line-opacity": 0.9,
            },
        },
        {
            "id": "flowline-natural",
            "type": "line",
            "source": "data",
            "source-layer": name,
            "filter": ["match", ["get", "FType"], [336, 428, 420, 334], False, True],
            "layout": {"line-cap": "round", "line-join": "round"},
            "paint": {
                "line-color": colour,
                "line-width": width,
                "line-opacity": 0.9,
            },
        },
    ]


def _waterbody_layers(name: str) -> list[dict]:
    """Standing water by what kind of water body it is.

    The six `FType` classes are all populated. A lake or pond, the 85,587-row
    majority, is the strong blue; the rest are distinct hues so a reservoir
    does not read as a lake. The outline is what rescues the card: most of
    these polygons are smaller than a pixel at the full extent, and a flat
    pale fill with no stroke is why this collection read as near-blank.
    """
    colour = _match(
        "FType",
        [
            (390, "#0072B2"),  # Lake/Pond
            (436, "#CC79A7"),  # Reservoir
            (466, "#009E73"),  # Swamp/Marsh
            (361, "#E69F00"),  # Playa
            (378, "#56B4E9"),  # Ice Mass
            (493, "#D55E00"),  # Estuary
        ],
        OTHER,
    )
    return [
        {
            "id": "waterbody-fill",
            "type": "fill",
            "source": "data",
            "source-layer": name,
            "paint": {"fill-color": colour, "fill-opacity": 0.85},
        },
        {
            "id": "waterbody-outline",
            "type": "line",
            "source": "data",
            "source-layer": name,
            "paint": {
                "line-color": colour,
                "line-width": _zoom_width([(0, 0.8), (6, 1.1), (12, 1.6)]),
                "line-opacity": 1,
            },
        },
    ]


def _area_layers(name: str) -> list[dict]:
    """Mapped water-surface polygons by feature type, in a separate palette.

    Seventeen `FType` values occur. The nine with more than sixty features
    are named; the eight below that (three Areas of Complex Channels, one
    Bridge, one Levee, one Area to be Submerged, one Water Intake/Outflow,
    one Lock Chamber, fourteen Submerged Streams, seventeen Bay/Inlets) fall
    to the grey fallback rather than crowd the legend with classes a reader
    cannot see on the map.
    """
    colour = _match(
        "FType",
        [
            (484, "#DDCC77"),  # Wash
            (403, "#88CCEE"),  # Inundation Area
            (460, "#332288"),  # Stream/River
            (364, "#999933"),  # Foreshore
            (336, "#CC6677"),  # Canal/Ditch
            (431, "#AA4499"),  # Rapids
            (343, "#882255"),  # Dam/Weir
            (445, "#44AA99"),  # Sea/Ocean
            (455, "#117733"),  # Spillway
        ],
        OTHER,
    )
    return [
        {
            "id": "area-fill",
            "type": "fill",
            "source": "data",
            "source-layer": name,
            "paint": {"fill-color": colour, "fill-opacity": 0.8},
        },
        {
            "id": "area-outline",
            "type": "line",
            "source": "data",
            "source-layer": name,
            "paint": {
                "line-color": colour,
                "line-width": _zoom_width([(0, 0.7), (6, 1.0), (12, 1.5)]),
                "line-opacity": 1,
            },
        },
    ]


def _catchment_layers(name: str) -> list[dict]:
    """Catchments as thin outlines over a light fill stepped by drainage area.

    The archive carries no attribute but `AreaSqKm` that says anything about
    the water, so the fill is the quartiles of that column measured over all
    1,829,200 rows (0.016, 0.050, 0.150 and 0.845 km2). Five light classes
    in one blue-green ramp: at the full extent the 1.8 million outlines are
    the texture and the fill is the signal.
    """
    colour = _step(
        "AreaSqKm",
        "#f0f9e8",
        [(0.02, "#bae4bc"), (0.05, "#7bccc4"), (0.15, "#43a2ca"), (0.85, "#0868ac")],
    )
    return [
        {
            "id": "catchment-fill",
            "type": "fill",
            "source": "data",
            "source-layer": name,
            "paint": {"fill-color": colour, "fill-opacity": 0.7},
        },
        {
            "id": "catchment-outline",
            "type": "line",
            "source": "data",
            "source-layer": name,
            "paint": {
                "line-color": "#2b5f82",
                "line-width": _zoom_width([(0, 0.15), (6, 0.3), (12, 0.6)]),
                "line-opacity": 0.65,
            },
        },
    ]


def _sink_layers(name: str) -> list[dict]:
    """Sinks as points, coloured by why the sink is there.

    `PurpCode` has six values; `SE` (a sink at the edge of the elevation
    grid, 27,302 of 29,270) is the bulk, and the five rare codes are the
    interesting ones, so each gets its own hue and they are drawn last, on
    top. A white stroke keeps a point legible over both the fill of a dense
    cluster and a pale basemap.
    """
    colour = _match(
        "PurpCode",
        [
            ("SE", "#0072B2"),
            ("SP", "#D55E00"),
            ("SH", "#009E73"),
            ("SC", "#CC79A7"),
            ("SO", "#E69F00"),
            ("SD", "#000000"),
        ],
        OTHER,
    )
    stops = [(0, 0.8), (3, 1.6), (5, 2.6), (7, 4.5)]
    return [
        {
            "id": "sink-common",
            "type": "circle",
            "source": "data",
            "source-layer": name,
            "filter": ["match", ["get", "PurpCode"], ["SE", "SP"], True, False],
            "paint": {
                "circle-color": colour,
                "circle-radius": _zoom_width(stops),
                "circle-opacity": 0.8,
                "circle-stroke-color": "#ffffff",
                "circle-stroke-width": 0.3,
            },
        },
        {
            "id": "sink-rare",
            "type": "circle",
            "source": "data",
            "source-layer": name,
            "filter": ["match", ["get", "PurpCode"], ["SE", "SP"], False, True],
            "paint": {
                "circle-color": colour,
                "circle-radius": _zoom_width(stops, 1.8),
                "circle-opacity": 0.95,
                "circle-stroke-color": "#ffffff",
                "circle-stroke-width": 0.6,
            },
        },
    ]


#: One hue per WBD level, light to dark, with the outline weight that level
#: gets. The six levels nest: HU2 is three regions and HU12 is 4,453
#: sub-watersheds over the same ground, so a reader seeing two of these cards
#: has to be able to tell which level is which. Hue says the level; the
#: outline weight says it again, heaviest at the coarsest level, for a reader
#: who cannot use the hue. Inside a level the fill steps on `AreaSqKm` at
#: that level's own quartiles, so the legend is about this level's polygons
#: rather than a scale shared with levels a thousand times larger.
WBD_LEVELS: dict[str, dict] = {
    "wbd-hu2": {
        "label": "region",
        "ramp": ["#c6c7e8", "#8f91cf", "#332288"],
        "breaks": [400000, 700000],
        "outline": "#211657",
        "weight": [(0, 1.4), (6, 2.6), (10, 3.6)],
    },
    "wbd-hu4": {
        "label": "subregion",
        "ramp": ["#cfe9e4", "#8fd0c6", "#44aa99", "#1f6f63"],
        "breaks": [25000, 45000, 65000],
        "outline": "#14473f",
        "weight": [(0, 1.1), (6, 2.0), (11, 2.8)],
    },
    "wbd-hu6": {
        "label": "basin",
        "ramp": ["#d6ecd2", "#97cf8e", "#4a9e46", "#117733"],
        "breaks": [12000, 25000, 42000],
        "outline": "#0b4b20",
        "weight": [(0, 0.9), (6, 1.6), (10, 2.3)],
    },
    "wbd-hu8": {
        "label": "subbasin",
        "ramp": ["#f3e9c6", "#e6d890", "#ddcc77", "#a68c34"],
        "breaks": [1500, 2600, 4000],
        "outline": "#6b5a1f",
        "weight": [(0, 0.7), (6, 1.2), (10, 1.8)],
    },
    "wbd-hu10": {
        "label": "watershed",
        "ramp": ["#f6dcdf", "#e8a4ab", "#cc6677", "#8c3744"],
        "breaks": [250, 375, 560],
        "outline": "#5e222c",
        "weight": [(0, 0.5), (6, 0.9), (10, 1.3)],
    },
    "wbd-hu12": {
        "label": "subwatershed",
        "ramp": ["#f0dcee", "#d9a8d4", "#aa4499", "#73266a"],
        "breaks": [45, 76, 111],
        "outline": "#4d1a47",
        "weight": [(0, 0.2), (6, 0.4), (10, 0.9)],
        "outline_opacity": 0.8,
    },
}


def _wbd_layers(name: str) -> list[dict]:
    level = WBD_LEVELS[name]
    ramp, breaks = level["ramp"], level["breaks"]
    if len(ramp) != len(breaks) + 1:
        raise SystemExit(f"{name}: {len(ramp)} colours for {len(breaks)} breaks")
    colour = _step("AreaSqKm", ramp[0], list(zip(breaks, ramp[1:])))
    return [
        {
            "id": f"{name}-fill",
            "type": "fill",
            "source": "data",
            "source-layer": name,
            "paint": {"fill-color": colour, "fill-opacity": 0.75},
        },
        {
            "id": f"{name}-outline",
            "type": "line",
            "source": "data",
            "source-layer": name,
            "layout": {"line-join": "round"},
            "paint": {
                "line-color": level["outline"],
                "line-width": _zoom_width(level["weight"]),
                "line-opacity": level.get("outline_opacity", 0.95),
            },
        },
    ]


#: Per collection: the style's own name, the fields it reads, the sentence
#: `build_catalog.py` publishes as the style asset's description (the legend
#: in words, which is where the NHD numeric codes are decoded), and the
#: function that builds its layers.
SPECS: dict[str, dict] = {
    "nhd-flowline": {
        "name": "Flowlines by feature type",
        "fields": ["FType"],
        "legend": (
            "Line colour and width are the `FType` feature type: dark blue streams and "
            "rivers (460) drawn heaviest, light blue artificial paths through water "
            "bodies (558), a black coastline (566), and dashed engineered channels -- "
            "orange-red canals and ditches (336), pink pipelines (428), green underground "
            "conduits (420), amber connectors (334). Stream order is not in these tiles "
            "(it lives in `nhdplus-flowline-vaa`), so feature type carries the hierarchy. "
            "`nhd-fcode` decodes the codes."
        ),
        "layers": _flowline_layers,
    },
    "nhd-waterbody": {
        "name": "Water bodies by type",
        "fields": ["FType"],
        "legend": (
            "Fill and outline are the `FType` feature type: blue lakes and ponds (390), "
            "pink reservoirs (436), green swamps and marshes (466), amber playas (361), "
            "pale blue ice masses (378), orange-red estuaries (493). Every polygon is "
            "outlined as well as filled, so a pond too small to cover a pixel at the full "
            "extent still draws. `nhd-fcode` decodes the codes."
        ),
        "layers": _waterbody_layers,
    },
    "nhd-area": {
        "name": "Water-surface areas by type",
        "fields": ["FType"],
        "legend": (
            "Fill and outline are the `FType` feature type: sand washes (484), pale blue "
            "inundation areas (403), indigo stream and river surfaces (460), olive "
            "foreshore (364), rose canals and ditches (336), purple rapids (431), wine "
            "dams and weirs (343), teal sea and ocean (445), green spillways (455). The "
            "eight types with fewer than sixty features each are grey. `nhd-fcode` "
            "decodes the codes."
        ),
        "layers": _area_layers,
    },
    "nhdplus-catchment": {
        "name": "Catchments by drainage area",
        "fields": ["AreaSqKm"],
        "legend": (
            "Thin outlines over a fill stepped at the quartiles of `AreaSqKm` measured "
            "over all 1,829,200 catchments -- 0.02, 0.05, 0.15 and 0.85 km2 -- palest for "
            "the smallest, dark blue for the largest. The catchment tiles carry no other "
            "attribute of the water: a catchment's flow and its stream order are in "
            "`nhdplus-eromma` and `nhdplus-flowline-vaa`, joined on `NHDPlusID`."
        ),
        "layers": _catchment_layers,
    },
    "nhdplus-sink": {
        "name": "Sinks by purpose code",
        "fields": ["PurpCode"],
        "legend": (
            "A point per sink, coloured by `PurpCode`: blue `SE` sinks at the edge of the "
            "elevation grid (27,302 of 29,270), orange-red `SP` playa sinks (1,925), and "
            "the four rare codes drawn larger and on top -- green `SH`, pink `SC`, amber "
            "`SO`, black `SD`."
        ),
        "layers": _sink_layers,
    },
}

for _name, _level in WBD_LEVELS.items():
    _code = "HUC" + _name.removeprefix("wbd-hu")
    SPECS[_name] = {
        "name": f"{_level['label'].title()} boundaries by area",
        "fields": ["AreaSqKm"],
        "legend": (
            f"One hue per watershed-boundary level so the six nested levels do not read "
            f"as one dataset, with the outline weight heaviest at the coarsest level. "
            f"Within this level the fill steps on `AreaSqKm` at "
            f"{', '.join(f'{b:,}' for b in _level['breaks'])} km2, which are this level's "
            f"own quartiles. Each polygon is one {_level['label']}, keyed by `{_code}`."
        ),
        "layers": _wbd_layers,
    }


#: How each collection is framed, and why.
#:
#: **A, full extent** for the six watershed-boundary levels and for the
#: sinks. The boundary levels are what full-extent framing is for, and the
#: six cards are told apart by hue, outline weight and how many polygons
#: cover the same ground -- three regions at HU2 against 4,453
#: subwatersheds at HU12. The sinks are framed whole because their archive
#: stops at zoom 7: there is no detail to zoom into.
#:
#: **B, a 3:2 window** for the four dense NHD layers, each on a different
#: part of California so no two cards show the same ground. Each centre is
#: the densest cell for that layer at that zoom, measured over the prepared
#: Parquet; each window is at the archive's own maximum zoom, where tile
#: thinning stops and a continuous fabric has no holes.
FRAMING: dict[str, dict] = {
    # The one bbox far enough from 3:2 that the default `MAX_CONTEXT` cap
    # left the card at 1.325:1, which letterboxes in a 3:2 browser card. It
    # is three HU2 regions over a wide, short footprint, so widening to the
    # frame costs context nobody needs: the skill's `--max-context 99`.
    "wbd-hu2": {"strategy": "A", "max_context": 99},
    "wbd-hu4": {"strategy": "A"},
    "wbd-hu6": {"strategy": "A"},
    "wbd-hu8": {"strategy": "A"},
    "wbd-hu10": {"strategy": "A"},
    "wbd-hu12": {"strategy": "A"},
    "nhdplus-sink": {"strategy": "A"},
    "nhd-flowline": {
        "strategy": "B", "center": (-119.1719, 37.0449), "zoom": 11,
        "where": "the southern Sierra Nevada, 80,095 flowlines in the cell",
    },
    "nhdplus-catchment": {
        "strategy": "B", "center": (-120.0378, 37.7917), "zoom": 12,
        "where": "the Stanislaus and Tuolumne headwaters, 36,936 catchments",
    },
    "nhd-waterbody": {
        "strategy": "B", "center": (-121.2281, 39.0585), "zoom": 12,
        "where": "the Yuba and Bear river lakes, the densest cell of 5,400 water "
                 "bodies, one level deeper so the small ponds are legible",
    },
    "nhd-area": {
        "strategy": "B", "center": (-121.4862, 38.2), "zoom": 10,
        "where": "the Sacramento-San Joaquin Delta and Suisun Bay, 665 areas",
    },
}


# --- The names the rest of the repository calls ----------------------------
# Thin delegations to `visuals.py`, which holds the machinery every group's
# specs share. Kept here because this module was the generator before there
# was a second group with tiles of its own.


def names() -> list[str]:
    """The eleven hydrography collections that have a style, in `tables.json` order."""
    return visuals.names(GROUP)


def fields_used(name: str) -> list[str]:
    return visuals.fields_used(name)


def legend(name: str) -> str:
    return visuals.legend(name)


def style(name: str) -> dict:
    return visuals.style(name)


def style_text(name: str) -> str:
    return visuals.style_text(name)


def style_path(name: str) -> Path:
    return visuals.style_path(name)


def write(name: str) -> bool:
    return visuals.write(name)


def pmtiles_zoom(path: Path) -> tuple[int, int]:
    return visuals.pmtiles_zoom(path)


def local_pmtiles(name: str) -> Path | None:
    return visuals.local_pmtiles(name)


def pmtiles_fields(path: Path) -> dict[str, set[str]]:
    return visuals.pmtiles_fields(path)


def check_tile_zoom() -> list[str]:
    return visuals.check_tile_zoom(names())


def main(argv: list[str] | None = None) -> int:
    """`python scripts/hydro_styles.py` still works: it is `visuals.py` on this group."""
    argv = sys.argv[1:] if argv is None else argv
    return visuals.main([*argv, "--group", GROUP] if "--group" not in argv else argv)


if __name__ == "__main__":
    raise SystemExit(main())
