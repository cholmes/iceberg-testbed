# Hydrography Static Catalog Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish 15 related Apache Iceberg v3 tables built from USGS NHDPlus High Resolution for California as a second catalog group, `hydrography`, each table beside its STAC collection, fronted by a static tree of JSON files that answers the Iceberg REST catalog's read endpoints, so `ATTACH ... (TYPE iceberg)` from DuckDB 2.0.1 over HTTPS needs no credentials and the tables' relations are readable by a program.

**Architecture:** Three new generators join the existing pipeline, and every one of them asks `scripts/layout.py` for its paths. `scripts/relations.json` is the single source of truth for keys and joins; `scripts/semantic_model.py` renders it into one Apache Ossie document, `scripts/build_catalog.py` renders it into each collection's keys and links, and `scripts/readback.py` turns it into the join checks. `scripts/static_catalog.py` renders the REST tree into a flat key-to-file map (`keys.json`) because a key that is both an object and a prefix cannot exist on a POSIX filesystem, and `scripts/publish.py` uploads that map with `application/json` on every extensionless key. The 11 spatial tables are written by `gpio convert iceberg`, the 4 with no geometry by DuckDB through `scripts/rest_catalog.py`, and both end up relocated to the same published location.

**Baseline:** `main` at `020aa92` has 89 passing tests; `scripts/expected.json` snapshot entries may carry an optional `null_geometries` (absent = 0) which `readback.diff_snapshots` compares and `finalize.py` measures. A hydrography table with null geometries is therefore recorded, not failed.

**Tech Stack:** Python 3.12 via `uv run --no-project`, DuckDB 2.0.1 (`iceberg`, `spatial`, `httpfs`), fastavro, pytest, `gpio` 1.6.0 (geoparquet-io), `portolan` 0.8.0 with tippecanoe 2.31.0 for tiles, Node 22.23.2 for `scripts/check-tables.mjs` and the icebird check, AWS CLI v2 against the Source Cooperative S3 gateway.

**Spec:** `docs/superpowers/specs/2026-12-09-hydro-static-catalog-design.md` — read it; this plan argues from it and does not restate its reasoning. The previous change's spec and plan (`2026-12-08-colocated-layout-design.md`, `2026-12-08-colocated-layout.md`) describe the layout this builds on.

## Verified facts

Checked on 2026-12-08/09. Where one of these contradicts the design or the relations proposal (`/private/tmp/claude-501/s/397999502111/scratchpad/relations-proposal/proposal.md`), this plan follows what was found.

1. **The attach option is `URI`. `ENDPOINT` still works but is deprecated, and the two cannot be given together** (`Both 'uri' and deprecated 'endpoint' were provided … use only 'uri'`). The design's Approaches section writes `ENDPOINT`; write `URI`. Reproduced today against a tree extended to 8 tables in 4 namespaces (`static-catalog-spike2/`), with DuckDB 2.0.1:
   ```sql
   ATTACH 'hydro' AS hydro (TYPE iceberg, URI '<catalog base>',
     AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none',
     DISABLE_MULTI_TABLE_COMMIT true);
   ```
   Of these, **`TYPE iceberg` and `AUTHORIZATION_TYPE 'none'` are required** — omitting the second defaults to `oauth2`, which fails with "no 'secret' was provided" and, given a secret, issues a `POST /v1/oauth/tokens` no static tree can answer. `ACCESS_DELEGATION_MODE` and `DISABLE_MULTI_TABLE_COMMIT` are optional on the read path; the plan keeps them because that is the statement the README publishes and the one the spike proved. `WAREHOUSE` as an option is rejected; the first positional string *is* the warehouse, and DuckDB appends it as `?warehouse=<label>`, which a static tree ignores. `URI` with a path (`http://host/sub`) works as a base and prefixes every request — which is exactly how `.../hydrography/iceberg-rest` works.
2. **`SUPPORT_NESTED_NAMESPACES true` is fatal against a static tree and must never be set.** With it, DuckDB walks `GET /v1/namespaces?parent=<ns>` recursively; object storage ignores the query string and returns the same body, so the walk never terminates (the reproduction produced 3.2 MB of requests and hung). The default is off and already resolves everything this catalog needs.
3. **DuckDB 2.0.1 requests exactly four catalog path shapes, and never `v1/namespaces/<ns>`.** ATTACH is one request, `GET /v1/config?warehouse=<label>`. A listing is `GET /v1/namespaces` then one `GET /v1/namespaces/<ns>/tables` per namespace returned, in sorted order, and nothing else — `SHOW ALL TABLES` reports column types as `UNKNOWN` because no load-table response is fetched. A statement that touches a table fetches `GET /v1/namespaces/<ns>/tables/<table>` **on every statement**, with no caching, then the `snap-*.avro`, then the manifests, then the Parquet with `Range` (206). No `/v1/oauth/tokens` under `AUTHORIZATION_TYPE 'none'`. No trailing-slash variants, no `HEAD`. `v1/namespaces/<ns>` was deliberately left out of the extended tree and was never requested across ATTACH, `duckdb_schemas()`, `SHOW ALL TABLES`, `SHOW TABLES FROM`, `information_schema.*`, `DESCRIBE`, `SELECT`, `iceberg_snapshots()` and `iceberg_metadata()`. This plan renders it anyway — it is one 60-byte object, it is in the REST spec, and PyIceberg's and icebird's namespace calls may want it. **Quirk to keep out of the docs:** after `USE hydro.nhdplus_hr`, a bare `SHOW TABLES` fails on DuckDB 2.0.1, because it resolves the internal name `duckdb_tables` as a table and 404s. Write `SHOW ALL TABLES` or `SHOW TABLES FROM hydro.nhdplus_hr`.
4. **DuckDB reads the table metadata inline from the load-table response; `*.metadata.json` and `version-hint.text` are never fetched.** Proved twice: no `.json` path other than `/v1/config` and the load-table key appears in any request log, and **dropping `metadata-location` from the load-table body entirely still reads the table correctly**, while dropping the inline `metadata` object fails at once. Each load-table file therefore has to be re-rendered whenever its table's metadata changes, and must never be rendered while the table is relocated to a rehearsal URL. Every URL inside `metadata` — `location`, `snapshots[].manifest-list` — and inside the manifests must be absolute.
5. **Which keys each response body must carry, by ablation.** `v1/config` requires `defaults` and `overrides`, both objects; dropping either is fatal at ATTACH. `endpoints` is optional. `overrides.prefix`, if set, is honoured and inserts itself into every later path — so leave it out. The load-table body requires only `metadata`; `metadata-location` and `config` are optional (the plan writes all three). Inside `metadata`, these are required: `format-version`, `table-uuid`, `location`, `last-updated-ms`, `schemas`, `current-schema-id`, `partition-specs`, `default-spec-id`, `snapshots`, `sort-orders`, `default-sort-order-id`. **`current-snapshot-id` is the dangerous one: dropping it raises no error and silently returns zero rows.** A field type `geometry(EPSG:4269)` round-trips to DuckDB's `GEOMETRY('EPSG:4269')`.
6. **A missing `v1/config` is fatal at ATTACH; a missing `v1/namespaces` is silent.** Without `v1/namespaces` the attach still succeeds, the listing is empty, and a direct `SELECT` on a named table still works — so a half-uploaded tree can look healthy. A missing `<ns>/tables` silently drops that namespace from the listing. A missing load-table key fails that one table. This is why the upload order in Task 6 ends with `v1/config` and why Task 18 compares the tree afterwards. **DuckDB does not care about `Content-Type`** — octet-stream, text/plain and text/html all worked — but the plan still sets `application/json`, because it is the truth and other clients do care.
7. **`table:primary_key` is merged to the table extension's `main` (PR #15, merged 2026-11-17) and is in no release.** Published `v1.3.0` is strict — `definitions.fields` carries `"patternProperties": {"^(?!table:)": {}}` with `"additionalProperties": false`, so it *rejects* `table:primary_key`. **Published `v1.2.0`, which this repository already cites, has neither of those keywords and accepts it.** (This corrects the relations proposal, which checked only v1.3.0 and concluded the field cannot be used without a validation failure.) So: keep `TABLE_EXT = https://stac-extensions.github.io/table/v1.2.0/schema.json` and declare `table:primary_key`. Do not move to v1.3.0.
8. **`portolan-sdi/stac-osi-extension` exists and defines no relationship field.** Schema: `https://portolan-sdi.github.io/stac-osi-extension/v0.1.1/schema.json` (200; `v0.2.0` is 404, and there is no `schemas.portolan-sdi.org/incubating/osi/...` URL). Its only fields are `osi:version` (required), `osi:semantic_model_href`, `osi:metrics`, and an experimental `osi:spatial` inside `table:columns` items. Its README states that relationships live in the linked Ossie model, and its example uses asset key `semantic-model` with `roles: ["osi", "semantic-model"]` and link `rel: "osi-semantic-model"` — neither of which the JSON schema validates. **Decision:** invent no `osi:relationships` field. The collections carry `osi:version`, `osi:semantic_model_href`, the `semantic-model` asset and the `osi-semantic-model` link, `table:primary_key`, and one plain STAC `related` link per related collection. Inventing a field the extension's own README routes elsewhere would contradict the extension, not extend it.
9. **Apache Ossie's schema is `core-spec/ossie-schema.json` on `main`; there is no release.** `version` is `{"const": "0.3.0.dev0"}`, so no other value validates. Top-level keys: `version`, `name`, `description`, `ai_context`, `datasets`, `relationships`, `metrics`, `nonportable_extensions` (required: `version`, `name`, `datasets`). A `Dataset` has `name`, `source`, `primary_key` (array of field names, `minItems: 1`), `unique_keys`, `description`, `ai_context`, `fields`, `metrics`. A `Relationship` has `name`, `from`, `to`, `from_columns`, `to_columns`, `cardinality` (`ManyToOne` | `OneToOne` | `OneToMany`; many-to-many unsupported), `ai_context`.
10. **An Ossie relationship can join on an expression, indirectly and by design.** `from_columns`/`to_columns` name *fields* of the datasets, not columns of their sources (`core-spec/spec.md`, Name Resolution), and a `Field` requires an `expression`, whose `sql` is written in OSSIE_SQL_2026. So the HUC8 join is declared as a field `huc8` with `expression.sql: "SUBSTRING(ReachCode, 1, 8)"` and then `from_columns: ["huc8"]`. **`SUBSTRING(str, start, length)` is in the portable function set; `SUBSTR` is not** — the proposal's examples use `substr` and are wrong. A field expression may not reference another field.
11. **The design's Iceberg-extension field-name guesses are all correct.** `https://schemas.portolan-sdi.org/incubating/iceberg/v1.1.0/schema.json` (200) requires `iceberg:catalog_type` (enum `sql|rest|glue|hive|dynamodb|static`) and `iceberg:table_id`, and additionally requires `iceberg:metadata_location` when `catalog_type == "static"`. It also defines `iceberg:catalog_uri` ("for a static REST surface this is the base URL the REST endpoints are served under"), `iceberg:rest_prefix` (the `{prefix}` segment from the config response), `iceberg:authorization_type` (`none|oauth2|sigv4`), `iceberg:format_version` (1|2|3) and `iceberg:current_snapshot_id` (a string). The schema's own description of `static` covers a layout "optionally fronted by a pre-rendered static REST surface that a client can ATTACH with no authentication", which is exactly this, so `catalog_type` stays `"static"` and `iceberg:rest_prefix` is omitted (the rendered tree serves `v1/namespaces/...` with no prefix segment).
12. **The semantic model's file extension.** Apache Ossie's own repository uses `*.ossie.yaml`; the STAC OSI extension's example uses `*.osi.yaml`. The design names `hydrography/nhdplus-hr.osi.yaml`, so that is what this plan builds. Note the other convention in the README so the owner can rename.
13. **The merged Parquet geometry columns are not consistently named.** Measured: `Shape` in `nhd-flowline`, `nhd-waterbody`, `nhd-area` and all six `wbd-*`; `SHAPE` in `nhdplus-catchment` and `nhdplus-sink`. Every one is `GEOMETRY('EPSG:4269')`. The design does not mention this. **Decision:** rename the geometry column to `geometry` in all 11 spatial tables during the prepare step. A demo whose whole point is joining across tables cannot ask a reader to remember which table spells it `SHAPE`. The attribute columns `Shape_Length`, `Shape_Area`, `SHAPE_Length`, `SHAPE_Area` keep their source spelling and are described as source artifacts.
14. **The duplicate-key question the design left open is settled, and the answer is "keep every row, declare no key".** Measured on the merged files: `nhd-waterbody` has 26 duplicate `Permanent_Identifier` groups (52 rows) and in **all 26** the copies carry different `NHDPlusID` values; `nhd-area` has 21 groups (44 rows), all 21 differing in `NHDPlusID` and 6 differing in the geometry itself; `nhdplus-sink` 2 groups (5 rows) and `nhdplus-catchment` 2 groups (5 rows), both differing in the geometry. They are distinct NHDPlus features that share an identifier, not repeated copies, so no row is dropped and `table:primary_key` is declared only where the key measured unique: `nhd-flowline`, `nhdplus-flowline-vaa`, `nhdplus-eromma`, `nhd-fcode` and all six `wbd-*`.
15. **`portolan add --pmtiles` produces every visual asset this needs, and chiitiler does not run on this machine.** Verified against a throwaway catalog: `portolan add <file>.parquet --pmtiles` writes `<name>.pmtiles`, `styles/default.json` and `<name>.thumb.jpg`, and registers them as assets `<name>-tiles` (`application/vnd.pmtiles`, roles `["visual"]`), `styles/default` (roles `["style","default"]`) and `thumbnail`, plus a `rel: pmtiles` link with `pmtiles:layers`. tippecanoe 2.31.0 is installed. The `portolan-thumbnails` skill needs chiitiler, which imports `node:sqlite` and so needs **Node 24.12 or newer; this machine has 22.23.2**. The plan therefore ships Portolan's own thumbnail. If the owner wants the framed one later, the executor installs Node 24 (`brew install node@24` or `nvm install 24`) and runs that skill against the published collections; nothing else changes.
16. **`portolan add` rewrites its input file in place** when the Parquet carries no bbox covering column ("Rewriting probe.parquet … it carries no bbox covering column"). The tiles step therefore works on copies under `build/hydro/tiles/`, never on `build/hydro/merged/` or `build/hydro/prepared/`.
17. **icebird points at a REST catalog with `restCatalogConnect({ url })`** and then `restCatalogLoadTable(ctx, { namespace, table })`, or runs SQL across the catalog with `icebergQuery({ catalog, query })` using dot-separated quoted identifiers (`FROM "nhdplus_hr.nhd_flowline"`). Its README documents no OAuth requirement for an unauthenticated catalog.

## Global Constraints

- Published root, unchanged: `https://data.source.coop/portolan-mirrors/iceberg-testbed`. S3 view: `s3://portolan-mirrors/iceberg-testbed`.
- Group name `hydrography`. Namespace `nhdplus_hr`. Table names are the collection folder names with `-` replaced by `_`. `iceberg:table_id` is `nhdplus_hr.<table>`.
- A table's published location is `<root>/hydrography/<name>/table`. Its collection is `hydrography/<name>/collection.json`. Nothing but Iceberg's own files sits under `table/`.
- The catalog tree is at `<root>/hydrography/iceberg-rest`; that URL is the attach `URI`. The semantic model is `<root>/hydrography/nhdplus-hr.osi.yaml`.
- `scripts/layout.py` is the only code that composes a published path. Anything new that needs one gets a function there — including the catalog tree, the semantic model and the per-collection tiles.
- Coordinates stay NAD83, **EPSG:4269**, as the source has them. Geometry is **2D**: M and Z are dropped, and every affected collection says so. `OBJECTID` is dropped. The identifier columns the design lists are BIGINT.
- DuckDB 2.0.1 for every write and every check. Python runs as `uv run --no-project --with "duckdb==2.0.1" --with fastavro python <script>`; tests as `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`.
- Local AWS access uses the profile `source-coop-svc` and never passes `--endpoint-url`. Never `source-coop` or `source-coop-uploader`. Every AWS call sets `AWS_REQUEST_CHECKSUM_CALCULATION=when_required` and `AWS_RESPONSE_CHECKSUM_VALIDATION=when_required`.
- Uploads are **additive under `hydrography/`** and need no confirmation. The one object written outside `hydrography/` is the root `catalog.json`, overwritten once in Task 19; nothing else outside that prefix is uploaded, which is why Task 19 publishes the STAC documents with `--stac hydrography` rather than `--stac`. Nothing existing is deleted; no task in this plan runs `aws s3 rm`.
- Published collection paths are permanent once announced. About 4.5 GB of new objects.
- Public bucket: nothing but the data and its metadata is uploaded.
- All code work happens on branch `hydrography-catalog`, cut from `main` **after** the colocated-layout migration has merged. By then `layout.legacy_table_prefix` and `publish.py --legacy` are gone and the 13 existing tables live under `standalone/`; this plan must not reintroduce either.
- No change to the 13 `standalone` tables, their collections or their expectations.
- Commits use conventional-commit subjects and end with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.

## Review Focus

Five things the design implies that no happy-path test exercises, each pinned to a task below.

1. **A load-table response rendered while the table is relocated to the rehearsal URL publishes a catalog that points at `http://127.0.0.1:<port>`.** The metadata is inline (Verified fact 4), so nothing downstream would catch it. `static_catalog.verify_tree` must fail on any URL in a rendered tree that is not under the group's published root. → Task 5.
2. **A key that is both an object and a prefix cannot exist twice in a POSIX directory.** Three keys are each an object *and* a prefix: `v1/namespaces`, `v1/namespaces/nhdplus_hr` and `v1/namespaces/nhdplus_hr/tables`. A renderer that writes files at their key paths silently loses one of each pair. → Task 5.
3. **The join checks must fail, not skip, when the anonymous ATTACH fails.** A `readback.py --joins` that catches the attach error and reports "0 checks run, no failures" is the one outcome that would let a broken catalog ship. → Task 10.
4. **A table with no geometry column** must not make `build_catalog.table_facts`, `finalize.finalize` or `readback.geometry_column` raise — all three exit today naming the missing column. Four of the fifteen have none. → Tasks 7, 9, 10.
5. **`nhdplus_flow`'s `0` endpoints are sentinels, not keys** (headwater on `FromNHDPID`, outlet on `ToNHDPID`: 819,166 and 35,489 rows). A match count that does not exclude them cannot equal the committed expectation. → Tasks 2 and 10.

---

# Part 1: the code

Tasks 1 to 12. Each ends in a commit on `hydrography-catalog` and is independently reviewable.

## Task 1: the branch, the `hydrography` group, and `layout.py`

**Files:**
- Modify: `scripts/tables.json` (a second entry in `groups`; 15 new entries in `tables`), `scripts/layout.py`
- Create: `tests/test_layout_hydrography.py`
- Modify: `tests/test_layout.py` (the group set and the table count), `tests/test_readback.py` (the expectations-versus-table-names test) — both assert "13 tables, one group" today and a second group breaks them.

**Interfaces:**
- Consumes: the existing `scripts/layout.py` API (`config`, `entry`, `group_of`, `published_root`, `s3_root`, `table_location`, `table_prefix`, `collection_path`, `build_dir`, `table_names`, `read_expected`, `update_expected`).
- Produces, all new in `scripts/layout.py`:
  - `group_names(cfg: dict | None = None) -> list[str]` — the keys of `config()["groups"]`, in file order.
  - `tables_in_group(group: str, cfg: dict | None = None) -> list[str]`
  - `namespace_of(name: str, cfg: dict | None = None) -> str` — `groups[group_of(name)]["namespace"]`; `SystemExit` naming the group if it has none.
  - `table_id(name: str, cfg: dict | None = None) -> str` — `f"{namespace_of(name)}.{name.replace('-', '_')}"`.
  - `is_spatial(name: str, cfg: dict | None = None) -> bool` — `not entry(name, cfg).get("no_geometry", False)`.
  - `geometry_column(name: str, cfg: dict | None = None) -> str | None` — the entry's `"geometry_column"`, defaulting to `"geometry"`; `None` when not `is_spatial`.
  - `has_rest_catalog(group: str, cfg: dict | None = None) -> bool` — `bool(config(cfg)["groups"][group].get("iceberg_rest"))`. This one flag — **not** the presence of a namespace — is the gate for everything specific to the static REST surface: the rendered catalog tree, the semantic model and the OSI/catalog fields on a collection, and `readback.py --joins`' default group list. `standalone` has a namespace (so that `table_id` keeps `testbed.<name>` for the 13 published collections) and no flag, so none of those reach it; `hydrography` has both.
  - `catalog_base(group: str, *, root: str | None = None, cfg: dict | None = None) -> str` — `f"{root or published_root(cfg)}/{group}/iceberg-rest"`, no trailing slash. `SystemExit` naming the group if `not has_rest_catalog(group)`.
  - `catalog_prefix(group: str, cfg: dict | None = None) -> str` — `f"{s3_root(cfg)}/{group}/iceberg-rest"`. `SystemExit` naming the group if `not has_rest_catalog(group)`.
  - `catalog_build_dir(group: str) -> Path` — `REPO / "build" / "catalog" / group`.
  - `semantic_model_path(group: str, cfg: dict | None = None) -> str` — `f"{group}/{groups[group]['semantic_model']}"`, forward slashes; `SystemExit` if the group has no `semantic_model`.
  - `semantic_model_url(group: str, cfg: dict | None = None) -> str` — `f"{published_root(cfg)}/{semantic_model_path(group, cfg)}"`.
  - `collection_dir(name: str, cfg: dict | None = None) -> str` — `f"{group_of(name)}/{name}"`.
  - `tiles_path(name: str, kind: str, cfg: dict | None = None) -> str` — `kind` is one of `"pmtiles"`, `"style"`, `"thumbnail"`, giving `f"{collection_dir(name)}/{name}.pmtiles"`, `f"{collection_dir(name)}/styles/default.json"` and `f"{collection_dir(name)}/{name}.thumb.jpg"`. `SystemExit` on any other `kind`.
  - `relations_path() -> Path` — `REPO / "scripts" / "relations.json"`.
  - `read_relations() -> dict` — the parsed file; `SystemExit` if it is absent (unlike `read_expected`, there is no sensible empty default: a missing relations file means the generators would silently produce documents with no relations).
  - New CLI flags, each printing one value per line: `--namespace NAME`, `--table-id NAME`, `--catalog-base GROUP`, `--catalog-prefix GROUP`, `--semantic-model GROUP`, `--group-names`, `--group-tables GROUP`, `--spatial-names`, `--tiles NAME:KIND` (the group comes from `group_of(name)`).

- [ ] **Step 0: Verify the preconditions**

The branch already exists and is checked out, and the design and this plan are already committed under `docs/superpowers/`. Nothing to create here; check it.

```bash
git branch --show-current
ls docs/superpowers/specs/2026-12-09-hydro-static-catalog-design.md \
   docs/superpowers/plans/2026-12-09-hydro-static-catalog-plan.md
git grep -n legacy_table_prefix scripts/ || echo "no legacy prefix"
```

Expected: `hydrography-catalog`; both documents listed; and the `git grep` printing nothing but `no legacy prefix`. If it names any file, the colocated-layout migration has not finished; stop and say so. If the branch is not `hydrography-catalog` or either document is missing, stop and say so rather than creating them — the controller commits them before this task.

- [ ] **Step 1: Add the `hydrography` group to `scripts/tables.json`**

Two edits. First, add `"namespace": "testbed"` to the existing `standalone` group, changing nothing else about it — in particular **no `"iceberg_rest"` key**: `iceberg:table_id` becomes `layout.table_id(name)` for every group in Task 7, and `testbed.<underscored name>` is exactly what the 13 published collections already say. Without this line, Task 7 would silently rewrite all 13. The namespace is not what gives a group a catalog; the `iceberg_rest` flag below is (`layout.has_rest_catalog`), so adding the namespace to `standalone` leaves its collections alone.

Then a second key under `groups`, beside `standalone`:

```json
"hydrography": {
  "title": "Hydrography: NHDPlus HR for California",
  "namespace": "nhdplus_hr",
  "iceberg_rest": true,
  "semantic_model": "nhdplus-hr.osi.yaml",
  "license": "public-domain",
  "temporal": ["2025-02-01T00:00:00Z", null],
  "providers": [
    {"name": "U.S. Geological Survey", "roles": ["producer", "licensor"],
     "url": "https://www.usgs.gov/national-hydrography"}
  ],
  "description": "Fifteen tables from USGS NHDPlus High Resolution for hydrologic region 18 (California), published so that one `ATTACH` reaches all of them and the joins between them are written down. Eleven carry geometry in EPSG:4269; four are attribute tables with none. A static tree of JSON files under `iceberg-rest/` answers the read endpoints of the Iceberg REST catalog protocol, so a client attaches to plain object storage with no credentials and no running service. The keys and the relations are recorded in one Apache Ossie semantic model and summarised on each collection."
}
```

- [ ] **Step 2: Add the 15 table entries**

One entry per row of the table below, each with `"group": "hydrography"`, the `keywords` and `tests` fields every entry has, and — new in this group — `"no_geometry": true` on the four with none and `"source_layer"` naming the geodatabase layer. `source` is **omitted**: these tables are not converted from another Portolan collection, so `build_catalog.py` must not try to fetch one (Task 7 handles that). No entry carries a `license` or `providers` of its own; both come from the group.

| Collection folder | Table | Layer | Rows | Geometry | `no_geometry` |
|---|---|---|---|---|---|
| `nhd-flowline` | `nhd_flowline` | NHDFlowline | 1,943,065 | lines | |
| `nhdplus-catchment` | `nhdplus_catchment` | NHDPlusCatchment | 1,829,200 | polygons | |
| `nhd-waterbody` | `nhd_waterbody` | NHDWaterbody | 112,407 | polygons | |
| `nhd-area` | `nhd_area` | NHDArea | 13,245 | polygons | |
| `nhdplus-sink` | `nhdplus_sink` | NHDPlusSink | 29,270 | points | |
| `nhdplus-flowline-vaa` | `nhdplus_flowline_vaa` | NHDPlusFlowlineVAA | 1,871,527 | none | yes |
| `nhdplus-flow` | `nhdplus_flow` | NHDPlusFlow | 2,726,386 | none | yes |
| `nhdplus-eromma` | `nhdplus_eromma` | NHDPlusEROMMA | 1,871,527 | none | yes |
| `nhd-fcode` | `nhd_fcode` | NHDFCode | 122 | none | yes |
| `wbd-hu2` | `wbd_hu2` | WBDHU2 | 3 | polygons | |
| `wbd-hu4` | `wbd_hu4` | WBDHU4 | 13 | polygons | |
| `wbd-hu6` | `wbd_hu6` | WBDHU6 | 19 | polygons | |
| `wbd-hu8` | `wbd_hu8` | WBDHU8 | 131 | polygons | |
| `wbd-hu10` | `wbd_hu10` | WBDHU10 | 1,024 | polygons | |
| `wbd-hu12` | `wbd_hu12` | WBDHU12 | 4,453 | polygons | |

Keep the 15 in that order; it is the order they appear in TABLES.md and in the group catalog. Do not add `"versioned"` to any of them: these are one-snapshot tables.

- [ ] **Step 3: Write the failing tests** in `tests/test_layout_hydrography.py`

```python
def test_the_two_groups_are_standalone_and_hydrography():
    assert layout.group_names() == ["standalone", "hydrography"]
    assert len(layout.tables_in_group("standalone")) == 13
    assert len(layout.tables_in_group("hydrography")) == 15

def test_a_hydrography_table_lives_beside_its_collection():
    assert layout.table_location("nhd-flowline") == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/table")
    assert layout.collection_path("nhd-flowline") == "hydrography/nhd-flowline/collection.json"

def test_the_table_id_is_the_namespace_and_the_underscored_name():
    assert layout.namespace_of("nhd-flowline") == "nhdplus_hr"
    assert layout.table_id("nhdplus-flowline-vaa") == "nhdplus_hr.nhdplus_flowline_vaa"

def test_the_catalog_base_sits_inside_the_group():
    assert layout.catalog_base("hydrography") == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest")
    assert layout.catalog_base("hydrography", root="http://127.0.0.1:8123") == (
        "http://127.0.0.1:8123/hydrography/iceberg-rest")
    assert layout.catalog_prefix("hydrography") == (
        "s3://portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest")

def test_only_the_flagged_group_has_a_catalog():
    assert layout.has_rest_catalog("hydrography") is True
    assert layout.has_rest_catalog("standalone") is False
    assert layout.namespace_of("ch-aerodromes") == "testbed"   # a namespace is not a catalog
    with pytest.raises(SystemExit, match="standalone"):
        layout.catalog_base("standalone")
    with pytest.raises(SystemExit, match="standalone"):
        layout.catalog_prefix("standalone")

def test_the_semantic_model_path_and_url():
    assert layout.semantic_model_path("hydrography") == "hydrography/nhdplus-hr.osi.yaml"
    assert layout.semantic_model_url("hydrography").endswith(
        "/hydrography/nhdplus-hr.osi.yaml")

def test_the_four_attribute_tables_declare_no_geometry():
    no_geom = {n for n in layout.tables_in_group("hydrography") if not layout.is_spatial(n)}
    assert no_geom == {"nhdplus-flowline-vaa", "nhdplus-flow", "nhdplus-eromma", "nhd-fcode"}
    assert layout.geometry_column("nhd-flowline") == "geometry"
    assert layout.geometry_column("nhd-fcode") is None

def test_tiles_paths_sit_beside_the_collection_not_in_the_table():
    assert layout.tiles_path("nhd-flowline", "pmtiles") == "hydrography/nhd-flowline/nhd-flowline.pmtiles"
    assert layout.tiles_path("nhd-flowline", "style") == "hydrography/nhd-flowline/styles/default.json"
    assert layout.tiles_path("nhd-flowline", "thumbnail") == "hydrography/nhd-flowline/nhd-flowline.thumb.jpg"
    with pytest.raises(SystemExit, match="banner"):
        layout.tiles_path("nhd-flowline", "banner")

def test_the_standalone_group_is_untouched():
    assert layout.table_location("ch-aerodromes") == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/standalone/ch-aerodromes/table")
    assert layout.is_spatial("ch-aerodromes") is True
    assert layout.table_id("ch-aerodromes") == "testbed.ch_aerodromes"
```

Also in this step, update the two existing tests that a second group breaks. Both assert "one group, 13 tables" today and nothing else in the suite does.

In `tests/test_layout.py`, replace `test_every_table_is_in_one_group_named_standalone`:

```python
def test_every_table_is_in_one_of_the_two_groups():
    assert {layout.group_of(n) for n in layout.table_names()} == {"standalone", "hydrography"}
    assert len(layout.table_names()) == 28
```

In `tests/test_readback.py`, replace `test_every_table_in_tables_json_has_an_expectation`, which asserts the two name sets are equal — the 15 new tables have no expectation until Task 16 Step 1. Narrow it to what the code can decide with no network: every committed expectation still has to name a real table, and a table that is built locally has to have an expectation.

```python
def test_every_committed_expectation_names_a_table_and_every_built_table_has_one():
    expected = layout.read_expected()
    assert set(expected["tables"]) <= set(layout.table_names())
    for name in layout.table_names():
        if (layout.build_dir(name) / "metadata").exists():
            assert name in expected["tables"], name
```

- [ ] **Step 4: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest python -m pytest tests/test_layout_hydrography.py -q`
Expected: FAIL, `AttributeError: module 'layout' has no attribute 'group_names'`.

- [ ] **Step 5: Implement the new functions in `scripts/layout.py`**

Pure stdlib, as the module already is. `read_relations` raises; `read_expected` keeps its empty default.

- [ ] **Step 6: Run the whole suite**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS. Apart from the two tests Step 3 narrows, no existing test changes, and nothing about the 13 `standalone` tables' paths, ids or expectations changes.

- [ ] **Step 7: Commit**

```bash
git add scripts/layout.py scripts/tables.json tests/test_layout_hydrography.py \
        tests/test_layout.py tests/test_readback.py
git commit -m "feat: add the hydrography group and its paths to layout.py"
```

---

## Task 2: `scripts/relations.json`, the one source of truth

**Files:**
- Create: `scripts/relations.json`
- Create: `scripts/relations.py`
- Create: `tests/test_relations.py`

**Interfaces:**
- Consumes: `layout.read_relations`, `layout.tables_in_group`, `layout.is_spatial`, `layout.table_id`, `layout.build_dir`.
- Produces, in `scripts/relations.py`:
  - `GroupRelations` is a plain dict; no classes.
  - `group(group: str, doc: dict | None = None) -> dict` — the group's block of `relations.json`; `SystemExit` naming the group if absent.
  - `primary_key(name: str, doc: dict | None = None) -> list[str] | None` — the declared key, or `None` for a table whose key did not measure unique.
  - `derived_columns(name: str, doc: dict | None = None) -> dict[str, dict]` — `{column: {"sql": str, "column": str, "description": str}}`, empty when there are none. `"sql"` is the bare expression (`SUBSTRING(ReachCode, 1, 8)`) and `"column"` names the one source column it reads (`ReachCode`), which is what lets `column_sql` qualify it with a table alias.
  - `column_descriptions(name: str, doc: dict | None = None) -> dict[str, str]` — one sentence per column that a reader has to understand to use the table: every declared key column, every column any relation joins on, and the source artifacts `VPUID`, `ReachCode`, `FCode`, `Shape_Length`, `Shape_Area`, `SHAPE_Length`, `SHAPE_Area`, `VisibilityFilter`, `Permanent_Identifier` and `FDate` where the table has them. Not every column: a description per field across 42 VAA columns would be a transcript of the USGS data dictionary, and the collection links that instead. Returns `{}` for a table with no entry.
  - `relations_of(name: str, doc: dict | None = None) -> list[dict]` — every relation whose `from` **or** `to` is `name`, in file order.
  - `related_tables(name: str, doc: dict | None = None) -> list[str]` — the other endpoints of those relations, de-duplicated, in first-seen order.
  - `column_sql(table: str, column: str, alias: str | None = None, doc: dict | None = None) -> str` — the column as SQL, optionally qualified by a table alias. For a plain column: `f'"{column}"'`, or `f'{alias}."{column}"'` when `alias` is given. For one of `derived_columns(table)`: its `"sql"` unchanged when `alias` is `None`, and with its `"column"` replaced by `f'{alias}."{col}"'` when `alias` is given — so `column_sql("nhd-flowline", "huc8", "f")` is `SUBSTRING(f."ReachCode", 1, 8)`. **A caller must never prefix the result itself**; a derived expression has no bare left edge to prefix, which is why the alias goes in here. This is the single place a derived join turns into SQL, used by the semantic model (unaliased, which is what an Ossie field expression needs), the collection prose (unaliased) and the join checks (aliased) alike.
  - `exists_sql(relation: dict, *, table_ref: Callable[[str], str], doc: dict | None = None) -> str` — the one query shape every join check uses:
    ```sql
    SELECT count(*) FROM <table_ref(from)> f
     WHERE <from_where> AND EXISTS (
       SELECT 1 FROM <table_ref(to)> t WHERE <pairs>)
    ```
    where `<pairs>` joins each `from_columns[i]`/`to_columns[i]` pair as `<column_sql(from, from_columns[i], "f")> = <column_sql(to, to_columns[i], "t")>` — **the aliases are passed to `column_sql`, never prefixed onto its result**, because 7 of the 26 relations join on a derived column and `f.SUBSTRING(ReachCode, 1, 8)` does not parse. `<from_where>` is the relation's `from_where` or `TRUE`. `table_ref` maps a collection name to whatever the caller can query — `iceberg_scan('<url>')` locally, `hydro.nhdplus_hr.<table>` through an attach.
  - `schema_columns(name: str) -> set[str]` — the top-level column names of the built Iceberg table at `layout.build_dir(name)`, read from its current `*.metadata.json`'s current schema. `SystemExit` if the table is not built. It reuses `build_catalog.current_metadata`, which it **imports inside the function body, not at module scope**: `build_catalog` imports `duckdb` and `fastavro`, and `scripts/relations.py` must stay importable with neither (the same rule `scripts/layout.py` states for itself), because several commands in this plan import `relations` with no extras.

**The file's shape.** One object per group under `"groups"`:

```json
{
  "groups": {
    "hydrography": {
      "model_name": "nhdplus_hr",
      "description": "...",
      "keys": {"nhd-flowline": ["NHDPlusID"], "...": null},
      "derived_columns": {
        "nhd-flowline": {"huc8": {"sql": "SUBSTRING(ReachCode, 1, 8)",
                                  "column": "ReachCode",
                                  "description": "The HUC8 the reach code begins with."}}
      },
      "relations": [
        {"name": "flowline_vaa_to_flowline",
         "from": "nhdplus-flowline-vaa", "from_columns": ["NHDPlusID"],
         "to": "nhd-flowline", "to_columns": ["NHDPlusID"],
         "cardinality": "OneToOne",
         "expected_matches": 1871527,
         "description": "Every value-added attribute row describes exactly one flowline. 71,538 flowlines have no VAA row."}
      ]
    }
  }
}
```

`keys` names every one of the 15 tables, with `null` where no key is declared. `column_descriptions` is a sibling of `keys`, one object per table. `from_where` is optional. `expected_matches` is the number of rows on the `from` side that have a match, measured on 2026-12-08/09 and recorded in `build/hydro/merged/relations.json`.

**The 26 relations.** Write exactly these, in this order. `D` marks a derived column that must also appear in `derived_columns`.

| # | name | from | from_columns | to | to_columns | cardinality | from_where | expected_matches |
|---|---|---|---|---|---|---|---|---|
| 1 | `flowline_vaa_to_flowline` | nhdplus-flowline-vaa | NHDPlusID | nhd-flowline | NHDPlusID | OneToOne | | 1871527 |
| 2 | `eromma_to_flowline` | nhdplus-eromma | NHDPlusID | nhd-flowline | NHDPlusID | OneToOne | | 1871527 |
| 3 | `flowline_to_catchment` | nhd-flowline | NHDPlusID | nhdplus-catchment | NHDPlusID | ManyToOne | | 1827335 |
| 4 | `sink_to_catchment` | nhdplus-sink | NHDPlusID | nhdplus-catchment | NHDPlusID | ManyToOne | | 29158 |
| 5 | `flow_from_to_flowline` | nhdplus-flow | FromNHDPID | nhd-flowline | NHDPlusID | ManyToOne | `FromNHDPID <> 0` | 1907220 |
| 6 | `flow_to_to_flowline` | nhdplus-flow | ToNHDPID | nhd-flowline | NHDPlusID | ManyToOne | `ToNHDPID <> 0` | 2690897 |
| 7 | `flowline_to_waterbody` | nhd-flowline | WBArea_Permanent_Identifier | nhd-waterbody | Permanent_Identifier | ManyToOne | `WBArea_Permanent_Identifier IS NOT NULL` | 89079 |
| 8 | `flowline_to_area` | nhd-flowline | WBArea_Permanent_Identifier | nhd-area | Permanent_Identifier | ManyToOne | `WBArea_Permanent_Identifier IS NOT NULL` | 65911 |
| 9 | `flowline_to_fcode` | nhd-flowline | FCode | nhd-fcode | FCode | ManyToOne | | 1943065 |
| 10 | `waterbody_to_fcode` | nhd-waterbody | FCode | nhd-fcode | FCode | ManyToOne | | 112407 |
| 11 | `area_to_fcode` | nhd-area | FCode | nhd-fcode | FCode | ManyToOne | | 13245 |
| 12 | `flowline_to_hu8` | nhd-flowline | `huc8` D | wbd-hu8 | HUC8 | ManyToOne | | 1943053 |
| 13 | `waterbody_to_hu8` | nhd-waterbody | `huc8` D | wbd-hu8 | HUC8 | ManyToOne | `ReachCode IS NOT NULL` | 101162 |
| 14 | `hu12_to_hu10` | wbd-hu12 | `huc10` D | wbd-hu10 | HUC10 | ManyToOne | | 4453 |
| 15 | `hu10_to_hu8` | wbd-hu10 | `huc8` D | wbd-hu8 | HUC8 | ManyToOne | | 1024 |
| 16 | `hu8_to_hu6` | wbd-hu8 | `huc6` D | wbd-hu6 | HUC6 | ManyToOne | | 131 |
| 17 | `hu6_to_hu4` | wbd-hu6 | `huc4` D | wbd-hu4 | HUC4 | ManyToOne | | 19 |
| 18 | `hu4_to_hu2` | wbd-hu4 | `huc2` D | wbd-hu2 | HUC2 | ManyToOne | | 13 |
| 19 | `flowline_vpuid_to_hu4` | nhd-flowline | VPUID | wbd-hu4 | HUC4 | ManyToOne | | 1943065 |
| 20 | `catchment_vpuid_to_hu4` | nhdplus-catchment | VPUID | wbd-hu4 | HUC4 | ManyToOne | | 1829200 |
| 21 | `waterbody_vpuid_to_hu4` | nhd-waterbody | VPUID | wbd-hu4 | HUC4 | ManyToOne | | 112407 |
| 22 | `area_vpuid_to_hu4` | nhd-area | VPUID | wbd-hu4 | HUC4 | ManyToOne | | 13245 |
| 23 | `sink_vpuid_to_hu4` | nhdplus-sink | VPUID | wbd-hu4 | HUC4 | ManyToOne | | 29270 |
| 24 | `flowline_vaa_vpuid_to_hu4` | nhdplus-flowline-vaa | VPUID | wbd-hu4 | HUC4 | ManyToOne | | 1871527 |
| 25 | `eromma_vpuid_to_hu4` | nhdplus-eromma | VPUID | wbd-hu4 | HUC4 | ManyToOne | | 1871527 |
| 26 | `hu12_vpuid_to_hu4` | wbd-hu12 | VPUID | wbd-hu4 | HUC4 | ManyToOne | | 4453 |

Derived columns, each with its `"sql"` and the `"column"` that expression reads: `nhd-flowline.huc8` and `nhd-waterbody.huc8` are `SUBSTRING(ReachCode, 1, 8)` on `ReachCode`; `wbd-hu12.huc10` is `SUBSTRING(HUC12, 1, 10)` on `HUC12`; `wbd-hu10.huc8` `SUBSTRING(HUC10, 1, 8)` on `HUC10`; `wbd-hu8.huc6` `SUBSTRING(HUC8, 1, 6)` on `HUC8`; `wbd-hu6.huc4` `SUBSTRING(HUC6, 1, 4)` on `HUC6`; `wbd-hu4.huc2` `SUBSTRING(HUC4, 1, 2)` on `HUC4`. `SUBSTRING`, never `SUBSTR` (Verified fact 10).

Declared keys: `nhd-flowline` `["NHDPlusID"]`, `nhdplus-flowline-vaa` `["NHDPlusID"]`, `nhdplus-eromma` `["NHDPlusID"]`, `nhd-fcode` `["FCode"]`, `wbd-hu2`…`wbd-hu12` `["HUC2"]`…`["HUC12"]`. `null` for `nhdplus-catchment`, `nhd-waterbody`, `nhd-area`, `nhdplus-sink` (Verified fact 14) and `nhdplus-flow` (an edge list; its `(FromNHDPID, ToNHDPID)` pair was never checked for uniqueness, so it is not declared).

- [ ] **Step 1: Write the failing tests** in `tests/test_relations.py`

```python
def test_every_relation_names_tables_that_exist():
    doc = layout.read_relations()
    names = set(layout.tables_in_group("hydrography"))
    for rel in relations.group("hydrography", doc)["relations"]:
        assert rel["from"] in names, rel["name"]
        assert rel["to"] in names, rel["name"]

def test_every_relation_names_columns_the_built_tables_have():
    # the Review Focus guard against a rename: SHAPE/Shape -> geometry, and any
    # column dropped in the prepare step. Skipped until the tables are built.
    doc = layout.read_relations()
    for rel in relations.group("hydrography", doc)["relations"]:
        for table, columns in ((rel["from"], rel["from_columns"]), (rel["to"], rel["to_columns"])):
            if not (layout.build_dir(table) / "metadata").exists():
                pytest.skip(f"{table} not built")
            have = relations.schema_columns(table) | set(relations.derived_columns(table, doc))
            assert set(columns) <= have, (rel["name"], table, set(columns) - have)

def test_every_declared_key_names_columns_the_built_table_has():
    # same skip rule; a key on a column that does not exist is the same bug
    doc = layout.read_relations()
    for name in layout.tables_in_group("hydrography"):
        key = relations.primary_key(name, doc)
        if key is None:
            continue
        if not (layout.build_dir(name) / "metadata").exists():
            pytest.skip(f"{name} not built")
        have = relations.schema_columns(name)
        assert set(key) <= have, (name, set(key) - have)

def test_every_table_in_the_group_appears_in_keys():
    keys = relations.group("hydrography")["keys"]
    assert sorted(keys) == sorted(layout.tables_in_group("hydrography"))

def test_no_key_is_declared_where_the_key_did_not_measure_unique():
    keys = relations.group("hydrography")["keys"]
    assert keys["nhdplus-catchment"] is None
    assert keys["nhd-waterbody"] is None
    assert keys["nhd-area"] is None
    assert keys["nhdplus-sink"] is None
    assert keys["nhdplus-flow"] is None
    assert keys["nhd-flowline"] == ["NHDPlusID"]
    assert keys["wbd-hu12"] == ["HUC12"]

def test_every_derived_column_used_by_a_relation_is_declared():
    doc = layout.read_relations()
    for rel in relations.group("hydrography", doc)["relations"]:
        for table, columns in ((rel["from"], rel["from_columns"]), (rel["to"], rel["to_columns"])):
            for c in columns:
                if c.islower():           # the convention: derived columns are lower case
                    assert c in relations.derived_columns(table, doc), (rel["name"], c)

def test_a_derived_column_becomes_its_sql_and_a_plain_column_is_quoted():
    assert relations.column_sql("nhd-flowline", "huc8") == "SUBSTRING(ReachCode, 1, 8)"
    assert relations.column_sql("nhd-flowline", "NHDPlusID") == '"NHDPlusID"'

def test_an_alias_qualifies_the_column_inside_a_derived_expression():
    assert relations.column_sql("nhd-flowline", "huc8", "f") == 'SUBSTRING(f."ReachCode", 1, 8)'
    assert relations.column_sql("nhd-flowline", "NHDPlusID", "f") == 'f."NHDPlusID"'
    assert relations.column_sql("wbd-hu12", "huc10", "t") == 'SUBSTRING(t."HUC12", 1, 10)'
    assert relations.column_sql("wbd-hu8", "HUC8", "t") == 't."HUC8"'

def test_a_derived_join_parses_as_sql():
    # the 7 derived relations are the ones f.<expression> would have broken
    rel = {"from": "nhd-flowline", "from_columns": ["huc8"],
           "to": "wbd-hu8", "to_columns": ["HUC8"]}
    sql = relations.exists_sql(rel, table_ref=lambda n: f"t_{n.replace('-', '_')}")
    assert 'SUBSTRING(f."ReachCode", 1, 8) = t."HUC8"' in sql
    assert "f.SUBSTRING" not in sql and "t.SUBSTRING" not in sql

def test_the_flow_relations_exclude_the_zero_sentinel():
    rels = {r["name"]: r for r in relations.group("hydrography")["relations"]}
    assert rels["flow_from_to_flowline"]["from_where"] == "FromNHDPID <> 0"
    assert rels["flow_to_to_flowline"]["from_where"] == "ToNHDPID <> 0"

def test_exists_sql_builds_one_predicate_per_column_pair_and_honours_from_where():
    rel = {"from": "nhdplus-flow", "from_columns": ["FromNHDPID"],
           "to": "nhd-flowline", "to_columns": ["NHDPlusID"],
           "from_where": "FromNHDPID <> 0"}
    sql = relations.exists_sql(rel, table_ref=lambda n: f"t_{n.replace('-', '_')}")
    assert "t_nhdplus_flow f" in sql and "t_nhd_flowline t" in sql
    assert 'f."FromNHDPID" = t."NHDPlusID"' in sql
    assert "FromNHDPID <> 0" in sql
    assert sql.lstrip().upper().startswith("SELECT COUNT(*)")

def test_relations_of_finds_a_table_on_either_side():
    names = {r["name"] for r in relations.relations_of("nhd-fcode")}
    assert names == {"flowline_to_fcode", "waterbody_to_fcode", "area_to_fcode"}
    assert relations.related_tables("nhd-fcode") == ["nhd-flowline", "nhd-waterbody", "nhd-area"]

def test_every_described_column_exists_in_its_table():
    doc = layout.read_relations()
    for name in layout.tables_in_group("hydrography"):
        if not (layout.build_dir(name) / "metadata").exists():
            pytest.skip(f"{name} not built")
        have = relations.schema_columns(name)
        assert set(relations.column_descriptions(name, doc)) <= have, name

def test_every_key_and_join_column_has_a_description():
    doc = layout.read_relations()
    for name in layout.tables_in_group("hydrography"):
        described = set(relations.column_descriptions(name, doc))
        for c in (relations.primary_key(name, doc) or []):
            assert c in described, (name, c)
        for rel in relations.relations_of(name, doc):
            side = rel["from_columns"] if rel["from"] == name else rel["to_columns"]
            assert set(side) <= described | set(relations.derived_columns(name, doc)), (name, rel["name"])

def test_an_unknown_group_fails_by_name():
    with pytest.raises(SystemExit, match="no-such-group"):
        relations.group("no-such-group")
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest python -m pytest tests/test_relations.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'relations'`.

- [ ] **Step 3: Write `scripts/relations.json` from the two tables above**

Two-space indent, trailing newline, keys in the order the tables give. Write `column_descriptions` from the NHDPlus HR data dictionary — one sentence each, no more — for the columns `relations.column_descriptions` is specified to cover; where the meaning is not certain from the source documentation, say what the column is used for here instead of guessing at what USGS means by it. Each relation's `description` is one or two sentences in the voice of the design's measured-relations table, naming the count that did *not* match where the design gives one (71,538 flowlines with no VAA row; 115,730 with no catchment; **112** sinks with no catchment — the design's 103 is the count that matches neither a catchment nor a flowline, measured as `unmatched` beside `matched_either` in `build/hydro/merged/relations.json`, and 29,270 − 29,158 = 112 is the number for this relation, which joins to the catchment table alone; 407 flowlines pointing at neither a waterbody nor an area; 12 flowlines and 3 waterbodies whose reach code's HUC8 is not in the table).

- [ ] **Step 4: Implement `scripts/relations.py` to the Interfaces block**

`schema_columns` reuses `build_catalog.current_metadata`'s rule for finding the current metadata file — import it rather than re-deriving it, so one module owns that resolution. **Import it inside `schema_columns`, not at module scope**: `build_catalog` imports `duckdb` and `fastavro` at module scope, and `scripts/relations.py` is imported by commands that carry neither (Task 10 Step 4's heredoc among them). Nothing else in `relations.py` needs a third-party module, so the module itself stays pure stdlib.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS, with the two build-dependent tests reporting `skipped` until Part 2 builds the tables.

- [ ] **Step 6: Commit**

```bash
git add scripts/relations.json scripts/relations.py tests/test_relations.py
git commit -m "feat: record the hydrography relations in one place"
```

---

## Task 3: `scripts/hydro_source.py` — reproducible from the USGS URLs

**Files:**
- Create: `scripts/hydro_source.py`
- Create: `tests/test_hydro_source.py`
- Read, do not modify: `/private/tmp/claude-501/s/397999502111/scratchpad/hydro-pilot/` (`download.sh`, `pipeline.py`, `merge.py`, `merge_wbd.py`)

**Interfaces:**
- Consumes: nothing from other tasks.
- Produces, in `scripts/hydro_source.py`:
  - `UNITS: tuple[str, ...]` — `("1801", ..., "1810")`.
  - `ZIP_URL = "https://prd-tnm.s3.amazonaws.com/StagedProducts/Hydrography/NHDPlusHR/Beta/GDB/NHDPLUS_H_{unit}_HU4_GDB.zip"`
  - `LAYERS: dict[str, str]` — collection folder name to geodatabase layer name, the 15 pairs of Task 1's table.
  - `BIGINT_CASTS: dict[str, tuple[str, ...]]` — collection folder name to the columns the design lists as DOUBLE in the source and BIGINT here: `NHDPlusID` everywhere it occurs, `FromNHDPID`/`ToNHDPID` on `nhdplus-flow`, and on `nhdplus-flowline-vaa` the ten the design names (`FromNode`, `ToNode`, `HydroSeq`, `LevelPathI`, `TerminalPa`, `UpLevelPat`, `UpHydroSeq`, `DnLevelPat`, `DnHydroSeq`, `DnMinorHyd`).
  - `download(unit: str, *, dest: Path) -> Path` — the extracted `.gdb` directory; a no-op when it is already there.
  - `cast_losslessly(con, relation: str, columns: Iterable[str]) -> str` — the full SELECT list for `relation`, each named column wrapped in `CAST("<col>" AS BIGINT)` and every other column kept in place and in order, after checking on `con` that no value in those columns differs from its own `floor`. `SystemExit` naming the first column whose cast would lose a value. Separate from `extract` so it can be tested without a geodatabase.
  - `extract(gdb: Path, layer: str, *, dest: Path) -> Path` — one layer of one unit to Parquet via DuckDB `ST_Read`, `OBJECTID` dropped, `ST_Force2D` on the geometry, and the `BIGINT_CASTS` applied through `cast_losslessly`.
  - `merge(name: str, *, parquet_dir: Path, dest: Path) -> int` — the 10 per-unit files to one, returning the row count. For `wbd-*` it keeps one row per HUC code — the latest `LoadDate`, tie-broken by vertex count and then by unit number, exactly as the pilot's `merge_wbd.py` does. For `nhd-fcode` it keeps the distinct rows of one unit. For everything else it concatenates.
  - `main(argv: list[str] | None = None) -> int` — `python scripts/hydro_source.py [--download] [--extract] [--merge] [--all]`, writing into `build/hydro/src`, `build/hydro/parquet/<unit>` and `build/hydro/merged`.

- [ ] **Step 1: Write the failing tests**

Test only the pure parts; the download and the geodatabase read need 11 GB and are exercised in Part 2.

```python
def test_every_layer_maps_to_a_table_in_the_group():
    assert sorted(hydro_source.LAYERS) == sorted(layout.tables_in_group("hydrography"))

def test_the_zip_url_names_a_unit():
    assert hydro_source.ZIP_URL.format(unit="1803").endswith("NHDPLUS_H_1803_HU4_GDB.zip")
    assert len(hydro_source.UNITS) == 10

def test_every_bigint_cast_target_is_a_table_in_the_group():
    for name in hydro_source.BIGINT_CASTS:
        assert name in layout.tables_in_group("hydrography")

def test_the_vaa_casts_are_the_ten_the_design_names():
    assert set(hydro_source.BIGINT_CASTS["nhdplus-flowline-vaa"]) == {
        "NHDPlusID", "FromNode", "ToNode", "HydroSeq", "LevelPathI", "TerminalPa",
        "UpLevelPat", "UpHydroSeq", "DnLevelPat", "DnHydroSeq", "DnMinorHyd"}

def test_a_lossless_bigint_cast_names_every_column(tmp_path):
    con = duckdb.connect()
    con.execute("CREATE TABLE src AS SELECT 7.0::DOUBLE AS NHDPlusID, 'a' AS Name")
    select = hydro_source.cast_losslessly(con, "src", ["NHDPlusID"])
    assert 'CAST("NHDPlusID" AS BIGINT)' in select
    assert con.execute(f"SELECT {select} FROM src").fetchone() == (7, "a")

def test_a_lossy_bigint_cast_fails_naming_the_column(tmp_path):
    con = duckdb.connect()
    con.execute("CREATE TABLE src AS SELECT 1.5::DOUBLE AS NHDPlusID")
    with pytest.raises(SystemExit, match="NHDPlusID"):
        hydro_source.cast_losslessly(con, "src", ["NHDPlusID"])

def test_merging_the_watershed_layers_keeps_one_row_per_code(tmp_path):
    # two per-unit parquets, same HUC8 '18010101' twice with different LoadDate
    # and different vertex counts; merge keeps the later LoadDate
    (tmp_path / "out").mkdir()
    for unit, load_date in (("1801", "2024-01-01"), ("1802", "2025-06-01")):
        (tmp_path / unit).mkdir()
        duckdb.connect().execute(
            f"COPY (SELECT '18010101' AS HUC8, DATE '{load_date}' AS LoadDate, "
            f"'{unit}' AS VPUID) TO '{tmp_path / unit / 'wbd-hu8.parquet'}' (FORMAT PARQUET)")
    assert hydro_source.merge("wbd-hu8", parquet_dir=tmp_path, dest=tmp_path / "out") == 1
    out = tmp_path / "out" / "wbd-hu8.parquet"
    assert duckdb.connect().execute(
        f"SELECT VPUID FROM read_parquet('{out}')").fetchone()[0] == "1802"
```

The cast check is therefore split out of `extract`, which needs a geodatabase: `cast_losslessly(con, relation: str, columns: Iterable[str]) -> str` returns the full SELECT list for `relation` with each named column wrapped in `CAST(... AS BIGINT)` and every other column kept in place, after checking on `con` that no value in those columns differs from its own `floor`; `SystemExit` naming the first column that does. `extract` builds its SELECT with it.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" python -m pytest tests/test_hydro_source.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'hydro_source'`.

- [ ] **Step 3: Implement `scripts/hydro_source.py`**

Consolidate the pilot's `download.sh`, `pipeline.py`, `merge.py` and `merge_wbd.py`; keep their SQL where it already works. One module docstring records the source, its DOIs and that NHDPlus HR is frozen, in the words of the design's "The data" section.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/hydro_source.py tests/test_hydro_source.py
git commit -m "feat: rebuild the hydrography sources from the USGS URLs"
```

---

## Task 4: `scripts/prepare_hydro.py`, `convert.sh` on layout, and the non-spatial writer

**Files:**
- Create: `scripts/prepare_hydro.py`
- Create: `scripts/sources-hydro.tsv`
- Modify: `scripts/convert.sh` (the `ROOT`/`--location` composition, a `SOURCES` and an `IN_DIR` variable, a `PRESORTED` variable)
- Create: `scripts/build_hydro_attribute_tables.py`
- Create: `tests/test_prepare_hydro.py`

**Interfaces:**
- Consumes: `layout.tables_in_group`, `layout.is_spatial`, `layout.geometry_column`, `layout.table_location`, `layout.build_dir`, `relations.primary_key`, and `catalog_session.catalog_session` / `catalog_session.snapshot_rows` as `scripts/build_mangrove_annual.py` uses them.
- Produces, in `scripts/prepare_hydro.py`:
  - `MERGED: Path` — `REPO / "build" / "hydro" / "merged"`, read-only to this module.
  - `PREPARED: Path` — `REPO / "build" / "hydro" / "prepared"`.
  - `CA_FRAME = "ST_Extent(ST_MakeEnvelope(-124.91, 32.13, -109.76, 52.89))"` — one Hilbert frame for every spatial table, the union of the 11 measured bounding boxes rounded outward, so the curve is comparable across tables rather than refitted per table. (`wbd-hu2` is what reaches 52.89: region 18's HUC2 polygons include neighbouring regions.)
  - `source_geometry_column(con, path: Path) -> str | None` — the first `GEOMETRY`-typed column of a merged Parquet, or `None`.
  - `prepare(name: str, *, con=None) -> Path` — writes `PREPARED/<name>.parquet` from `MERGED/<name>.parquet`: renames the geometry column to `geometry`, keeps every other column and its order, and for a spatial table orders by `ST_Hilbert(geometry, CA_FRAME)`. Never writes into `MERGED`.
  - `main(argv: list[str] | None = None) -> int` — `python scripts/prepare_hydro.py [NAME ...]`, default every table in the group.
- Produces, in `scripts/build_hydro_attribute_tables.py`:
  - `TABLES: tuple[str, ...]` — the four `not layout.is_spatial` names.
  - `build(name: str) -> dict` — writes the Iceberg table for one attribute table through the local REST catalog in `build/warehouse-hydro`, as one `CREATE TABLE … WITH ('format-version' = '3', 'write.target-file-size-bytes' = …, 'write.parquet.row-group-size-bytes' = …) AS SELECT * FROM read_parquet(<prepared>) ORDER BY <key or first column>`, then copies the table directory to `layout.build_dir(name)` and writes `build/tables/<name>.build.json` in the shape `build_mangrove_annual.py` writes. Returns that document.
  - `main(argv: list[str] | None = None) -> int`

**`scripts/sources-hydro.tsv`.** Same three-column shape as `scripts/sources.tsv` — name, source path, gpio options — but the second column is ignored by `convert.sh` when `IN_DIR` is set, so write the merged file's basename there for the record. Options, following the precedent in `sources.tsv` (4 MB row groups / 32 MB files for mid-sized tables, 8/64 for the largest, defaults for the tiny ones):

| name | options |
|---|---|
| `nhd-flowline` | `--row-group-size-mb 8 --target-file-size-mb 64` |
| `nhdplus-catchment` | `--row-group-size-mb 8 --target-file-size-mb 64` |
| `nhd-waterbody` | `--row-group-size-mb 4 --target-file-size-mb 32` |
| `nhd-area` | `--row-group-size-mb 4 --target-file-size-mb 32` |
| `nhdplus-sink` | `--row-group-size-mb 4 --target-file-size-mb 32` |
| `wbd-hu2` … `wbd-hu6` | (none) |
| `wbd-hu8`, `wbd-hu10`, `wbd-hu12` | `--row-group-size-mb 4 --target-file-size-mb 32` |

The four attribute tables are not in this file; `build_hydro_attribute_tables.py` uses `write.target-file-size-bytes = 64 MiB` and `write.parquet.row-group-size-bytes = 8 MiB` for `nhdplus-flow`, `nhdplus-flowline-vaa` and `nhdplus-eromma`, and DuckDB's defaults for `nhd-fcode` (122 rows).

- [ ] **Step 1: Write the failing tests**

Each of the first three tests monkeypatches **both** `MERGED` and `PREPARED` to directories under `tmp_path`, so no test writes into `build/hydro/prepared/`.

```python
def _fixture(tmp_path, monkeypatch, name, columns):
    """One merged parquet under a monkeypatched MERGED/PREPARED pair."""
    monkeypatch.setattr(prepare_hydro, "MERGED", tmp_path / "merged")
    monkeypatch.setattr(prepare_hydro, "PREPARED", tmp_path / "prepared")
    (tmp_path / "merged").mkdir(); (tmp_path / "prepared").mkdir()
    con = duckdb.connect(); con.execute("INSTALL spatial; LOAD spatial;")
    con.execute(f"COPY (SELECT {columns}) TO "
                f"'{tmp_path / 'merged' / (name + '.parquet')}' (FORMAT PARQUET)")

GEOM = "ST_Point(-120.0, 38.0)::GEOMETRY('EPSG:4269') AS SHAPE"

def test_the_prepared_file_calls_its_geometry_column_geometry(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch, "nhdplus-sink", f"1 AS NHDPlusID, {GEOM}")
    out = prepare_hydro.prepare("nhdplus-sink")
    cols = duckdb.connect().execute(f"DESCRIBE SELECT * FROM read_parquet('{out}')").fetchall()
    assert [c[0] for c in cols][-1] == "geometry"
    assert "EPSG:4269" in [c[1] for c in cols][-1]

def test_preparing_keeps_every_other_column_and_its_order(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch, "nhdplus-sink", f"1 AS a, 'x' AS b, {GEOM}")
    out = prepare_hydro.prepare("nhdplus-sink")
    cols = duckdb.connect().execute(
        f"DESCRIBE SELECT * FROM read_parquet('{out}')").fetchall()
    assert [c[0] for c in cols] == ["a", "b", "geometry"]

def test_a_table_with_no_geometry_is_copied_without_a_sort(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch, "nhd-fcode", "46006 AS FCode, 'Stream/River' AS Description")
    con = duckdb.connect(); con.execute("INSTALL spatial; LOAD spatial;")
    assert prepare_hydro.source_geometry_column(
        con, prepare_hydro.MERGED / "nhd-fcode.parquet") is None
    out = prepare_hydro.prepare("nhd-fcode")
    assert out.exists()
    cols = duckdb.connect().execute(
        f"DESCRIBE SELECT * FROM read_parquet('{out}')").fetchall()
    assert [c[0] for c in cols] == ["FCode", "Description"]

# the 11 bboxes measured from build/hydro/merged on 2026-12-08/09
MEASURED_BBOXES = [...]      # (xmin, ymin, xmax, ymax) per spatial table, as literals

def test_the_hilbert_frame_covers_every_measured_bbox():
    fxmin, fymin, fxmax, fymax = prepare_hydro.CA_FRAME_BOUNDS
    assert len(MEASURED_BBOXES) == 11
    for xmin, ymin, xmax, ymax in MEASURED_BBOXES:
        assert fxmin <= xmin
        assert fymin <= ymin
        assert fxmax >= xmax
        assert fymax >= ymax

def test_convert_sh_asks_layout_for_the_location():
    text = Path("scripts/convert.sh").read_text()
    assert "layout.py --location" in text
    assert "/standalone/" not in text

def test_the_hydro_sources_file_lists_the_eleven_spatial_tables():
    rows = [l.split("\t")[0] for l in Path("scripts/sources-hydro.tsv").read_text().splitlines() if l.strip()]
    assert rows == [n for n in layout.tables_in_group("hydrography") if layout.is_spatial(n)]

def test_the_attribute_builder_covers_exactly_the_four_tables_with_no_geometry():
    assert set(build_hydro_attribute_tables.TABLES) == {
        "nhdplus-flowline-vaa", "nhdplus-flow", "nhdplus-eromma", "nhd-fcode"}
```

Expose `CA_FRAME_BOUNDS: tuple[float, float, float, float]` beside `CA_FRAME` (`(-124.91, 32.13, -109.76, 52.89)`) so the frame test can read the numbers instead of parsing SQL. Fill `MEASURED_BBOXES` with the 11 spatial tables' bounding boxes, each read once from `build/hydro/merged/<name>.parquet` with `SELECT ST_Extent_Agg(<geom>) …` and then written into the test file as literals — the test must not re-measure 4.4 GB on every run.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" python -m pytest tests/test_prepare_hydro.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'prepare_hydro'`.

- [ ] **Step 3: Implement `scripts/prepare_hydro.py`**

One DuckDB connection with `spatial` loaded, one `COPY (...) TO ... (FORMAT PARQUET, COMPRESSION ZSTD)` per table. Set `threads=1` and `preserve_insertion_order=true` before the sorted COPY, for the reason `build_mangrove_annual.py` records: without them the Hilbert order does not survive into the row groups.

- [ ] **Step 4: Rewire `scripts/convert.sh`**

Replace the duplicated `ROOT`/`standalone` composition and the comment above it with `loc="$(python scripts/layout.py --location "$name")"` and `--location "$loc"`, which removes the one place the path shape was duplicated. Add `SOURCES="${SOURCES:-scripts/sources.tsv}"`, read the loop from `$SOURCES`, add `IN_DIR="${IN_DIR:-build/src}"` for the input file's directory, and add `PRESORTED="${PRESORTED:-}"` which, when non-empty, skips the `gpio sort hilbert` step and converts `$IN_DIR/$name.parquet` directly. The hydrography inputs are already Hilbert-sorted by `prepare_hydro.py` over one shared frame, which `gpio sort hilbert` cannot do (it fits the frame to each file).

- [ ] **Step 5: Implement `scripts/build_hydro_attribute_tables.py`**

Model it on `scripts/build_mangrove_annual.py`: `catalog_session(REPO / "build" / "warehouse-hydro")`, `CREATE SCHEMA IF NOT EXISTS ice.nhdplus_hr`, one `CREATE TABLE ice.nhdplus_hr.<table> … AS SELECT …`, then `shutil.copytree` from `build/warehouse-hydro/nhdplus_hr/<table>` to `layout.build_dir(name)`. Order by the declared key where `relations.primary_key(name)` gives one, by `(FromNHDPID, ToNHDPID)` for `nhdplus-flow`, and by `FCode` for `nhd-fcode`.

- [ ] **Step 6: Run the whole suite**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS.

- [ ] **Step 7: Commit**

```bash
git add scripts/prepare_hydro.py scripts/sources-hydro.tsv scripts/convert.sh \
        scripts/build_hydro_attribute_tables.py tests/test_prepare_hydro.py
git commit -m "feat: prepare and write the hydrography tables by both paths"
```

---

## Task 5: `scripts/static_catalog.py` — render and verify the REST tree

**Files:**
- Create: `scripts/static_catalog.py`
- Create: `tests/test_static_catalog.py`
- Read, do not modify: `/private/tmp/claude-501/s/397999502111/scratchpad/static-catalog-spike/` (`freeze.py`, `static_server.py`)

**Interfaces:**
- Consumes: `layout.tables_in_group`, `layout.namespace_of`, `layout.table_id`, `layout.table_location`, `layout.catalog_base`, `layout.catalog_build_dir`, `layout.build_dir`, and `build_catalog.current_metadata`.
- Produces, in `scripts/static_catalog.py`:
  - `KEYS_FILE = "keys.json"` — the flat map `{object key: path relative to the rendered directory}`. It exists because three keys — `v1/namespaces`, `v1/namespaces/<ns>` and `v1/namespaces/<ns>/tables` — are each **an object and a prefix**, which object storage allows and a POSIX filesystem does not. Every response body is written under `_responses/<key with "/" replaced by "__">.json` and registered in the map. `keys.json` itself is **not** uploaded.
  - `ENDPOINTS: list[str]` — the four the config response advertises: `"GET /v1/{prefix}/namespaces"`, `"GET /v1/{prefix}/namespaces/{namespace}"`, `"GET /v1/{prefix}/namespaces/{namespace}/tables"`, `"GET /v1/{prefix}/namespaces/{namespace}/tables/{table}"`.
  - `REQUIRED_METADATA_KEYS: frozenset[str]` — the eleven DuckDB 2.0.1 fails without, plus `current-snapshot-id`, which it returns zero rows without and no error (Verified fact 5): `format-version`, `table-uuid`, `location`, `last-updated-ms`, `schemas`, `current-schema-id`, `partition-specs`, `default-spec-id`, `current-snapshot-id`, `snapshots`, `sort-orders`, `default-sort-order-id`.
  - `config_response() -> dict` — `{"defaults": {}, "overrides": {}, "endpoints": ENDPOINTS}`. `defaults` and `overrides` are mandatory and must stay, empty, forever; `overrides.prefix` must never be set, because it inserts a path segment into every later request.
  - `list_namespaces_response(namespace: str) -> dict` — `{"namespaces": [[namespace]]}`.
  - `get_namespace_response(namespace: str) -> dict` — `{"namespace": [namespace], "properties": {}}`. DuckDB 2.0.1 never requests this key (Verified fact 3); it is rendered because it is in the REST spec and PyIceberg and icebird may ask for it.
  - `list_tables_response(namespace: str, tables: list[str]) -> dict` — `{"identifiers": [{"namespace": [namespace], "name": t} for t in tables]}`, where each `t` is the underscored table name.
  - `load_table_response(metadata_location: str, metadata: dict) -> dict` — `{"metadata-location": metadata_location, "metadata": metadata, "config": {}}`.
  - `render(group: str, *, dest: Path | None = None, root: str | None = None, tables: list[str] | None = None) -> dict[str, str]` — writes the whole tree for a group into `dest or layout.catalog_build_dir(group)` (removed and recreated first) and returns the key map, also written to `KEYS_FILE`. `tables` defaults to `layout.tables_in_group(group)`; a caller passes a subset only in a test. One load-table key per table, built from `build_catalog.current_metadata(<tables_dir>/<name>)` and `layout.table_location(name, root=root)` — **`build_catalog` is imported inside `render`, not at module scope**, so `scripts/static_catalog.py` (and `scripts/publish.py`, which imports it) stays importable without `duckdb` or `fastavro`; Task 6 Step 2 runs the publish tests with `--with pytest` alone. **Raises `SystemExit` naming the table's load-table key — `v1/namespaces/<ns>/tables/<underscored name>`, so the message carries the table name as SQL spells it — if the metadata's own `location` is not `layout.table_location(name, root=root)`.** That is the guard against rendering a tree while a table is relocated somewhere else.
  - `keys(group: str, tables: list[str] | None = None) -> list[str]` — the object keys `render` produces, without rendering: `v1/config`, `v1/namespaces`, `v1/namespaces/<ns>`, `v1/namespaces/<ns>/tables`, and `v1/namespaces/<ns>/tables/<table>` per table. All extensionless.
  - `verify_tree(group: str, *, dest: Path | None = None, root: str | None = None) -> list[str]` — one line per problem found in an already-rendered tree: a key in `keys(group)` with no file; a body that is not a JSON object; a config body missing `defaults` or `overrides`, or carrying an `overrides["prefix"]`; a load-table body missing `metadata`, or whose `metadata` is missing any of `REQUIRED_METADATA_KEYS`; a load-table response whose `metadata-location` or whose `metadata["location"]` is not under `layout.table_location(name, root=root)`; **any string anywhere in a rendered body that starts with `http://127.0.0.1` or `file://`**; a `metadata["current-snapshot-id"]` that is not among the `snapshots[].snapshot-id` of the same body; a table in `layout.tables_in_group(group)` with no load-table key; a load-table key for a table not in the group.
  - `render` and `serve` both take `tables_dir: Path | None = None`, the directory holding `<name>/metadata` and `<name>/data` per table, defaulting to `layout.REPO / "build" / "tables"` (which is `layout.build_dir(name).parent` for every name). A test or a rehearsal points it at a relocated copy.
  - `serve(group: str, *, dest: Path | None = None, port: int | None = None, root: str | None = None, tables_dir: Path | None = None, tables: list[str] | None = None)` — a context manager yielding `f"http://127.0.0.1:{port}"`, serving the rendered tree **and** the group's tables from one origin, so a local attach works end to end. It picks its port, then calls `render(group, dest=dest, root=root or f"http://127.0.0.1:{port}", tables_dir=tables_dir)` before it starts listening — the load-table bodies name absolute URLs, so the tree can only be rendered against the base it will be served from, and `render`'s own guard then requires that each table's metadata already claims that same root. It reuses `range_server.RangeRequestHandler`'s range and CORS behaviour, and resolves a request path by looking the key up in `keys.json` first, then falling back to `<group>/<name>/table/...` mapped to `tables_dir/<name>/...`. Logs each request to `<dest>/_access.log` in the spike's format.
  - `main(argv: list[str] | None = None) -> int` — `python scripts/static_catalog.py --render GROUP [--root URL]`, `--verify GROUP [--root URL]`, `--keys GROUP`. Exit 1 if `--verify` found a problem.

- [ ] **Step 1: Write the failing tests** in `tests/test_static_catalog.py`

Build a tiny fixture tree from two hand-written metadata documents; no real table needed.

```python
def test_the_config_response_carries_the_two_mandatory_objects_and_no_prefix():
    body = static_catalog.config_response()
    assert body["defaults"] == {} and body["overrides"] == {}
    assert body["endpoints"] == static_catalog.ENDPOINTS
    assert len(static_catalog.ENDPOINTS) == 4

def test_verify_reports_a_config_body_that_sets_a_prefix(tmp_path):
    # render, then add {"prefix": "sdi"} to the config body's overrides
    assert any("prefix" in p for p in static_catalog.verify_tree("hydrography", dest=tmp_path))

def test_verify_reports_a_load_table_body_missing_a_required_metadata_key(tmp_path):
    # render, then delete "current-snapshot-id" from one body's metadata — the key
    # whose absence DuckDB answers with zero rows and no error
    problems = static_catalog.verify_tree("hydrography", dest=tmp_path)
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
    keys = render_fixture(tmp_path)        # the fixture helper below
    both = [k for k in keys if any(o != k and o.startswith(k + "/") for o in keys)]
    assert set(both) == {"v1/namespaces", "v1/namespaces/nhdplus_hr",
                         "v1/namespaces/nhdplus_hr/tables"}
    for k in both:
        assert (tmp_path / keys[k]).is_file()

def test_rendering_refuses_a_table_relocated_somewhere_else(tmp_path):
    # Review Focus 1: a fixture whose metadata["location"] is http://127.0.0.1:9/...
    tables = fixture_tables(tmp_path, location="http://127.0.0.1:9/hydrography/nhd-fcode/table")
    with pytest.raises(SystemExit, match="nhd_fcode"):
        static_catalog.render("hydrography", dest=tmp_path / "cat",
                              tables_dir=tables, tables=["nhd-fcode"])

def test_verify_reports_a_localhost_url_left_in_a_rendered_body(tmp_path):
    keys = render_fixture(tmp_path)
    body = json.loads((tmp_path / keys["v1/namespaces/nhdplus_hr/tables/nhd_fcode"]).read_text())
    body["metadata-location"] = "http://127.0.0.1:8123/hydrography/nhd-fcode/table/metadata/v1.json"
    (tmp_path / keys["v1/namespaces/nhdplus_hr/tables/nhd_fcode"]).write_text(json.dumps(body))
    problems = static_catalog.verify_tree("hydrography", dest=tmp_path)
    assert any("127.0.0.1" in p for p in problems)

def test_verify_reports_a_missing_key(tmp_path):
    keys = render_fixture(tmp_path)
    (tmp_path / keys["v1/namespaces/nhdplus_hr/tables/nhd_fcode"]).unlink()
    problems = static_catalog.verify_tree("hydrography", dest=tmp_path)
    assert len(problems) >= 1
    assert any("nhd_fcode" in p for p in problems)

def test_verify_reports_a_table_with_no_load_table_key(tmp_path):
    # render one table, then verify against the whole 15-table group
    render_fixture(tmp_path, tables=["nhd-fcode"])
    problems = static_catalog.verify_tree("hydrography", dest=tmp_path)
    assert any("nhd_flowline" in p for p in problems)
    assert len(problems) == 14        # one per table in the group that was not rendered

def test_verify_is_silent_on_a_good_tree(tmp_path):
    render_fixture(tmp_path)
    assert static_catalog.verify_tree("hydrography", dest=tmp_path) == []
```

`fixture_tables(tmp_path, *, location=None)` writes one hand-made `<name>/metadata/v1.metadata.json` per fixture table under `tmp_path / "tables"`, carrying every key of `REQUIRED_METADATA_KEYS` and a `location` of `layout.table_location(name)` unless one is given, and returns that directory. `render_fixture(tmp_path, *, tables=None)` calls `static_catalog.render("hydrography", dest=tmp_path, tables_dir=fixture_tables(tmp_path), tables=tables or layout.tables_in_group("hydrography"))` and returns the key map. No real table and no DuckDB is needed.

- [ ] **Step 2: Write the failing integration test**

In the same file, marked so it skips cleanly when nothing is built:

```python
@pytest.mark.skipif(not (layout.build_dir("nhd-fcode") / "metadata").exists(),
                    reason="nhd-fcode is not built")
def test_duckdb_attaches_to_a_locally_served_rendered_tree(tmp_path):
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
```

`nhd-fcode` is the small real table named here: 122 rows and 5 kB. A tree's load-table bodies name absolute URLs, so the tree has to be rendered against the very base URL it will then be served from. `serve` therefore picks its port first and renders with `root=f"http://127.0.0.1:{port}"` before it starts listening, unless the caller passes a `root` of its own — which is why the test needs no `render` call.

- [ ] **Step 3: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests/test_static_catalog.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'static_catalog'`.

- [ ] **Step 4: Implement `scripts/static_catalog.py`**

Import `build_catalog` **inside `render`** and nothing heavy at module scope: `publish.py` imports this module, and Task 6 Step 2 runs the publish tests with `--with pytest` alone. Take the `keys.json`-and-`_responses/` shape from the spike's `freeze.py` and the handler from `scripts/range_server.py`; do not copy the spike's own `static_server.py` wholesale, because this one has to serve the tables too. Bodies are written with `json.dumps(..., indent=1)`; the exact indentation does not matter, only that each file is one JSON object.

- [ ] **Step 5: Run the tests to verify they pass**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS, with the attach test reporting `skipped` until Part 2 builds `nhd-fcode`.

- [ ] **Step 6: Commit**

```bash
git add scripts/static_catalog.py tests/test_static_catalog.py
git commit -m "feat: render and verify a static Iceberg REST catalog tree"
```

---

## Task 6: `publish.py` — the catalog tree, the semantic model and the tiles

**Files:**
- Modify: `scripts/publish.py` (`CONTENT_TYPES`, `content_type`, `upload_files`, `upload_stac`, `remote_objects`, `main`), adding `_cp`, `UPLOAD_ATTEMPTS`, `UPLOAD_BACKOFF_SECONDS`, `_sleep`, `upload_catalog_tree`, `upload_group_extras` and `compare_catalog_tree`
- Modify: `tests/test_publish.py`

**Interfaces:**
- Consumes: `layout.catalog_prefix`, `layout.catalog_build_dir`, `layout.semantic_model_path`, `layout.tiles_path`, `layout.group_names`, `layout.tables_in_group`, `layout.is_spatial`, `static_catalog.KEYS_FILE`, `static_catalog.keys`.
- Produces, in `scripts/publish.py`:
  - `CONTENT_TYPES` gains `".yaml": "application/yaml"`, `".pmtiles": "application/vnd.pmtiles"`, `".jpg": "image/jpeg"`, `".png": "image/png"`, `".md": "text/markdown"`.
  - `content_type(path)` keeps its signature. A **key with no suffix is `application/json`**, not `application/octet-stream`: the only extensionless objects this repository publishes are the REST catalog's responses. The fallback for an unknown suffix stays `application/octet-stream`.
  - `_cp(path: Path, dest: str, content_type: str, *, dry_run: bool = False) -> None` — the one private helper that runs `aws s3 cp`, prints the `upload <dest>` line, and carries the retry described in the last bullet. **Every upload in this module goes through it**: `upload_files`, `upload_stac`, `upload_catalog_tree` and `upload_group_extras` each compose their destination and content type and then call `_cp`, and none of them shells out itself. Three copies of the same `aws s3 cp` loop is how the retry would come to cover only one of them.
  - `upload_catalog_tree(group: str, *, dry_run: bool = False) -> list[str]` — reads `layout.catalog_build_dir(group) / static_catalog.KEYS_FILE` and uploads each body file through `_cp` to `f"{layout.catalog_prefix(group)}/{key}"` with content type `application/json`. `keys.json` is never uploaded. Order: `v1/namespaces/<ns>/tables/<table>` first — **one per table, in `layout.tables_in_group(group)` order**, which is the order `static_catalog.keys` produces and the order the test below pins — then `v1/namespaces/<ns>/tables`, then `v1/namespaces/<ns>`, then `v1/namespaces`, then `v1/config` last — the reverse of the order a client reads them. A missing `v1/config` is fatal at ATTACH while a missing `v1/namespaces` is silently an empty listing (Verified fact 6), so `v1/config` last means a client that arrives mid-upload fails loudly instead of seeing a catalog with no tables in it. `SystemExit` if `keys.json` is absent, naming the render command.
  - `upload_group_extras(group: str, *, dry_run: bool = False) -> list[str]` — the group's semantic model and, for each spatial table, its three tiles paths, each through `_cp` with its own content type, skipping any that is not present on disk and printing one `skip` line for it.
  - `compare_catalog_tree(group: str) -> list[str]` — one line per difference between the rendered tree and the published objects under `layout.catalog_prefix(group)`: a key missing remotely, a size that differs, and an extra remote key under that prefix (**a failure here, unlike for a table**: a stale load-table response for a table that no longer exists would still be served).
  - `remote_objects(prefix)` keeps its signature and **gains pagination**: `aws s3api list-objects-v2` returns at most 1,000 keys and today the code reads one page, so a prefix with more would compare as "missing remotely" for everything past the first page. Loop on `NextContinuationToken` with `--starting-token`, or pass `--page-size 1000` and let `aws` paginate and concatenate — either way the result must be every key under the prefix. This is one of the two gaps the design says a second group makes real.
  - `upload_stac(*, group: str | None = None, dry_run: bool = False) -> list[str]` — the signature gains `group`, keyword-only, defaulting to `None`. With `group=None` it does exactly what it does today, now covering both groups automatically because it already loops over `layout.table_names()` and `layout.config()["groups"]`; it must not be special-cased per group. With `group="hydrography"` it uploads **only** that group's collections (`layout.tables_in_group(group)`), then `f"{group}/catalog.json"`, then the root `catalog.json` — collections first, group catalog next, root last, the same order and for the same reason as the unfiltered form. That is what Task 19 uses, so publishing this branch does not re-upload the 13 `standalone` collections, one of which (`firms-detections-live`) the daily append job rewrites on `main` and whose branch copy would otherwise be rolled back. It must also **skip a group that has no collections in the working tree** rather than failing on a missing file — the design's other known gap. `build_catalog.py` already omits a group catalog for a group with no children, so `upload_stac` must agree with it. Every object goes up through `_cp`.
  - CLI: `--stac` takes an **optional** group (`nargs="?"`, metavar `GROUP`) — `--stac` alone publishes everything as today, `--stac hydrography` only that group plus the root catalog. CLI also gains `--catalog GROUP`, `--extras GROUP`, and accepts `--compare` with `--catalog`.
  - `_cp` **retries a failed upload**, so every caller does. Measured during the colocated-layout migration (2026-12-09): the Source Cooperative gateway answered `An error occurred (520) when calling the UploadPart operation` on large files often enough that one table needed five attempts, and the old code aborted the whole run on the first non-zero exit — and the catalog tree, the STAC documents and the 4.5 GB of tiles would each have bypassed a retry that lived in `upload_files`. New module constants `UPLOAD_ATTEMPTS = 6` and `UPLOAD_BACKOFF_SECONDS = 5`; each `aws s3 cp` is attempted up to `UPLOAD_ATTEMPTS` times, sleeping `UPLOAD_BACKOFF_SECONDS * attempt` between attempts (through a module-level `_sleep` the tests replace), printing one `retry <n>/<max> <dest>` line per retry, and raising the last `CalledProcessError` only after the final attempt. A re-upload of the same key is safe: every object is written whole. The order of files is unchanged by a retry (a later file never starts before an earlier one has succeeded).

- [ ] **Step 1: Write the failing tests** (append to `tests/test_publish.py`)

```python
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

def test_the_catalog_tree_uploads_config_last_and_load_table_first(tmp_path, monkeypatch):
    # a keys.json with the 19 hydrography keys; capture subprocess.run argv
    keys = publish.upload_catalog_tree("hydrography", dry_run=True)
    assert keys[0].endswith("/v1/namespaces/nhdplus_hr/tables/nhd_flowline")
    assert keys[-1].endswith("/v1/config")
    assert keys[-2].endswith("/v1/namespaces")

def test_every_catalog_object_is_uploaded_as_json(tmp_path, monkeypatch):
    # the same keys.json fixture; capture every subprocess.run argv
    calls = []
    monkeypatch.setattr(publish.subprocess, "run",
                        lambda argv, **kw: calls.append(argv) or _ok())
    publish.upload_catalog_tree("hydrography")
    assert len(calls) == 19
    for argv in calls:
        assert argv[:3] == ["aws", "s3", "cp"]
        assert argv[argv.index("--content-type") + 1] == "application/json"

def test_keys_json_is_never_uploaded(tmp_path, monkeypatch):
    # the same keys.json fixture
    keys = publish.upload_catalog_tree("hydrography", dry_run=True)
    assert len(keys) == 19
    assert not any(k.endswith("keys.json") for k in keys)

def test_uploading_a_catalog_tree_that_was_not_rendered_fails_by_name(tmp_path, monkeypatch):
    with pytest.raises(SystemExit, match="--render hydrography"):
        publish.upload_catalog_tree("hydrography")

def test_an_extra_remote_catalog_object_is_a_difference(monkeypatch):
    # list-objects-v2 stub returns a load-table key for a table not in the group
    assert any("retired_table" in d for d in publish.compare_catalog_tree("hydrography"))

def test_the_extras_skip_a_missing_tile_instead_of_failing(tmp_path, monkeypatch):
    keys = publish.upload_group_extras("hydrography", dry_run=True)
    assert not any("nhd-flowline.pmtiles" in k for k in keys)    # nothing on disk in this fixture

def test_listing_a_prefix_with_more_than_a_thousand_keys_reads_every_page(monkeypatch):
    # subprocess.run stub returns page 1 with 1000 Contents and a NextContinuationToken,
    # then page 2 with 7 and none
    assert len(publish.remote_objects("s3://b/p")) == 1007

def test_a_group_with_no_collections_on_disk_is_skipped(tmp_path, monkeypatch):
    # layout.REPO -> tmp_path holding only standalone/*/collection.json
    keys = publish.upload_stac(dry_run=True)
    assert not any("/hydrography/" in k for k in keys)

def test_upload_stac_covers_both_groups(monkeypatch):
    keys = publish.upload_stac(dry_run=True)
    assert any("/hydrography/nhd-flowline/collection.json" in k for k in keys)
    assert any("/standalone/ch-aerodromes/collection.json" in k for k in keys)
    assert keys[-1].endswith("/catalog.json")

def test_scoping_the_stac_upload_to_one_group_leaves_the_other_alone(monkeypatch):
    keys = publish.upload_stac(group="hydrography", dry_run=True)
    assert len(keys) == 17                       # 15 collections, the group catalog, the root
    assert not any("/standalone/" in k for k in keys)
    assert keys[0].endswith("/hydrography/nhd-flowline/collection.json")
    assert keys[-2].endswith("/hydrography/catalog.json")
    assert keys[-1].endswith("/catalog.json")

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
    # the same keys.json fixture; the retry lives in _cp, not in upload_files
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

```

The existing `test_upload_never_issues_a_delete` is not rewritten; extend it so that it also drives `upload_catalog_tree`, `upload_group_extras` and `upload_stac(group="hydrography")` against the same captured-argv stub, and keeps asserting that no captured argv contains `rm`, `delete` or `--delete`.

`_ok()` returns a `subprocess.CompletedProcess(args=[], returncode=0)`, the shape the real `subprocess.run(check=True)` returns.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest python -m pytest tests/test_publish.py -q`
Expected: FAIL on `test_an_extensionless_key_is_published_as_json` — today that returns `application/octet-stream`.

- [ ] **Step 3: Implement the changes in `scripts/publish.py`**

One `aws s3 cp` per object, as the module already does, but now from exactly one place: `_cp`. Rewrite `upload_files` and `upload_stac` to call it before adding `upload_catalog_tree` and `upload_group_extras`, so the new functions have nothing to copy. The upload order is load-bearing for the same reason the table's hint order is.

- [ ] **Step 4: Run the whole suite**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/publish.py tests/test_publish.py
git commit -m "feat: publish the catalog tree, the semantic model and the tiles"
```

---

## Task 7: `build_catalog.py` — collections with no geometry, keys, relations and catalog fields

**Files:**
- Modify: `scripts/build_catalog.py` (`table_facts`, `build_collection`, `lonlat_bbox`, `source_visual_assets`, the group-catalog loop, `main`)
- Modify: `tests/test_build_catalog.py`

**Interfaces:**
- Consumes: `layout` in full (including Task 1's additions), `relations` (Task 2).
- Produces, in `scripts/build_catalog.py`:
  - `OSI_EXT = "https://portolan-sdi.github.io/stac-osi-extension/v0.1.1/schema.json"`, `OSI_VERSION = "0.3.0.dev0"`, `SEMANTIC_MODEL_MEDIA_TYPE = "application/yaml"`.
  - `GROUP_LICENSE: dict[str, str]` — `{"hydrography": "public-domain"}`; a group whose tables have no `source` collection to inherit a license from takes the group's. `providers` for such a table come from a new `"providers"` list on the group's `tables.json` entry.
  - `table_facts(name, entry=None) -> dict` keeps its signature. When the current schema has no geometry field it returns `"geometry": None`, `"crs": None`, `"geometry_types": []`, `"native_bounds": None`, `"files_with_bounds": 0` and skips the geometry-bounds unpacking; it must not raise. The `parquet_metadata` query that reads `geo_types` runs only when there is a geometry column.
  - `group_bbox(group: str) -> list[float]` — the union of `lonlat_bbox` over the group's spatial tables, each rounded to six places. This is the extent a collection with no geometry states, because STAC requires one and the honest answer is "the group's footprint".
  - `preparation_paragraph(name: str) -> str` — the `**Source and preparation.**` paragraph every hydrography collection carries, built from the entry and the group: the USGS source and its HU4 unit zips, public domain, the citation (Moore and others, 2025, USGS SIR 2025-5031, `https://doi.org/10.3133/sir20255031`; data DOI `https://doi.org/10.5066/P9WF0BQI`), that NHDPlus HR is frozen with no updates since February 2025, and then the four preparation facts: coordinates are NAD83 (EPSG:4269) as the source has them; **geometry is 2D** because the source's M measure along the reach has no GeoParquet home and unit 1801's Z was dropped with it (stated only on the collections whose source layer carried M or Z — the flowlines); `OBJECTID` was dropped and the identifier columns `hydro_source.BIGINT_CASTS` names were cast from DOUBLE to BIGINT after checking the cast is lossless; and the geometry column was renamed to `geometry` from the source's `Shape` or `SHAPE`. For a `wbd-*` table it adds that one row per HUC code was kept — the copy with the latest `LoadDate` — because the ten geodatabases repeat boundary polygons across units, and that a few rows belong to neighbouring regions (codes not starting `18`) and were kept. For `nhd-fcode` it adds that this is one copy of a lookup identical in all ten units. For `wbd-hu12` it adds that its `NHDPlusID` matches almost nothing here (15 of 4,453 catchments, no flowlines) and **is not a usable key**.
  - `column_table(facts: dict, name: str) -> list[dict]` — `table:columns`, one `{"name", "type"}` per field, with `"description"` added from `relations.column_descriptions(name)` where there is one. The order is the schema's.
  - `relation_summary(name: str) -> tuple[list[dict], str]` — `(links, prose)`. `links` is one `{"rel": "related", "href": "../<other>/collection.json", "type": "application/json", "title": <other's title>}` per `relations.related_tables(name)`. `prose` is a `**Relations.**` paragraph: one bullet per `relations.relations_of(name)`, naming the other table, the join written as SQL via `relations.column_sql`, the cardinality and the relation's `description` (which carries the measured counts).
  - `lonlat_bbox(name: str, facts: dict, source: dict | None = None) -> list[float]` — `source` becomes optional. **`EPSG:4269` joins `OGC:CRS84` and `EPSG:4326` as a CRS whose manifest bounds are already longitude and latitude** (it is a geographic CRS, which is why the spec's own Hilbert frame states it in lon/lat degrees), so for all 11 spatial hydrography tables the function returns `[round(v, 6) for v in facts["native_bounds"]]` and never looks at `source`. A table whose CRS is none of the three falls back to the source collection's bbox as today, and with no `source` to fall back to it raises `SystemExit` naming the table and its CRS rather than returning nothing. `group_bbox` is built from this, so a wrong answer here would also be the extent of the four collections with no geometry.
  - `build_collection(entry)` adds, for every table in a group where `layout.has_rest_catalog(group)` is true — **not** every group that has a namespace, which `standalone` now does: `iceberg:catalog_uri` (`layout.catalog_base(group)`), `osi:version` (`OSI_VERSION`), `osi:semantic_model_href` (`layout.semantic_model_url(group)`), `OSI_EXT` in `stac_extensions`, a `semantic-model` asset (`href` the same URL, `type` `application/yaml`, `roles` `["osi", "semantic-model"]`), an `osi-semantic-model` link to it, `table:primary_key` **only when `relations.primary_key(name)` is not `None`**, the `related` links, and the `**Relations.**` paragraph. `iceberg:catalog_type` stays `"static"` and `iceberg:authorization_type` `"none"`; `iceberg:rest_prefix` is omitted. `iceberg:table_id` becomes `layout.table_id(name)` for every group — for `standalone` that is still `testbed.<name>` if and only if `standalone` gains `"namespace": "testbed"` in `tables.json`, which Task 1 must add so the field does not change for the 13 existing collections.

    **The consequence to hold on to:** because the catalog-and-OSI block is gated on `layout.has_rest_catalog` and the only other change to a `standalone` collection is `iceberg:table_id`, which Task 1's namespace keeps identical, **regenerating must leave all 13 `standalone` collection.json files byte-identical.** That is the spec's non-goal "No change to the 13 `standalone` tables, their collections or their expectations", and the test below asserts it.
  - For a table with no geometry, `build_collection` omits `table:primary_geometry` and `proj:code`, uses `group_bbox(group)` for the spatial extent, and says in the description that the table carries no geometry and is joined to the spatial tables on the key the relations name.
  - For a table with no `source` key, `build_collection` skips `fetch_json`, takes `title`, `license` and `providers` from the entry and the group, and uses the group's temporal extent: a new `"temporal"` pair on the group's `tables.json` entry, `["2025-02-01T00:00:00Z", null]` for hydrography (NHDPlus HR's last release, open-ended because the data is frozen and undated per feature).
  - `source_visual_assets` is unchanged; a new `local_visual_assets(entry: dict) -> dict` registers the tiles that `layout.tiles_path` names, when the file exists in the working tree, as assets `f"{name}-tiles"` (`application/vnd.pmtiles`, roles `["visual"]`, with a `pmtiles:layers` link alongside), `"styles/default"` (`application/vnd.mapbox.style+json`, roles `["style", "default"]`) and `"thumbnail"` (`image/jpeg`, roles `["thumbnail"]`), each `href` relative to the collection (`./<name>.pmtiles`, `./styles/default.json`, `./<name>.thumb.jpg`).
  - The group catalog for a group with a `semantic_model` gains an `osi-semantic-model` link to it. A STAC Catalog has no `assets`, so the model is a link there and an asset only on the collections.
  - `GROUP_LICENSE` and the group `providers` come from the group's `tables.json` entry, which Task 1 wrote; `build_catalog.py` reads them rather than carrying the strings itself. The constant exists only so a group with neither fails by name instead of writing a collection with no license.
  - `main` writes `layout.update_expected` for every table it measured, as today.

- [ ] **Step 1: Write the failing tests** (append to `tests/test_build_catalog.py`)

Almost every test here calls `build_catalog.build_collection` or `group_bbox`, which read `build/tables/<name>/metadata` — and no hydrography table is built until Tasks 14 and 15. So, exactly as Tasks 2, 5 and 8 do, **mark every test that needs a built table to skip when `(layout.build_dir("nhd-flowline") / "metadata").exists()` is false**, with the table it wants in the reason. A module-level `pytestmark`-style helper is fine:

```python
needs_tables = pytest.mark.skipif(
    not (layout.build_dir("nhd-flowline") / "metadata").exists(),
    reason="the hydrography tables are not built until Task 14/15")
```

Task 15 Step 3 re-runs this file once they are built and requires no skips.

```python
@needs_tables
def test_a_collection_with_no_geometry_states_the_groups_extent(monkeypatch):
    # table_facts stubbed to a geometry-free schema
    doc, _ = build_catalog.build_collection(layout.entry("nhd-fcode"))
    assert "table:primary_geometry" not in doc
    assert "proj:code" not in doc
    assert doc["extent"]["spatial"]["bbox"] == [build_catalog.group_bbox("hydrography")]

def test_a_spatial_hydrography_collection_keeps_epsg_4269():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert doc["proj:code"] == "EPSG:4269"
    assert doc["table:primary_geometry"] == "geometry"

def test_the_catalog_fields_name_the_static_rest_surface():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert doc["iceberg:catalog_type"] == "static"
    assert doc["iceberg:authorization_type"] == "none"
    assert doc["iceberg:table_id"] == "nhdplus_hr.nhd_flowline"
    assert doc["iceberg:catalog_uri"] == (
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest")
    assert "iceberg:rest_prefix" not in doc
    assert doc["iceberg:metadata_location"].startswith(
        "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/nhd-flowline/table/metadata/")

def test_the_primary_key_is_declared_only_where_it_measured_unique():
    flowline, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    waterbody, _ = build_catalog.build_collection(layout.entry("nhd-waterbody"))
    assert flowline["table:primary_key"] == ["NHDPlusID"]
    assert "table:primary_key" not in waterbody

def test_the_table_extension_stays_at_v1_2_0_which_accepts_primary_key():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert "https://stac-extensions.github.io/table/v1.2.0/schema.json" in doc["stac_extensions"]
    assert not any("table/v1.3.0" in e for e in doc["stac_extensions"])

def test_the_semantic_model_is_an_asset_and_a_link():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-fcode"))
    assert doc["osi:version"] == "0.3.0.dev0"
    assert doc["osi:semantic_model_href"].endswith("/hydrography/nhdplus-hr.osi.yaml")
    assert doc["assets"]["semantic-model"]["roles"] == ["osi", "semantic-model"]
    assert doc["assets"]["semantic-model"]["type"] == "application/yaml"
    assert any(l["rel"] == "osi-semantic-model" for l in doc["links"])
    assert build_catalog.OSI_EXT in doc["stac_extensions"]

def test_a_related_link_per_related_collection_and_nothing_else():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-fcode"))
    related = [l["href"] for l in doc["links"] if l["rel"] == "related"]
    assert related == ["../nhd-flowline/collection.json", "../nhd-waterbody/collection.json",
                       "../nhd-area/collection.json"]

def test_the_relation_prose_states_the_join_and_the_measured_counts():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    relations_para = next(p for p in doc["description"].split("\n\n") if p.startswith("**Relations.**"))
    assert "SUBSTRING(ReachCode, 1, 8)" in relations_para
    assert "71,538" in doc["description"]

def test_the_key_and_join_columns_carry_descriptions():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    by_name = {c["name"]: c for c in doc["table:columns"]}
    assert "description" in by_name["NHDPlusID"]
    assert "description" in by_name["ReachCode"]
    assert "description" in by_name["VPUID"]
    assert len(by_name) == 19          # every column is listed, described or not

def test_the_preparation_paragraph_states_the_source_and_what_was_changed():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    prep = next(p for p in doc["description"].split("\n\n") if p.startswith("**Source and preparation.**"))
    assert "10.3133/sir20255031" in prep and "10.5066/P9WF0BQI" in prep
    assert "EPSG:4269" in prep and "2D" in prep
    assert "OBJECTID" in prep and "BIGINT" in prep
    assert "renamed" in prep

def test_a_watershed_collection_says_one_row_per_huc_code_was_kept():
    doc, _ = build_catalog.build_collection(layout.entry("wbd-hu8"))
    assert "LoadDate" in doc["description"]

def test_the_hu12_collection_says_its_nhdplusid_is_not_a_usable_key():
    doc, _ = build_catalog.build_collection(layout.entry("wbd-hu12"))
    assert "not a usable key" in doc["description"]
    assert doc["table:primary_key"] == ["HUC12"]

def test_a_table_whose_source_carried_no_m_does_not_claim_a_dropped_measure():
    doc, _ = build_catalog.build_collection(layout.entry("wbd-hu2"))
    assert "measure along the reach" not in doc["description"]

def test_no_invented_relationship_field():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert not any(k.startswith("osi:relation") for k in doc)

def test_a_hydrography_collection_fetches_no_source_collection(monkeypatch):
    monkeypatch.setattr(build_catalog, "fetch_json", lambda url: pytest.fail(f"fetched {url}"))
    build_catalog.build_collection(layout.entry("nhd-flowline"))

def test_the_license_and_providers_come_from_the_group():
    doc, _ = build_catalog.build_collection(layout.entry("nhd-flowline"))
    assert doc["license"] == "public-domain"
    assert any(p["name"].startswith("U.S. Geological Survey") for p in doc["providers"])

def test_the_local_tiles_are_registered_when_they_exist(tmp_path, monkeypatch):
    # HERE -> tmp_path holding hydrography/nhd-flowline/{nhd-flowline.pmtiles,
    # styles/default.json, nhd-flowline.thumb.jpg}
    assets = build_catalog.local_visual_assets(layout.entry("nhd-flowline"))
    assert assets["nhd-flowline-tiles"]["href"] == "./nhd-flowline.pmtiles"
    assert assets["styles/default"]["roles"] == ["style", "default"]
    assert assets["thumbnail"]["type"] == "image/jpeg"

def test_a_missing_tile_is_simply_absent(tmp_path, monkeypatch):
    assert build_catalog.local_visual_assets(layout.entry("nhd-flowline")) == {}

def test_the_standalone_collections_table_id_does_not_change():
    doc, _ = build_catalog.build_collection(layout.entry("ch-aerodromes"))
    assert doc["iceberg:table_id"] == "testbed.ch_aerodromes"

def test_regenerating_leaves_the_standalone_collections_byte_identical():
    # the spec's non-goal: no change to the 13 standalone tables' collections.
    # `standalone` has a namespace but no iceberg_rest flag, so none of the
    # catalog or OSI fields reach it.
    assert layout.has_rest_catalog("standalone") is False
    for name in layout.tables_in_group("standalone"):
        if layout.is_versioned(name) or not (layout.build_dir(name) / "metadata").exists():
            continue                     # the live table's collection is left alone anyway
        committed = (layout.REPO / layout.collection_path(name)).read_text()
        doc, _ = build_catalog.build_collection(layout.entry(name))
        assert json.dumps(doc, indent=2, ensure_ascii=False) + "\n" == committed, name

def test_an_epsg_4269_table_states_its_own_manifest_bounds():
    facts = {"crs": "EPSG:4269",
             "native_bounds": [-124.4820034, 32.5288315, -114.1312108, 43.3251756]}
    assert build_catalog.lonlat_bbox("nhd-flowline", facts, None) == [
        -124.482003, 32.528832, -114.131211, 43.325176]

def test_a_projected_table_with_no_source_collection_fails_by_name():
    facts = {"crs": "EPSG:3857", "native_bounds": [0.0, 0.0, 1.0, 1.0]}
    with pytest.raises(SystemExit, match="nhd-flowline"):
        build_catalog.lonlat_bbox("nhd-flowline", facts, None)
```

`test_the_standalone_collections_table_id_does_not_change` and the byte-identity test after it are why Task 1 adds `"namespace": "testbed"` to the `standalone` group and why the catalog block is gated on `iceberg_rest` and not on the namespace: without either, this change would silently rewrite 13 published collections.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests/test_build_catalog.py -q`
Expected: FAIL, `SystemExit: nhd-fcode: no geometry column in the current schema`.

- [ ] **Step 3: Implement the changes in `scripts/build_catalog.py`**

- [ ] **Step 4: Run the whole suite**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/build_catalog.py tests/test_build_catalog.py
git commit -m "feat: generate hydrography collections with keys, relations and the catalog uri"
```

---

## Task 8: `scripts/semantic_model.py` — the Apache Ossie document

**Files:**
- Create: `scripts/semantic_model.py`
- Create: `tests/test_semantic_model.py`

**Interfaces:**
- Consumes: `layout.tables_in_group`, `layout.table_id`, `layout.semantic_model_path`, `relations.group`, `relations.primary_key`, `relations.derived_columns`, `relations.schema_columns`.
- Produces, in `scripts/semantic_model.py`:
  - `OSSIE_VERSION = "0.3.0.dev0"` — the schema's `const`; no other value validates.
  - `SCHEMA_URL = "https://raw.githubusercontent.com/apache/ossie/main/core-spec/ossie-schema.json"`
  - `dataset(name: str, *, doc: dict | None = None) -> dict` — one Ossie `Dataset`: `name` is the underscored table name, `source` is `layout.table_id(name)`, `description` is the table's `tests` line, `primary_key` is `relations.primary_key(name)` when there is one (omitted otherwise), and `fields` is one entry per column of the built table plus one per declared derived column. A plain column's field is `{"name": <column>, "expression": {"sql": '"<column>"'}}`; a derived column's is `{"name": <column>, "expression": {"sql": <its "sql">}, "description": <its "description">}` — the **unaliased** expression, which is what an Ossie field expression needs (Verified fact 10). A `derived_columns` entry also carries a `"column"` key naming the source column `column_sql` qualifies for the join checks; it has no place in an Ossie `Field` and must not be copied into one, because `additionalProperties` is false.
  - `relationship(rel: dict) -> dict` — `{"name", "from", "to", "from_columns", "to_columns", "cardinality", "ai_context"}` only; `from`/`to` are the underscored table names, `from_columns`/`to_columns` the field names (**not** source columns — Verified fact 10), `ai_context` the relation's `description`.
  - `build(group: str) -> dict` — `{"version": OSSIE_VERSION, "name": <model_name>, "description": ..., "datasets": [...], "relationships": [...]}` and nothing else: no `metrics`, no `nonportable_extensions`, because `additionalProperties` is false and there is nothing to put in them.
  - `write(group: str) -> Path` — `build(group)` dumped as YAML to `layout.REPO / layout.semantic_model_path(group)`, with a leading comment block naming the schema URL, `0.3.0.dev0`, that Apache Ossie is incubating with no release, and that this document is generated from `scripts/relations.json`.
  - `main(argv: list[str] | None = None) -> int` — `python scripts/semantic_model.py [GROUP]`, default every group with a `semantic_model`.

  YAML is written with `yaml.safe_dump(..., sort_keys=False)`, so the run needs `--with pyyaml`.

- [ ] **Step 1: Write the failing tests**

```python
def test_the_document_has_only_the_four_top_level_keys_ossie_requires():
    doc = semantic_model.build("hydrography")
    assert list(doc) == ["version", "name", "description", "datasets", "relationships"]
    assert doc["version"] == "0.3.0.dev0"
    assert doc["name"] == "nhdplus_hr"

def test_every_table_in_the_group_is_a_dataset_named_with_underscores():
    doc = semantic_model.build("hydrography")
    assert {d["name"] for d in doc["datasets"]} == {
        n.replace("-", "_") for n in layout.tables_in_group("hydrography")}
    assert all(d["source"].startswith("nhdplus_hr.") for d in doc["datasets"])

def test_a_primary_key_appears_only_where_one_is_declared():
    by_name = {d["name"]: d for d in semantic_model.build("hydrography")["datasets"]}
    assert by_name["nhd_flowline"]["primary_key"] == ["NHDPlusID"]
    assert "primary_key" not in by_name["nhd_waterbody"]

def test_a_derived_join_is_a_field_with_a_substring_expression():
    by_name = {d["name"]: d for d in semantic_model.build("hydrography")["datasets"]}
    fields = {f["name"]: f for f in by_name["nhd_flowline"]["fields"]}
    assert fields["huc8"]["expression"]["sql"] == "SUBSTRING(ReachCode, 1, 8)"
    assert fields["NHDPlusID"]["expression"]["sql"] == '"NHDPlusID"'

def test_no_expression_uses_the_unportable_substr():
    for d in semantic_model.build("hydrography")["datasets"]:
        for f in d["fields"]:
            assert not re.search(r"\bSUBSTR\s*\(", f["expression"]["sql"], re.I)

def test_every_relation_becomes_one_relationship_on_field_names():
    doc = semantic_model.build("hydrography")
    assert len(doc["relationships"]) == 26
    r = next(r for r in doc["relationships"] if r["name"] == "flowline_to_hu8")
    assert r == {"name": "flowline_to_hu8", "from": "nhd_flowline", "to": "wbd_hu8",
                 "from_columns": ["huc8"], "to_columns": ["HUC8"],
                 "cardinality": "ManyToOne", "ai_context": r["ai_context"]}

def test_every_relationship_cardinality_is_one_ossie_allows():
    for r in semantic_model.build("hydrography")["relationships"]:
        assert r["cardinality"] in ("ManyToOne", "OneToOne", "OneToMany")

def test_every_relationship_column_is_a_declared_field_of_its_dataset():
    doc = semantic_model.build("hydrography")
    fields = {d["name"]: {f["name"] for f in d["fields"]} for d in doc["datasets"]}
    for r in doc["relationships"]:
        assert set(r["from_columns"]) <= fields[r["from"]], r["name"]
        assert set(r["to_columns"]) <= fields[r["to"]], r["name"]

def test_the_written_file_lands_where_layout_says_and_names_the_schema(tmp_path, monkeypatch):
    path = semantic_model.write("hydrography")
    assert path.relative_to(layout.REPO).as_posix() == "hydrography/nhdplus-hr.osi.yaml"
    assert "ossie-schema.json" in path.read_text()
    assert yaml.safe_load(path.read_text())["version"] == "0.3.0.dev0"
```

The field tests need the built tables; mark them to skip when `layout.build_dir("nhd-flowline")/"metadata"` is absent, or stub `relations.schema_columns`.

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest --with pyyaml --with "duckdb==2.0.1" --with fastavro python -m pytest tests/test_semantic_model.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'semantic_model'`.

- [ ] **Step 3: Implement `scripts/semantic_model.py`**

- [ ] **Step 4: Run the whole suite**

Run: `uv run --no-project --with pytest --with pyyaml --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/semantic_model.py tests/test_semantic_model.py
git commit -m "feat: generate the Ossie semantic model from scripts/relations.json"
```

---

## Task 9: `finalize.py` for a table with no geometry

**Files:**
- Modify: `scripts/finalize.py` (`read_every_snapshot` at `:139`, `finalize` at `:193-308` — the fatal exit on a missing geometry column is at `:202`, the print that reads `null_geometries` at `:219`, and the `null_counts` comprehension at `:301`)
- Modify: `tests/test_finalize.py`

**Interfaces:**
- Consumes: `layout.is_spatial`, `layout.table_location`, `range_server.serve`, `finalize.rehearsal_symlink` (unchanged — it already derives the group from `layout.group_of`).
- Produces, in `scripts/finalize.py`:
  - `read_every_snapshot(con, url: str, geom: str | None) -> list[dict]` — the signature gains `None` for `geom`. With no geometry column it counts rows, sets `"invalid_geometries": None` and records **`"null_geometries": 0`**; it must not emit `ST_IsValid(None)`. The zero matters: `finalize` reads `s["null_geometries"]` unconditionally at `:219` and `:301`, and `_snapshot_expectation_entries` then records no `null_geometries` key in `expected.json`, because the existing convention is that a count of 0 is stored as absent (`diff_snapshots` reads `s.get("null_geometries", 0)`). So a table with no geometry gets the same expectation shape as a spatial table with no null geometries, and nothing has to special-case it downstream.
  - `finalize(name, descriptions=None) -> int` — when the current schema has no geometry field it skips the over-HTTP bbox and writes `"bbox": None`, `"geometry_column": None`, `"crs": None` into `<name>.snapshots.json`, instead of exiting at `:202`. It still runs the dress rehearsal, the final relocation and `verify`. **No line in `finalize.py` may raise for `geom=None`** — walk the whole function and check each use of the geometry column and of the per-snapshot dict, not just the exit.

- [ ] **Step 1: Write the failing tests**

```python
def test_a_table_with_no_geometry_reads_rows_and_no_validity(tmp_path):
    # read_every_snapshot against a geometry-free fixture served locally, geom=None
    snaps = finalize.read_every_snapshot(con, url, None)
    assert snaps[0]["rows"] == 3
    assert snaps[0]["invalid_geometries"] is None
    assert snaps[0]["null_geometries"] == 0      # a count, so finalize's :219/:301 reads work

def test_a_table_with_no_geometry_records_no_null_geometry_expectation():
    snaps = [{"snapshot_id": "1", "rows": 3, "invalid_geometries": None, "null_geometries": 0}]
    entries = finalize._snapshot_expectation_entries(snaps, {"1": 0})
    assert entries == [{"snapshot_id": "1", "rows": 3}]   # 0 is stored as absent

@pytest.mark.skipif(not (layout.build_dir("nhd-fcode") / "metadata").exists(),
                    reason="nhd-fcode is not built until Task 15")
def test_finalizing_a_table_with_no_geometry_writes_a_null_bbox(tmp_path, monkeypatch):
    rc = finalize.finalize("nhd-fcode")
    doc = json.loads((finalize.TABLES / "nhd-fcode.snapshots.json").read_text())
    assert rc == 0
    assert doc["geometry_column"] is None and doc["bbox"] is None and doc["crs"] is None

def test_the_rehearsal_symlink_uses_the_hydrography_group(tmp_path):
    link = finalize.rehearsal_symlink("nhd-flowline", base=tmp_path)
    assert link.relative_to(tmp_path).as_posix() == "rehearsal/hydrography/nhd-flowline/table"
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" --with fastavro python -m pytest tests/test_finalize.py -q`
Expected: FAIL on `test_a_table_with_no_geometry_reads_rows_and_no_validity` — today `read_every_snapshot` interpolates `geom` into `ST_IsValid(<geom>)` and a `None` makes the query invalid. `test_finalizing_a_table_with_no_geometry_writes_a_null_bbox` reports `skipped` until Task 15 builds `nhd-fcode`; Task 16 Step 1 is where it first runs for real, across all four attribute tables.

- [ ] **Step 3: Implement the changes**

- [ ] **Step 4: Run the whole suite**

Run: `uv run --no-project --with pytest --with pyyaml --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/finalize.py tests/test_finalize.py
git commit -m "feat: finalize a table that carries no geometry"
```

---

## Task 10: `readback.py` — tables with no geometry, and the join checks

**Files:**
- Modify: `scripts/readback.py` (`geometry_column`, `check_table`, `main`), adding `attach`, `check_joins` and `diff_joins`
- Modify: `scripts/expected.json` (a new top-level `"joins"` object)
- Modify: `tests/test_readback.py`

**Interfaces:**
- Consumes: `layout.read_expected`, `layout.update_expected`, `layout.collection_path`, `layout.table_names`, `layout.tables_in_group`, `layout.is_spatial`, `layout.catalog_base`, `layout.table_id`, `layout.group_names`, `layout.has_rest_catalog` (Task 1), `relations.group`, `relations.relations_of`, `relations.exists_sql` (whose `column_sql` now takes the alias — Task 10 passes none of its own).
- Produces, in `scripts/readback.py`:
  - `geometry_column(collection: dict) -> str | None` — `None` when the document has no `table:primary_geometry` **and** declares no `proj:code`; `SystemExit` naming the collection id when it has a `proj:code` but no geometry column, which would mean a spatial collection lost its geometry field. Every one of the 13 published `standalone` collections carries a `proj:code`, so their behaviour is unchanged — but the existing test `test_a_collection_without_a_primary_geometry_fails_by_id` passes the bare fixture `{"id": "sandy-parcels"}`, which under the new rule returns `None` instead of exiting. **Update that test's fixture to `{"id": "sandy-parcels", "proj:code": "EPSG:3566"}`**, which is what the real collection carries; it then still pins the guard the spec wants.
  - `check_table(con, name, *, expected)` keeps its signature and handles `geometry_column(collection) is None`: it runs `select count(*) from iceberg_scan('<url>', snapshot_from_id=<sid>)` with no `count(*) filter (where <geom> is not null)` term, records `"null_geometries": 0` in the observed dict, and prints the same line with no `null_geometries=` suffix. Everything else — the `iceberg:metadata_location` prefix check, `expectation`, `diff_snapshots` — is unchanged, and `diff_snapshots` already treats an absent expectation as 0, so the four attribute tables compare clean.
  - `attach(con, group: str, *, alias: str = "hydro", root: str | None = None) -> None` — runs the one attach statement, verbatim:
    ```sql
    ATTACH '<alias>' AS <alias> (TYPE iceberg, URI '<layout.catalog_base(group, root=root)>',
      AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none',
      DISABLE_MULTI_TABLE_COMMIT true)
    ```
    No credentials, no secret, no `httpfs` secret, and **never `SUPPORT_NESTED_NAMESPACES`** — against a static tree that option loops forever (Verified fact 2). Any exception propagates: **this function never swallows an attach failure.**
  - `read_joins(expected: dict) -> dict[str, int]` — `expected["joins"]`; `SystemExit` naming the key if absent.
  - `diff_joins(expected_joins: dict[str, int], observed: list[tuple[str, int]]) -> list[str]` — pure comparison, no network: one line per relation whose observed count differs, per observed relation with no expectation, and per expected relation not observed.
  - `check_joins(con, group: str, *, expected: dict, alias: str = "hydro", root: str | None = None) -> tuple[list[str], int]` — calls `attach`, then for each relation of `relations.group(group)` runs `relations.exists_sql(rel, table_ref=lambda n: f"{alias}.{layout.table_id(n)}")`, prints one line per relation with the count, the expectation and `OK`/`MISMATCH`, and returns `(diff_joins(...), checked)` — `checked` being how many relations were attempted, so a caller can report coverage. If the attach raises, it returns **one failure line naming the group and the URI**, and `0` checked; it does not return an empty list. Having checked zero relations is itself a failure line naming the group.
  - `main(argv)` gains `--joins [GROUP]` (default every group where `layout.has_rest_catalog(group)` is true — today that is `hydrography` alone; defaulting to "every group with a namespace" would include `standalone`, which has no block in `relations.json`, and `relations.group("standalone")` would exit) and `--local-root URL` (so the rehearsal can run the same checks against `http://127.0.0.1:<port>`). With `--joins` and no table names it runs only the joins; with neither it runs the per-table checks as today. Exit 1 if anything failed.
  - `scripts/expected.json` gains `"joins": {"<relation name>": <expected_matches>}` — 26 entries, seeded from `scripts/relations.json`'s `expected_matches` by a one-off call in Task 10 Step 4. `layout.update_expected` must not drop the key: it writes `data["tables"][name]` into the document it read, so it already preserves it; the test below pins that.

- [ ] **Step 1: Write the failing tests** (append to `tests/test_readback.py`)

```python
def test_a_collection_with_no_geometry_and_no_crs_has_no_geometry_column():
    assert readback.geometry_column({"id": "nhd-fcode"}) is None

def test_the_published_standalone_collections_still_resolve_a_geometry_column():
    for name in layout.tables_in_group("standalone"):
        doc = json.loads((layout.REPO / layout.collection_path(name)).read_text())
        assert readback.geometry_column(doc) is not None, name

def test_the_joins_default_to_the_groups_with_a_catalog_not_the_ones_with_a_namespace():
    assert [g for g in layout.group_names() if layout.has_rest_catalog(g)] == ["hydrography"]
    assert layout.namespace_of("ch-aerodromes") == "testbed"
    assert "standalone" not in layout.read_relations()["groups"]

def test_a_spatial_collection_missing_its_geometry_column_still_fails_by_id():
    with pytest.raises(SystemExit, match="nhd-flowline"):
        readback.geometry_column({"id": "nhd-flowline", "proj:code": "EPSG:4269"})

def test_the_attach_statement_is_the_credential_free_one(monkeypatch):
    seen = []
    readback.attach(FakeCon(seen), "hydrography")
    sql = " ".join(seen[0].split())
    assert "TYPE iceberg" in sql
    assert "URI 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest'" in sql
    assert "AUTHORIZATION_TYPE 'none'" in sql
    assert "ACCESS_DELEGATION_MODE 'none'" in sql
    assert "DISABLE_MULTI_TABLE_COMMIT true" in sql
    assert "SECRET" not in sql.upper() and "KEY" not in sql.upper()
    assert "NESTED_NAMESPACES" not in sql.upper()
    assert "ENDPOINT" not in sql.upper()

def test_a_failed_attach_is_a_failure_not_a_skip(monkeypatch):
    # Review Focus 3
    class Boom:
        def execute(self, sql): raise RuntimeError("HTTP 403")
    failures, checked = readback.check_joins(Boom(), "hydrography", expected=layout.read_expected())
    assert len(failures) == 1
    assert "hydrography" in failures[0] and "iceberg-rest" in failures[0]
    assert "403" in failures[0]
    assert checked == 0

def test_every_relation_has_a_committed_expected_count():
    joins = readback.read_joins(layout.read_expected())
    names = [r["name"] for r in relations.group("hydrography")["relations"]]
    assert sorted(joins) == sorted(names)
    assert joins["flowline_vaa_to_flowline"] == 1871527
    assert joins["flow_from_to_flowline"] == 1907220
    assert joins["flowline_to_hu8"] == 1943053
    assert joins["hu4_to_hu2"] == 13

def test_the_expected_counts_match_the_relations_file_exactly():
    joins = readback.read_joins(layout.read_expected())
    for rel in relations.group("hydrography")["relations"]:
        assert joins[rel["name"]] == rel["expected_matches"], rel["name"]

def test_a_count_that_differs_is_reported_by_relation_name():
    out = readback.diff_joins({"a": 10}, [("a", 9)])
    assert len(out) == 1 and "a" in out[0] and "9" in out[0] and "10" in out[0]

def test_an_unexpected_and_a_missing_relation_are_both_reported():
    assert len(readback.diff_joins({"a": 1}, [("b", 1)])) == 2

def test_the_join_query_names_the_attached_tables():
    rel = {"from": "nhd-flowline", "from_columns": ["FCode"],
           "to": "nhd-fcode", "to_columns": ["FCode"]}
    sql = relations.exists_sql(rel, table_ref=lambda n: f"hydro.{layout.table_id(n)}")
    assert "hydro.nhdplus_hr.nhd_flowline f" in sql and "hydro.nhdplus_hr.nhd_fcode t" in sql

def test_updating_one_tables_expectation_keeps_the_joins(tmp_path, monkeypatch):
    # expected.json monkeypatched to a copy; update_expected then read_joins
    layout.update_expected("nhd-fcode", rows=122, snapshots=[{"snapshot_id": "1", "rows": 122}])
    assert readback.read_joins(layout.read_expected())["hu4_to_hu2"] == 13

```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest --with "duckdb==2.0.1" python -m pytest tests/test_readback.py -q`
Expected: FAIL, `AttributeError: module 'readback' has no attribute 'attach'`.

- [ ] **Step 3: Implement the changes in `scripts/readback.py`**

- [ ] **Step 4: Seed `scripts/expected.json`'s `"joins"` key**

```bash
uv run --no-project python - <<'PY'
import json, pathlib, sys
sys.path.insert(0, "scripts"); import layout, relations
doc = layout.read_expected()
doc["joins"] = {r["name"]: r["expected_matches"]
                for g in layout.group_names() if layout.has_rest_catalog(g)
                for r in relations.group(g)["relations"]}
layout.expected_path().write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n")
print(len(doc["joins"]), "join expectations")
PY
```

Expected: `26 join expectations`. From here on the file is maintained by the generators; nothing hand-edits it.

- [ ] **Step 5: Run the whole suite**

Run: `uv run --no-project --with pytest --with pyyaml --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add scripts/readback.py scripts/expected.json tests/test_readback.py
git commit -m "feat: check the joins over an anonymous attach to the published catalog"
```

---

## Task 11: `scripts/hydro_tiles.py` — PMTiles, a style and a thumbnail per spatial collection

**Files:**
- Create: `scripts/hydro_tiles.py`
- Create: `tests/test_hydro_tiles.py`
- Modify: `.gitignore` (two lines, so the generated binaries are published but never committed)

**Interfaces:**
- Consumes: `layout.tables_in_group`, `layout.is_spatial`, `layout.tiles_path`, `layout.REPO`, `prepare_hydro.PREPARED`.
- Produces, in `scripts/hydro_tiles.py`:
  - `table_names() -> list[str]` — the spatial tables of `hydrography`, in `tables.json` order: `[n for n in layout.tables_in_group("hydrography") if layout.is_spatial(n)]`.
  - `WORK: Path` — `REPO / "build" / "hydro" / "tiles"`, a throwaway Portolan catalog. The repository is not a Portolan catalog, and `portolan add` rewrites its input when the Parquet carries no bbox covering column (Verified fact 16), so the tiles are cut in a scratch catalog from **copies** and the three artifacts are then copied into the collection folder.
  - `init_catalog() -> Path` — `portolan init --auto --license CC0-1.0 --id iceberg-testbed-hydro-tiles` in `WORK`, idempotent (a no-op when `WORK/.portolan/config.yaml` exists).
  - `cut(name: str, *, force: bool = False) -> dict[str, Path]` — copies `PREPARED/<name>.parquet` to `WORK/<name>/<name>.parquet`, runs `portolan add <that file> --pmtiles --datetime 2025-02-01`, and returns `{"pmtiles": ..., "style": ..., "thumbnail": ...}`, the three generated paths. `SystemExit` naming `tippecanoe` if `shutil.which("tippecanoe")` is `None`.
  - `install(name: str, artifacts: dict[str, Path]) -> list[str]` — copies each artifact to `layout.REPO / layout.tiles_path(name, kind)`, creating `styles/`, and returns the repo-relative paths written.
  - `main(argv: list[str] | None = None) -> int` — `python scripts/hydro_tiles.py [NAME ...] [--force]`, default every spatial table of `hydrography`. Prints one line per table with the PMTiles size and the elapsed time, and one `FAILED <name>: <reason>` line without aborting the rest, so one table that tippecanoe cannot finish does not cost the other ten.

  The geometry is EPSG:4269 and tippecanoe reads it as lon/lat; the two differ by under a metre over California, which is well inside a vector tile's own quantisation. One comment line says so.

- Produces, in `.gitignore`, two new lines beside the existing `build/`:

  ```gitignore
  hydrography/*/*.pmtiles
  hydrography/*/*.thumb.jpg
  ```

  `install` writes these into the working tree, beside the collection, because `publish.py --extras` reads them from there — but they are generated binaries and a single PMTiles file for 1.9 M flowlines or 1.8 M catchments can pass GitHub's 100 MiB hard limit, which would reject the Task 21 push after the data is already published. The spec requires these assets to be **published**, not versioned. **`styles/default.json` is committed** — it is small, it is hand-tunable, and `build_catalog.local_visual_assets` registers it as the collection's default style — so no `styles` pattern is added.

- [ ] **Step 1: Write the failing tests**

```python
def test_tiles_are_cut_for_the_eleven_spatial_tables_only():
    assert hydro_tiles.table_names() == [
        n for n in layout.tables_in_group("hydrography") if layout.is_spatial(n)]
    assert len(hydro_tiles.table_names()) == 11

def test_install_puts_the_three_artifacts_where_layout_says(tmp_path, monkeypatch):
    # three touched files in tmp_path; layout.REPO monkeypatched to tmp_path
    written = hydro_tiles.install("nhd-flowline", artifacts)
    assert written == ["hydrography/nhd-flowline/nhd-flowline.pmtiles",
                       "hydrography/nhd-flowline/styles/default.json",
                       "hydrography/nhd-flowline/nhd-flowline.thumb.jpg"]

def test_nothing_is_written_inside_a_tables_location(tmp_path, monkeypatch):
    for p in hydro_tiles.install("nhd-flowline", artifacts):
        assert "/table/" not in p

def test_a_missing_tippecanoe_fails_by_name(monkeypatch):
    monkeypatch.setattr(hydro_tiles.shutil, "which", lambda x: None)
    with pytest.raises(SystemExit, match="tippecanoe"):
        hydro_tiles.cut("nhd-flowline")

def test_the_scratch_catalog_is_under_the_gitignored_build_directory():
    assert hydro_tiles.WORK.is_relative_to(layout.REPO / "build")

def test_the_tiles_and_thumbnails_are_gitignored_but_the_style_is_not():
    lines = (layout.REPO / ".gitignore").read_text().split()
    assert "hydrography/*/*.pmtiles" in lines
    assert "hydrography/*/*.thumb.jpg" in lines
    assert not any("styles" in l for l in lines)

def test_git_agrees_the_three_paths_are_ignored_or_not():
    def ignored(path):
        return subprocess.run(["git", "check-ignore", "-q", path],
                              cwd=layout.REPO).returncode == 0
    assert ignored("hydrography/nhd-flowline/nhd-flowline.pmtiles")
    assert ignored("hydrography/nhd-flowline/nhd-flowline.thumb.jpg")
    assert not ignored("hydrography/nhd-flowline/styles/default.json")
    assert not ignored("hydrography/nhd-flowline/collection.json")
```

- [ ] **Step 2: Run the tests to verify they fail**

Run: `uv run --no-project --with pytest python -m pytest tests/test_hydro_tiles.py -q`
Expected: FAIL, `ModuleNotFoundError: No module named 'hydro_tiles'`.

- [ ] **Step 3: Implement `scripts/hydro_tiles.py`**

- [ ] **Step 4: Run the whole suite**

Run: `uv run --no-project --with pytest --with pyyaml --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add scripts/hydro_tiles.py tests/test_hydro_tiles.py .gitignore
git commit -m "feat: cut PMTiles, a style and a thumbnail for each spatial hydrography collection"
```

---

## Task 12: README — the catalog, the attach recipe and the caveats

**Files:**
- Modify: `README.md` (the "How it is organized" group table; the "Tiles and styles" section; the "Where the data lives" section; "How the tables were made"; "Checking the tables")

**Interfaces:**
- Consumes: nothing. Produces nothing code depends on.

- [ ] **Step 1: Add `hydrography` to the group table and write a `### The hydrography tables` section**

Two paragraphs and the 15-row table from Task 1 Step 2: what the data is, that it is NHDPlus HR region 18, that 11 carry geometry in **EPSG:4269** and 4 carry none, that geometry is **2D** because the source's M (and unit 1801's Z) have no GeoParquet home, and that the geometry column was renamed to `geometry` from the source's `Shape`/`SHAPE`. One sentence says the group holds tables from two writers — `gpio convert iceberg` for the spatial ones, DuckDB through `scripts/rest_catalog.py` for the four with none, because `gpio convert iceberg` refuses a file with no geometry column.

- [ ] **Step 2: Add a `## Attaching to the catalog` section**

The tree, from the design's "The layout" section, and the recipe, with the attach statement spelled exactly as Verified fact 1 gives it (`URI`, not the deprecated `ENDPOINT`), plus one join query over three tables so the section proves what it claims. Four things the section must say, each verified:

- The catalog answers only the protocol's **read** endpoints, and `v1/config` carries no `prefix`, so the paths have none.
- DuckDB reads the table metadata inline from the load-table response, which is why each load-table object is regenerated whenever its table changes — and these tables do not change.
- Do **not** pass `SUPPORT_NESTED_NAMESPACES`: against a static tree it walks `?parent=` forever.
- Use `SHOW ALL TABLES` or `SHOW TABLES FROM hydro.nhdplus_hr`. A bare `SHOW TABLES` after `USE hydro.nhdplus_hr` fails on DuckDB 2.0.1 for a reason that has nothing to do with this catalog.

- [ ] **Step 3: Add a `## Relations` section**

Where the relations live (`scripts/relations.json`), what is generated from them (the Ossie document, each collection's `table:primary_key`, `related` links and `**Relations.**` paragraph, and `scripts/readback.py --joins`), and the three caveats the design requires, each with its evidence:
- Apache Ossie is incubating with no release; `version` is pinned to the `0.3.0.dev0` the schema's `const` demands, and the schema may change.
- `table:primary_key` is merged to the table extension's `main` and is in no release. The collections cite `v1.2.0`, which accepts it; `v1.3.0` would reject it. Link the merged PR.
- The STAC OSI extension defines no relationship field, and its README says relationships belong in the linked model, so no field was invented: the relations are in the Ossie document, in plain `related` links and in the prose.
- A key is declared only where it measured unique. Name the four tables whose key did not, with the measured reason (duplicate identifiers belong to distinct features, differing in `NHDPlusID` and sometimes in the geometry).

- [ ] **Step 4: Extend "Tiles and styles" and "Checking the tables"**

One paragraph saying the hydrography tiles were cut **from this data** with `portolan add --pmtiles` and tippecanoe, unlike the 13 `standalone` collections which reference their source catalog's tiles in place; and that the thumbnails are Portolan's own, because the framed renderer (chiitiler) needs Node 24.12 and this machine has 22.23.2. One sentence says the PMTiles and thumbnails are published to the bucket but gitignored, not committed, while each collection's `styles/default.json` is committed. Add the new commands to the checking section: `scripts/static_catalog.py --verify hydrography`, `scripts/readback.py --joins`, and `scripts/publish.py --compare --catalog hydrography`.

- [ ] **Step 5: Leave the reader-outcome paragraph as a stub**

Add a `### What other readers can do with it` heading with one sentence saying the results are recorded after publishing. Tasks 23 and 24 fill it in. Do not guess at the outcome.

- [ ] **Step 6: Check the links and commit**

Run: `grep -on "](hydrography/[a-z0-9-]*/collection.json\|](hydrography/nhdplus-hr.osi.yaml" README.md | head`
Expected: the links are listed. Their targets arrive in Task 19; say so in the commit message.

```bash
git add README.md && git commit -m "docs: the hydrography group, the attach recipe and the relations caveats"
```

---

# Part 2: the build and the publish

Tasks 13 to 24 run in order on branch `hydrography-catalog`. Each is safe to stop after. Every command assumes:

```bash
cd /Users/cholmes/repos/iceberg-testbed
export AWS_PROFILE=source-coop-svc
export AWS_REQUEST_CHECKSUM_CALCULATION=when_required
export AWS_RESPONSE_CHECKSUM_VALIDATION=when_required
```

and never `--endpoint-url`. `uvx --from awscli aws` if the system `aws` is too old to read the profile's service endpoints.

**One rule for the executor:** every upload in this plan is **additive under `hydrography/`**, plus one overwrite of the root `catalog.json` in Task 19. Proceed without asking. **No task here deletes anything.** If something needs deleting, stop and report instead.

---

## Task 13: prepare the 15 inputs

- [ ] **Step 1: Confirm the merged files are the ones that were measured**

```bash
ls -l build/hydro/merged/*.parquet | wc -l
uv run --no-project --with "duckdb==2.0.1" python - <<'PY'
import duckdb, glob, os
c = duckdb.connect(); c.execute("INSTALL spatial; LOAD spatial;")
for p in sorted(glob.glob("build/hydro/merged/*.parquet")):
    n = c.execute(f"SELECT count(*) FROM read_parquet('{p}')").fetchone()[0]
    print(f"{os.path.basename(p)[:-8]:24s} {n:>9,}")
PY
```

Expected: 15 files, and the row counts of Task 1 Step 2's table exactly. If any differs, stop: `relations.json`'s expectations were measured against these bytes. If the merged files are gone, rebuild them with `scripts/hydro_source.py --all` (about 11 GB of downloads) and re-measure before continuing.

- [ ] **Step 2: Prepare**

```bash
uv run --no-project --with "duckdb==2.0.1" python scripts/prepare_hydro.py
ls -l build/hydro/prepared/*.parquet | wc -l
```

Expected: 15 lines, one per table, each naming the renamed geometry column (`Shape` or `SHAPE` → `geometry`) or saying the table has none; 15 files in `build/hydro/prepared/`, about 4.4 GB. `build/hydro/merged/` is untouched — confirm with `ls -l build/hydro/merged/nhd-flowline.parquet` showing the original mtime.

---

## Task 14: write the 11 spatial tables

- [ ] **Step 1: Convert**

```bash
SOURCES=scripts/sources-hydro.tsv IN_DIR=build/hydro/prepared PRESORTED=1 scripts/convert.sh
```

Expected: 11 `=== <name>` blocks, each printing a size and a data-file count, no `CONVERT FAILED`. `nhd-flowline` and `nhdplus-catchment` are the long ones. Each table's `metadata/*.metadata.json` must record `"location": "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/<name>/table"` — the `--location` now comes from `scripts/layout.py`.

- [ ] **Step 2: Confirm the geometry type and CRS survived**

```bash
uv run --no-project python - <<'PY'
import json, pathlib, sys
sys.path.insert(0, "scripts"); import layout
sys.path.insert(0, "scripts"); import build_catalog
for n in layout.tables_in_group("hydrography"):
    d = layout.build_dir(n)
    if not (d / "metadata").exists(): print(f"{n:24s} not built"); continue
    _, m = build_catalog.current_metadata(d)
    s = next(x for x in m["schemas"] if x["schema-id"] == m["current-schema-id"])
    g = [f for f in s["fields"] if isinstance(f["type"], str) and f["type"].startswith("geometry")]
    print(f"{n:24s} v{m['format-version']} {len(s['fields']):>2} cols "
          f"{g[0]['name'] + ' ' + g[0]['type'] if g else '(no geometry)'}")
    print(f"{'':24s} location {m['location']}")
PY
```

Expected: 11 lines reading `geometry geometry(EPSG:4269)`, `format-version` 3, and a location under `hydrography/<name>/table`. If any reads `geometry` with no CRS, `gpio convert iceberg` dropped the CRS and the design's fallback applies: reproject to `OGC:CRS84` in `prepare_hydro.py` and say so in the README.

---

## Task 15: write the 4 tables with no geometry

- [ ] **Step 1: Build them**

```bash
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/build_hydro_attribute_tables.py
```

Expected: four blocks, each printing the row count (1,871,527 / 2,726,386 / 1,871,527 / 122), a data-file and Puffin count, and `wrote build/tables/<name>`. Four `build/tables/<name>.build.json` sidecars. No table has a Puffin file: nothing here deletes.

- [ ] **Step 2: Confirm all 15 are built and the relations still name real columns**

```bash
uv run --no-project --with pytest --with pyyaml --with "duckdb==2.0.1" --with fastavro \
  python -m pytest tests/test_relations.py -q
```

Expected: PASS with **no skips** — this is the first run where `test_every_relation_names_columns_the_built_tables_have` and `test_every_declared_key_names_columns_the_built_table_has` actually execute. A failure here names the relation and the missing column; fix `relations.json` or the prepare step, not the test.

- [ ] **Step 3: Run the collection tests, which were skipped until now**

```bash
uv run --no-project --with pytest --with pyyaml --with "duckdb==2.0.1" --with fastavro \
  python -m pytest tests/test_build_catalog.py tests/test_semantic_model.py -q
```

Expected: PASS with **no skips**. Task 7's ~24 tests and Task 8's field tests read `build/tables/<name>/metadata` and reported `skipped` through all of Part 1; this is the first run where every number in a hydrography collection is actually measured from the table as written. A failure here is in `build_catalog.py`, `relations.json` or the prepare step — the collections are generated for real in Task 19 and this is the last chance to catch it cheaply.

---

## Task 16: rehearse locally over real HTTP, including the attach

- [ ] **Step 1: Finalize every hydrography table**

```bash
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/finalize.py \
  $(python scripts/layout.py --group-tables hydrography)
```

Expected: 15 dress-rehearsal blocks reading every snapshot at `http://127.0.0.1:<port>/hydrography/<name>/table`, `invalid_geom=0` for the 11 spatial and `invalid_geom=None null_geom=0` for the 4 without (the zero is what keeps `finalize`'s own `null_counts` read working and records no null-geometry expectation), one snapshot each, an over-HTTP bbox for the spatial ones, `OK build/tables/<name>`, and `wrote build/tables/<name>.snapshots.json`. Row counts must equal Task 13 Step 1's. Afterwards every table is relocated back to its https location — which Task 17 depends on.

- [ ] **Step 2: Relocate all 15 to one local root, render, serve, attach, and run the joins**

Step 1 relocated each table to its final https location, and `render` requires a table's metadata to claim the root the tree is rendered against. So the whole group moves to one local root for this step and back afterwards.

```bash
PORT=8205
for n in $(python scripts/layout.py --group-tables hydrography); do
  uv run --no-project --with fastavro python scripts/relocate.py "build/tables/$n" \
    "http://127.0.0.1:$PORT/hydrography/$n/table" || echo "FAILED $n"
done
uv run --no-project --with "duckdb==2.0.1" --with fastavro python - <<'PY'
import sys, duckdb
sys.path.insert(0, "scripts"); import static_catalog, layout, readback
base = "http://127.0.0.1:8205"
rehearsal = static_catalog.rehearsal_dir("hydrography")
with static_catalog.serve("hydrography", dest=rehearsal, port=8205, root=base):
    print("serving", base)
    problems = static_catalog.verify_tree("hydrography", dest=rehearsal, root=base)
    print("verify:", problems or "clean")
    con = duckdb.connect()
    con.execute("INSTALL iceberg; LOAD iceberg; LOAD spatial; LOAD httpfs;")
    # No explicit readback.attach here: check_joins attaches, and DuckDB refuses a
    # second ATTACH under the same alias — which check_joins would then report as an
    # attach failure (Review Focus 3) and the rehearsal would fail spuriously.
    failures, checked = readback.check_joins(con, "hydrography",
                                             expected=layout.read_expected(), root=base)
    print(sorted(r[2] for r in con.execute("SHOW ALL TABLES").fetchall()))
    print("joins:", failures or "all OK", f"({checked} relations checked)")
    raise SystemExit(1 if problems or failures or checked != 26 else 0)
PY
```

Expected: `verify: clean`, 26 `OK` lines, 15 table names, `joins: all OK`, exit 0. This is the whole demo, proved before anything is uploaded. The two long joins (`flow_to_to_flowline`, `catchment_vpuid_to_hu4`) read a lot of Parquet over localhost; allow several minutes. If the exit status is non-zero, fix it here — every later task assumes this passed.

- [ ] **Step 3: Relocate back to the published root, then render and verify the real tree**

```bash
for n in $(python scripts/layout.py --group-tables hydrography); do
  uv run --no-project --with fastavro python scripts/relocate.py "build/tables/$n" \
    "$(python scripts/layout.py --location "$n")" || echo "FAILED $n"
  uv run --no-project --with fastavro python scripts/relocate.py --verify "build/tables/$n" \
    --expect-root "$(python scripts/layout.py --location "$n")"
done
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/static_catalog.py --render hydrography
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/static_catalog.py --verify hydrography
grep -rl "127.0.0.1" build/catalog/hydrography/ build/tables/*/metadata 2>/dev/null
```

Expected: 15 `OK build/tables/<name>: no file:// in any metadata.json, manifest, manifest list or Puffin footer` lines with no `outside root` problems; `19 keys` rendered into `build/catalog/hydrography/`; a clean verify; and the grep printing nothing. **The order matters** (Review Focus 1): render after the relocation, never before, or the published catalog would name `http://127.0.0.1:8205`.

- [ ] **Step 4: Commit the expectations**

```bash
git add scripts/expected.json
git commit -m "chore: record the hydrography row counts and join expectations"
```

---

## Task 17: upload the 15 tables

- [ ] **Step 1: Dry-run one table to see the order**

```bash
uv run --no-project python scripts/publish.py --table nhd-fcode --dry-run
```

Expected: `data/*` first, then `metadata/*.avro`, then the `*.metadata.json`, then `metadata/version-hint.text` last, under `s3://portolan-mirrors/iceberg-testbed/hydrography/nhd-fcode/table/`.

- [ ] **Step 2: Upload, smallest first**

```bash
for n in nhd-fcode wbd-hu2 wbd-hu4 wbd-hu6 wbd-hu8 wbd-hu10 wbd-hu12 \
         nhdplus-sink nhd-area nhd-waterbody nhdplus-flow nhdplus-flowline-vaa \
         nhdplus-eromma nhd-flowline nhdplus-catchment; do
  uv run --no-project python scripts/publish.py --table "$n" || echo "FAILED $n"
done
```

Expected: one `upload` line per file, no `FAILED`. About 4.5 GB. Smallest first so a gateway problem shows up in seconds rather than after `nhdplus-catchment`.

- [ ] **Step 3: Compare every table against what landed**

```bash
for n in $(python scripts/layout.py --group-tables hydrography); do
  uv run --no-project python scripts/publish.py --compare --table "$n" || echo "DIFF $n"
done
```

Expected: `<name>: matches (N files)` fifteen times, no `DIFF`. The large Parquet files compare by size alone, because a multipart ETag is not an MD5.

---

## Task 18: upload the catalog tree

- [ ] **Step 1: Dry-run, to see the order**

```bash
uv run --no-project python scripts/publish.py --catalog hydrography --dry-run
```

Expected: 19 lines, the 15 load-table keys first, then `.../tables`, `.../nhdplus_hr`, `v1/namespaces`, and `v1/config` last. No `keys.json`.

- [ ] **Step 2: Upload and check the headers of the three keys that are also prefixes**

```bash
uv run --no-project python scripts/publish.py --catalog hydrography
BASE=$(python scripts/layout.py --catalog-base hydrography)
for k in v1/config v1/namespaces v1/namespaces/nhdplus_hr v1/namespaces/nhdplus_hr/tables \
         v1/namespaces/nhdplus_hr/tables/nhd_fcode; do
  printf '%-48s ' "$k"
  curl -sI "$BASE/$k" | grep -iE '^(HTTP|content-type|access-control-allow-origin)' | tr '\n' ' '
  echo
done
```

Expected: every line `HTTP/2 200`, `content-type: application/json`, `access-control-allow-origin: *`. `v1/namespaces`, `v1/namespaces/nhdplus_hr` and `v1/namespaces/nhdplus_hr/tables` are each an object **and** a prefix and all three must return 200 — that is the gateway behaviour the design verified on 2026-12-08, re-confirmed here against the real keys.

- [ ] **Step 3: Compare**

```bash
uv run --no-project python scripts/publish.py --compare --catalog hydrography
```

Expected: exit 0, no differences, no extra remote keys.

---

## Task 19: generate and publish the STAC documents, the semantic model and the tiles

- [ ] **Step 1: Cut the tiles**

```bash
uv run --no-project python scripts/hydro_tiles.py
```

Expected: 11 lines, each with a PMTiles size and an elapsed time. `nhdplus-catchment` (1.8 M polygons) and `nhd-flowline` (1.9 M lines) are the long ones; if either prints `FAILED`, go on — the collection then ships with no visual assets and Task 24's README note says which and why. Check the output with `ls hydrography/*/[a-z]*.pmtiles hydrography/*/styles/default.json hydrography/*/*.thumb.jpg | wc -l` (expect 33 when all 11 succeed) and look at two or three thumbnails before accepting them.

- [ ] **Step 2: Merge `origin/main` into the branch before regenerating anything**

```bash
git fetch origin
git merge origin/main -m "chore: merge main before generating the hydrography documents"
git status --porcelain      # expect: empty
```

Expected: a fast-forward or a clean merge commit. The daily `append-live.yml` workflow commits `standalone/firms-detections-live/collection.json` and `scripts/expected.json` to `main` at 05:41 UTC, so the branch is behind by one commit per day since it was cut. **If the merge conflicts, stop and report**; do not resolve it here — `scripts/expected.json` is the only file both sides touch, and which snapshot expectations win is a decision, not a merge. Regenerating the documents before this merge would build `TABLES.md` and the root `catalog.json` from a stale copy of the live collection.

- [ ] **Step 3: Generate the semantic model and the STAC tree**

```bash
uv run --no-project --with pyyaml python scripts/semantic_model.py hydrography
uv run --no-project --with "duckdb==2.0.1" --with fastavro python scripts/build_catalog.py
```

Expected: `hydrography/nhdplus-hr.osi.yaml` with 15 datasets and 26 relationships; then 27 `ok <name>` lines (12 `standalone` + 15 `hydrography`) and one `live firms-detections-live: collection left alone` — 28 tables in all, the live one counted once, `hydrography/catalog.json` with id `iceberg-testbed-hydrography`, 15 `hydrography/*/collection.json`, a root `catalog.json` whose children are the two group catalogs and the external fixtures link, and a refreshed `TABLES.md` with 28 rows. No location warnings.

- [ ] **Step 4: Check the generated documents**

```bash
uv run --no-project python - <<'PY'
import json, pathlib, sys
sys.path.insert(0, "scripts"); import layout, relations
for n in layout.tables_in_group("hydrography"):
    d = json.loads((layout.REPO / layout.collection_path(n)).read_text())
    assert d["iceberg:metadata_location"].startswith(layout.table_location(n) + "/metadata/"), n
    assert d["iceberg:catalog_uri"] == layout.catalog_base("hydrography"), n
    assert d["iceberg:table_id"] == layout.table_id(n), n
    assert d["keywords"][0] == "hydrography", n
    assert d["osi:semantic_model_href"] == layout.semantic_model_url("hydrography"), n
    key = relations.primary_key(n)
    assert d.get("table:primary_key") == key, (n, d.get("table:primary_key"), key)
    assert bool(d.get("table:primary_geometry")) == layout.is_spatial(n), n
    if layout.is_spatial(n):
        assert d["proj:code"] == "EPSG:4269", n
    rel = [l["href"] for l in d["links"] if l["rel"] == "related"]
    assert len(rel) == len(relations.related_tables(n)), n
print("15 hydrography collections check out")
PY
grep -rl "127.0.0.1\|file://\|/standalone/" hydrography/ | head
```

Expected: the script's last line, and the grep printing nothing.

- [ ] **Step 5: Validate**

```bash
uvx --from stac-validator stac-validator catalog.json --recursive 2>&1 | tail -20
portolan check --metadata --no-data . 2>&1 | tail -30
```

Expected: no errors from `stac-validator`. `portolan check` is for information only — this is not a Portolan catalog and it will report rules that do not apply (no `metadata.yaml`, no `versions.json`, no `AGENTS.md`). Record anything it says about the OSI or table extensions; if it reports that `table:primary_key` is rejected, re-check which table-extension URL the collections cite (Verified fact 7: it must be `v1.2.0`).

- [ ] **Step 6: Commit and publish**

Name the document paths, not the `hydrography` directory: the PMTiles and thumbnails in it are gitignored (Task 11) and `git add hydrography` would try to stage them anyway through an explicit pathspec.

```bash
git add catalog.json TABLES.md scripts/expected.json \
        hydrography/catalog.json hydrography/nhdplus-hr.osi.yaml \
        hydrography/*/collection.json hydrography/*/styles/default.json
git status --porcelain hydrography     # expect: only the staged JSON/YAML, no .pmtiles, no .thumb.jpg
git commit -m "feat: publish the hydrography group with its relations and semantic model"
uv run --no-project python scripts/publish.py --stac hydrography
uv run --no-project python scripts/publish.py --extras hydrography
```

Expected: `--stac hydrography` prints **17** `upload` lines — the 15 hydrography collections, `hydrography/catalog.json`, and the root `catalog.json` last — each `application/json`; `--extras` prints the semantic model plus up to 33 tile objects, each with its own content type. The group is named deliberately: a bare `--stac` would re-upload the 13 `standalone` collections, and `standalone/firms-detections-live/collection.json` is rewritten daily on `main` by the append job, so republishing this branch's copy would roll its snapshot id, row count and temporal end backwards. The root `catalog.json` is the one existing object this overwrites, and it is the last one up.

---

## Task 20: verify over HTTPS

- [ ] **Step 1: Read back the 15 hydrography tables**

```bash
uv run --no-project --with "duckdb==2.0.1" python scripts/readback.py \
  $(python scripts/layout.py --group-tables hydrography)
```

Expected: one line per snapshot across the 15 hydrography tables — one snapshot each — every one `OK`, `OK: 15 table(s), no failures`, exit 0. The four with no geometry print no `null_geometries=` suffix.

The run is scoped on purpose. A bare `scripts/readback.py` also reads `standalone/firms-detections-live`, which the daily append job grows on `main`: the branch's `scripts/expected.json` lacks every snapshot appended since Task 19 Step 2's merge, and each would report "snapshot … has no expectation". The full 28-table readback runs after the merge to `main`, as Task 21 Step 2.

- [ ] **Step 2: Run the joins against the published catalog, anonymously**

```bash
unset AWS_PROFILE AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN
uv run --no-project --with "duckdb==2.0.1" python scripts/readback.py --joins hydrography
```

Expected: 26 lines, every one `OK`, exit 0. The profile is unset deliberately: the whole claim is that this needs no credentials. If the attach fails, the output is one failure line naming the group and the URI and the exit status is 1 — it must never report "no failures" (Review Focus 3).

- [ ] **Step 3: Attach by hand and run the demo query**

```bash
uv run --no-project --with "duckdb==2.0.1" python - <<'PY'
import duckdb
con = duckdb.connect()
con.execute("INSTALL iceberg; LOAD iceberg; LOAD spatial; LOAD httpfs;")
con.execute("""ATTACH 'hydro' AS hydro (TYPE iceberg,
  URI 'https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest',
  AUTHORIZATION_TYPE 'none', ACCESS_DELEGATION_MODE 'none',
  DISABLE_MULTI_TABLE_COMMIT true)""")
print(sorted(r[2] for r in con.execute("SHOW ALL TABLES").fetchall()))
print(con.execute("""
  SELECT w.Name, count(*) AS reaches, round(sum(f.LengthKM), 1) AS km
  FROM hydro.nhdplus_hr.nhd_flowline f
  JOIN hydro.nhdplus_hr.wbd_hu8 w ON SUBSTRING(f.ReachCode, 1, 8) = w.HUC8
  JOIN hydro.nhdplus_hr.nhd_fcode c ON f.FCode = c.FCode
  WHERE c.Description LIKE 'Stream/River%'
  GROUP BY 1 ORDER BY km DESC LIMIT 5""").fetchall())
PY
```

Expected: 15 table names and five rows. Paste both into the task's report — this output is what the README's attach section promises.

- [ ] **Step 4: Probe CORS and range reads**

```bash
node scripts/check-tables.mjs
```

`scripts/check-tables.mjs` needs no change: it walks every directory that does not start with `.` and is not `build`, `scripts` or `node_modules` (its skip list, near line 21 — `docs` and `tests` are walked, and simply hold no `collection.json`), and reads each collection's own `iceberg:metadata_location`. Expected: `STATUS.md` with 28 rows, each `200`, CORS `*`, range `206`, current snapshot `matches`.

```bash
git add STATUS.md && git commit -m "chore: refresh STATUS.md with the hydrography tables"
```

---

## Task 21: merge to `main`

- [ ] **Step 1: Run the whole suite from a clean tree, then merge**

```bash
git status --porcelain      # expect: empty
uv run --no-project --with pytest --with pyyaml --with "duckdb==2.0.1" --with fastavro \
  python -m pytest tests -q
git switch main && git pull --ff-only
git merge --no-ff hydrography-catalog -m "feat: hydrography — 15 related tables behind a static Iceberg REST catalog"
git push origin main
```

Expected: the suite passes with no skips; the merge and the push succeed. Nothing in the bucket changes here — the published tree has been live since Task 19. The merge is revertible and the `standalone` group was never touched, so a revert costs only a republish of the root `catalog.json`. If the merge conflicts, it will be on `scripts/expected.json` and on nothing else, because the daily append job writes only that file and the live collection; stop and report rather than resolving it here.

- [ ] **Step 2: Read back all 28 tables, now that `main`'s expectations are in the tree**

```bash
uv run --no-project --with "duckdb==2.0.1" python scripts/readback.py
```

Expected: one line per snapshot across all 28 tables, every one `OK`, `OK: 28 table(s), no failures`, exit 0. This is the full run Task 20 Step 1 deferred: only after the merge does the working tree hold both the hydrography expectations and every snapshot the daily append job has recorded for `standalone/firms-detections-live`. If the live table reports a snapshot with no expectation, the append job ran between the merge and this command — re-pull `main` and run it again rather than editing `expected.json`.

- [ ] **Step 3: Confirm the daily append job is unaffected**

```bash
gh workflow list --all | grep -i append
gh run list --workflow=append-live.yml --limit 3
```

Expected: `active`, and the most recent run successful. This change adds a group; it touches nothing the append job reads except `scripts/publish.py` (new functions only) and `scripts/layout.py` (new functions only). If the most recent run failed, read its log before going on.

---

## Task 22: try icebird against the published catalog

The outcome is recorded, not required. Nothing later in this plan depends on it.

- [ ] **Step 1: Point icebird at the catalog**

```bash
mkdir -p build/readers/icebird && cd build/readers/icebird
npm init -y >/dev/null && npm install icebird
node --input-type=module -e '
import { icebergRead, restCatalogConnect, restCatalogLoadTable, icebergQuery, collect } from "icebird";
const url = "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest";
const step = async (label, fn) => { try { console.log("[OK]  ", label, JSON.stringify(await fn()).slice(0, 300)); }
                                    catch (e) { console.log("[FAIL]", label, e.constructor.name, String(e).slice(0, 300)); } };
const ctx = await restCatalogConnect({ url });
await step("connect", async () => Object.keys(ctx));
let meta;
await step("loadTable nhd_fcode", async () => {
  ({ metadata: meta } = await restCatalogLoadTable(ctx, { namespace: "nhdplus_hr", table: "nhd_fcode" }));
  return { formatVersion: meta["format-version"], location: meta.location }; });
await step("read 3 rows", async () => (await icebergRead({ tableUrl: meta.location, metadata: meta, rowStart: 0, rowEnd: 3 })));
await step("loadTable nhd_flowline (geometry)", async () =>
  Object.keys((await restCatalogLoadTable(ctx, { namespace: "nhdplus_hr", table: "nhd_flowline" })).metadata));
await step("sql join", async () => collect(await icebergQuery({ catalog: ctx,
  query: `SELECT count(*) FROM "nhdplus_hr.nhd_fcode"` })));
' 2>&1 | tee ../../../build/readers/icebird.out
```

- [ ] **Step 2: Record what happened, in one paragraph**

Which calls worked and which did not, with the error class and message for each failure. The geometry tables are the interesting case: icebird is built on hyparquet, which may or may not decode an Iceberg v3 `geometry` type. A failure is a finding, not a defect in this catalog — but if `restCatalogConnect` itself fails, say what it requested (its README documents no OAuth requirement for an unauthenticated catalog) and whether a missing endpoint in `v1/config`'s `endpoints` list explains it. If it does, that is a change to `static_catalog.ENDPOINTS` and a new Task.

---

## Task 23: try PyIceberg against the published catalog

Also recorded, not required.

- [ ] **Step 1: Run the read path**

```bash
mkdir -p build/readers        # Task 22 creates it, but this task must not depend on that
uv run --no-project --with "pyiceberg[pyarrow]" python - <<'PY' 2>&1 | tee build/readers/pyiceberg.out
from pyiceberg.catalog import load_catalog
URI = "https://data.source.coop/portolan-mirrors/iceberg-testbed/hydrography/iceberg-rest"
def step(label, fn):
    try: print(f"[OK]   {label}: {str(fn())[:300]}")
    except Exception as e: print(f"[FAIL] {label}: {type(e).__name__}: {str(e)[:300]}")
cat = load_catalog("hydro", **{"type": "rest", "uri": URI})
step("list_namespaces", cat.list_namespaces)
step("list_tables", lambda: cat.list_tables("nhdplus_hr"))
for t in ("nhd_fcode", "nhdplus_flow", "nhd_flowline"):
    tbl = {}
    step(f"load {t}", lambda t=t: tbl.setdefault(t, cat.load_table(f"nhdplus_hr.{t}")).metadata.format_version)
    step(f"schema {t}", lambda t=t: tbl[t].schema())
    step(f"scan {t}", lambda t=t: tbl[t].scan(limit=3).to_arrow().num_rows)
PY
```

- [ ] **Step 2: Record what happened**

Earlier work in this repository found PyIceberg rejects DuckDB-written v3 geometry tables. The new information is **what happens for the four tables with no geometry**: if `nhd_fcode` and `nhdplus_flow` list, load, give a schema and scan, then the static catalog tree is readable by PyIceberg and only the geometry type is the obstacle, which is a much more useful thing to be able to say. Report both outcomes with the exact exception types.

---

## Task 24: record the reader outcomes and close

- [ ] **Step 1: Fill in the README's `### What other readers can do with it`**

One short paragraph per reader — DuckDB 2.0.1, icebird, PyIceberg — saying exactly what each could and could not do, with the error class where one failed and a link to the spike output under `build/readers/` only if the owner wants those committed (they are gitignored; quote the message instead). Say plainly if a reader cannot use the catalog and why, as the design's anti-goals require. If a table shipped without PMTiles, name it here and say the tiling did not finish.

Also note, in one sentence each:
- the semantic model's filename follows the STAC OSI extension's `*.osi.yaml` example; Apache Ossie's own repository uses `*.ossie.yaml`;
- the framed thumbnails were not generated because chiitiler needs Node 24.12 and this machine has 22.23.2; `brew install node@24` and the `portolan-thumbnails` skill is all that stands in the way.

- [ ] **Step 2: Commit, push, and republish the README's reader section**

```bash
git add README.md && git commit -m "docs: what each reader could do with the hydrography catalog"
git push origin main
```

The README is not a published object in this catalog, so there is nothing to upload.

- [ ] **Step 3: Report what is left for the owner**

Do not act on any of these:
- The Portolan spec issue on relations, drafted in `/private/tmp/claude-501/s/397999502111/scratchpad/relations-proposal/proposal.md`. **Do not open it.**
- Whether EPSG:4269 stays or the tables are reprojected to `OGC:CRS84`.
- Whether the catalog tree belongs inside the group or at a top-level path.
- Whether `table:primary_key` should wait for a table-extension release, and whether to move the collections to that release's schema URL when it lands.
- Whether to post the catalog URL to hyparam/icebird issue 73. **Do not comment on it.**

---

## Rollback

Nothing in this plan deletes or overwrites anything the 13 `standalone` tables depend on, except the root `catalog.json`, which Task 19 Step 6 republishes last. If Task 20 fails:

```bash
git revert -m 1 <the merge commit from Task 21 Step 1>     # only if Task 21 has run
git push origin main
uv run --no-project python scripts/publish.py --stac       # restores the previous root catalog.json
```

The unfiltered `--stac` is right here and only here: the revert is what puts the one-group root `catalog.json` back, and after a revert the branch's stale copies of the `standalone` collections are gone from the tree, so re-uploading them is a no-op rather than a rollback of the live collection.

The hydrography objects stay in the bucket, unreferenced and harmless, until the owner decides whether to delete them. Diagnose from the failing readback or join line before trying again: a wrong join count means `relations.json` and the data disagree, and a failed attach means the catalog tree, not the tables.
