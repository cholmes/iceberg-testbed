"""Framing, the render styles, and the automated blank probe.

Nothing here starts chiitiler or reaches the network: the renderer is the
easy half, and the half that goes wrong silently is the bbox.
"""

import hashlib
import json

import pytest

import hydro_styles
import hydro_thumbs

NAMES = hydro_styles.names()


def test_every_collection_with_a_style_has_a_framing_decision():
    assert set(hydro_thumbs.FRAMING) == set(NAMES)
    strategies = {n: hydro_thumbs.FRAMING[n]["strategy"] for n in NAMES}
    assert set(strategies.values()) == {"A", "B"}


def test_every_zoomed_window_says_where_it_is_and_at_what_zoom():
    for name, plan in hydro_thumbs.FRAMING.items():
        if plan["strategy"] != "B":
            continue
        assert plan["where"], f"{name}: a window with no recorded reason"
        lon, lat = plan["center"]
        assert -180 <= lon <= 180 and -90 <= lat <= 90
        assert plan["zoom"] <= hydro_styles.TILE_ZOOM[name][1], (
            f"{name}: a window above the archive's maximum zoom renders holes"
        )


def test_no_two_zoomed_windows_land_on_the_same_ground():
    """Two cards on one neighbourhood are two cards that look alike."""
    windows = [
        hydro_thumbs.bbox_for(n)[1]
        for n in NAMES if hydro_thumbs.FRAMING[n]["strategy"] == "B"
    ]
    for i, a in enumerate(windows):
        for b in windows[i + 1:]:
            overlap = min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])
            assert not overlap, f"{a} and {b} overlap"


@pytest.mark.parametrize("name", NAMES)
def test_every_frame_is_landscape_and_near_three_to_two(name):
    _, bbox, _ = hydro_thumbs.bbox_for(name)
    aspect = hydro_thumbs.aspect_of(bbox)
    assert aspect > 1, f"{name}: a portrait frame in a landscape card"
    assert aspect <= 2.2, f"{name}: aspect {aspect:.2f} is past the 2.2:1 limit"


def test_a_window_is_exactly_three_to_two():
    bbox = hydro_thumbs.frame_window(-121.0, 38.0, 11)
    assert round(hydro_thumbs.aspect_of(bbox), 6) == 1.5


def test_full_extent_framing_keeps_the_data_inside_the_frame():
    bbox, fill = hydro_thumbs.frame_full([-124.5, 32.1, -114.6, 43.3])
    assert bbox[0] < -124.5 and bbox[2] > -114.6
    assert bbox[1] < 32.1 and bbox[3] > 43.3
    assert 0 < fill <= 1


# --- The styles a render is made from --------------------------------------


@pytest.mark.parametrize("name", NAMES)
def test_the_render_style_declares_the_archives_zoom_range(name, tmp_path):
    """Without it MapLibre asks for a tile the archive lacks and draws nothing."""
    archive = tmp_path / f"{name}.pmtiles"
    styles = hydro_thumbs.render_styles(name, archive)
    source = styles["render"]["sources"]["data"]
    assert (source["minzoom"], source["maxzoom"]) == hydro_styles.TILE_ZOOM[name]
    assert source["tiles"] == [f"pmtiles://{archive}/{{z}}/{{x}}/{{y}}"]


def test_the_render_style_puts_white_under_the_basemap_and_data_over_it(tmp_path):
    styles = hydro_thumbs.render_styles("nhd-area", tmp_path / "a.pmtiles")
    kinds = [layer["type"] for layer in styles["render"]["layers"]]
    assert kinds[0] == "background"
    assert kinds[1] == "raster"
    assert set(kinds[2:]) <= {"fill", "line", "circle"}


def test_the_probe_carries_the_data_and_the_blank_does_not(tmp_path):
    styles = hydro_thumbs.render_styles("nhd-area", tmp_path / "a.pmtiles")
    assert len(styles["probe"]["layers"]) > 1
    assert styles["blank"]["layers"] == [
        {"id": "background", "type": "background",
         "paint": {"background-color": "#ffffff"}}
    ]
    assert "basemap" not in json.dumps(styles["probe"])


def test_building_a_render_style_never_rewrites_the_published_one(tmp_path):
    before = hydro_styles.style_path("nhd-area").read_text()
    hydro_thumbs.render_styles("nhd-area", tmp_path / "a.pmtiles")
    assert hydro_styles.style_path("nhd-area").read_text() == before


def test_the_basemap_needs_no_key_and_is_credited():
    assert "{z}" in hydro_thumbs.BASEMAP_URL and "{x}" in hydro_thumbs.BASEMAP_URL
    assert "key" not in hydro_thumbs.BASEMAP_URL.lower()
    assert "OpenStreetMap" in hydro_thumbs.BASEMAP_CREDIT


# --- Gate 1 ----------------------------------------------------------------


def test_identical_probe_and_blank_is_an_empty_frame():
    assert hydro_thumbs.gate1(b"same", b"same") == "FAIL-empty"


def test_a_probe_barely_bigger_than_the_blank_is_sparse():
    assert hydro_thumbs.gate1(b"x" * 1100, b"y" * 1000) == "WARN-sparse"


def test_a_probe_well_past_the_blank_passes():
    assert hydro_thumbs.gate1(b"x" * 9000, b"y" * 1000) == "PASS"
    assert hashlib.sha256(b"x" * 9000) != hashlib.sha256(b"y" * 1000)
