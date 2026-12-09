import subprocess
from pathlib import Path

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


def test_a_missing_tippecanoe_fails_by_name(tmp_path, monkeypatch):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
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


# ---------------------------------------------------------------------------
# Round 1 fixes: main's exit status, main's coverage, cut's up-to-date path
# and cleanup of its own copy, and a named failure when portolan leaves an
# artifact missing. Every test below stubs `cut`/`install`/`subprocess.run`
# or works on tiny stand-in files under `tmp_path`; none reads or writes
# `build/hydro/prepared/` or `build/hydro/tiles/`.
# ---------------------------------------------------------------------------


def _init_fake(cmd, **kwargs):
    """A fake `subprocess.run` reply to `portolan init`: makes the marker file."""
    cwd = kwargs["cwd"]
    (cwd / ".portolan").mkdir(parents=True, exist_ok=True)
    (cwd / ".portolan" / "config.yaml").write_text("")
    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")


def _make_add_fake(*, create=("pmtiles", "style", "thumbnail"), empty=(), returncode=0, record=None):
    """A fake `subprocess.run` reply to `portolan add <dest> ...`.

    Writes whichever of the three artifacts are named in `create` beside
    `dest`, named after `dest`'s stem, and records every command handed to
    it (as `Path` for the file argument) in `record` when given. An
    artifact named in `empty` is written zero bytes long -- a stand-in for
    what an earlier run interrupted mid-write would leave -- rather than
    its usual stand-in content.
    """
    def fake_run(cmd, **kwargs):
        if cmd[:2] == ["portolan", "init"]:
            return _init_fake(cmd, **kwargs)
        dest = Path(cmd[2])
        if record is not None:
            record.append(dest)
        item_dir = dest.parent
        if "pmtiles" in create:
            (item_dir / f"{dest.stem}.pmtiles").write_bytes(b"" if "pmtiles" in empty else b"pm")
        if "style" in create:
            (item_dir / "styles").mkdir(exist_ok=True)
            (item_dir / "styles" / "default.json").write_text("" if "style" in empty else "{}")
        if "thumbnail" in create:
            (item_dir / f"{dest.stem}.thumb.jpg").write_bytes(b"" if "thumbnail" in empty else b"jpg")
        return subprocess.CompletedProcess(cmd, returncode, stdout="", stderr="boom" if returncode else "")
    return fake_run


def _stub_tippecanoe(monkeypatch):
    monkeypatch.setattr(hydro_tiles.shutil, "which", lambda x: "/usr/bin/tippecanoe")


def _prepared_stand_in(tmp_path, monkeypatch, name, content=b"original-parquet-bytes"):
    prepared = tmp_path / "prepared"
    prepared.mkdir(exist_ok=True)
    path = prepared / f"{name}.parquet"
    path.write_bytes(content)
    monkeypatch.setattr(hydro_tiles.prepare_hydro, "PREPARED", prepared)
    return path


# --- Item 1 & 2: main's exit status and its own test coverage --------------

def test_main_returns_1_and_keeps_going_when_a_middle_table_fails(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")
    seen_cut, seen_install = [], []

    def fake_cut(name, *, force=False):
        seen_cut.append(name)
        if name == "b":
            raise RuntimeError("boom")
        p = tmp_path / f"{name}.pmtiles"
        p.write_bytes(b"x")
        return {"pmtiles": p}

    def fake_install(name, artifacts):
        seen_install.append(name)
        return []

    monkeypatch.setattr(hydro_tiles, "cut", fake_cut)
    monkeypatch.setattr(hydro_tiles, "install", fake_install)

    status = hydro_tiles.main(["a", "b", "c"])

    assert status == 1
    assert seen_cut == ["a", "b", "c"]
    assert seen_install == ["a", "c"]
    out = capsys.readouterr().out
    assert "FAILED b: boom" in out
    assert out.count("FAILED") == 1


def test_main_returns_0_when_every_table_succeeds(monkeypatch, tmp_path):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")

    def fake_cut(name, *, force=False):
        p = tmp_path / f"{name}.pmtiles"
        p.write_bytes(b"x")
        return {"pmtiles": p}

    monkeypatch.setattr(hydro_tiles, "cut", fake_cut)
    monkeypatch.setattr(hydro_tiles, "install", lambda name, artifacts: [])

    assert hydro_tiles.main(["a", "b"]) == 0


def test_main_defaults_to_every_spatial_table(monkeypatch, tmp_path):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")
    monkeypatch.setattr(hydro_tiles, "table_names", lambda: ["x", "y"])
    seen = []

    def fake_cut(name, *, force=False):
        seen.append(name)
        p = tmp_path / f"{name}.pmtiles"
        p.write_bytes(b"x")
        return {"pmtiles": p}

    monkeypatch.setattr(hydro_tiles, "cut", fake_cut)
    monkeypatch.setattr(hydro_tiles, "install", lambda name, artifacts: [])

    hydro_tiles.main([])
    assert seen == ["x", "y"]


def test_main_catches_a_systemexit_from_cut_without_aborting(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")

    def fake_cut(name, *, force=False):
        raise SystemExit("tippecanoe not found on PATH: install it to cut PMTiles")

    monkeypatch.setattr(hydro_tiles, "cut", fake_cut)
    monkeypatch.setattr(hydro_tiles, "install", lambda name, artifacts: [])

    status = hydro_tiles.main(["a"])
    assert status == 1
    assert "FAILED a:" in capsys.readouterr().out


# --- Item 3: an up-to-date path, and cut never keeps its copy --------------

def test_cut_removes_its_copy_of_the_parquet_after_a_successful_run(tmp_path, monkeypatch):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")
    prepared_path = _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    _stub_tippecanoe(monkeypatch)
    handed = []
    monkeypatch.setattr(hydro_tiles.subprocess, "run", _make_add_fake(record=handed))

    artifacts = hydro_tiles.cut("nhd-flowline")

    copy_path = hydro_tiles.WORK / "nhd-flowline" / "nhd-flowline.parquet"
    assert not copy_path.exists()
    assert prepared_path.read_bytes() == b"original-parquet-bytes"
    assert handed == [copy_path]
    assert all(p.exists() for p in artifacts.values())


def test_cut_removes_its_copy_even_when_portolan_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    _stub_tippecanoe(monkeypatch)
    monkeypatch.setattr(
        hydro_tiles.subprocess, "run",
        _make_add_fake(create=(), returncode=1),
    )

    with pytest.raises(SystemExit):
        hydro_tiles.cut("nhd-flowline")

    copy_path = hydro_tiles.WORK / "nhd-flowline" / "nhd-flowline.parquet"
    assert not copy_path.exists()


def test_a_second_unforced_cut_runs_no_subprocess(tmp_path, monkeypatch):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    item_dir = hydro_tiles.WORK / "nhd-flowline"
    item_dir.mkdir(parents=True)
    (item_dir / "nhd-flowline.pmtiles").write_bytes(b"pm")
    (item_dir / "styles").mkdir()
    (item_dir / "styles" / "default.json").write_text("{}")
    (item_dir / "nhd-flowline.thumb.jpg").write_bytes(b"jpg")
    _stub_tippecanoe(monkeypatch)

    def _forbidden(cmd, **kwargs):
        raise AssertionError(f"subprocess.run should not run for an up-to-date cut: {cmd}")

    monkeypatch.setattr(hydro_tiles.subprocess, "run", _forbidden)

    artifacts = hydro_tiles.cut("nhd-flowline")
    assert artifacts["pmtiles"] == item_dir / "nhd-flowline.pmtiles"
    assert artifacts["style"] == item_dir / "styles" / "default.json"
    assert artifacts["thumbnail"] == item_dir / "nhd-flowline.thumb.jpg"


def test_a_forced_cut_runs_the_subprocess_even_when_up_to_date(tmp_path, monkeypatch):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    item_dir = hydro_tiles.WORK / "nhd-flowline"
    item_dir.mkdir(parents=True)
    (item_dir / "nhd-flowline.pmtiles").write_bytes(b"pm")
    (item_dir / "styles").mkdir()
    (item_dir / "styles" / "default.json").write_text("{}")
    (item_dir / "nhd-flowline.thumb.jpg").write_bytes(b"jpg")
    _stub_tippecanoe(monkeypatch)
    handed = []
    monkeypatch.setattr(hydro_tiles.subprocess, "run", _make_add_fake(record=handed))

    hydro_tiles.cut("nhd-flowline", force=True)

    assert handed == [item_dir / "nhd-flowline.parquet"]


# --- Item 4: a named failure when portolan leaves an artifact missing ------

def test_cut_fails_by_name_when_portolan_add_leaves_an_artifact_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    _stub_tippecanoe(monkeypatch)
    monkeypatch.setattr(
        hydro_tiles.subprocess, "run",
        _make_add_fake(create=("pmtiles", "style")),  # no thumbnail
    )

    with pytest.raises(SystemExit) as excinfo:
        hydro_tiles.cut("nhd-flowline")

    assert "nhd-flowline" in str(excinfo.value)
    assert "thumbnail" in str(excinfo.value)


# ---------------------------------------------------------------------------
# Round 2 fix: a zero-byte artifact left by an interrupted earlier run is
# not "up to date" -- it is re-cut, and if `portolan add` itself leaves one
# empty it is a named failure, same as a missing one.
# ---------------------------------------------------------------------------

def test_an_empty_artifact_is_not_treated_as_up_to_date(tmp_path, monkeypatch):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    item_dir = hydro_tiles.WORK / "nhd-flowline"
    item_dir.mkdir(parents=True)
    (item_dir / "nhd-flowline.pmtiles").write_bytes(b"")  # interrupted earlier run
    (item_dir / "styles").mkdir()
    (item_dir / "styles" / "default.json").write_text("{}")
    (item_dir / "nhd-flowline.thumb.jpg").write_bytes(b"jpg")
    _stub_tippecanoe(monkeypatch)
    handed = []
    monkeypatch.setattr(hydro_tiles.subprocess, "run", _make_add_fake(record=handed))

    artifacts = hydro_tiles.cut("nhd-flowline")

    assert handed == [item_dir / "nhd-flowline.parquet"]
    assert artifacts["pmtiles"].stat().st_size > 0


def test_cut_fails_by_name_when_portolan_add_leaves_an_empty_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr(hydro_tiles, "WORK", tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    _stub_tippecanoe(monkeypatch)
    monkeypatch.setattr(
        hydro_tiles.subprocess, "run",
        _make_add_fake(empty=("thumbnail",)),
    )

    with pytest.raises(SystemExit) as excinfo:
        hydro_tiles.cut("nhd-flowline")

    assert "nhd-flowline" in str(excinfo.value)
    assert "thumbnail" in str(excinfo.value)
