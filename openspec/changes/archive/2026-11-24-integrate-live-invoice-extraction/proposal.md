# Proposal

## Why

xSyncrAI-072 connects the standalone 046 PDF extractor to the persisted owner workflow. Today PDFs remain deferred, while Start analysis, dispatch and pipeline mapping require completed CSV/EML interpretations; enabling a provider flag cannot bridge those boundaries.

## What Changes

- Keep one owner action, **Start analysis**: automatically prepare supported PDF structure after security validation, finalize membership, then publish pending cases and run paid extraction durably after explicit start.
- Reuse 046's isolated P1/P2 parser, extraction/value/citation validation and OpenAI adapter. Support one invoice per PDF, one unrotated image-free page and at most five lines; uncertain/missing business fields remain blockers.
- Add stable document-occurrence/technical-line identities, immutable extraction records, versioned PDF transport, supervisor-owned credentials and persistent call/spend reservations.
- Reuse completed document extraction across target jobs and replay without additional model calls. Compute shared reconciliation against complete frozen batch membership.
- Guard extraction/result import against stale inputs, corrections and lease loss; expose actual extraction provenance and failure state in existing case inspection.
- Harden inherited OpenAI usage and provider-metadata handling before integrated execution.
- Preserve current bounded capacity, credential-free CSV/EML behavior, deterministic matching/reconciliation and application clearance authority. No OCR, scanned/general-layout PDFs, Anthropic, live matching expansion, full review workspace, animated carousel or increased large-batch capacity.

## Capabilities

### New Capabilities

None; extend existing cohesive capabilities.

### Modified Capabilities

- `structured-evidence-normalization`: supported PDF structural preparation, independently of paid semantic extraction.
- `analysis-persistence`: PDF readiness, atomic pending-case publication, frozen extraction configuration, idempotent shared extraction persistence and guarded import.
- `bounded-business-analysis`: versioned PDF execution, durable provider accounting, offline replay and conservative complete-context reconciliation.
- `case-inspection`: bounded pending/extracted/failure projections and exact PDF provenance in existing inspection.

## Impact

Story: [xSyncrAI-072](../../../../tasks/xSyncrAI-072.md); acceptance: [backlog](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-072--integrate-live-openai-invoice-field-extraction-into-the-owner-workflow).

Affected areas: backend normalization/readiness/publication, migrations and service roles, sync hydration/import and contracts; workflow extraction/provider, durable supervisor/worker, contracts and accounting; existing Batches/Evidence/Case UI and synthetic integration harnesses. Explicit additive migrations and new transport versions retain historical v1/v2/v3 bytes and standalone interfaces. Update owning architecture/service documentation during implementation. Offline verification comes first; actual model selection, current pricing and explicit total spend/request/retry authorization remain required before any paid smoke test.
