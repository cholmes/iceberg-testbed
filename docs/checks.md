# Checks

Two workflows. One asks whether a change to this repository is sound; the
other asks whether the published catalog still matches it. Each check below
runs locally with one command, and the local command is the one the workflow
runs.

Neither workflow uses a secret, and both declare `permissions: contents: read`.
The only workflow here that writes anything is `append-live.yml`, the daily
data append, which is a different job with a different reason to exist.

## `checks.yml` — on every pull request and push to `main`

The tables, tiles and thumbnails are not in git. A runner has the metadata and
the generators and nothing else, which is the same position as a fresh clone,
so this workflow checks exactly what that allows.

### The test suite

```bash
uv run --no-project --with pytest --with pyyaml --with "duckdb==2.0.1" --with fastavro python -m pytest tests -q
```

The tests that need a built Iceberg table skip themselves, so the suite is
green on a fresh clone. Build the tables and they run.

### The documents regenerate identically

```bash
uv run --no-project --with pyyaml --with "duckdb==2.0.1" python scripts/documents.py && git diff --exit-code
```

Every `README.md` and `AGENTS.md` in the published tree is generated from the
committed STAC and `scripts/docs/`. Rewriting them and finding no change
proves the committed documents are the ones the generator writes, so a
`collection.json` edited without regenerating its documents fails here.

### rashid, against a reviewed baseline

```bash
uv tool install 'rashid==0.4.0'
uv run --no-project --with pyyaml python scripts/check_conformance.py
```

This stages the published tree from the committed files alone
(`scripts/stage_published.py`), runs `rashid 0.4.0` over it with `--no-data
--no-live`, and compares the result with
[`scripts/conformance-baseline.json`](../scripts/conformance-baseline.json).

That file lists every finding this catalog knowingly carries, with the reason
each is accepted written beside it. The gate is **nothing new**, not "rashid
passed": a rule the baseline does not list, a count that has risen, or a
severity that has risen fails the check. A count that has **fallen** does not
fail — it reports a baseline to lower, so fixing a finding never has to edit
the check in the same change.

Do not add a rule to the baseline to turn a red check green. A waiver says the
rule does not apply to this catalog, and it needs its reason written down. If
the rule does apply, fix the catalog.

### What this workflow cannot check

* **The STAC the generator writes.** `scripts/build_catalog.py` reads each
  table's Iceberg metadata out of `build/`, which is not in git, so the
  committed `collection.json` files cannot be regenerated and compared on a
  runner the way the documents can. Run `python scripts/build_catalog.py`
  where the tables are built.
* **The asset bytes.** rashid runs with `--no-data`: checksum, size, format
  and extent go unverified, because the assets are gigabytes and live only in
  the bucket. `rashid check <staged> --json --all` runs the data pass where
  the bandwidth is.
* **The hosting.** rashid runs with `--no-live`, so no HTTP range or CORS
  probe happens here. `check-tables.yml` probes the tables, and
  `published-checks.yml` walks the links.
* **Anything about the published catalog.** Nothing in this workflow asks the
  bucket a question. That is the other workflow, on a schedule.

## `published-checks.yml` — Mondays at 07:17 UTC, and on demand

Readers fetch the bucket, not this repository, so a merged fix that was never
published has reached nobody.

### The documented examples still return what the documents say

```bash
uv run --no-project --with pyyaml --with "duckdb==2.0.1" python scripts/check_docs.py
```

Every SQL example in every generated document, run against the published
tables, compared with the result stated beside it. A stated result the query
no longer returns is a published false claim.

### The claim checks still find nothing that contradicts them

```bash
uv run --no-project --with pyyaml --with "duckdb==2.0.1" python scripts/check_docs.py --claims
```

Each data claim in the documents carries a query that would return rows if the
claim were false. A row disproves the claim and fails the check.

### Every in-bucket link answers

```bash
uv run --no-project --with pyyaml python scripts/check_published.py --links
```

Walks the published root `catalog.json` down through its `child` links and
asks for every href those documents carry that points back into this bucket:
documents, logo, styles, thumbnails, tiles and table metadata. An href that
points somewhere else is another host's uptime and is left alone.

### Every stated size is still the size the file serves

The same walk also sends one `HEAD` per asset that declares a `file:size` —
**including the assets this catalog does not host** — and fails when the
`Content-Length` no longer matches. `build_catalog.py` measures every
referenced file as it builds, so a published size is right on the day it is
published; nothing between builds notices an upstream owner rebuilding a file
this catalog points at. This does. It is how the two PTL-LIV-002 errors on
the FIRMS collections would have been caught in the week they appeared,
rather than by a grader a month later.

### The published JSON matches this branch

```bash
uv run --no-project --with pyyaml python scripts/check_published.py --compare
```

Compares every JSON document the bucket serves with the committed copy. One
collection is expected to differ: `firms-detections-live`, which the daily
append job republishes and commits back. Its published copy being *ahead* is
that job working. Being *behind*, or any other document differing at all, is
a publish that did not happen — run `python scripts/publish.py --stac`.

Run all four at once:

```bash
uv run --no-project --with pyyaml python scripts/check_published.py
```

### Network trouble does not turn this red

A check that goes red for somebody else's bad minute is a check people stop
reading. `check_published.py` retries with a doubling wait and keeps the two
kinds of bad news apart:

* a **wrong answer** — a 404, another 4xx, or a document that differs — is a
  defect in the catalog and fails the run;
* **could not reach** — a timeout, a connection error or a 5xx, after every
  retry — is reported as a warning and does not fail the run.

Pass `--strict`, or tick the box on a manual run, to fail on those too.

### A failure is a failed run and nothing else

This workflow has no permission to write anything. It does not open an issue,
post a comment, or notify anyone by name. A failure is visible as a failed run
with a summary table of the four checks. Who hears about it is a matter for
the repository's notification settings.
