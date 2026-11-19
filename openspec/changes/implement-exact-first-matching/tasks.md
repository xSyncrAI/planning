# Tasks

## 1. Closed matching contracts and evidence bridge

- [x] 1.1 Add versioned request/result, record binding, link, candidate, receipt association and confirmation contracts with design bounds; verify closed-field rejection, correlation, duplicate IDs, stale/foreign confirmations, label rejection and over-limit tests.
- [x] 1.2 Implement evidence-backed replay of 046 fields, citations, corrections and supporting records without model calls; verify CSV tampering, PDF citation/value tampering, changed hashes, correction provenance, unsupported layouts and mismatched extraction results in offline tests, including the existing isolated Linux PDF boundary.
- [x] 1.3 Document the local producer trust/completeness boundary and extraction replay requirements in the workflow README; verify examples describe supplied authority without claiming production authorization.

## 2. Logical references and deterministic links

- [x] 2.1 Implement scoped supplier/PO-line/receipt indexing, identical-row deduplication with all provenance, repeated-PO-header checks and relationship validation; verify duplicate rows, conflicting keys, orphan references, malformed keys and inconsistent receipts retain correct uncertainty scopes.
- [x] 2.2 Resolve supplier, PO and technical invoice-line links in dependency order; verify exact case sensitivity, no whitespace repair, unique structured-item resolution, absent/mismatched IDs, item disagreement, repeated printed line numbers and unit mismatch without identity loss.
- [x] 2.3 Consume current supplied reviewer confirmations with actor/authority/evidence lineage; verify valid corroborated supplier selection, stale/foreign/conflicting records, unusable targets and preservation of original source/correction provenance.
- [x] 2.4 Update the maintained bounded workflow design with the executable matching boundary and 048 handoff; verify it distinguishes the unchanged 044 stub from the new slice and leaves reconciliation/production clearance pending.

## 3. Conservative candidates and optional suggestions

- [x] 3.1 Implement the fixture §12.5 candidate table and explicit completeness/uncertainty metadata; verify confirmed singleton, confirmed PO plus verified item, supplier plus verified item, broad supplier scope, PDF-unverified/corrected item, unknown supplier, trustworthy-empty, incomplete snapshot and conflicted target cases.
- [x] 3.2 Add an optional scripted suggestion interface with closed evidence/candidate validation; verify high confidence cannot confirm, narrow candidates or override exact links, and invented references/targets or confirmation fields are discarded without repair.
- [x] 3.3 Use one execution budget through replay, matching, suggestions and final validation; verify zero default calls, transient-only retry, two-attempt limit, no repair loops, Retry-After fit, deadline expiry, sanitized warnings and no continued adapter work after cancellation.

## 4. Standalone matching walkthrough

- [x] 4.1 Compile the sequential matching runner and independently validate final link/candidate/provenance output; verify deterministic row-order invariance and rejection of injected confirmed links, changed targets, false completeness and correlation tampering.
- [x] 4.2 Add the bounded-stdin one-shot matching command and synthetic examples for exact matching, ambiguity, conflicting receipts and supplied reviewer confirmation; verify zero/nonzero exits, one valid JSON result, no completed stdout on failure, no secret/evidence leakage and no application writes.
- [x] 4.3 Document and execute credential-free CSV walkthroughs and the existing Linux/Docker PDF replay path; verify exact links and receipt associations, review blockers, candidate scopes and false production eligibility without API keys or services for CSV.

## 5. Integration verification and delivery tracking

- [x] 5.1 Run workflow `make check POETRY=.venv/bin/poetry`, root `backend/.venv/bin/python scripts/contracts.py check` and existing diagnostic/business/extraction examples; verify compatibility, no released HTTP contract changes and no credentialed calls.
- [x] 5.2 Run strict OpenSpec validation, backlog consistency, local Markdown link/anchor checks and diff whitespace checks; record actual results and limitations in the story task, align scoped task/index/backlog status and leave user acceptance pending.

## Workflow follow-up

- Review implementation against the story acceptance and retained dependency-review limitations before claiming acceptance.
- Sync and archive only when explicitly requested; proposal completion alone does not authorize implementation or archival.
