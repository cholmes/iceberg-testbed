import json
from datetime import datetime
from pathlib import Path

import pytest

import append_live
import layout
import publish


def _seed_table_dir(table_dir: Path) -> set[Path]:
    """Mirror `append()`'s own seeding (the staging dir just before the
    commit) and its `pre_existing` snapshot, so this test's starting point
    matches what the real function does at that moment.
    """
    (table_dir / "metadata").mkdir(parents=True)
    (table_dir / "data").mkdir(parents=True)
    (table_dir / "metadata" / "v3.metadata.json").write_text("{}")
    (table_dir / "metadata" / "version-hint.text").write_text("3")
    return {p.resolve() for p in table_dir.rglob("*") if p.is_file()}


def _commit_a_new_snapshot(table_dir: Path) -> None:
    """Mirror what the DuckDB/Iceberg commit (append()'s step 4/5) leaves
    behind: new data and manifest files, a new metadata.json, and
    version-hint.text rewritten *in place* at the same path -- never a new
    file -- to point at it.
    """
    (table_dir / "data" / "00000-1111-aaaa.parquet").write_text("data")
    (table_dir / "metadata" / "aaaa1111-m0.avro").write_text("manifest")
    (table_dir / "metadata" / "snap-55555.avro").write_text("manifest-list")
    (table_dir / "metadata" / "v4.metadata.json").write_text("{}")
    (table_dir / "metadata" / "version-hint.text").write_text("4")


def test_the_rewritten_hint_is_never_in_new_files_this_pins_the_bug_precondition(tmp_path):
    """Confirms where `pre_existing` is snapshotted relative to the hint:
    it is written before the snapshot is taken, so the identity scan that
    builds `new_files` never sees it as new, even though its contents
    changed. If this assertion ever starts failing, `files_to_publish`'s
    docstring is describing a precondition that no longer holds.
    """
    table_dir = tmp_path / "ns" / "tbl"
    pre_existing = _seed_table_dir(table_dir)
    _commit_a_new_snapshot(table_dir)

    new_files = sorted(
        p for p in table_dir.rglob("*")
        if p.is_file() and p.resolve() not in pre_existing and p.name != "_requests.log"
    )

    hint_path = table_dir / "metadata" / "version-hint.text"
    assert hint_path not in new_files


def test_files_to_publish_adds_back_the_rewritten_hint(tmp_path):
    table_dir = tmp_path / "ns" / "tbl"
    pre_existing = _seed_table_dir(table_dir)
    _commit_a_new_snapshot(table_dir)

    new_files = sorted(
        p for p in table_dir.rglob("*")
        if p.is_file() and p.resolve() not in pre_existing and p.name != "_requests.log"
    )

    published = append_live.files_to_publish(new_files, table_dir)
    assert table_dir / "metadata" / "version-hint.text" in published


def test_a_real_append_file_set_ends_with_the_hint_after_the_metadata_json(tmp_path):
    """The file set append() hands to publish.upload_order, for a staging
    dir seeded the way append() itself seeds one, must upload data first,
    then both avro files, then the new metadata.json, then the hint last.
    """
    table_dir = tmp_path / "ns" / "tbl"
    pre_existing = _seed_table_dir(table_dir)
    _commit_a_new_snapshot(table_dir)

    new_files = sorted(
        p for p in table_dir.rglob("*")
        if p.is_file() and p.resolve() not in pre_existing and p.name != "_requests.log"
    )

    ordered = publish.upload_order(append_live.files_to_publish(new_files, table_dir), table_dir)
    rel = [str(p.relative_to(table_dir)) for p in ordered]

    assert rel == [
        "data/00000-1111-aaaa.parquet",
        "metadata/aaaa1111-m0.avro",
        "metadata/snap-55555.avro",
        "metadata/v4.metadata.json",
        "metadata/version-hint.text",
    ]


def test_append_refuses_a_published_root_the_metadata_does_not_claim(monkeypatch, tmp_path):
    """Pins Review Focus item 4: the guard in `append()` fires before any
    network write, which is what keeps a mid-migration run from writing to
    the wrong place. The stub makes no real network request.
    """
    published_root = layout.table_location("firms-detections-live")

    def fake_fetch(url, timeout=60):
        if url.endswith("version-hint.text"):
            return b"1"
        if url.endswith("v1.metadata.json"):
            return json.dumps(
                {"location": "https://example.invalid/wrong/root", "snapshots": []}
            ).encode()
        raise AssertionError(f"unexpected fetch: {url}")

    monkeypatch.setattr(append_live, "fetch", fake_fetch)

    cfg = {
        "name": "firms-detections-live",
        "iceberg_table": "firms_detections_live",
        "namespace": "testbed",
        "time_column": "acq_datetime",
        "source_collection": None,
    }

    with pytest.raises(SystemExit, match="refusing"):
        append_live.append(
            cfg, published_root=published_root, stage=tmp_path / "stage", upload=False
        )


def test_the_workflow_names_the_standalone_collection_path():
    text = (layout.REPO / ".github/workflows/append-live.yml").read_text()
    assert "standalone/firms-detections-live/collection.json" in text
    assert "versioned/" not in text and "/tables/" not in text


def test_the_workflow_commits_the_expectations_with_the_collection():
    text = (layout.REPO / ".github/workflows/append-live.yml").read_text()
    assert "scripts/expected.json" in text


def test_an_append_adds_one_expected_snapshot_and_keeps_the_earlier_ones(tmp_path, monkeypatch):
    path = tmp_path / "expected.json"
    monkeypatch.setattr(layout, "expected_path", lambda: path)
    layout.update_expected(
        "firms-detections-live",
        rows=281201,
        snapshots=[{"snapshot_id": "1", "rows": 281201}],
    )

    append_live.record_expected("firms-detections-live", snapshot_id="2", total_rows=953577)

    e = layout.read_expected()["tables"]["firms-detections-live"]
    assert e["rows"] == 953577
    assert e["snapshots"] == [
        {"snapshot_id": "1", "rows": 281201},
        {"snapshot_id": "2", "rows": 953577},
    ]


def test_record_expected_updates_the_same_snapshot_instead_of_duplicating_it(
    tmp_path, monkeypatch
):
    """A re-run of the job after a partial failure must not leave two
    entries for the same snapshot_id; it updates the last one in place.
    """
    path = tmp_path / "expected.json"
    monkeypatch.setattr(layout, "expected_path", lambda: path)
    layout.update_expected(
        "firms-detections-live",
        rows=281201,
        snapshots=[{"snapshot_id": "1", "rows": 281201}],
    )

    append_live.record_expected("firms-detections-live", snapshot_id="2", total_rows=953577)
    append_live.record_expected("firms-detections-live", snapshot_id=2, total_rows=953577)

    e = layout.read_expected()["tables"]["firms-detections-live"]
    assert e["snapshots"] == [
        {"snapshot_id": "1", "rows": 281201},
        {"snapshot_id": "2", "rows": 953577},
    ]


def _committed_live_collection() -> dict:
    """The real committed collection, which is what `update_collection` edits."""
    return json.loads((layout.REPO / layout.collection_path("firms-detections-live")).read_text())


def _manifest(**overrides) -> dict:
    facts = {
        "current_snapshot_id": "7777777777777777",
        "total_rows": 1_000_000,
        "snapshots": 5,
        "rows_appended": 42_000,
        "newest_row_time": "2026-12-10T04:05:00Z",
        "appended_at": "2026-12-10T05:00:00Z",
        "snapshot_updated": "2026-12-10T04:59:11Z",
        "metadata_file_meta": {"file:size": 12345, "file:checksum": "1220" + "ab" * 32},
    }
    return {**facts, **overrides}


def _update(tmp_path, monkeypatch, doc, facts) -> dict:
    """Run `update_collection` against a copy of `doc` under `tmp_path`."""
    monkeypatch.setattr(append_live, "REPO", tmp_path)
    path = tmp_path / layout.collection_path("firms-detections-live")
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    url = (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/"
        "firms-detections-live/table/metadata/v9.metadata.json"
    )
    assert append_live.update_collection("firms-detections-live", url, facts) == path
    return json.loads(path.read_text())


def test_an_append_states_the_new_snapshots_time_as_updated(tmp_path, monkeypatch):
    """PTL-PRO-003: the live collection must carry `updated`, and it must be
    the snapshot's own commit time, like the other 27 collections -- not the
    clock the job happened to run on.
    """
    facts = _manifest()
    out = _update(tmp_path, monkeypatch, _committed_live_collection(), facts)
    assert out["updated"] == facts["snapshot_updated"]
    assert out["updated"] != facts["appended_at"]


def test_an_append_that_could_not_time_the_snapshot_states_no_updated(tmp_path, monkeypatch):
    """The same treatment the asset's size gets three lines above: the
    previous snapshot's commit time describes the previous snapshot, so an
    unknown time leaves the field out rather than leaving it wrong.
    """
    doc = _committed_live_collection()
    doc["updated"] = "2026-12-09T00:08:42Z"
    out = _update(tmp_path, monkeypatch, doc, _manifest(snapshot_updated=None))
    assert "updated" not in out


def test_an_append_remeasures_the_metadata_asset_it_repoints(tmp_path, monkeypatch):
    doc = _committed_live_collection()
    doc["assets"]["iceberg"]["file:size"] = 999
    doc["assets"]["iceberg"]["file:checksum"] = "1220" + "cd" * 32
    out = _update(tmp_path, monkeypatch, doc, _manifest())
    asset = out["assets"]["iceberg"]
    assert asset["href"].endswith("/v9.metadata.json")
    assert asset["file:size"] == 12345
    assert asset["file:checksum"] == "1220" + "ab" * 32


def test_an_append_that_could_not_measure_the_file_states_no_size_at_all(tmp_path, monkeypatch):
    """A size left over from the previous snapshot describes the wrong file.
    With nothing measured, the fields go rather than go stale.
    """
    doc = _committed_live_collection()
    doc["assets"]["iceberg"]["file:size"] = 999
    doc["assets"]["iceberg"]["file:checksum"] = "1220" + "cd" * 32
    out = _update(tmp_path, monkeypatch, doc, _manifest(metadata_file_meta={}))
    assert "file:size" not in out["assets"]["iceberg"]
    assert "file:checksum" not in out["assets"]["iceberg"]


def test_an_append_leaves_the_rest_of_the_collection_as_the_generator_wrote_it(
    tmp_path, monkeypatch
):
    doc = _committed_live_collection()
    out = _update(tmp_path, monkeypatch, doc, _manifest())
    for field in ("stac_extensions", "providers", "license", "links", "table:columns", "title"):
        assert out[field] == doc[field], field


def test_the_collection_an_append_writes_still_satisfies_the_profiles_shape(tmp_path, monkeypatch):
    """The fields wave 1 added are still all there after an append: the
    profile URI, both document links, one host provider last, a text/html via,
    a licence that needs no link, and an `updated` that parses.
    """
    out = _update(tmp_path, monkeypatch, _committed_live_collection(), _manifest())
    assert "https://schemas.portolan-sdi.org/portolan/v0.3.0/schema.json" in out["stac_extensions"]
    by_rel = {link["rel"]: link for link in out["links"]}
    assert by_rel["describedby"]["type"] == "text/markdown"
    assert by_rel["agents"]["type"] == "text/markdown"
    assert by_rel["via"]["type"] == "text/html"
    assert by_rel["canonical"]["type"] == "application/json"
    hosts = [p for p in out["providers"] if "host" in p["roles"]]
    assert len(hosts) == 1 and out["providers"][-1] is hosts[0]
    assert out["license"] != "other" or "license" in by_rel
    datetime.strptime(out["updated"], "%Y-%m-%dT%H:%M:%SZ")


def test_the_live_line_still_says_what_the_append_did(tmp_path, monkeypatch):
    out = _update(tmp_path, monkeypatch, _committed_live_collection(), _manifest())
    live = [p for p in out["description"].split("\n\n") if p.startswith("**Live.**")]
    assert len(live) == 1
    assert "5 snapshots" in live[0] and "1,000,000 rows" in live[0]
    assert out["table:row_count"] == 1_000_000
    assert out["extent"]["temporal"]["interval"][0][1] == "2026-12-10T04:05:00Z"
