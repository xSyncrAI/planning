# Design

## Context

See [proposal](proposal.md) for motivation. Existing `backend/src/intake.py` reserves and admits under a batch lock, but does not gate new operations on batch state. `intake_cleanup.py` already expires abandoned operations, removes expired non-admitted attempts and persists safe cleanup results. Validation and normalization use durable claims; `evidence_validation.validated_reader` already accepts validated/finalized states. Application migrations live in `backend/migrations/versions/`; current head is `app_0011`. Current business WRITE authority permits owner and reviewer; preserve this existing rule.

The New batch and Batches/Evidence Library mock flows establish the eventual browser experience, while their immediate fixed outcomes are explicitly simulated. 054 owns UI integration. This story introduces no frontend controls or fabricated cases.

## Goals / Non-Goals

**Goals:** One database publication boundary, explicit failed-document disposition, replay-safe receipts, safe retained history and testable recovery under concurrency.

**Non-Goals:** Case materialization, relationship confirmation, business validation, AI extraction, analysis dispatch, new client authority, evidence deletion, reopening finalized batches or automatic cleanup scheduling.

## Decisions

### 1. Finalization is an explicit owner-session mutation

Add POST `/api/v1/organizations/{organization_id}/batches/{batch_id}/finalize` through the existing business router and WRITE authorization. Require trusted Origin, session CSRF and `Idempotency-Key` with existing 1–256 character bounds. Body contains `included_document_ids` and `excluded_document_ids`; reject duplicate, overlapping or malformed UUIDs. Bound JSON to 32 KiB and ten seconds using the existing bounded JSON pattern; reject oversized requests with 413. This bounds request cost without inventing a batch file quota. Return 201 on commit and 200 on equal replay, with receipt UUID, batch UUID, state at finalization, canonical document sets and commit timestamp. Safe GET inspection also exposes the actor and receipt.

Use existing 401/403/404/503 semantics; malformed shape is 422, changed retry is 409 `idempotency_conflict`, closed batch is 409 `batch_closed`, and unmet disposition/validation/live transfer is 409 `batch_not_ready`. Responses are correlated and no-store. Avoid overloading upload keys: finalization has its own namespace.

Alternative: automatic promotion after scanning. Rejected because mixed failures require an explicit writer choice and a stable end-of-intake boundary.

### 2. Ready is an intake boundary

Require a nonempty included set. Included plus excluded must exactly partition all currently admitted batch documents. Only terminal security-failed documents may be excluded; valid documents cannot be silently dropped, and pending/quarantined work must settle first. Expired initial transfers are terminalized using existing recovery before readiness checks; a live initial transfer blocks finalization. Failed non-admitted attempts remain visible but do not prevent finalization of valid admitted evidence.

Every included file requires current successful validation for its current hash, byte count and policy. Normalization may be pending, failed, deferred or succeeded independently: validated PDF/TXT originals can enter ready intake without asserting extracted fields or usable typed records. Downstream analysis must enforce its own inputs and readiness. No cases are created by this operation. Case APIs and extraction remain separate stories.

Alternative: require universal normalization success. Rejected because PDF extraction belongs later and security validity is independent of business interpretability.

### 3. Persist an immutable receipt and complete disposition

Add an application migration after `app_0011`, with immutable tenant-scoped `batch_finalizations` and `batch_finalization_documents` records (one receipt per batch, one disposition per document). Store canonicalization version, scoped key, SHA-256 fingerprint of sorted UUID sets, actor, commit/correlation identifiers and original receipt fields. Enforce tenant/batch/document linkage, unique retry identity and complete transaction publication. Preserve forced RLS and capability separation; runtime cannot edit committed receipts or dispositions. Add only the minimal grants or fenced gate helpers needed for this transition, not general receipt/document mutation privileges.

Keep every admitted document's original batch/occurrence/order, including exclusions. Ready membership is the receipt's included set, never a query for every document in a ready batch. Excluded files remain `failed`; only included documents become `finalized` with `finalized_at`. Preserve original byte storage keys without moving files. Retain source, normalization and provenance identities.

Alternative: remove excluded files from the batch. Rejected because it loses original admission lineage and obscures partial failures.

### 4. Serialize membership and reauthorize publication

Under current business authority, lock batch first, then affected documents and validation/admission guard rows in stable UUID order consistent with existing consumer publication and administrative fence locks. Replay lookup follows authorization and precedes closed-state checks. A same-key equal-payload committed receipt returns its original historical result; no new safety promotion occurs on replay. A changed payload conflicts. Fresh finalization requires `staging`, current enabled/fence authority and matching attestations held stable through commit.

In one short transaction: recover expired initial attempts; reject live initial transfers; verify the exact inventory partition; lock/recheck validation and authority; insert receipt/dispositions; promote included documents; mark batch ready; append safe finalization audit and lineage. Exceptions roll back the whole publication. Recovery that must survive a rejected finalization uses a separate authorized transaction, so expiry is not accidentally lost with a readiness conflict. No filesystem or network I/O occurs within finalization.

Update both upload reservation and admission gates under the batch lock. New identities require staging. An initial reservation made first blocks finalization until admitted, failed or expired; admission rechecks batch state. Existing admitted-operation replay remains allowed on closed batches, keeps the same original fingerprint/order semantics and never changes membership. Replay-only temporary attempts do not block finalization and remain eligible for existing explicit cleanup.

Test attestation/fence races against actual consumer/admin locking, not only mocked state checks. Finalized-state compatibility must cover pending normalization discovery/publication as well as content/provenance reads.

### 5. Reuse explicit cleanup and safe lineage

Keep `src.intake_cleanup` as the authorized operator workflow. Do not delete admitted exclusions or unknown/unattributable files and do not delete at startup. Verify recovery of partial writes, expiry, failed cleanup and crash-after-remove; preserve filesystem root ownership and live-writer exclusion. Extend only gaps exposed by acceptance checks.

Add finalization lineage using 026's transactional writers and event allowlists: receipt, actor, batch, safe counts/version and correlation, without raw keys, filenames, evidence text or secret material. Inspection returns disposition from durable membership and independent per-document validation/normalization state. Future 054 controls must present failed-file exclusions explicitly before requesting finalization.

## Risks / Trade-offs

- Ready batches can contain retained rejected inventory -> consumers select only included receipt members; regression checks enforce this distinction.
- Existing consumers may filter only `validated` -> test and adapt discovery/publication to accept eligible finalized documents without relaxing attestation checks.
- Live transfers and administrative fences can race promotion -> shared batch/guard locking and real PostgreSQL concurrency tests.
- Finalization does not inspect disk -> original bytes remain protected by current verified readers; receipt proves historical database acceptance, never current byte availability.
- Large inventories may exceed bounded request JSON -> return 413 without mutation; pagination/chunked finalization is deferred and no partial receipt is introduced.
- Dependencies remain In Review -> inspect recorded evidence and resolve regressions before claiming 027 accepted; do not change their statuses through this plan.

## Migration Plan

Pause API/consumers, explicitly apply the additive application revision, verify tenant policies and populated upgrade in disposable PostgreSQL, then deploy compatible API/consumers. Startup never migrates. Existing staging batches receive no fabricated receipts; finalization requires real current attestations. Legacy ready batches without a receipt remain inspectable, but new finalization returns `batch_closed`; never invent legacy membership. Update HTTP contract candidate/snapshots and migration notes under the existing version policy while preserving prior candidates.

For rollback, stop writers and prefer a forward corrective migration retaining evidence, receipts, audit and provenance. Restrict downgrade testing to disposable databases; refuse populated receipt destruction rather than silently erasing committed history. Document the operator cleanup command and its retention boundary.

## Open Questions

None blocking the plan. Browser wording and layout for exclusion confirmation belong to 054 and must follow the existing mock experience with real state feedback.
