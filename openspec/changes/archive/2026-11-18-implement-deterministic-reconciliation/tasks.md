# Tasks

## 1. Verified batch contract

- [x] 1.1 Add closed reconciliation-v1 request/result contracts, fixed pack/rule registry, invoice membership, supplied rejection lineage and completeness declarations; verify schema tests reject evaluation metadata, unknown versions, duplicate cases and mixed context identities.
- [x] 1.2 Add evidence and deterministic matching replay using existing 046/047 helpers with a shared deadline; verify modified values, links, candidates, references, bindings and corrections fail, while original matching telemetry remains historical with zero new provider calls.
- [x] 1.3 Add canonical shared reference validation and aggregate bounds; verify conflicting snapshots and limit overflows reject without truncation, and document the local producer trust boundary in the workflow README.

## 2. Invoice and line rules

- [x] 2.1 Implement fixture section 10 structure, validation, required-field, currency, identity/link and unit checks; verify missing prerequisites, established contradictions, unsupported currencies/units and supplied correction/confirmation lineage remain distinct with independent arithmetic retained.
- [x] 2.2 Implement local precision-64 decimal arithmetic and exact price comparison under fixture-v0.1-zero-v1; verify F1–F5, Z1/Z2/Z7, offsetting errors, absent header amounts and maximum supported products/sums, with no binary floats or input rounding.
- [x] 2.3 Document check scopes, codes, prerequisites, versions and exact/display metric semantics in the workflow README; verify examples agree with the fixture contract and emitted rule tests.

## 3. Shared quantity and duplicate rules

- [x] 3.1 Implement receipt deduplication/eligibility and independent limit trust plus confirmed, potential and unbounded demand; verify cumulative C01/C02, R5-X, repeated mappings D4-a/b/c, conflicting receipt keys, trustworthy-empty candidates, batch uncertainty and rejected-line exclusion.
- [x] 3.2 Implement fixture evaluation precedence for both shared checks; verify R2-a/b/c/d, equality and smallest supported excess boundaries, incomplete registries and proven failures in the presence of uncertain demand.
- [x] 3.3 Implement exact duplicate detection over all registry records; verify case sensitivity, differing amounts/POs, rejected candidates, supplier/number/batch uncertainty, incomplete registries and detected-candidate precedence without automatic disposition.
- [x] 3.4 Document shared participation, no-allocation semantics, duplicate scope and rejection handling; verify two 40-unit invoices against 50 receipts expose one 30-unit shared shortfall and no duplicated exposure.

## 4. Provenance and bounded command

- [x] 4.1 Assemble exact compared values, tolerances, participants and acyclic derived provenance with stable shared IDs; verify invented citations, missing participants, altered calculations, duplicate shared observations and cycles fail final validation, and overlapping exposure metrics remain separate.
- [x] 4.2 Add the sequential reconciliation graph and bounded standalone worker with one 180-second deadline, sanitized failures and false production eligibility; verify stdin/output limits, deadline exhaustion, zero provider dispatch and no completed stdout on failure.
- [x] 4.3 Add CSV batch walkthroughs for clean, cumulative shortfall, uncertainty and duplicate cases, plus Linux PDF replay coverage; run documented commands and verify versions, exact checks, parser cleanup and retained false production eligibility. Update workflow README and maintained bounded design with commands, limits and delivered boundary.

## 5. Development fixture conformance

- [x] 5.1 Add test-only adapters for synthetic 017 development and 020 adversarial runtime evidence and an independent post-run label comparator; verify relevant rule catalogue results, compared values, candidates, shared participants and provenance against separate labels without runtime imports of label/oracle logic or access to private/held-out data. Record a coverage matrix and any format limitations.
- [x] 5.2 Add metamorphic checks for input row ordering, identical repeated receipts and rejected-demand removal; verify stable results, exactly-once sums and unchanged duplicate detection, and confirm planted wrong outcomes/metrics fail the independent comparator.

## 6. Integration verification and delivery evidence

- [x] 6.1 Run workflow `make check POETRY=.venv/bin/poetry` and root `backend/.venv/bin/python scripts/contracts.py check`; verify existing diagnostic, skeleton, extraction and matching walkthroughs remain compatible without credentials or changed released HTTP contracts.
- [x] 6.2 Run strict OpenSpec validation, backlog consistency, local Markdown link/anchor checks and scoped whitespace checks; record actual results, limitations and review status in tasks/xSyncrAI-048.md and synchronize the exact story/task/index status without changing 047 review state.
