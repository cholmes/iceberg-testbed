import hashlib

import file_meta


def test_a_checksum_is_a_sha256_multihash():
    assert file_meta.multihash(bytes.fromhex("ab" * 32)) == "1220" + "ab" * 32


def test_a_file_is_sized_and_hashed_from_its_own_bytes(tmp_path):
    path = tmp_path / "f"
    path.write_bytes(b"x" * 3_000_000)
    meta = file_meta.local_file_meta(path)
    assert meta["file:size"] == 3_000_000
    assert meta["file:checksum"] == "1220" + hashlib.sha256(b"x" * 3_000_000).hexdigest()


def test_a_file_larger_than_one_block_is_hashed_in_full(tmp_path):
    """The largest file measured here is 1.24 GB, read a block at a time: the
    loop must consume every block, not just the first.
    """
    body = bytes(range(256)) * 8192  # two megabytes, every byte value
    path = tmp_path / "f"
    path.write_bytes(body)
    assert len(body) > file_meta._BLOCK
    assert file_meta.local_file_meta(path)["file:checksum"] == (
        "1220" + hashlib.sha256(body).hexdigest()
    )


def test_an_absent_file_is_not_measured(tmp_path):
    assert file_meta.local_file_meta(tmp_path / "nope") == {}


def test_a_directory_is_not_measured(tmp_path):
    assert file_meta.local_file_meta(tmp_path) == {}


def test_a_millisecond_timestamp_becomes_an_rfc_3339_instant_in_utc():
    assert file_meta.rfc3339(0) == "1970-01-01T00:00:00Z"
    assert file_meta.rfc3339(1_765_244_168_123) == "2025-12-09T01:36:08Z"


def test_the_snapshot_time_is_the_current_snapshots_own_commit_time():
    metadata = {
        "current-snapshot-id": 2,
        "snapshots": [
            {"snapshot-id": 1, "timestamp-ms": 0},
            {"snapshot-id": 2, "timestamp-ms": 1_000_000_000_000},
        ],
    }
    assert file_meta.snapshot_time(metadata) == "2001-09-09T01:46:40Z"


def test_a_snapshot_id_that_does_not_match_any_snapshot_yields_nothing():
    assert file_meta.snapshot_time({"current-snapshot-id": 9, "snapshots": []}) is None
    assert file_meta.snapshot_time({}) is None
