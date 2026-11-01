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
| UI | http://127.0.0.1:5173/overview |
| Application API docs | http://127.0.0.1:8000/docs |
| Workflow API docs | http://127.0.0.1:8001/docs |
| PostgreSQL | 127.0.0.1:5433, database `xsyncrai` |
| Mailpit inbox | http://127.0.0.1:8025 |
| SMTP / scanner | Compose-only `mailpit:1025` / `scanner:3310` |

In Overview, use **Development connectivity → Run demo**. Expect `Hello xSyncrAI`, the request UUID, `demo-v1`, and ordered graph steps. The browser uses the frontend's same-origin `/api` proxy; the application calls the workflow API over the Compose network. There is no model or job queue involved.

`admin check` separately verifies the real diagnostic, restricted database connectivity, a synthetic SMTP message visible in Mailpit, and clean/EICAR scanner results. It does not generate verification codes or scan uploaded product evidence. It returns nonzero on an unavailable dependency. API `/health/live` remains process liveness only, even if PostgreSQL, Mailpit, or scanning is unavailable. File permissions and restart persistence are covered by the disposable harness below.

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

The default Compose topology intentionally has no background workers. Story **039** will activate the application sync worker using the application image and its sync capability; **045** will activate the durable workflow worker using the workflow image. The existing one-shot diagnostic CLI is available separately and is not a background consumer. **023** owns scan-before-parse upload enforcement and **060** owns later minimal business-graph acceptance automation.

## Registration capability

The API receives only `/run/secrets/account_auth`, a read-only export of the auth capability; it receives no migration/admin profile. Preparation preserves the original private `auth.json` (0600) and creates `api-auth.json` (0644) within the private 0700 profile directory so container UID 10001 can read the single mounted file. The directory and other capability files are never mounted into the API. Local/test HTTP account transport is explicitly opted in for loopback UI origins using `SYNCRAI_UI_PORT`. See the [registration guide](../backend/REGISTRATION.md) for real API calls and cleanup. API startup never migrates; use the explicit launcher initialization step.
