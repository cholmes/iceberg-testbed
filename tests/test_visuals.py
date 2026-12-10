"""The visuals registry, and what it says about every style this catalog writes.

One parametrisation over `visuals.names()`, so a group added to
`SPEC_MODULES` is covered by every test here without another copy of them.
The tests that need the PMTiles archives skip themselves when the archives
are not in the working tree -- they are gitignored -- so a clone still runs
the suite green, while the machine that cut the tiles checks every style
field against the archive that has to carry it.
"""

import json
import re

import pytest

import layout
import visuals

NAMES = visuals.names()

#: What `portolan add --pmtiles` writes, and what the grader found on nine of
#: eleven hydrography siblings.
PLACEHOLDER_COLOURS = {"#3388ff", "#2266cc"}


def _colours(style) -> set[str]:
    return set(re.findall(r"#[0-9a-fA-F]{6}", json.dumps(style)))


def test_every_collection_with_its_own_visuals_has_a_full_spec():
    assert NAMES, "no collection has its own visuals"
    for name in NAMES:
        assert visuals.spec(name)["name"]
        assert visuals.tile_zoom(name)
        assert visuals.framing(name)["strategy"] in {"A", "B"}


def test_the_registry_covers_both_groups_and_nothing_else():
    assert set(visuals.SPEC_MODULES) == {"hydrography", "standalone"}
    assert NAMES == visuals.names("standalone") + visuals.names("hydrography")
    assert len(visuals.names("standalone")) == 6
    assert len(visuals.names("hydrography")) == 11


def test_a_borrowing_collection_has_no_spec_to_ask_for():
    """`ch-aerodromes` borrows its visuals, so asking for its style is an error."""
    assert not layout.has_own_visuals("ch-aerodromes")
    assert "ch-aerodromes" not in NAMES
    with pytest.raises(SystemExit):
        visuals.spec("ch-aerodromes")


def test_an_attribute_table_has_no_visuals():
    """Nothing to tile without geometry, whatever the group says."""
    assert layout.group_of("nhd-fcode") == "hydrography"
    assert not layout.has_own_visuals("nhd-fcode")


@pytest.mark.parametrize("name", NAMES)
def test_the_style_is_a_version_8_document_over_this_collections_own_tiles(name):
    style = visuals.style(name)
    assert style["version"] == 8
    assert style["name"] and style["name"] != "Default"
    source = style["sources"]["data"]
    assert source["type"] == "vector"
    assert source["url"] == f"pmtiles://../{name}.pmtiles"
    assert (source["minzoom"], source["maxzoom"]) == visuals.tile_zoom(name)


@pytest.mark.parametrize("name", NAMES)
def test_every_layer_draws_the_one_vector_layer_the_archive_holds(name):
    for layer in visuals.style(name)["layers"]:
        assert layer["source"] == "data"
        assert layer["source-layer"] == name
        assert layer["type"] in {"fill", "line", "circle"}


@pytest.mark.parametrize("name", NAMES)
def test_no_style_keeps_the_flat_placeholder_palette(name):
    assert not _colours(visuals.style(name)) & PLACEHOLDER_COLOURS


@pytest.mark.parametrize("name", NAMES)
def test_every_style_is_data_driven_rather_than_one_flat_colour(name):
    """At least one paint property is a `match` or `step` over a tile field."""
    found = []
    for layer in visuals.style(name)["layers"]:
        for value in layer["paint"].values():
            if isinstance(value, list) and value[0] in {"match", "step"}:
                found.append(value)
    assert found, f"{name} paints everything the same colour"
    assert any("get" in json.dumps(v) for v in found)


def test_siblings_do_not_share_a_palette():
    """A card grid of seventeen styles in one blue reads as one dataset."""
    palettes = {name: _colours(visuals.style(name)) for name in NAMES}
    for a in NAMES:
        for b in NAMES:
            if a < b:
                assert palettes[a] != palettes[b], f"{a} and {b} share a palette"


@pytest.mark.parametrize("name", NAMES)
def test_the_legend_sentence_names_the_field_the_style_reads(name):
    said = visuals.legend(name)
    assert said.endswith(".")
    for field in visuals.fields_used(name):
        assert f"`{field}`" in said, f"{name}: the legend never names {field}"


@pytest.mark.parametrize("name", NAMES)
def test_the_fields_a_style_reads_are_the_fields_it_declares(name):
    read = set(re.findall(r'\["get", "([A-Za-z_]+)"\]', json.dumps(visuals.style(name))))
    assert read == set(visuals.fields_used(name))


@pytest.mark.parametrize("name", NAMES)
def test_the_committed_style_is_what_the_generator_writes(name):
    """The styles are generated, so a hand edit is a defect the suite catches."""
    assert visuals.style_path(name).read_text() == visuals.style_text(name)


def test_writing_is_deterministic_and_idempotent(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    assert visuals.write("census-blocks-ca") is True
    assert visuals.write("census-blocks-ca") is False
    written = (tmp_path / layout.tiles_path("census-blocks-ca", "style")).read_text()
    assert written == visuals.style_text("census-blocks-ca")
    assert written.endswith("\n")
    assert json.loads(written) == visuals.style("census-blocks-ca")


def test_stale_styles_names_a_collection_whose_file_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    assert visuals.stale_styles(["wbd-hu8"]) == ["wbd-hu8"]


# --- Against the archives themselves, when this tree holds them ------------


@pytest.mark.parametrize("name", NAMES)
def test_every_field_a_style_reads_exists_in_the_archive(name):
    path = visuals.local_pmtiles(name)
    if path is None:
        pytest.skip("the PMTiles archives are gitignored and not in this working tree")
    fields = visuals.pmtiles_fields(path)
    assert name in fields, f"{path} has no vector layer named {name}"
    missing = set(visuals.fields_used(name)) - fields[name]
    assert not missing, f"{name}: the style reads {sorted(missing)}, the tiles carry none of it"


@pytest.mark.parametrize("name", NAMES)
def test_the_declared_zoom_range_is_the_archives_own(name):
    path = visuals.local_pmtiles(name)
    if path is None:
        pytest.skip("the PMTiles archives are gitignored and not in this working tree")
    assert visuals.pmtiles_zoom(path) == visuals.tile_zoom(name)


def test_check_tile_zoom_is_silent_when_nothing_disagrees():
    assert visuals.check_tile_zoom() == []


def test_a_file_that_is_not_pmtiles_fails_by_name(tmp_path):
    bad = tmp_path / "not.pmtiles"
    bad.write_bytes(b"x" * 200)
    with pytest.raises(SystemExit):
        visuals.pmtiles_zoom(bad)


def test_local_pmtiles_looks_beside_the_collection_and_in_the_scratch_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    assert visuals.local_pmtiles("census-blocks-ca") is None
    beside = tmp_path / layout.tiles_path("census-blocks-ca", "pmtiles")
    beside.parent.mkdir(parents=True)
    beside.write_bytes(b"archive")
    assert visuals.local_pmtiles("census-blocks-ca") == beside
