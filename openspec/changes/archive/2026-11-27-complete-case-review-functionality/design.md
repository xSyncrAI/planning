# Design

## Context

See [proposal](proposal.md) for motivation and the three deltas under `specs/` for behavior. [058](../../../../tasks/xSyncrAI-058.md) links the existing slices and remaining review records. `frontend/src/cases/CaseHistory.tsx` currently exposes activity and corrections only. `historyReads.ts` handles those current-context collections; it does not implement the distinct `HistoryContext`, logical-run availability or exact JSON fragments in `backend/src/history_models.py`. [041 routes](../../../../backend/CASES.md#revision-and-run-history-041) already supply revision/run discovery and pinned inspection.

`CaseCorrection.tsx`/`correctionWrites.ts` implement six deliberately selected fields and send `links: []`; `backend/src/correction_models.py` publishes eleven header and seven line fields plus five relationship types and four link actions. The original-field source endpoint validates the full published field allowlists. Link commands and current evidence/history reads exist, but a bounded eligible target/citation picker does not. `case_corrections.target`, `compatible`, ambiguity checks, citation validation and current finalized membership remain authoritative.

Foreground `runtime.check()` increments session generation. `SessionBoundary` allows an inert frame but `WorkspaceLayout` does not mount private content while unchecked; `CaseWorkspace` also keys state to generation. Consequently foreground rechecks discard reading state/drafts and refocus the heading. Preserve that private-content gate. The focus hook cancels on deliberate movement but cannot currently recover when the newly focused control is then removed by replacement. Earlier task notes record this and failed-pagination focus as Low follow-ups.

## Goals / Non-Goals

**Goals:** Complete functional 058 browser integration using existing mutation/history semantics; add only the missing bounded target-discovery projection; preserve explicit owner intent and readable history across safe foreground checks; close concrete focus/review gaps with attributable evidence.

**Non-Goals:** 077's complete queue/shell/case visual redesign, new reconciliation policy, master edits, line creation/deletion, later uploads into finalized batches, provider execution during reads, paid acceptance, payment or messaging. Do not refactor all historical artifacts or automatically merge/archive a slice to make its task count look complete.

## Decisions

### 1. Separate historical readers and recoverable view state

Introduce typed case-history adapters for `/revisions`, `/runs` and selected resources, validating exact same-organization/case/run paths, context identities, versions, availability, page limits and cursor/URL correspondence. Keep existing activity/correction views. Add discoverable Revisions and Analysis runs sections using the same case page and a selected-run read-only subview. Lists follow server order at 25 entries by default, at most 100; retain explicit Previous/Next and visited continuations rather than automatically crawling all entries.

Revision selection reads its immutable header, lines and effective membership through existing 037 URLs. Run selection reads `RunDetail` and exposes submitted inputs/lines/evidence, adopted/effective interpretation, checks/explanation/citations/participants, configuration/version metadata and decision applicability as bounded sections. Distinguish current input from current accepted analysis and active request; a run's stored/unpromoted/historical/invalid disposition is independent of processing success. Do not render a full raw workflow envelope or fetch a provider to complete a view.

Pin all selections to `HistoryContext`, request/result identity and current case version; clear incompatible pages/fragments on drift. Refresh reopens the selected run explicitly, never implicitly redirects to the current result. Values with `value_preview` are previews; exact JSON uses its guarded `value_url`, validated offsets and code-point continuations. Explicit Continue reads accumulate one resource up to 1 MiB before structured rendering; if the API/resource exceeds the safe browser bound, show a distinct exact-view limit with incomplete labeling and do not parse or imply a complete value. Keep reads cancellable; no unbounded eager loading. Use structured business labels with exact identities available as details.

Alternative considered: extending current history reader with optional context fields or reusing current `Analysis` by changing an ID. Rejected because current accepted-result APIs can silently lose selected-run identity, availability and original currency/interpretation semantics.

### 2. Preserve three meanings of a decision

Selected-run decision items separately show `at_acceptance`, `currently_applicable`, reasons, and acceptance applicability status (`recorded`, `unknown`, `not_accepted`). Follow exact same-case 040 receipt URLs and reuse validated receipt presentation. A receipt's committed state is not its applicability today. Legacy proof remains unknown; current stale analysis and rejection never confer closure. Per-check human resolution remains separate from deterministic pass counts. Current mutation controls remain outside historical subviews and always require current fresh preparation.

### 3. Complete field editing within the existing allowlists

Expand field selection to published header fields: invoice number, supplier ID/name, remit-to address, PO number, invoice date, currency, tax, shipping, discount and invoice total. Line fields are line number, PO-line number, item code, quantity, unit, unit price and line amount. The model's actual allowlists control; no extra fields are invented. Keep one operation per reviewed command as in the existing editor rather than introducing a bulk edit UI.

Read exact current values/classifications from the current immutable revision and stable line projection where the reduced frontend case-detail adapter currently omits a field. Use existing original-field citations, CSV cells or supported PDF references, with published validation and truthful unavailable-source feedback. Add field-specific format guidance, preserve raw replacement and explicit null, and never round/recalculate other amounts. The current source route already accepts these allowlists, so do not add a duplicate field-source service. Test every field mapping; adding supported fields must not weaken target-specific citation relevance.

### 4. Add narrow target/citation discovery without changing mutations

Add owner-only case routes:

- `GET /{case_id}/link-targets?relation=<supplier|po|po_line|receipt|email>&line_id=<when required>&q=<optional>&limit=25&cursor=...`.
- `GET /{case_id}/link-targets/{relation}/{target_id}/citations?line_id=<when required>&limit=25&cursor=...`.

Unknown/duplicate parameters fail closed. Search is literal, at most 200 Unicode characters. Limits are 1–100; cursor length at most 4096; response cap 1 MiB and no-store follow case inspection. Bind cursors to organization, case version, revision, shared batch generation, relation, stable line, normalized search/limit and target where relevant; use deterministic UUID tie-breakers. Check current owner authority, finalized included membership, normalization/security readiness and line ownership in every read transaction. Foreign/missing targets share nondisclosing failure behavior. Required missing capability is 503, never a successful empty picker.

Project only safe typed identity/display fields, scoped document/source IDs and bounded location references. Return current link state/identity and server-derived confirmation eligibility/reason without presenting it as commit authority. Compatibility, invalid classifications and logical-key ambiguity reuse the existing correction policy; refactor a shared pure/read policy helper if necessary instead of duplicating a weaker rule. Citation pages include direct eligible provenance from the target document with locations/excerpts and incomplete flags; proof remains constrained by current 037 validation. Do not list every organization reference record or require users to paste arbitrary UUIDs. Historical unusable links remain visible through retained evidence/history but are not offered as fresh eligible targets.

Publish additive models, executable examples and consumer snapshot updates. Use existing read grants/RLS where sufficient. If narrow helpers/indexes are needed, allocate the next actual migration after inspecting the live repository head, test empty upgrade/roundtrip and populated preservation, and record forward-only retained deployment guidance. No exact migration or release number is reserved here.

Alternative considered: deriving targets from the current first evidence page or client-side matching of all documents. Rejected: it misses unlinked included evidence, cannot establish confirmation eligibility and scales poorly.

### 5. Reuse correction commands for explicit link operations

Provide a scoped relationship section with current candidate/confirmed/rejected membership and paged discovery. Owners choose relation, stable invoice line when needed, target, action, eligible citations and rationale; review displays source identity and exact effect. Candidate/confirm have no required existing link ID; reject/remove bind the current link ID. Reject is candidate-only under current policy. One reviewed link operation per command keeps scope reviewable. Current header references and matching suggestions remain distinct from confirmed relationships.

Reuse the 037 `/corrections` command/receipt with `fields: []` and one link operation, expected version and immutable body/key. Fresh CSRF for every explicit send/retry. No-op versus material receipt behavior, batch-wide staleness and current-view refresh mirror field corrections. Drift invalidates fresh preparation; uncertain writes retain the exact original command and do not silently rebase. Link changes never grant original-content authority or trigger reruns/decisions.

### 6. Recover intent through validated foreground checks

Preserve private-route gating; do not render hidden cached identity, evidence or drafts while authority is uncertain. Introduce a bounded in-memory review recovery owner outside disposable private route subtrees. Store only the active review's selected resource/page/disclosures/scroll/focus token and necessary draft/uncertain command state, keyed by verified session identity/expiry, organization and role. No DOM nodes, loaded evidence collections, File objects, raw envelopes or CSRF secrets enter snapshots, persisted Redux/devtools, local/session storage, URLs or logs. Maximum one current review snapshot per authority scope, capped at 256 KiB and never beyond the server deadline. Existing separately scoped analysis recovery remains intact.

At foreground revalidation, capture intent, cancel outstanding scoped reads/writes and make any dispatched-but-unconfirmed command explicitly uncertain. Unmount private content as today; retain only the bounded sealed snapshot in tab memory. Initial checks, protected-route changes, account pages and organization switching still require current validation. After a successful unchanged session/selected role/org check, restore a newly mounted page via authorized fresh reads, then reading position/focus when its target exists. A changed case version invalidates eligibility and requires renewed review for an unsubmitted draft; an uncertain command retains original bytes/key for exact retry. Nothing sends automatically. On service error show only the existing public retry/error UI; expiry still purges the snapshot. Clear on logout/sign-out initiation, pagehide, account/session replacement, role/membership/organization change and authority loss.

Separate the request generation used to fence async work from the stable verified authority identity used to scope intent. Do not simply remove generation keys or skip `/auth/me`; those approaches can retain stale authority. Reuse safe return validation and version checks. Regression-test account/logout/reset, file picker handling, progress recovery, initial and route checks across the shared session layer.

### 7. Repair focus by reading intent, not unconditional stealing

Extend the pagination focus contract so a pending replacement remembers both the originating action and any later reading target inside content that is about to be replaced. If that later target survives, keep it. If it is removed, recover to the new section or safe warning; if the reader moved outside the replaced region, do not override that move. Give failed source/check/history pages an explicit error target. Test Shift+Tab into the replaced content, surviving control moves, consecutive pagination, late errors and context disposal at desktop/390px. Keep successful focus behavior already accepted in prior slices.

### 8. Reconcile records with evidence and keep 077 visible

Create a functional acceptance matrix in 058 evidence mapping backlog clauses to current code/commands, exact-source checks, independent review and remaining limitations. Earlier notes establish PR #14/#15 merges and later review closures while some old OpenSpec boxes remain unchecked. Verify the recorded merge/head evidence through read-only local git history and existing review notes before closing those record items; missing local evidence remains explicitly unresolved. A recorded merge is not permission to perform a new one. Add links to prior source-specific evidence rather than claiming it covers the new source.

Independently run the remaining rerun browser gate on current disposable deterministic services, including correction → stale peers → readiness → one-case enqueue → worker acceptance, uncertain replay and reload recovery. Existing decision evidence is useful but does not itself close that independently tracked gate. Then exercise complete functional review integration with new historical/link/field flows and all current owner/read-only boundaries. No code task is fulfilled merely by checking historical boxes.

077 owns full visual mock comparison and composition; follow its G10–G14 integration contract when placing new controls, without claiming this change closes those gaps. Functional readiness can be reviewed before 077, but full 058 status must disclose its outstanding visual acceptance and any genuine product review. Native OS/screen-reader limitations are reported honestly; there is no invented mandatory user-only approval for automated or real-service checks.

## Risks / Trade-offs

- Snapshot recovery crosses authentication/UI lifetime boundaries → sealed bounded tab memory, unchanged-authority checks, explicit fresh reads, expiry/disposal and shared-session regressions are mandatory.
- Link discovery could drift from write policy or expose unsafe evidence → shared server checks, transaction authority, mutation revalidation and scoped nondisclosure tests.
- Historical exact JSON can exceed safe memory or include incomplete fragments → validate binding/offsets, explicit bounded continuation, complete-only structured rendering and honest limit feedback.
- Prior review checkboxes may not match history → reconcile only attributable evidence; do not infer a merge, fresh review, native accessibility check or full story completion.
- Backend 040/041 remain In Review → verify concrete current interfaces and additive rollout without changing prerequisite statuses or deploying retained databases automatically.

## Migration Plan

Ship the reviewed additive target/citation read contract and any necessary explicit forward schema/grant update before its browser controls. Reuse app_0029-or-later for history; inspect actual head rather than assuming it is the latest. Ordinary service startup must not migrate. Missing capabilities show explicit safe unavailability while existing current inspection remains usable. Roll back new browser entry points first; preserve existing command receipts, revisions and run history, and use forward repair for retained data. No retained deployment, paid providers, merge, commit, sync or archive is part of proposal creation.

## Open Questions

No blocking product decision remains within the existing published field/link/history contracts. Exact component names, evidence screenshot names and the next available additive contract/migration identifiers are implementation allocations, not new product scope. Any newly discovered security/contract conflict must be surfaced before affected implementation; missing functionality must not be silently reassigned to 077.
