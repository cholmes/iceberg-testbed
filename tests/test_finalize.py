import json
import os
import shutil
import sys
import time

import pytest

import finalize
import layout
import range_server
import relocate


# ------------------------------------------------------------- current_metadata
def test_current_metadata_resolves_a_uuid_hint_with_no_newline(tmp_path):
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir()
    (meta_dir / "version-hint.text").write_text("70be7d33-0674-4262-b65f-a35d66842364")
    (meta_dir / "70be7d33-0674-4262-b65f-a35d66842364.metadata.json").write_text(
        json.dumps({"ok": True})
    )

    name, meta = finalize.current_metadata(tmp_path)
    assert name == "70be7d33-0674-4262-b65f-a35d66842364.metadata.json"
    assert meta == {"ok": True}


def test_current_metadata_resolves_a_numeric_hint_to_the_v_prefixed_file(tmp_path):
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir()
    (meta_dir / "version-hint.text").write_text("10\n")
    for n in range(1, 11):
        (meta_dir / f"v{n}.metadata.json").write_text(json.dumps({"v": n}))

    name, meta = finalize.current_metadata(tmp_path)
    assert name == "v10.metadata.json"
    assert meta == {"v": 10}


def test_current_metadata_prefers_v10_over_v9_without_a_hint(tmp_path):
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir()
    for n in range(1, 11):
        (meta_dir / f"v{n}.metadata.json").write_text(json.dumps({"v": n}))

    name, meta = finalize.current_metadata(tmp_path)
    assert name == "v10.metadata.json"
    assert meta == {"v": 10}


def test_current_metadata_falls_back_to_the_newest_metadata_json_by_mtime(tmp_path):
    """No hint, no `v<N>.metadata.json` -- the UUID-named shape with no
    version-hint.text at all, which `finalize()` never actually hits (every
    real table has a hint), but the fallback this pins is what keeps the
    function total rather than raising on an unexpected layout.
    """
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir()
    older = meta_dir / "aaaaaaaa-0000-0000-0000-000000000000.metadata.json"
    newer = meta_dir / "bbbbbbbb-0000-0000-0000-000000000000.metadata.json"
    older.write_text(json.dumps({"which": "older"}))
    time.sleep(0.01)
    newer.write_text(json.dumps({"which": "newer"}))

    name, meta = finalize.current_metadata(tmp_path)
    assert name == newer.name
    assert meta == {"which": "newer"}


# -------------------------------------------------------------- metadata_versions
def test_metadata_versions_sorts_numerically(tmp_path):
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir()
    for n in (1, 2, 10):
        (meta_dir / f"v{n}.metadata.json").write_text("{}")

    assert finalize.metadata_versions(tmp_path)[:3] == [
        "v1.metadata.json", "v2.metadata.json", "v10.metadata.json"]


def test_metadata_versions_sorts_v_numbered_files_before_uuid_named_ones(tmp_path):
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir()
    (meta_dir / "v2.metadata.json").write_text("{}")
    (meta_dir / "zzzz-uuid.metadata.json").write_text("{}")
    (meta_dir / "aaaa-uuid.metadata.json").write_text("{}")

    assert finalize.metadata_versions(tmp_path) == [
        "v2.metadata.json", "aaaa-uuid.metadata.json", "zzzz-uuid.metadata.json",
    ]


# ------------------------------------------------------------- rehearsal_symlink
def test_rehearsal_symlink_is_idempotent_and_relative(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "group_of", lambda name, cfg=None: "standalone")

    link = finalize.rehearsal_symlink("sample-table", base=tmp_path)

    assert link == tmp_path / "rehearsal" / "standalone" / "sample-table" / "table"
    assert link.is_symlink()
    assert os.readlink(link) == "../../../tables/sample-table"

    # idempotent: a second call finds it already there and does not raise
    again = finalize.rehearsal_symlink("sample-table", base=tmp_path)
    assert again == link
    assert os.readlink(again) == "../../../tables/sample-table"


def test_rehearsal_symlink_uses_the_table_group_not_a_literal(tmp_path, monkeypatch):
    """A table whose group is not `standalone` -- the only group that
    exists in tables.json today -- must still get a symlink under its own
    group, with a target that actually resolves to <base>/tables/<name>.
    This is what pins the fix for the review finding that `rehearsal_symlink`
    (and `finalize()`'s dress-rehearsal URL) must derive the group from
    `layout.group_of`, not compose the literal "standalone" by hand.
    """
    monkeypatch.setattr(layout, "group_of", lambda name, cfg=None: "versioned")

    link = finalize.rehearsal_symlink("sample-table", base=tmp_path)

    assert link == tmp_path / "rehearsal" / "versioned" / "sample-table" / "table"
    assert link.is_symlink()
    resolved_target = (link.parent / os.readlink(link)).resolve()
    assert resolved_target == (tmp_path / "tables" / "sample-table").resolve()

    # idempotent here too
    again = finalize.rehearsal_symlink("sample-table", base=tmp_path)
    assert again == link


# --------------------------------------------------------------------------- cli
def test_main_all_selects_every_table_with_a_local_metadata_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(finalize, "TABLES", tmp_path)
    monkeypatch.setattr(layout, "table_names", lambda cfg=None: ["a", "b", "c"])
    (tmp_path / "a" / "metadata").mkdir(parents=True)
    (tmp_path / "c" / "metadata").mkdir(parents=True)

    seen = []
    monkeypatch.setattr(finalize, "finalize", lambda name: seen.append(name) or 0)
    monkeypatch.setattr(sys, "argv", ["finalize.py", "--all"])

    assert finalize.main() == 0
    assert seen == ["a", "c"]


def test_main_versioned_selects_only_is_versioned_tables_built_locally(tmp_path, monkeypatch):
    monkeypatch.setattr(finalize, "TABLES", tmp_path)
    monkeypatch.setattr(layout, "table_names", lambda cfg=None: ["a", "b"])
    monkeypatch.setattr(layout, "is_versioned", lambda name, cfg=None: name == "b")
    (tmp_path / "a" / "metadata").mkdir(parents=True)
    (tmp_path / "b" / "metadata").mkdir(parents=True)

    seen = []
    monkeypatch.setattr(finalize, "finalize", lambda name: seen.append(name) or 0)
    monkeypatch.setattr(sys, "argv", ["finalize.py", "--versioned"])

    assert finalize.main() == 0
    assert seen == ["b"]


# ------------------------------------------- _snapshot_expectation_entries
def test_snapshot_expectation_entries_omits_null_geometries_when_zero_or_absent():
    snapshots = [{"snapshot_id": "1", "rows": 10}, {"snapshot_id": "2", "rows": 20}]
    null_counts = {"1": 0}  # "2" has no entry at all

    entries = finalize._snapshot_expectation_entries(snapshots, null_counts)

    assert entries == [
        {"snapshot_id": "1", "rows": 10},
        {"snapshot_id": "2", "rows": 20},
    ]


def test_snapshot_expectation_entries_includes_null_geometries_when_nonzero():
    snapshots = [{"snapshot_id": "1", "rows": 1926}]
    null_counts = {"1": 371}

    entries = finalize._snapshot_expectation_entries(snapshots, null_counts)

    assert entries == [{"snapshot_id": "1", "rows": 1926, "null_geometries": 371}]


# --------------------------------------------- a table with no geometry column
def test_a_table_with_no_geometry_reads_rows_and_no_validity(tmp_path):
    """``read_every_snapshot`` with ``geom=None`` against a tiny, hand-built,
    geometry-free table served over real HTTP -- it must count rows without
    ever interpolating ``None`` into ``ST_IsValid(...)``.
    """
    import duckdb

    con = duckdb.connect()
    for ext in ("iceberg", "httpfs"):
        con.execute(f"INSTALL {ext}; LOAD {ext};")
    con.execute("CREATE TABLE t AS SELECT * FROM (VALUES (1, 'a'), (2, 'b'), (3, 'c')) AS v(id, label)")

    table_dir = tmp_path / "t"
    con.execute(f"COPY t TO '{table_dir}' (FORMAT ICEBERG)")

    port = range_server.free_port()
    url = f"http://127.0.0.1:{port}/t"
    relocate.relocate(table_dir, url)

    with range_server.serve(tmp_path, port):
        snaps = finalize.read_every_snapshot(con, url, None)

    assert snaps[0]["rows"] == 3
    assert snaps[0]["invalid_geometries"] is None
    assert snaps[0]["null_geometries"] == 0


def test_a_table_with_no_geometry_records_no_null_geometry_expectation():
    snapshots = [{"snapshot_id": "1", "rows": 3, "invalid_geometries": None, "null_geometries": 0}]

    entries = finalize._snapshot_expectation_entries(snapshots, {"1": 0})

    assert entries == [{"snapshot_id": "1", "rows": 3}]


@pytest.mark.skipif(
    not (layout.build_dir("nhd-fcode") / "metadata").exists(),
    reason="nhd-fcode is not built until Task 15",
)
def test_finalizing_a_table_with_no_geometry_writes_a_null_bbox(tmp_path, monkeypatch):
    """Runs the real ``finalize()`` against a COPY of ``build/tables/nhd-fcode``
    under ``tmp_path`` -- never the real table -- with ``layout.expected_path``
    redirected too, so nothing under the real ``build/tables/`` or the tracked
    ``scripts/expected.json`` is touched.
    """
    real_table_dir = layout.build_dir("nhd-fcode")
    real_metadata_names = sorted(p.name for p in (real_table_dir / "metadata").iterdir())
    real_expected_path = layout.expected_path()
    real_expected_bytes = real_expected_path.read_bytes()

    tables_dir = tmp_path / "tables"
    shutil.copytree(real_table_dir, tables_dir / "nhd-fcode")
    shutil.copy(
        real_table_dir.parent / "nhd-fcode.build.json",
        tables_dir / "nhd-fcode.build.json",
    )
    monkeypatch.setattr(layout, "expected_path", lambda: tmp_path / "expected.json")

    rc = finalize.finalize("nhd-fcode", base=tmp_path)

    doc = json.loads((tables_dir / "nhd-fcode.snapshots.json").read_text())
    assert rc == 0
    assert doc["geometry_column"] is None and doc["bbox"] is None and doc["crs"] is None

    # the real table and the tracked expectations file were never touched
    assert sorted(p.name for p in (real_table_dir / "metadata").iterdir()) == real_metadata_names
    assert real_expected_path.read_bytes() == real_expected_bytes


def test_the_rehearsal_symlink_uses_the_hydrography_group(tmp_path):
    link = finalize.rehearsal_symlink("nhd-flowline", base=tmp_path)
    assert link.relative_to(tmp_path).as_posix() == "rehearsal/hydrography/nhd-flowline/table"


# --- Final review item 6: the sidecar records what the rehearsal measured ---

def test_the_sidecar_records_the_geometry_counts_per_snapshot(tmp_path, monkeypatch):
    """`finalize` measures `invalid_geometries` and `null_geometries` per
    snapshot; both now reach `<name>.snapshots.json`, where the collection
    descriptions read them. Runs against a table built here under `tmp_path`,
    never one under `build/`."""
    import duckdb

    con = duckdb.connect()
    for ext in ("iceberg", "spatial", "httpfs"):
        con.execute(f"INSTALL {ext}; LOAD {ext};")
    con.execute("CREATE TABLE t AS SELECT * FROM (VALUES (1, 'a'), (2, 'b')) AS v(id, label)")

    tables_dir = tmp_path / "tables"
    tables_dir.mkdir()
    con.execute(f"COPY t TO '{tables_dir / 'nhd-fcode'}' (FORMAT ICEBERG)")
    con.close()

    monkeypatch.setattr(layout, "expected_path", lambda: tmp_path / "expected.json")
    assert finalize.finalize("nhd-fcode", base=tmp_path) == 0

    doc = json.loads((tables_dir / "nhd-fcode.snapshots.json").read_text())
    assert doc["snapshots"], "no snapshot was recorded"
    for snapshot in doc["snapshots"]:
        assert "invalid_geometries" in snapshot and "null_geometries" in snapshot
        # no geometry column at all: null, and a counted zero
        assert snapshot["invalid_geometries"] is None
        assert snapshot["null_geometries"] == 0
