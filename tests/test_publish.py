import json
import subprocess
from pathlib import Path

import pytest

import layout
import publish


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x")


# --------------------------------------------------------------------- order
def test_version_hint_is_uploaded_last_and_data_first(tmp_path):
    paths = [
        tmp_path / "metadata" / "version-hint.text",
        tmp_path / "metadata" / "v2.metadata.json",
        tmp_path / "data" / "b.puffin",
        tmp_path / "metadata" / "snap-1.avro",
        tmp_path / "data" / "a.parquet",
    ]
    for p in paths:
        _touch(p)

    ordered = publish.upload_order(paths, tmp_path)
    rel = [str(p.relative_to(tmp_path)) for p in ordered]
    assert rel == [
        "data/a.parquet",
        "data/b.puffin",
        "metadata/snap-1.avro",
        "metadata/v2.metadata.json",
        "metadata/version-hint.text",
    ]


def test_a_uuid_named_metadata_json_still_sorts_before_the_hint(tmp_path):
    hint = tmp_path / "metadata" / "version-hint.text"
    meta = tmp_path / "metadata" / "70be7d33-0f5b-4e9a-9c1a-a1b2c3d4e5f6.metadata.json"
    _touch(hint)
    _touch(meta)

    assert publish.upload_order([hint, meta], tmp_path) == [meta, hint]


def test_a_realistic_append_file_set_orders_data_then_both_avro_files_then_metadata_then_hint(
    tmp_path,
):
    data_file = tmp_path / "data" / "00000-1234-abcd.parquet"
    manifest = tmp_path / "metadata" / "abcd1234-m0.avro"
    manifest_list = tmp_path / "metadata" / "snap-98765.avro"
    metadata_json = tmp_path / "metadata" / "v4.metadata.json"
    hint = tmp_path / "metadata" / "version-hint.text"
    paths = [manifest_list, hint, data_file, metadata_json, manifest]
    for p in paths:
        _touch(p)

    ordered = publish.upload_order(paths, tmp_path)
    rel = [str(p.relative_to(tmp_path)) for p in ordered]
    assert rel == [
        "data/00000-1234-abcd.parquet",
        "metadata/abcd1234-m0.avro",
        "metadata/snap-98765.avro",
        "metadata/v4.metadata.json",
        "metadata/version-hint.text",
    ]


def test_an_unrecognized_file_sorts_with_the_data_tier_not_after_the_hint(tmp_path):
    hint = tmp_path / "metadata" / "version-hint.text"
    surprise = tmp_path / "metadata" / "stats.puffin"
    _touch(hint)
    _touch(surprise)

    assert publish.upload_order([hint, surprise], tmp_path) == [surprise, hint]


# ---------------------------------------------------------------- content type
def test_content_types_match_the_spec():
    assert publish.content_type(Path("a/version-hint.text")) == "text/plain"
    assert publish.content_type(Path("a/collection.json")) == "application/json"
    for suffix in (".avro", ".parquet", ".puffin"):
        assert publish.content_type(Path("a/x" + suffix)) == "application/octet-stream"
    assert publish.content_type(Path("a/x.unknown")) == "application/octet-stream"


# -------------------------------------------------------------------- uploads
def test_upload_files_sets_a_content_type_on_every_object(tmp_path, monkeypatch):
    files = [
        tmp_path / "data" / "a.parquet",
        tmp_path / "metadata" / "snap-1.avro",
        tmp_path / "metadata" / "v1.metadata.json",
        tmp_path / "metadata" / "version-hint.text",
    ]
    for p in files:
        _touch(p)

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    keys = publish.upload_files(files, table_dir=tmp_path, prefix="s3://bucket/table")

    assert len(calls) == 4
    assert all("--content-type" in c for c in calls)

    ordered = publish.upload_order(files, tmp_path)
    expected_keys = [f"s3://bucket/table/{p.relative_to(tmp_path).as_posix()}" for p in ordered]
    assert keys == expected_keys


def test_upload_never_issues_a_delete(tmp_path, monkeypatch):
    f = tmp_path / "data" / "a.parquet"
    _touch(f)

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(publish.subprocess, "run", fake_run)
    publish.upload_files([f], table_dir=tmp_path, prefix="s3://bucket/table")

    for cmd in calls:
        assert "rm" not in cmd
        assert "--delete" not in cmd


def test_dry_run_never_calls_subprocess(tmp_path, monkeypatch):
    f = tmp_path / "data" / "a.parquet"
    _touch(f)

    def fail_run(*a, **k):
        raise AssertionError("subprocess.run must not be called during a dry run")

    monkeypatch.setattr(publish.subprocess, "run", fail_run)

    keys = publish.upload_files(
        [f], table_dir=tmp_path, prefix="s3://bucket/table", dry_run=True
    )
    assert keys == ["s3://bucket/table/data/a.parquet"]


def test_upload_table_uploads_every_file_under_build_dir(tmp_path, monkeypatch):
    _touch(tmp_path / "data" / "a.parquet")
    _touch(tmp_path / "metadata" / "version-hint.text")

    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://bucket/table")

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    keys = publish.upload_table("some-table")
    assert keys == [
        "s3://bucket/table/data/a.parquet",
        "s3://bucket/table/metadata/version-hint.text",
    ]
    assert len(calls) == 2


# ---------------------------------------------------------- table_files (B2)
def test_table_files_excludes_a_stray_dotfile_inside_metadata_and_a_stray_table_root_file(
    tmp_path,
):
    _touch(tmp_path / "data" / "a.parquet")
    _touch(tmp_path / "metadata" / "version-hint.text")
    _touch(tmp_path / "metadata" / ".DS_Store")
    _touch(tmp_path / "stray.txt")

    files = publish.table_files(tmp_path)
    rel = sorted(p.relative_to(tmp_path).as_posix() for p in files)
    assert rel == ["data/a.parquet", "metadata/version-hint.text"]


def test_upload_table_does_not_upload_a_stray_dotfile_or_a_table_root_file(tmp_path, monkeypatch):
    _touch(tmp_path / "data" / "a.parquet")
    _touch(tmp_path / "metadata" / ".DS_Store")
    _touch(tmp_path / "stray.txt")

    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://bucket/table")

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    keys = publish.upload_table("some-table")
    assert keys == ["s3://bucket/table/data/a.parquet"]


def test_compare_does_not_report_a_stray_local_file_as_missing_remotely(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://b/p")
    _touch(tmp_path / "data" / "a.parquet")
    (tmp_path / "data" / "a.parquet").write_bytes(b"x" * 10)
    _touch(tmp_path / "metadata" / ".DS_Store")
    _touch(tmp_path / "stray.txt")

    def fake_run(cmd, **kwargs):
        payload = {"Contents": [{"Key": "p/data/a.parquet", "Size": 10, "ETag": '"abc-2"'}]}
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    assert publish.compare_table("some-table") == []


# ------------------------------------------------------------------- legacy
def test_legacy_without_compare_is_rejected(monkeypatch, capsys):
    """B7: `--legacy` only means anything alongside `--compare`; without it,
    it must be refused rather than silently accepted and ignored.
    """
    monkeypatch.setattr(layout, "table_names", lambda cfg=None: [])

    with pytest.raises(SystemExit):
        publish.main(["--all", "--legacy"])
    assert "--legacy" in capsys.readouterr().err


def test_upload_stac_uploads_collections_first_then_group_catalogs_then_the_root_last(
    tmp_path, monkeypatch
):
    """A4/B1: the root `catalog.json` must never be uploaded before the group
    catalog it points at, and the group catalog must never be uploaded before
    the collections it links to. The group catalogs come from
    `layout.config()["groups"]`, not a literal path.
    """
    monkeypatch.setattr(layout, "REPO", tmp_path)
    monkeypatch.setattr(layout, "table_names", lambda cfg=None: ["t1"])
    monkeypatch.setattr(
        layout, "collection_path", lambda name, cfg=None: f"standalone/{name}/collection.json"
    )
    monkeypatch.setattr(layout, "s3_root", lambda cfg=None: "s3://bucket/root")
    monkeypatch.setattr(
        layout,
        "config",
        lambda path=None: {"groups": {"standalone": {"title": "Standalone tables"}}},
    )

    _touch(tmp_path / "catalog.json")
    _touch(tmp_path / "standalone" / "catalog.json")
    _touch(tmp_path / "standalone" / "t1" / "collection.json")

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    keys = publish.upload_stac()
    assert keys == [
        "s3://bucket/root/standalone/t1/collection.json",
        "s3://bucket/root/standalone/catalog.json",
        "s3://bucket/root/catalog.json",
    ]
    assert all("--content-type" in c and "application/json" in c for c in calls)


# -------------------------------------------------------------------- compare
def test_a_multipart_etag_is_not_treated_as_a_checksum(monkeypatch):
    def fake_run(cmd, **kwargs):
        assert cmd[:3] == ["aws", "s3api", "list-objects-v2"]
        payload = {
            "Contents": [
                {
                    "Key": "p/data/big.parquet",
                    "Size": 100,
                    "ETag": '"56edf983bdecabfdcf2bb0a45bec5fdd-8"',
                }
            ]
        }
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    objects = publish.remote_objects("s3://b/p")
    assert objects["data/big.parquet"] == (100, None)


def test_compare_passes_on_a_multipart_object_whose_size_matches(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://b/p")
    _touch(tmp_path / "data" / "big.parquet")
    (tmp_path / "data" / "big.parquet").write_bytes(b"x" * 100)

    def fake_run(cmd, **kwargs):
        payload = {
            "Contents": [
                {
                    "Key": "p/data/big.parquet",
                    "Size": 100,
                    "ETag": '"deadbeefdeadbeefdeadbeefdeadbeef-3"',
                }
            ]
        }
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    assert publish.compare_table("big-table") == []


def test_compare_reports_a_size_difference_naming_the_key(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://b/p")
    _touch(tmp_path / "data" / "big.parquet")
    (tmp_path / "data" / "big.parquet").write_bytes(b"x" * 100)

    def fake_run(cmd, **kwargs):
        payload = {
            "Contents": [
                {
                    "Key": "p/data/big.parquet",
                    "Size": 99,
                    "ETag": '"deadbeefdeadbeefdeadbeefdeadbeef"',
                }
            ]
        }
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    diffs = publish.compare_table("big-table")
    assert len(diffs) == 1
    assert "data/big.parquet" in diffs[0]


def test_compare_reports_an_md5_difference_when_size_matches_but_content_differs(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://b/p")
    content = b"local content"
    _touch(tmp_path / "data" / "a.parquet")
    (tmp_path / "data" / "a.parquet").write_bytes(content)

    def fake_run(cmd, **kwargs):
        payload = {
            "Contents": [
                {
                    "Key": "p/data/a.parquet",
                    "Size": len(content),
                    # no "-<part-count>" suffix: a single-part object, so the
                    # ETag is a real MD5 -- and here it does not match.
                    "ETag": '"deadbeefdeadbeefdeadbeefdeadbeef"',
                }
            ]
        }
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    diffs = publish.compare_table("some-table")
    assert len(diffs) == 1
    assert "data/a.parquet" in diffs[0]
    assert "md5 differs" in diffs[0]


def test_compare_reports_a_missing_remote_object(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://b/p")
    _touch(tmp_path / "data" / "only-local.parquet")

    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({}), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    diffs = publish.compare_table("some-table")
    assert len(diffs) == 1
    assert "data/only-local.parquet" in diffs[0]
    assert "missing" in diffs[0]


def test_compare_reports_a_failure_when_the_local_table_directory_is_empty_or_missing(
    tmp_path, monkeypatch
):
    """A3: `Path.rglob` on a nonexistent (or empty) directory yields nothing,
    so `local` would be `{}`, the diff loop would never run, and `compare_table`
    would come back `[]` -- reported as a false "matches".
    """
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path / "does-not-exist")
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://b/p")

    def fake_run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps({}), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    diffs = publish.compare_table("some-table")
    assert len(diffs) == 1
    assert "no local files" in diffs[0]


def test_compare_prints_a_grand_total_of_files_compared_across_several_tables(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path / name)
    monkeypatch.setattr(layout, "table_prefix", lambda name: f"s3://b/{name}")
    monkeypatch.setattr(layout, "table_names", lambda cfg=None: ["t1", "t2"])
    for name in ("t1", "t2"):
        _touch(tmp_path / name / "data" / "a.parquet")
        (tmp_path / name / "data" / "a.parquet").write_bytes(b"x" * 10)

    def fake_run(cmd, **kwargs):
        prefix = cmd[cmd.index("--prefix") + 1]
        payload = {"Contents": [{"Key": f"{prefix}data/a.parquet", "Size": 10, "ETag": '"abc-2"'}]}
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    rc = publish.main(["--all", "--compare"])
    out = capsys.readouterr().out

    assert rc == 0
    assert "2 files compared across 2 table" in out


def test_compare_uses_the_legacy_prefix_when_asked(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://b/new-prefix")
    monkeypatch.setattr(layout, "legacy_table_prefix", lambda name: "s3://b/old-prefix")
    _touch(tmp_path / "data" / "a.parquet")
    (tmp_path / "data" / "a.parquet").write_bytes(b"x" * 10)

    seen_prefixes = []

    def fake_run(cmd, **kwargs):
        seen_prefixes.append(cmd[cmd.index("--prefix") + 1])
        payload = {"Contents": [{"Key": f"{seen_prefixes[-1]}data/a.parquet", "Size": 10,
                                  "ETag": '"abc-2"'}]}
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    assert publish.compare_table("some-table", legacy=True) == []
    assert seen_prefixes == ["old-prefix/"]


def test_the_list_prefix_has_a_trailing_slash_so_a_sibling_table_is_not_mixed_in(monkeypatch):
    """`table` must not also list keys under `table-old/` or `tableau/`.

    list-objects-v2's own `--prefix` match is a plain string match, done
    server-side: AWS only ever returns a key that starts with the exact
    string it was given. The fake here stands in for that filtering, over a
    candidate pool that includes a sibling table whose name merely starts
    with the same string, so this only passes if the code sends a
    slash-terminated prefix -- the same bug the old `"table"` (no slash)
    prefix would have let through.
    """
    candidates = [
        {"Key": "table/data/a.parquet", "Size": 10, "ETag": '"abc"'},
        {"Key": "table-old/data/sibling.parquet", "Size": 5, "ETag": '"def"'},
    ]

    def fake_run(cmd, **kwargs):
        prefix = cmd[cmd.index("--prefix") + 1]
        matched = [c for c in candidates if c["Key"].startswith(prefix)]
        payload = {"Contents": matched}
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    objects = publish.remote_objects("s3://bucket/table")
    assert objects == {"data/a.parquet": (10, "abc")}


# ------------------------------------------------------------------------ cli
def test_main_exits_1_when_compare_finds_a_difference(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://b/p")
    _touch(tmp_path / "data" / "big.parquet")
    (tmp_path / "data" / "big.parquet").write_bytes(b"x" * 100)

    def fake_run(cmd, **kwargs):
        payload = {"Contents": [{"Key": "p/data/big.parquet", "Size": 99, "ETag": '"abc"'}]}
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    rc = publish.main(["--table", "t", "--compare"])
    assert rc == 1


def test_main_exits_0_when_compare_finds_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    monkeypatch.setattr(layout, "table_prefix", lambda name: "s3://b/p")
    _touch(tmp_path / "data" / "big.parquet")
    (tmp_path / "data" / "big.parquet").write_bytes(b"x" * 100)

    def fake_run(cmd, **kwargs):
        payload = {"Contents": [{"Key": "p/data/big.parquet", "Size": 100, "ETag": '"abc-2"'}]}
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    rc = publish.main(["--table", "t", "--compare"])
    assert rc == 0
