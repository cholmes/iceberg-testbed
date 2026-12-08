# Colocated layout: each table lives beside its STAC collection

Status: draft for approval, 2026-12-08.

## Intent

Today the catalog keeps STAC documents in one tree and Iceberg tables in another:

```
catalog.json
single-snapshot/<name>/collection.json
versioned/<name>/collection.json
tables/<name>/{metadata,data}
```

Someone who opens a collection folder sees one JSON file and has to follow a
URL to find the data. This testbed will be copied by other publishers, so its
layout is a precedent. The owner wants the precedent to be: when you control
the data, the table sits in the same folder as the STAC collection that
describes it. Separate locations stay the right answer only when the catalog
describes a table that already lives somewhere else.

The owner also wants the two groups replaced. `single-snapshot` and
`versioned` describe a property that changes (a table gains a snapshot and is
in the wrong folder), and more groups are coming: a relational catalog built
from 3DHP hydrography, and an access-control experiment.

## Goals

- Every collection folder holds its `collection.json` and its Iceberg table.
- No non-Iceberg file sits inside a table's `location` directory.
- Groups are named for something that never changes about a table.
- All 13 tables read back correctly from their new URLs, the versioned ones at
  every snapshot.
- The daily append to `firms-detections-live` targets the new location, and
  is shown to work against it at least locally (see "State of the daily
  append").
- Publishing is a tracked script, so the next move is not a remembered
  command.

## Non-goals

- A catalog server, a static REST catalog, or the relational demo. Those are
  the next project. This layout must leave room for them and nothing more.
- Copying PMTiles, styles or thumbnails into this product. They stay
  referenced in place in their source products, as now.
- Keeping the old URLs alive. The owner has said they can break.
- Rebuilding any table from source. The existing table files are relocated.

## Anti-goals

- A half-moved catalog where some collections point at `tables/` and others
  at the new folders.
- Losing a snapshot of `firms-detections-live` because the daily job appended
  to the old location during the move.
- Deleting the old copies before the new ones have been read back.

## State of the daily append

Checked 2026-12-08: `append-live.yml` has run six times since 2026-12-03 and
failed every time at "Sign in to Source Cooperative" with `Not authorized to
perform sts:AssumeRoleWithWebIdentity`. The role
`portolan-mirrors--github-syncs` does not trust this repository's `main`
branch. Fixing that is a setting in Source Cooperative that only the owner
can change. As a result the published table is still the first seed: one
snapshot, `version-hint.text` reads `1`, and there is no `v2.metadata.json`.

**Fixed later the same day.** Source Cooperative trusts the repository by
GitHub environment (`source-coop`), and the job declared none. Commit
`83377fb` adds `environment: source-coop` to the job. A dry run
(run 48155385091) then signed in, passed the read and write preflight, and
planned an append of 672,376 rows as snapshot 2, uploading nothing. The
published table is still at one snapshot until the next scheduled run.

Two consequences for this change:

- The scheduled job is now live and will append to the old location from its
  next run. Pausing the workflow (step 1) and refreshing the local copy
  (step 2) are real requirements, not precautions.
- The `source-coop` environment was created automatically by that run and
  has no branch restriction, so a workflow on any branch could declare it.
  Restricting it to `main` is a repository setting for the owner.

## The layout

```
catalog.json
standalone/
├── catalog.json
├── ch-aerodromes/
│   ├── collection.json
│   └── table/                  <- the Iceberg `location`
│       ├── metadata/
│       └── data/
├── firms-detections-live/
│   ├── collection.json
│   └── table/
└── ... (13 collections)
```

Published root, unchanged: `https://data.source.coop/portolan-mirrors/iceberg-testbed`.
A table's location becomes `<root>/standalone/<name>/table`.

The git repository holds the same tree without the `table/` directories. Data
has never been in git and still is not.

`table/` exists because of an Iceberg convention: a table owns everything
under its `location`. Maintenance jobs such as Spark's `remove_orphan_files`
delete files under a table's location that the metadata does not reference.
A `collection.json` or thumbnail placed directly beside `metadata/` and
`data/` would be such a file. Nobody runs that job on this catalog, but the
layout will be reused on tables where someone does.

## Approaches

### Where the data lives

1. **Flat `tables/<name>/`, STAC elsewhere (today).** The table URL never
   depends on how the catalog is organized, so regrouping costs nothing. The
   cost is that a collection folder does not contain its data, and the layout
   differs from how Portolan lays out GeoParquet collections.
2. **Table files directly in the collection folder.** The simplest thing to
   look at, and it breaks the "a table owns its location" convention
   described above.
3. **Collection folder with a `table/` subdirectory. Chosen.** Data is beside
   the metadata and the table root stays pure. The cost is that a
   collection's path is now written into every manifest of its table, so
   renaming a collection or moving it between groups means relocating the
   table. The rule that follows: a published collection path is permanent.

The owner picked 3, having weighed the relocation cost. Relocating is a
rewrite of every metadata JSON, manifest list, manifest and Puffin footer,
with lengths restated bottom-up, and a missed path fails later and in a
different reader. That cost is paid once per publish under any layout. The
layout only decides whether a later rename pays it again.

### How collections are grouped

- **A. By demo. Chosen.** A group is a set of tables built together for one
  purpose. The current 13 are `standalone`: independent tables, each
  exercising one reader case. Later groups are siblings, for example
  `hydrography` and `access`. A table never changes which demo it was built
  for, so the folder name cannot go stale.
- **B. By theme** (hydrography, boundaries, hazards). Rejected: these 13 were
  chosen for what they stress in a reader, not for subject, and a relational
  demo's tables would be scattered across themes.
- **C. Flat, keywords only.** Rejected: adding groups later means moving
  folders, which is the relocation this change is meant to make unnecessary.

The owner picked A and accepted `standalone` as the name.

### How the move is carried out

- **Relocate local copies and upload everything. Chosen (my call).** The
  local build directory holds complete copies of all 13 tables, 2.8 GiB.
  Relocate them, upload them to the new prefixes, verify, then delete the old
  ones.
- **Server-side copy the Parquet files, upload only rewritten metadata.**
  Parquet bytes do not change on relocation, so this would move megabytes
  instead of gigabytes. Rejected for now: it depends on the Source
  Cooperative gateway supporting object copy, which is untested, and it adds
  a second code path to save a few minutes on a one-time job.

## What changes

### Configuration and scripts

`scripts/tables.json` is the single source of the root and of each table's
group. Today four scripts rebuild the table URL themselves by appending
`/tables/<name>`. The builder should give them one shared way to derive a
table's location and its STAC path from `tables.json`, so the string
`/table` is written in one place. Known sites:

| File | What it hardcodes today |
| --- | --- |
| `scripts/tables.json` | groups `single-snapshot` and `versioned`, each table's `group` |
| `scripts/build_catalog.py` | `{ROOT}/tables/{name}` twice; writes group catalogs and `TABLES.md` |
| `scripts/finalize.py` | `FINAL_ROOT = .../tables`; rehearsal root; `--all` selects `group == "versioned"` |
| `scripts/convert.sh` | default `ROOT` ending in `/tables`, baked into the table at write time |
| `scripts/append_live.py` | S3 destination `tables/<name>/...`; `versioned/<name>/collection.json`; published root |
| `scripts/dryrun_live.py` | rehearsal root `/tables/<name>` |
| `.github/workflows/append-live.yml` | preflight listing of `tables/`; `versioned/$TABLE/collection.json` in the upload, `git diff` and `git add` |
| `build/readback.py`, `build/readback_versioned.py` | glob `single-snapshot/*`; a fixed list under `versioned/` |

`scripts/check-tables.mjs` walks every directory and reads
`iceberg:metadata_location`, so it needs no change.

`finalize.py --all` and the two readback scripts select tables by group name.
After the change the group no longer says whether a table has history. The
builder should select on the table's own facts (more than one snapshot, or a
`versioned` flag in `tables.json`), not on a folder name.

### Verification becomes tracked

The only check that reads every snapshot over HTTPS is
`build/readback_versioned.py`, and `build/` is gitignored. Move the readback
into `scripts/` as one tracked script that covers all 13 tables: every
snapshot, row counts against the recorded facts, non-null geometry.

The facts it checks against are also gitignored today (`build/summary.json`
and `build/tables/<name>.snapshots.json`). Commit them: one tracked file of
expected row counts per table and per snapshot, written by the scripts that
already compute them, so the readback runs from a clean checkout (my call).
The live table's entry is updated by the append job along with its
collection.

`finalize.py` and `dryrun_live.py` import a Range-capable HTTP handler from
`/Users/cholmes/repos/cng-map-widgets`, a sibling checkout. Put a small
Range-capable handler in `scripts/` and use that instead, so the local
rehearsal does not depend on another repository (my call).

### A publish script

No script publishes the catalog today; the first publish was done by hand.
Add `scripts/publish.py` (or `.sh`) that uploads one table or all of them,
and the STAC documents, to the root in `tables.json`. Requirements:

- Upload order within a table: `data/` first, then `metadata/`, with
  `version-hint.text` last, so a reader never sees a hint that points at a
  missing file.
- Use the `source-coop-svc` AWS profile locally, with no `--endpoint-url`.
  Set `AWS_REQUEST_CHECKSUM_CALCULATION=when_required`, as the append
  workflow already does, because the gateway rejects the default checksum
  header.
- No delete in the normal path. Removing the old prefixes is a separate,
  explicit command (see the migration).
- Set a content type on every object: `application/json` for `.json`,
  `text/plain` for `version-hint.text`, `application/octet-stream` for
  `.avro`, `.parquet` and `.puffin`. Before settling this, read the headers
  of the objects published today and match anything deliberate, including
  any cache header on the root `catalog.json`.
- `append_live.py --upload` already publishes one table's files and its
  collection. It and the publish script must share the upload-order rule
  and the content types, from one place.

### STAC documents

Regenerated by `build_catalog.py`, not edited by hand. One exception needs
code: `build_catalog.py` deliberately leaves a live table's collection alone,
because the append job owns its row count, extent and "Live" paragraph. Its
only way to rewrite one is `--seed-live`, which restates the history as
freshly seeded. Teach `build_catalog.py` to move a live collection: change
its path, `iceberg:metadata_location`, asset href and group keyword, and
leave what the append job wrote untouched (my call; `--seed-live` would
happen to be lossless today only because the append has never succeeded).

- Root `catalog.json` gets one child, `./standalone/catalog.json`, and keeps
  the external link to Colton Loftus's fixtures.
- `standalone/catalog.json` has id `iceberg-testbed-standalone`.
- In each collection, `iceberg:metadata_location` and the `iceberg` asset
  href point at `<root>/standalone/<name>/table/metadata/<file>`.
- Each collection's first keyword is the group name today. It becomes
  `standalone`, and the collection keeps a keyword saying whether it is
  `single-snapshot` or `versioned`, so the distinction stays searchable (my
  call).
- `iceberg:table_id` stays `testbed.<name>`. The namespace is a label in the
  STAC document and in `tables.json`; it is not written into the table's
  files, so changing it later costs no relocation. Whether namespaces should
  follow groups is a question for the catalog project, where they first
  become visible to a reader (my call; the builder should confirm no table
  file carries the name).
- `README.md` and `TABLES.md` describe one group, with a "Snapshots" column
  already carrying the history. The README gains a short section stating the
  layout rule and the reason for `table/`, since this is the part others
  will copy.

## The migration

One pass, in this order. Each step is safe to stop after.

0. **Prove the gateway and the local copies first.**
   - Nothing in this repository has uploaded a file larger than a few
     megabytes through the Source Cooperative gateway; 19 of the 180 files
     are over 50 MB, above the AWS CLI's multipart threshold. Upload one
     large file to its new prefix and read it back. If multipart fails, the
     publish script needs a single-part path.
   - Confirm how deletion behaves on a throwaway prefix created for the
     purpose (recursive delete, or a loop over listed keys).
   - Compare every local file under `build/tables/` with the published
     object of the same key, by size and by checksum where the gateway
     reports one. The local copies date from 2026-12-03/04. Any difference
     stops the migration until it is explained.
1. **Pause the daily append.** Disable `append-live.yml` (`gh workflow
   disable`). If it ran mid-move it would either add a snapshot to the old
   location that the new one never gets, or fail and push a conflicting
   commit.
2. **Refresh the local copy of `firms-detections-live`.** The local build is
   the first seed and goes stale each time the job appends. Download the
   published table so the local copy has every snapshot.
3. **Relocate all 13 local tables** to `<root>/standalone/<name>/table` with
   `scripts/relocate.py`, then `relocate.py --verify --expect-root`. Ten of
   these were written by `gpio convert iceberg` with a `<uuid>.metadata.json`
   name and have never been through `relocate.py`; the builder must confirm
   it handles them, and fix it if not.
4. **Rehearse locally.** Serve the relocated tables over local HTTP at the
   same path shape and read every snapshot, as `finalize.py` does for the
   versioned tables now.
5. **Upload** tables to the new prefixes with the publish script. Old
   prefixes are untouched, so the published catalog still works.
6. **Regenerate and publish STAC**, then commit the repository change:
   new `standalone/` tree, old group folders removed, scripts and workflow
   updated. This is the switch.
7. **Verify over HTTPS**: the tracked readback over every snapshot of every
   table, and `check-tables.mjs` for CORS and range requests. Regenerate
   `STATUS.md`.
8. **Prove the live path.** Run the append workflow by hand once
   (`workflow_dispatch`, not a dry run), confirm a new snapshot lands under
   the new prefix and reads back, then re-enable the schedule. If upstream
   has nothing newer the run commits nothing; in that case a dry run that
   plans against the new location is enough, and the next real append is
   checked by the tracked readback.
9. **Delete the old objects**: `tables/`, `single-snapshot/`, `versioned/`
   under the published root. Only after steps 7 and 8 pass. List what will be
   deleted and confirm the count before running it.
10. **Update outside pointers.** A search of GitHub and the local checkouts
    on 2026-12-08 found two places that use the old paths:
    - `/Users/cholmes/repos/cng-map-widgets`, branch `feat/iceberg-layer`,
      local and unpushed: `examples/iceberg-viewer/verify.mjs` (collection
      URLs under `single-snapshot/` and `versioned/`),
      `packages/stac/test/iceberg-local.test.js` (one `tables/` table URL,
      and the local path `build/tables`). Update these. That is a different
      repository, so it is its own change there, not part of this commit.
    - hyparam/icebird issue 73, which quotes
      `.../tables/mangrove-extent-annual` as a reproduction. The link will
      go dead. Posting the new URL there is the owner's to do or to ask for;
      the builder does not comment on other projects' issues unasked.

    portolan-browser PR 150 and geoparquet-io PR 1482 do not reference this
    catalog. Any other breakage is accepted.

If step 7 fails, the old prefixes and the previous commit are intact: revert
the commit, republish the old STAC documents, re-enable the workflow.

## Constraints

- Iceberg requires absolute URIs in metadata. Every relocation rewrites
  `*.metadata.json`, manifest lists, manifests and Puffin footers. Parquet
  files are byte-identical before and after.
- `append_live.py` refuses to run if the published table's `location` differs
  from the root it was given. Config and bytes must change together.
- The root `catalog.json` keeps its URL and changes content, so a cached copy
  may be served for a short time after the switch. Every other URL is new.
- `main` is where the append workflow commits. The migration commit must not
  race it, which step 1 ensures.

## Left to the builder

- The shape of the shared location helper, and whether `publish` is Python or
  shell.
- Whether relocation happens in place in `build/tables/` or on a copy.
- How the readback script is organized, as long as it is tracked and covers
  every snapshot of every table.
- Naming of the keyword that marks a table as versioned.
- Cleaning stray directories out of `build/tables/` (`t1`, `probe`).

## Room for what comes next

A later project adds a catalog that lists tables so a reader can attach once
and join across them, possibly as static files that imitate the Iceberg REST
catalog's read endpoints. Such a tree would sit at a reserved top-level path
(for example `v1/` under a prefix) and point at the same
`<group>/<name>/table` locations. Nothing in this change depends on it, and
nothing here should claim a top-level name that it would need.
