# Proposal

## Why

[xSyncrAI-046](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-046--implement-source-aware-extraction-and-validation) needs attributable, validated invoice fields from supported documents. The 044 graph currently accepts only one CSV row, uses extraction stubs and rejects corrections, so it cannot demonstrate real PDF extraction or the full input-quality gate.

## What Changes

- Add a separately runnable extraction path for complete invoice headers and lines, reusing normalized CSV and canonical EML evidence and interpreting supported P1/P2 PDF text through OpenAI.
- Verify source identities, hashes, exact cited text and field support; retain raw values, uncertainty, validation findings and original/correction lineage.
- Consume supplied authorized, immutable correction records without implementing correction creation, persistence or reviewer UI.
- Add an explicit real-provider mode using server-side `OPENAI_API_KEY`, root `.env` loading for the local extraction command, a required configurable model and bounded token/attempt accounting. Preserve credential-free diagnostics and skeleton invocation.
- Provide offline contract/failure tests and an opt-in synthetic development-fixture evaluation. No paid calls are part of proposal creation; model selection and monetary ceiling must be recorded before live evaluation.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `bounded-business-analysis`: Add source-aware extraction, full invoice field validation, correction consumption, real-provider configuration and bounded standalone verification requirements alongside the existing skeleton and design requirements.

## Impact

Primary implementation: `agentic-workflow/src/contracts/`, `src/workflows/`, configuration, a separate extraction CLI, examples/tests, service documentation and pinned dependencies. Add a workflow-owned PDF text parser and OpenAI SDK; no imports from backend or synthetic label/generator modules. Existing released HTTP contracts stay unchanged; local extraction contracts are separately versioned. No database migrations, frontend changes, production evidence-fetch credentials, durable jobs (045), matching/rules/explanations (047–049), application submission/import (038/039), correction APIs (037) or integrated clearance (050).

Owning references: [bounded design](../../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md), [fixture contract §§4–10](../../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md), [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), and [task record](../../../../tasks/xSyncrAI-046.md). Dependencies 018/043/044 are Done; 024/025 have implementation evidence but remain In Review. This proposal does not resolve those reviews or claim their acceptance.
