"""Framing, the render styles, and the automated blank probe.

Nothing here starts chiitiler or reaches the network: the renderer is the
easy half, and the half that goes wrong silently is the bbox.
"""

import hashlib
import json

import pytest

import thumbs
import visuals

NAMES = visuals.names()


def test_every_collection_with_a_style_has_a_framing_decision():
    strategies = {n: visuals.framing(n)["strategy"] for n in NAMES}
    assert set(strategies.values()) == {"A", "B"}


def test_every_zoomed_window_says_where_it_is_and_at_what_zoom():
    for name in NAMES:
        plan = visuals.framing(name)
        if plan["strategy"] != "B":
            continue
        assert plan["where"], f"{name}: a window with no recorded reason"
        lon, lat = plan["center"]
        assert -180 <= lon <= 180 and -90 <= lat <= 90
        assert plan["zoom"] <= visuals.tile_zoom(name)[1], (
            f"{name}: a window above the archive's maximum zoom renders holes"
        )


#: Below this zoom a window is a continental overview, not a place. Two
#: cards are confusable when they show the same ground at the same scale; an
#: overview that happens to contain a delta four zoom levels further in is
#: not a second picture of that delta.
OVERVIEW_ZOOM = 3

#: How much of the smaller frame the two have to share before they are
#: "the same ground". A corner of ocean in common is not two cards alike.
SHARED = 0.2


def _shared_fraction(a: tuple, b: tuple) -> float:
    """How much of the smaller of the two frames the other one covers."""
    width = min(a[2], b[2]) - max(a[0], b[0])
    height = min(a[3], b[3]) - max(a[1], b[1])
    if width <= 0 or height <= 0:
        return 0.0
    smaller = min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))
    return width * height / smaller


def test_no_two_zoomed_windows_land_on_the_same_ground():
    """Two cards on one neighbourhood are two cards that look alike."""
    windows = [
        (n, thumbs.bbox_for(n)[1])
        for n in NAMES
        if visuals.framing(n)["strategy"] == "B"
        and visuals.framing(n)["zoom"] >= OVERVIEW_ZOOM
    ]
    for i, (name_a, a) in enumerate(windows):
        for name_b, b in windows[i + 1:]:
            shared = _shared_fraction(a, b)
            assert shared < SHARED, (
                f"{name_a} and {name_b} share {shared:.0%} of the smaller frame"
            )


def test_a_window_inside_an_overview_is_four_zoom_levels_further_in():
    """The exemption above is only safe while it stays an exemption: an
    overview may contain a window, but only one far enough in that nobody
    could take the two cards for the same picture."""
    windows = {
        n: (visuals.framing(n)["zoom"], thumbs.bbox_for(n)[1])
        for n in NAMES if visuals.framing(n)["strategy"] == "B"
    }
    overviews = [n for n, (zoom, _) in windows.items() if zoom < OVERVIEW_ZOOM]
    assert len(overviews) == 1, "one overview frame, by design"
    for name in overviews:
        zoom, a = windows[name]
        for other, (other_zoom, b) in windows.items():
            if other == name:
                continue
            if _shared_fraction(a, b) < SHARED:
                continue
            assert other_zoom - zoom >= 4, (
                f"{other} at zoom {other_zoom} sits inside the {name} overview "
                f"at zoom {zoom} and is too close in scale to it"
            )


@pytest.mark.parametrize("name", NAMES)
def test_every_frame_is_landscape_and_near_three_to_two(name):
    _, bbox, _ = thumbs.bbox_for(name)
    aspect = thumbs.aspect_of(bbox)
    assert aspect > 1, f"{name}: a portrait frame in a landscape card"
    assert aspect <= 2.2, f"{name}: aspect {aspect:.2f} is past the 2.2:1 limit"


def test_a_window_is_exactly_three_to_two():
    bbox = thumbs.frame_window(-121.0, 38.0, 11)
    assert round(thumbs.aspect_of(bbox), 6) == 1.5


def test_a_frame_that_asks_for_more_context_reaches_exactly_three_to_two():
    """`MAX_CONTEXT` caps widening, and a plan can lift the cap for a bbox
    whose own shape is far from 3:2. `wbd-hu2` is the one that needed it: it
    came out at 1.325:1, which letterboxes in a browser card."""
    tall_and_narrow = [-120.5, 30.0, -119.5, 50.0]
    capped, _ = thumbs.frame_full(tall_and_narrow)
    lifted, _ = thumbs.frame_full(tall_and_narrow, max_context=99)
    assert round(thumbs.aspect_of(lifted), 3) == 1.5
    assert thumbs.aspect_of(capped) < 1.0, "the cap is what leaves a frame short of 3:2"
    assert visuals.framing("wbd-hu2")["max_context"] == 99
    assert round(thumbs.aspect_of(thumbs.bbox_for("wbd-hu2")[1]), 3) == 1.5


def test_the_rendered_thumbnail_lands_under_its_own_groups_build_directory():
    import layout
    for name in NAMES:
        path = thumbs.rendered_path(name)
        assert path.parent == layout.thumbs_dir(layout.group_of(name))
        assert path.is_relative_to(layout.REPO / "build")


def test_full_extent_framing_keeps_the_data_inside_the_frame():
    bbox, fill = thumbs.frame_full([-124.5, 32.1, -114.6, 43.3])
    assert bbox[0] < -124.5 and bbox[2] > -114.6
    assert bbox[1] < 32.1 and bbox[3] > 43.3
    assert 0 < fill <= 1


# --- The styles a render is made from --------------------------------------


@pytest.mark.parametrize("name", NAMES)
def test_the_render_style_declares_the_archives_zoom_range(name, tmp_path):
    """Without it MapLibre asks for a tile the archive lacks and draws nothing."""
    archive = tmp_path / f"{name}.pmtiles"
    styles = thumbs.render_styles(name, archive)
    source = styles["render"]["sources"]["data"]
    assert (source["minzoom"], source["maxzoom"]) == visuals.tile_zoom(name)
    assert source["tiles"] == [f"pmtiles://{archive}/{{z}}/{{x}}/{{y}}"]


def test_the_render_style_puts_white_under_the_basemap_and_data_over_it(tmp_path):
    styles = thumbs.render_styles("nhd-area", tmp_path / "a.pmtiles")
    kinds = [layer["type"] for layer in styles["render"]["layers"]]
    assert kinds[0] == "background"
    assert kinds[1] == "raster"
    assert set(kinds[2:]) <= {"fill", "line", "circle"}


def test_the_probe_carries_the_data_and_the_blank_does_not(tmp_path):
    styles = thumbs.render_styles("nhd-area", tmp_path / "a.pmtiles")
    assert len(styles["probe"]["layers"]) > 1
    assert styles["blank"]["layers"] == [
        {"id": "background", "type": "background",
         "paint": {"background-color": "#ffffff"}}
    ]
    assert "basemap" not in json.dumps(styles["probe"])


def test_building_a_render_style_never_rewrites_the_published_one(tmp_path):
    before = visuals.style_path("nhd-area").read_text()
    thumbs.render_styles("nhd-area", tmp_path / "a.pmtiles")
    assert visuals.style_path("nhd-area").read_text() == before


def test_the_basemap_needs_no_key_and_is_credited():
    assert "{z}" in thumbs.BASEMAP_URL and "{x}" in thumbs.BASEMAP_URL
    assert "key" not in thumbs.BASEMAP_URL.lower()
    assert "OpenStreetMap" in thumbs.BASEMAP_CREDIT


# --- Gate 1 ----------------------------------------------------------------


def test_identical_probe_and_blank_is_an_empty_frame():
    assert thumbs.gate1(b"same", b"same") == "FAIL-empty"


def test_a_probe_barely_bigger_than_the_blank_is_sparse():
    assert thumbs.gate1(b"x" * 1100, b"y" * 1000) == "WARN-sparse"


def test_a_probe_well_past_the_blank_passes():
    assert thumbs.gate1(b"x" * 9000, b"y" * 1000) == "PASS"
    assert hashlib.sha256(b"x" * 9000) != hashlib.sha256(b"y" * 1000)
