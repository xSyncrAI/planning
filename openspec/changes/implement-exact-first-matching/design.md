# Design

## Context

See [proposal](proposal.md) for motivation and [spec delta](specs/bounded-business-analysis/spec.md) for behavior. The 044 `Context` carries one supplier UUID and PO-line UUID, while `Link` is always stub/unconfirmed; it cannot represent real candidate collections. The 046 `ExtractionResult` carries effective fields, correction origins and supporting records, but its structural validation alone does not prove evidence integrity. `ExtractionRequest` and `extraction_evidence.resolve` provide the original bytes and normalization checks. The maintained fixture contract owns exact key semantics and conservative candidate scopes.

Design is needed because identity authority, evidence replay and downstream completeness cross several workflow modules. Dependencies 017/043/046 are Done; 024 remains In Review. No user-facing experience reference applies to this standalone engine story.

## Goals / Non-Goals

**Goals:** produce an independently validated matching boundary reusable by later graph composition; make confirmed identities, suggestions and uncertainty separately consumable by 048; preserve source and application identities without conflating them.

**Non-Goals:** replace the 044 sample contract, execute 048 price/quantity/duplicate rules, create reviewer actions, publish HTTP schemas, prove current application authorization or integrate production clearance. No live matching provider or model choice is required.

## Decisions

### 1. Separate local versioned boundary and runner

Add `src/contracts/matching.py`, matching workflow modules and `src/matching_worker.py`, following existing closed/frozen Pydantic and sequential LangGraph patterns. Use a `matching-v1` request/result rather than widening `business-skeleton-v1`; changing the skeleton would break its explicit stub guarantees and still require a richer extraction bridge. Reuse shared validation and budget utilities without depending on backend Python imports.

Input contains the original 046 request, its completed extraction result, a context-completeness declaration, application UUID bindings for reference source records, and optional supplied reviewer confirmations. All identities correlate to the original request's organization/case/revisions/snapshot. Bindings map each cited source record to its application record UUID, never derive UUIDs from business IDs or use filenames as identity. The declaration identifies complete reference kinds and relevant batch scope; it is a trusted local-producer assertion, not proof of production completeness. An incomplete declaration is supported conservatively.

Outputs retain request identity, version, per-invoice and per-technical-line links, source/target IDs, business keys, exact/reviewer method, evidence/correction/confirmation basis, candidate sets and completeness reason, uncertainty scope, receipt associations, reference conflicts, blockers, warnings and attempt metadata. Suggestions occupy a separate unconfirmed section. Keep stable ordering by relation, source identity and target key; never depend on input row order. Result eligibility is always false. Output is a matching observation, not a persisted business outcome or a 048 check result.

### 2. Verify extraction rather than trust serialized typed fields

Resolve original evidence and revalidate normalized records/hashes using 046 infrastructure. Reconstruct the recorded extraction proposal from `ValidatedField.original`, then replay existing citation, value, structure and correction validation. For PDF, reparse under the existing Linux isolation and verify recorded proposals with `verify_proposal`; do not call an extraction model. For CSV, reconstruct `normalized_proposal` and compare effective fields. Compare the full effective fields, blockers, limitations and supporting records with the supplied result; verify correction and document membership. Do not infer authenticity from a method string or copy arbitrary typed values. Original provider telemetry is retained as historical metadata, not replayed as matching attempts. Unsupported extraction results retain limitations and produce unresolved matching where no usable identities exist.

Alternative: accepting schema-valid extraction JSON alone would permit modified values and foreign supporting records. Re-running live extraction would introduce expense and nondeterminism, so replay recorded evidence validation instead. This bridge is reusable by later graph composition but does not refactor existing extraction behavior.

### 3. Normalize logical references with explicit conflicts

Index suppliers by `supplier_id`, PO lines by `(po_number, po_line_number)` and receipts by `(receipt_id, receipt_line_id)` within the snapshot. Compare fixture semantic fields, preserving all source references. Identical repeated values collapse to one logical record; contradictory values produce unusable conflict groups. Validate repeated PO headers and supplier existence before PO use; retain malformed rows and affected scope rather than dropping them. Receipt supplier, PO-line, item and unit must agree with the usable target. An orphan or malformed target with no bounded scope marks reference completeness unknown across the relevant batch rather than disappearing.

Alternative: first-row wins or UUID-only indexing would hide conflicts and double-count repeated receipts. Matching emits usable associations and completeness findings, never receipt sums, reservations or allocations. Unsupported quantities remain findings for 048; they cannot be represented as zero.

### 4. Resolve in dependency order with an explicit identity basis

Process supplier, PO, then each technical invoice line. Preserve CSV record identities and PDF technical line paths, even when printed line numbers repeat. Use effective valid fields only. Resolve one usable exact supplier; validate the PO supplier; validate an explicit PO-line number and item agreement. With no explicit line number, allow unique exact item resolution only within a confirmed PO and with verified item evidence. A PDF item becomes verified through an exact line-number/item link, not merely through model confidence or a unique fuzzy candidate. Valid corrected identifiers can support exact reference validation with correction lineage; a corrected item alone does not acquire fixture-canonical CSV status. Unit mismatch does not erase an established identity link.

Never silently repair a present invalid or mismatched reference by choosing another target. Supplied reviewer confirmations can select a usable target only with current scope, actor, authority reference, timestamp and evidence basis; conflicting confirmations are invalid input. A confirmation cannot erase reference-key conflicts or item/PO relationship contradictions. Supplier address corroboration follows fixture §14.6, with the reviewer assertion remaining explicit. These supplied records do not establish current production authorization or implement 037's persistence.

### 5. Preserve authoritative candidate sets independently of suggestions

Implement fixture §12.5 as a deterministic table. A confirmed PO-line yields its singleton; confirmed PO plus verified item yields its matching lines; confirmed supplier plus verified item with PO unknown yields that supplier's matching lines; otherwise a confirmed supplier yields all its lines. An unconfirmed supplier has unknown candidates and batch scope. Where confirmed PO exists but item is unverified, retain the conservative supplier scope in the fixture table rather than invent a narrower row. Incomplete or conflicted coverage cannot claim a trustworthy set, even if visible candidates are listed.

Represent `candidate_ids`, `complete`, `basis`, and `uncertainty_scope` explicitly; unknown and trustworthy-empty are distinct. Include all conflicted/potential target scopes in uncertainty. Never turn missing evidence into absent demand. Leave demand arithmetic, proven-failure precedence and shared check aggregation to 048.

### 6. Optional suggestions reuse existing operation budgets

Default runner has no suggestion adapter and dispatches zero calls. An explicitly injected scripted adapter receives only unresolved relations, bounded candidate IDs and necessary source/master evidence. Its closed response can select supplied candidates and cite supplied evidence, but cannot contain confirmation, candidate-completeness or business-write fields. Invalid output is discarded with a warning, without a repair loop. No suggestion overrides an exact/reviewer link or changes authoritative sets.

Use one `Budget` owner for the matching execution: at most one logical match operation, two attempts with transient-only retry, 30 seconds per attempt and a 180-second total deadline including evidence replay and final validation. The inherited six-total-attempt ceiling remains enforced, though this slice can dispatch at most two. Deadline exhaustion is a processing failure; optional adapter failure with time remaining is a completed review result. Later composition must share the enclosing execution budget rather than grant another independent allowance. No live adapter, API key loading or paid evaluation is added here.

### 7. Finite transport and execution limits

Proposed local defaults: 32 MiB bounded stdin; retain 046's 16-document, per-document and 1,000-record limits; at most 1,000 total reference records, 1,000 bindings and 1,000 confirmations; at most 1,000 candidate targets per line and 5,000 candidate edges per request. Validate before matching/provider dispatch, reject overflow explicitly and never truncate. Use indexed deterministic joins; final output validates membership, correlations, evidence, confirmation basis and recomputed deterministic candidate/link decisions. PDF evidence replay retains Linux-only parsing and cancellation/reaping limits from 046. No new parser dependencies are planned.

## Risks / Trade-offs

- Local completeness/authority assertions are not application authorization -> retain false production eligibility and document the trust boundary; production assembly/import remains 038/039.
- Evidence replay costs extra parsing and requires Linux for PDF -> exact CSV walkthrough stays host-compatible; document Docker invocation and reuse existing isolated PDF parser.
- Conservative candidate scopes can block more checks -> preserve fixture semantics and expose reasons so 048 can distinguish unknown from trustworthy empty.
- Malformed references may lack a known affected PO -> expand uncertainty rather than silently omit records.
- Optional interface has no live model evidence -> report offline adapter verification only; a real provider is a future scoped decision.

## Migration Plan

Add local contracts, modules, examples and command without changing released HTTP consumers or database schema. Run existing commands and workflow/contract checks alongside new tests. Update workflow README and maintained bounded design to distinguish executable matching from the 044 stub and remaining 048–050 work. Rollback consists of removing the additive invocation and modules; no persisted state migration is involved. Task/backlog status changes occur only during the appropriate implementation/review workflow.

## Open Questions

None blocking this plan. Live provider selection is explicitly deferred outside this change; local bounds above are documented implementation defaults.
