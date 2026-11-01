# xSyncrAI-052 — Build account and organization onboarding pages

| Field | Value |
| --- | --- |
| Status | To Do |
| Owner | Unassigned |
| Dependencies | xSyncrAI-010, xSyncrAI-011, xSyncrAI-012, xSyncrAI-014, xSyncrAI-051 |
| OpenSpec change | None for 052; [011 API/email plan](../openspec/changes/archive/2026-11-01-implement-owner-email-verification/proposal.md) supplies a dependency contract |

## Retained verification UI scope

User decision on November 1, 2026: [011](xSyncrAI-011.md) delivers API/email only. Preserve the verification browser flow within [052 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-052--build-account-and-organization-onboarding-pages), alongside registration, login/logout and recovery pages.

Implement /verify-email to receive the fragment token, promptly remove it from the URL and keep it only in memory. Bootstrap CSRF and confirm through explicit user action; GET/navigation must not verify. Provide initial verification request after registration, resend with cooldown feedback, accessible loading/success and missing/invalid/expired/replaced/replayed-link and dependency-error states. Set no-referrer, load no third-party resources on token pages and store no token in web storage. Verification does not log the owner in. Consume the archived [011 API contract/design](../openspec/changes/archive/2026-11-01-implement-owner-email-verification/design.md); the mock has no owner verification screen, so agree its appearance when planning 052.

## Verification

Scope reminder only; 052 has no implementation plan or delivered pages yet. Verify the complete browser-to-Mailpit-to-confirmation experience when implementing 052. Do not infer completion from 011 API tests.

The user deferred manual end-to-end account testing until 012 and 052 are complete when accepting archival of 011 on November 1, 2026. Preserve that combined review in 052 verification evidence.
