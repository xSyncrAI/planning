# xSyncrAI-046 — Implement source-aware extraction and validation

| Field | Value |
| --- | --- |
| Status | Done — reviewed, synced and archived |
| Owner | Unassigned |
| Dependencies | xSyncrAI-018 (Done), xSyncrAI-024 (In Review), xSyncrAI-025 (In Review), xSyncrAI-043 (Done), xSyncrAI-044 (Done) |
| OpenSpec change | [implement-source-aware-extraction](../openspec/changes/archive/2026-11-17-implement-source-aware-extraction/proposal.md) |

## Delivery and scope

Implements the [046 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-046--implement-source-aware-extraction-and-validation) as the separately runnable slice the user approved on November 17, 2026. The extraction graph accepts immutable local snapshots, reuses verified CSV/EML normalization, parses supported P1/P2 PDF text under Linux isolation, interprets it through explicitly configured OpenAI, validates exact field/line citations and fixture domains, and consumes scoped correction records while preserving original lineage. Missing/invalid/uncertain required fields remain blocked. Every result has false production eligibility.

The [design](../openspec/changes/archive/2026-11-17-implement-source-aware-extraction/design.md) owns implementation and trust boundaries; the [delta spec](../openspec/changes/archive/2026-11-17-implement-source-aware-extraction/specs/bounded-business-analysis/spec.md) owns requirements/scenarios; the [checklist](../openspec/changes/archive/2026-11-17-implement-source-aware-extraction/tasks.md) owns detailed progress. See [runnable service instructions](../agentic-workflow/README.md#source-aware-extraction-046) and [snapshot examples](../agentic-workflow/examples/extraction/README.md).

## Verification — November 17, 2026

- Workflow `make check POETRY=.venv/bin/poetry`: **193 tests passed** (85 extraction tests), formatting/lint and pinned workflow contract checks passed.
- Root `backend/.venv/bin/python scripts/contracts.py check`: independent exporters, releases and consumer provenance passed; released HTTP contracts unchanged.
- Existing `src.worker` and `src.business_worker` invocations: successful credential-free results, two/eight stages respectively; the normalized extraction example also completed without credentials or services.
- Linux read-only/no-network probe: all three PDFs through the extraction graph; timeout/cancellation reaping, output/memory caps, scrubbed environment and filesystem/network/fork denial passed. Host macOS PDF parsing fails explicitly; use the documented Docker wrapper.
- User selected **GPT-6 Luna, $0.15 total ceiling, three documents**. [Live evidence](evidence/xSyncrAI-046/README.md): **82/82 fields**, **90 valid accepted citations**, no invented missing values, correct missing-tax blocker, three actual calls and no retries. Captured token usage yields a conservative **$0.001946625 estimate**, not a billed total; maximum reserved cost including retries was $0.033576.
- The first live run inherited stub labels in its attempt ledger while separate provider records correctly captured the real model/usage. Preserved the original report, reconciled its ledger labels from those captured records and fixed the runtime metadata with mocked-SDK regression verification; no extra paid run was made for this correction.

All 17 implementation tasks are complete. Strict OpenSpec validation, backlog consistency, local links/anchors and final diff/ignore checks passed. The final rebuilt-image scripted walkthrough returned 46 fields with the missing-tax blocker and correctly absent real-provider metadata. Only 046's story status changes. No commit or push performed.

## Configuration and limitations

The key was present only in `openai.env`; moved it to ignored root `.env` with mode 0600 to match the approved convention. Runtime loads it privately; no credential values are printed, committed or included in evidence. The Linux wrapper forwards settings by environment name, and the parser child receives a scrubbed environment. Root `.env.example` contains placeholders only; process variables override the root file. Existing diagnostics remain credential-free.

This is a synthetic development demonstration, not held-out evaluation or a production accuracy claim. Supplied snapshots/correction authority references do not prove current application authorization. Security admission/scanning, production evidence retrieval authority, correction creation/persistence (037), durable jobs (045), matching/rules/explanations (047–049), application submission/import (038/039) and integrated clearance (050) remain with their owning stories. Prerequisite reviews are unchanged. The user accepted the delivered slice and explicitly requested specification sync and archival.

## Sync and archive — 2026-11-17

Synced all 11 added requirements and 22 scenarios into the maintained [bounded-business-analysis specification](../openspec/specs/bounded-business-analysis/spec.md), preserving its purpose and 14 existing requirements. Verified the merged specification and change with strict OpenSpec validation before archival. All four artifacts and 17/17 tasks were complete; the user’s explicit sync/archive request authorizes this completion record. Archived the change at `openspec/changes/archive/2026-11-17-implement-source-aware-extraction` and refreshed its links. Story 046 is Done; prerequisite review statuses and later workflow stories remain unchanged. No commit or push performed.
