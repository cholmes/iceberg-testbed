import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

import layout
import publish
import static_catalog


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x")


def _ok() -> subprocess.CompletedProcess:
    return subprocess.CompletedProcess(args=[], returncode=0)


def _fixture_table_metadata(name: str) -> dict:
    """A hand-made metadata document carrying every key the verifier needs."""
    location = layout.table_location(name)
    return {
        "format-version": 3,
        "table-uuid": "11111111-1111-1111-1111-111111111111",
        "location": location,
        "last-updated-ms": 0,
        "schemas": [{"schema-id": 0, "type": "struct", "fields": []}],
        "current-schema-id": 0,
        "partition-specs": [{"spec-id": 0, "fields": []}],
        "default-spec-id": 0,
        "current-snapshot-id": 1,
        "snapshots": [{
            "snapshot-id": 1,
            "timestamp-ms": 0,
            "manifest-list": f"{location}/metadata/snap-1.avro",
            "summary": {"operation": "append"},
        }],
        "sort-orders": [{"order-id": 0, "fields": []}],
        "default-sort-order-id": 0,
    }


def _render_catalog_tree_fixture(repo: Path, group: str = "hydrography") -> dict[str, str]:
    """Render a real, verifiable catalog tree under `group`'s catalog build dir.

    A hand-made `metadata.json` per table is written under
    `repo/build/tables/<name>` first -- where `static_catalog.verify_tree`
    looks by default -- and the tree is rendered from those, so
    `upload_catalog_tree`'s verification step sees a tree that agrees with
    its tables. The real `tables.json` group/table/namespace names are used
    throughout, so the 15 hydrography tables and their order match
    production.

    `layout.REPO` must already be monkeypatched to `repo` (or a directory
    under it): `layout.catalog_build_dir` derives from it.
    """
    tables_dir = repo / "build" / "tables"
    for name in layout.tables_in_group(group):
        meta_dir = tables_dir / name / "metadata"
        meta_dir.mkdir(parents=True, exist_ok=True)
        (meta_dir / "v1.metadata.json").write_text(json.dumps(_fixture_table_metadata(name)))
    return static_catalog.render(group, tables_dir=tables_dir)


def _touch_stac_tree(repo: Path, groups: list[str]) -> None:
    """Touch a `collection.json` per real table and a `catalog.json` per
    group named in `groups`, plus the root `catalog.json` -- and, beside each
    of those, the README.md and AGENTS.md it links, plus the root's logo.

    A published level without its documents is refused (`document_gaps`), so a
    tree that stands in for the published one carries them.
    """
    for group in groups:
        for name in layout.tables_in_group(group):
            _touch(repo / layout.collection_path(name))
            for doc in layout.DOCUMENTS:
                _touch(repo / layout.collection_doc_path(name, doc))
        _touch(repo / f"{group}/catalog.json")
        for doc in layout.DOCUMENTS:
            _touch(repo / layout.group_doc_path(group, doc))
    _touch(repo / "catalog.json")
    for doc in layout.DOCUMENTS:
        _touch(repo / layout.root_doc_source(doc))
    _touch(repo / layout.logo_path())


def _touch_group_extras(repo: Path, group: str = "hydrography") -> None:
    """Touch the group's semantic model and every spatial table's tiles."""
    _touch(repo / layout.semantic_model_path(group))
    for name in layout.tables_in_group(group):
        if not layout.is_spatial(name):
            continue
        for kind in ("pmtiles", "style", "thumbnail"):
            _touch(repo / layout.tiles_path(name, kind))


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


def test_an_extensionless_key_is_published_as_json():
    assert publish.content_type(Path("v1/namespaces")) == "application/json"
    assert publish.content_type(Path("v1/namespaces/nhdplus_hr/tables")) == "application/json"
    assert publish.content_type(Path("x/version-hint.text")) == "text/plain"
    assert publish.content_type(Path("x/y.parquet")) == "application/octet-stream"


def test_the_new_content_types():
    assert publish.content_type(Path("a/nhdplus-hr.osi.yaml")) == "application/yaml"
    assert publish.content_type(Path("a/nhd-flowline.pmtiles")) == "application/vnd.pmtiles"
    assert publish.content_type(Path("a/nhd-flowline.thumb.jpg")) == "image/jpeg"
    assert publish.content_type(Path("a/styles/default.json")) == "application/json"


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

    monkeypatch.setattr(layout, "REPO", tmp_path)
    _render_catalog_tree_fixture(tmp_path)
    _touch_group_extras(tmp_path)
    _touch_stac_tree(tmp_path, groups=["hydrography"])

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(publish.subprocess, "run", fake_run)
    publish.upload_files([f], table_dir=tmp_path, prefix="s3://bucket/table")
    publish.upload_catalog_tree("hydrography")
    publish.upload_group_extras("hydrography")
    publish.upload_stac(group="hydrography")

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


# ---------------------------------------------------------------------- retry
def test_a_failed_upload_is_retried_and_then_succeeds(tmp_path, monkeypatch):
    f = tmp_path / "data" / "a.parquet"
    f.parent.mkdir(); f.write_bytes(b"x")
    calls, sleeps = [], []
    def run(argv, **kw):
        calls.append(argv)
        if len(calls) < 3:
            raise subprocess.CalledProcessError(1, argv)
        return _ok()
    monkeypatch.setattr(publish.subprocess, "run", run)
    monkeypatch.setattr(publish, "_sleep", sleeps.append)
    publish.upload_files([f], table_dir=tmp_path, prefix="s3://b/t")
    assert len(calls) == 3
    assert sleeps == [publish.UPLOAD_BACKOFF_SECONDS, publish.UPLOAD_BACKOFF_SECONDS * 2]


def test_an_upload_that_never_succeeds_raises_after_the_last_attempt(tmp_path, monkeypatch):
    first = tmp_path / "data" / "a.parquet"
    second = tmp_path / "data" / "b.parquet"
    first.parent.mkdir()
    first.write_bytes(b"x"); second.write_bytes(b"y")
    calls = []
    def run(argv, **kw):
        calls.append(argv)
        raise subprocess.CalledProcessError(1, argv)
    monkeypatch.setattr(publish.subprocess, "run", run)
    monkeypatch.setattr(publish, "_sleep", lambda s: None)
    with pytest.raises(subprocess.CalledProcessError):
        publish.upload_files([first, second], table_dir=tmp_path, prefix="s3://b/t")
    assert len(calls) == publish.UPLOAD_ATTEMPTS == 6
    assert all("b.parquet" not in " ".join(argv) for argv in calls)


def test_a_catalog_tree_upload_is_retried_too(tmp_path, monkeypatch):
    # the retry lives in _cp, not in upload_files
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _render_catalog_tree_fixture(tmp_path)

    calls, sleeps = [], []
    def run(argv, **kw):
        calls.append(argv)
        if len(calls) == 1:
            raise subprocess.CalledProcessError(1, argv)
        return _ok()
    monkeypatch.setattr(publish.subprocess, "run", run)
    monkeypatch.setattr(publish, "_sleep", sleeps.append)
    publish.upload_catalog_tree("hydrography")
    assert len(calls) == 20            # 19 objects, one of them attempted twice
    assert sleeps == [publish.UPLOAD_BACKOFF_SECONDS]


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
        lambda path=None: {
            "groups": {"standalone": {"title": "Standalone tables"}},
            "tables": [{"name": "t1", "group": "standalone"}],
        },
    )

    for rel in (
        "catalog.json",
        "logo.svg",
        f"{layout.ROOT_DOC_DIR}/README.md",
        f"{layout.ROOT_DOC_DIR}/AGENTS.md",
        "standalone/catalog.json",
        "standalone/README.md",
        "standalone/AGENTS.md",
        "standalone/t1/collection.json",
        "standalone/t1/README.md",
        "standalone/t1/AGENTS.md",
    ):
        _touch(tmp_path / rel)

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    keys = publish.upload_stac()
    assert [key for key in keys if key.endswith(".json")] == [
        "s3://bucket/root/standalone/t1/collection.json",
        "s3://bucket/root/standalone/catalog.json",
        "s3://bucket/root/catalog.json",
    ]
    json_calls = [c for c in calls if c[3].endswith(".json")]
    assert all("--content-type" in c and "application/json" in c for c in json_calls)


def test_upload_stac_sends_each_level_s_documents_before_the_document_that_links_them(
    tmp_path, monkeypatch
):
    """The profile requires README.md and AGENTS.md beside every catalog and
    collection, and the root links its logo: all three are published, and each
    arrives before the JSON document whose links name it.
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
        lambda path=None: {
            "groups": {"standalone": {"title": "Standalone tables"}},
            "tables": [{"name": "t1", "group": "standalone"}],
        },
    )
    for rel in (
        "catalog.json",
        "catalog-root/README.md",
        "catalog-root/AGENTS.md",
        "logo.svg",
        "standalone/catalog.json",
        "standalone/README.md",
        "standalone/AGENTS.md",
        "standalone/t1/collection.json",
        "standalone/t1/README.md",
        "standalone/t1/AGENTS.md",
    ):
        _touch(tmp_path / rel)
    monkeypatch.setattr(
        publish.subprocess,
        "run",
        lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, 0),
    )

    keys = [key.removeprefix("s3://bucket/root/") for key in publish.upload_stac()]
    assert keys == [
        "standalone/t1/README.md",
        "standalone/t1/AGENTS.md",
        "standalone/t1/collection.json",
        "standalone/README.md",
        "standalone/AGENTS.md",
        "standalone/catalog.json",
        "README.md",
        "AGENTS.md",
        "logo.svg",
        "catalog.json",
    ]


def test_the_repositorys_own_readme_is_not_published_as_the_catalogs(tmp_path, monkeypatch):
    """The root `catalog.json` sits at the repository root, so the `README.md`
    beside it is the repository's: how the tables were made. The catalog's own
    root pair is written under `layout.ROOT_DOC_DIR` and published at the
    bucket root from there; the repository's README is never read.
    """
    monkeypatch.setattr(layout, "REPO", tmp_path)
    monkeypatch.setattr(layout, "table_names", lambda cfg=None: [])
    monkeypatch.setattr(layout, "s3_root", lambda cfg=None: "s3://bucket/root")
    monkeypatch.setattr(
        layout,
        "config",
        lambda path=None: {"groups": {}, "tables": []},
    )
    _touch(tmp_path / "catalog.json")
    _touch(tmp_path / layout.logo_path())
    (tmp_path / "README.md").write_text("the repository's own README")
    (tmp_path / "AGENTS.md").write_text("instructions for working on the repository")
    (tmp_path / layout.ROOT_DOC_DIR).mkdir()
    (tmp_path / layout.ROOT_DOC_DIR / "README.md").write_text("the catalog's root README")
    (tmp_path / layout.ROOT_DOC_DIR / "AGENTS.md").write_text("the catalog's root agent guide")

    copied: list[tuple[str, str]] = []

    def record(cmd, **kwargs):
        if cmd[:3] == ["aws", "s3", "cp"]:
            copied.append((cmd[3], cmd[4]))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(publish.subprocess, "run", record)

    keys = publish.upload_stac()
    assert keys == [
        "s3://bucket/root/README.md",
        "s3://bucket/root/AGENTS.md",
        "s3://bucket/root/logo.svg",
        "s3://bucket/root/catalog.json",
    ]
    sources = {dest: src for src, dest in copied}
    assert sources["s3://bucket/root/README.md"] == str(
        tmp_path / layout.ROOT_DOC_DIR / "README.md"
    )
    assert sources["s3://bucket/root/AGENTS.md"] == str(
        tmp_path / layout.ROOT_DOC_DIR / "AGENTS.md"
    )


def test_upload_stac_refuses_when_a_document_a_published_level_links_is_missing(
    tmp_path, monkeypatch
):
    """Every catalog and collection links its README.md, its AGENTS.md and (at
    the root) the logo. Uploading the JSON without them publishes 63 links
    that 404 -- worse than not publishing at all -- so the two cannot be done
    one without the other: the missing files are named and nothing goes up.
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
        lambda path=None: {
            "groups": {"standalone": {"title": "Standalone tables"}},
            "tables": [{"name": "t1", "group": "standalone"}],
        },
    )
    _touch(tmp_path / "catalog.json")
    _touch(tmp_path / "standalone" / "catalog.json")
    _touch(tmp_path / "standalone" / "t1" / "collection.json")

    def fail_run(*a, **k):
        raise AssertionError("nothing may be uploaded while a linked document is missing")

    monkeypatch.setattr(publish.subprocess, "run", fail_run)

    with pytest.raises(SystemExit) as exc:
        publish.upload_stac()
    message = str(exc.value)
    for expected in (
        "standalone/t1/README.md",
        "standalone/t1/AGENTS.md",
        "standalone/README.md",
        f"{layout.ROOT_DOC_DIR}/README.md",
        "logo.svg",
    ):
        assert expected in message

    # a level that is not published does not ask for its documents
    for rel in ("standalone/t1/README.md", "standalone/t1/AGENTS.md"):
        _touch(tmp_path / rel)
    (tmp_path / "standalone" / "catalog.json").unlink()
    (tmp_path / "catalog.json").unlink()
    keys = publish.upload_stac(dry_run=True)
    assert keys == ["s3://bucket/root/standalone/t1/README.md",
                    "s3://bucket/root/standalone/t1/AGENTS.md",
                    "s3://bucket/root/standalone/t1/collection.json"]


# ---------------------------------------------------------------- catalog tree
def test_the_catalog_tree_uploads_config_last_and_load_table_first(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _render_catalog_tree_fixture(tmp_path)

    keys = publish.upload_catalog_tree("hydrography", dry_run=True)
    assert keys[0].endswith("/v1/namespaces/nhdplus_hr/tables/nhd_flowline")
    assert keys[-1].endswith("/v1/config")
    assert keys[-2].endswith("/v1/namespaces")


def test_every_catalog_object_is_uploaded_as_json(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _render_catalog_tree_fixture(tmp_path)

    calls = []
    monkeypatch.setattr(publish.subprocess, "run",
                        lambda argv, **kw: calls.append(argv) or _ok())
    publish.upload_catalog_tree("hydrography")
    assert len(calls) == 19
    for argv in calls:
        assert argv[:3] == ["aws", "s3", "cp"]
        assert argv[argv.index("--content-type") + 1] == "application/json"


def test_keys_json_is_never_uploaded(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _render_catalog_tree_fixture(tmp_path)

    keys = publish.upload_catalog_tree("hydrography", dry_run=True)
    assert len(keys) == 19
    assert not any(k.endswith("keys.json") for k in keys)


def test_uploading_a_catalog_tree_that_was_not_rendered_fails_by_name(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    with pytest.raises(SystemExit, match="--render hydrography"):
        publish.upload_catalog_tree("hydrography")


# ------------------------------------------- the tree is verified before upload
def test_a_stale_catalog_tree_is_refused_and_nothing_is_uploaded(tmp_path, monkeypatch):
    """Final review item 1: a body rendered before its table was rebuilt must
    not reach the bucket."""
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _render_catalog_tree_fixture(tmp_path)

    meta = tmp_path / "build" / "tables" / "nhd-fcode" / "metadata" / "v1.metadata.json"
    doc = json.loads(meta.read_text())
    doc["current-snapshot-id"] = 2
    doc["snapshots"].append({
        "snapshot-id": 2, "timestamp-ms": 1,
        "manifest-list": f"{doc['location']}/metadata/snap-2.avro",
        "summary": {"operation": "append"},
    })
    meta.write_text(json.dumps(doc))

    def fail_run(*a, **k):
        raise AssertionError("nothing may be uploaded from a tree that does not verify")

    monkeypatch.setattr(publish.subprocess, "run", fail_run)
    with pytest.raises(SystemExit, match="nhd-fcode"):
        publish.upload_catalog_tree("hydrography")


def test_a_dry_run_verifies_the_tree_too(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _render_catalog_tree_fixture(tmp_path)
    shutil.rmtree(tmp_path / "build" / "tables" / "nhd-flowline")

    with pytest.raises(SystemExit, match="nhd-flowline"):
        publish.upload_catalog_tree("hydrography", dry_run=True)


def test_a_keys_json_with_no_file_for_a_key_is_a_named_error_not_a_keyerror(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _render_catalog_tree_fixture(tmp_path)

    keys_path = layout.catalog_build_dir("hydrography") / static_catalog.KEYS_FILE
    key_map = json.loads(keys_path.read_text())
    del key_map["v1/namespaces/nhdplus_hr/tables/nhd_fcode"]
    keys_path.write_text(json.dumps(key_map))

    with pytest.raises(SystemExit, match="nhd_fcode"):
        publish.upload_catalog_tree("hydrography", dry_run=True)


def test_a_keys_json_naming_a_table_outside_the_group_is_a_named_error(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    key_map = _render_catalog_tree_fixture(tmp_path)

    build_dir = layout.catalog_build_dir("hydrography")
    retired = "v1/namespaces/nhdplus_hr/tables/retired_table"
    rel = f"_responses/{retired.replace('/', '__')}.json"
    (build_dir / rel).write_text("{}")
    key_map[retired] = rel
    (build_dir / static_catalog.KEYS_FILE).write_text(json.dumps(key_map))

    with pytest.raises(SystemExit, match="retired_table"):
        publish.upload_catalog_tree("hydrography", dry_run=True)


def test_a_verified_tree_still_uploads_every_object(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _render_catalog_tree_fixture(tmp_path)
    assert len(publish.upload_catalog_tree("hydrography", dry_run=True)) == 19


def test_an_extra_remote_catalog_object_is_a_difference(monkeypatch):
    with tempfile.TemporaryDirectory() as repo_dir:
        repo = Path(repo_dir)
        monkeypatch.setattr(layout, "REPO", repo)
        key_map = _render_catalog_tree_fixture(repo)

        def fake_run(cmd, **kwargs):
            prefix = cmd[cmd.index("--prefix") + 1]
            contents = [{"Key": f"{prefix}{key}", "Size": 2, "ETag": '"aa"'} for key in key_map]
            contents.append({
                "Key": f"{prefix}v1/namespaces/nhdplus_hr/tables/retired_table",
                "Size": 2,
                "ETag": '"bb"',
            })
            payload = {"Contents": contents}
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

        monkeypatch.setattr(publish.subprocess, "run", fake_run)

        assert any("retired_table" in line for line in publish.compare_catalog_tree("hydrography"))


def test_the_extras_skip_a_missing_tile_instead_of_failing(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    keys = publish.upload_group_extras("hydrography", dry_run=True)
    assert not any("nhd-flowline.pmtiles" in k for k in keys)    # nothing on disk in this fixture


# -------------------------------------------- extras skip published copies
class _HeadResponse:
    def __init__(self, headers: dict):
        self.headers = headers

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _GetResponse:
    def __init__(self, body: bytes):
        self._chunks = [body]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self, _size=None):
        if not self._chunks:
            return b""
        return self._chunks.pop(0)


def test_published_file_size_reads_content_length(monkeypatch):
    def fake_urlopen(request, timeout=None):
        assert request.get_method() == "HEAD"
        return _HeadResponse({"Content-Length": "1234"})

    monkeypatch.setattr(publish.urllib.request, "urlopen", fake_urlopen)
    assert publish.published_file_size("https://example/x") == 1234


def test_published_file_size_is_none_on_a_missing_header(monkeypatch):
    monkeypatch.setattr(
        publish.urllib.request, "urlopen", lambda request, timeout=None: _HeadResponse({})
    )
    assert publish.published_file_size("https://example/x") is None


def test_published_file_size_is_none_on_a_network_error(monkeypatch):
    def fail(request, timeout=None):
        raise OSError("name resolution failed")

    monkeypatch.setattr(publish.urllib.request, "urlopen", fail)
    assert publish.published_file_size("https://example/x") is None


def test_published_file_size_is_none_on_a_404(monkeypatch):
    def fail(request, timeout=None):
        raise publish.urllib.error.HTTPError("https://example/x", 404, "not found", {}, None)

    monkeypatch.setattr(publish.urllib.request, "urlopen", fail)
    assert publish.published_file_size("https://example/x") is None


def test_published_md5_hashes_the_response_body(monkeypatch):
    body = b"hello world"
    monkeypatch.setattr(
        publish.urllib.request, "urlopen", lambda url, timeout=None: _GetResponse(body)
    )
    assert publish.published_md5("https://example/x") == publish.hashlib.md5(body).hexdigest()


def test_published_md5_is_none_on_a_network_error(monkeypatch):
    def fail(url, timeout=None):
        raise OSError("boom")

    monkeypatch.setattr(publish.urllib.request, "urlopen", fail)
    assert publish.published_md5("https://example/x") is None


def test_extras_should_skip_a_large_file_on_size_alone(tmp_path, monkeypatch):
    big = tmp_path / "big.pmtiles"
    big.write_bytes(b"x" * (publish.EXTRAS_HASH_LIMIT + 1))

    monkeypatch.setattr(publish, "published_file_size", lambda url: big.stat().st_size)

    def fail(url):
        raise AssertionError("a file above EXTRAS_HASH_LIMIT must not be downloaded to hash")

    monkeypatch.setattr(publish, "published_md5", fail)

    skip, reason = publish._extras_should_skip(big, "https://example/big.pmtiles")
    assert skip
    assert "same size" in reason


def test_extras_should_skip_refuses_on_a_size_mismatch_without_hashing(tmp_path, monkeypatch):
    f = tmp_path / "small.json"
    f.write_bytes(b"x" * 10)

    monkeypatch.setattr(publish, "published_file_size", lambda url: 99)

    def fail(url):
        raise AssertionError("a size mismatch is conclusive; no need to hash")

    monkeypatch.setattr(publish, "published_md5", fail)

    skip, reason = publish._extras_should_skip(f, "https://example/small.json")
    assert not skip
    assert "size differs" in reason


def test_extras_should_skip_a_small_file_only_when_the_checksum_also_matches(tmp_path, monkeypatch):
    f = tmp_path / "style.json"
    f.write_bytes(b"same bytes")

    monkeypatch.setattr(publish, "published_file_size", lambda url: f.stat().st_size)
    monkeypatch.setattr(publish, "published_md5", lambda url: publish._md5(f))

    skip, reason = publish._extras_should_skip(f, "https://example/style.json")
    assert skip
    assert "checksum" in reason


def test_extras_does_not_skip_a_small_file_with_the_same_size_but_different_content(
    tmp_path, monkeypatch
):
    """A changed style or thumbnail that happens to land on the same byte
    count as the published copy must still upload: a size match alone is
    not enough evidence below EXTRAS_HASH_LIMIT.
    """
    f = tmp_path / "style.json"
    f.write_bytes(b"new content")

    monkeypatch.setattr(publish, "published_file_size", lambda url: f.stat().st_size)
    monkeypatch.setattr(publish, "published_md5", lambda url: publish.hashlib.md5(b"old content").hexdigest())

    skip, reason = publish._extras_should_skip(f, "https://example/style.json")
    assert not skip
    assert "checksum differs" in reason


def test_extras_does_not_skip_when_the_checksum_cannot_be_read(tmp_path, monkeypatch):
    f = tmp_path / "style.json"
    f.write_bytes(b"x" * 10)

    monkeypatch.setattr(publish, "published_file_size", lambda url: f.stat().st_size)
    monkeypatch.setattr(publish, "published_md5", lambda url: None)

    skip, reason = publish._extras_should_skip(f, "https://example/style.json")
    assert not skip


def test_extras_does_not_skip_when_no_published_copy_can_be_measured(tmp_path, monkeypatch):
    f = tmp_path / "style.json"
    f.write_bytes(b"x" * 10)

    monkeypatch.setattr(publish, "published_file_size", lambda url: None)

    skip, reason = publish._extras_should_skip(f, "https://example/style.json")
    assert not skip
    assert "no published copy" in reason


def test_upload_group_extras_skips_a_file_that_matches_published_and_uploads_the_rest(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _touch_group_extras(tmp_path)

    pmtiles_rel = layout.tiles_path("nhd-flowline", "pmtiles")
    style_rel = layout.tiles_path("nhd-flowline", "style")

    def fake_should_skip(local, url):
        if local == tmp_path / pmtiles_rel:
            return True, "same size (fixture)"
        return False, "fixture says upload"

    monkeypatch.setattr(publish, "_extras_should_skip", fake_should_skip)

    calls = []
    monkeypatch.setattr(
        publish.subprocess, "run", lambda cmd, **kw: calls.append(cmd) or _ok()
    )

    keys = publish.upload_group_extras("hydrography")

    assert not any(k.endswith(pmtiles_rel) for k in keys)
    assert any(k.endswith(style_rel) for k in keys)
    # the skipped PMTiles must never reach the AWS CLI
    assert not any(pmtiles_rel in str(c) for c in calls)


def test_upload_group_extras_prints_one_line_per_file(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _touch_group_extras(tmp_path)

    pmtiles_rel = layout.tiles_path("nhd-flowline", "pmtiles")

    def fake_should_skip(local, url):
        if local == tmp_path / pmtiles_rel:
            return True, "same size (fixture)"
        return False, "fixture says upload"

    monkeypatch.setattr(publish, "_extras_should_skip", fake_should_skip)

    publish.upload_group_extras("hydrography", dry_run=True)
    out = capsys.readouterr().out.splitlines()

    skip_lines = [line for line in out if line.startswith(f"skip {pmtiles_rel}")]
    assert len(skip_lines) == 1
    assert "same size (fixture)" in skip_lines[0]

    upload_lines = [line for line in out if "upload" in line and pmtiles_rel not in line]
    assert upload_lines  # every other extras file still prints an upload line
    assert all("fixture says upload" in line for line in upload_lines)


def test_a_failed_head_probe_does_not_block_an_upload(tmp_path, monkeypatch):
    """A HEAD that cannot be answered must upload, not skip -- the safe
    default when the published copy cannot be measured at all.
    """
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _touch_group_extras(tmp_path)

    monkeypatch.setattr(publish, "published_file_size", lambda url: None)

    calls = []
    monkeypatch.setattr(
        publish.subprocess, "run", lambda cmd, **kw: calls.append(cmd) or _ok()
    )

    keys = publish.upload_group_extras("hydrography")
    assert keys  # nothing was wrongly skipped
    assert calls


def test_listing_a_prefix_with_more_than_a_thousand_keys_reads_every_page(monkeypatch):
    page1 = {
        "Contents": [{"Key": f"p/k{i:04d}", "Size": 1, "ETag": '"aa"'} for i in range(1000)],
        "NextContinuationToken": "TOKEN",
    }
    page2 = {"Contents": [{"Key": f"p/k{1000 + i:04d}", "Size": 1, "ETag": '"bb"'} for i in range(7)]}

    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        payload = page2 if "--starting-token" in cmd else page1
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)

    assert len(publish.remote_objects("s3://b/p")) == 1007
    assert any("--starting-token" in c for c in calls)


def test_a_group_with_no_collections_on_disk_is_skipped(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _touch_stac_tree(tmp_path, groups=["standalone"])

    keys = publish.upload_stac(dry_run=True)
    assert not any("/hydrography/" in k for k in keys)


def test_upload_stac_covers_both_groups(monkeypatch):
    with tempfile.TemporaryDirectory() as repo_dir:
        repo = Path(repo_dir)
        monkeypatch.setattr(layout, "REPO", repo)
        _touch_stac_tree(repo, groups=list(layout.config()["groups"]))

        keys = publish.upload_stac(dry_run=True)
        assert any("/hydrography/nhd-flowline/collection.json" in k for k in keys)
        assert any("/standalone/ch-aerodromes/collection.json" in k for k in keys)
        assert keys[-1].endswith("/catalog.json")


def test_scoping_the_stac_upload_to_one_group_leaves_the_other_alone(monkeypatch):
    with tempfile.TemporaryDirectory() as repo_dir:
        repo = Path(repo_dir)
        monkeypatch.setattr(layout, "REPO", repo)
        _touch_stac_tree(repo, groups=["hydrography"])

        keys = publish.upload_stac(group="hydrography", dry_run=True)
        # 15 collections, the group catalog and the root, each preceded by its
        # own two documents, and the logo before the root that links it
        assert len(keys) == 17 * 3 + 1
        assert len([k for k in keys if k.endswith(".json")]) == 17
        assert not any("/standalone/" in k for k in keys)
        assert keys[2].endswith("/hydrography/nhd-flowline/collection.json")
        assert keys[-5].endswith("/hydrography/catalog.json")
        assert keys[-1].endswith("/catalog.json")


# ------------------------------------------------- the live collection's own
LIVE = "firms-detections-live"


@pytest.fixture(autouse=True)
def _never_reach_the_network(monkeypatch):
    """No test in this file fetches a real published document.

    `upload_stac` compares the live collection with the published one before
    it uploads anything; the tests that exercise that comparison say what the
    bucket holds themselves, and for every other test the bucket holds nothing.
    """
    monkeypatch.setattr(publish, "published_document", lambda rel: None)


def _live_tree(repo: Path, monkeypatch, *, local_updated: str | None = "2026-12-09T00:08:42Z"):
    monkeypatch.setattr(layout, "REPO", repo)
    _touch_stac_tree(repo, groups=["standalone"])
    doc = {"id": LIVE, "updated": local_updated} if local_updated else {"id": LIVE}
    (repo / layout.collection_path(LIVE)).write_text(json.dumps(doc))
    return repo / layout.collection_path(LIVE)


def test_publishing_refuses_to_roll_the_live_collection_back(tmp_path, monkeypatch):
    """The daily job publishes a newer live collection than any branch holds.
    Uploading a branch's copy over it would revert the metadata location, the
    snapshot id, the row count, `updated` and the asset's size and checksum --
    publishing a size that does not match the file the href names. Nothing is
    uploaded at all, because the check runs before the first upload.
    """
    _live_tree(tmp_path, monkeypatch)
    monkeypatch.setattr(
        publish, "published_document", lambda rel: {"updated": "2026-12-10T05:44:01Z"}
    )

    def fail_run(*a, **k):
        raise AssertionError("nothing may be uploaded once a rollback is possible")

    monkeypatch.setattr(publish.subprocess, "run", fail_run)

    with pytest.raises(SystemExit) as exc:
        publish.upload_stac()
    message = str(exc.value)
    assert layout.collection_path(LIVE) in message
    assert "2026-12-10T05:44:01Z" in message and "2026-12-09T00:08:42Z" in message


def test_a_dry_run_refuses_the_rollback_too(tmp_path, monkeypatch):
    _live_tree(tmp_path, monkeypatch)
    monkeypatch.setattr(
        publish, "published_document", lambda rel: {"updated": "2026-12-10T05:44:01Z"}
    )
    with pytest.raises(SystemExit):
        publish.upload_stac(dry_run=True)


def test_the_live_collection_is_published_when_it_is_the_newer_one(
    tmp_path, monkeypatch, capsys
):
    _live_tree(tmp_path, monkeypatch)
    monkeypatch.setattr(
        publish, "published_document", lambda rel: {"updated": "2026-12-08T05:44:01Z"}
    )
    keys = publish.upload_stac(dry_run=True)
    assert any(key.endswith(f"/{layout.collection_path(LIVE)}") for key in keys)
    # the comparison is on the record, so a dry run shows it was made
    out = capsys.readouterr().out
    assert f"live {layout.collection_path(LIVE)}: published copy updated 2026-12-08" in out


def test_a_live_collection_that_is_not_published_yet_is_published(tmp_path, monkeypatch):
    _live_tree(tmp_path, monkeypatch)
    keys = publish.upload_stac(dry_run=True)
    assert any(key.endswith(f"/{layout.collection_path(LIVE)}") for key in keys)


def test_a_published_live_collection_beats_a_local_one_that_states_no_time(
    tmp_path, monkeypatch
):
    """A local copy with no `updated` cannot be shown to be the newer one."""
    _live_tree(tmp_path, monkeypatch, local_updated=None)
    monkeypatch.setattr(
        publish, "published_document", lambda rel: {"updated": "2026-12-10T05:44:01Z"}
    )
    with pytest.raises(SystemExit):
        publish.upload_stac(dry_run=True)


def test_a_published_copy_with_more_rows_is_ahead_however_it_is_dated(tmp_path, monkeypatch):
    """The live table is append-only, so it never loses rows. This is the
    check that still catches a rollback against a copy published before
    `updated` was a field at all.
    """
    path = _live_tree(tmp_path, monkeypatch)
    path.write_text(json.dumps({"id": LIVE, "updated": "2026-12-09T00:08:42Z",
                                "table:row_count": 1_000}))
    monkeypatch.setattr(publish, "published_document", lambda rel: {"table:row_count": 1_200})
    with pytest.raises(SystemExit) as exc:
        publish.upload_stac(dry_run=True)
    assert "1,200 rows are published" in str(exc.value)


def test_a_comparison_that_cannot_be_made_refuses_the_upload(tmp_path, monkeypatch):
    """Inconclusive is not a pass: a publisher who cannot see what is already
    published cannot know whether this upload rolls it back. A dry run, which
    uploads nothing, says so and goes on listing.
    """
    _live_tree(tmp_path, monkeypatch)

    def refuse(rel):
        raise OSError("name resolution failed")

    monkeypatch.setattr(publish, "published_document", refuse)
    monkeypatch.setattr(publish.subprocess, "run", lambda *a, **k: _ok())
    with pytest.raises(SystemExit) as exc:
        publish.upload_stac()
    assert "name resolution failed" in str(exc.value)
    assert any(
        key.endswith(f"/{layout.collection_path(LIVE)}")
        for key in publish.upload_stac(dry_run=True)
    )


def test_a_group_without_the_live_table_is_not_compared(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _touch_stac_tree(tmp_path, groups=["hydrography"])

    def refuse(rel):
        raise AssertionError("no live table in this group; nothing to compare")

    monkeypatch.setattr(publish, "published_document", refuse)
    assert publish.upload_stac(group="hydrography", dry_run=True)


def test_the_compared_document_is_read_from_the_url_layout_composes(monkeypatch):
    seen = {}

    class _Response:
        def read(self):
            return b'{"updated": "2026-12-10T05:44:01Z"}'

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def fake_urlopen(url, timeout=None):
        seen["url"] = url
        seen["timeout"] = timeout
        return _Response()

    monkeypatch.undo()  # this test wants the real published_document
    monkeypatch.setattr(publish.urllib.request, "urlopen", fake_urlopen)
    rel = layout.collection_path(LIVE)
    assert publish.published_document(rel)["updated"] == "2026-12-10T05:44:01Z"
    assert seen["url"] == layout.published_json_url(rel)
    assert seen["timeout"]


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


# ------------------------------------------------------- the standalone group
# Thirteen collections, six of which now have tiles, a style and a thumbnail
# of their own, and no semantic model: the group is published from upstream
# tables this repository converts, and the model is a hydrography artifact.


def test_a_group_with_no_semantic_model_uploads_only_its_own_visuals(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    # Every standalone collection's three files on disk, including the ones
    # that borrow their visuals and must not be published.
    for name in layout.tables_in_group("standalone"):
        if not layout.is_spatial(name):
            continue
        for kind in ("pmtiles", "style", "thumbnail"):
            _touch(tmp_path / layout.tiles_path(name, kind))

    monkeypatch.setattr(publish, "_extras_should_skip", lambda local, url: (False, "fixture"))
    monkeypatch.setattr(publish.subprocess, "run", lambda cmd, **kw: _ok())

    keys = publish.upload_group_extras("standalone", dry_run=True)

    own = layout.own_visual_names("standalone")
    assert len(own) == 6
    assert len(keys) == 3 * len(own)
    for name in own:
        assert sum(1 for k in keys if f"/{name}" in k or k.endswith(f"{name}.pmtiles")) >= 1
    for name in layout.tables_in_group("standalone"):
        if name in own:
            continue
        assert not any(f"standalone/{name}/" in k for k in keys), name
    # The semantic model is a hydrography artifact. Asking for this group's
    # is itself an error, which is why the upload has to ask the config
    # first rather than compose the path and look.
    assert not any(k.endswith(".yaml") for k in keys)
    with pytest.raises(SystemExit, match="no semantic model"):
        layout.semantic_model_path("standalone")


def test_the_hydrography_group_still_publishes_its_semantic_model(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "REPO", tmp_path)
    _touch_group_extras(tmp_path)
    monkeypatch.setattr(publish, "_extras_should_skip", lambda local, url: (False, "fixture"))
    monkeypatch.setattr(publish.subprocess, "run", lambda cmd, **kw: _ok())

    keys = publish.upload_group_extras("hydrography", dry_run=True)
    assert any(k.endswith(layout.semantic_model_path("hydrography")) for k in keys)
