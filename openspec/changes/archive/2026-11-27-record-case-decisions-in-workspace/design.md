# Design

## Context

See [proposal](proposal.md) for motivation and [delta](specs/exception-queue-workspace/spec.md) for behavior. `frontend/src/cases/Workspace.tsx` owns session-scoped detail and queue return context; `query.ts` validates filters/cursor history. `CaseCorrection.tsx` and `correctionWrites.ts` demonstrate explicit review, immutable command retry and fresh-CSRF mutation. `CaseHistory.tsx` currently reads events/corrections rather than the full 040 receipt or 041 run APIs.

The existing [040 API](../../../../backend/DECISIONS.md) exposes owner-only decision-context and mutation, and read-authorized receipt pages. `backend/src/decision_models.py` defines exact limits and issue/observation identity. Context pages use `next_cursor`, not arbitrary next URLs. Current server context is authoritative; checks shown on a loaded page are not an eligibility oracle. Existing maintained workspace wording forbids mutations in its initial destination; the delta explicitly replaces that restriction while preserving header and access scenarios. Existing correction/rerun changes remain separate and must not be overwritten.

## Goals / Non-Goals

**Goals:** Isolate preparation, review, uncertain submission, receipt and refreshed state so a late response or outdated eligibility cannot confer authority. Reuse the current queue route and server decisions without expanding backend contracts.

**Non-Goals:** New decision policy, cross-case bulk decisions, automatic provider execution, uploads, evidence-link editing, full revision/run viewers, automatic reruns and completion of full 058. Existing focus/session follow-ups and the unchecked rerun browser gate remain independently tracked.

## Decisions

1. **Dedicated typed read/write adapters and decision panel.** Add case decision adapters and a panel alongside corrections/reruns, plus bounded receipt inspection reachable from the activity/decision area. Reuse the established request/CSRF/error conventions. Validate organization/case identity, string versions, UUIDs, bounds, response kind/scope/actor and receipt command correspondence before accepting success. Preserve legacy receipts' explicit unavailability and same-case rationale URL validation. Avoid inserting mutation logic into check presentation or deriving eligibility from check labels; these would duplicate server policy.

2. **Fresh context before review.** Read fresh case and context, bind case version, input revision, batch generation and accepted result/freshness; page with validated cursor at a fixed limit. Selections store explicit issue/observation pairs across consistent pages, at most 100. Display whole-analysis blocker count independently of selected/loaded rows. Invalidate the preparation on context drift. Resolve selects eligible unresolved business observations only; request-more defaults to explicit case-wide scope with optional selected observations; reject has no issue scopes. Server booleans govern each action independently. No implicit select-all or invented automatic closure. Optional provenance selection is limited to verifiably scoped current IDs and at most 32; empty provenance is valid and must not synthesize citations.

3. **Review and confirm one command.** Require trimmed rationale of 12–4096 Unicode characters, authority basis of 1–4096, and published body limits. Use an editable authority-basis field rather than inventing authority from the logged-in role. Review names the case, kind, selected issue scope and consequences, including rejection invalidating peer analyses and local information requests sending no message. Editing before dispatch requires renewed review and a fresh command/key. Block duplicate dispatch while preserving focus. Do not offer another new decision from obsolete detail after a save.

4. **In-memory exact retry.** Freeze serialized body and idempotency key at confirmation. A fresh submit verifies current context then obtains fresh CSRF; exact retry obtains fresh CSRF but must not reject the original command solely because current version advanced. Transport failure, timeout after dispatch, malformed success or server uncertainty retains the command. Definite 409/422 failures require fresh preparation. Missing authority clears private state; all responses are fenced by session/organization/case lifetime. Do not persist sensitive rationale/basis in browser storage in this slice. Before leaving/reloading with an uncertain command, disclose possible commit and offer receipt/history inspection after reopening; nothing automatically resubmits. Explicit abandonment warns that it does not undo a possible commit. Persisted recovery, as used for analysis commands, was considered but adds sensitive storage/lifecycle scope and is deferred.

5. **Receipt first, current state separately.** Validate the returned receipt against the submitted command; do not infer current outcome from `committed_state`. Preserve receipt success even when detail refresh fails. Then fetch fresh detail and invalidate loaded context, check outcomes, decision pages and activity as needed. Inspection labels actor IDs without inventing names. Receipt scope/commit state stays historical, never proof of present applicability; full run applicability belongs to the 041 viewer slice. A missing receipt API/capability is unavailability rather than an empty decision history.

6. **Save & next uses fresh server discovery.** Capture the existing valid queue filters/page size before submission; direct links use the default queue. After receipt plus detail refresh, remove cursor and visited starts and search from the first server page with the same filters and ordering. Do not replace an explicit status filter or combined cohort with a different filter. Skip the saved case and every row except `awaiting_review`; fetch fresh candidate detail before opening and skip it if no longer actionable. This is deterministic first eligible discovery, not a promise of the original row's successor. Bound each search to 10 server pages, then offer explicit Continue search using the continuation, Return to queue or cancellation. On cursor drift offer restart; on outage preserve receipt and retry discovery only. Exhaustion returns to a refreshed filtered queue with a saved notice. This avoids an unbounded scan and avoids misrepresenting a loaded page as the entire queue. Back navigation uses refreshed context rather than a cursor invalidated by the decision.

7. **Accessible mock adaptation.** Follow the mock's decision dialog, rationale, waiting state, duplicate workflow, Save & next and history interactions. Add the API-required authority basis and explicit scope, retaining the shared theme/check cards. Restore dialog focus to a surviving trigger or section heading; success/error destinations and page replacement honor the existing focus cancellation pattern. No changes to correction/rerun behavior to imitate simulated automatic clearance. Test desktop and 390px with keyboard and long text.

## Risks / Trade-offs

- Eligibility can change after review → the server revalidates the version and scope atomically; the browser requires renewed preparation on refusal.
- Filtered queues can contain many nonactionable rows → bounded searches with explicit continuation; never claim exhaustion on a pause or failure.
- A saved receipt can outlive the state it recorded → label commit state historically and refresh current detail independently.
- Reload loses an uncertain command → visible warning and receipt/history guidance; in-memory retry stays exact while the page survives.
- 040/041 independent review or deployment may reveal contract changes → both stay In Review; acceptance uses the compatible API and migrations in a disposable synthetic stack, without declaring retained environments ready.

## Migration Plan

Frontend-only delivery; no new contract, package or database migration. Verify compatible decision API and explicit app_0028-or-later installation on the selected disposable acceptance target. Existing app_0029 history behavior is preserved but not required for these receipt routes. Startup must not migrate. An unavailable decision capability fails safely while ordinary case inspection remains usable. Frontend rollback removes new controls and retains server receipts/history. Retained environment deployment, provider calls, merging and archiving require their separate requested workflows.

## Open Questions

No blocking product questions within this slice. Full revision/run inspection, evidence-link editing and complete 058 acceptance remain subsequent work, not unchecked implementation hidden in this plan.
