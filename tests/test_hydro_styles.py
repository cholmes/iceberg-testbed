"""What is particular to the eleven hydrography styles.

Everything true of every style this catalog writes -- that it is a version 8
document over the collection's own tiles, that it is data-driven, that no two
siblings share a palette, that the committed file is what the generator
writes -- is in `tests/test_visuals.py`, parametrised over both groups. This
file is the hydrography group's own specs: the six nested watershed levels,
and that the module's public names still answer after the machinery moved to
`visuals.py`.
"""

import json

import pytest

import hydro_styles
import layout
import tiles
import visuals

NAMES = hydro_styles.names()


def test_there_is_a_style_for_each_of_the_eleven_spatial_tables():
    assert NAMES == tiles.table_names("hydrography")
    assert len(NAMES) == 11
    assert set(hydro_styles.SPECS) == set(NAMES)
    assert set(hydro_styles.TILE_ZOOM) == set(NAMES)
    assert set(hydro_styles.FRAMING) == set(NAMES)


def test_the_group_is_cut_by_portolan_and_chooses_no_tiling_of_its_own():
    assert hydro_styles.CUTTER == "portolan"
    assert not hasattr(hydro_styles, "TILING")
    assert visuals.tiling("nhd-area") == {}


def test_the_six_watershed_levels_each_get_their_own_hue_and_outline_weight():
    levels = list(hydro_styles.WBD_LEVELS)
    assert levels == ["wbd-hu2", "wbd-hu4", "wbd-hu6", "wbd-hu8", "wbd-hu10", "wbd-hu12"]
    outlines = [hydro_styles.WBD_LEVELS[n]["outline"] for n in levels]
    assert len(set(outlines)) == 6
    # Heaviest at the coarsest level, at every zoom stop the levels share.
    widths = [hydro_styles.WBD_LEVELS[n]["weight"][0][1] for n in levels]
    assert widths == sorted(widths, reverse=True)
    for name in levels:
        level = hydro_styles.WBD_LEVELS[name]
        assert len(level["ramp"]) == len(level["breaks"]) + 1
        assert level["breaks"] == sorted(level["breaks"])


@pytest.mark.parametrize("name", NAMES)
def test_the_modules_own_names_still_answer(name):
    """`hydro_styles` was the generator before `visuals` was; both still work."""
    assert hydro_styles.style(name) == visuals.style(name)
    assert hydro_styles.style_text(name) == visuals.style_text(name)
    assert hydro_styles.style_path(name) == visuals.style_path(name)
    assert hydro_styles.legend(name) == visuals.legend(name)
    assert hydro_styles.fields_used(name) == visuals.fields_used(name)
    assert hydro_styles.local_pmtiles(name) == visuals.local_pmtiles(name)


def test_check_tile_zoom_is_silent_when_nothing_disagrees():
    assert hydro_styles.check_tile_zoom() == []


def test_install_writes_the_generated_style_not_the_one_portolan_cut(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    # `install()` reads the rendered thumbnail from the group's thumbs
    # directory; give it its own stand-in so this test never reaches the
    # developer machine's actual `build/hydro/thumbs/`.
    thumbs = tmp_path / "rendered"
    thumbs.mkdir()
    (thumbs / "nhd-area.thumb.jpg").write_bytes(b"rendered")
    monkeypatch.setattr(layout, "thumbs_dir", lambda group, cfg=None: thumbs)

    scratch = tmp_path / "scratch"
    scratch.mkdir()
    artifacts = {}
    for kind, filename in (
        ("pmtiles", "nhd-area.pmtiles"),
        ("style", "default.json"),
        ("thumbnail", "nhd-area.thumb.jpg"),
    ):
        path = scratch / filename
        path.write_text('{"version": 8, "layers": [{"paint": {"fill-color": "#3388ff"}}]}')
        artifacts[kind] = path

    tiles.install("nhd-area", artifacts)

    installed = (tmp_path / layout.tiles_path("nhd-area", "style")).read_text()
    assert installed == visuals.style_text("nhd-area")
    assert "#3388ff" not in installed
    assert json.loads(installed)["sources"]["data"]["minzoom"] == 0
