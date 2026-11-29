# xSyncrAI agentic workflow service

[Batch AI usage](../backend/AI_USAGE.md) adds a service-authenticated aggregate
read over retained provider attempts with the read-only `wf_0010` migration.

Independent FastAPI/LangGraph scaffold for **xSyncrAI-003**, using the backend's
application factory, configuration, tooling, and testing conventions.

This local smoke test runs a **real compiled LangGraph** with deterministic nodes.
It does not call an LLM, process invoice evidence, reconcile records, approve
anything, or provide durable background processing.

The [bounded business workflow design](../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md)
delivers xSyncrAI-043's planned node contracts, provider limits, provenance and
review/failure branches. Its paper walkthroughs do not execute a business graph;
044 now provides the separate credential-free skeleton documented below; production
runtime behavior remains in 045–050. The diagnostic commands below retain
their existing behavior.

## Setup

Requires Python 3.13 and Poetry 2.x. From the repository root:

```bash
cd agentic-workflow
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install "poetry>=2,<3"
make install
make start
```

If a Python 3.13 `.venv` already exists here, activate it and skip its creation.
Use this service's own environment, not `backend/.venv`. Reactivate it in each
new terminal before Make commands. `make install` installs the generated
`poetry.lock`; keep the manifest and lockfile together in version control.
LangGraph is a main/runtime dependency. `make build` aliases installation.

No `.env`, API key, database, application API, frontend, LangSmith service, or model
provider is required. Do not configure optional external tracing for this local
credential-free demo. Dependency installation itself requires package access.

## Local service and configuration

### Source-aware extraction (046)

The separate extraction command now validates full invoice fields, consumes scoped
corrections with original lineage, and verifies exact PDF/CSV/EML source support.
Its results always have `production_eligible: false`. Matching, reconciliation,
application import and reviewer correction creation remain separate stories.

For a credential-free normalized invoice, run from `agentic-workflow/`:

```sh
.venv/bin/python -m src.extraction_worker < examples/extraction/normalized-request.json
```

PDF parsing requires Linux resource isolation and `libseccomp2`; on macOS use the
container wrapper from the repository root (Docker must be running):

```sh
agentic-workflow/.venv/bin/python agentic-workflow/tools/extraction_linux.py --build --provider scripted < agentic-workflow/examples/extraction/classic-request.json
```

`scripted` uses parsed source regions without an LLM and reports that method.
`normalized` is the default and makes no model calls. Neither requires a key.
The original diagnostic and business-skeleton commands remain credential-free.
The Linux parser runs with scrubbed environment, denied network/filesystem/process
capabilities, 512 MiB address-space, 15-second wall/CPU and 256 KiB output limits;
unsupported platforms fail explicitly rather than bypassing isolation.

For OpenAI extraction, copy/merge the root [`.env.example`](../.env.example) into
an ignored root `.env` and set your own `OPENAI_API_KEY`. Set
`SYNCRAI_EXTRACTION_MODEL` explicitly; GPT-6 Luna is the tested inexpensive model.
Process variables override the root file. `openai.env` is not loaded. The wrapper
forwards the key by environment name, never as a command argument, and the parser
child receives neither key nor provider capability. No frontend/API key injection
or production secret-file requirement is introduced.

OpenAI extraction validates returned model identity against the selected profile
(including the reviewed GPT-4.1 mini snapshot) and records only locally classified
response statuses. Missing, negative, boolean or noninteger usage fails safely
with unknown accounting; it is never reported as zero or negative consumption.
Failure-record construction cannot replace the original provider error or alter
its retry classification. Degraded records retain replay identity with unknown
usage; if any dispatched attempt cannot be recorded at all, extraction cannot
complete successfully. Evaluators retain conservative reservations for unknown
usage. These safeguards do not enable integrated PDF execution or authorize paid
calls; story 072's durable integration remains separately tracked.

```sh
agentic-workflow/.venv/bin/python agentic-workflow/tools/extraction_linux.py --provider openai --model gpt-6-luna < agentic-workflow/examples/extraction/classic-request.json
```

An explicit `openai` invocation makes paid calls; existing launchers do not.
The local adapter supports `gpt-6-luna` and the documented `gpt-4.1-mini` profiles,
with no silent model fallback. Luna uses `reasoning.effort=none`. All calls use
Responses strict structured output, no tools, `store=false`, standard tier and
SDK retries disabled. One graph-owned transient retry is allowed. Refusals,
invalid schema/citations, auth/quota failures and incomplete output do not trigger
repair calls. Prompt input is conservatively bounded using UTF-8 bytes of text,
instructions/schema plus framing, without an online tokenizer dependency; the
maximum is 12,000 input tokens and 8,192 output tokens. A request exceeding the
bound returns an explicit limitation instead of truncation. Actual provider
usage, requested/returned model, prompt/parser versions and attempts are recorded.

To run the explicitly paid three-document development evaluation with a local
spending ceiling (choose your own amount before running):

```sh
agentic-workflow/.venv/bin/python agentic-workflow/tools/extraction_linux.py --live --model gpt-6-luna --budget-usd 0.15
```

The scorer loads separate labels only after execution. The three documents cover
P1, P2 and a five-line P2 invoice with absent tax. The harness reserves the maximum
input/output cost of both possible attempts before each document, retaining full
reservations for unknown usage. With the recorded November 17 pricing and default
caps, the maximum three-document reservation is $0.033576. This is a local test
budget guard, not account-wide billing enforcement; usage estimates are not bills.
Changing models/prices requires updating and verifying the pricing profile.
If a later document cannot be admitted within the ceiling, completed documents and
their accounting are kept, the rest are reported as `not_run_budget` without any
request, and the run does not pass; if the first cannot be admitted, nothing runs.

#### Optional Anthropic extraction (070)

OpenAI stays the default real provider. Anthropic runs only when selected with
`--provider anthropic`; it then needs `ANTHROPIC_API_KEY` (root `.env` or process,
process wins) and `SYNCRAI_EXTRACTION_MODEL=claude-opus-5-5`, the only allowlisted
model. An OpenAI model name or key is refused before dispatch. The wrapper forwards
only `ANTHROPIC_API_KEY`, by name, in this mode:

```sh
agentic-workflow/.venv/bin/python agentic-workflow/tools/extraction_linux.py --provider anthropic --model claude-opus-5-5 < agentic-workflow/examples/extraction/classic-request.json
```

**No Anthropic live run has been made or authorized for this change.** Any live
request or evaluation needs a separate recorded decision with request, retry and
spend limits.

The adapter reuses the same prompt content, parsed text regions, local citations
and proposal verification as OpenAI; PDF bytes are never sent. Recorded settings:
first-party Messages endpoint with explicit key and base URL (other credential
sources, `ANTHROPIC_BASE_URL` and profiles are not consulted; a set
`ANTHROPIC_CUSTOM_HEADERS` is refused), effort `low`, model-default adaptive
thinking, no tools, no server-side fallbacks and SDK retries disabled. Usage must be
nonnegative integers and the returned model must equal the requested one, otherwise
the request fails permanently with unknown usage recorded. Provider records use a
closed local status vocabulary and never copy provider text.

The schema sent to Anthropic is the OpenAI wire schema with only the field-list
`maxItems` removed; the 100-field cap is still enforced locally on every response.
Whether Anthropic accepts this schema is **unverified** until an approved live run.

Input is checked against an **unverified estimate**: UTF-8 bytes of prompt, payload
and provider schema plus 2,048 framing tokens (5,419 for `classic`/`variant`, 7,715
for `five-missing-tax`). Claude's tokenizer is not published, so this is not a
guaranteed token or spending bound. An estimate above
`SYNCRAI_EXTRACTION_INPUT_TOKENS` yields an `extraction_input_limit` limitation with
no request; reported usage above the estimate fails closed after the request. The
calibration plan is in the
[change design](../openspec/changes/add-anthropic-extraction-provider/design.md).

`src.extraction_evaluate --provider anthropic` uses a dated reservation basis of
USD 4 / 20 per million tokens (USD 0.42368 per document at the default caps,
including its retry). Re-verify the price before any approved run.

See [snapshot shapes and trust boundary](examples/extraction/README.md) and
[046 verification evidence](../tasks/xSyncrAI-046.md). To repeat the offline Linux
parser capability/cleanup probe, use the command in the examples guide. The small
live development set is not held-out evaluation or a production accuracy claim.

### Service settings

The server listens on **127.0.0.1:8001**. Stop with Ctrl+C. For another port:

```bash
make start PORT=8002
```

| Setting | Default | Purpose |
| --- | --- | --- |
| `SYNCRAI_WORKFLOW_APP_NAME` | `xSyncrAI Workflow API` | Nonempty API title |
| `SYNCRAI_WORKFLOW_ENVIRONMENT` | `local` | `local`, `test`, `development`, `staging`, or `production` |
| `SYNCRAI_WORKFLOW_DEBUG` | `false` | Boolean development debug setting |

Run commands from `agentic-workflow/`. An optional `.env` is loaded from this
working directory; `.env.example` shows safe local settings. Process variables
override file values, which override defaults. Invalid known settings prevent
startup. Backend `SYNCRAI_APP_NAME` does not configure this service.

- Health: http://127.0.0.1:8001/health
- Liveness: http://127.0.0.1:8001/health/live
- API docs: http://127.0.0.1:8001/docs
- OpenAPI: http://127.0.0.1:8001/openapi.json

Both health routes return `{"status":"ok"}` and indicate process liveness only.
They do not prove database, model, queue, or dependency readiness. The local
`/internal/` path name does not provide authentication; public hosting is outside
this scaffold. Keep the service loopback-bound.

## Execute the demo over HTTP

With the server running, use another activated terminal in this directory:

```bash
curl --fail-with-body http://127.0.0.1:8001/internal/v1/demo-runs \
  -H 'Content-Type: application/json' \
  --data-binary @examples/demo-request.json
```

The [sample request](examples/demo-request.json) supplies all required fields:
`schema_version` must be `"1.0"`, `request_id` must be a UUID, and `message` must be
an actual string of 1–1000 characters with non-whitespace content. Missing fields,
unknown fields, invalid values, and unsupported versions return 422 before the
graph executes.

Successful HTTP 200 response:

```json
{
  "schema_version": "1.0",
  "request_id": "526d8384-f5ab-4c27-99d3-e4cdf76cce9b",
  "workflow_version": "demo-v1",
  "status": "completed",
  "demo": true,
  "normalized_message": "Hello xSyncrAI",
  "steps": ["normalize_message", "build_result"]
}
```

The graph runs `START -> normalize_message -> build_result -> END`. It collapses
message whitespace while retaining words and case. Nodes record their steps as
they execute, and the shared runner validates the result and request correlation.
Graph construction happens once per API application; invocation state is separate
for each run. Repeat submissions execute again; IDs are correlation, not deduplication.

Graph or output-validation failure returns HTTP 500 with this generic shape:

```json
{"error":{"code":"demo_execution_failed","request_id":"526d8384-f5ab-4c27-99d3-e4cdf76cce9b"}}
```

Execution errors do not echo the input or expose stack traces. A successful demo
is not a business decision or proof of AI reasoning.

## One-shot worker

No HTTP server is needed. Both commands read one request from stdin, execute the
same graph/contracts, emit one JSON result to stdout, and exit:

```bash
poetry run python -m src.worker < examples/demo-request.json
make worker < examples/demo-request.json
```

Success exits 0. Invalid JSON/request input exits 2 with `invalid_demo_request`
on stderr; graph/result failure exits 1 with `demo_execution_failed` on stderr.
Failures emit no completed result. The Make wrapper also returns nonzero on
failure, but Make may remap the module's exit code and add its own diagnostic.
Its command echo is suppressed to keep successful stdout machine-readable.

This worker is a one-shot graph entry point, **not a persistent queue consumer**.
The HTTP demo waits for completion; it never reports queued/accepted work.
This diagnostic does not implement durable analysis. The separate [045 durable
skeleton API/consumer](#durable-skeleton-jobs-045) adds `/internal/v1/runs`, polling,
idempotency, leases and restart recovery around the 044 graph. Node checkpoint
storage remains outside this slice.

## Checks and tracking

```bash
make help
make test
make check
```

`make check` verifies Ruff formatting/lint and Pytest. Tests exercise the actual
graph, input boundaries, HTTP responses/failures, worker subprocess behavior,
configuration isolation, and API discovery. Failure injection is test-only;
there are no public debug/failure/bypass request fields.

See the [task record](../tasks/xSyncrAI-003.md),
[OpenSpec proposal](../openspec/changes/archive/2026-10-27-scaffold-agentic-workflow/proposal.md), and
[architecture](../docs/architecture/SyncrAI-MVP1-Architecture.md).

## PostgreSQL migrations (explicit opt-in)

[Database setup and verification](../database/README.md) documents bootstrap, restricted logins and independent histories. The workflow history owns only `workflow`; it has no SQL access to `app` or evaluation labels. PostgreSQL tables/functions do not turn the existing synchronous graph or one-shot demo CLI into a durable worker.

After explicit initialization of a named database, from `agentic-workflow`:

```bash
make db-current DB_CONFIG=/absolute/private/.env.database-local.json
make db-upgrade DB_CONFIG=/absolute/private/.env.database-local.json
make db-check
```

The first two commands use only workflow migration credentials. `db-check` requires Docker and creates/removes its own disposable instances; it cannot reset a supplied development target. Existing `make check`, startup, health and demos need no database. The opt-in `src.database` helper assumes only the workflow capability per transaction. Keep admin/migration credentials separate from runtime credentials and outside tracked files.

## Compose environment

See the [local Compose guide](../localdev/README.md) for container builds, persistent dependencies, private configuration, explicit initialization, and disposable verification. Compose runs built images; rebuild after source changes. The existing host setup remains available for development with hot reload.

## HTTP contracts

See the [HTTP contract guide](../docs/architecture/xSyncrAI-HTTP-Contracts.md) for live Swagger schemas, reviewed contract release 1.0.1, transport correlation, planned business components, and independent/aggregate contract checks. Normal checks verify local released artifacts; checking never rewrites a snapshot.

## Credential-free business graph (044)

From `agentic-workflow/`, using its existing environment:

```bash
.venv/bin/python -m src.business_worker < examples/business-request.json
```

This separate one-shot command runs a compiled business graph without model keys,
network services or a database. It emits one JSON result and exits 0; invalid or
oversized input exits 2; processing failure exits 1 with sanitized JSON on stderr
and no completed stdout. The existing `src.worker` and HTTP demo retain their
message-normalization behavior. No business HTTP route is added.

The sample computes `2 * 10.0000 = 20.00` with Decimal and per-line ROUND_HALF_UP.
Matching and PO checks are explicitly marked `stub`; links stay unconfirmed.
`demonstration` is true and `clearance_eligible` is false. Structured explanation
claims reference computed check IDs/results, rather than accepting unsupported
free-form model assertions. Failed/invalid explanations preserve checks through
a deterministic fallback. Missing invoice date/PO produces review blockers while
independent arithmetic still runs. This result cannot authorize payment or change
an application case.

Supported input is one invoice/line, immutable metadata/context, and normalized
CSV content in an in-memory manifest. The resolver checks SHA-256 of exact UTF-8
content, profile `normalized-csv-v1`, parser `rfc4180-v1`, occurrence/document/
record identities and exact cited cells (header record 1, first data record 2).
Limits: 1 MiB stdin, 16 documents, 1,000 source references and parsed data records,
4,096 characters per field. Duplicate identities, unknown fields, evaluation
metadata, unsupported formats/versions and nonempty corrections are rejected;
inputs are never silently truncated. UUIDs are application identities, not labels.
This local manifest is a preauthorized harness boundary, not an HTTP authorization
mechanism. Receipt/registry context is preserved for later stages, not reconciled
by these stubs.

Stages execute in order: resolve evidence, extract fields, validate/correct,
match, checks, analysis, explanation/fallback, final validation. Each invocation
has isolated state. `src/contracts/business.py` owns local boundary models;
`src/workflows/business.py` owns the runner and semantic result validation;
`business_evidence.py` owns bounded resolution. `business_providers.py` exposes
only extract/suggest/explain with stage-specific inputs. Constructor-injected
`ScriptedProvider` responses/exceptions support verification; runtime input has
no debug/failure/expected-outcome controls.

`business_budget.py` owns the monotonic 180-second deadline and all adapter
attempts: at most six overall, two per operation, 30 seconds each capped by
remaining time, transient-only retry with one second plus 0–250 ms jitter.
Retry-After must fit. No SDK retries or repair loops exist. Calls are cancellable;
timeouts and waits consume the same deadline. Attempts identify credential-free
stubs with null model/prompt versions. Required extraction failure terminates;
matching failure stays unresolved; explanation failure falls back if time remains.
No result is accepted after deadline expiry.

Replacement owners: 046 source extraction/corrections and real adapters; 047
matching; 048 production checks/shared quantity rules; 049 grounded model
explanations. 045 adds durable jobs/leases/retry persistence; 038/039 add application
request production/import; 050 owns integrated clearance policy. These local
models are checked against pinned foundation projections, not published as a
new transport contract. See [044 task](../tasks/xSyncrAI-044.md) for verification.

## Exact-first matching (047)

The separate `matching-v1` graph verifies a recorded 046 extraction against its
original evidence, resolves exact supplier/PO/PO-line references, and validates
receipt associations. It retains reference conflicts, confirmation provenance,
authoritative candidate sets and uncertainty scopes for the future 048 rules.
The 044 business-skeleton command retains its declared matching stub.

From `agentic-workflow/`, without credentials, services or a database:

```sh
.venv/bin/python -m src.matching_worker < examples/matching/exact-request.json
.venv/bin/python -m src.matching_worker < examples/matching/ambiguous-request.json
.venv/bin/python -m src.matching_worker < examples/matching/conflicting-receipts-request.json
.venv/bin/python -m src.matching_worker < examples/matching/reviewer-request.json
```

See [matching snapshots and expected observations](examples/matching/README.md).
The command dispatches zero model calls and never loads an API key. An optional
injected, stage-scoped suggestion interface is verified through offline scripted
adapters; no live matching provider is delivered. Suggestions remain unconfirmed
and cannot narrow authoritative candidates or override exact/reviewer links.

A local producer supplies the original extraction request/result, record-to-UUID
bindings, a versioned context-completeness declaration and optional reviewer
confirmations. Evidence replay verifies hashes, normalized records, citations,
values and corrections without repeating extraction model calls. These supplied
completeness and authority assertions do not prove current application permission
or production snapshot completeness. Confirmations retain actor, time, authority,
revision and source/master evidence; this command does not create reviewer actions.
Every result retains `production_eligible: false`. Reconciliation calculations,
application result import, durable jobs and integrated clearance remain downstream.

JSON stdin is limited to 32 MiB; underlying extraction limits still apply
(16 documents, 10,000,000 decoded bytes, 1,000 CSV rows per document). Matching
allows 1,000 reference records/bindings/confirmations, 1,000 candidate targets per
line and 5,000 candidate edges per request. Overflow fails explicitly, without
truncation. The 180-second deadline includes evidence replay and final validation;
optional suggestions allow one operation and one transient retry, with at most
30 seconds per attempt. A supplied enclosing budget is shared, never reset.
Success writes one JSON result, including review-required partial results. Invalid
input exits 2; processing failure exits 1 with sanitized stderr and no completed
stdout. No application writes or receipt allocation occur.

PDF replay requires the existing Linux-isolated parser. With the 046 image already
built, run this offline verification from the repository root:

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL --security-opt no-new-privileges --mount "type=bind,src=$PWD/agentic-workflow/src,dst=/app/src,readonly" --mount "type=bind,src=$PWD/agentic-workflow/examples,dst=/app/examples,readonly" --mount "type=bind,src=$PWD/agentic-workflow/tests,dst=/app/tests,readonly" xsyncrai-extraction-046:local python -m tests.matching.linux_probe
```

This probe extracts three synthetic PDFs with the credential-free scripted adapter,
replays their evidence through matching with zero matching calls, and rejects
modified extraction values. It does not measure live model accuracy. Host macOS
PDF replay fails explicitly; CSV matching remains host-compatible.

## Deterministic reconciliation (048)

`src.reconciliation_worker` consumes one `reconciliation-v1` batch JSON snapshot and
emits one versioned result. This separate credential-free command replays recorded
046 extraction and 047 deterministic matching against supplied evidence, then runs
pure procure-to-pay rules. It makes no provider calls and writes no application
state. Local completeness, rejection and reviewer-authority assertions come from
the snapshot producer; they do not authenticate production permissions. Every
result has `production_eligible: false`, including clean examples.

From `agentic-workflow/`:

```sh
.venv/bin/python -m src.reconciliation_worker < examples/reconciliation/clean-request.json
.venv/bin/python -m src.reconciliation_worker < examples/reconciliation/cumulative-request.json
.venv/bin/python -m src.reconciliation_worker < examples/reconciliation/uncertain-request.json
.venv/bin/python -m src.reconciliation_worker < examples/reconciliation/duplicate-request.json
.venv/bin/python -m pytest tests/reconciliation -q
```

The fixed pack `procure_to_pay`, pack version `fixture-v0.1` and rule version
`fixture-v0.1-zero-v1` select fixture policy, not product-wide tolerances. Unknown
versions and arbitrary policy overrides fail closed. Decimal inputs keep their
validated scales; local precision 64 supports bounded sums and products. Each line
rounds its quantity × unit price to cents with `ROUND_HALF_UP`; total arithmetic
uses stated line amounts plus explicit tax/shipping minus discount. Missing header
amounts are unknown, never zero. Price comparisons require confirmed identity,
compatible units and known USD currencies. Exact price and quantity tolerances are
zero. Exact metric strings retain their calculation basis; display rounding is a
consumer concern and overlapping exposures are never added.

Checks cover fixture section 10 structure, field findings, required fields,
supplier/PO/line identity, currency/unit compatibility, arithmetic, price, shared
receipt coverage/PO ceilings and duplicates. Required-field observations describe
invoice headers or technical lines; separate identity and compatibility checks
still block use of otherwise present values. Unsupported conditions fail their
detecting check with an unsupported category, while dependent checks are
`unable_to_evaluate`. Every emitted check is completed; processing failure returns
no completed output. There are no v0.1 `not_applicable` checks. Results include
original extraction/matching observations and supplied rejection lineage, exact
compared values, participants and source/correction/confirmation/context/derived
provenance. Independent supported checks still execute under other uncertainty.

The batch registry must explicitly declare completeness. Shared receipt and PO
checks sum active, non-rejected demand across cases; rejected records stay in
exact supplier/invoice-number duplicate detection. Receipts count once per logical
key. Quantity comparisons do not allocate, reserve or prioritize receipts. Two
40-unit invoices against 50 received units produce one shared 30-unit shortfall,
with both participants. Confirmed, potential and unbounded demand remain distinct;
repeated mappings contribute once as potential demand and their own coverage is
blocked. An untrustworthy limit blocks evaluation first; with a trustworthy limit,
proven confirmed excess wins over demand uncertainty. Otherwise scoped unbounded
demand blocks passing, and confirmed plus potential demand must fit the limit.
Unknown candidates retain batch uncertainty; trustworthy empty sets affect no PO
line. Incomplete registries never imply zero omitted demand. Duplicate observations
retain exact candidate case IDs even when amounts/POs differ; no automatic rejection
or reviewer-disposition applicability is implemented.

The request correlates case request/revisions with one organization, batch,
snapshot and context version. Every entry selects one invoice occurrence/group;
reference documents, bindings and completeness declarations must agree across
entries. Conflicting reference snapshots, duplicate cases/invoices, modified
recorded evidence or matching decisions, and evaluation metadata are rejected.
Limits: 64 MiB stdin and output; 100 registry entries; 256 aggregate document
copies; 1,000 normalized records, reference bindings and invoice lines each;
5,000 candidate edges. Nested extraction/matching limits still apply. Aggregate
limits count supplied copies. One 180-second deadline covers replay, checks and
serialization. Linux PDF parsing retains the existing isolated parser boundary;
CSV walkthroughs run on the host. Failures emit sanitized stderr and nonzero exit
with no completed stdout. The command does not perform live extraction, application
import, durable jobs, explanations, production clearance or payment actions.

Offline PDF replay in the existing extraction verification image, from the repository
root (no network or provider key):

```sh
docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL --security-opt no-new-privileges --mount "type=bind,src=$PWD/agentic-workflow/src,dst=/app/src,readonly" --mount "type=bind,src=$PWD/agentic-workflow/examples,dst=/app/examples,readonly" --mount "type=bind,src=$PWD/agentic-workflow/tests,dst=/app/tests,readonly" xsyncrai-extraction-046:local python -m tests.reconciliation.linux_probe
```

Development conformance (`tests/reconciliation/test_fixtures.py`) runs 65 initial
CSV registry entries across 18 v0.1 batches and 30 entries across eight v0.2 batches.
The runtime adapter receives only generated `runtime/` files, excludes deferred
occurrences using their intake manifest, and binds records to local application
UUIDs. A separate post-run comparator reads authored labels: 933 v0.1 and 429 v0.2
invoice, line, shared-result/compared-value and candidate observations. Tests also
check participant inclusion, replay-supported provenance and planted comparator
failures. These are structured initial-snapshot checks; PDF-only fixture cases,
rendered email/TXT effects, action-step replays and held-out acceptance are not
claimed. Three supported PDF examples are separately replayed in Linux. Targeted
unit tests cover rejection, corrections, incomplete registries, repeated mappings,
receipt conflicts, uncertainty scope, exact rounding/capacity boundaries, output
integrity, bounds and command failures. Existing 046 tests own parser process cleanup
and isolation; 048 retains that parser unchanged.

## Grounded explanations (049)

The separate `explanation-v1` envelope contains `reconciliation_request` and the
recorded `reconciliation_result`. The workflow replays 046/047 evidence and 048
checks using one execution budget before accepting any recorded fact. Altered
results or mismatched organization/case/revision identities fail before provider
activity. Supplied snapshots establish local consistency, not current application
authority. Existing commands and released HTTP contracts are unchanged.

Every fixture-v0.1 check has a canonical finding with an exact copy of its compared
values, result, participants, reason and provenance IDs. English renderer
`check-sentences-v1` uses a fixed check-type registry: failed checks first, then
unable-to-evaluate checks and origin-bound review notices, then passing checks
sharing an affected case (all passes for clean inputs). Full check detail remains
available. Unsupported conditions are explicit; unknown values never become zero.
Shared PO-line checks have one finding and per-case references to it; no receipt
allocation or combined exposure total is produced. Source, correction,
confirmation, context and derived nodes remain distinct in `citation_index`.

Optional AI receives only computed check facts and required IDs. It can select
passing context and order IDs within severity groups. It receives no original
files, raw source text, credentials, evaluation labels, retrieval tools or business
actions. The closed response accepts only `finding_ids`; invented/repeated IDs,
extra prose or omission of a required failing/unevaluable check invalidate it.
Notices are always included independently. Final validation compares canonical
facts, citations, participants, per-case indexes and deterministic sentences.

Explicit OpenAI mode requires `OPENAI_API_KEY` and `SYNCRAI_EXPLANATION_MODEL` in
the repository-root `.env` or process environment (process wins). Model profiles
match the extraction adapter's existing explicit profiles. Missing/unsupported
configuration fails before dispatch. `SYNCRAI_EXPLANATION_INPUT_TOKENS` defaults
to 12000 (maximum 12000) and `SYNCRAI_EXPLANATION_OUTPUT_TOKENS` to 8192 (maximum
8192). No default live calls are made. Actual requested/returned model, prompt,
attempts and available usage remain recorded even when presentation falls back.

One 180-second budget covers replay through final serialization. Explanation uses
at most two calls, 30 seconds each, within the shared six-call ceiling; only
connection/timeout/rate-limit/server failures retry once. No SDK retries or repair
loops run. Refusal, incomplete output, invalid schema/selection or outage keeps the
complete deterministic summary with `explanation_fallback:<reason>`. Deadline
exhaustion is a processing failure, never completed fallback.

Limits: 64 MiB input/output, 10000 findings plus notices and 048's aggregate
snapshot limits. Provider projection is capped at 64 KiB and a conservative
UTF-8-byte token bound including schema/prompt/framing. Provider response text is
capped at 256 KiB and its configured output tokens. Oversized optional presentation
is skipped with `explanation_fallback:presentation_limit`; deterministic work over
its own limit fails explicitly. No evidence or findings are silently truncated.

Run `.venv/bin/python -m src.explanation_worker < examples/explanation/clean-request.json`
from this directory. The [five walkthroughs](examples/explanation/README.md) cover
clean, discrepancy, shared receipt shortfall, uncertainty and duplicate candidates;
they also document source resolution, opt-in development evaluation with an explicit
spending basis, and the isolated Linux PDF probe. Input/schema failures exit 2;
processing/configuration failures exit 1 with sanitized diagnostics and no completed
stdout. Successful output records deterministic, model-selected or fallback method.

## Durable skeleton jobs (045)

The separate durable API and queue consumer execute the credential-free **044
skeleton**. Results retain stub observations and `clearance_eligible: false`.
Extraction, matching, reconciliation and explanation commands 046–049 remain
separate; application dispatch/import (038/039) and production clearance are not
implemented by this slice. Existing diagnostic routes and one-shot commands
remain database-free when durable processing is disabled (the default).

Configured Compose enables durable processing with private, read-only workflow
runtime credentials and a service secret, starts one `workflow-worker`, and keeps
evidence and administrative credentials out of both workflow containers. Run
`./scripts/compose.sh` from the root for explicit preparation/initialization and
startup. API/worker startup never migrates. Workflow head must be `wf_0002`.

For an explicitly configured host process, set:

- `SYNCRAI_WORKFLOW_DURABLE_ENABLED=true`
- `SYNCRAI_WORKFLOW_DATABASE_FILE` to the private exported workflow runtime JSON
  (host/port/database/username/password/capability, capability must be `workflow`)
- `SYNCRAI_WORKFLOW_SERVICE_SECRET_FILE` to the 64-character hexadecimal service
  secret for the API. The worker requires only the runtime database file.

Start the API normally; run `.venv/bin/python -m src.durable_worker` separately
from this service directory. Never pass a whole administrative target profile.
The internal bearer principal is trusted to submit/poll across organizations for
this local synthetic-data demonstration; browser owner sessions cannot call it.
Treat the private directory as secret and do not copy its contents into commands,
logs, frontend configuration or source control.

`POST /internal/v1/runs` accepts JSON with `transport_version` equal to
`durable-skeleton-v1` and `input` equal to `examples/business-request.json`.
Supply `Authorization: Bearer <service-secret>` through a private HTTP client.
A bounded 1 MiB body validates before enqueue; 202 is returned only after commit.
The input's metadata.request_id is its idempotency identity: equal validated JSON
reuses the job, while changed input returns 409. Replaying terminal work does not
reset its budget. Poll the returned status_url (`GET /internal/v1/runs/{request_id}`)
for processing state, bounded attempt evidence, result or sanitized failure.
401 means service authentication failed, 413 means oversized body, 422 means
unsupported input, 404 means an unknown request, and 503 means disabled/unavailable
durable capability. Errors retain transport correlation IDs. OpenAPI documents the
closed request/status contracts in the additive 7.3.0 release.

The supervisor commits each claim before starting a credential-free child. Its
60-second lease renews independently every 20 seconds. Lost/uncertain ownership
terminates/reaps the child and suppresses all result/retry publication. Every
write checks token, generation and unexpired lease. Transient failures retry the
same immutable snapshot after 5 then 15 seconds; at most three executions and six
adapter dispatches per execution are allowed. Permanent input/reference failures
and the 180-second deadline are terminal. Review blockers and explanation fallback
are successful processing. Crashes consume an execution and leave observations
explicitly incomplete. There is no node checkpoint or exactly-once execution
promise. A future manual retry must use a separately visible new request UUID.

`/health/live` describes the serving process. `/health/ready` separately checks the
durable database/schema and a worker heartbeat within 60 seconds; it returns 503
when disabled/unavailable. Worker probe: `.venv/bin/python -m src.durable_readiness`.
Stop the worker before upgrading or resetting its database. Normal stop/restart
retains jobs/results; never delete retained data as a rollback shortcut.

Verification from the root:

```bash
agentic-workflow/.venv/bin/python -m database.verify_workflow
backend/.venv/bin/python -m localdev.workflow_smoke
```

Both harnesses create their own isolated Docker resources and accept no external
reset target. The first verifies migrations, concurrent claims, expired fencing,
retry/exhaustion and actual child execution against PostgreSQL. The second checks
a deployed API/consumer, restart persistence, private mounts and worker outage
readiness. Neither uses live provider credentials. Full service checks remain
`make check POETRY=.venv/bin/poetry` from `agentic-workflow/`.


## Application business transport (039)

The configured real executor uses `durable-business-v2` / `application-source-v2`.
See [integrated pipeline mapping, limits and invocation](PIPELINE.md). Explicitly
upgrade workflow history to `wf_0003` and set
`SYNCRAI_WORKFLOW_BUSINESS_ENABLED=true` on API and worker. Capability requires a
fresh business-capable heartbeat; disabled or incompatible execution fails safely.
Retained v1 envelopes and old contract releases remain unchanged and cannot become
skeleton jobs or accepted outcomes. The original diagnostic/skeleton routes stay
independent. Compose enables the real executor without provider credentials.

### PDF extraction ledger (072, execution integration pending)

Explicit migration `wf_0006` adds private document, owner-generation, call and
batch ledgers. Runtime workers may use only fenced security-definer helpers;
they cannot directly edit or erase ledger rows. A document's semantic cache key
binds tenant, document/occurrence, original hash, preparation fingerprint,
model/prompt/parser/schema and token caps. Corrections and authorization budgets
are excluded, so a successful interpretation survives an owner rerun without
another call. Known transient failures are retained within their original owner
submission; only a new owner submission may open a new attempt generation.
Permanent failures and indeterminate dispatched calls remain reusable terminal
records, requiring explicit operational recovery rather than automatic retry.

Reservations precede dispatch and remain charged even when response/usage is
unknown. The existing authorized-run ledger is the shared capability namespace:
using a run UUID for incompatible matching/PDF configurations fails closed,
rather than allocating independent allowances. PDF batch counters bind the
batch and authorized run, not a changing snapshot. Populated ledger downgrade
is refused; retain history and use forward repair. These helpers alone do not
advertise a PDF executor or activate the v4 HTTP transport.

Zero-call disposable verification: from the root, run
`PYTHONPATH=agentic-workflow:. agentic-workflow/.venv/bin/python -m database.verify_pdf_extraction`.

### PDF supervisor protocol and deployment

The v4 worker uses `ExtractionBroker`; its isolated graph child sends only a
closed `extraction_document` frame with document ID and preparation fingerprint.
The supervisor independently reads the frozen PDF bytes, reproduces preparation,
checks the configured model allowlist, performs conservative token preflight,
reserves durable spend, invokes the hardened 046 adapter and saves the sanitized
call/proposal before replying. IPC frames are capped at 1 MiB. The child has no
provider key or DB connection, receives a scrubbed environment, and on Linux
TSYNC denies secret-file opens, sockets and process access. The worker cancels
provider work on lease loss and independently replays the entire child result
before guarded completion. A persisted completed proposal can finish after a
crash without another dispatch; an unrecorded dispatch remains indeterminate.

Run the PDF worker only on Linux after explicit `wf_0006` and `wf_0007` upgrades.
Set `SYNCRAI_WORKFLOW_DURABLE_ENABLED=true`, `BUSINESS_ENABLED=true` and
`EXTRACTION_ENABLED=true` (each variable uses the `SYNCRAI_WORKFLOW_` prefix).
`EXTRACTION_KEY_FILE` points to a supervisor-only mounted secret;
`EXTRACTION_ALLOWED_MODELS` is an explicit JSON allowlist of reviewed adapter
profiles. Neither setting belongs in the browser, graph payload or child env.
Missing/empty key, missing allowlist, unsupported model/platform or disabled
business execution fails startup before a PDF capability heartbeat. Matching
uses its separate existing settings and is optional. Generic/business/matching
workers exclude PDF jobs; a PDF worker handles PDF and historical jobs, and
handles v3 matching jobs only when that capability is separately enabled.
These opt-in switches do not authorize paid calls or activate application import.

Each document generation permits at most two calls, with only a known transient
connection/timeout/rate-limit/server response eligible for the second. Each
execution permits at most six new calls and 180 seconds; narrower frozen limits
apply. Document attempts, persistent batch limits and the shared authorized-run
request/spend ceilings all apply before dispatch. Reservations use maximum input
and output tokens at frozen explicit prices, rounded upward to nine decimal
places; they are never refunded for missing usage. Retry-after waits must fit
the remaining deadline. Budget exhaustion before any dispatch fails the job
without fabricating a provider record. Owner-only generations can retry known
transient terminal failures with remaining aggregate allowance; automatic
recovery cannot create a new generation or repeat an indeterminate call.

Offline checks include `tests/extraction/test_durable_broker.py`,
`tests/extraction/test_pdf_pipeline.py`, the disposable ledger verifier above,
and `python -m tests.extraction.linux_broker_probe` inside the isolated Linux
workflow image with current source/tests/contracts mounted. The Linux probe uses
an SDK mock with networking disabled; it is not live-provider acceptance.

## Large CSV batch analysis

The additive `durable-csv-batch-v1` contracts and `wf_0009` queue retain a complete
100-invoice parent with matching work groups of at most three cases. Capability
advertisement requires explicitly enabled services and fresh worker heartbeats.
Source replay, complete-context reconciliation and application publication are
implemented. See [limits, rollout and qualified acceptance evidence](../backend/LARGE_CSV.md).
Existing transport limits and authorized provider budgets remain unchanged.
