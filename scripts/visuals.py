#!/usr/bin/env python3
"""The one module that knows how a collection's own visuals are made.

A collection either **borrows** its tiles, styles and thumbnail from the
source collection it was converted from, or this catalog **cuts its own**.
`layout.has_own_visuals()` says which, from `own_visuals` in
`scripts/tables.json`; this module is everything the second kind needs that
is not a path:

* the registry: which group's spec module describes a collection, so
  `tiles.py`, `thumbs.py` and `build_catalog.py` all ask one place rather
  than naming `hydro_styles` (or any other group's module) themselves;
* the style machinery: the MapLibre expression helpers every spec uses, the
  style document each spec's layers go into, and writing it to the path
  `layout.tiles_path()` composes;
* the PMTiles header reader, which is how a style's declared zoom range and
  the fields it reads are checked against the archive that has to carry
  them.

A group's spec module holds only its own data -- `SPECS`, `TILE_ZOOM` and
`FRAMING`, keyed by collection -- so adding a group's visuals is a new spec
module and a line in `SPEC_MODULES`, not a second copy of this.

Pure stdlib, like `layout.py`: every script imports it.

    python scripts/visuals.py            # rewrite every style
    python scripts/visuals.py --check    # fail if any style file is out of date
"""

from __future__ import annotations

import argparse
import gzip
import importlib
import json
import sys
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402

#: Which module describes each group's own visuals. Imported on demand so
#: `layout`-only callers (and a group whose module needs DuckDB) pay nothing.
SPEC_MODULES: dict[str, str] = {
    "hydrography": "hydro_styles",
    "standalone": "standalone_styles",
}

#: Grey for anything a `match` does not name. Readable on white and on a pale
#: street canvas, and never mistaken for one of the named classes.
OTHER = "#9a9a9a"


def spec_module(group: str) -> ModuleType:
    """The module holding one group's visual specs."""
    if group not in SPEC_MODULES:
        raise SystemExit(f"group {group!r} has no visual specs")
    return importlib.import_module(SPEC_MODULES[group])


def module_of(name: str) -> ModuleType:
    """The spec module that describes this collection's visuals."""
    return spec_module(layout.group_of(name))


def names(group: str | None = None) -> list[str]:
    """Every collection whose visuals this catalog cuts, in `tables.json` order."""
    return layout.own_visual_names(group)


def spec(name: str) -> dict:
    """One collection's visual spec: its style name, fields, legend and layers."""
    specs = module_of(name).SPECS
    if name not in specs:
        raise SystemExit(f"no style spec for {name!r}")
    return specs[name]


def style_name(name: str) -> str:
    """The style's own name, which is also its asset title."""
    return spec(name)["name"]


def fields_used(name: str) -> list[str]:
    """The tile fields this collection's style reads."""
    return list(spec(name)["fields"])


def legend(name: str) -> str:
    """The style's legend in words, for the style asset's description."""
    return spec(name)["legend"]


def tile_zoom(name: str) -> tuple[int, int]:
    """The zoom range the collection's archive was cut to.

    A style MUST declare it: without it MapLibre assumes the source runs to
    zoom 22, asks for a tile the archive does not hold, and draws nothing.
    """
    return module_of(name).TILE_ZOOM[name]


def tiling(name: str) -> dict:
    """How the collection's archive is cut: the rows to tile and the flags.

    A group whose cutter chooses both for itself (`portolan add`, which the
    hydrography group uses) declares no `TILING`, and this answers an empty
    plan.
    """
    plans = getattr(module_of(name), "TILING", {})
    return plans.get(name, {})


def framing(name: str) -> dict:
    """How the collection's thumbnail is framed, and why. See `thumbs.py`."""
    return module_of(name).FRAMING[name]


# --- MapLibre expression helpers -------------------------------------------
# Shared by every group's specs, so two groups cannot disagree about what a
# legend-bearing expression looks like.


def zoom_width(stops: list[tuple[float, float]], scale: float = 1.0) -> list:
    """A `line-width`/`circle-radius` ramp over zoom."""
    out: list = ["interpolate", ["linear"], ["zoom"]]
    for zoom, value in stops:
        out += [zoom, round(value * scale, 4)]
    return out


def zoom_scaled(stops: list[tuple[float, float]], factor: object) -> list:
    """The same ramp, with every stop multiplied by a per-feature `factor`.

    The multiplication goes inside each stop rather than around the whole
    ramp: the style spec allows a `zoom` expression only as the direct input
    of a top-level `step` or `interpolate`, so `["*", factor, ramp]` is
    invalid however well it would evaluate.
    """
    out: list = ["interpolate", ["linear"], ["zoom"]]
    for zoom, value in stops:
        out += [zoom, ["*", factor, value]]
    return out


def match_expression(field: str, pairs: list[tuple[int | str, object]], fallback: object) -> list:
    """A `match` expression: the legend the browser derives comes from this.

    The labels are the values as the archive stores them -- integers where
    the column is an integer code -- so every label is a value a feature can
    actually carry. What each one means is spelled out in the asset
    description that `build_catalog.py` publishes beside the style.
    """
    out: list = ["match", ["get", field]]
    for label, value in pairs:
        out += [label, value]
    out.append(fallback)
    return out


def step_expression(field: str, first: object, breaks: list[tuple[float, object]]) -> list:
    """A `step` expression, which the browser also derives a legend from.

    The input is a bare ``["get", field]`` on purpose: that is the shape a
    client reads the legend off, and wrapping it in a coercion to survive
    nulls would cost the legend. A field that can be null is given a value
    in the tiling SQL instead (see `TILING` in the group's spec module) --
    a null reaching a `step` makes MapLibre paint the paint property's own
    default, which is opaque black.
    """
    out: list = ["step", ["get", field], first]
    for threshold, value in breaks:
        out += [threshold, value]
    return out


# --- The style document ----------------------------------------------------


def style(name: str) -> dict:
    """The MapLibre style document for one collection."""
    minzoom, maxzoom = tile_zoom(name)
    return {
        "version": 8,
        "name": style_name(name),
        "sources": {
            "data": {
                "type": "vector",
                "url": f"pmtiles://../{name}.pmtiles",
                "minzoom": minzoom,
                "maxzoom": maxzoom,
            }
        },
        "layers": spec(name)["layers"](name),
    }


def style_text(name: str) -> str:
    """The bytes written to disk: two-space JSON with a trailing newline."""
    return json.dumps(style(name), indent=2) + "\n"


def style_path(name: str) -> Path:
    return layout.REPO / layout.tiles_path(name, "style")


def write(name: str) -> bool:
    """Write the collection's style; `True` if the bytes changed."""
    path = style_path(name)
    text = style_text(name)
    if path.is_file() and path.read_text() == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return True


def stale_styles(wanted: list[str] | None = None) -> list[str]:
    """The collections whose committed style is not what the generator writes."""
    return [
        name for name in (wanted if wanted is not None else names())
        if not style_path(name).is_file() or style_path(name).read_text() != style_text(name)
    ]


# --- Checking the styles against the tiles they draw -----------------------

#: PMTiles v3 header: a fixed 127-byte block, with `min_zoom` and `max_zoom`
#: as single bytes at offsets 100 and 101.
_PMTILES_MAGIC = b"PMTiles"
_MIN_ZOOM_OFFSET = 100


def pmtiles_zoom(path: Path) -> tuple[int, int]:
    """`(min_zoom, max_zoom)` from a PMTiles v3 header."""
    with path.open("rb") as handle:
        header = handle.read(127)
    if len(header) < 127 or not header.startswith(_PMTILES_MAGIC):
        raise SystemExit(f"not a PMTiles v3 archive: {path}")
    return header[_MIN_ZOOM_OFFSET], header[_MIN_ZOOM_OFFSET + 1]


def local_pmtiles(name: str) -> Path | None:
    """The collection's PMTiles archive in this working tree, or `None`.

    Beside the collection once `tiles.install()` has run, and in the group's
    scratch catalog `tiles.cut()` writes before that. Both are gitignored, so
    a clone holds neither.
    """
    group = layout.group_of(name)
    for path in (
        layout.REPO / layout.tiles_path(name, "pmtiles"),
        layout.tiles_work_dir(group) / name / f"{name}.pmtiles",
    ):
        if path.is_file():
            return path
    return None


def pmtiles_fields(path: Path) -> dict[str, set[str]]:
    """`{vector layer id: field names}` from a PMTiles archive's own metadata.

    The archive is the ground truth for what a style may read: a column that
    was dropped at tiling time is not there however well the source table
    carries it.
    """
    with path.open("rb") as handle:
        header = handle.read(127)
        if len(header) < 127 or not header.startswith(_PMTILES_MAGIC):
            raise SystemExit(f"not a PMTiles v3 archive: {path}")
        offset = int.from_bytes(header[24:32], "little")
        length = int.from_bytes(header[32:40], "little")
        internal_compression = header[97]
        handle.seek(offset)
        blob = handle.read(length)
    if internal_compression == 2:  # gzip
        blob = gzip.decompress(blob)
    metadata = json.loads(blob)
    layers = metadata.get("vector_layers") or []
    if isinstance(layers, str):
        layers = json.loads(layers)
    return {layer["id"]: set((layer.get("fields") or {})) for layer in layers}


def check_tile_zoom(wanted: list[str] | None = None) -> list[str]:
    """Complaints about a declared zoom range disagreeing with an archive on disk.

    Only archives present in this working tree are read: the PMTiles are
    gitignored, so a clone that holds none produces no complaints and still
    writes the styles the published tiles need.
    """
    complaints = []
    for name in wanted if wanted is not None else names():
        path = local_pmtiles(name)
        if path is None:
            continue
        found = pmtiles_zoom(path)
        if found != tile_zoom(name):
            complaints.append(f"{name}: TILE_ZOOM says {tile_zoom(name)}, {path} says {found}")
    return complaints


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("names", nargs="*", metavar="NAME", help="collections (default: every one)")
    ap.add_argument("--group", help="restrict the default list to one group")
    ap.add_argument("--check", action="store_true", help="report what is out of date, write nothing")
    args = ap.parse_args(sys.argv[1:] if argv is None else argv)
    wanted = args.names or names(args.group)

    complaints = check_tile_zoom(wanted)
    for complaint in complaints:
        print(f"::warning::{complaint}")

    if args.check:
        stale = stale_styles(wanted)
        if stale:
            print(f"out of date: {', '.join(stale)}")
            return 1
        print(f"{len(wanted)} style(s) up to date")
        return 1 if complaints else 0

    for name in wanted:
        if write(name):
            print(f"{name}: wrote {layout.tiles_path(name, 'style')}")
        else:
            print(f"{name}: already up to date")
    return 1 if complaints else 0


if __name__ == "__main__":
    raise SystemExit(main())
