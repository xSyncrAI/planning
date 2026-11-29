# Proposal

## Why

[xSyncrAI-064](../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-064--run-held-out-reconciliation-and-ai-evaluation) requires genuine measured reconciliation and AI quality. The sealed cohort and aggregate publication workspace exist, but no integrated evaluator connects private labels to actual application execution and action replays.

## What Changes

- Add evaluator-only run preparation, operational input submission, runtime identity mapping, result collection, and private scoring over the existing sealed cohort.
- Freeze software, policy, provider/model settings, retry/time limits, repetition policy and spending limits before owner-operated held-out execution; rehearse first with development fixtures.
- Measure extraction/matching correctness, exception precision/recall, unsafe auto-clear counts/rates, provenance, structured-output validity, latency, retries and failure isolation with explicit counting units.
- Execute declared initial CSV/PDF paths and supported action replays, retaining AS10 and its dependent development steps/deferred execution as unavailable pending a separate batch-amendment feature; separate controlled extraction recovery and development adversarial verification from independent held-out measurements.
- Emit existing strict evaluation-v1 aggregates, publish through the dedicated evaluator authority, and verify authorized Evaluation workspace consumption.
- Retain private evidence, incomplete runs and cohort-exposure status without leaking labels or inventing quality gates. Implementing the harness does not by itself complete the story: measured owner-run evidence is required.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `synthetic-dataset-evaluation`: extend the existing capability with reproducible evaluator execution, independent scoring, operational measurement, private evidence retention, and measured publication requirements.

## Impact

Primary additions belong in evaluator-only tooling under `synthetic/`, with isolated integration orchestration based on existing service verification patterns. Reuse [019 sealing](../../../tasks/xSyncrAI-019.md), the [fixture contract](../../../docs/product/xSyncrAI-Fixture-Contract-v0.1.md), [architecture](../../../docs/architecture/SyncrAI-MVP1-Architecture.md), and [059 producer contract](../../../backend/examples/evaluation/README.md). No runtime label grants, public API/schema expansion, UI redesign, model tuning, new seal, or payment authority is planned. Dependencies are 019, 020, 042, 046–050 and 059; 059 remains In Review. Paid calls and access to real sealed material require a separately configured owner-operated execution, not this proposal.
