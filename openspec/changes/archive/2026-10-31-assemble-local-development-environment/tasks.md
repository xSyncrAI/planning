# Tasks

## 1. Container builds and synchronous connectivity

- [x] 1.1 Add per-service Docker build definitions and build exclusions using existing lockfiles and supported Python/Node versions; verify clean builds without host environments, secrets, or evaluation fixture content in build contexts/images and record pinned image references/platform support.
- [x] 1.2 Add root Compose application services, internal HTTP targets, loopback port defaults/overrides, and liveness checks; verify real correlated diagnostic success through the UI proxy and inspect effective published bindings.
- [x] 1.3 Document Compose versus host-launcher usage and rebuild behavior in root/service guides; run focused service checks and confirm independent database-free startup plus the existing host launcher remain usable.

## 2. Database administration and persistence

- [x] 2.1 Add project-owned persistent PostgreSQL and explicit one-shot tooling with private configuration generation and separated admin/runtime files; verify no admin/full-profile mounts or interpolated secrets reach ordinary application containers or normal rendered configuration/logs.
- [x] 2.2 Reuse 006 initialization/current/upgrade tooling inside the administrative image; verify fresh/repeated initialization, all three histories at head, restricted runtime connectivity and evaluation denial on an isolated target without modifying existing developer resources.
- [x] 2.3 Document explicit initialization, upgrades, failure/retry and retained-volume shutdown in database/root guides; verify database sentinel survival after recreation and that ordinary API startup does not migrate.

## 3. Mail, evidence storage and scanning

- [x] 3.1 Add Mailpit with a loopback inbox and unpublished SMTP endpoint; verify a synthetic .test message is captured and document inspection and troubleshooting without implementing account email flows.
- [x] 3.2 Add separate quarantine/evidence volumes with API ownership and no workflow/frontend mounts; verify writes as the intended API UID, sentinel persistence after recreation, and lack of public/static exposure; document storage layout and future scoped HTTP access.
- [x] 3.3 Add the private ClamAV service and persistent signatures using an explicit supported image; verify usable signatures, clean/EICAR streaming results and a bounded unavailable-signature failure; document measured memory/download/readiness prerequisites and leave upload enforcement to 023.

## 4. Environment integration and handoff

- [x] 4.1 Add isolated environment verification with unique project resources, private credentials, port overrides and ownership-limited cleanup; run it end to end and verify failures return nonzero without touching ordinary developer resources.
- [x] 4.2 Capture real browser diagnostic success and workflow-unavailable feedback, inspect live ports/mounts, and confirm liveness versus dependency readiness under failure; record evidence in the story task without claiming business graph or worker acceptance.
- [x] 4.3 Align architecture/local-runtime documentation and task/backlog status with delivered behavior, retaining the synchronous diagnostic and 039/045 worker handoff; verify documentation links, `git diff --check`, generated backlog consistency and strict OpenSpec validation, and record remaining limitations before review.

## 5. Simplified manual verification

- [x] 5.1 Add a one-command developer launcher with up/down/check/status/logs, explicit initialization and URL output; verify first startup, repeat startup preserving credentials, dependency checks and volume-retaining shutdown in an isolated project, and update the setup guide.
- [x] 5.2 Move future disposable verification profiles to the system temporary directory and document existing ignore coverage; verify shell syntax, actual temporary-profile creation and unchanged ownership-scoped cleanup, plus OpenSpec/backlog/link consistency.

## Workflow follow-up

- Review delivered acceptance evidence before marking 007 Done or archiving.
- Use the archive workflow only when requested; 039/045 activate their own worker processes and 060 owns full minimal-graph integration acceptance.
