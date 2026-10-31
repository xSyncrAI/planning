# Design

## Context

See [proposal](proposal.md) for motivation and [environment requirements](specs/local-development-environment/spec.md) for acceptance. There are no Dockerfiles or Compose files in the checkout. `scripts/dev.sh` starts three host processes; Vite already supports `SYNCRAI_DEV_API_TARGET`, and the backend supports a configurable workflow base URL. Python services use independent Poetry locks on Python 3.13; the frontend requires Node 24 >=24.19 and has a package lock. Existing APIs expose process liveness, not dependency readiness.

006 provides explicit `database.manage` credential generation/initialization/current/upgrade operations and separate runtime capabilities. Diagnostic APIs do not consume database configuration. The current workflow CLI is a one-shot diagnostic, not a durable worker. The architecture's separate repositories are a future destination; current code is available under three directories in this checkout.

## Goals / Non-Goals

**Goals:** Package actual delivered behavior, make supporting services independently verifiable, preserve credential boundaries, and keep ordinary restarts safe for local data.

**Non-Goals:** Business persistence endpoints, account/session implementation, hosted deployment, sibling repository extraction, synchronous business pipeline, full 060 acceptance automation, or worker implementation. No shared workflow evidence mount, Redis, or object-storage server is required. Local HTTPS/cookie policy remains 009; this environment exposes only the existing local diagnostic over loopback HTTP and does not introduce an authentication exception.

## Decisions

### D1. Root Compose with six long-running services

Use `frontend`, `api`, `workflow`, `postgres`, `mailpit`, and `scanner`. Add one explicit administrative tooling profile for one-shot operations; do not include fake worker services. Python images install their own locked dependencies, and the frontend uses `npm ci` with its supported Node version. Build exclusions omit `.env*` private files, virtual environments, node_modules, evaluation fixtures, Git metadata, and unrelated artifacts. Shared root tooling required for initialization is copied deliberately into the administrative image, not into every image.

Bind server processes to their container interfaces while publishing host ports only on `127.0.0.1`. Proposed defaults retain UI 5173, API 8000, workflow 8001; use PostgreSQL 5433 to avoid adopting the existing developer database, and Mailpit inbox 8025. Ports are independently overrideable. Mailpit SMTP and scanner are private network endpoints. Preserve the existing host launcher as the lighter diagnostic option. A root file fits the current checkout; moving orchestration into a future API repository can retain the same service boundaries.

### D2. Keep synchronous diagnostics and separate readiness

Vite proxies `/api` to `http://api:8000`; the application targets `http://workflow:8001`. No business API contracts change. Prefer a built-image development environment with rebuild/recreate instructions; host hot reload remains available via the existing launcher, avoiding platform-sensitive bind mounts and accidental host dependencies.

API healthchecks use existing liveness routes. Separate bounded environment checks establish database authentication/schema readiness, SMTP delivery, scanner readiness, and storage permissions. Compose service health can sequence dependencies, but it does not replace functional checks or later runtime retry behavior. Do not make API liveness depend on database/scanner availability. The full-environment verification command fails if a supporting dependency is unavailable, even when the diagnostic works. See [Docker startup ordering](https://docs.docker.com/compose/how-tos/startup-order/) for the distinction between started and healthy dependencies.

### D3. Explicit administration and private capability files

Reuse `database.manage` through an explicit one-shot administrative container with the root database tooling and both service migration assets/environments. It creates a private target profile for `postgres:5432` and runs initialization only when invoked; ordinary `up` never initializes or upgrades. Generate the database administrative secret locally without echoing it. Use ignored private files/Compose file secrets, not tracked passwords or interpolated credential values in rendered Compose output. Do not read, rewrite, adopt, or migrate the existing `.env.postgres` target.

The full profile and admin secret are mounted only for explicit administration. Generate separate private runtime capability files for later service use; API and workflow containers must never receive the full profile. The diagnostic need not open database connections. Verify runtime connectivity with disposable one-shot checks under the corresponding capability, not by adding startup queries to the APIs. Preserve target validation, repeated initialization semantics, and separate histories from 006; do not add a second SQL bootstrap path. Administrative container completion is a deployment action, not an API startup dependency.

### D4. Filesystem volumes and a private ClamAV service

Use project-scoped named volumes for PostgreSQL data, quarantine, accepted evidence, and scanner signatures. The API receives quarantine/evidence mounts with explicit ownership; the frontend and workflow receive neither. Future workflow evidence access remains scoped HTTP. A one-shot storage check writes synthetic sentinels as the intended API UID and verifies persistence and permissions. Do not mount these volumes into any public static directory.

Propose ClamAV's official container with `clamd` and signature updates, with signatures persisted independently. Verify clean content and the standard harmless EICAR fixture using an administrative streaming scan; no actual malware or user uploads are needed. Scanner readiness requires usable signatures and a functional scan, with bounded waits and clear first-download/network/resource requirements. Signature download failure never becomes a clean verdict. The scanner has no evidence volume mount; later intake code can stream files. Actual scan-before-parse enforcement belongs to 023. This infrastructure check is not upload acceptance. See [official ClamAV container guidance](https://github.com/Cisco-Talos/clamav/blob/main/README.Docker.md).

### D5. Isolated functional verification and safe lifecycle

Provide a narrowly scoped verification harness using a unique Compose project, generated private credentials, loopback port overrides, and volumes labeled for that run. Track exact resources; cleanup only that project's created resources. Never issue global prune, reset an arbitrary supplied database, or remove ordinary developer volumes. Normal documented shutdown retains volumes. Do not expose an ordinary persistent reset shortcut; disposable verification is the supported resettable target, consistent with 006.

Checks cover build/start, HTTP diagnostic correlation, browser success and dependency failure, explicit/repeated DB initialization, restricted connectivity/evaluation denial, SMTP capture, clean/EICAR scanning, file/database retention after recreation, effective port bindings, mounts, and credential exclusions. Capture evidence under the task record. 060 will later automate the complete minimal business graph; 007's harness exercises environment contracts only.

### D6. Documentation and future worker handoff

Update root/service/database guides only where setup or clarified boundaries change, and annotate the architecture's local-runtime discussion so its target topology is not confused with today's process list. 039 will add the application sync process using the application image and its sync capability. 045 will add the durable workflow process using the workflow image and workflow capability. Neither story is implemented or marked complete by 007. The one-shot diagnostic CLI remains available but is not a default Compose consumer.

## Risks / Trade-offs

- Scanner signature downloads and resource usage can dominate startup -> document memory/network prerequisites and bounded readiness failures; record measured requirements during apply.
- Private profile contains more authority than runtime needs -> mount it only for one-shot administration and inspect effective mounts/configuration for leaks.
- Existing developer ports/data can conflict -> distinct Compose project/volume ownership, default DB port 5433, explicit overrides, and no adoption of the existing container.
- Supporting dependencies are not yet used by product routes -> functional infrastructure checks demonstrate readiness without claiming implemented mail/upload/business behavior.
- Container architecture/image availability can differ across teammate machines -> select explicit supported image versions/digests and verify native image availability during apply; document the tested platform.

## Migration Plan

1. Add configuration and documentation without changing existing service contracts or database revisions.
2. Build and verify against an isolated project; record exact external image references and tested Docker/Compose/platform versions.
3. For developer use, create a new private configuration and project-owned volumes, then explicitly initialize the named target. Existing persistent environments remain untouched.
4. To stop using Compose, shut it down without deleting volumes and continue with the host launcher. No schema rollback is necessary. Failed initialization retries reuse the same profile through 006 tooling; never regenerate credentials to mask failure.

## Open Questions

Exact supported image patch versions/digests and measured scanner readiness/resource budgets will be recorded during apply after checking available artifacts on the supported platform. These do not change the topology, acceptance, or task boundaries.

## Manual verification follow-up

The user requested one-command startup during review. `scripts/compose.sh` is an explicit developer deployment action: it builds/prepares, waits for the five lightweight services, starts scanning, invokes 006 initialization, checks dependencies, and prints URLs. It defaults to up and also provides down/check/status/logs. It never resets data; API startup remains migration-free. Future disposable harness credentials live under the system temporary directory instead of creating repository-level test folders. Existing ignored test profiles are preserved.
