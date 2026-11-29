# Proposal

## Why

A user can upload and finalize the supplied 100-invoice CSV batch, but Start analysis rejects it while the page still says ready. The live matching transport is bounded to three registry cases, so increasing a single setting cannot support this workload consistently.

## What Changes

- Add an explicitly versioned CSV analysis path for one logical batch containing up to 100 invoices, 1,000 invoice lines, ten suppliers, 100 PO lines and 100 receipt lines in four supported CSV documents.
- Add versioned internal CSV extraction/matching/reconciliation stage contracts with shared reference evidence; keep legacy stage schemas and limits unchanged.
- Schedule bounded, resumable matching work and reconcile against one complete immutable batch context; preserve cross-invoice duplicate and shared-demand checks.
- Align readiness and submission capacity checks and display useful capacity or budget explanations before dispatch.
- Preserve configured request/spending ceilings, with truthful partial/failure progress and no automatic budget increase.
- Verify the generated 100-invoice dataset through the real application with controlled provider responses. The 1,000-invoice dataset remains an explicit over-capacity test.

## Capabilities

### New Capabilities

- `large-csv-batch-analysis`: bounded orchestration, complete-context reconciliation, capacity readiness and acceptance for larger CSV batches.

### Modified Capabilities

None. Existing bounded transport versions and PDF limits retain their contracts; the new execution path requires its own version and capability advertisement. It reuses existing authorization, deterministic rules and application-owned outcome policy.

## Impact

Application admission/readiness, database snapshot and job lifecycle, workflow and supervisor contracts, provider accounting/cache, progress/import validation, intake UI messages and demo configuration. No new dependency is assumed. No paid requests, automatic credential changes or spending increases are authorized by this proposal. This is a separate functional change from xSyncrAI-064's evaluator and the parallel 069 acceptance work; no new backlog ID is invented.
