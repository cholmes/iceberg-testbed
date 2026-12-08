#!/usr/bin/env python3
"""A Range-capable static file server for local rehearsals.

`python3 -m http.server` answers a range request with 200 and the whole
file, which turns every ranged read into a full download with no error --
useless as a stand-in for object storage. This handler answers a single
`Range: bytes=a-b` request with a real 206 and the requested bytes, which is
all DuckDB's httpfs and hyparquet ever ask for.

    from range_server import serve
    with serve(build_dir) as base:
        ...  # base == "http://127.0.0.1:<port>"
"""

from __future__ import annotations

import contextlib
import functools
import http.server
import re
import socket
import threading
from pathlib import Path


class RangeRequestHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):  # noqa: A002 - matches base signature
        pass

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Expose-Headers", "*")
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def send_head(self):
        path = self.translate_path(self.path)
        if not Path(path).is_file():
            return super().send_head()

        file_size = Path(path).stat().st_size
        range_header = self.headers.get("Range")
        if not range_header:
            return super().send_head()

        match = re.match(r"bytes=(\d*)-(\d*)", range_header)
        if not match:
            self.send_error(416, "Invalid Range header")
            return None

        start_str, end_str = match.groups()
        if start_str == "" and end_str == "":
            self.send_error(416, "Invalid Range header")
            return None

        if start_str == "":
            # suffix range: last N bytes
            length = int(end_str)
            start = max(0, file_size - length)
            end = file_size - 1
        else:
            start = int(start_str)
            end = int(end_str) if end_str != "" else file_size - 1
        end = min(end, file_size - 1)

        if start > end or start >= file_size:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{file_size}")
            self.end_headers()
            return None

        f = open(path, "rb")  # noqa: SIM115 - closed by copyfile's caller
        f.seek(start)
        length = end - start + 1

        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Length", str(length))
        self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
        self.end_headers()

        self._range_length = length
        return f

    def copyfile(self, source, outputfile):
        if hasattr(self, "_range_length"):
            remaining = self._range_length
            try:
                bufsize = 64 * 1024
                while remaining > 0:
                    chunk = source.read(min(bufsize, remaining))
                    if not chunk:
                        break
                    outputfile.write(chunk)
                    remaining -= len(chunk)
            finally:
                # Must not survive past this response: a plain GET that
                # follows on the same handler instance would otherwise be
                # truncated to whatever length a prior ranged request left.
                del self._range_length
        else:
            super().copyfile(source, outputfile)


def free_port() -> int:
    with contextlib.closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def serve(directory: Path, port: int | None = None):
    """Serve `directory` over HTTP with Range support; yields the base URL.

    Does not `os.chdir` -- the handler is bound to `directory` via its
    `directory=` keyword, so the process's working directory is untouched.
    """
    if port is None:
        port = free_port()
    handler = functools.partial(RangeRequestHandler, directory=str(directory))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
