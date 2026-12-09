"""The eleven hydrography styles: what they read, what they say, and that
nothing in them is the flat `#3388ff` `portolan add` writes.

The tests that need the PMTiles archives skip themselves when the archives
are not in the working tree -- they are gitignored -- so a clone still runs
the suite green, while the machine that cut the tiles checks every style
field against the archive that has to carry it.
"""

import json
import re

import pytest

import hydro_styles
import hydro_thumbs
import hydro_tiles
import layout

NAMES = hydro_styles.names()

#: What `portolan add --pmtiles` writes, and what the grader found on nine of
#: eleven siblings.
PLACEHOLDER_COLOURS = {"#3388ff", "#2266cc"}


def test_there_is_a_style_for_each_of_the_eleven_spatial_tables():
    assert NAMES == hydro_tiles.table_names()
    assert len(NAMES) == 11
    assert set(hydro_styles.SPECS) == set(NAMES)
    assert set(hydro_styles.TILE_ZOOM) == set(NAMES)


@pytest.mark.parametrize("name", NAMES)
def test_the_style_is_a_version_8_document_over_this_collections_own_tiles(name):
    style = hydro_styles.style(name)
    assert style["version"] == 8
    assert style["name"] and style["name"] != "Default"
    source = style["sources"]["data"]
    assert source["type"] == "vector"
    assert source["url"] == f"pmtiles://../{name}.pmtiles"
    assert (source["minzoom"], source["maxzoom"]) == hydro_styles.TILE_ZOOM[name]


@pytest.mark.parametrize("name", NAMES)
def test_every_layer_draws_the_one_vector_layer_the_archive_holds(name):
    for layer in hydro_styles.style(name)["layers"]:
        assert layer["source"] == "data"
        assert layer["source-layer"] == name
        assert layer["type"] in {"fill", "line", "circle"}


def _colours(style) -> set[str]:
    return set(re.findall(r"#[0-9a-fA-F]{6}", json.dumps(style)))


@pytest.mark.parametrize("name", NAMES)
def test_no_style_keeps_the_flat_placeholder_palette(name):
    assert not _colours(hydro_styles.style(name)) & PLACEHOLDER_COLOURS


@pytest.mark.parametrize("name", NAMES)
def test_every_style_is_data_driven_rather_than_one_flat_colour(name):
    """At least one paint property is a `match` or `step` over a tile field."""
    found = []
    for layer in hydro_styles.style(name)["layers"]:
        for value in layer["paint"].values():
            if isinstance(value, list) and value[0] in {"match", "step"}:
                found.append(value)
    assert found, f"{name} paints everything the same colour"
    assert any("get" in json.dumps(v) for v in found)


def test_siblings_do_not_share_a_palette():
    """A card grid of eleven styles in one blue reads as one dataset."""
    palettes = {name: _colours(hydro_styles.style(name)) for name in NAMES}
    for a in NAMES:
        for b in NAMES:
            if a < b:
                assert palettes[a] != palettes[b], f"{a} and {b} share a palette"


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
def test_the_legend_sentence_names_the_field_the_style_reads(name):
    said = hydro_styles.legend(name)
    assert said.endswith(".")
    for field in hydro_styles.fields_used(name):
        assert f"`{field}`" in said, f"{name}: the legend never names {field}"


@pytest.mark.parametrize("name", NAMES)
def test_the_fields_a_style_reads_are_the_fields_it_declares(name):
    read = set(re.findall(r'\["get", "([A-Za-z_]+)"\]', json.dumps(hydro_styles.style(name))))
    assert read == set(hydro_styles.fields_used(name))


# --- Against the archives themselves, when this tree holds them ------------


@pytest.mark.parametrize("name", NAMES)
def test_every_field_a_style_reads_exists_in_the_archive(name):
    path = hydro_styles.local_pmtiles(name)
    if path is None:
        pytest.skip("the PMTiles archives are gitignored and not in this working tree")
    fields = hydro_styles.pmtiles_fields(path)
    assert name in fields, f"{path} has no vector layer named {name}"
    missing = set(hydro_styles.fields_used(name)) - fields[name]
    assert not missing, f"{name}: the style reads {sorted(missing)}, the tiles carry none of it"


@pytest.mark.parametrize("name", NAMES)
def test_the_declared_zoom_range_is_the_archives_own(name):
    path = hydro_styles.local_pmtiles(name)
    if path is None:
        pytest.skip("the PMTiles archives are gitignored and not in this working tree")
    assert hydro_styles.pmtiles_zoom(path) == hydro_styles.TILE_ZOOM[name]


def test_check_tile_zoom_is_silent_when_nothing_disagrees():
    assert hydro_styles.check_tile_zoom() == []


# --- Writing them ----------------------------------------------------------


def test_writing_is_deterministic_and_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    assert hydro_styles.write("wbd-hu8") is True
    assert hydro_styles.write("wbd-hu8") is False
    written = (tmp_path / layout.tiles_path("wbd-hu8", "style")).read_text()
    assert written == hydro_styles.style_text("wbd-hu8")
    assert written.endswith("\n")
    assert json.loads(written) == hydro_styles.style("wbd-hu8")


def test_the_committed_styles_are_what_the_generator_writes():
    """The styles are generated, so a hand edit is a defect the suite catches."""
    stale = [
        name for name in NAMES
        if hydro_styles.style_path(name).read_text() != hydro_styles.style_text(name)
    ]
    assert stale == []


def test_install_writes_the_generated_style_not_the_one_portolan_cut(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    # `install()` reads the rendered thumbnail from `hydro_thumbs.THUMBS`, a
    # path bound at import time from the *real* `layout.REPO` -- patching
    # `layout.REPO` above does not move it. Give it its own stand-in, the
    # way `tests/test_hydro_tiles.py` does, so this test never reaches the
    # developer machine's actual `build/hydro/thumbs/`.
    thumbs = tmp_path / "rendered"
    thumbs.mkdir()
    (thumbs / "nhd-area.thumb.jpg").write_bytes(b"rendered")
    monkeypatch.setattr(hydro_thumbs, "THUMBS", thumbs)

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

    hydro_tiles.install("nhd-area", artifacts)

    installed = (tmp_path / layout.tiles_path("nhd-area", "style")).read_text()
    assert installed == hydro_styles.style_text("nhd-area")
    assert "#3388ff" not in installed
