import json
import os
import sys
import time

import finalize
import layout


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
