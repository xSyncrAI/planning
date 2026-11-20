# xSyncrAI-033 — Implement revocation and owner intake inbox

- Status: Blocked
- Owner: Unassigned
- Dependencies: xSyncrAI-028, xSyncrAI-032 (both To Do at proposal time).
- Acceptance: [backlog story](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-033--implement-revocation-and-owner-intake-inbox).
- OpenSpec: [implement-revocation-intake-inbox](../openspec/changes/implement-revocation-intake-inbox/proposal.md), schema `spec-driven`.

## Scope and decisions

Owner-only pending-access revocation, persistent client-labeled submission inspection and a race-safe accepted-submission eligibility handoff to explicit owner analysis. See [requirements](../openspec/changes/implement-revocation-intake-inbox/specs/client-intake-oversight/spec.md), [design](../openspec/changes/implement-revocation-intake-inbox/design.md) and [implementation checklist](../openspec/changes/implement-revocation-intake-inbox/tasks.md).

The [Client requests / submission inbox mock](../mocks/index.html) and [walkthrough](../mocks/README.md#client-upload-simulation) guide request status, Revoke and client/file metadata. Browser pages belong to 055; actual start publication belongs to 038 and dispatch/import to 039. Accepted submission consumes client access without automatically starting analysis. Revocation ordered before finalization blocks promotion; completed accepted evidence and receipt remain retained.

## Open questions and gate

No blocking product ambiguity. Delivered 028/032 lock/schema/route details remain unavailable; confirm them before implementation and stop if prerequisites are unmet. No prerequisite implementation is included in this change. [038](xSyncrAI-038.md) remains independently blocked; this proposal does not unblock its apply gate.

## Verification

Planning artifacts created; implementation and runtime acceptance pending. Checks passed: `openspec validate implement-revocation-intake-inbox --strict`; OpenSpec status reports 4/4 planning artifacts complete; `python3 scripts/render_backlog.py` and `--check`; local links in all five planning/task Markdown files; `git diff --check`. No runtime tests were run for this planning-only change. Status remains To Do; no application code or migrations changed.


## Apply gate — 2026-11-19

Selected `implement-revocation-intake-inbox`, schema `spec-driven`; apply reports 0/13 tasks complete. Task 1.1 remains unchecked because delivered prerequisite behavior cannot be verified: 028 and 032 are still To Do, neither has a task record, and [the application route registry](../backend/src/apis/__init__.py) registers no client request/submission routes. Scoped `rg` searches of `backend/src` and `backend/tests` for `client_submissions`, `upload_requests`, `submission/finalize` and `invitations/exchange` found no matches. Thus no concrete client finalization/retry or closure-lock protocol exists to integrate with.

The approved design's prerequisite decision and Migration Plan step 1 require stopping here. No application code, migrations or OpenSpec checkboxes changed; no runtime tests were run. Task/index/backlog status is Blocked, with acceptance and dependencies preserved. Resume apply after 028/032 delivery; any alternative scope requires an explicit plan update first. Strict OpenSpec validation, regenerated backlog consistency and diff checks passed for this tracking update.

## Owner-demo scheduling revision — November 19, 2026

033 remains core MVP scope and Blocked on 028/032, but is deferred outside the owner-only demo. The revised 038 plan no longer depends on 033: it rejects all client-origin/mixed/unclassified inputs. Statements above about independently blocked 038 describe the earlier scope. Future client-start support still requires this story and explicit integration; no client acceptance has been removed or implemented.
