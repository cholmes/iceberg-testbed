import subprocess

import pytest

import hydro_tiles
import layout


def test_tiles_are_cut_for_the_eleven_spatial_tables_only():
    assert hydro_tiles.table_names() == [
        n for n in layout.tables_in_group("hydrography") if layout.is_spatial(n)]
    assert len(hydro_tiles.table_names()) == 11


def _touched_artifacts(tmp_path, name):
    """Three touched files standing in for what `cut` would have produced."""
    src = tmp_path / "scratch-src"
    src.mkdir()
    artifacts = {
        "pmtiles": src / f"{name}.pmtiles",
        "style": src / "default.json",
        "thumbnail": src / f"{name}.thumb.jpg",
    }
    for path in artifacts.values():
        path.write_bytes(b"x")
    return artifacts


def test_install_puts_the_three_artifacts_where_layout_says(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    artifacts = _touched_artifacts(tmp_path, "nhd-flowline")
    written = hydro_tiles.install("nhd-flowline", artifacts)
    assert written == [
        "hydrography/nhd-flowline/nhd-flowline.pmtiles",
        "hydrography/nhd-flowline/styles/default.json",
        "hydrography/nhd-flowline/nhd-flowline.thumb.jpg",
    ]
    for rel in written:
        assert (tmp_path / rel).is_file()


def test_nothing_is_written_inside_a_tables_location(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    artifacts = _touched_artifacts(tmp_path, "nhd-flowline")
    for p in hydro_tiles.install("nhd-flowline", artifacts):
        assert "/table/" not in p


def test_a_missing_tippecanoe_fails_by_name(monkeypatch):
    monkeypatch.setattr(hydro_tiles.shutil, "which", lambda x: None)
    with pytest.raises(SystemExit, match="tippecanoe"):
        hydro_tiles.cut("nhd-flowline")


def test_the_scratch_catalog_is_under_the_gitignored_build_directory():
    assert hydro_tiles.WORK.is_relative_to(layout.REPO / "build")


def test_the_tiles_and_thumbnails_are_gitignored_but_the_style_is_not():
    lines = (layout.REPO / ".gitignore").read_text().split()
    assert "hydrography/*/*.pmtiles" in lines
    assert "hydrography/*/*.thumb.jpg" in lines
    assert not any("styles" in l for l in lines)


def test_git_agrees_the_three_paths_are_ignored_or_not():
    def ignored(path):
        return subprocess.run(["git", "check-ignore", "-q", path],
                              cwd=layout.REPO).returncode == 0
    assert ignored("hydrography/nhd-flowline/nhd-flowline.pmtiles")
    assert ignored("hydrography/nhd-flowline/nhd-flowline.thumb.jpg")
    assert not ignored("hydrography/nhd-flowline/styles/default.json")
    assert not ignored("hydrography/nhd-flowline/collection.json")
