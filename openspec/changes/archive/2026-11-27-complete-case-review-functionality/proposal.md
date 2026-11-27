# Proposal

## Why

[xSyncrAI-058](../../../../tasks/xSyncrAI-058.md) has delivered inspection, a limited field editor, explicit reruns and scoped decisions, but still lacks the remaining functional connections needed for a complete review lifecycle. Existing backend revision/run and link-correction contracts can support most of the work; safe link discovery and remaining UX/verification gaps need explicit implementation.

## What Changes

- Add bounded revision/run discovery, pinned historical inputs/findings/citations/participants, exact-value inspection and recorded-versus-current decision applicability using 041 APIs.
- Extend the deliberately limited correction UI to the existing published invoice header/line allowlists, retaining field-specific original-source citations, missing-value semantics and stable line identity.
- Add basic evidence-relationship inspection and owner candidate/confirm/reject/remove flows over 037, with a bounded owner-only target/citation discovery read API for finalized same-batch evidence.
- Preserve reading intent and version-bound in-memory drafts across successful same-authority foreground revalidation while withholding private content and all protected interaction until checks succeed. Retain expiry/revocation, organization/session fencing and fresh-read/mutation guards.
- Close the documented replaced-content/error-pagination focus gaps and independently verify the explicit rerun flow.
- Reconcile stale review/merge checkboxes against recorded evidence and produce a complete functional acceptance matrix for 058. Missing evidence remains open; no merge, archive or Done claim is inferred.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `exception-queue-workspace`: browser historical inspection, complete published correction fields, explicit link commands and robust reading/draft/focus lifecycle.
- `case-corrections`: bounded authorized link-target/citation discovery, preserving existing mutation policy.
- `workspace-navigation`: recover same-authority review intent after foreground validation without weakening private-route gating.

## Impact

Frontend case readers/editors, history views, session/runtime boundary and focus helpers; additive application read contracts and relevant deployment/consumer checks. Reuse existing historical and correction publication semantics, with no new business policy, provider calls, batch amendment or source-access authority. A new migration is not assumed; allocate an explicit forward migration only if the reviewed discovery query requires narrow role helpers/indexes, preserving retained history.

The [mock](../../../../mocks/index.html), [walkthrough](../../../../mocks/README.md), [correction guide](../../../../backend/CORRECTIONS.md) and [history guide](../../../../backend/CASES.md#revision-and-run-history-041) constrain behavior. [077](../../../../tasks/xSyncrAI-077.md) owns the full shell/queue/case visual-parity correction and independent mock comparison. Functional delivery here does not establish that parity or automatically complete full 058. Preserve completed active/archived slices and the current uncommitted decision implementation.
