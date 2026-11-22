# xSyncrAI-015 — Test the complete owner account lifecycle

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-010, xSyncrAI-011, xSyncrAI-012, xSyncrAI-013, xSyncrAI-014 |
| OpenSpec change | [test-owner-account-lifecycle](../openspec/changes/archive/2026-11-06-test-owner-account-lifecycle/proposal.md) |

## Objective and planning

Plan integrated evidence for [015 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-015--test-the-complete-owner-account-lifecycle). The [design](../openspec/changes/archive/2026-11-06-test-owner-account-lifecycle/design.md) owns the real browser/API/PostgreSQL/Mailpit approach, scenario matrix and cleanup/reporting boundaries; the [checklist](../openspec/changes/archive/2026-11-06-test-owner-account-lifecycle/tasks.md) owns implementation work. Browser coverage uses delivered 051/052 account pages and the [mock account walkthrough](../mocks/README.md#owner-login-and-account-preview), with desktop/narrow keyboard and visual review.

Proposed implementation uses Playwright Chromium and disposable services, two independently registered owners, targeted expiry and shared-guard test-only probes. Existing behavior specifications stay unchanged; spec deltas are intentionally skipped for this testing/tooling change. No blocking planning questions remain. Story 013 remains In Review: its delivered authorization foundation supports probe evidence, while future actual record/file/client/workflow endpoints retain their acceptance obligations. Dependencies 010–012/014 and UI 051/052 are Done; this plan does not complete any dependency.

## Delivery and verification — November 6, 2026

Implemented the [owned acceptance launcher and guide](../localdev/acceptance/README.md), real Chromium account journey, restricted PostgreSQL/Mailpit integration, harness-only authorization probes and safe reporting. Fast frontend tests remain separate. The state digest includes identity, credentials, memberships, tokens, sessions, business fixtures, throttle attempts/events and post-authorization side-effect evidence. Normal production OpenAPI contains no acceptance probes.

- `PATH=/opt/homebrew/opt/node@24/bin:$PATH backend/.venv/bin/python -m localdev.acceptance.run`: two consecutive final successful runs, each completing all seven browser outcome groups plus secret scan and cleanup. One browser test covers seven outcome groups: two-org onboarding, tenant/session-CSRF, account-CSRF, recovery, logout, expiry and responsive/secret-storage checks; secret scan and resource cleanup also pass.
- Launcher `--fault startup` and `--fault interrupt`: intentionally failed at the injected stage and removed owned resources. Docker inventory afterward contained only the pre-existing developer PostgreSQL; developer/demo data was not used.
- Backend `.venv/bin/poetry run make check`: formatting/lint, 223 tests and application contract checks passed.
- Frontend Node 24 `npm run check`: typecheck/lint, 78 tests and consumer contract checks passed. Explicit acceptance/config TypeScript compilation also passed.
- `backend/.venv/bin/python -m database.verify`: 54 groups passed on disposable PostgreSQL 18.6, including registration, verification, sessions, recovery and authorization; verifier containers removed.
- `backend/.venv/bin/python scripts/contracts.py check`: aggregate exporters/releases/consumer provenance passed.
- Tooling isolation pytest and reporter secret-suppression Node test: one check each passed; acceptance Python formatting/lint passed.
- Runtime versions: Python 3.13.18, Node 24.22.1, Playwright 1.65.0 / Chromium v1254; Mailpit v1.32.0 matches development configuration.

Desktop/390px login screenshots were visually inspected alongside registration, recovery and missing-link account states. The navy/warm/terracotta layout is readable with no page overflow; keyboard Enter validation focuses the first invalid field and uses the maintained 15-character minimum. Safe [desktop](evidence/xSyncrAI-015/login-1280.png) and [narrow](evidence/xSyncrAI-015/login-390.png) evidence is retained; remaining generated screenshots are in ignored `output/account-acceptance/`. This is scoped account review, not pixel-perfect comparison or a full business-screen review.

## Review limits and finding

The passing journey reopens original email links through a fresh document. An earlier browser experiment reloaded a scrubbed verification URL and immediately reopened the original fragment URL in that same document: confirmation was displayed but no confirmation request was observed. This behavior remains unresolved and is not passing replacement-link evidence. A focused frontend investigation/fix requires the separately requested scope decision; no product code was changed to bypass it. Story 015 should remain In Review pending review of this finding and the acceptance evidence, rather than Done.

Authorization evidence remains foundation-only; actual future file/download/client/workflow endpoints and story 013's remaining obligations are unchanged. Local browser transport is the explicit loopback HTTP profile; hosted Secure behavior retains existing focused policy tests. No migration, public API change, commit, push or archive occurred. Next is review and resolution of the same-document finding; archive is a separate workflow after review.

Final OpenSpec strict validation, generated-backlog consistency, scoped local links and whitespace checks passed. All 13 implementation checklist tasks are complete; review and the separately raised same-document finding remain pending.

## Spec sync — November 6, 2026

Checked `test-owner-account-lifecycle` through CLI-resolved artifact paths: `artifactPaths.specs.existingOutputPaths` is empty and `.openspec.yaml` declares `skip_specs: true`. There are no delta specs to sync; no maintained specification was changed or inferred from the test tooling. The existing [owner policy](../openspec/specs/owner-account-policy/spec.md), [account onboarding](../openspec/specs/owner-account-onboarding/spec.md), [workspace navigation](../openspec/specs/workspace-navigation/spec.md) and [tenant boundary](../openspec/specs/tenant-identity-storage/spec.md) remain authoritative.

Strict validation passed for all 22 maintained specs and the active change; generated-backlog consistency, scoped local links and whitespace checks passed. This was a no-op specification sync with a task-note update; runtime tests were not rerun. The change stays active and story/task/index status remains In Review. Review and the same-document verification-link finding remain pending; this sync does not authorize a frontend fix, assert completion, archive, commit or push.

## Archive — November 6, 2026

Archived the completed acceptance-tooling change at the user's request as [2026-11-06-test-owner-account-lifecycle](../openspec/changes/archive/2026-11-06-test-owner-account-lifecycle/proposal.md). CLI checks confirmed all artifacts done or intentionally skipped and 13/13 tracked tasks complete. No delta specs existed (`skip_specs: true`), so no specification merge was needed. Archive naming was collision-checked; relocation-sensitive links were refreshed and verification evidence retained.

Strict maintained-spec and archived-change validation, scoped links/anchors, active-change inventory, generated-backlog consistency and whitespace checks passed. Runtime tests were not rerun for this archive/documentation-only operation. Story/task/index status stays In Review; archival neither resolves the same-document verification-link finding nor authorizes its frontend fix or marks story 013 complete. Next work is review and a separately scoped resolution of that finding. No commit or push occurred.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
