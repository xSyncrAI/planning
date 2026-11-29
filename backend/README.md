# xSyncrAI backend

[Batch AI usage](AI_USAGE.md) shows recorded LLM call attempts and token totals
on batch details, using the read-only workflow `wf_0010` projection.

[Owner analysis submission (038)](ANALYSIS.md) adds explicit owner-origin case
publication, immutable requests/pending deliveries and recovery metadata. Its
policy installation and `app_0014` migration are explicit operator actions.
[Application sync (039)](SYNC.md) adds durable dispatch, verified evidence hydration, guarded transport result storage and owner progress. [Integrated outcomes (050)](SYNC.md#integrated-business-execution-and-promotion-050) connect real deterministic execution to independently guarded acceptance and bounded grounded case reads. Reconciliation clearance never authorizes payment.
[Owner upload requests (028)](UPLOAD_REQUESTS.md) adds owner-bound, expiring
invitation creation and private metadata reads. Email, client sessions, uploads
and invitation UI remain downstream work.

FastAPI scaffold for xSyncrAI-001, following the previous `assistant_service`
application entry point, application factory, and `src/apis` organization.
Requires Python 3.13 and Poetry 2.x.

## Setup

From the repository root, create and activate the backend virtual environment,
then install Poetry inside it:

```bash
cd backend
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install "poetry>=2,<3"
poetry --version
make install
cp .env.example .env
make start
```

If `backend/.venv` already exists with Python 3.13, skip the environment-creation
command and activate it. Poetry uses the active virtual environment and installs
project dependencies from `poetry.lock`. Poetry itself is installed in that same
environment by the pip command above.

In each new terminal, run `cd backend` from the repository root and
`source .venv/bin/activate` before using the Make targets. These activation
commands apply to macOS/Linux shells.

Configuration has working local defaults; copying `.env.example` is optional.
Invalid configuration stops application creation before the server starts.

| Setting | Default | Purpose |
| --- | --- | --- |
| `SYNCRAI_APP_NAME` | `xSyncrAI API` | Nonempty application title shown in OpenAPI/docs |
| `SYNCRAI_ENVIRONMENT` | `local` | One of `local`, `test`, `development`, `staging`, `production` |
| `SYNCRAI_DEBUG` | `false` | Boolean debug setting; keep disabled outside local development |

Process environment variables override `.env` values, which override defaults.
The optional `.env` file is read from the current working directory, so run Make
commands from `backend`. No database, mail service, or model provider is needed. The workflow service is optional for startup and health, and required only when running the diagnostic below.

Keep `poetry.lock` with the project for repeatable dependency installs. Poetry is
installed as a developer tool inside the activated environment, rather than as an
application dependency; use `make install` without a destructive environment sync.

- API docs: http://127.0.0.1:8000/docs
- OpenAPI: http://127.0.0.1:8000/openapi.json
- Health: http://127.0.0.1:8000/health
- Liveness: http://127.0.0.1:8000/health/live

Health checks indicate that the API process is running. Database and other
external dependency readiness checks will be added when those services exist.

```bash
make check
make start PORT=8081
```

Use Ctrl+C to stop the server. Run commands from `backend` so `.env` is loaded
from that directory. `make build` is an alias for installing dependencies.

With the server running, verify the local HTTP endpoints in another terminal:

```bash
curl --fail http://127.0.0.1:8000/health
curl --fail http://127.0.0.1:8000/health/live
curl --fail http://127.0.0.1:8000/openapi.json
```

Both health responses are `{"status":"ok"}`. Open `/docs` in a browser for the
interactive API documentation. For `make start PORT=8081`, use port 8081 in these
URLs instead. The development server binds to loopback by default.

## Three-service diagnostic

The application now exposes `POST /api/v1/demo-runs`, forwarding one validated request over HTTP to the standalone workflow's real deterministic graph. It is a local diagnostic, not invoice analysis, authentication, a persistent job, or payment approval. Health remains process liveness even when the workflow is stopped.

| Setting | Default | Purpose |
| --- | --- | --- |
| `SYNCRAI_WORKFLOW_BASE_URL` | `http://127.0.0.1:8001` | HTTP(S) origin only; no credentials, path, query, or fragment |
| `SYNCRAI_WORKFLOW_TIMEOUT_SECONDS` | `5.0` | Finite positive HTTP timeout and overall upstream deadline |

Like existing settings, process variables override optional `.env` values. Client creation makes no network connection at startup. Requests have no automatic retries or redirects, ignore proxy environment variables, and read at most 64 KiB of a successful upstream response. The configured target comes from server settings, never browser input.

Start the workflow from a separate terminal using its [README](../agentic-workflow/README.md), then start this API. Try:

```bash
curl -sS http://127.0.0.1:8000/api/v1/demo-runs \
  -H 'Content-Type: application/json' \
  -d '{"schema_version":"1.0","request_id":"526d8384-f5ab-4c27-99d3-e4cdf76cce9b","message":"  Hello   xSyncrAI  "}'
```

HTTP 200 contains `schema_version: "1.0"`, the original UUID, `workflow_version: "demo-v1"`, `status: "completed"`, `demo: true`, `normalized_message: "Hello xSyncrAI"`, and `steps: ["normalize_message", "build_result"]`. Unknown/missing fields, unsupported versions, invalid UUIDs, and non-string/blank/overlong messages return 422 before dispatch. Message length is 1–1000 Unicode characters.

For valid input, dependency failures return `{"error":{"code":"workflow_unavailable","request_id":"<original UUID>"}}` with these mappings:

| Status | Code | Meaning |
| --- | --- | --- |
| 503 | `workflow_unavailable` | Connection/network failure |
| 504 | `workflow_timeout` | HTTP timeout or total deadline |
| 502 | `workflow_failed` | Workflow returned a non-200 status |
| 502 | `workflow_invalid_response` | Oversized/malformed/invalid result, mismatched UUID, or unexpected normalized message |

Failures do not echo messages, upstream bodies, internal addresses, or traces. Request IDs provide correlation, not idempotency; each retry executes again. Client timeout/disconnection does not guarantee cancellation of graph execution already started.

For an alternate workflow port, start it on 8002 and run this API with:

```bash
SYNCRAI_WORKFLOW_BASE_URL=http://127.0.0.1:8002 make start
```

The [frontend setup](../frontend/README.md#three-service-connectivity-demo) documents the browser, local proxy, and built-preview path. See [xSyncrAI-004](../tasks/xSyncrAI-004.md) and its [OpenSpec change](../openspec/changes/archive/2026-10-28-connect-three-applications/proposal.md) for scope and verification evidence.

## PostgreSQL migrations (explicit opt-in)

[Database setup and verification](../database/README.md) covers the complete reviewed baseline, separate service/evaluation histories, private target profiles and restricted credentials. Run administrative initialization from the repository root only when explicitly deploying to a named database; it is separate from API startup and never a default test side effect.

After initialization, from `backend`:

```bash
make db-current DB_CONFIG=/absolute/private/.env.database-local.json
make db-upgrade DB_CONFIG=/absolute/private/.env.database-local.json
make db-check
```

`db-current`/`db-upgrade` use only the application migration identity. `db-check` runs the complete disposable PostgreSQL migration/parity/login suite and requires Docker; it does not target the persistent developer database. `make check`, startup, health and demo endpoints remain database-independent. `src.database` provides an optional explicit synchronous transaction helper for later database-dependent features; registration uses its restricted auth capability; intake APIs remain downstream. Never use the provisioning account as a runtime connection or put its secrets in `alembic.ini`.

## Compose environment

See the [local Compose guide](../localdev/README.md) for container builds, persistent dependencies, private configuration, explicit initialization, and disposable verification. Compose runs built images; rebuild after source changes. The existing host setup remains available for development with hot reload.

## HTTP contracts

See the [HTTP contract guide](../docs/architecture/xSyncrAI-HTTP-Contracts.md) for live Swagger schemas, reviewed contract release 1.0.1, transport correlation, planned business components, and independent/aggregate contract checks. Normal checks verify local released artifacts; checking never rewrites a snapshot.

## Owner registration

See [registration setup, policy, maintenance and checks](REGISTRATION.md) for xSyncrAI-010. Registration persists pending accounts; the separate verification API/email is available below, while login remains downstream.

Owner verification API/email and its disposable checks: [verification guide](VERIFICATION.md). Account pages remain story 052.

Owner login/logout, current account, session CSRF and durable login limits are documented in [Owner sessions](SESSIONS.md). Account browser pages remain 051/052.

Owner recovery APIs and Mailpit reset links are documented in [Password recovery](RECOVERY.md); browser recovery pages remain 052.

Shared owner business route registration, separate app-capability setup and transaction-bound permissions: [Authorization guide](AUTHORIZATION.md). Existing account and public diagnostic contracts are preserved.

## Owner evidence intake

See [batch creation, private staging, retries and maintenance](INTAKE.md) for configuration and contracts. Newly admitted files pass through the automatic Linux/Compose security validator (023), then the fixed CSV/EML normalizer (024). Normalization retains source metadata, exact values and citations with restart recovery. See [024 verification](../tasks/xSyncrAI-024.md) and [its runtime guide](INTAKE.md#structured-normalization-024) for explicit app_0010 upgrade, progress inspection, readiness and bounds. Case finalization and business analysis remain separate work.

Persistent organization-scoped case list/detail APIs and bounded history/evidence reads: [case inspection guide](CASES.md). Case creation remains the explicit Start analysis responsibility of 038.

Owner-only validated corrections, immutable evidence membership, history and shared batch invalidation: [correction API guide](CORRECTIONS.md). Submission/reruns remain with 038/039.

## Reconciliation summaries (042)

See [summary APIs and counting rules](SUMMARY.md) for authorized organization/batch aggregates, exact per-currency review amounts and explicit evaluation unavailability. Overview delivery remains story 053.

042 is [reviewed and archived](../tasks/xSyncrAI-042.md); the maintained [reconciliation-summary specification](../openspec/specs/reconciliation-summary/spec.md) records the delivered operational-summary and evaluation-unavailability contract.

## Owner decisions (040)

The [decision API guide](DECISIONS.md) covers owner-only scoped resolve/reject/request-more commands, version-bound context, durable commit receipts and deployment through app_0028. Decision UI remains in 058. Runtime and migration acceptance are tracked in [040](../tasks/xSyncrAI-040.md). The [archived plan](../openspec/changes/archive/2026-11-24-implement-scoped-reviewer-decisions/proposal.md) retains the approved decision scope and design.

### Review collection counts (075)

Case list reads support `cohort=review_required` (awaiting review plus awaiting information), mutually exclusive with a single `status`. `total_count` is an exact integer string for all authorized matches before the cursor. Count and page use the existing repeatable-read snapshot; filters, cursor binding and current organization authority apply to both. See the [HTTP contract guide](../docs/architecture/xSyncrAI-HTTP-Contracts.md#review-queue-cohorts-and-counts-075). Run `PYTHONPATH=backend backend/.venv/bin/python -m database.verify_cases` from the root for disposable database collection verification.

## Prioritized check outcomes (076)

Case readers can use the additive `check-outcomes` projection for complete reported
cohort totals and globally prioritized bounded pages. See the [HTTP contract](../docs/architecture/xSyncrAI-HTTP-Contracts.md#prioritized-case-check-outcomes-076).
Existing checks/explanation endpoints remain compatible. Deploy the existing app_0029
history applicability capability before using this projection; no new migration is needed.
Run `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_check_outcomes`
from the checkout root for exclusively disposable PostgreSQL and real deterministic
workflow/decision acceptance; Docker is required and the harness cleans up its resources.
It makes no paid provider calls. Unit contracts: from `backend/`, run
`.venv/bin/python -m pytest tests/test_check_outcomes.py tests/test_cases.py -q`.

076 is archived: [design and decisions](../openspec/changes/archive/2026-11-25-present-prioritized-check-outcomes/design.md); maintained requirements live in [case-inspection](../openspec/specs/case-inspection/spec.md). Verification evidence and known limits remain in the [task record](../tasks/xSyncrAI-076.md).

## Published evaluation aggregates (059)

Evaluation discovery/detail reads now expose immutable organization-scoped public reports, with a separate explicitly privileged publication command. Runtime never reads restricted labels. See the [producer contract and deployment steps](examples/evaluation/README.md) for `app_0031`, bootstrap, versioned schema, batch compatibility, sample/denominator semantics and disposable verification. Only 064 can provide genuine held-out acceptance evidence; the checked-in report is labeled development verification.

[Large CSV analysis](LARGE_CSV.md) documents the new bounded parent/child contracts,
durable execution, global reconciliation, owner readback and capacity checks for
up to 100 invoices. The guide includes rollout flags, unchanged provider budgets,
recovery and the qualified real-service acceptance evidence.
