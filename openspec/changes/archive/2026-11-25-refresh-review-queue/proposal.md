# Proposal

## Why

xSyncrAI-075 brings the delivered queue into line with the refreshed mock: summary cards become useful filters, invoices open naturally from their rows, and review states remain easy to distinguish. Today the queue has single-status filtering, an Open column and unavailable metric placeholders despite an existing authoritative summary API.

## What Changes

- Add API-backed All, Auto-cleared and combined Review-required card filters; Review required and Amount under review select and highlight the same cohort, including awaiting information.
- Add a compatible server-side review cohort filter and exact matching count, retaining bounded pagination and existing single-status URLs.
- Replace repeated status controls with keyboard-accessible cards, explicit effective-filter headings and predictable reset behavior.
- Replace the Open column with a native supplier action and guarded whole-row opening, preserving queue history, scroll and focus.
- Apply alternating surfaces, mint hover/focus, teal edges and amber 2.4-second review halo/dot animation with reduced-motion support; awaiting-information badges remain static.
- Preserve exact currency/coverage, processing/freshness distinctions, honest unavailable values and security boundaries.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `exception-queue-workspace`: authoritative summary-card filters, safe row navigation and accessible review presentation.
- `case-inspection`: compatible combined review cohort and authoritative filtered collection counts.

## Impact

Frontend case workspace, query/client parsing and regression tests; reusable summary client support for optional batch scope; backend case query/count/contracts and database verification. Existing Overview metrics and single-status links remain compatible. No schema migration, provider call, case mutation or payment authority is intended.

Story and acceptance: [xSyncrAI-075](../../../../tasks/xSyncrAI-075.md), [backlog](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.json). Experience: [mock](../../../../mocks/index.html), [walkthrough](../../../../mocks/README.md), especially its latest queue/card updates. Owning contracts: [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md) and [HTTP contracts](../../../../docs/architecture/xSyncrAI-HTTP-Contracts.md). Dependencies 036/042/053/057/073 are Done; coordinate edits to the shared case workspace with active 058 work. Story 076 check-card presentation is separate.
