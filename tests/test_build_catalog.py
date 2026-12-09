import json
import sys

import pytest

import build_catalog
import layout


def _live_doc():
    """A trimmed stand-in for the committed firms-detections-live collection.

    Not the real file (which has 1 snapshot today); adjusted per the brief so
    the assertions below have something distinctive to check.
    """
    return {
        "type": "Collection",
        "stac_version": "1.1.0",
        "stac_extensions": [
            "https://schemas.portolan-sdi.org/incubating/iceberg/v1.1.0/schema.json",
            "https://stac-extensions.github.io/table/v1.2.0/schema.json",
            "https://stac-extensions.github.io/projection/v2.0.0/schema.json",
        ],
        "id": "firms-detections-live",
        "title": "Active Fire Detections (MODIS and VIIRS)",
        "description": (
            "A table that keeps growing.\n\n"
            "**Source.** Active Fire Detections (MODIS and VIIRS).\n\n"
            "**The table, as written.** 1,234,567 rows in 4 data files.\n\n"
            "**Live.** 4 snapshots, 1,234,567 rows, newest detection 2026-12-07T05:00:00Z, "
            "last appended 2026-12-07T05:00:00Z (+70,000 rows)."
        ),
        "keywords": [
            "versioned",
            "snapshots",
            "time-travel",
            "append-only",
            "points",
            "growing",
            "scheduled",
        ],
        "license": "CC0-1.0",
        "providers": [],
        "extent": {
            "spatial": {"bbox": [[-178.94673, -52.60635, 179.94733, 71.25701]]},
            "temporal": {"interval": [["2026-11-01T00:00:00Z", "2026-12-07T05:00:00Z"]]},
        },
        "proj:code": "OGC:CRS84",
        "iceberg:catalog_type": "static",
        "iceberg:authorization_type": "none",
        "iceberg:table_id": "testbed.firms_detections_live",
        "iceberg:metadata_location": (
            "https://data.source.coop/portolan-mirrors/iceberg-testbed/"
            "tables/firms-detections-live/metadata/v4.metadata.json"
        ),
        "iceberg:format_version": 3,
        "iceberg:current_snapshot_id": "4242424242424242",
        "table:primary_geometry": "geometry",
        "table:row_count": 1234567,
        "table:columns": [{"name": "geometry", "type": "geometry(OGC:CRS84)"}],
        "assets": {
            "iceberg": {
                "href": (
                    "https://data.source.coop/portolan-mirrors/iceberg-testbed/"
                    "tables/firms-detections-live/metadata/v4.metadata.json"
                ),
                "type": "application/vnd.apache.iceberg+json",
                "title": "Iceberg v3 table metadata",
                "roles": ["data", "metadata"],
            }
        },
        "links": [
            {"rel": "root", "href": "../../catalog.json", "type": "application/json", "title": "Iceberg testbed"},
            {"rel": "parent", "href": "../catalog.json", "type": "application/json", "title": "Versioned"},
            {
                "rel": "via",
                "href": "https://data.source.coop/portolan-mirrors/firms-catalog/detections/collection.json",
                "type": "application/json",
                "title": "The source collection this table was converted from",
            },
        ],
    }


def test_relocating_a_live_collection_keeps_what_the_append_job_wrote():
    doc = _live_doc()
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    assert out["iceberg:metadata_location"] == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/"
        "standalone/firms-detections-live/table/metadata/v4.metadata.json"
    )
    assert out["assets"]["iceberg"]["href"] == out["iceberg:metadata_location"]
    assert out["keywords"][:2] == ["standalone", "versioned"]
    assert out["description"] == doc["description"]
    assert out["table:row_count"] == 1234567
    assert out["extent"] == doc["extent"]
    assert out["iceberg:current_snapshot_id"] == doc["iceberg:current_snapshot_id"]
    parent = next(link for link in out["links"] if link["rel"] == "parent")
    assert parent["title"] == "Standalone tables"
    # the input document is untouched
    assert doc["iceberg:metadata_location"].startswith(
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/tables/"
    )


def test_the_live_collection_is_not_reseeded():
    doc = _live_doc()
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    assert out["description"].count("**Live.**") == 1
    assert "seeded (no append yet)" not in out["description"]


def test_a_uuid_named_metadata_file_survives_the_move():
    doc = _live_doc()
    uuid_name = "70be7d33-0f5b-4e9a-9c1a-a1b2c3d4e5f6.metadata.json"
    doc["iceberg:metadata_location"] = (
        f"https://data.source.coop/portolan-mirrors/iceberg-testbed/tables/ch-aerodromes/metadata/{uuid_name}"
    )
    doc["assets"]["iceberg"]["href"] = doc["iceberg:metadata_location"]
    out = build_catalog.relocate_live_collection(doc, "ch-aerodromes")
    assert out["iceberg:metadata_location"] == (
        f"https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table/metadata/{uuid_name}"
    )
    assert out["assets"]["iceberg"]["href"] == out["iceberg:metadata_location"]


def test_a_live_collection_still_in_its_old_group_folder_is_found(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    old_dir = tmp_path / "versioned" / "firms-detections-live"
    old_dir.mkdir(parents=True)
    (old_dir / "collection.json").write_text("{}")

    assert build_catalog.committed_collection("firms-detections-live") == (
        tmp_path / "versioned" / "firms-detections-live" / "collection.json"
    )


def test_a_collection_present_in_two_folders_is_an_error(tmp_path, monkeypatch):
    monkeypatch.setattr(build_catalog, "HERE", tmp_path)
    for group in ("versioned", "single-snapshot"):
        d = tmp_path / group / "firms-detections-live"
        d.mkdir(parents=True)
        (d / "collection.json").write_text("{}")

    with pytest.raises(SystemExit, match="firms-detections-live"):
        build_catalog.committed_collection("firms-detections-live")


def test_local_path_maps_a_uri_back_using_the_tables_own_location(tmp_path):
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir()
    (meta_dir / "v1.metadata.json").write_text(
        json.dumps({"location": "http://127.0.0.1:9/standalone/t/table"})
    )

    result = build_catalog.local_path(
        tmp_path, "t", "http://127.0.0.1:9/standalone/t/table/data/x.parquet"
    )
    assert result == tmp_path / "data" / "x.parquet"


def test_a_live_table_with_no_committed_collection_is_not_silently_reseeded(tmp_path, monkeypatch):
    """A5: if `committed_collection` finds nothing and `--seed-live` was not
    passed, `main` must refuse rather than fall through to `build_collection`,
    which would reseed a freshly measured row count over whatever the append
    job had recorded.
    """
    fake_cfg = {
        "groups": {"standalone": {"title": "Standalone tables", "description": "d"}},
        "tables": [{"name": "t", "group": "standalone", "live": True, "keywords": [], "source": "x"}],
        "wild": [],
    }
    monkeypatch.setattr(layout, "config", lambda path=None: fake_cfg)
    monkeypatch.setattr(build_catalog, "committed_collection", lambda name: None)
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path)
    (tmp_path / "metadata").mkdir()

    def fail_build_collection(entry):
        raise AssertionError(
            "build_collection must not be called for a live table with no committed collection"
        )

    monkeypatch.setattr(build_catalog, "build_collection", fail_build_collection)
    monkeypatch.setattr(sys, "argv", ["build_catalog.py"])

    with pytest.raises(SystemExit, match="t: live table has no committed collection"):
        build_catalog.main()


def test_snapshot_lines_omits_the_colon_for_an_undescribed_snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path / name)
    (tmp_path / "t.snapshots.json").write_text(
        json.dumps(
            {"snapshots": [{"snapshot_id": "7026158470797148354", "operation": "append", "rows": 87, "description": ""}]}
        )
    )

    _, text = build_catalog.snapshot_lines("t")

    line = text.splitlines()[0]
    assert line == "1. `7026158470797148354` (append, 87 rows)"
    assert not line.endswith(":")
    assert not line.endswith(" ")


def test_snapshot_lines_keeps_the_colon_form_when_a_description_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(layout, "build_dir", lambda name: tmp_path / name)
    (tmp_path / "t.snapshots.json").write_text(
        json.dumps(
            {"snapshots": [{"snapshot_id": "456", "operation": "overwrite", "rows": 10, "description": "backfilled bounds"}]}
        )
    )

    _, text = build_catalog.snapshot_lines("t")

    assert text.splitlines()[0] == "1. `456` (overwrite, 10 rows): backfilled bounds"


def test_the_snapshots_section_is_skipped_for_a_table_that_is_not_versioned():
    assert build_catalog.include_snapshot_section(False, "1. `x` (append, 1 rows)") is False


def test_the_snapshots_section_is_shown_for_a_versioned_table():
    assert build_catalog.include_snapshot_section(True, "1. `x` (append, 1 rows)") is True


def test_local_path_rejects_a_uri_outside_the_tables_location(tmp_path):
    meta_dir = tmp_path / "metadata"
    meta_dir.mkdir()
    (meta_dir / "v1.metadata.json").write_text(
        json.dumps({"location": "http://127.0.0.1:9/standalone/t/table"})
    )

    with pytest.raises(SystemExit):
        build_catalog.local_path(
            tmp_path, "t", "http://127.0.0.1:9/standalone/other/table/data/x.parquet"
        )
