# xSyncrAI-007 — Assemble the local development environment

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-001, xSyncrAI-002, xSyncrAI-003, xSyncrAI-006 — all Done |
| OpenSpec change | [assemble-local-development-environment](../openspec/changes/archive/2026-10-31-assemble-local-development-environment/proposal.md) |

## Objective and scope

Delivered the [007 local environment](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-007--assemble-the-local-development-environment): Compose for the UI, APIs, PostgreSQL, Mailpit, scanner and persistent evidence storage. Keep today's synchronous diagnostic; worker activation belongs to 039/045. This boundary was settled in the exploration/proposal conversation on October 31, 2026. No synchronous business pipeline is introduced.

The [design](../openspec/changes/archive/2026-10-31-assemble-local-development-environment/design.md), [requirements](../openspec/changes/archive/2026-10-31-assemble-local-development-environment/specs/local-development-environment/spec.md), and [implementation checklist](../openspec/changes/archive/2026-10-31-assemble-local-development-environment/tasks.md) own details. The environment uses ClamAV, filesystem volumes, explicit 006 administration, and isolated verification. Immutable image references are in Compose/Dockerfiles; measured scanner resource/readiness evidence is recorded below. Existing persistent developer resources are outside deployment scope.

## Verification and handoff

Implemented the Compose environment and documented commands in the [local guide](../localdev/README.md). Service checks passed (backend 60, workflow 53, frontend 27 tests), along with 5 new local-tooling safety tests and lint/format checks. Real database initialization/isolation, SMTP capture, scanning, persistence, synchronous connectivity and failure behavior passed in isolated projects; see [verification evidence](../localdev/VERIFICATION.md) and its browser screenshots.

The final `./scripts/compose-verify.sh` run passed and automatically removed its own containers, network and four volumes. Expected workflow/scanner failures returned nonzero; restoration checks passed. Strict OpenSpec validation, generated backlog consistency, local document file targets, and whitespace checks passed. Implementation verification did not initialize or migrate an ordinary persistent developer database.

Review follow-up adds `./scripts/compose.sh` for one-command startup/checks and moves future disposable credential profiles to the system temporary directory. Fresh/repeated launcher checks passed with stable credentials and volume-retaining shutdown. The existing `.env.*` rule already ignores private Compose directories; only the credential-free example is shared.

The revised disposable harness passed using a system temporary profile and removed its own resources. All 14 tasks are complete. The user reported successful local Docker startup and approved archival on October 31, 2026. The change is archived and its 10 requirements are synced to the [maintained environment specification](../openspec/specs/local-development-environment/spec.md). Strict validation passed for all 10 maintained specs; post-archive validation passed for all 11 active items, archived/current file links, active-change inventory, backlog consistency and whitespace. No commit or push occurred.


## Post-archive maintenance

At the user's request, startup now invokes guarded cleanup for obsolete repository-level `.env.compose-check.*` profiles. It preserves persistent/selected configuration, Docker-mounted profiles, symlinks and unknown contents; inventory failures or remaining verification volumes prevent removal. Five focused cleanup tests and the existing five safety tests passed, along with lint and shell syntax checks. The maintained environment spec and local guide document this behavior; archived planning artifacts remain unchanged.
