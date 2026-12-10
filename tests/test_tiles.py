import subprocess
from pathlib import Path

import pytest

import hydro_styles
import thumbs
import tiles
import layout


def test_tiles_are_cut_for_every_collection_whose_visuals_are_ours():
    assert tiles.table_names() == layout.own_visual_names()
    assert len(tiles.table_names()) == 17
    assert tiles.table_names("hydrography") == [
        n for n in layout.tables_in_group("hydrography") if layout.is_spatial(n)]
    assert len(tiles.table_names("standalone")) == 6


def _touched_artifacts(tmp_path, name, monkeypatch=None):
    """Three touched files standing in for what `cut` would have produced.

    A rendered thumbnail is put where `thumbs` writes them too:
    `install` publishes that one, never the one `portolan add` drew.
    """
    src = tmp_path / "scratch-src"
    src.mkdir()
    if monkeypatch is not None:
        rendered = tmp_path / "rendered"
        rendered.mkdir(exist_ok=True)
        (rendered / f"{name}.thumb.jpg").write_bytes(b"rendered")
        monkeypatch.setattr(layout, "thumbs_dir", lambda group, cfg=None: rendered)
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
    artifacts = _touched_artifacts(tmp_path, "nhd-flowline", monkeypatch)
    written = tiles.install("nhd-flowline", artifacts)
    assert written == [
        "hydrography/nhd-flowline/nhd-flowline.pmtiles",
        "hydrography/nhd-flowline/styles/default.json",
        "hydrography/nhd-flowline/nhd-flowline.thumb.jpg",
    ]
    for rel in written:
        assert (tmp_path / rel).is_file()


def test_nothing_is_written_inside_a_tables_location(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    artifacts = _touched_artifacts(tmp_path, "nhd-flowline", monkeypatch)
    for p in tiles.install("nhd-flowline", artifacts):
        assert "/table/" not in p


def test_a_missing_tippecanoe_fails_by_name(tmp_path, monkeypatch):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    monkeypatch.setattr(tiles.shutil, "which", lambda x: None)
    with pytest.raises(SystemExit, match="tippecanoe"):
        tiles.cut("nhd-flowline")


def test_every_scratch_directory_is_under_the_gitignored_build_directory():
    for name in tiles.table_names():
        assert tiles.work_dir(name).is_relative_to(layout.REPO / "build")


def test_the_tiles_and_thumbnails_are_gitignored_but_the_style_is_not():
    lines = (layout.REPO / ".gitignore").read_text().split("\n")
    assert "*/*/*.pmtiles" in lines
    assert "*/*/*.thumb.jpg" in lines
    assert not any("styles" in line and not line.startswith("#") for line in lines)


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


@pytest.fixture(autouse=True)
def _no_portolan_env(monkeypatch):
    """`PORTOLAN` in the developer's own environment must not reach a test."""
    monkeypatch.delenv("PORTOLAN", raising=False)


def _stub_resolve_portolan(monkeypatch, path="/opt/portolan-0.8.0/bin/portolan"):
    """Stand in for `resolve_portolan`, so `main` runs no real `portolan`."""
    monkeypatch.setattr(
        tiles, "resolve_portolan", lambda: (path, "portolan, version 0.8.0")
    )
    return path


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


def _written(path: Path) -> Path:
    path.write_bytes(b"x")
    return path


def _stub_tippecanoe(monkeypatch):
    monkeypatch.setattr(tiles.shutil, "which", lambda x: "/usr/bin/tippecanoe")


def _prepared_stand_in(tmp_path, monkeypatch, name, content=b"original-parquet-bytes"):
    prepared = tmp_path / "prepared"
    prepared.mkdir(exist_ok=True)
    path = prepared / f"{name}.parquet"
    path.write_bytes(content)
    monkeypatch.setattr(tiles.prepare_hydro, "PREPARED", prepared)
    return path


# --- Item 1 & 2: main's exit status and its own test coverage --------------

def test_main_returns_1_and_keeps_going_when_a_middle_table_fails(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _stub_resolve_portolan(monkeypatch)
    seen_cut, seen_install = [], []

    def fake_cut(name, *, force=False):
        seen_cut.append(name)
        if name == "nhd-flowline":
            raise RuntimeError("boom")
        p = tmp_path / f"{name}.pmtiles"
        p.write_bytes(b"x")
        return {"pmtiles": p}

    def fake_install(name, artifacts):
        seen_install.append(name)
        return []

    monkeypatch.setattr(tiles, "cut", fake_cut)
    monkeypatch.setattr(tiles, "install", fake_install)

    status = tiles.main(["nhd-area", "nhd-flowline", "wbd-hu2"])

    assert status == 1
    assert seen_cut == ["nhd-area", "nhd-flowline", "wbd-hu2"]
    assert seen_install == ["nhd-area", "wbd-hu2"]
    out = capsys.readouterr().out
    assert "FAILED nhd-flowline: boom" in out
    assert out.count("FAILED") == 1


def test_main_returns_0_when_every_table_succeeds(monkeypatch, tmp_path):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _stub_resolve_portolan(monkeypatch)

    def fake_cut(name, *, force=False):
        p = tmp_path / f"{name}.pmtiles"
        p.write_bytes(b"x")
        return {"pmtiles": p}

    monkeypatch.setattr(tiles, "cut", fake_cut)
    monkeypatch.setattr(tiles, "install", lambda name, artifacts: [])

    assert tiles.main(["nhd-area", "census-blocks-ca"]) == 0


def test_main_defaults_to_every_spatial_table(monkeypatch, tmp_path):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _stub_resolve_portolan(monkeypatch)
    monkeypatch.setattr(tiles, "table_names", lambda group=None: ["census-blocks-ca", "wbd-hu2"])
    seen = []

    def fake_cut(name, *, force=False):
        seen.append(name)
        p = tmp_path / f"{name}.pmtiles"
        p.write_bytes(b"x")
        return {"pmtiles": p}

    monkeypatch.setattr(tiles, "cut", fake_cut)
    monkeypatch.setattr(tiles, "install", lambda name, artifacts: [])

    tiles.main([])
    assert seen == ["census-blocks-ca", "wbd-hu2"]


def test_main_catches_a_systemexit_from_cut_without_aborting(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _stub_resolve_portolan(monkeypatch)

    def fake_cut(name, *, force=False):
        raise SystemExit("tippecanoe not found on PATH: install it to cut PMTiles")

    monkeypatch.setattr(tiles, "cut", fake_cut)
    monkeypatch.setattr(tiles, "install", lambda name, artifacts: [])

    status = tiles.main(["nhd-area"])
    assert status == 1
    assert "FAILED nhd-area:" in capsys.readouterr().out


# --- Item 3: an up-to-date path, and cut never keeps its copy --------------

def test_cut_removes_its_copy_of_the_parquet_after_a_successful_run(tmp_path, monkeypatch):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    prepared_path = _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    _stub_tippecanoe(monkeypatch)
    handed = []
    monkeypatch.setattr(tiles.subprocess, "run", _make_add_fake(record=handed))

    artifacts = tiles.cut("nhd-flowline")

    copy_path = tiles.work_dir("nhd-flowline") / "nhd-flowline" / "nhd-flowline.parquet"
    assert not copy_path.exists()
    assert prepared_path.read_bytes() == b"original-parquet-bytes"
    assert handed == [copy_path]
    assert all(p.exists() for p in artifacts.values())


def test_cut_removes_its_copy_even_when_portolan_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    _stub_tippecanoe(monkeypatch)
    monkeypatch.setattr(
        tiles.subprocess, "run",
        _make_add_fake(create=(), returncode=1),
    )

    with pytest.raises(SystemExit):
        tiles.cut("nhd-flowline")

    copy_path = tiles.work_dir("nhd-flowline") / "nhd-flowline" / "nhd-flowline.parquet"
    assert not copy_path.exists()


def test_a_second_unforced_cut_runs_no_subprocess(tmp_path, monkeypatch):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    item_dir = tiles.work_dir("nhd-flowline") / "nhd-flowline"
    item_dir.mkdir(parents=True)
    (item_dir / "nhd-flowline.pmtiles").write_bytes(b"pm")
    (item_dir / "styles").mkdir()
    (item_dir / "styles" / "default.json").write_text("{}")
    (item_dir / "nhd-flowline.thumb.jpg").write_bytes(b"jpg")
    _stub_tippecanoe(monkeypatch)

    def _forbidden(cmd, **kwargs):
        raise AssertionError(f"subprocess.run should not run for an up-to-date cut: {cmd}")

    monkeypatch.setattr(tiles.subprocess, "run", _forbidden)

    artifacts = tiles.cut("nhd-flowline")
    assert artifacts["pmtiles"] == item_dir / "nhd-flowline.pmtiles"
    assert artifacts["style"] == item_dir / "styles" / "default.json"
    assert artifacts["thumbnail"] == item_dir / "nhd-flowline.thumb.jpg"


def test_a_forced_cut_runs_the_subprocess_even_when_up_to_date(tmp_path, monkeypatch):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    item_dir = tiles.work_dir("nhd-flowline") / "nhd-flowline"
    item_dir.mkdir(parents=True)
    (item_dir / "nhd-flowline.pmtiles").write_bytes(b"pm")
    (item_dir / "styles").mkdir()
    (item_dir / "styles" / "default.json").write_text("{}")
    (item_dir / "nhd-flowline.thumb.jpg").write_bytes(b"jpg")
    _stub_tippecanoe(monkeypatch)
    handed = []
    monkeypatch.setattr(tiles.subprocess, "run", _make_add_fake(record=handed))

    tiles.cut("nhd-flowline", force=True)

    assert handed == [item_dir / "nhd-flowline.parquet"]


# --- Item 4: a named failure when portolan leaves an artifact missing ------

def test_cut_fails_by_name_when_portolan_add_leaves_an_artifact_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    _stub_tippecanoe(monkeypatch)
    monkeypatch.setattr(
        tiles.subprocess, "run",
        _make_add_fake(create=("pmtiles", "style")),  # no thumbnail
    )

    with pytest.raises(SystemExit) as excinfo:
        tiles.cut("nhd-flowline")

    assert "nhd-flowline" in str(excinfo.value)
    assert "thumbnail" in str(excinfo.value)


# ---------------------------------------------------------------------------
# Round 2 fix: a zero-byte artifact left by an interrupted earlier run is
# not "up to date" -- it is re-cut, and if `portolan add` itself leaves one
# empty it is a named failure, same as a missing one.
# ---------------------------------------------------------------------------

def test_an_empty_artifact_is_not_treated_as_up_to_date(tmp_path, monkeypatch):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    item_dir = tiles.work_dir("nhd-flowline") / "nhd-flowline"
    item_dir.mkdir(parents=True)
    (item_dir / "nhd-flowline.pmtiles").write_bytes(b"")  # interrupted earlier run
    (item_dir / "styles").mkdir()
    (item_dir / "styles" / "default.json").write_text("{}")
    (item_dir / "nhd-flowline.thumb.jpg").write_bytes(b"jpg")
    _stub_tippecanoe(monkeypatch)
    handed = []
    monkeypatch.setattr(tiles.subprocess, "run", _make_add_fake(record=handed))

    artifacts = tiles.cut("nhd-flowline")

    assert handed == [item_dir / "nhd-flowline.parquet"]
    assert artifacts["pmtiles"].stat().st_size > 0


def test_cut_fails_by_name_when_portolan_add_leaves_an_empty_artifact(tmp_path, monkeypatch):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    _stub_tippecanoe(monkeypatch)
    monkeypatch.setattr(
        tiles.subprocess, "run",
        _make_add_fake(empty=("thumbnail",)),
    )

    with pytest.raises(SystemExit) as excinfo:
        tiles.cut("nhd-flowline")

    assert "nhd-flowline" in str(excinfo.value)
    assert "thumbnail" in str(excinfo.value)


# --- Final review item 9: which portolan runs is not left to PATH order ----

def test_the_portolan_command_is_portolan_when_the_variable_is_unset():
    assert tiles.portolan_command() == "portolan"


def test_the_portolan_environment_variable_names_the_command(monkeypatch):
    monkeypatch.setenv("PORTOLAN", "/opt/portolan-0.8.0/bin/portolan")
    assert tiles.portolan_command() == "/opt/portolan-0.8.0/bin/portolan"


def test_an_empty_portolan_variable_falls_back_to_path(monkeypatch):
    monkeypatch.setenv("PORTOLAN", "")
    assert tiles.portolan_command() == "portolan"


def test_cut_runs_the_portolan_the_variable_names(tmp_path, monkeypatch):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    monkeypatch.setenv("PORTOLAN", "/opt/portolan-0.8.0/bin/portolan")
    _prepared_stand_in(tmp_path, monkeypatch, "nhd-flowline")
    _stub_tippecanoe(monkeypatch)

    commands = []

    def fake_run(cmd, **kwargs):
        commands.append(cmd)
        if cmd[1] == "init":
            return _init_fake(cmd, **kwargs)
        return _make_add_fake()(cmd, **kwargs)

    monkeypatch.setattr(tiles.subprocess, "run", fake_run)
    tiles.cut("nhd-flowline")

    assert commands, "portolan was never run"
    assert all(cmd[0] == "/opt/portolan-0.8.0/bin/portolan" for cmd in commands)


def test_resolve_portolan_returns_the_path_and_the_version(monkeypatch):
    monkeypatch.setattr(tiles.shutil, "which", lambda c: f"/opt/bin/{c}")
    monkeypatch.setattr(
        tiles.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout="portolan, version 0.8.0\n", stderr=""),
    )

    path, version = tiles.resolve_portolan()

    assert path == "/opt/bin/portolan"
    assert version == "portolan, version 0.8.0"


def test_resolve_portolan_fails_by_name_when_it_is_not_on_path(monkeypatch):
    monkeypatch.setenv("PORTOLAN", "/nowhere/portolan")
    monkeypatch.setattr(tiles.shutil, "which", lambda c: None)

    with pytest.raises(SystemExit) as excinfo:
        tiles.resolve_portolan()

    assert "/nowhere/portolan" in str(excinfo.value)
    assert "PORTOLAN" in str(excinfo.value)


def test_resolve_portolan_fails_when_the_command_cannot_be_run(monkeypatch):
    monkeypatch.setattr(tiles.shutil, "which", lambda c: "/opt/bin/portolan")
    monkeypatch.setattr(
        tiles.subprocess, "run",
        lambda argv, **kw: subprocess.CompletedProcess(
            argv, 1, stdout="", stderr="ImportError: cannot import name 'Catalog'"
        ),
    )

    with pytest.raises(SystemExit) as excinfo:
        tiles.resolve_portolan()

    assert "/opt/bin/portolan" in str(excinfo.value)
    assert "ImportError" in str(excinfo.value)


def test_main_prints_the_resolved_portolan_once_before_cutting(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")
    order = []
    monkeypatch.setattr(
        tiles, "resolve_portolan",
        lambda: order.append("resolved") or ("/opt/bin/portolan", "portolan, version 0.8.0"),
    )

    def fake_cut(name, *, force=False):
        order.append(name)
        p = tmp_path / f"{name}.pmtiles"
        p.write_bytes(b"x")
        return {"pmtiles": p}

    monkeypatch.setattr(tiles, "cut", fake_cut)
    monkeypatch.setattr(tiles, "install", lambda name, artifacts: [])

    assert tiles.main(["nhd-area", "census-blocks-ca"]) == 0

    assert order == ["resolved", "nhd-area", "census-blocks-ca"]
    out = capsys.readouterr().out
    assert "/opt/bin/portolan" in out
    assert out.count("portolan, version 0.8.0") == 1


def test_main_exits_non_zero_without_cutting_when_portolan_cannot_be_run(monkeypatch, tmp_path):
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")

    def boom():
        raise SystemExit("portolan not found: 'portolan' is not on PATH")

    monkeypatch.setattr(tiles, "resolve_portolan", boom)
    monkeypatch.setattr(
        tiles, "cut",
        lambda name, *, force=False: pytest.fail("nothing may be cut"),
    )

    with pytest.raises(SystemExit) as excinfo:
        tiles.main(["nhd-area"])

    assert "portolan not found" in str(excinfo.value)


def test_a_standalone_only_run_needs_no_portolan_at_all(monkeypatch, tmp_path):
    """The machine cutting standalone tiles need not have Portolan installed."""
    monkeypatch.setattr(tiles, "work_dir", lambda name: tmp_path / "work")

    def boom():
        raise SystemExit("portolan not found: 'portolan' is not on PATH")

    monkeypatch.setattr(tiles, "resolve_portolan", boom)
    monkeypatch.setattr(
        tiles, "cut",
        lambda name, *, force=False: {"pmtiles": _written(tmp_path / f"{name}.pmtiles")},
    )
    monkeypatch.setattr(tiles, "install", lambda name, artifacts: [])

    assert tiles.main(["census-blocks-ca", "airports-edits"]) == 0


# --- The thumbnail published is the rendered one, never portolan's ---------


def test_install_publishes_the_rendered_thumbnail_not_the_one_portolan_drew(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    artifacts = _touched_artifacts(tmp_path, "nhd-flowline", monkeypatch)
    artifacts["thumbnail"].write_bytes(b"three patches of california")

    tiles.install("nhd-flowline", artifacts)

    published = tmp_path / layout.tiles_path("nhd-flowline", "thumbnail")
    assert published.read_bytes() == b"rendered"


def test_install_says_what_to_run_when_no_thumbnail_was_rendered(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    monkeypatch.setattr(layout, "thumbs_dir", lambda group, cfg=None: tmp_path / "nothing-here")
    artifacts = _touched_artifacts(tmp_path, "nhdplus-catchment")

    with pytest.raises(SystemExit) as excinfo:
        tiles.install("nhdplus-catchment", artifacts)

    assert "thumbs.py nhdplus-catchment" in str(excinfo.value)


def test_an_empty_rendered_thumbnail_is_refused_rather_than_published(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    artifacts = _touched_artifacts(tmp_path, "nhd-area", monkeypatch)
    thumbs.rendered_path("nhd-area").write_bytes(b"")

    with pytest.raises(SystemExit, match="no rendered thumbnail"):
        tiles.install("nhd-area", artifacts)
