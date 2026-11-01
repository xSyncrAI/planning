# xSyncrAI-009 — Decide owner onboarding and session policy

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-005, xSyncrAI-008 — both Done |
| OpenSpec change | [decide-owner-onboarding-session-policy](../openspec/changes/archive/2026-11-01-decide-owner-onboarding-session-policy/proposal.md) |

## Objective and decisions

Deliver the [009 policy spike](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-009--decide-owner-onboarding-and-session-policy). The user confirmed self-registration with email/password and Mailpit verification on November 1, 2026. [Design](../openspec/changes/archive/2026-11-01-decide-owner-onboarding-session-policy/design.md) records the password, recovery, session and local transport policy adopted by the user’s apply request. Only downstream dependency versions, hashing benchmarks and fixture locations remain deferrable details.

[Policy requirements](../openspec/changes/archive/2026-11-01-decide-owner-onboarding-session-policy/specs/owner-account-policy/spec.md) and the [checklist](../openspec/changes/archive/2026-11-01-decide-owner-onboarding-session-policy/tasks.md) own detail. Applying 009 records decisions in the maintained account design; accounts, migrations, UI and gateway deployment remain downstream. Mock workspace/client flows do not cover owner account screens; the design records that handoff to 052.

## Verification and handoff

Applied the approved policy plan to the [maintained account design](../docs/architecture/xSyncrAI-Accounts-and-Intake.md#owner-accounts) on November 1, 2026: registration/normalization, password hashing, verification/recovery, revocable sessions, browser/CSRF and local transport, plus durable abuse-limit obligations and a downstream acceptance matrix. The existing DDL supports credential versions, token purposes, digests and fixed expiry; throttle storage remains downstream. No dependencies, DDL, endpoint contracts or runtime code changed.

Verification passed: `openspec validate decide-owner-onboarding-session-policy --strict`; `python3 scripts/render_backlog.py --check`; scoped Markdown file and heading targets; scoped `git diff --check`; and semantic comparison confirming other backlog story records are unchanged. Three incorrect new backlog anchors were corrected before the link check passed. Runtime Mailpit/account, browser/session, CSRF, recovery and authorization checks remain pending in 010–015 and 051/052; service tests were not run for this documentation-only policy delivery.

User authorized archival on November 1, 2026 after clarification that 009 delivers policy documentation only. Archived as [2026-11-01-decide-owner-onboarding-session-policy](../openspec/changes/archive/2026-11-01-decide-owner-onboarding-session-policy/proposal.md) with all six tasks complete. Synced all seven requirements and the authored Purpose to the [maintained owner policy](../openspec/specs/owner-account-policy/spec.md); strict validation passed for the change and all 13 maintained specifications. No commit or push occurred. Dependent account stories require separate planning/implementation requests; runtime account acceptance remains pending.
