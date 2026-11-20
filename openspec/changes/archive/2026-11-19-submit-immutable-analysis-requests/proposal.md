# Proposal

## Why

xSyncrAI-038 bridges finalized evidence and durable analysis: today intake creates no cases and case reads cannot populate the queue. An explicit owner command must publish cases and reproducible requests atomically so retries and concurrent corrections cannot lose or duplicate work.

## What Changes

- Add organization-scoped owner batch-start and case-rerun commands, with bounded inspection of durable receipts and request metadata.
- Publish initial cases, stable lines, immutable revisions and complete effective evidence membership from finalized included normalized invoice evidence.
- Freeze batch reference evidence, invoice registry/rejection state, candidate relationships, corrected inputs and versioned pack/rule configuration.
- Commit requests, active-case assignments, pending delivery records and attributable history together; preserve identical retry identities.
- Separate retries from deliberate reruns, preserving accepted current outcomes on unchanged inputs.
- Support only provably owner-uploaded batches in this slice; reject client-origin, mixed and unclassified provenance. Defer client-start eligibility to 033 and a later explicit integration update.
- Add the owner batch-page Start analysis control with real readiness, queued and failure feedback. Connected-demo inputs are supported invoice/reference CSVs; deferred PDFs remain blocked.
- Supply approved versioned configuration through server readiness metadata and explicit policy provisioning; the browser does not hardcode rule identities. Recover committed submissions after refresh or a lost response without creating another start.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `analysis-persistence`: Owner submission authority, initial case publication, atomic batch starts, request replay, frozen context and explicit reruns.

## Impact

Story: [xSyncrAI-038](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-038--submit-immutable-analysis-requests). Dependencies: 027, 036 and 008. 036 technical integration readiness was verified November 19 in its task record; final acceptance remains In Review and does not alone block implementation. 033 is not a prerequisite for this owner-only slice.

Expected implementation areas: backend owner routing/authorization and business persistence, additive application migrations, versioned HTTP contracts and pinned consumers, disposable database verification, and owning API documentation. Follow [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [case producer boundary](../../../../backend/CASES.md), [correction handoff](../../../../backend/CORRECTIONS.md) and [mock reference](../../../../mocks/README.md).

038 creates pending application deliveries only. Network dispatch, polling/import (039), integrated 046–049 execution, auto-clear policy (050), client-intake implementation and PDF extraction import remain separate. The owner Start analysis control is included here; result progress/import integrates through 039/050. The existing 045 durable skeleton envelope is not assumed compatible with the application snapshot. No implementation or completion of prerequisites is claimed by this proposal.
