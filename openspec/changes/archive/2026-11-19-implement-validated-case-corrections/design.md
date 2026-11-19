# Design

## Context

See [proposal](proposal.md) for motivation and scope. `backend/src/apis/cases.py` and `case_inspection.py` supply repeatable-read, version-bound inspection; `database/verify_cases.py` supplies disposable persisted cases. Initial case creation remains 038. Baseline SQL makes case revisions, line revisions, evidence links and case events immutable. Existing evidence links have no revision membership, so merely appending replacements would leave old confirmations apparently active. `Permission.WRITE` admits owners and reviewers; 037 needs an additional owner-only boundary. Existing normalization/parser domains and evidence-content/provenance services supply validation and authority rules.

The user accepted the exploration recommendations: header plus existing-line edits, exact validation, explicit supported evidence relationships, atomic publication, retries, no-op suppression, rejected-case denial and no shared-reference editing. Mock Harbor Packaging demonstrates PO correction/history but combines later rerun and clearance effects; this API stops after correction publication.

## Goals / Non-Goals

**Goals:** A reproducible effective invoice/link snapshot per revision; narrow owner authority; bounded inspection; real PostgreSQL evidence for transaction, concurrency and tenant boundaries.

**Non-Goals:** See proposal exclusions. No cross-service SQL or model call; no new case producer or broad application-role grants. Material corrections advance a mutable batch context generation and conservatively invalidate every non-rejected batch case; later producers/importers must fence results against corrected input and context generation. No snapshot computation, request or dispatch is created here.

## Decisions

### 1. One bounded correction command

Add `POST /api/v1/organizations/{organization_id}/cases/{case_id}/corrections`. Body carries `expected_case_version`, `idempotency_key`, required rationale, ordered field replacements and link operations. Limits: 128 KiB request, 100 combined operations, 32 citations per operation, rationale 1–4096 characters; replacement strings use published field-domain limits. Reject duplicate targets, unknown keys and duplicate JSON object members. Response is a bounded receipt with command ID, changed flag, input revision, case version and inspection URLs. Use 200 for material and unchanged receipts; replay returns the original receipt, not a fresh case projection.

Header allowlist: invoice_number, supplier_id, supplier_name, remit_to_address, po_number, invoice_date, currency, tax, shipping, discount, invoice_total. Line allowlist: line_number, po_line_number, item_code, quantity, unit, unit_price, line_amount, addressed by stable line UUID. Do not expose IDs, classifications, outcomes, pack, revisions or actor as editable fields. Null is an explicit missing replacement for nullable fields; omitted fields are unchanged. Required domain and unknown classifications are recomputed for edited targets without erasing unrelated structural findings. Validate decimal strings before database casts; preserve quantity/price/money scale and range rules and meaningful trailing-zero semantics. Do not require an arithmetically balanced invoice to save valid individual values; discrepancies belong to analysis.

Field operations require at least one existing authorized citation as evidence basis. Store submitted replacement raw text alongside the typed effective value. A citation demonstrates the owner's basis, not that the original document literally contains the replacement. Rationale explains interpretation. Compare effective typed values, missingness and classification plus effective relationship state for no-op detection; alternate numeric formatting alone is unchanged. Reject empty commands. New edits to rejected cases return 409 `case_not_editable`; an authorized exact replay returns its original receipt even if later rejection occurred.

Alternative: separate header, line and link endpoints would create intermediate revisions and complicate atomic combined repair. A generic JSON patch would allow structural/schema leakage.

### 2. Explicit link operations and immutable membership

Link operations add a candidate, confirm an explicitly identified target, reject a candidate, or remove an effective relationship. Address by relation kind, case/line scope and typed target UUID; removal/rejection identifies the current link. Supplier/PO are header relations, PO-line is line-scoped, receipts may have multiple line associations, and supporting emails may be multiple. Confirmation of a singleton relation replaces that scope's prior effective confirmation atomically; candidates remain visible. Enforce one effective confirmed supplier/PO per case and PO-line per line. Repeating an identical effective relationship is unchanged.

Require same organization and originating batch, included finalized ready membership, supported typed target, current validation/normalization authority and valid citation ownership. Confirmation checks supplier/PO ownership and PO-line/item consistency using the final proposed set, so combined coherent edits work. Source identifiers remain separate from UUID identity. Conflicting duplicate versions, contradictory keys and unresolved evidence cannot be forced into validity by an assertion; preserve candidates and reject invalid confirmation. No automatic matching is performed. Content retrieval continues to independently enforce current integrity/access under 025; holding a link never grants bytes.

Add immutable `case_revision_evidence_links` membership with composite organization/case/revision/link references. Carry forward unchanged membership and append new link rows for state changes. Never update old link state. Original source links synthesized by existing reads remain distinct from typed relationship membership. Store full revision membership for bounded reproducibility; choose it over mutable active flags or timestamp inference, which cannot prove old analysis context.

### 3. Persist corrections and safe retry receipts

Add append-only command receipts scoped uniquely by organization/case/key, and operation records containing stable correction ID, target, before/after raw and effective values, base/result revisions, actor, authority reference, rationale, citations and recorded time. Use typed/composite foreign keys, forced RLS and narrow write functions following existing migration patterns. Persist authenticated actor/authority server-side. No-op receipts are technical retry records; they do not create correction operations, revisions or case events. Receipt retention follows case retention; no expiry that could cause duplicate publication.

Reuse field_provenance for revision-bound citations and correction method, with explicit links to operation records. Keep original extraction lineage separate. Provide bounded GET correction collection/detail and revision inspection under the existing case prefix; paginate operations and provenance rather than returning unlimited values. Update current detail/evidence queries to select revision membership; retained legacy links remain historical after first publication. Existing history gains a correction event with safe identifiers; raw before/after values and rationale use guarded fragments/details, not general audit metadata.

Future trusted 038 producers can map operation IDs, effective revision, actor, authority and timestamps into 046 correction/047 confirmation envelopes. Do not claim these local workflow contracts are already an application submission contract.

### 4. Transaction and freshness ordering

Use OwnerRouter write/CSRF enforcement, then explicitly require `principal.role == owner`. Inside the same transaction reauthorize current membership/session, lock the batch, then all its cases in stable UUID order, check for an existing scoped retry receipt and compare a server-computed canonical command fingerprint. Fingerprint includes expected version, rationale, ordered operations and citations; reject same-key changed command with 409 idempotency_conflict. Replays precede version comparison. New commands check expected version and rejection, validate final effective values/links and authority, then compare for no-op. Serialize concurrent identical keys with the batch/case locks and uniqueness constraint.

For material changes copy the header and every stable line into the new immutable revision, append operations/provenance/effective membership and one attributable case event, insert receipt, and CAS-update the case input revision/version once. Update searchable confirmed supplier projection consistently. Retain accepted_result_id and last_accepted_outcome; increment batch context generation once and set accepted_is_stale on every non-rejected batch case with an accepted result. Increment peer concurrency versions once without changing peer input revisions; append safe context-invalidated events. The edited case increments its version only once. Rejected peers are unchanged. Never-analyzed cases remain pending; processing still describes the actual existing attempt and no new run is fabricated. An old active request cannot establish current analysis against changed inputs; 039 must check revisions before import. No network calls inside the transaction. Lock/recheck security authority following existing evidence service fencing conventions before publication.

Every failure rolls back. New-key stale/no-op commands still conflict rather than suppressing concurrency checks. Preserve rejected state and all prior decisions; edits do not resolve issues. Changes affecting matching must invalidate incompatible effective confirmations in the same revision by reverting them to candidates, retaining the old confirmed records; explicitly requested contradictory confirmations fail. This avoids silently carrying an old PO-line relationship after a PO edit.

Alternative: clearing accepted result would lose historical inspection; changing processing to queued would claim an unsubmitted run. Both are avoided.

### 5. Additive contracts and verification

Publish a new additive contract candidate using the existing contract tooling, preserving released snapshots. Add closed request models, bounded response/error schemas and executable examples for header/line/link success, stale version, changed retry, no-op, invalid decimal, ambiguity, rejected case and denied authority. Codes include validation_error, version_conflict, idempotency_conflict, case_not_editable and dependency_unavailable, alongside existing access errors. Details contain safe field paths/codes only. Review current frontend contract consumers for compatibility; no correction UI is added.

Use disposable real PostgreSQL HTTP fixtures based on 036, including accepted and never-analyzed cases. Check owner/reviewer/viewer/client/foreign/revoked authority, CSRF, authorization races, invalid/unsafe targets, exact decimals, revision carry-forward, implicit demotion of incompatible links, paginated history, old/current relationships, duplicate retries, concurrent writers and injected rollback. Fingerprint unrelated/raw/reference rows to prove preservation. Verify old immutable snapshots remain unchanged and attempted rewrites fail. The mock correction/history flow is the experience reference; browser correction acceptance remains 058. No OpenAI key or held-out labels are needed.

## Risks / Trade-offs

- Full line/link copies increase storage -> bounded commands, paginated reads and workload verification; preserve correctness before optimizing.
- Legacy links lack revision membership -> explicit one-time baseline backfill, verified against populated cases; never infer an active set differently on every read.
- Existing shared write authorization is broader -> enforce owner-only in both application and database capability; test direct restricted-role denial.
- Downstream import/context work is absent -> document revision fencing and 038/039 handoff, persist shared invalidation without inventing reruns or outcomes.
- Prerequisites remain In Review -> preserve their review obligations; proposal readiness is not acceptance of 025/036.

## Migration Plan

Implement a forward application migration adding correction tables, immutable membership, indexes, RLS and narrowly authorized functions. Backfill legacy revisions with an explicitly recorded snapshot of existing links under controlled migration authority; where historical effective membership is not provable, mark it unknown rather than fabricate a historical confirmation. Seed current membership from existing current case links and preserve all originals. Empty and populated migration tests must prove correct membership and old request/result immutability. New producers must write membership explicitly; no GET backfill.

Deploy schema before the correction API and updated reads; required capability absence fails safely. Run migration lifecycle, scoped database verification and contract/service checks in disposable targets before developer rollout. Ordinary rollback disables new routes and uses a forward corrective migration; do not drop populated correction history. Exercise downgrade/re-upgrade only in harness-owned disposable databases.

## Open Questions

No blocking product questions remain. The additive contract candidate number is allocated from the current registry during implementation; it does not change the agreed behavior.

## Approved shared-context correction

The user approved conservative batch-wide invalidation after review of the maintained data model. Add `batches.context_generation` (positive bigint, initially 1); immutable snapshots remain unchanged. Receipts expose the resulting generation. No-op/replay/failed commands do not advance it. Corrected input and context generation fence future submissions/imports. Test peer stale marking, rejected-peer preservation, one version increment per affected case, batch-first lock ordering and whole-batch rollback.
