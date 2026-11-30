# Owner analysis requests (038)

Explicitly deploy `app_0014` before the new owner intake/analysis code. Startup
never migrates, creates cases or installs policy. Use the existing private app
capability and [owner session setup](AUTHORIZATION.md). [Network dispatch/import](SYNC.md) is supplied by 039; submission itself ends at pending application deliveries.

## Explicit policy installation

From the checkout root, after upgrading the selected target:

```bash
backend/.venv/bin/python -m database.configure_analysis --config /absolute/private/.env.database-demo.json --organization <organization-uuid>
```

The private profile must name the actual target. The command uses its application
migration credential to install/select `procure_to_pay`, `fixture-v0.1`,
`fixture-v0.1-zero-v1`: the maintained 048 zero-tolerance fixture rules, USD,
EA/BOX, ROUND_HALF_UP monetary semantics, unknown missing values and no receipt
allocation. It stores reproducible inputs, executes no checks and grants no
clearance. Equal installation is idempotent; conflicting content under the same
version fails. Selection and submission serialize on the organization row.
Startup, GET and POST never provision policy or substitute empty test definitions.

## Commands and recovery

Routes below are relative to `/api/v1/organizations/{organization_id}`. Current
owner/reviewer/viewer sessions can read; only owners can submit. POST requires
trusted Origin, fresh X-CSRF-Token and an ASCII Idempotency-Key of 1–256 characters.
Bodies are closed JSON, at most 32 KiB, received within ten seconds. Duplicate
members, unknown keys and invalid version values fail with 422. Publication
reauthorizes after body reception.

- GET `/batches/{batch_id}/analysis-readiness` supplies role/evidence readiness,
  bounded blockers, context generation, approved configuration/fingerprint and
  any committed initial submission. Reads never publish business state.
- POST `/batches/{batch_id}/analysis` copies that configuration plus
  `expected_context_generation`. Initial cases, stable lines, revisions,
  provenance, effective membership, frozen context, requests, pending deliveries
  and history commit atomically.
- GET `/cases/{case_id}/analysis-readiness` also supplies the case version.
  POST `/cases/{case_id}/analysis` requires `expected_case_version` for a new run.
- GET `/batches/{batch_id}/analysis-submissions/{submission_id}` recovers the
  immutable receipt. Its `requests_url` is paginated metadata (default 25,
  maximum 100, scoped opaque cursor). Append `/{request_id}` for one request.

New and replayed success returns 202 after commit, with submission identity,
context generation, count and metadata URL. Equal authorized retries replay
before current-version/readiness comparison; changed payload under the key
returns `idempotency_conflict`. Another initial-start key conflicts with
`batch_analysis_started`; new stale commands return `version_conflict`. A rerun
creates a new request/shared execution while preserving unchanged input revision,
context and accepted freshness/outcome. Rejected cases refuse new runs. Prior
requests/deliveries stay historical. No result import or clearance is created.

## Evidence, persistence and bounds

Only finalized included evidence with current security authority, completed
supported normalization and protected owner-upload lineage can start. Missing
business fields and repeated line numbers remain reviewable findings. Distinct
occurrences are never merged by invoice number/hash. Client-origin, mixed and
unclassified inputs fail closed; null client metadata is not proof. Immutable
origin attestations follow creation/admission/audit lineage. Runtime cannot write
attestations directly or relink occurrence/document anchors. Explicit upgrade
backfills only demonstrable records; ambiguous legacy inputs remain denied.

CSV invoices and supplier/PO/receipt references are the demo baseline. Deferred
PDF/TXT, failed/unfinished interpretation and unmapped source rows block the
whole start. No file is silently omitted or newly excluded to force readiness.
Legacy cases without a start receipt are not automatically adopted.

`application-analysis-v1` freezes input/context, pack/rule/evaluator versions,
included evidence hashes/normalization versions, typed references, registry with
rejection state, effective relationships, findings and provenance. Exact decimals
are strings. Per-case requests reference shared immutable snapshots by UUID and
canonical SHA-256 fingerprint. Reserved private/evaluation keys are rejected.
Metadata reads never expose frozen payloads. Original-content retrieval still
checks current authority and byte integrity. 039 must explicitly assemble a
supported workflow envelope; this payload is not the 045 skeleton transport.

Defaults: `SYNCRAI_ANALYSIS_MAX_CASES=1000`, `SYNCRAI_ANALYSIS_MAX_LINES=10000`,
`SYNCRAI_ANALYSIS_MAX_SNAPSHOT_BYTES=16777216`,
`SYNCRAI_ANALYSIS_MAX_REQUEST_BYTES=1048576`. Deployments may lower these caps.
`analysis_capacity_exceeded` rolls back all publication, including materialized
cases. Lock/statement waits are bounded to five/ten seconds. Missing policy or
persistence fails safely without a false receipt. Disable new writes to roll
back activation; retain evidence/history. Populated downgrade is refused; empty
downgrade/re-upgrade is harness-only and retained targets use forward repair.

## Browser and checks

The batch page uses server readiness/configuration. Start analysis shows the
committed submission and pending execution, with View cases filtered to its batch.
Tab-scoped recovery retains only the exact command/key, without evidence,
credentials or CSRF. Refresh/response loss first discovers the server receipt;
an explicit uncertain retry uses the original payload/key and fresh CSRF.
Changed identity/organization or sign-out clears retained state. If storage is
disabled, server inspection remains available before another attempt.

```bash
backend/.venv/bin/python -m database.verify_analysis_requests
backend/.venv/bin/python -m scripts.verify_analysis_workspace
```

Both own and remove only disposable targets; cleanup failure is nonzero. Browser
checks require Docker/Compose, supported Node 24, frontend dependencies and
Chromium; see [local setup](../localdev/README.md). They exercise real scanning,
normalization, start/recovery and deferred PDF feedback, with synthetic screenshots
under `tasks/evidence/xSyncrAI-038/`. No model call, result import, clearance or
payment is asserted.

## Frozen rejection authority (050)

Explicit `app_0017` upgrade makes future snapshots retain each rejected registry
member's persisted decision UUID, actor, authority basis/reference, timestamp and
rationale. Unattributable rejection fails publication; a workflow cannot invent
that authority. Existing snapshots and request bytes remain unchanged. Upgrade
advances only affected legacy batch contexts so an authorized owner can explicitly
rerun a non-rejected case against a fresh snapshot. Dispatch rejects a legacy
rejected member without frozen authority; it never fills history with a later
decision. Rejected cases remain uneditable and retained for duplicate detection,
while their demand is excluded only through attributable frozen rejection.

`backend/.venv/bin/python -m database.verify_business_pipeline` verifies initial
publication, rejection/rerun, missing-authority denial and historical immutability
in disposable PostgreSQL before exercising the connected pipeline. This is not
an operator rollout command and does not reset developer/demo environments.


## PDF pending publication (072)

Explicit `app_0023` adds a separate PDF-only readiness/publication path; historical
CSV/EML commands keep their existing producer. `SYNCRAI_EXTRACTION_CONFIGURATION`
is an optional server-owned JSON configuration, disabled when absent. It requires
explicit model/parser versions, token/call limits, authorized-run identity and
positive batch/run spend and price ceilings. None of these are public Start
command fields. Public metadata retains the core policy configuration without
exposing the private extraction allowance.

Included PDFs require current owner-origin/security authority, complete supported
structural preparation and a recent compatible PDF capability heartbeat. A
skeleton, ordinary business or matching heartbeat does not satisfy this gate.
The opt-in extraction worker publishes this heartbeat only with compatible
runtime configuration. Publication alone does not establish live acceptance;
see [072 setup](../localdev/README.md#opt-in-pdf-extraction-072).

One Start action atomically publishes pending cases/technical lines, unknown
business fields, immutable preparation fingerprints, requests and a durable
receipt. Equal retries recover the exact receipt; distinct document occurrences
remain distinct even for identical PDF bytes. Each explicit owner submission has
one shared extraction generation; automatic workflow retries cannot change it.
An unchanged owner rerun preserves input revision and stable identities while
creating a new request/generation. No result, extracted value or clearance is
created during submission. Existing finalization remains security-based.

`backend/.venv/bin/python -m database.verify_pdf_analysis_requests` verifies this
boundary through real authenticated owner HTTP APIs and owned disposable
PostgreSQL, with a controlled capability peer and no provider calls. It also
verifies independent interpretation adoption, rollback, current projection and
clearance guards. This evidence is separate from browser/provider acceptance.

## Owner decisions and accepted results (040)

[Owner decisions](DECISIONS.md) share the analysis/correction publication lock order:
batch first, then case rows in UUID order. Version-bound resolve/reject/request-more
commands publish their receipt, scoped effects and event in one transaction.
A later correction or rejection fences a previously queued result into history;
old results cannot overwrite current owner state or reopen rejection. An unchanged
accepted rerun applies only matching certain semantic resolutions and records the
same effective outcome in the case, acceptance event and internal promotion result.
The disposable 040 harness verifies concurrent retries, competing commands,
injected rollback, correction/rejection during queued work and renewed review of
changed price evidence. It leaves input and unsupported findings unresolved.

## Durable stage progress (074)

After explicit `app_0030`/`wf_0008` deployment, authorized readers use
`GET /api/v1/organizations/{organization_id}/analysis-progress` for bounded active
initial-submission discovery (20 summaries per page), or the existing batch
submission resource followed by `/progress` and `/progress/requests` (up to 100
requests per page). The closed read model is `batch-progress-v1`; internal
`stage-observation-v1` snapshots are projected only after request, job, tenant,
case and envelope fingerprint verification. Existing execution endpoints remain
compatible. Older jobs without telemetry expose unavailable detail.

The five stages represent readiness, extraction, matching, reconciliation and
outcome preparation. Readiness can predate Start analysis. Stage counts label
files, target requests or repeated registry-member work; do not sum member work
into unique file totals. Included, excluded, pending and failed file cohorts stay
separate. Outcome preparation ends only at application disposition; review-needed
results are successful processing, and historical/invalid/superseded results stay
explicit. Progress never grants business or payment authority.

The workspace polls with one request in flight, a 2.5-second normal interval,
15-second request timeout and reconnect backoff capped at 30 seconds. Hidden tabs
pause and refresh on return. Sixty seconds without actual advancement while
running produces a no-recent-progress warning, independently of successful status
observation/heartbeat; it never triggers a retry or terminal failure. Successful workflow observations are scheduled two seconds apart by sync; error
backoff remains unchanged. The dialog holds observed stages for at least one second
and visits confirmed completed stages in order without delaying execution or result access. Progress
revision guards late responses; retry command identity remains unchanged.

### Expanded visual progress (078)

The additive `/progress/v2` read returns `batch-progress-v2`. Stage counts include
`blocked`; known stage totals equal completed + running + failed + queued + blocked.
Completed prerequisites remain completed after later failure. Mixed stages retain
blocked participants alongside running/queued peers. Released `/progress` and
`batch-progress-v1` discovery remain compatible; their legacy queued counts can
include blocked work. No worker pacing, execution capacity or outcome policy changes.

`/progress/outcomes` returns closed `accepted-run-outcomes-v1`, scoped to the
organization/batch/submission authorized by its receipt. A bounded aggregate joins
submission membership and accepted results to immutable `app.run_acceptances`.
Auto-cleared, Review required and Human-resolved describe outcomes at acceptance,
not current review status. Accepted results without an acceptance witness retain
explicit unavailable category coverage. Historical/invalid results cannot establish
clearance; superseded request state overlaps recorded acceptance and does not erase
it. Summary observation time is independent of progress observations. Both new
reads are read-only and need no new database migration on the current baseline.

The browser retains independent execution/stage/summary/activity freshness.
A successful database read is not evidence of recent worker advancement. Missing
stage payloads and workflow observation errors can leave execution totals readable.
Transient summary failure retries after terminal execution through bounded visible
polling; successful terminal coverage or explicit unsupported coverage stops those
retries. Request activity uses existing paginated `/progress/requests` and
`/execution/requests` only while expanded, joined by request identity and cursor.

Reviewed story [078](../tasks/xSyncrAI-078.md) is complete; see its [archived change](../openspec/changes/archive/2026-11-29-expand-visual-processing-pipeline/proposal.md) and maintained [processing workspace](../openspec/specs/owner-intake-workspace/spec.md) / [analysis persistence](../openspec/specs/analysis-persistence/spec.md) specifications.
