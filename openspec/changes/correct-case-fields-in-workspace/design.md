## Context and boundary

Base main 358f9d5 includes PR #15. Owner corrections are implemented by 037 (backend/CORRECTIONS.md); 040/041 remain To Do. Features 3/10/13/14 justify correction plus history, while later rerun/decision controls remain separate. The Harbor Packaging correction flow in mocks/README.md informs the interaction. Its simulated automatic Save & rerun is not implemented by this slice: the UI says so explicitly instead of claiming reevaluation or clearance.

## Smallest useful interaction

Only owners see Correct invoice fields. No write or evidence read runs merely on mount. Opening loads bounded current line/citation pages and optional filenames. The form edits one of six supported fields, cites one direct non-derived source reference, and requires a nonblank rationale. Header/line identity and original exact values come from the current case snapshot; no floating-point conversion or calculated replacement is used. Clear value sends explicit null. Review displays the raw replacement and explains server validation/normalization; it does not claim that text is already a validated stored value.

Source selection shows filename (document-ID fallback), field/location, and optional guarded quoted value. Derived references cannot justify a correction. Source and line pages have previous/next navigation and remain context-bound. Backend independently authorizes cited evidence, field/line membership, formats and allowed values.

## Writes and recovery

Use the existing same-origin CSRF endpoint immediately before an explicit POST. Commands have an expected case version, a random idempotency key, one field operation with one selected citation, a rationale and no link operations. The first send checks the full read context; expected-version comparison on the server owns final concurrency. Never retry automatically. While a command is in flight or its outcome is uncertain, lock its body/key and offer only explicit retry of identical bytes or case refresh. An identical retry must bypass the original preflight context check because its earlier request may already have committed; server idempotency is evaluated before expected version. New security proof is still required on every attempt. Do not store drafts/credentials in browser persistence.

401 ends only the still-mounted scope. Access/context failures clear the form and request a fresh case. Abort/late responses never mutate a different scope. An aborted or lost response does not prove rollback; on remount inspect current case/history, and never silently resubmit. An accepted receipt is validated against exact case/command URL shapes, expected revisions and changed/no-op semantics. Unknown or malformed responses are uncertain, not success. Saving preserves a visible receipt and requires explicit Refresh case before another correction. Parent refresh resets analysis/evidence/history to current state. A changed correction may invalidate every non-rejected case in the batch; no automatic arithmetic, rerun, resolution or payment is implied.

## Verification

Offline tests must cover exact raw strings/null, header/stable line IDs, source binding, owner gating and route wiring, review/cancel/no dispatch, proof/CSRF/no-store, full-context conflicts, no-op and changed receipts, duplicate submits, all safe error classes, same-key retry after possible commit, scope disposal/late 401, and source/line paging/quotes. Run frontend check/build and contracts. Keep real PostgreSQL corrections/peer invalidation, native browser/keyboard, screen reader and production-browser layout as independent-review limits.
