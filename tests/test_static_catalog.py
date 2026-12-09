"""Tests for the static Iceberg REST catalog tree renderer and verifier.

No real table and no DuckDB is needed for most of these: a tiny fixture tree
is built from hand-written metadata documents. Only
``test_duckdb_attaches_to_a_locally_served_rendered_tree`` needs a real,
built table, and it skips cleanly until one exists.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

import layout
import range_server
import relocate
import static_catalog


REQUIRED_METADATA_KEYS = static_catalog.REQUIRED_METADATA_KEYS


def _fixture_metadata(name: str, location: str) -> dict:
    """A hand-made metadata document carrying every required key."""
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
        "snapshots": [
            {
                "snapshot-id": 1,
                "timestamp-ms": 0,
                "manifest-list": f"{location}/metadata/snap-1.avro",
                "summary": {"operation": "append"},
            }
        ],
        "sort-orders": [{"order-id": 0, "fields": []}],
        "default-sort-order-id": 0,
    }


def fixture_tables(tmp_path, *, location=None, root=None):
    """Write one hand-made ``<name>/metadata/v1.metadata.json`` per hydrography
    table under ``tmp_path / "tables"`` and return that directory.

    ``location`` pins the same location on every table (for the relocation
    guard); ``root`` gives each table its own location under that root, as a
    local rehearsal's tables have.
    """
    tables_dir = tmp_path / "tables"
    for name in layout.tables_in_group("hydrography"):
        meta_dir = tables_dir / name / "metadata"
        meta_dir.mkdir(parents=True)
        doc = _fixture_metadata(name, location or layout.table_location(name, root=root))
        (meta_dir / "v1.metadata.json").write_text(json.dumps(doc))
    return tables_dir


def tree(tmp_path):
    """Where ``render_fixture`` renders: a subdirectory, not ``tmp_path`` itself.

    ``render`` removes and recreates its ``dest``, so the fixture tables
    cannot sit under it -- and the verifier now reads them.
    """
    return tmp_path / "tree"


def render_fixture(tmp_path, *, tables=None, root=None):
    return static_catalog.render(
        "hydrography",
        dest=tree(tmp_path),
        root=root,
        tables_dir=fixture_tables(tmp_path, root=root),
        tables=tables or layout.tables_in_group("hydrography"),
    )


def verify_fixture(tmp_path, **kwargs):
    """``verify_tree`` against the fixture tree AND the fixture tables.

    Never the real ``build/tables``: these bodies describe hand-made
    metadata, and since the verifier compares each body with the table it
    describes, it has to be pointed at the same fixtures ``render_fixture``
    read.
    """
    return static_catalog.verify_tree(
        "hydrography", dest=tree(tmp_path), tables_dir=tmp_path / "tables", **kwargs
    )


def test_keys_render_and_verify_all_refuse_a_group_with_no_rest_catalog(tmp_path):
    # Important finding 1: "standalone" has no iceberg_rest flag; none of the
    # three should silently act on it.
    with pytest.raises(SystemExit, match="standalone"):
        static_catalog.keys("standalone")
    with pytest.raises(SystemExit, match="standalone"):
        static_catalog.render("standalone", dest=tmp_path)
    with pytest.raises(SystemExit, match="standalone"):
        static_catalog.verify_tree("standalone", dest=tmp_path)


def test_table_keys_refuses_a_group_whose_tables_disagree_on_namespace(monkeypatch):
    # Minor finding 2: the namespace must come from the same table_id split
    # for every table, not just the first one.
    real_table_id = layout.table_id

    def fake_table_id(name, cfg=None):
        if name == "nhd-fcode":
            return f"other_ns.{name.replace('-', '_')}"
        return real_table_id(name, cfg)

    monkeypatch.setattr(layout, "table_id", fake_table_id)
    with pytest.raises(SystemExit, match="hydrography"):
        static_catalog.keys("hydrography")


def test_verify_tree_does_not_crash_on_a_group_with_no_tables(tmp_path, monkeypatch):
    # Minor finding 3: keys() already guards an empty table list; verify_tree
    # must do the same instead of indexing tables[0].
    monkeypatch.setattr(layout, "tables_in_group", lambda group, cfg=None: [])
    assert verify_fixture(tmp_path) == []


def test_the_config_response_carries_the_two_mandatory_objects_and_no_prefix():
    body = static_catalog.config_response()
    assert body["defaults"] == {} and body["overrides"] == {}
    assert body["endpoints"] == static_catalog.ENDPOINTS
    assert len(static_catalog.ENDPOINTS) == 4


def test_verify_reports_a_config_body_that_sets_a_prefix(tmp_path):
    keys = render_fixture(tmp_path)
    path = tree(tmp_path) / keys["v1/config"]
    body = json.loads(path.read_text())
    body["overrides"]["prefix"] = "sdi"
    path.write_text(json.dumps(body))
    assert any("prefix" in p for p in verify_fixture(tmp_path))


def test_verify_reports_a_load_table_body_missing_a_required_metadata_key(tmp_path):
    keys = render_fixture(tmp_path)
    path = tree(tmp_path) / keys["v1/namespaces/nhdplus_hr/tables/nhd_fcode"]
    body = json.loads(path.read_text())
    del body["metadata"]["current-snapshot-id"]
    path.write_text(json.dumps(body))
    problems = verify_fixture(tmp_path)
    assert any("current-snapshot-id" in p for p in problems)


def test_the_namespace_listing_nests_the_namespace_in_a_list():
    assert static_catalog.list_namespaces_response("nhdplus_hr") == {"namespaces": [["nhdplus_hr"]]}
    assert static_catalog.get_namespace_response("nhdplus_hr") == {
        "namespace": ["nhdplus_hr"], "properties": {}}


def test_the_table_listing_is_identifier_objects_with_underscored_names():
    assert static_catalog.list_tables_response("nhdplus_hr", ["nhd_flowline", "nhd_fcode"]) == {
        "identifiers": [{"namespace": ["nhdplus_hr"], "name": "nhd_flowline"},
                        {"namespace": ["nhdplus_hr"], "name": "nhd_fcode"}]}


def test_the_load_table_response_carries_the_metadata_inline():
    doc = {"format-version": 3, "location": "https://x/t/table"}
    body = static_catalog.load_table_response("https://x/t/table/metadata/v1.metadata.json", doc)
    assert body["metadata-location"].endswith("/metadata/v1.metadata.json")
    assert body["metadata"] is doc
    assert body["config"] == {}


def test_every_key_is_extensionless():
    for key in static_catalog.keys("hydrography"):
        assert "." not in key.rsplit("/", 1)[-1], key


def test_the_keys_are_the_five_shapes_and_one_per_table():
    ks = static_catalog.keys("hydrography")
    assert ks[:4] == ["v1/config", "v1/namespaces", "v1/namespaces/nhdplus_hr",
                      "v1/namespaces/nhdplus_hr/tables"]
    assert "v1/namespaces/nhdplus_hr/tables/nhd_flowline" in ks
    assert len(ks) == 4 + 15


def test_three_keys_are_both_an_object_and_a_prefix(tmp_path):
    # Review Focus 2: rendering must keep both members of each pair
    keys = render_fixture(tmp_path)
    both = [k for k in keys if any(o != k and o.startswith(k + "/") for o in keys)]
    assert set(both) == {"v1/namespaces", "v1/namespaces/nhdplus_hr",
                         "v1/namespaces/nhdplus_hr/tables"}
    for k in both:
        assert (tree(tmp_path) / keys[k]).is_file()


def test_rendering_refuses_a_table_relocated_somewhere_else(tmp_path):
    # Review Focus 1: a fixture whose metadata["location"] is http://127.0.0.1:9/...
    tables = fixture_tables(tmp_path, location="http://127.0.0.1:9/hydrography/nhd-fcode/table")
    with pytest.raises(SystemExit, match="nhd_fcode"):
        static_catalog.render("hydrography", dest=tmp_path / "cat",
                              tables_dir=tables, tables=["nhd-fcode"])


def test_verify_reports_a_localhost_url_left_in_a_rendered_body(tmp_path):
    keys = render_fixture(tmp_path)
    body = json.loads((tree(tmp_path) / keys["v1/namespaces/nhdplus_hr/tables/nhd_fcode"]).read_text())
    body["metadata-location"] = "http://127.0.0.1:8123/hydrography/nhd-fcode/table/metadata/v1.json"
    (tree(tmp_path) / keys["v1/namespaces/nhdplus_hr/tables/nhd_fcode"]).write_text(json.dumps(body))
    problems = verify_fixture(tmp_path)
    assert any("127.0.0.1" in p for p in problems)


def test_verify_reports_a_file_url_left_in_a_rendered_body(tmp_path):
    # Minor finding 6: the real case on this branch today is four local
    # tables recording file:///.../build/warehouse-hydro/... locations.
    keys = render_fixture(tmp_path)
    key = "v1/namespaces/nhdplus_hr/tables/nhd_fcode"
    path = tree(tmp_path) / keys[key]
    body = json.loads(path.read_text())
    body["metadata"]["location"] = "file:///Users/x/build/warehouse-hydro/nhd-fcode/table"
    path.write_text(json.dumps(body))
    problems = verify_fixture(tmp_path)
    assert any("file://" in p for p in problems)


def test_verify_reports_a_manifest_list_outside_the_published_root(tmp_path):
    # Minor finding 6: metadata["location"] is correct, but a nested
    # metadata["snapshots"][0]["manifest-list"] points somewhere else.
    keys = render_fixture(tmp_path)
    key = "v1/namespaces/nhdplus_hr/tables/nhd_fcode"
    path = tree(tmp_path) / keys[key]
    body = json.loads(path.read_text())
    assert body["metadata"]["location"] == layout.table_location("nhd-fcode")
    body["metadata"]["snapshots"][0]["manifest-list"] = "https://example.com/elsewhere/snap-1.avro"
    path.write_text(json.dumps(body))
    problems = verify_fixture(tmp_path)
    assert any("manifest-list" in p or "elsewhere" in p for p in problems)


def test_verify_reports_a_missing_key(tmp_path):
    keys = render_fixture(tmp_path)
    (tree(tmp_path) / keys["v1/namespaces/nhdplus_hr/tables/nhd_fcode"]).unlink()
    problems = verify_fixture(tmp_path)
    assert len(problems) >= 1
    assert any("nhd_fcode" in p for p in problems)


def test_verify_reports_a_table_with_no_load_table_key(tmp_path):
    # render one table, then verify against the whole 15-table group
    render_fixture(tmp_path, tables=["nhd-fcode"])
    problems = verify_fixture(tmp_path)
    assert any("nhd_flowline" in p for p in problems)
    assert len(problems) == 14        # one per table in the group that was not rendered


def test_verify_is_silent_on_a_good_tree(tmp_path):
    render_fixture(tmp_path)
    assert verify_fixture(tmp_path) == []


# ------------------------------------------- a rehearsal renders beside, not in
def test_serve_with_no_dest_leaves_the_publishable_tree_untouched(tmp_path, monkeypatch):
    """Final review item 2: `serve` renders `http://127.0.0.1` URLs, so its
    default destination must not be the directory `publish.py` uploads from."""
    monkeypatch.setattr(layout, "REPO", tmp_path)
    publishable = layout.catalog_build_dir("hydrography")
    publishable.mkdir(parents=True)
    (publishable / static_catalog.KEYS_FILE).write_text('{"published": "tree"}')

    seen = {}

    def fake_render(group, *, dest=None, root=None, tables=None, tables_dir=None):
        seen["dest"] = dest
        Path(dest).mkdir(parents=True, exist_ok=True)
        return {}

    monkeypatch.setattr(static_catalog, "render", fake_render)
    with static_catalog.serve("hydrography") as base:
        assert base.startswith("http://127.0.0.1:")

    assert seen["dest"] == static_catalog.rehearsal_dir("hydrography")
    assert seen["dest"] != publishable
    assert publishable.parent == seen["dest"].parent      # beside it
    assert (publishable / static_catalog.KEYS_FILE).read_text() == '{"published": "tree"}'
    assert sorted(p.name for p in publishable.iterdir()) == [static_catalog.KEYS_FILE]


# --------------------------------------------------- the URL rule is root-aware
def test_a_rehearsal_tree_verifies_clean_against_its_own_local_root(tmp_path):
    """Final review item 3: with a `root` given, a URL under it belongs there."""
    root = "http://127.0.0.1:8123"
    render_fixture(tmp_path, root=root)
    assert verify_fixture(tmp_path, root=root) == []


def test_a_localhost_url_outside_the_rehearsal_root_is_still_caught(tmp_path):
    root = "http://127.0.0.1:8123"
    keys = render_fixture(tmp_path, root=root)
    key = "v1/namespaces/nhdplus_hr/tables/nhd_fcode"
    path = tree(tmp_path) / keys[key]
    body = json.loads(path.read_text())
    body["metadata"]["snapshots"][0]["manifest-list"] = (
        "http://127.0.0.1:9999/elsewhere/snap-1.avro"
    )
    path.write_text(json.dumps(body))
    problems = verify_fixture(tmp_path, root=root)
    assert any("127.0.0.1:9999" in p for p in problems)


def test_a_file_url_is_still_caught_during_a_rehearsal(tmp_path):
    root = "http://127.0.0.1:8123"
    keys = render_fixture(tmp_path, root=root)
    key = "v1/namespaces/nhdplus_hr/tables/nhd_fcode"
    path = tree(tmp_path) / keys[key]
    body = json.loads(path.read_text())
    body["config"] = {"note": "file:///Users/x/build/warehouse-hydro/nhd-fcode/table"}
    path.write_text(json.dumps(body))
    assert any("file://" in p for p in verify_fixture(tmp_path, root=root))


# ------------------------------- a body is verified against the table it describes
def test_verify_reports_a_body_rendered_before_the_table_was_rebuilt(tmp_path):
    """Final review item 4: the stale-snapshot case, reported by table name."""
    render_fixture(tmp_path)
    meta = tmp_path / "tables" / "nhd-fcode" / "metadata" / "v1.metadata.json"
    doc = json.loads(meta.read_text())
    doc["current-snapshot-id"] = 2
    doc["snapshots"].append({
        "snapshot-id": 2,
        "timestamp-ms": 1,
        "manifest-list": f"{doc['location']}/metadata/snap-2.avro",
        "summary": {"operation": "append"},
    })
    meta.write_text(json.dumps(doc))

    problems = verify_fixture(tmp_path)
    assert any("nhd-fcode" in p and "current-snapshot-id" in p for p in problems)


def test_verify_reports_a_body_whose_table_uuid_is_not_the_tables_own(tmp_path):
    render_fixture(tmp_path)
    meta = tmp_path / "tables" / "nhd-fcode" / "metadata" / "v1.metadata.json"
    doc = json.loads(meta.read_text())
    doc["table-uuid"] = "22222222-2222-2222-2222-222222222222"
    meta.write_text(json.dumps(doc))

    problems = verify_fixture(tmp_path)
    assert any("nhd-fcode" in p and "table-uuid" in p for p in problems)


def test_verify_reports_a_body_pointing_at_a_metadata_file_that_is_not_current(tmp_path):
    keys = render_fixture(tmp_path)
    meta_dir = tmp_path / "tables" / "nhd-fcode" / "metadata"
    (meta_dir / "v1.metadata.json").rename(meta_dir / "v2.metadata.json")

    problems = verify_fixture(tmp_path)
    assert any("nhd-fcode" in p and "v2.metadata.json" in p for p in problems)
    assert keys["v1/namespaces/nhdplus_hr/tables/nhd_fcode"]


def test_verify_reports_a_table_that_is_not_on_disk_at_all(tmp_path):
    render_fixture(tmp_path)
    shutil.rmtree(tmp_path / "tables" / "nhd-fcode")

    problems = verify_fixture(tmp_path)
    assert any("nhd-fcode" in p for p in problems)


@pytest.mark.skipif(not (layout.build_dir("nhd-fcode") / "metadata").exists(),
                    reason="nhd-fcode is not built")
def test_duckdb_attaches_to_a_locally_served_rendered_tree(tmp_path):
    import duckdb

    # copy nhd-fcode, relocate the copy to the port we will serve on, then serve
    port = range_server.free_port()
    tables_dir = tmp_path / "tables"
    shutil.copytree(layout.build_dir("nhd-fcode"), tables_dir / "nhd-fcode")
    relocate.relocate(tables_dir / "nhd-fcode",
                      layout.table_location("nhd-fcode", root=f"http://127.0.0.1:{port}"))
    with static_catalog.serve("hydrography", dest=tmp_path / "catalog", port=port,
                              tables_dir=tables_dir, tables=["nhd-fcode"]) as base:
        con = duckdb.connect()
        con.execute("INSTALL iceberg; LOAD iceberg; LOAD spatial; LOAD httpfs;")
        con.execute(f"""ATTACH 'hydro' AS hydro (TYPE iceberg,
            URI '{base}/hydrography/iceberg-rest',
            AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none',
            DISABLE_MULTI_TABLE_COMMIT true)""")
        listed = {r[2] for r in con.execute("SHOW ALL TABLES").fetchall()}
        assert "nhd_fcode" in listed
        assert con.execute("SELECT count(*) FROM hydro.nhdplus_hr.nhd_fcode").fetchone()[0] == 122
