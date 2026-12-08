# Colocated Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move all 13 Iceberg tables so each one lives at `<root>/standalone/<name>/table`, beside the `collection.json` that describes it, with one group named `standalone` and one tracked script that publishes and one that verifies.

**Architecture:** A new `scripts/layout.py` becomes the only code that knows the path shape; every other script asks it instead of composing `/tables/<name>` itself. Two more new scripts take over work that was borrowed or untracked: `scripts/publish.py` (uploads, upload order, content types, compare) and `scripts/readback.py` with a committed `scripts/expected.json` (HTTPS verification from a clean checkout). The code lands first on a branch with unit tests; then the 2.8 GiB of local tables are relocated, uploaded to the new prefixes, verified, and only then is the branch merged and the old prefixes deleted.

**Tech Stack:** Python 3.12 via `uv run --no-project`, DuckDB 2.0.1 (`iceberg`, `spatial`, `httpfs`), fastavro, pytest, Node 22 for `scripts/check-tables.mjs`, AWS CLI v2 against the Source Cooperative S3 gateway, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-08-colocated-layout-design.md` — read it; this plan argues from it and does not restate its reasoning.

## Global Constraints

- Published root, unchanged: `https://data.source.coop/portolan-mirrors/iceberg-testbed`. S3 view: `s3://portolan-mirrors/iceberg-testbed`.
- A table's published location is `<root>/standalone/<name>/table`. A collection's repo path is `standalone/<name>/collection.json`.
- No non-Iceberg file may sit inside a table's `location` directory — that is why `table/` exists.
- A published collection path is permanent: renaming a collection or moving it between groups means relocating the table.
- Groups are named for something that never changes about a table. `single-snapshot` and `versioned` must not survive as group names; they survive only as a collection keyword.
- Iceberg requires absolute URIs. Every relocation rewrites `*.metadata.json`, manifest lists, manifests and Puffin footers; Parquet bytes are byte-identical before and after.
- `append_live.py` refuses to run if the published table's `location` differs from the root it was given. Config and bytes change together.
- Nothing in the new code may select tables by group name. "Has history" comes from the table's own facts or a `"versioned": true` flag in `tables.json`.
- Local AWS access uses the profile `source-coop-svc` and never passes `--endpoint-url` (the profile supplies both endpoints). Never use `source-coop` or `source-coop-uploader`.
- Every AWS call sets `AWS_REQUEST_CHECKSUM_CALCULATION=when_required` and `AWS_RESPONSE_CHECKSUM_VALIDATION=when_required`; the gateway rejects the default checksum header.
- Python runs as `uv run --no-project --with "duckdb==2.0.1" --with fastavro python <script>`. Tests run as `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`. There are no tests in the repo today; `tests/` is new.
- All code work happens on branch `colocated-layout`. Merging it to `main` is the switch (Task 15). Nothing that changes paths reaches `main` before the new prefixes are uploaded and readable.
- Commits use conventional-commit subjects (`feat:`, `fix(ci):`, `chore(...)`) and end with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.
- `main` is where the append workflow commits. Task 10 (pause the workflow) must happen before Task 15.
- Restricting the `source-coop` GitHub environment to `main` is a repository setting only the owner can change. Note it; do not block on it.

## Review Focus

Five things the design implies that no happy-path test exercises, each pinned to a task below.

1. **Ten of the 13 tables name their current metadata `<uuid>.metadata.json`, not `vN.metadata.json`**, and have never been through `finalize.py`. `finalize.current_metadata` globs `v*.metadata.json` only and raises `IndexError` on them. → Task 6.
2. **`version-hint.text` of those ten holds a UUID with no trailing newline.** Anything that builds a filename from the hint must tolerate both `<hint>.metadata.json` and `v<hint>.metadata.json`. → Task 6.
3. **A file over the AWS CLI multipart threshold has an ETag of the form `<md5>-<N>`, which is not the file's MD5.** Compare mode must treat such an ETag as "no checksum available" and fall back to size, not report a false difference. 19 of the 190 files are affected. → Task 3.
4. **`append_live.py` pointed at a root whose published `location` no longer matches** (a stale config, or a run mid-migration) must refuse and exit non-zero, never append. → Task 7.
5. **A collection with no `table:primary_geometry`, or a table with no entry in `expected.json`**, must make `readback.py` fail loudly naming the table, not `KeyError` and not silently skip. → Task 5.

---

## Task 1: `scripts/layout.py` and the `standalone` group

**Files:**
- Create: `scripts/layout.py`
- Modify: `scripts/tables.json` (the `groups` object; every table's `group`; a `versioned` flag)
- Create: `tests/conftest.py`, `tests/test_layout.py`

**Interfaces:**
- Consumes: nothing.
- Produces, all in `scripts/layout.py`:
  - `REPO: Path` — the repository root.
  - `config(path: Path | None = None) -> dict` — parsed `scripts/tables.json`, cached.
  - `table_names(cfg: dict | None = None) -> list[str]`
  - `entry(name: str, cfg: dict | None = None) -> dict` — the table's `tables.json` entry; `SystemExit` if unknown.
  - `group_of(name: str, cfg: dict | None = None) -> str`
  - `published_root(cfg: dict | None = None) -> str`
  - `s3_root(cfg: dict | None = None) -> str` — from `tables.json` key `s3_root`.
  - `table_location(name: str, *, root: str | None = None, cfg: dict | None = None) -> str` — `f"{root or published_root()}/{group}/{name}/table"`, no trailing slash.
  - `table_prefix(name: str, cfg: dict | None = None) -> str` — `f"{s3_root()}/{group}/{name}/table"`.
  - `legacy_table_prefix(name: str, cfg: dict | None = None) -> str` — `f"{s3_root()}/tables/{name}"`. Exists only for the migration's compare step; delete it after Task 18.
  - `collection_path(name: str, cfg: dict | None = None) -> str` — `f"{group}/{name}/collection.json"`, forward slashes.
  - `build_dir(name: str) -> Path` — `REPO / "build" / "tables" / name`.
  - `is_versioned(name: str, cfg: dict | None = None) -> bool` — `True` if the entry has `"versioned": true`, else `True` if `expected.json` records more than one snapshot for it, else `False`.
  - `history_keyword(name: str, cfg: dict | None = None) -> str` — `"versioned"` or `"single-snapshot"`.
  - `expected_path() -> Path` — `REPO / "scripts" / "expected.json"`.
  - `read_expected() -> dict` — `{"tables": {name: {"rows": int, "snapshots": [{"snapshot_id": str, "rows": int}]}}}`; `{"tables": {}}` if the file is absent.
  - `update_expected(name: str, *, rows: int, snapshots: list[dict]) -> None` — merges one table's entry into the file and rewrites it with keys sorted, two-space indent, trailing newline.
  - A CLI, so shell steps need no inline Python: `python scripts/layout.py --location NAME`, `--prefix NAME`, `--collection NAME`, `--names`, `--versioned-names`, each printing one value per line.

- [ ] **Step 0: Create the branch and commit the design and this plan**

```bash
git switch -c colocated-layout
git add docs/superpowers
git commit -m "docs: design and plan for the colocated layout"
```

Every later commit in Tasks 1 to 15 lands on this branch.

- [ ] **Step 1: Edit `scripts/tables.json`**

Replace the two entries of `groups` with one:

```json
"standalone": {
  "title": "Standalone tables",
  "description": "Independent tables, each exercising one reader case. Ten were converted from a published GeoParquet file with `gpio convert iceberg` (geoparquet-io PR #1482), which writes through DuckDB's catalog-free Iceberg COPY; three were written by DuckDB through a small local REST catalog so they could gain a snapshot history. They range from 87 rows to 58 million, and cover points, lines, polygons, mixed geometry and three coordinate reference systems. One of them, `firms-detections-live`, is still being written: a scheduled workflow appends a snapshot of newer fire detections to it every day, without rewriting any file it has already published."
}
```

Set `"group": "standalone"` on all 13 tables. Add `"versioned": true` to `airports-edits`, `mangrove-extent-annual` and `firms-detections-live`. Add a top-level `"s3_root": "s3://portolan-mirrors/iceberg-testbed"`.

- [ ] **Step 2: Write the failing tests**

`tests/conftest.py` puts `scripts/` on `sys.path` (one `sys.path.insert` of `Path(__file__).resolve().parent.parent / "scripts"`).

```python
def test_table_location_is_the_table_subdirectory():
    assert layout.table_location("ch-aerodromes") == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table")

def test_table_location_accepts_a_local_rehearsal_root():
    assert layout.table_location("ch-aerodromes", root="http://127.0.0.1:8123") == (
        "http://127.0.0.1:8123/standalone/ch-aerodromes/table")

def test_table_prefix_is_the_s3_view_of_the_same_path():
    assert layout.table_prefix("airports-edits") == (
        "s3://portolan-mirrors/iceberg-testbed/standalone/airports-edits/table")

def test_collection_path_sits_beside_the_table():
    assert layout.collection_path("airports-edits") == "standalone/airports-edits/collection.json"

def test_every_table_is_in_one_group_named_standalone():
    assert {layout.group_of(n) for n in layout.table_names()} == {"standalone"}
    assert len(layout.table_names()) == 13

def test_is_versioned_comes_from_the_flag_not_the_group_name():
    assert layout.is_versioned("mangrove-extent-annual") is True
    assert layout.is_versioned("ch-aerodromes") is False
    assert layout.history_keyword("ch-aerodromes") == "single-snapshot"

def test_unknown_table_names_itself_in_the_error():
    with pytest.raises(SystemExit, match="no-such-table"):
        layout.entry("no-such-table")

def test_update_expected_merges_without_dropping_other_tables(tmp_path, monkeypatch):
    # two successive updates; both tables present, snapshot rows intact
```

For the last test, monkeypatch `layout.expected_path` to a `tmp_path` file.

- [ ] **Step 3: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest python -m pytest tests/test_layout.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'layout'`.

- [ ] **Step 4: Implement `scripts/layout.py` to the Interfaces block above**

Pure stdlib (`json`, `pathlib`, `argparse`, `functools.cache`). No DuckDB, no fastavro — every other script imports it, so it must stay cheap. It must never derive history from the group name.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run --no-project --with pytest python -m pytest tests/test_layout.py -q`
Expected: PASS, 8 passed.

- [ ] **Step 6: Commit**

```bash
git add scripts/layout.py scripts/tables.json tests/
git commit -m "feat: derive every published path from scripts/layout.py"
```

---

## Task 2: `scripts/range_server.py` — drop the cross-repo import

**Files:**
- Create: `scripts/range_server.py`
- Modify: `scripts/finalize.py` (delete `SERVE_PY_DIR`, `_handler_class`, `_free_port`, `range_server`; import from the new module), `scripts/dryrun_live.py` (delete the `sys.path.insert` of `/Users/cholmes/repos/cng-map-widgets` and `import serve`)
- Create: `tests/test_range_server.py`

**Interfaces:**
- Consumes: nothing.
- Produces, in `scripts/range_server.py`:
  - `class RangeRequestHandler(http.server.SimpleHTTPRequestHandler)` — answers a single `Range: bytes=a-b` with `206`, a correct `Content-Range` and `Content-Length`; answers an unsatisfiable range with `416`; always sends `Accept-Ranges: bytes`, `Access-Control-Allow-Origin: *`, `Access-Control-Expose-Headers: *`, `Cache-Control: no-cache`; logs nothing.
  - `free_port() -> int`
  - `serve(directory: Path, port: int | None = None) -> contextlib.AbstractContextManager[str]` — context manager yielding `f"http://127.0.0.1:{port}"`, serving `directory` via the handler's `directory=` keyword. It must **not** `os.chdir`; the current code does, and a test or a parallel reader in the same process sees the wrong cwd.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_range_request_is_answered_with_206_and_only_those_bytes(tmp_path):
    # 1000 bytes of os.urandom written to tmp_path/"blob.bin"; Range: bytes=10-19
    # asserts status 206, body == raw[10:20], Content-Range == "bytes 10-19/1000"

def test_a_plain_get_is_answered_with_200_and_the_whole_file(tmp_path):
    # asserts status 200, len(body) == 1000, headers["Accept-Ranges"] == "bytes"

def test_an_unsatisfiable_range_is_answered_with_416(tmp_path):
    # Range: bytes=5000-6000 -> status 416

def test_every_response_carries_a_permissive_cors_header(tmp_path):
    # headers["Access-Control-Allow-Origin"] == "*"

def test_serve_does_not_change_the_working_directory(tmp_path):
    before = Path.cwd()
    with range_server.serve(tmp_path):
        assert Path.cwd() == before
```

Use `urllib.request` against the yielded base URL.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest python -m pytest tests/test_range_server.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'range_server'`.

- [ ] **Step 3: Implement `scripts/range_server.py`**

Override `send_head` to parse the `Range` header and return a bounded file object, or fall through to the parent for a plain GET. Single range only — that is all DuckDB's httpfs and hyparquet ask for. `serve` runs a `http.server.ThreadingHTTPServer` on a daemon thread and shuts it down in `finally`.

- [ ] **Step 4: Rewire `finalize.py` and `dryrun_live.py`**

`finalize.py`: `from range_server import free_port, serve`, and use `with serve(BUILD) as base:` in the rehearsal. `dryrun_live.py`: `from range_server import RangeRequestHandler` in place of `serve.RangeRequestHandler`, and drop both `sys.path.insert` lines that point outside this repository.

- [ ] **Step 5: Run the tests and grep for the old dependency**

Run: `uv run --no-project --with pytest python -m pytest tests/ -q && grep -rn "cng-map-widgets" scripts/`
Expected: PASS, 13 passed; the grep prints nothing and exits 1.

- [ ] **Step 6: Commit**

```bash
git add scripts/range_server.py scripts/finalize.py scripts/dryrun_live.py tests/test_range_server.py
git commit -m "feat: serve the local rehearsal from scripts/range_server.py"
```

---

## Task 3: `scripts/publish.py` — upload order, content types, compare

**Files:**
- Create: `scripts/publish.py`
- Modify: `scripts/append_live.py:300-305` (its own `ordered` list), `scripts/append_live.py:342-354` (its `aws s3 cp` loop), `scripts/append_live.py:55` (`S3_ROOT`), `scripts/append_live.py:407` (the collection path), `scripts/append_live.py:466-468` (the published root)
- Create: `tests/test_publish.py`

**Interfaces:**
- Consumes: `layout.table_prefix`, `layout.table_location`, `layout.collection_path`, `layout.table_names`, `layout.build_dir`, `layout.s3_root`, `layout.published_root`.
- Produces, in `scripts/publish.py`:
  - `CONTENT_TYPES: dict[str, str]` — `{".json": "application/json", ".avro": "application/octet-stream", ".parquet": "application/octet-stream", ".puffin": "application/octet-stream"}`.
  - `content_type(path: Path | str) -> str` — `text/plain` for a file named `version-hint.text`; otherwise `CONTENT_TYPES` by suffix; `application/octet-stream` for anything else.
  - `AWS_ENV: dict[str, str]` — `{"AWS_REQUEST_CHECKSUM_CALCULATION": "when_required", "AWS_RESPONSE_CHECKSUM_VALIDATION": "when_required"}`.
  - `upload_order(paths: Iterable[Path], table_dir: Path) -> list[Path]` — sorts into four tiers by the path relative to `table_dir`, alphabetically within a tier: `data/**` (0), `metadata/*.avro` (1), `metadata/*.metadata.json` (2), `metadata/version-hint.text` (3). Anything else sorts at tier 0 — a table's location holds nothing else, and a surprise file must not land after the hint.
  - `upload_files(paths: list[Path], *, table_dir: Path, prefix: str, dry_run: bool = False) -> list[str]` — uploads in `upload_order`, one `aws s3 cp --content-type <t>` per file with `AWS_ENV` merged into the environment, and returns the destination keys in the order used. Never deletes.
  - `upload_table(name: str, *, dry_run: bool = False) -> list[str]` — every file under `layout.build_dir(name)` to `layout.table_prefix(name)`.
  - `upload_stac(*, dry_run: bool = False) -> list[str]` — `catalog.json`, `standalone/catalog.json` and every `standalone/*/collection.json`, each with `--content-type application/json`.
  - `remote_objects(prefix: str) -> dict[str, tuple[int, str | None]]` — `{key_relative_to_prefix: (size, md5_or_None)}` from `aws s3api list-objects-v2`. An ETag containing `-` is a multipart ETag and is **not** an MD5: return `None` for it.
  - `compare_table(name: str, *, legacy: bool = False) -> list[str]` — one human-readable line per difference between `layout.build_dir(name)` and the objects under `layout.table_prefix(name)` (or `layout.legacy_table_prefix(name)` when `legacy`): missing remotely, size differs, MD5 differs. A `None` MD5 compares by size only. Extra remote objects are reported but are not failures.
  - CLI: `--table NAME`, `--all`, `--stac`, `--compare`, `--legacy`, `--dry-run`. Exit status 1 if any comparison produced a difference.

- [ ] **Step 1: Write the failing tests**

```python
def test_version_hint_is_uploaded_last_and_data_first(tmp_path):
    # files: data/a.parquet, data/b.puffin, metadata/snap-1.avro,
    #        metadata/v2.metadata.json, metadata/version-hint.text (shuffled)
    rel = [str(p.relative_to(tmp_path)) for p in publish.upload_order(paths, tmp_path)]
    assert rel == ["data/a.parquet", "data/b.puffin", "metadata/snap-1.avro",
                   "metadata/v2.metadata.json", "metadata/version-hint.text"]

def test_a_uuid_named_metadata_json_still_sorts_before_the_hint(tmp_path):
    # metadata/70be7d33-....metadata.json and metadata/version-hint.text

def test_content_types_match_the_spec():
    assert publish.content_type(Path("a/version-hint.text")) == "text/plain"
    assert publish.content_type(Path("a/collection.json")) == "application/json"
    for suffix in (".avro", ".parquet", ".puffin"):
        assert publish.content_type(Path("a/x" + suffix)) == "application/octet-stream"

def test_a_multipart_etag_is_not_treated_as_a_checksum(monkeypatch):
    # list-objects-v2 stub returns ETag '"56edf983bdecabfdcf2bb0a45bec5fdd-8"'
    assert publish.remote_objects("s3://b/p")["data/big.parquet"][1] is None

def test_compare_passes_on_a_multipart_object_whose_size_matches(tmp_path, monkeypatch):
    # a 100-byte local file, remote size 100, multipart ETag -> no differences

def test_compare_reports_a_size_difference_naming_the_key(tmp_path, monkeypatch):
    # remote size 99 -> one line containing "data/big.parquet"

def test_upload_files_sets_a_content_type_on_every_object(tmp_path, monkeypatch):
    # capture subprocess.run argv; every call contains "--content-type"
    # and the destination keys are in upload_order

def test_upload_never_issues_a_delete(tmp_path, monkeypatch):
    # no captured argv contains "rm" or "--delete"
```

Stub the AWS calls by monkeypatching `subprocess.run` in the `publish` module.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest python -m pytest tests/test_publish.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'publish'`.

- [ ] **Step 3: Implement `scripts/publish.py`**

One `aws s3 cp` per file rather than `aws s3 sync`: the order is load-bearing and `sync` does not promise one. MD5 of a local file is read in 1 MiB chunks so a 67 MB Parquet file does not land in memory whole.

The design asks for the headers of the objects published today to be read first and anything deliberate matched. That was done on 2026-12-08: the gateway stamps `cache-control: no-cache, no-transform` on **every** object, including `.avro` and `.parquet`, so there is no per-object cache header to preserve — not on the root `catalog.json` either. `.json` is served `application/json` and `version-hint.text` `text/plain`, which the map above keeps. The binary files are served `binary/octet-stream`, which is the AWS CLI's fallback guess rather than a choice; the design pins `application/octet-stream`, so the new objects will differ from the old ones in that one header. That is intended — do not reproduce `binary/octet-stream`.

- [ ] **Step 4: Rewire `append_live.py` onto it**

Replace its hand-built `ordered` list with `publish.upload_order(new_files, table_dir)`, and its `aws s3 cp` loop with `publish.upload_files(ordered, table_dir=table_dir, prefix=layout.table_prefix(name))`. Delete the module-level `S3_ROOT`. In `update_collection`, replace `REPO / "versioned" / name / "collection.json"` with `REPO / layout.collection_path(name)`. In `main`, replace the published-root default with `layout.table_location(args.config)`.

- [ ] **Step 5: Run the whole suite**

Run: `uv run --no-project --with pytest python -m pytest tests/ -q`
Expected: PASS, 21 passed.

- [ ] **Step 6: Commit**

```bash
git add scripts/publish.py scripts/append_live.py tests/test_publish.py
git commit -m "feat: publish tables and STAC with scripts/publish.py"
```

---

## Task 4: `build_catalog.py` on layout, with the live-collection move

**Files:**
- Modify: `scripts/build_catalog.py:30-33` (constants), `:70-75` (`local_path`), `:224` (`metadata_url`), `:270` (keywords), `:411` (`collection_path`), `:434-457` (group catalogs), `:494` (TABLES.md link), `:501` (summary); plus the new `relocate_live_collection` and the `expected.json` write
- Create: `tests/test_build_catalog.py`

**Interfaces:**
- Consumes: Task 1's `layout` module in full.
- Produces, in `scripts/build_catalog.py`:
  - `relocate_live_collection(doc: dict, name: str) -> dict` — a new dict. Changes exactly four things: `iceberg:metadata_location` and `assets.iceberg.href` to `f"{layout.table_location(name)}/metadata/{basename}"` where `basename` is the final path segment of the incoming `iceberg:metadata_location`; `keywords` to `[layout.group_of(name), layout.history_keyword(name), *entry["keywords"]]`; and the `parent` link's `title` to the group's title. It must leave `description`, `table:row_count`, `extent`, `iceberg:current_snapshot_id` and every other key byte-identical.
  - `local_path(table_dir: Path, name: str, uri: str) -> Path` — unchanged signature, new body: the prefix comes from the table's own current `metadata["location"]`, not from config, so the function works before and after relocation.
  - `committed_collection(name: str) -> Path | None` — where the collection is in the working tree today: `HERE / layout.collection_path(name)` if that file exists; otherwise the single match of `HERE.glob(f"*/{name}/collection.json")`, ignoring `build`, `scripts`, `docs`, `tests` and `node_modules`; `None` if there is no match; `SystemExit` naming both paths if there is more than one. The live branch reads the document from here and writes it to the new path, so the first run after the regroup finds the collection still sitting in `versioned/`.

- [ ] **Step 1: Write the failing tests**

```python
def test_relocating_a_live_collection_keeps_what_the_append_job_wrote():
    doc = {...}   # the committed firms-detections-live collection, trimmed:
                  # iceberg:metadata_location under .../tables/firms-detections-live/,
                  # description ending in "**Live.** 4 snapshots, 1,234,567 rows, ...",
                  # table:row_count 1234567, keywords ["versioned", "snapshots", ...],
                  # extent.temporal.interval [["2026-11-01T00:00:00Z", "2026-12-07T05:00:00Z"]]
    out = build_catalog.relocate_live_collection(doc, "firms-detections-live")
    assert out["iceberg:metadata_location"] == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/"
        "standalone/firms-detections-live/table/metadata/v4.metadata.json")
    assert out["assets"]["iceberg"]["href"] == out["iceberg:metadata_location"]
    assert out["keywords"][:2] == ["standalone", "versioned"]
    assert out["description"] == doc["description"]
    assert out["table:row_count"] == 1234567
    assert out["extent"] == doc["extent"]
    assert out["iceberg:current_snapshot_id"] == doc["iceberg:current_snapshot_id"]

def test_the_live_collection_is_not_reseeded():
    # the moved doc's description still contains "**Live.**" exactly once
    # and does not contain "seeded (no append yet)"

def test_a_uuid_named_metadata_file_survives_the_move():
    # incoming .../tables/ch-aerodromes/metadata/70be7d33-....metadata.json
    # -> .../standalone/ch-aerodromes/table/metadata/70be7d33-....metadata.json

def test_a_live_collection_still_in_its_old_group_folder_is_found(tmp_path, monkeypatch):
    # HERE -> tmp_path holding only versioned/firms-detections-live/collection.json
    assert build_catalog.committed_collection("firms-detections-live") == (
        tmp_path / "versioned" / "firms-detections-live" / "collection.json")

def test_a_collection_present_in_two_folders_is_an_error(tmp_path, monkeypatch):
    # the same name under versioned/ and single-snapshot/, none under standalone/
    with pytest.raises(SystemExit, match="firms-detections-live"):
        ...

def test_local_path_maps_a_uri_back_using_the_tables_own_location(tmp_path):
    # a metadata/v1.metadata.json whose location is http://127.0.0.1:9/standalone/t/table
    # resolves .../table/data/x.parquet to tmp_path/"data"/"x.parquet"

def test_local_path_rejects_a_uri_outside_the_tables_location(tmp_path):
    with pytest.raises(SystemExit):
        ...
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests/test_build_catalog.py -q`
Expected: FAIL, `AttributeError: module 'build_catalog' has no attribute 'relocate_live_collection'`.

- [ ] **Step 3: Implement the changes in `build_catalog.py`**

- Replace `CONFIG`/`ROOT`/`TABLES` with `layout` calls; keep `HERE`.
- `metadata_url` becomes `f"{layout.table_location(name)}/metadata/{facts['metadata_name']}"`.
- `keywords` becomes `[layout.group_of(name), layout.history_keyword(name), *entry["keywords"]]`.
- `collection_path` becomes `HERE / layout.collection_path(entry["name"])`.
- The live branch reads the document from `committed_collection(name)`, calls `relocate_live_collection(doc, name)` and writes the result to `HERE / layout.collection_path(name)` if the path or the content changed, replacing today's "leave it exactly as committed"; it still reports the row count and snapshot count from the committed document, never from a local build.
- After the loop, write `layout.update_expected(name, rows=..., snapshots=[...])` for every table it measured, with one snapshot entry per snapshot it can name: for a table with a local `<name>.snapshots.json`, every snapshot from that file; otherwise one entry, `{"snapshot_id": str(current-snapshot-id), "rows": rows}`. A live table's entry is left to whatever `finalize.py` or the append job last wrote.
- After measuring a table, print one `::warning`-style line if its local `metadata["location"]` differs from `layout.table_location(name)` — the STAC it just wrote names a location the local bytes do not yet claim. Warn; do not fail. That is the normal state between Tasks 8 and 12.
- The group-catalog loop and the TABLES.md `Group` column come from `layout.group_of`; the group catalog id stays `f"iceberg-testbed-{group}"`, giving `iceberg-testbed-standalone`.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests/ -q`
Expected: PASS, every test in `tests/`. (The running totals quoted in later tasks are approximate; what matters is that nothing fails.)

- [ ] **Step 5: Commit**

```bash
git add scripts/build_catalog.py tests/test_build_catalog.py
git commit -m "feat: generate STAC into standalone/<name>/ and move a live collection"
```

---

## Task 5: `scripts/readback.py` and `scripts/expected.json`

**Files:**
- Create: `scripts/readback.py`
- Create: `tests/test_readback.py`
- Superseded, left in place: `build/readback.py`, `build/readback_versioned.py`. They are untracked, so deleting them cannot be undone; they are the owner's to remove.

**Interfaces:**
- Consumes: `layout.read_expected`, `layout.collection_path`, `layout.table_names`.
- Produces, in `scripts/readback.py`:
  - `expectation(name: str, expected: dict) -> dict` — the table's entry; `SystemExit` naming the table if it is absent.
  - `geometry_column(collection: dict) -> str` — `collection["table:primary_geometry"]`; `SystemExit` naming the collection id if absent.
  - `check_table(con, name: str, *, expected: dict) -> list[str]` — reads the committed collection for `iceberg:metadata_location`, lists `iceberg_snapshots(url)`, and for each snapshot runs one `iceberg_scan` counting rows and null geometries. Returns one line per failure: a row count that differs from the expectation for that snapshot id, a snapshot id with no expectation, an expected snapshot id the table does not have, or any null geometry.
  - `main(argv: list[str] | None = None) -> int` — `python scripts/readback.py [NAME ...]`, default every table. Prints one line per snapshot with rows, expected and OK/MISMATCH, then a summary. Exit 1 if any line failed.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_table_missing_from_expected_json_fails_by_name():
    with pytest.raises(SystemExit, match="ch-aerodromes"):
        readback.expectation("ch-aerodromes", {"tables": {}})

def test_a_collection_without_a_primary_geometry_fails_by_id():
    with pytest.raises(SystemExit, match="sandy-parcels"):
        readback.geometry_column({"id": "sandy-parcels"})

def test_every_table_in_tables_json_has_an_expectation():
    expected = layout.read_expected()
    assert sorted(expected["tables"]) == sorted(layout.table_names())

def test_every_expectation_has_at_least_one_snapshot_with_a_row_count():
    # each entry: rows is an int >= 0 and snapshots is a non-empty list of
    # {"snapshot_id": str, "rows": int}

def test_the_versioned_tables_have_the_snapshot_counts_the_build_recorded():
    e = layout.read_expected()["tables"]
    assert len(e["airports-edits"]["snapshots"]) == 6
    assert len(e["mangrove-extent-annual"]["snapshots"]) == 3
    assert e["airports-edits"]["snapshots"][-1]["rows"] == 2290
```

The last three tests are the reason `expected.json` is committed: they fail on a clean checkout until it exists.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest python -m pytest tests/test_readback.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'readback'`.

- [ ] **Step 3: Implement `scripts/readback.py`, then seed `scripts/expected.json`**

Seed it from the facts already on disk — `build/summary.json` for per-table rows and `build/tables/*.snapshots.json` for per-snapshot rows — with a one-off call to `layout.update_expected` per table, run from a REPL or a throwaway script. From here on the file is maintained by `build_catalog.py`, `finalize.py` and the append job; nothing hand-edits it.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run --no-project --with pytest python -m pytest tests/test_readback.py -q`
Expected: PASS, 6 passed.

- [ ] **Step 5: Commit**

```bash
git add scripts/readback.py scripts/expected.json tests/test_readback.py
git commit -m "feat: track the HTTPS readback and the row counts it checks"
```

---

## Task 6: `finalize.py`, `dryrun_live.py` and `convert.sh` on layout

**Files:**
- Modify: `scripts/finalize.py:38-41` (constants), `:88-94` (`current_metadata`), `:154-158` (rehearsal root), `:178-183` (final relocation and verify), `:239-241` (`metadata_versions`), `:254-270` (`main`); plus the `expected.json` write
- Modify: `scripts/dryrun_live.py:36-42` (paths), `:127-137` (the published stand-in)
- Modify: `scripts/convert.sh:10` (default `ROOT`), `:22` (`--location`)
- Create: `tests/test_finalize.py`

**Interfaces:**
- Consumes: `layout` (Task 1), `range_server.serve` and `range_server.free_port` (Task 2), `layout.update_expected` (Task 1).
- Produces, in `scripts/finalize.py`:
  - `current_metadata(table_dir: Path) -> tuple[str, dict]` — resolves `metadata/version-hint.text` against both `f"{hint}.metadata.json"` and `f"v{hint}.metadata.json"`; with no hint, the highest `v<N>.metadata.json` by integer `N`, else the newest `*.metadata.json` by mtime. This is what lets the ten `<uuid>.metadata.json` tables through.
  - `metadata_versions(table_dir: Path) -> list[str]` — every `*.metadata.json` name, `v<N>` sorted numerically first and the rest alphabetically after.
  - CLI: positional names, `--all` (every table with a local `metadata/` directory — all 13), `--versioned` (only those `layout.is_versioned` reports, which is what `--all` used to mean).

- [ ] **Step 1: Write the failing tests**

```python
def test_current_metadata_resolves_a_uuid_hint_with_no_newline(tmp_path):
    # metadata/version-hint.text == "70be7d33-0674-4262-b65f-a35d66842364" (no \n)
    # and metadata/70be7d33-....metadata.json present
    name, _ = finalize.current_metadata(tmp_path)
    assert name == "70be7d33-0674-4262-b65f-a35d66842364.metadata.json"

def test_current_metadata_resolves_a_numeric_hint_to_the_v_prefixed_file(tmp_path):
    # version-hint.text == "10\n", v1..v10 present -> "v10.metadata.json"

def test_current_metadata_prefers_v10_over_v9_without_a_hint(tmp_path):
    # no version-hint.text; lexical sort would pick v9

def test_metadata_versions_sorts_numerically(tmp_path):
    assert finalize.metadata_versions(tmp_path)[:3] == [
        "v1.metadata.json", "v2.metadata.json", "v10.metadata.json"]
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests/test_finalize.py -q`
Expected: FAIL on the UUID case with `IndexError` from the `v*.metadata.json` glob.

- [ ] **Step 3: Implement the changes**

`finalize.py`: delete `FINAL_ROOT`. The rehearsal root becomes `layout.table_location(name, root=f"http://127.0.0.1:{port}")`, which means the served tree must have the shape `standalone/<name>/table`. Build it as `build/rehearsal/standalone/<name>/table`, a symlink to `../../../tables/<name>` created by `finalize.py` and left in place (`build/` is gitignored), and serve `build/rehearsal` with `range_server.serve`. The final relocation becomes `layout.table_location(name)` and `verify(..., expect_root=layout.table_location(name))`. After writing `<name>.snapshots.json`, also call `layout.update_expected(name, rows=<last snapshot's rows>, snapshots=[{"snapshot_id": s["snapshot_id"], "rows": s["rows"]} for s in snapshots])`.

`dryrun_live.py`: the published stand-in becomes `PUB / "standalone" / NAME / "table"` and the root `layout.table_location(NAME, root=f"http://127.0.0.1:{port}")`.

`convert.sh`: default `ROOT` becomes `https://data.source.coop/portolan-mirrors/iceberg-testbed` and `--location` becomes `"$ROOT/standalone/$name/table"`. One comment line says this is the one place the shape is duplicated and why (`convert.sh` runs `gpio` from another checkout and has no Python of its own).

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests/ -q`
Expected: PASS, 36 passed.

- [ ] **Step 5: Commit**

```bash
git add scripts/finalize.py scripts/dryrun_live.py scripts/convert.sh tests/test_finalize.py
git commit -m "feat: finalize and rehearse against the colocated layout"
```

---

## Task 7: `append-live.yml` on the new prefixes

**Files:**
- Modify: `.github/workflows/append-live.yml:87` (preflight listing), `:102-108` (publish the collection), `:110-125` (commit it back)
- Modify: `scripts/append_live.py` (`update_collection`, around `:399`, and its caller)
- Create: `tests/test_append_live.py`

**Interfaces:**
- Consumes: `layout.collection_path`, `layout.table_prefix`, `layout.read_expected`, `layout.update_expected`, `publish.content_type` (Tasks 1 and 3).
- Produces: a `COLLECTION` environment variable in the workflow, set once to `standalone/firms-detections-live/collection.json`, used by the publish, `git diff`, `git add` and `git commit` steps.
- Produces, in `scripts/append_live.py`: `record_expected(name: str, *, snapshot_id: str, total_rows: int) -> None` — appends `{"snapshot_id": snapshot_id, "rows": total_rows}` to the table's existing snapshot list from `layout.read_expected()` and writes it back with `layout.update_expected(name, rows=total_rows, snapshots=...)`. Called wherever `update_collection` is called, so the collection and the expectation change in the same run. Without it the tracked readback reports an unexpected snapshot after every daily append.

- [ ] **Step 1: Write the failing test**

```python
def test_append_refuses_a_published_root_the_metadata_does_not_claim(monkeypatch, tmp_path):
    # stub append_live.fetch: version-hint.text -> "1", v1.metadata.json -> a document
    # whose "location" is .../tables/firms-detections-live
    with pytest.raises(SystemExit, match="refusing"):
        append_live.append(cfg, published_root=layout.table_location("firms-detections-live"),
                           stage=tmp_path, upload=False)

def test_the_workflow_names_the_standalone_collection_path():
    text = Path(".github/workflows/append-live.yml").read_text()
    assert "standalone/firms-detections-live/collection.json" in text
    assert "versioned/" not in text and "/tables/" not in text

def test_the_workflow_commits_the_expectations_with_the_collection():
    text = Path(".github/workflows/append-live.yml").read_text()
    assert "scripts/expected.json" in text

def test_an_append_adds_one_expected_snapshot_and_keeps_the_earlier_ones(tmp_path, monkeypatch):
    # expected.json (monkeypatched path) starts with one snapshot {"snapshot_id": "1", "rows": 281201}
    append_live.record_expected("firms-detections-live", snapshot_id="2", total_rows=953577)
    e = layout.read_expected()["tables"]["firms-detections-live"]
    assert e["rows"] == 953577
    assert e["snapshots"] == [{"snapshot_id": "1", "rows": 281201},
                              {"snapshot_id": "2", "rows": 953577}]
```

The first test is Review Focus item 4: it proves the guard fires before any append, which is what keeps a mid-migration run from writing to the wrong place.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests/test_append_live.py -q`
Expected: FAIL on the second test — the workflow still says `versioned/$TABLE`.

- [ ] **Step 3: Edit the workflow**

Add `COLLECTION: standalone/firms-detections-live/collection.json` to `env`. The preflight read becomes `aws s3 ls "$S3_ROOT/standalone/" >/dev/null`. The publish step becomes `aws s3 cp "$COLLECTION" "$S3_ROOT/$COLLECTION" --content-type application/json`. The commit-back step uses `$COLLECTION scripts/expected.json` in `git diff` and `git add`, so the expectation is committed in the same commit as the collection. In `append_live.py`, add `record_expected` and call it beside `update_collection`. Leave `AWS_ENDPOINT_URL_S3`, the checksum variables, `environment: source-coop`, the concurrency group and the pinned action SHAs exactly as they are.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests/ -q`
Expected: PASS, 38 passed.

- [ ] **Step 5: Commit**

```bash
git add .github/workflows/append-live.yml tests/test_append_live.py
git commit -m "fix(ci): append to the colocated table location"
```

---

## Task 8: README — the layout rule

**Files:**
- Modify: `README.md:54-62` (the "How it is organized" table), `:65`, `:80` (the group headings), `:140-180` (the build commands), `:214-224` (the checking section)

**Interfaces:**
- Consumes: nothing. Produces nothing code depends on.

- [ ] **Step 1: Rewrite the organization section**

The group table becomes two rows: `standalone` (13 tables) and the external fixtures link. The `Written by` column keeps both writers in one cell. Fold today's `### Single snapshot` and `### Versioned` headings into `### The tables` and `### The versioned tables`, which describe the history, not the folder.

- [ ] **Step 2: Add a short "Where the data lives" section**

Three paragraphs, no more, stating the rule others will copy: a collection folder holds its `collection.json` and its table under `table/`; `table/` exists because a table owns everything under its `location` and a maintenance job such as Spark's `remove_orphan_files` deletes files there that the metadata does not reference; a published collection path is therefore permanent, because the path is written into every manifest of its table. Show the tree from the design's "The layout" section.

- [ ] **Step 3: Update the commands**

`scripts/publish.py` and `scripts/readback.py` appear in the build and checking sections; `build/readback*.py` no longer exists. `finalize.py --all` now means all 13; `--versioned` is the old meaning.

- [ ] **Step 4: Check the repo-relative links**

Run: `grep -on "](single-snapshot\|](versioned\|](build/readback" README.md`
Expected: prints nothing. `standalone/catalog.json` does not exist until Task 15; link to it anyway, and note in the commit message that the target arrives with the regenerated tree.

- [ ] **Step 5: Commit**

```bash
git add README.md
git commit -m "docs: state the colocated layout rule and why table/ exists"
```

---

# The migration

Tasks 9 to 19 run the design's numbered steps 0 to 10, in order, on branch `colocated-layout`. Each is safe to stop after. Every command below assumes `cd /Users/cholmes/repos/iceberg-testbed`, `export AWS_PROFILE=source-coop-svc`, `export AWS_REQUEST_CHECKSUM_CALCULATION=when_required`, `export AWS_RESPONSE_CHECKSUM_VALIDATION=when_required`, and never `--endpoint-url`.

**Two rules for the executor:**

1. **Uploading to the new prefixes is additive.** Proceed without asking.
2. **Deleting anything the executor did not just create is destructive.** Task 18 deletes `tables/`, `single-snapshot/` and `versioned/` from the bucket. It must list the keys, report the count, and **STOP for the owner's explicit confirmation** before any `aws s3 rm`. The throwaway prefix in Task 9 is exempt only because the executor creates it in the same task; a pre-existing probe prefix is not exempt.

---

## Task 9: Step 0 — prove the gateway and the local copies

- [ ] **Step 1: Upload one large file to its new prefix and read it back**

```bash
F=build/tables/unosat-pakistan-flood-2025/data/01a23de0-6c51-73b8-9979-9e1ebb533f48.parquet
aws s3 cp "$F" "$(python scripts/layout.py --prefix unosat-pakistan-flood-2025)/data/$(basename "$F")" \
  --content-type application/octet-stream
curl -sI "$(python scripts/layout.py --location unosat-pakistan-flood-2025)/data/$(basename "$F")" \
  | grep -iE '^(HTTP|content-length|content-type|etag)'
```

Expected: `HTTP/2 200`, `content-length: 58875470` matching `stat -f%z "$F"`, `content-type: application/octet-stream`, and an ETag ending in `-8` or similar, which is the multipart marker. Multipart is already known to work through this gateway — the 19 large files published today all carry `-N` ETags — so this is confirmation, and it also seeds the first object under a new prefix. If it fails, stop: `publish.py` needs a single-part path (`aws configure set s3.multipart_threshold 5GB`) and this plan needs revising.

- [ ] **Step 2: Confirm how deletion behaves, on a prefix created here**

```bash
P=s3://portolan-mirrors/iceberg-testbed/_probe-delete-2026-12-08
printf 'probe\n' > /tmp/probe.txt
aws s3 cp /tmp/probe.txt "$P/a.txt"; aws s3 cp /tmp/probe.txt "$P/b/c.txt"
aws s3 ls --recursive "$P/"
aws s3 rm --recursive "$P/"
aws s3 ls --recursive "$P/"
```

Expected: the first listing shows two keys, the `rm` prints two `delete:` lines, the second listing prints nothing. Record whether `--recursive` worked; if it did not, Task 18 loops over `aws s3api list-objects-v2` keys with `aws s3api delete-object`.

- [ ] **Step 3: Compare every local file against the object published today**

```bash
uv run --no-project python scripts/publish.py --compare --all --legacy
```

Expected: exit 0 and no differences across 13 tables. The local build held 174 table files on 2026-12-08; the one difference that is expected and explained is `firms-detections-live` if the append job has run since, which Task 11 resolves by downloading. **Any other difference stops the migration until it is explained** — the local copies date from 2026-12-03/04. Note that for the 19 multipart objects the comparison is by size alone (Review Focus item 3); say so in the output line.

- [ ] **Step 4: Record the result**

No commit. Paste the three outputs into the task's report, including the large file's ETag and the file/difference counts.

---

## Task 10: Step 1 — pause the daily append

- [ ] **Step 1: Disable the workflow**

```bash
gh workflow disable append-live.yml
gh workflow list --all | grep -i append
```

Expected: the list shows `Append to the live table  disabled_manually`. If a run is in flight (`gh run list --workflow=append-live.yml --limit 3`), let it finish before continuing — disabling does not cancel it.

- [ ] **Step 2: Bring the branch up to date with `main`**

The append job has been working since 2026-12-08 and commits `versioned/firms-detections-live/collection.json` to `main` after each append. The branch must carry the latest copy before Task 15 moves it, or the moved collection describes a snapshot the table has left behind.

```bash
git fetch origin
git merge --no-edit origin/main
git log --oneline -3 -- versioned/firms-detections-live/collection.json
```

Expected: a clean merge (the branch has not touched `versioned/` yet), or `Already up to date`. From here until Task 17 nothing else writes to `main`.

---

## Task 11: Step 2 — refresh the local copy of the live table, and tidy `build/tables/`

- [ ] **Step 1: Download every published file of the live table**

```bash
aws s3 sync s3://portolan-mirrors/iceberg-testbed/tables/firms-detections-live \
  build/tables/firms-detections-live
cat build/tables/firms-detections-live/metadata/version-hint.text
ls build/tables/firms-detections-live/metadata/*.metadata.json | wc -l
```

Expected: the hint and the metadata count agree (hint `N`, `N` files `v1`…`vN`). No `--delete`: the local copy must not lose a file the bucket has not got.

- [ ] **Step 2: Confirm the local copy matches the bucket exactly**

```bash
uv run --no-project python scripts/publish.py --compare --table firms-detections-live --legacy
```

Expected: exit 0, no differences.

- [ ] **Step 3: Remove the stray build directories**

```bash
rm -rf build/tables/t1 build/tables/probe
```

`build/` is gitignored, so there is nothing to commit. Expected: `ls build/tables/` shows 13 table directories and the `*.build.json` / `*.snapshots.json` sidecars, nothing else.

---

## Task 12: Step 3 — relocate all 13 local tables

- [ ] **Step 1: Relocate**

```bash
for n in $(python scripts/layout.py --names); do
  uv run --no-project --with fastavro python scripts/relocate.py \
    "build/tables/$n" "$(python scripts/layout.py --location "$n")" || echo "FAILED $n"
done
```

Expected: 13 blocks, each printing the old root under `/tables/` and the new one under `/standalone/<name>/table`, with non-zero `metadata_json` and `manifests` counts; no `FAILED` line. `relocate.py` already handles a `<uuid>.metadata.json` table: its `plain` branch at `scripts/relocate.py:112` covers the ten that `gpio convert iceberg` wrote. If any of them reports `no *.metadata.json`, fix `relocate.py` before continuing.

- [ ] **Step 2: Verify no path escaped**

```bash
for n in $(python scripts/layout.py --names); do
  uv run --no-project --with fastavro python scripts/relocate.py --verify "build/tables/$n" \
    --expect-root "$(python scripts/layout.py --location "$n")"
done
```

Expected: 13 lines `OK build/tables/<name>: no file:// in any metadata.json, manifest, manifest list or Puffin footer`, and no `outside root` problems. This is where a Puffin footer or a restated `manifest_length` would show up.

- [ ] **Step 3: Confirm no table file carries the `testbed` namespace**

The design leaves namespaces to the catalog project on the grounds that `iceberg:table_id` is only a label in the STAC document and in `tables.json`, never written into a table's files. Confirm that, so a later namespace change is known to cost no relocation:

```bash
grep -ralE 'testbed\.[a-z0-9_]+|"testbed"' build/tables/*/metadata build/tables/*/data
```

The pattern looks for the namespace as `testbed.<table>` or as a quoted value. A bare `testbed` would match every file, because the published URL contains `iceberg-testbed/`.

Expected: prints nothing. If it prints a file, say which and stop — the claim in the design is wrong and the namespace question moves into this change.

---

## Task 13: Step 4 — rehearse locally over real HTTP

- [ ] **Step 1: Finalize every table**

```bash
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/finalize.py --all
```

Expected: for each of the 13, a dress-rehearsal block reading every snapshot at `http://127.0.0.1:<port>/standalone/<name>/table` with `invalid_geom=0`, an over-HTTP bbox, a final relocation back to the https location, `OK build/tables/<name>`, and `wrote build/tables/<name>.snapshots.json`. Row counts must match `scripts/expected.json`: `airports-edits` 6 snapshots ending at 2,290 rows; `mangrove-extent-annual` 3 ending at 1,551,714; `firms-detections-live` however many the refreshed copy has. 13 `.snapshots.json` files exist afterwards, where there were 3.

- [ ] **Step 2: Rehearse the live append loop end to end**

```bash
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/dryrun_live.py
```

Expected: `ALL DRY RUNS PASSED`, with the published stand-in at `.../standalone/firms-detections-live/table` and the third run reporting the no-op.

- [ ] **Step 3: Commit the refreshed expectations**

```bash
git add scripts/expected.json
git commit -m "chore: record every snapshot's row count in scripts/expected.json"
```

---

## Task 14: Step 5 — upload the tables to the new prefixes

- [ ] **Step 1: Dry-run the upload to see the order**

```bash
uv run --no-project python scripts/publish.py --all --dry-run | head -40
```

Expected: per table, `data/*` first, then `metadata/*.avro`, then the `*.metadata.json`, then `metadata/version-hint.text` last, each with a `--content-type`.

- [ ] **Step 2: Upload**

```bash
uv run --no-project python scripts/publish.py --all
```

Expected: one `upload` line per local table file (174 on 2026-12-08, plus whatever the live table has gained), exit 0. The old prefixes are untouched, so the published catalog still works throughout.

- [ ] **Step 3: Compare local against the new prefixes**

```bash
uv run --no-project python scripts/publish.py --compare --all
```

Expected: exit 0, no differences, and a file count equal to the number of upload lines in Step 2.

---

## Task 15: Step 6 — regenerate and publish STAC, then merge (the switch)

- [ ] **Step 1: Regenerate the tree**

```bash
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/build_catalog.py
```

Expected: 12 `ok <name>` lines and one `live firms-detections-live: moved to standalone/...`; `standalone/catalog.json` with id `iceberg-testbed-standalone`, 13 `standalone/*/collection.json`, a root `catalog.json` whose children are `./standalone/catalog.json` and Colton Loftus's fixtures link, and a refreshed `TABLES.md`. No location warning, because Task 12 relocated the local bytes.

- [ ] **Step 2: Check the generated documents**

```bash
grep -rl "/tables/" standalone/ catalog.json | head
python - <<'PY'
import json, pathlib, sys
sys.path.insert(0, "scripts"); import layout
for n in layout.table_names():
    d = json.loads(pathlib.Path(layout.collection_path(n)).read_text())
    assert d["iceberg:metadata_location"].startswith(layout.table_location(n) + "/metadata/"), n
    assert d["assets"]["iceberg"]["href"] == d["iceberg:metadata_location"], n
    assert d["keywords"][0] == "standalone", n
    assert d["keywords"][1] in ("versioned", "single-snapshot"), n
print("13 collections point at their own table/")
PY
```

Expected: the grep prints nothing; the script prints its last line. Also eyeball `standalone/firms-detections-live/collection.json`: its `**Live.**` paragraph, `table:row_count` and temporal extent must be what the append job last wrote, not a fresh seed.

- [ ] **Step 3: Remove the old group folders and commit**

```bash
git rm -r --quiet single-snapshot versioned
git add catalog.json standalone TABLES.md
git commit -m "feat: move every collection beside its table under standalone/"
```

- [ ] **Step 4: Publish the STAC documents**

```bash
uv run --no-project python scripts/publish.py --stac
```

Expected: 15 `upload` lines (root catalog, group catalog, 13 collections), each `--content-type application/json`.

- [ ] **Step 5: Merge the branch to `main`**

```bash
uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q
git switch main && git pull --ff-only && git merge --no-ff colocated-layout \
  -m "feat: colocated layout — each table beside its STAC collection"
git push origin main
```

Expected: the suite passes before the merge; the push succeeds. **This is the switch.** The old prefixes are still in the bucket and the merge commit is revertible, which is what makes Task 16 safe to fail.

---

## Task 16: Step 7 — verify over HTTPS

- [ ] **Step 1: Read back every snapshot of every table**

```bash
uv run --no-project --with "duckdb==2.0.1" python scripts/readback.py
```

Expected: one line per snapshot, every one `OK`, and a final `13 tables, N snapshots, 0 mismatches`. Exit 0. If this fails, go to **Rollback** below.

- [ ] **Step 2: Probe CORS and range reads**

```bash
node scripts/check-tables.mjs
```

`scripts/check-tables.mjs` needs no change: it walks every directory that is not `build`, `scripts` or `node_modules` and reads each collection's own `iceberg:metadata_location`, so `standalone/` is picked up with no edit. Do not touch it.

Expected: `STATUS.md` with 13 rows, each `200`, CORS `*`, range `206`, current snapshot `matches`, no note.

- [ ] **Step 3: Commit and publish `STATUS.md`**

```bash
git add STATUS.md && git commit -m "chore: refresh STATUS.md after the move" && git push origin main
aws s3 cp STATUS.md s3://portolan-mirrors/iceberg-testbed/STATUS.md --content-type text/markdown
```

Publishing `STATUS.md` is optional — it is not part of the STAC tree. Skip the `aws` line if it was not published before (`aws s3 ls s3://portolan-mirrors/iceberg-testbed/STATUS.md`).

---

## Task 17: Step 8 — prove the live path

- [ ] **Step 1: Run the append by hand, for real**

```bash
gh workflow enable append-live.yml
gh workflow run append-live.yml
gh run watch "$(gh run list --workflow=append-live.yml --limit 1 --json databaseId -q '.[0].databaseId')"
```

Expected: the preflight lists `$S3_ROOT/standalone/` and writes its probe object; the append either reports rows appended or `nothing newer upstream`.

- [ ] **Step 2: Confirm the new snapshot landed under the new prefix**

```bash
aws s3 ls --recursive s3://portolan-mirrors/iceberg-testbed/standalone/firms-detections-live/table/metadata/
uv run --no-project --with "duckdb==2.0.1" python scripts/readback.py firms-detections-live
```

Expected: a `v<N+1>.metadata.json` under the new prefix and a `version-hint.text` naming it; readback `OK` at every snapshot including the new one. If the run appended, `scripts/expected.json` and the collection were committed back to `main` by the job — pull before reading.

- [ ] **Step 3: If there was nothing newer, settle for a dry run**

```bash
gh workflow run append-live.yml -f dry_run=true
```

Expected: the log shows `published v<N>: … location https://…/standalone/firms-detections-live/table` and a planned row count, uploading nothing. The design accepts this; the next real append is then checked by the tracked readback.

- [ ] **Step 4: Confirm the schedule is on**

```bash
gh workflow list --all | grep -i append
```

Expected: `active`. Note for the owner, do not act on it: restricting the `source-coop` environment to `main` is still a repository setting nobody has made.

---

## Task 18: Step 9 — delete the old objects (STOP for confirmation)

Only after Tasks 16 and 17 pass.

- [ ] **Step 1: List exactly what would be deleted, and count it**

```bash
for p in tables single-snapshot versioned; do
  echo "=== $p"
  aws s3api list-objects-v2 --bucket portolan-mirrors \
    --prefix "iceberg-testbed/$p/" --query 'length(Contents)' --output text
done
aws s3 ls --recursive s3://portolan-mirrors/iceberg-testbed/tables/ | tail -5
```

Expected: about 174 keys under `tables/` plus whatever the live appends added, 11 under `single-snapshot/` (ten collections and the group catalog) and 4 under `versioned/`.

- [ ] **Step 2: STOP. Report the three counts and the total to the owner and wait for an explicit "yes, delete".**

Do not run Step 3 on an inferred approval, a previous approval, or silence. If the owner does not answer, the task ends here; the old prefixes cost storage and nothing else.

- [ ] **Step 3: Delete, then confirm the new tree is still whole**

```bash
for p in tables single-snapshot versioned; do
  aws s3 rm --recursive "s3://portolan-mirrors/iceberg-testbed/$p/"
done
aws s3 ls s3://portolan-mirrors/iceberg-testbed/
uv run --no-project --with "duckdb==2.0.1" python scripts/readback.py
```

Expected: the bucket listing shows `standalone/`, `catalog.json`, `_ci/` and nothing named `tables`, `single-snapshot` or `versioned`; readback still exits 0 at every snapshot.

- [ ] **Step 4: Drop the migration-only helper**

```bash
git switch -c chore/drop-legacy-prefix
# remove layout.legacy_table_prefix, publish.py's --legacy flag and their tests
uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q
git commit -am "chore: drop the legacy-prefix compare mode the migration needed"
git switch main && git merge --ff-only chore/drop-legacy-prefix && git push origin main
```

---

## Task 19: Step 10 — update the pointers in `cng-map-widgets`

A different repository, so a different change. Branch `feat/iceberg-layer` already exists there and is unpushed. **Commit there; do not push.** Do not comment on hyparam/icebird issue 73 — the new URL is the owner's to post or to ask for.

**Files (all under `/Users/cholmes/repos/cng-map-widgets`):**
- Modify: `examples/iceberg-viewer/verify.mjs:193` (the check's wording), `:195` (a stale comment about `versioned/` publishing ahead of its tables), `:259`, `:269` (`${TESTBED}/single-snapshot/${name}/collection.json`), `:292`, `:378` (`${TESTBED}/versioned/<name>/collection.json`)
- Modify: `packages/stac/test/iceberg-local.test.js:284` (the asserted `tableUrl`)
- Leave alone: `verify.mjs:33`, `verify.mjs:433-436`, `iceberg-local.test.js:29` (local build paths), `iceberg-local.test.js:86,218-233` (synthetic `https://host/tables/t` fixtures, not this catalog)

- [ ] **Step 1: Rewrite the collection URLs**

Every `${TESTBED}/single-snapshot/...` and `${TESTBED}/versioned/...` becomes `${TESTBED}/standalone/${name}/collection.json`. Replace the check wording "it finds the testbed's ten single-snapshot tables" with "it finds the testbed's standalone tables", and delete the `versioned/` publishing-order comment — it describes a condition that no longer exists.

- [ ] **Step 2: Leave the local paths alone, and say why**

`LOCAL_TABLES` and the `TESTBED` local path in `iceberg-local.test.js:29` stay `/Users/cholmes/repos/iceberg-testbed/build/tables`: only the published prefix moved, not the build directory (`layout.build_dir`). The folder probe at `verify.mjs:433-436` therefore needs no edit either. Verify both and report, rather than changing them.

- [ ] **Step 3: Fix the one asserted published URL**

`packages/stac/test/iceberg-local.test.js:284` becomes `'https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table'`. The synthetic `https://host/tables/t` fixtures at `:218-233` and `:86` are not this catalog and must stay.

- [ ] **Step 4: Run that repository's tests**

Run: the package's own test command (`npm test -w packages/stac`, or whatever `package.json` defines).
Expected: PASS. `verify.mjs` drives a browser against the live catalog; run it if the machine can, and report rather than block if it cannot.

- [ ] **Step 5: Commit, and do not push**

```bash
cd /Users/cholmes/repos/cng-map-widgets
git add examples/iceberg-viewer/verify.mjs packages/stac/test/iceberg-local.test.js
git commit -m "fix(iceberg): follow the testbed's colocated layout"
git status -sb   # expect: ahead of origin, nothing pushed
```

---

## Rollback

If Task 16's HTTPS verification fails, the old prefixes and the previous `main` are both intact:

```bash
git revert -m 1 <the merge commit from Task 15 Step 5>
git push origin main
aws s3 cp catalog.json s3://portolan-mirrors/iceberg-testbed/catalog.json --content-type application/json
gh workflow enable append-live.yml
```

The revert restores the old `catalog.json`, `single-snapshot/` and `versioned/` in the working tree. Only the root `catalog.json` needs republishing: it is the one published object the switch overwrote. The old group catalogs and collections were never touched in the bucket, because the new documents went to `standalone/`.

Then diagnose from the readback's failing lines before trying again. Do not run Task 18 after a rollback — the old prefixes are what the catalog is pointing at again.
