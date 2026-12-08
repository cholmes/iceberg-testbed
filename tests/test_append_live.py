from pathlib import Path

import append_live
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
