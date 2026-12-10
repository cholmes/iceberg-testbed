#!/usr/bin/env python3
"""Check the published catalog: every in-bucket link answers, and the JSON matches git.

Readers fetch the bucket, not the repository, so a merged fix that never
reached the bucket has not reached anyone. Two checks, both read-only and
anonymous over https:

**The link walk.** From the published root ``catalog.json``, follow the
``child`` links down to every collection, and ask for every href those
documents carry that points back into this bucket -- documents, logo, styles,
thumbnails, tiles and table metadata. An href pointing somewhere else is
somebody else's uptime and is only listed.

The walk also HEADs every asset that states a ``file:size``, in this bucket
or not, and fails when the href no longer serves that many bytes. A size
about a file another catalog hosts is the one that goes stale without anybody
touching this repository -- the catalog measures each one at build time, and
this is what notices an upstream rebuild in between.

**The comparison.** For every JSON document the bucket serves, compare it with
the committed copy. One collection is expected to differ: the live table's,
which the daily append job republishes and commits to `main`. Its published
copy being *ahead* is the job working. Being *behind*, or any other document
differing at all, is a publish that did not happen.

A failure has to mean something, so the two kinds of bad news are kept apart:

* **A wrong answer** -- a 404, any other 4xx, or a document that differs -- is
  a defect in the catalog and fails the run.
* **Could not reach** -- a timeout, a connection error or a 5xx, after every
  retry -- is the host having a bad minute. It is reported and does not fail
  the run, because a check that goes red for somebody else's outage is a
  check people stop reading. Pass ``--strict`` to fail on those too.

    uv run --no-project --with pyyaml python scripts/check_published.py
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import layout  # noqa: E402

HTTP_TIMEOUT = 30
ATTEMPTS = 4
BACKOFF_SECONDS = 2.0
#: Identifies this checker to the host without naming anyone. A scheduled
#: check is automated traffic and should say so, which is all a host needs to
#: know to read its own logs.
USER_AGENT = "iceberg-testbed-catalog-check/1 (automated)"

#: Link relations that name another document in the published tree.
CHILD_RELS = ("child", "item")

#: Link relations whose href is a file the bucket serves beside a document.
FILE_RELS = ("describedby", "agents", "icon", "preview", "canonical-style")


def _sleep(seconds: float) -> None:
    time.sleep(seconds)


def fetch(url: str, *, attempts: int = ATTEMPTS, body: bool = False) -> dict:
    """Ask for ``url``; return ``{"outcome": ..., ...}``.

    ``outcome`` is one of:

    * ``"ok"`` -- answered 200. ``body`` carries the bytes when asked for.
    * ``"wrong"`` -- answered 4xx. The catalog names a thing the bucket does
      not serve, which no retry will change, so this returns on the first try.
    * ``"unreachable"`` -- a transport error or 5xx on every attempt.

    5xx and transport errors are retried with a doubling wait; a 4xx is not.
    """
    wait = BACKOFF_SECONDS
    last = ""
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:  # noqa: S310 - https URL from our own config
                return {
                    "outcome": "ok",
                    "status": response.status,
                    "body": response.read() if body else b"",
                }
        except urllib.error.HTTPError as exc:
            if 400 <= exc.code < 500:
                return {"outcome": "wrong", "status": exc.code, "detail": f"HTTP {exc.code}"}
            last = f"HTTP {exc.code}"
        except (urllib.error.URLError, OSError, ValueError) as exc:
            last = f"{type(exc).__name__}: {exc}"
        if attempt < attempts:
            _sleep(wait)
            wait *= 2
    return {"outcome": "unreachable", "detail": f"{last} after {attempts} attempts"}


def in_bucket(url: str) -> bool:
    return isinstance(url, str) and url.startswith(layout.published_root() + "/")


def hrefs_of(doc: dict, base: str) -> list[str]:
    """Every in-bucket href this document carries, as absolute URLs.

    Structural links are relative in the published tree, so they are resolved
    against the document's own URL rather than read as absolute.
    """
    found: list[str] = []
    for link in doc.get("links", []):
        href, rel = link.get("href"), link.get("rel")
        if not isinstance(href, str) or rel in ("self", "root", "parent", "vcs", "issues"):
            continue
        absolute = urllib.parse.urljoin(base, href)
        if in_bucket(absolute):
            found.append(absolute)
    for asset in (doc.get("assets") or {}).values():
        href = asset.get("href")
        if isinstance(href, str):
            absolute = urllib.parse.urljoin(base, href)
            if in_bucket(absolute):
                found.append(absolute)
    return found


def declared_sizes(doc: dict, base: str) -> dict[str, int]:
    """``{absolute href: file:size}`` for every asset of this document that states one.

    Out-of-bucket hrefs included, and deliberately: a `file:size` this
    catalog states about a file another catalog hosts is the number that goes
    stale when that catalog republishes, which is exactly how two
    PTL-LIV-002 errors reached a published grade. The catalog re-measures
    every referenced file at build time, but nothing between builds notices
    an upstream rebuild -- this is what notices.
    """
    out: dict[str, int] = {}
    for asset in (doc.get("assets") or {}).values():
        href, size = asset.get("href"), asset.get("file:size")
        if isinstance(href, str) and isinstance(size, int) and not isinstance(size, bool):
            out[urllib.parse.urljoin(base, href)] = size
    return out


def served_size(url: str, *, attempts: int = ATTEMPTS) -> dict:
    """``{"outcome": ..., "size": ...}`` from one HEAD request.

    A HEAD, not a GET: the files this asks about run to gigabytes, and
    `Content-Length` is what the declared size has to match.
    """
    wait = BACKOFF_SECONDS
    last = ""
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(
            url, method="HEAD", headers={"User-Agent": USER_AGENT}
        )
        try:
            with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT) as response:  # noqa: S310 - https URL from a published document
                length = response.headers.get("Content-Length")
                if length is None or not length.isdigit():
                    return {"outcome": "wrong", "detail": "HEAD returned no Content-Length"}
                return {"outcome": "ok", "size": int(length)}
        except urllib.error.HTTPError as exc:
            if 400 <= exc.code < 500:
                return {"outcome": "wrong", "detail": f"HTTP {exc.code}"}
            last = f"HTTP {exc.code}"
        except (urllib.error.URLError, OSError, ValueError) as exc:
            last = f"{type(exc).__name__}: {exc}"
        if attempt < attempts:
            _sleep(wait)
            wait *= 2
    return {"outcome": "unreachable", "detail": f"{last} after {attempts} attempts"}


def check_sizes(sizes: dict[str, int], attempts: int = ATTEMPTS) -> tuple[list[str], list[str]]:
    """Compare each declared `file:size` with what the href serves."""
    wrong: list[str] = []
    unreachable: list[str] = []
    for url, declared in sizes.items():
        got = served_size(url, attempts=attempts)
        if got["outcome"] == "unreachable":
            unreachable.append(f"{url}: {got['detail']}")
            continue
        if got["outcome"] == "wrong":
            wrong.append(f"{url}: {got['detail']}")
            continue
        if got["size"] != declared:
            where = "" if in_bucket(url) else " (a file another catalog hosts)"
            wrong.append(
                f"{url}{where}: serves {got['size']} bytes, the catalog declares "
                f"file:size {declared}. Rebuild and republish the collection "
                f"(`python scripts/build_catalog.py`), or stop referencing a file "
                f"whose owner rebuilds it."
            )
        else:
            print(f"size {declared:>12,} ok  {url}")
    return wrong, unreachable


def child_urls(doc: dict, base: str) -> list[str]:
    out = []
    for link in doc.get("links", []):
        if link.get("rel") in CHILD_RELS and isinstance(link.get("href"), str):
            absolute = urllib.parse.urljoin(base, link["href"])
            if in_bucket(absolute):
                out.append(absolute)
    return out


def walk(attempts: int = ATTEMPTS) -> tuple[list[str], list[str], int]:
    """Follow the published catalog's links. ``(wrong, unreachable, checked)``."""
    root = layout.published_root() + "/catalog.json"
    wrong: list[str] = []
    unreachable: list[str] = []
    seen: set[str] = set()
    documents = [root]
    files: list[str] = []
    sizes: dict[str, int] = {}
    while documents:
        url = documents.pop(0)
        if url in seen:
            continue
        seen.add(url)
        got = fetch(url, attempts=attempts, body=True)
        if got["outcome"] == "wrong":
            wrong.append(f"{url}: {got['detail']}")
            continue
        if got["outcome"] == "unreachable":
            unreachable.append(f"{url}: {got['detail']}")
            continue
        try:
            doc = json.loads(got["body"])
        except ValueError as exc:
            wrong.append(f"{url}: served bytes that are not JSON ({exc})")
            continue
        children = child_urls(doc, url)
        documents += [u for u in children if u not in seen]
        files += [u for u in hrefs_of(doc, url) if u not in children]
        sizes.update(declared_sizes(doc, url))
        print(f"ok   {url}")

    for url in dict.fromkeys(files):
        if url in seen:
            continue
        seen.add(url)
        got = fetch(url, attempts=attempts)
        if got["outcome"] == "wrong":
            wrong.append(f"{url}: {got['detail']}")
        elif got["outcome"] == "unreachable":
            unreachable.append(f"{url}: {got['detail']}")
        else:
            print(f"ok   {url}")

    # Every stated size, against what the href serves now.
    size_wrong, size_unreachable = check_sizes(sizes, attempts)
    return wrong + size_wrong, unreachable + size_unreachable, len(seen) + len(sizes)


def committed_json_paths() -> list[str]:
    """Every JSON document the bucket serves, as published paths."""
    import stage_published

    return [
        published
        for _, published in stage_published.published_files()
        if published.endswith(".json")
    ]


def live_collection_paths() -> set[str]:
    """The collections the daily append job republishes without this branch."""
    return {
        layout.collection_path(name)
        for name in layout.table_names()
        if layout.entry(name).get("live")
    }


def ahead(published: dict, mine: dict) -> bool:
    """Is the published copy a later snapshot of the same live collection?

    The same test `publish.py` makes before it uploads: `updated` is what the
    append job writes, and an append-only table never loses rows.
    """
    theirs, ours = published.get("updated"), mine.get("updated")
    if theirs and ours and theirs > ours:
        return True
    theirs_rows, our_rows = published.get("table:row_count"), mine.get("table:row_count")
    return (
        isinstance(theirs_rows, int)
        and isinstance(our_rows, int)
        and theirs_rows > our_rows
    )


def compare(attempts: int = ATTEMPTS) -> tuple[list[str], list[str], int]:
    """Compare every published JSON with the committed copy."""
    wrong: list[str] = []
    unreachable: list[str] = []
    live = live_collection_paths()
    checked = 0
    for rel in committed_json_paths():
        url = f"{layout.published_root()}/{rel}"
        got = fetch(url, attempts=attempts, body=True)
        if got["outcome"] == "wrong":
            wrong.append(f"{rel}: the bucket does not serve it ({got['detail']})")
            continue
        if got["outcome"] == "unreachable":
            unreachable.append(f"{rel}: {got['detail']}")
            continue
        checked += 1
        try:
            published = json.loads(got["body"])
        except ValueError as exc:
            wrong.append(f"{rel}: the bucket serves bytes that are not JSON ({exc})")
            continue
        mine = json.loads((layout.REPO / rel).read_text())
        if published == mine:
            print(f"ok   {rel}")
        elif rel in live and ahead(published, mine):
            print(
                f"ok   {rel}: published copy is ahead "
                f"(updated {published.get('updated')}, "
                f"{published.get('table:row_count')} rows) -- the daily append job owns it"
            )
        else:
            detail = (
                "the published copy is BEHIND this branch"
                if rel in live
                else "the published copy differs from this branch"
            )
            wrong.append(
                f"{rel}: {detail}. Publish it: "
                f"`uv run --no-project python scripts/publish.py --stac`"
            )
    return wrong, unreachable, checked


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--links", action="store_true", help="only walk the published links")
    ap.add_argument("--compare", action="store_true", help="only compare published JSON with git")
    ap.add_argument("--attempts", type=int, default=ATTEMPTS, help="tries per request")
    ap.add_argument(
        "--strict",
        action="store_true",
        help="fail on 'could not reach' too, instead of only on a wrong answer",
    )
    args = ap.parse_args(argv)
    both = not (args.links or args.compare)

    wrong: list[str] = []
    unreachable: list[str] = []
    if args.links or both:
        print(f"--- walking {layout.published_root()}/catalog.json")
        w, u, n = walk(args.attempts)
        print(f"{n} URLs asked for")
        wrong += w
        unreachable += u
    if args.compare or both:
        print("--- comparing the published JSON with this branch")
        w, u, n = compare(args.attempts)
        print(f"{n} documents compared")
        wrong += w
        unreachable += u

    for line in unreachable:
        print(f"::warning::could not reach {line}")
    for line in wrong:
        print(f"::error::{line}")
    print(f"\n{len(wrong)} wrong answer(s), {len(unreachable)} unreachable")
    if unreachable and not wrong and not args.strict:
        print(
            "Nothing was wrong; some requests did not get through. That is the "
            "host, not the catalog, so this run is not a failure."
        )
    return 1 if wrong or (unreachable and args.strict) else 0


if __name__ == "__main__":
    raise SystemExit(main())
