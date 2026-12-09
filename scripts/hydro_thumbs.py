#!/usr/bin/env python3
"""Render each spatial hydrography collection's thumbnail with chiitiler.

Why this exists rather than the thumbnail `portolan add` draws: Portolan
0.8.0's own renderer draws a leading subset of a large table's rows, and
these tables are Hilbert-sorted, so `nhd-flowline` and `nhdplus-catchment`
came out as three disconnected patches of California -- a picture saying the
table covers three patches. Both were withheld rather than published, which
is why those two collections carried no thumbnail at all. Drawing from the
finished PMTiles archive instead has no such subset: every row that was
tiled is in the picture.

This is the `portolan-thumbnails` procedure (chiitiler over MapLibre GL
Native, a 3:2 frame, a pale basemap, an automated blank probe) carried into
this repository so the thumbnails are generated rather than hand-made.

    # a chiitiler server must be listening (see the skill's start_server.sh)
    CHIITILER_PORT=13681 CHIITILER_PROCESSES=1 CHIITILER_CACHE_METHOD=none \
        npx tsx src/main.ts
    python scripts/hydro_thumbs.py --port 13681

Each image lands in ``build/hydro/thumbs/<name>.thumb.jpg``, and
`hydro_tiles.install()` copies it beside the collection from there. Gate 2,
the visual review, is a person looking at all eleven: this script cannot do
it and does not claim to.

Needs the PMTiles archives (gitignored), the network for the basemap, and
`requests`-free stdlib HTTP only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hydro_styles  # noqa: E402
import layout  # noqa: E402

THUMBS = layout.REPO / "build" / "hydro" / "thumbs"

#: Esri's World Light Gray Canvas: a pale street canvas built to sit under
#: data, served without a key or a sign-up, and free to use with attribution.
#: The attribution line is in `hydrography/README.md` and in the thumbnail
#: asset's description, which is where the skill puts it.
BASEMAP_URL = (
    "https://services.arcgisonline.com/ArcGIS/rest/services/Canvas/"
    "World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}"
)
BASEMAP_OPACITY = 0.55
BASEMAP_CREDIT = (
    "Esri, HERE, Garmin, (c) OpenStreetMap contributors, and the GIS user community"
)

SIZE = 1024
QUALITY = 90
TARGET_ASPECT, MARGIN, MAX_CONTEXT = 1.5, 0.05, 2.5
R = 6378137.0
EARTH_CIRC = 40075016.686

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
    "wbd-hu2": {"strategy": "A"},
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


# --- Framing ---------------------------------------------------------------
# Web Mercator, and the reshaping `portolan-thumbnails`' frame.py does.


def _mx(lon: float) -> float:
    return math.radians(lon) * R


def _my(lat: float) -> float:
    lat = max(min(lat, 85.05112878), -85.05112878)
    return R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def _inv_mx(x: float) -> float:
    return math.degrees(x / R)


def _inv_my(y: float) -> float:
    return math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2)


def span_for_zoom(zoom: float, size_px: int = SIZE) -> float:
    return EARTH_CIRC * size_px / (256 * 2**zoom)


def frame_full(bbox: list[float]) -> tuple[tuple[float, ...], float]:
    """Strategy A: the whole bbox reshaped to 3:2. Returns the box and `fill`."""
    west, south, east, north = bbox
    x0, x1, y0, y1 = _mx(west), _mx(east), _my(south), _my(north)
    dx, dy = (x1 - x0) * MARGIN, (y1 - y0) * MARGIN
    x0, x1, y0, y1 = x0 - dx, x1 + dx, y0 - dy, y1 + dy
    data_w, data_h = x1 - x0, y1 - y0
    if data_w / data_h < TARGET_ASPECT:
        pad = (min(data_h * TARGET_ASPECT, data_w * MAX_CONTEXT) - data_w) / 2
        if pad > 0:
            x0, x1 = x0 - pad, x1 + pad
    elif data_w / data_h > TARGET_ASPECT:
        pad = (min(data_w / TARGET_ASPECT, data_h * MAX_CONTEXT) - data_h) / 2
        if pad > 0:
            y0, y1 = y0 - pad, y1 + pad
    fill = min(data_w / (x1 - x0), data_h / (y1 - y0))
    return (_inv_mx(x0), _inv_my(y0), _inv_mx(x1), _inv_my(y1)), fill


def frame_window(lon: float, lat: float, zoom: float) -> tuple[float, ...]:
    """Strategy B: a 3:2 window at `zoom`, centred on the given point."""
    span = span_for_zoom(zoom)
    half_w, half_h = span / 2, span / (2 * TARGET_ASPECT)
    cx, cy = _mx(lon), _my(lat)
    return (
        _inv_mx(cx - half_w), _inv_my(cy - half_h),
        _inv_mx(cx + half_w), _inv_my(cy + half_h),
    )


def collection_bbox(name: str) -> list[float]:
    """The collection's own stated spatial extent."""
    doc = json.loads((layout.REPO / layout.collection_path(name)).read_text())
    return doc["extent"]["spatial"]["bbox"][0]


def bbox_for(name: str) -> tuple[str, tuple[float, ...], float | None]:
    """`(strategy, bbox, fill)` for one collection, from `FRAMING`."""
    plan = FRAMING[name]
    if plan["strategy"] == "A":
        box, fill = frame_full(collection_bbox(name))
        return "A", box, fill
    return "B", frame_window(*plan["center"], plan["zoom"]), None


def aspect_of(bbox: tuple[float, ...]) -> float:
    return (_mx(bbox[2]) - _mx(bbox[0])) / (_my(bbox[3]) - _my(bbox[1]))


# --- The three styles a render needs ---------------------------------------


def _white() -> dict:
    return {"id": "background", "type": "background", "paint": {"background-color": "#ffffff"}}


def render_styles(name: str, pmtiles: Path, *, basemap: bool = True) -> dict[str, dict]:
    """The render, probe and blank styles for one collection.

    The published style is rewritten in memory and never on disk. Its source
    is repointed at the local archive as an explicit tile template, keeping
    the archive's own zoom range: without it MapLibre assumes the source runs
    to zoom 22, asks for a tile that does not exist and draws nothing, which
    is an all-basemap thumbnail.
    """
    style = hydro_styles.style(name)
    minzoom, maxzoom = hydro_styles.TILE_ZOOM[name]
    source = {
        "type": "vector",
        "tiles": [f"pmtiles://{pmtiles}/{{z}}/{{x}}/{{y}}"],
        "minzoom": minzoom,
        "maxzoom": maxzoom,
    }
    sources = {key: dict(source) for key in style["sources"]}
    # No symbol layers here, but the filter is kept: a symbol layer with no
    # glyphs endpoint kills the renderer outright.
    layers = [layer for layer in style["layers"] if layer.get("type") != "symbol"]

    render = dict(style, sources=dict(sources))
    base = [_white()]
    if basemap:
        render["sources"]["basemap"] = {
            "type": "raster", "tiles": [BASEMAP_URL], "tileSize": 256,
            "attribution": BASEMAP_CREDIT,
        }
        base.append({
            "id": "basemap", "type": "raster", "source": "basemap",
            "paint": {"raster-opacity": BASEMAP_OPACITY},
        })
    render["layers"] = base + layers

    probe = dict(style, sources=sources, layers=[_white()] + layers)
    blank = {"version": 8, "sources": {}, "layers": [_white()]}
    return {"render": render, "probe": probe, "blank": blank}


# --- Rendering and Gate 1 --------------------------------------------------


def clip(style: dict, bbox: tuple[float, ...], *, port: int, size: int,
         ext: str = "jpg", quality: int = QUALITY) -> bytes:
    """POST one style to chiitiler's `/clip` and return the image bytes."""
    box = ",".join(f"{v:.6f}" for v in bbox)
    url = f"http://localhost:{port}/clip.{ext}?bbox={box}&size={size}&quality={quality}"
    body = json.dumps({"style": style}).encode()
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=600) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"chiitiler answered {exc.code}: {exc.read()[:200]!r}")
    except urllib.error.URLError as exc:
        raise SystemExit(
            f"cannot reach chiitiler on port {port}: {exc.reason}. "
            "Start it first (see this module's docstring)."
        )


def gate1(probe: bytes, blank: bytes) -> str:
    """The automated blank probe: did the frame receive any data at all?

    Identical bytes mean none did. A probe within 15% of the blank's size
    means almost none did, which is the near-blank card the grader found.
    """
    if hashlib.sha256(probe).digest() == hashlib.sha256(blank).digest():
        return "FAIL-empty"
    if len(probe) < len(blank) * 115 // 100:
        return "WARN-sparse"
    return "PASS"


def rendered_path(name: str) -> Path:
    return THUMBS / f"{name}.thumb.jpg"


def render(name: str, *, port: int, size: int = SIZE) -> dict:
    """Render one thumbnail and run Gate 1. Returns the record for the ledger."""
    pmtiles = hydro_styles.local_pmtiles(name)
    if pmtiles is None:
        raise SystemExit(
            f"{name}: no PMTiles archive in this working tree "
            f"(they are gitignored; run scripts/hydro_tiles.py first)"
        )
    strategy, bbox, fill = bbox_for(name)
    styles = render_styles(name, pmtiles)
    image = clip(styles["render"], bbox, port=port, size=size)
    probe = clip(styles["probe"], bbox, port=port, size=256, ext="png", quality=100)
    blank = clip(styles["blank"], bbox, port=port, size=256, ext="png", quality=100)
    verdict = gate1(probe, blank)

    THUMBS.mkdir(parents=True, exist_ok=True)
    out = rendered_path(name)
    out.write_bytes(image)
    return {
        "collection": name,
        "strategy": strategy,
        "bbox": ",".join(f"{v:.6f}" for v in bbox),
        "aspect": round(aspect_of(bbox), 3),
        "fill": None if fill is None else round(fill, 3),
        "gate1": verdict,
        "probe": len(probe),
        "blank": len(blank),
        "bytes": len(image),
        "path": str(out),
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("names", nargs="*", metavar="NAME")
    ap.add_argument("--port", type=int, default=13681, help="the chiitiler port")
    ap.add_argument("--size", type=int, default=SIZE)
    ap.add_argument("--ledger", type=Path, help="write the framing record here as TSV")
    args = ap.parse_args(sys.argv[1:] if argv is None else argv)
    names = args.names or hydro_styles.names()

    records, bad = [], []
    for name in names:
        record = render(name, port=args.port, size=args.size)
        records.append(record)
        print(
            f"{record['collection']}\t{record['strategy']}\tgate1={record['gate1']}"
            f"\tprobe={record['probe']}\tblank={record['blank']}"
            f"\taspect={record['aspect']}\tbytes={record['bytes']}"
        )
        if record["gate1"] != "PASS":
            bad.append(name)

    if args.ledger:
        columns = ["collection", "strategy", "bbox", "aspect", "fill", "gate1", "bytes"]
        lines = ["\t".join(columns)]
        lines += ["\t".join(str(r[c]) for c in columns) for r in records]
        args.ledger.write_text("\n".join(lines) + "\n")

    if bad:
        print(f"gate 1 failed for: {', '.join(bad)}")
        return 1
    print(f"{len(records)} thumbnail(s), gate 1 PASS for all")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
