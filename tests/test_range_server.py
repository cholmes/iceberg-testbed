import io
import os
import urllib.request
from pathlib import Path

import range_server


def _get(url: str, headers: dict | None = None):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        resp = urllib.request.urlopen(req)
        return resp.status, resp.read(), dict(resp.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def test_a_range_request_is_answered_with_206_and_only_those_bytes(tmp_path):
    raw = os.urandom(1000)
    (tmp_path / "blob.bin").write_bytes(raw)
    with range_server.serve(tmp_path) as base:
        status, body, headers = _get(
            f"{base}/blob.bin", {"Range": "bytes=10-19"}
        )
    assert status == 206
    assert body == raw[10:20]
    assert headers["Content-Range"] == "bytes 10-19/1000"


def test_a_plain_get_is_answered_with_200_and_the_whole_file(tmp_path):
    raw = os.urandom(1000)
    (tmp_path / "blob.bin").write_bytes(raw)
    with range_server.serve(tmp_path) as base:
        status, body, headers = _get(f"{base}/blob.bin")
    assert status == 200
    assert len(body) == 1000
    assert headers["Accept-Ranges"] == "bytes"


def test_an_unsatisfiable_range_is_answered_with_416(tmp_path):
    raw = os.urandom(1000)
    (tmp_path / "blob.bin").write_bytes(raw)
    with range_server.serve(tmp_path) as base:
        status, _, _ = _get(f"{base}/blob.bin", {"Range": "bytes=5000-6000"})
    assert status == 416


def test_every_response_carries_a_permissive_cors_header(tmp_path):
    raw = os.urandom(1000)
    (tmp_path / "blob.bin").write_bytes(raw)
    with range_server.serve(tmp_path) as base:
        _, _, headers = _get(f"{base}/blob.bin")
    assert headers["Access-Control-Allow-Origin"] == "*"


def test_range_length_is_cleared_after_copyfile_so_a_later_plain_get_is_not_truncated():
    """B4: `_range_length` must not survive past the ranged response that set
    it. `RangeRequestHandler` uses HTTP/1.0 (the `http.server` default,
    unchanged here), so each real request gets a fresh handler instance and
    a real two-requests-one-connection reproduction isn't reachable over a
    socket; this calls `copyfile` directly on one handler instance to pin the
    state it must not leak, as the finding allows.
    """
    handler = range_server.RangeRequestHandler.__new__(range_server.RangeRequestHandler)
    handler._range_length = 5

    handler.copyfile(io.BytesIO(b"hello world"), io.BytesIO())

    assert not hasattr(handler, "_range_length")

    # a later plain GET on the same instance (no `_range_length` set) must
    # copy the whole stream, not whatever length a prior range left behind
    out = io.BytesIO()
    handler.copyfile(io.BytesIO(b"a brand new full response"), out)
    assert out.getvalue() == b"a brand new full response"


def test_serve_does_not_change_the_working_directory(tmp_path):
    before = Path.cwd()
    with range_server.serve(tmp_path):
        assert Path.cwd() == before
    assert Path.cwd() == before
