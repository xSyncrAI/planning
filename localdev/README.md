# Local Compose environment

Story [007](../tasks/xSyncrAI-007.md) packages the current synchronous diagnostic plus persistent dependencies. It does not implement accounts, uploads, reconciliation, or background jobs. The [host launcher](../README.md#run-all-three-services-for-manual-testing) remains the quickest option for source hot reload. Compose runs built images: rebuild and recreate after editing source.

## Prerequisites

Use Docker Engine/Desktop with Compose v2 or newer, a POSIX shell (macOS/Linux or WSL), available loopback ports, and network access to image/package registries and ClamAV signature updates. Host Python, Poetry, and Node are not needed for this path. Official images are pinned by digest; application packages install from existing lockfiles. Images support Linux arm64 and amd64; verification evidence identifies the platform actually tested.

Allow at least 4 GiB to Docker and additional headroom if other projects are running. ClamAV loads a large signature database: first startup can require several minutes and internet access. The dependency check allows 600 seconds by default; an unavailable scanner fails readiness rather than being treated as safe. See [ClamAV's container guidance](https://github.com/Cisco-Talos/clamav/blob/main/README.Docker.md) and [Mailpit's health endpoints](https://mailpit.axllent.org/docs/integration/healthcheck/).

## First setup

From the repository root, with Docker running:

```sh
./scripts/compose.sh
```

This builds all images, prepares private settings, starts all six services, waits for PostgreSQL, explicitly initializes/upgrades the selected Compose database, and runs functional dependency checks. It prints the UI and Mailpit URLs when ready. First startup can take several minutes for image downloads and scanner warmup. Repeating the command preserves credentials and data; it reapplies supported migrations through the existing explicit administrative tooling.

Open the printed UI URL and click **Run demo**. Then open Mailpit to inspect the test email. That is the short manual check.

```sh
./scripts/compose.sh status
./scripts/compose.sh check
./scripts/compose.sh logs
./scripts/compose.sh down
```

`down` retains volumes and private settings. If startup fails, the script exits nonzero and leaves resources available for inspection with `logs`; fix the reported issue and rerun. API startup itself still performs no migration. The default new database port is 5433; the launcher does not adopt the existing `xsyncrai-postgres` container or read/change `.env.postgres`.

The launcher uses `SYNCRAI_CONFIG_DIR` from the shell environment, defaulting to `.env.compose` in the repository. Port overrides in `.env` continue to work. The individual Compose commands below remain available for targeted checks and administration.

`prepare` creates an ignored private profile, an administrative password, and separate capability files under `.env.compose`. Repeating it validates the existing target and preserves passwords. Keep this directory private and retain it alongside its database volume; do not delete or regenerate it as a way to repair a database. Compose configuration contains file paths rather than interpolated passwords. Only the one-shot administrative container receives the full profile; PostgreSQL receives its own bootstrap password file. The API receives only the auth capability export for registration, connects lazily on account requests and never migrates at startup. Other capability files remain reserved for downstream runtime features.

## Open and inspect

| Component | Default host URL / endpoint |
| --- | --- |
| UI | http://127.0.0.1:5173/diagnostics |
| Application API docs | http://127.0.0.1:8000/docs |
| Workflow API docs | http://127.0.0.1:8001/docs |
| PostgreSQL | 127.0.0.1:5433, database `xsyncrai` |
| Mailpit inbox | http://127.0.0.1:8025 |
| SMTP / scanner | Compose-only `mailpit:1025` / `scanner:3310` |

Open `/diagnostics` and use **Development connectivity → Run demo**. Expect `Hello xSyncrAI`, the request UUID, `demo-v1`, and ordered graph steps. The browser uses the frontend's same-origin `/api` proxy; the application calls the workflow API over the Compose network. There is no model or job queue involved.

`admin check` separately verifies the real diagnostic, restricted database connectivity, a synthetic SMTP message visible in Mailpit, clean/EICAR scanner results, and the live validator/scanner/parser readiness probe. The administrative check does not submit product evidence; the automatic validator handles admitted uploads. It returns nonzero on an unavailable dependency. API `/health/live` remains process liveness only, even if PostgreSQL, Mailpit, or scanning is unavailable. File permissions and restart persistence are covered by the disposable harness below.

```sh
docker compose ps
docker compose logs --tail 50 api workflow
docker compose logs --tail 50 scanner
docker compose --profile tools run --rm --no-deps admin database
docker compose --profile tools run --rm --no-deps admin mail
docker compose --profile tools run --rm --no-deps admin scanner
```

Do not publish SMTP/scanning or bind ports to all interfaces. Loopback HTTP is for the current local diagnostic; 009 still owns account session/HTTPS policy. No hosted authentication exception is introduced.

## Ordinary lifecycle and upgrades

```sh
docker compose up -d --build
docker compose stop
docker compose up -d
docker compose down
```

`stop`, `down`, and container recreation retain project volumes. Evidence is mounted only into the API at `/data/quarantine` and `/data/evidence`, outside static paths and owned by UID 10001. Workflow accesses future evidence through scoped HTTP, not a filesystem mount. PostgreSQL uses `/var/lib/postgresql` (the PostgreSQL 18 volume layout); scanner signatures persist at `/var/lib/clamav`. Mailpit is a temporary developer inbox and may clear on recreation.

Migrations are always explicit; use these after initialization:

```sh
docker compose --profile tools run --rm --no-deps admin current --history app
docker compose --profile tools run --rm --no-deps admin upgrade --history app
docker compose --profile tools run --rm --no-deps admin upgrade --history workflow
docker compose --profile tools run --rm --no-deps admin upgrade --history evaluation
```

The administrative image reuses [006's database lifecycle](../database/README.md), without adding a SQL initialization path. It contains both service histories and the restricted evaluation history, but no answer labels or seeds. Ordinary APIs receive neither DDL credentials nor the full administrative profile. Preserve failed initialization state and retry after fixing the target/ownership problem; errors redact connection details.

There is no ordinary persistent reset command. Use the isolated disposable harness for repeatable clean environments; preserve developer volumes and private credentials. Do not use `down --volumes` on your ordinary project as a troubleshooting shortcut.

## Overrides and troubleshooting

Copy `.env.compose.example` to `.env` if needed and adjust the non-secret port settings. Existing `.env` files are not overwritten by setup. Use `SYNCRAI_CONFIG_DIR` for a different existing private directory and use the same value for every command targeting that project. Use `docker compose -p <new-name>` for a distinct new environment; do not reuse an existing project's name or secrets for another volume set.

A port conflict should produce an error without stopping the occupying process. Change only the corresponding `SYNCRAI_*_PORT` value; internal service ports remain unchanged. `SYNCRAI_SCANNER_TIMEOUT` controls the bounded functional scanner wait. Missing signatures/download failures, insufficient memory, or scanner crashes require inspecting scanner logs and fixing the dependency; they never count as clean scans. `docker compose ps` and targeted `admin` checks distinguish these failures from API liveness.

## Disposable verification

```sh
./scripts/compose-verify.sh
```

The harness creates its own unique project, private directory and random loopback ports; it never accepts an existing database/project target. It builds the images, initializes twice, tests restricted logins, functional mail/scanning, restart retention, live port/mount boundaries, workflow failure and scanner failure. Cleanup removes only its own resources, including disposable volumes. Private files are retained in the printed system temporary directory, with no secrets in output. It requires Docker access and creates temporary infrastructure, unlike service unit checks.

For browser review, `./scripts/compose-verify.sh --keep` retains only a successful run and prints its UI port and exact project cleanup command. Keep the printed `SYNCRAI_CONFIG_DIR` path for subsequent commands. Older `.env.compose-check.*` directories in the checkout are retained credentials from previous disposable verification runs; `.env.*` already ignores them. The only shared Compose environment file is the credential-free `.env.compose.example`.

On startup, `scripts/compose.sh` removes recognizable unused legacy `.env.compose-check.*` folders in this checkout. It preserves `.env.compose`, the selected configuration directory, mounted profiles (including stopped containers), symlinks, and folders containing unexpected files. Because legacy profiles have no project mapping, cleanup conservatively keeps them all while any verification volumes remain. If Docker inventory fails, nothing is removed. New temporary-directory profiles are outside this cleanup. The default harness always cleans up. No global prune or ordinary developer reset is performed.

The default Compose API lifecycle runs automatic evidence validation and normalization. Story **039** activates a separate application-image sync process with its restricted sync capability and read-only original-evidence access; **045** supplies the separate durable skeleton worker. **050** connects real deterministic 046–049 business execution and guarded outcome promotion. The existing one-shot diagnostic CLI is available separately and is not a background consumer. **023** owns scan-before-parse upload enforcement and **060** owns later minimal business-graph acceptance automation.

## Demo environment

Story [021](../tasks/xSyncrAI-021.md) adds a separate demo environment with two onboarded synthetic owners and prepared input files. It has its own Compose project (`xsyncrai-demo`), private folder (`.env.compose-demo`), PostgreSQL cluster, volumes, ports, and database (`xsyncrai_demo`). The ordinary environment still has no reset, and the demo tooling refuses it. The [design](../openspec/changes/archive/2026-11-04-demo-seed-and-reset/design.md) has the full protocol.

```sh
./scripts/demo.sh setup                            # owners, migrations and prepared files; safe to repeat
./scripts/demo.sh accounts                         # owners only; needs Docker and no host Python
./scripts/demo.sh files                            # prepared files only; needs synthetic/.venv and no Docker
./scripts/demo.sh status                           # owners, verification state and prepared file count
./scripts/demo.sh reset --confirm xsyncrai_demo    # replaces only xsyncrai_demo
./scripts/demo.sh down                             # stops services and retains volumes
```

| Component | Demo host URL / endpoint |
| --- | --- |
| UI | http://127.0.0.1:5183/diagnostics |
| Application API | http://127.0.0.1:8010 |
| Workflow API | http://127.0.0.1:8011 |
| PostgreSQL | 127.0.0.1:5443, database `xsyncrai_demo` |
| Mailpit inbox | http://127.0.0.1:8035 |

Change only port numbers, with `SYNCRAI_DEMO_UI_PORT`, `SYNCRAI_DEMO_API_PORT`, `SYNCRAI_DEMO_WORKFLOW_PORT`, `SYNCRAI_DEMO_DB_PORT`, and `SYNCRAI_DEMO_MAIL_PORT`. The command refuses `SYNCRAI_CONFIG_DIR`, `COMPOSE_PROJECT_NAME`, or `COMPOSE_FILE` values that select another target, and it has no host, database, URL, or force option. The scanner is started for automatic evidence validation; prepared demo fixtures are still not submitted by setup.

**What exists afterward.**

| Where | Content |
| --- | --- |
| `xsyncrai_demo` | Only what onboarding writes: users, credentials, organizations, memberships, verification tokens, send events, and pre-login contexts. **No intake data is persisted**, and there are no batches, documents, or cases |
| `.env.compose-demo` | Private profile, capability exports, claim, and random per-environment passwords in `demo-owners.json`. Passwords are never printed or committed, and they can't sign in until story 012 exists |
| `output/demo/` | Prepared input files per organization. **They are prepared, not submitted.** Nothing reads them yet |

The owners are `owner@alder-demo.test` (Alder Demo Supply) and `owner@birch-demo.test` (Birch Demo Traders), created through the real registration, email, and verification routes. This command does not provide login, intake, case handling, or an end-to-end workflow.

**Setup.** A preflight checks the private folder and tools, a fresh fixture build, the Docker tools, the target, and account state. The only things that come before the target check are creating a new demo private folder, building images, and starting `postgres`, `mailpit`, and `api`. Migrations, accounts, mail, passwords, and `output/demo` wait until every check passes. Setup refuses, without changing them, demo accounts that were modified, including a stored password hash that no longer matches the saved password.

**Target proof.** Each database write needs the private claim, the database marker, and the matching cluster identifier. Anything absent or different refuses. A cluster can be claimed only when it is pristine, so setup never adopts an existing database.

**Reset.** Reset stops `api`, `workflow`, and `frontend`, checks that no other writer runs, denies all connections to `xsyncrai_demo`, and counts evidence files. It then replaces that one database and checks again before any login gets access. Runtime logins receive connect rights only after all migrations succeed. Reset removes everything in `xsyncrai_demo`, including accounts you added by hand, and reports how many of those it removed. Other databases, roles, volumes, and private files stay as they were. Run `setup` afterward to recreate the owners with the same addresses and passwords.

**Refusals and recovery.**

| Message or situation | What to do |
| --- | --- |
| `busy` | Another demo command holds the lock. Wait for it. A lock whose process no longer exists is replaced automatically |
| `reset incomplete; run reset` | An earlier reset stopped partway. Run reset again; setup and accounts refuse until it finishes |
| `N evidence files exist` | Reset changed nothing and restored services. It never deletes files; see the handoff below |
| `evidence files appeared; no login has access` | A file arrived during the replacement. Remove it from the demo volume yourself, then run reset again |
| `modified demo account` | Run reset, then setup |
| `retry after about 60 seconds` | The verification resend limit applies. Run the command again after the wait |
| `a lock takeover was interrupted` | Confirm that no demo command runs, then remove the named file |

**The bound on the race protection.** The stopped services, the database fence, and the lock mean the supported tools can't write between the final file count and the drop. A person deliberately writing into a volume with their own tool during those seconds is detected by the post-check, not prevented.

**Handoff to 022.** Reset refuses while either demo evidence volume holds a file. Before any story writes a demo file, it must extend reset [as the design requires](../openspec/changes/archive/2026-11-04-demo-seed-and-reset/design.md#handoff-to-022), and keep the rule that no file is written without a successful database transaction first.

**Removing the demo.** No tool does this. For this project only, stop it and delete its volumes and private folder yourself:

```sh
SYNCRAI_CONFIG_DIR="$PWD/.env.compose-demo" docker compose --project-name xsyncrai-demo --profile tools down --volumes
rm -rf .env.compose-demo output/demo
```

Never use that command with another project name.

**Verification.** `backend/.venv/bin/python scripts/verify_demo.py` runs the disposable acceptance on uniquely named projects and removes only those. It accepts no target, runs a copy of `scripts/demo.sh` with only its project and folder constants replaced, and fails if Docker is unavailable. `backend/.venv/bin/python -m pytest localdev/tests -c localdev/pyproject.toml --rootdir localdev` runs the fast tests with a stub `docker`. Automated tests never use `xsyncrai-demo`.

## Registration capability

The API receives only `/run/secrets/account_auth`, a read-only export of the auth capability; it receives no migration/admin profile. Preparation preserves the original private `auth.json` (0600) and creates `api-auth.json` (0644) within the private 0700 profile directory so container UID 10001 can read the single mounted file. The directory and other capability files are never mounted into the API. Local/test HTTP account transport is explicitly opted in for loopback UI origins using `SYNCRAI_UI_PORT`. See the [registration guide](../backend/REGISTRATION.md) for real API calls and cleanup. API startup never migrates; use the explicit launcher initialization step.

### Owner evidence and demo reset

022 configures the API's separate app-only business capability and private quarantine directory in Compose. Setup continues to prepare host files only; submit them through the [owner batch API](../backend/INTAKE.md) using a verified owner session. Uploaded candidates remain private and staged until the automatic security gate validates them; business normalization remains downstream. Ordinary environments prepared before this change need an explicit rerun of their prepare/setup step to create the new `api-app.json` capability export, followed by the explicit app migration and API recreation. No existing credential is rotated.

Demo reset now inventories generated files against attempt IDs captured while the verified demo database is fenced. It stops every API/cleanup writer and checks all volume holders, records the exact evidence inventory, then removes attributable files within this project's quarantine/evidence volumes. Unknown files and symlinks refuse before destruction. The first unlink starts the destructive phase; interruption keeps the journal and database fence, and rerunning the same reset finishes removal and replacement. Neighbor projects, databases and private files remain outside the removal scope. Do not manually clear reset journals or restart writers during recovery. Cleanup through an owner session is separate and preserves admitted evidence.

## Automatic evidence validation (023)

The Linux API image includes the isolated parser runtime. Compose explicitly enables automatic validation and automatic post-validation normalization; native host diagnostics remain supported with both disabled. Explicit initialization applies app_0010; startup itself never migrates. Ordinary and demo intake start the scanner, and demo reset stops the API and both consumers, fences database authority and acquires storage ownership before removal. The API has a 180-second shutdown grace period for bounded interpretation/publication work. See [024 verification](../tasks/xSyncrAI-024.md) for draft limitations and pending acceptance.

`/health/validation` is separate from `/health/live`: readiness requires the configured database claim path plus functional scanner/parser probes, and scanner outages keep evidence quarantined with visible retry status. Validation processes receive only admitted private file descriptors; no Docker socket, evidence mount or administrative credential is added to workflow or frontend services. See [the intake guide](../backend/INTAKE.md#automatic-validation-023) for profiles, bounds, inspection metadata and the 024 handoff. See the [023 task record](../tasks/xSyncrAI-023.md) for executed acceptance and review status.

## Automated connectivity acceptance (060)

From the repository root:

```sh
./scripts/connectivity-smoke.sh
```

Set up `backend/.venv` with Python 3.13 using the backend README, install supported Node 24 and `frontend` locked dependencies (`npm ci`), and explicitly install the pinned browser with `cd frontend && npx playwright install chromium`. Docker/Compose must be available. The command never installs tools. It uses the built Compose frontend and real Chromium; the browser entry is launcher-owned and does not belong to the account acceptance runner.

The command builds isolated images, creates a unique temporary project with random loopback ports, explicitly initializes its own database, detects an incomplete migration history, upgrades and compares all three revision sets with checkout heads, and checks restricted runtime access. Merely printing `current` revisions does not satisfy the migration gate. React submits through the real application API and workflow diagnostic. Actual workflow/API stops verify visible errors, cleared prior success and same-page retry; PostgreSQL stop verifies failed database readiness while liveness and the credential-free browser diagnostic still succeed.

Validation/normalization consumers are disabled only in this harness override. Mailpit/scanning, business reconciliation, accounts and intake acceptance remain covered by their separate verifiers. Ordinary Compose defaults and persistent developer/demo environments are unchanged. No existing project or database target argument is accepted.

The harness reports fixed stages, fails on missing prerequisites/unexpected failures/cleanup failure, and writes a sanitized JSON summary to ignored `output/connectivity-smoke/`. Build, startup, browser, HTTP and cleanup operations have finite deadlines. It removes its own containers, volumes, networks, processes and private files; a cleanup failure prints the retained private context for inspection. No raw subprocess logs or credentials are printed.

`./scripts/connectivity-smoke.sh --fault startup` and `--fault interrupt` deliberately exit nonzero after partial provisioning to verify cleanup. These flags do not skip assertions to produce a passing smoke result. For the broader environment check, continue using `./scripts/compose-verify.sh`.

### Durable workflow consumer (045)

The configured environment now starts a real `workflow-worker` after explicit
workflow migration to `wf_0002`. It consumes immutable synthetic 044 graph jobs;
it does not dispatch/import application analysis or compose the 046–049 commands.
The workflow API uses private workflow runtime and service-authentication mounts;
the worker receives only its runtime capability and publishes no ports. Neither
receives evidence mounts or migration/admin credentials. Preparation preserves
credentials and the service secret on repeated runs.

Workflow liveness remains database-independent. `/health/ready` checks the durable
schema/database and consumer heartbeat separately. A stopped worker becomes
unready after its 60-second heartbeat window; retained work resumes after restart
under lease fencing and bounded retries. `./scripts/compose.sh check` includes
workflow readiness. Demo reset stops workflow API and worker before replacing the
owned database and restores the services recorded in its journal.

Use `backend/.venv/bin/python -m localdev.workflow_smoke` from the root for isolated
045 Compose acceptance. It builds only its own project, uses random loopback ports,
verifies HTTP completion/restart/readiness/mount boundaries and removes only its
project resources. See [workflow commands and limits](../agentic-workflow/README.md#durable-skeleton-jobs-045).


## Application sync process (039)

Configured Compose runs `sync-worker` with a sync-only runtime export, internal
workflow secret and read-only private original-evidence mount. No workflow DB or
migration credentials enter it. Preparation preserves `runtime-sync.json` and
existing service credentials; schema upgrades remain explicit. The demo lifecycle
stops/quiesces sync before target replacement and restarts only recorded services.
Ordinary shutdown retains history. See [sync operation and limits](../backend/SYNC.md).
Process/schema readiness is distinct from business capability: disabled,
incompatible or absent business workers report unavailable and dispatch fails
safely. A running skeleton alone cannot establish business readiness.

## Integrated business execution (050)

Compose enables `SYNCRAI_WORKFLOW_BUSINESS_ENABLED` on workflow API/worker and runs
the independent application sync/promotion loops. Explicitly upgrade application
history through `app_0018` and workflow through `wf_0003`; startup does not migrate
or install policy. Provision an organization policy explicitly with
`database.configure_analysis` as described in [analysis setup](../backend/ANALYSIS.md).
No provider keys are required. Workflow has no evidence mount; only sync reads
private originals. A fresh business worker heartbeat is required for dispatch.
Disabling business execution retains existing requests/results; an explicit
owner rerun replaces unsupported retained v1 work with a new v2 request.

Ordinary restarts retain queue attempts, frozen envelopes, stored results and
promotion schedules. Existing shutdown/reset stops workflow and sync processes
before target replacement. Never downgrade populated business histories; disable
activation and use forward repair. The disposable
`scripts.verify_business_workspace` harness exercises real owner CSV/EML intake,
clear/review/shared/duplicate outcomes and worker restoration while preserving a
neighboring database sentinel. It does not establish the separate 069 gate.

### Opt-in live matching (071)

Ordinary Compose remains deterministic. After explicit app_0019/wf_0004 migration
and compatible reader/worker installation, `compose.matching.yaml` can be added as
an override. It requires approved `SYNCRAI_MATCHING_CONFIGURATION` JSON, an explicit
`SYNCRAI_WORKFLOW_MATCHING_ALLOWED_MODELS` JSON array, and a private
`SYNCRAI_MATCHING_KEY_FILE`. Only the workflow worker mounts that key. The API
receives selection/budget configuration, and the frontend/parser/graph child
receive no provider secret. Do not start this mode without a selected supported
model and explicit paid-test caps. See [071 workflow setup](../agentic-workflow/PIPELINE.md#live-matching-integration-071-in-progress).

`PYTHONPATH=.:backend backend/.venv/bin/python scripts/verify_matching_workspace.py`
creates and cleans up its own synthetic browser/service project. Its default is
an **offline SDK mock**, including an injected outage; it is not live acceptance.
A separately authorized live run requires the two explicit live arguments
specified in the workflow guide. The live outage check isolates provider DNS
connectivity in that disposable worker while retaining database access; it does
not claim an OpenAI service-wide outage. Present real 071 evidence alongside 069;
existing deterministic connectivity/050 commands retain their scope.

## Manual OpenAI UI demo

Use this separate demo launcher when you want to present a real browser upload
and actual OpenAI matching. Ordinary `./scripts/compose.sh` remains deterministic.
Docker Desktop and the existing backend virtual environment must be available;
put the existing `OPENAI_API_KEY` in the repository `.env` (never in a CSV).

From the repository root:

```sh
./scripts/openai-demo.sh up --spend-usd 2 --requests 48
```

Executing this command explicitly selects a **new manual demo run**, capped at
$2 and 48 requests including retries for the Alder demo organization. It does not
reset the ordinary application or an existing demo database. On first use it
creates the standard verified demo owners, applies supported migrations and
selects the fixture analysis policy for Alder. It builds the current UI/API/
workflow, starts both durable and sync workers with the matching override, mounts
the key only into the workflow worker, and waits for scanner/parser readiness.
Setup uploads nothing and submits no analysis. On a fresh target, the first
provider call follows Start analysis; retained queued live jobs can resume when
workers start. First startup
can take several minutes.

1. Open **http://127.0.0.1:5183/login** (the launcher prints the URL if ports differ).
2. Sign in as **owner@alder-demo.test**. Read the `alder` password from the private
   `.env.compose-demo/demo-owners.json`; the launcher never prints credentials.
3. Go to **Batches → New batch**, name it, and select **all four CSV files** from
   `output/openai-demo/`: `invoice.csv`, `supplier.csv`, `po.csv`, `receipt.csv`.
4. Click **Upload files**, wait for security validation, **Finalize intake →
   Confirm finalization**, wait for normalization, then **Start analysis**.
5. When results are accepted, click **View cases** and open **INV-7101**. Show its
   **Matching assistance** panel: live suggestion, requested/returned model
   `gpt-6-luna`, recorded call count, quoted evidence and working source links.
   Suggestions stay unconfirmed and review may remain required.

The same batch includes **INV-7102**, with genuinely missing matching identifiers
for abstention, and **INV-7103**, an exact-match zero-call control. Model behavior
is not scripted; failure, abstention or budget exhaustion is shown honestly.
Use these prepared three-case inputs: live mode deliberately rejects larger
registries. Do not upload the large general synthetic dataset for this smoke.

For the presentation, say: **“The durable workflow calls OpenAI, which chooses
read-only evidence tools and returns a validated, cited matching hypothesis.
The application persists it and shows its sources.”** CSV parsing remains
deterministic; this does not demonstrate integrated PDF extraction or payment
authority. The prior real browser acceptance evidence is linked from task 071.

```sh
./scripts/openai-demo.sh status
./scripts/openai-demo.sh down
```

`down` retains data, files and budget history. Repeating `up` with the same limits
preserves the authorized run UUID and already-consumed requests/reservations;
it never silently renews the budget. Private matching configuration and the
worker key copy live in ignored `.env.openai-demo/`; standard account/database
credentials remain in `.env.compose-demo/`. Limits printed by `status` are
configured totals, not remaining usage. This launcher enables Alder's demo policy;
use the Alder account for this run. Existing demo-account integrity checks still
apply: setup refuses modified/foreign targets instead of overwriting them.


## Opt-in PDF extraction (072)

This integration passed offline and bounded live acceptance and is archived;
see [072 status and evidence](../tasks/xSyncrAI-072.md).
The existing manual OpenAI demo above demonstrates CSV matching, not PDF extraction.
Ordinary Compose leaves PDF provider dispatch disabled. Preparation is credential
free; unsupported, unfinished or unconfigured PDFs block Start with explicit feedback.

Before activation, rebuild compatible API/sync/workflow images (including the shared
parser build inputs), explicitly upgrade application history through app_0027 and
workflow history through wf_0007 using the administrative commands above, and deploy
contract release 18.0.0 readers. Startup never migrates. Provision the organization
analysis policy explicitly as described in [ANALYSIS.md](../backend/ANALYSIS.md).
Add `compose.extraction.yaml` only after approval of an explicit
`SYNCRAI_EXTRACTION_CONFIGURATION` JSON, `SYNCRAI_WORKFLOW_EXTRACTION_ALLOWED_MODELS`
JSON array and private `SYNCRAI_EXTRACTION_KEY_FILE`. The key mounts only into the
workflow supervisor; frontend, parser and graph child receive none. A fresh capable
PDF worker heartbeat is required before readiness can permit Start.

From the root, with the backend virtual environment, locked frontend dependencies,
Node 24, Playwright Chromium and Docker available:

```sh
PYTHONPATH=.:backend backend/.venv/bin/python scripts/verify_extraction_workspace.py --run-label offline-review
```

This creates and removes only its own isolated services/volumes. It uses the real
browser, scanner, parser, database and workers with an SDK mock and no paid calls.
Synthetic screenshots, replay and call/reservation audits are retained under
`tasks/evidence/xSyncrAI-072/offline/offline-review/`. A failed run retains failure
evidence and must not be reported as acceptance. The separately authorized live
command additionally requires `--live-config <approved-json>` and
`--key-file <private-key-file>`; old 046/071 authorization does not transfer.

To disable new PDF processing, remove the extraction configuration/override and
recreate API, sync and workflow services with extraction disabled. Existing PDF
jobs remain retained and cannot be claimed by legacy workers. Re-enable only with
compatible readers, the same durable budgets and a capable worker. Disabling is
not cancellation of an already dispatched call. Preserve interpretations,
reservations and private credentials; do not reset a run UUID to regain allowance.
Populated histories must not be downgraded: repair forward. Ordinary stop/down
retains volumes; never use volume deletion as recovery. Completed records replay
without calls; known transient failures need an explicit owner rerun with remaining
budget, and indeterminate calls remain held for explicit operational recovery.

## Workflow recovery acceptance (063)

From the checkout root, run:

```bash
backend/.venv/bin/python -m scripts.verify_workflow_recovery
```

Requires Docker/Compose, the existing backend and workflow virtual environments,
local image build dependencies and available loopback ports. The command creates a
unique disposable Compose project, explicitly initializes current database heads,
creates synthetic owners, uploads CSV/EML through the real API and waits for real
security validation and normalization. It requires no browser or provider key.
Never point this command at a retained development/demo target; it accepts no
external target argument.

R01–R03 exercise committed-response loss and actual API/worker restarts. Private
proxy controls and mounted worker barriers exist only inside the harness override.
R04 adds focused sync/workflow/progress lease and post-lock fencing probes.
R05–R09 inspect stored-result restart recovery, concurrent promotion replay,
transaction rollback, a correction during held execution, superseding requests and
failed-rerun retention. R10 reuses the real pipeline authority-race probe; R11
checks restarted scoped reads and revoked/foreign denial. R12 runs recorded
matching/PDF/history checks with outbound provider connections denied. Offline
replay establishes recovery semantics, not live-model reliability or held-out
quality. Auto-clearance does not authorize payment.

Successful recovery scenarios require an accepted result for the active request,
not merely a still-visible previous outcome. R09 deliberately exhausts the
existing three-attempt queue allowance: that run must fail while preserving the
previous accepted outcome and freshness. R07 injects a transaction failure at
acceptance-history insertion and checks that business records roll back together.

The runner writes `output/workflow-recovery/<run-id>.json`, including source content
identity, schema heads, per-scenario results and cleanup status. Failed or unrun
scenarios are not passes. Error reports contain exception types and source locations,
never exception messages, credentials or evidence bodies. A nonzero result means
acceptance is incomplete, including if cleanup fails. A successful run removes its
owned containers/volumes and checks its neighboring sentinel before teardown.
Production fault endpoints, automatic migrations and retained-target reset are not
introduced. Existing component harness limitations must be recorded separately;
063 does not suppress their failures.

## Current owner-application acceptance (069)

Run `./scripts/acceptance.sh` from the repository root after the documented service,
synthetic and pinned-browser setup. The [acceptance guide](owner_acceptance/README.md)
explains stages, isolated resources, offline provider policy, diagnostic versus
full-pass semantics, failure controls and reports. 060 quick smoke remains
unchanged; 064 genuine held-out work is independent. See [069 progress](../tasks/xSyncrAI-069.md)
for executed results; the command's existence is not a passing acceptance claim.
