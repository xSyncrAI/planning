# xSyncrAI-048 — Implement deterministic reconciliation rules

| Field | Value |
| --- | --- |
| Status | Done — verified implementation; user authorized sync and archive |
| Owner | Unassigned |
| Dependencies | xSyncrAI-016 (Done), xSyncrAI-017 (Done), xSyncrAI-020 (Done), xSyncrAI-047 (In Review) |
| OpenSpec change | [implement-deterministic-reconciliation](../openspec/changes/archive/2026-11-18-implement-deterministic-reconciliation/proposal.md) |

## Objective and delivered scope

Deliver the [048 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-048--implement-deterministic-reconciliation-rules). The November 18, 2026 proposal adopts fixture-v0.1 policy for a separately runnable credential-free reconciliation slice over verified 046/047 evidence and a frozen batch invoice registry. It covers the fixture check catalogue, exact decimals, cumulative/shared demand, duplicates, unsupported checks and derived provenance; production eligibility stays false. Product-wide tolerances, explanations, durable processing, reviewer disposition persistence and application import remain outside this slice.

The [design](../openspec/changes/archive/2026-11-18-implement-deterministic-reconciliation/design.md), [spec delta](../openspec/changes/archive/2026-11-18-implement-deterministic-reconciliation/specs/bounded-business-analysis/spec.md) and [implementation checklist](../openspec/changes/archive/2026-11-18-implement-deterministic-reconciliation/tasks.md) own detailed behavior and verification. The user authorized implementation on November 18, 2026. The user requested specification sync and archival after verified implementation; finalization is authorized. The outstanding 047 acceptance remains unchanged.

## Verification and limitations

Planning and implementation completed November 18, 2026. Delivered the separate compiled reconciliation-v1 graph/command, fixed fixture-v0.1-zero-v1 pack rules, batch registry/rejection boundary, verified evidence/matching replay, invoice/line/shared checks, exact compared values, original observations and source/derived lineage. See the [walkthrough and coverage matrix](../agentic-workflow/examples/reconciliation/README.md) and [service guide](../agentic-workflow/README.md#deterministic-reconciliation-048).

Executed verification:

- Workflow `make check POETRY=.venv/bin/poetry`: **301 tests passed**, including **52 reconciliation tests**; formatting/lint and pinned workflow contract verification passed. Focused reconciliation tests include generated fixture conformance, source support, tampering, corrections, maximum decimal products/sums, ordering/deduplication/rejection metamorphics, bounds, deadline and sanitized command failures.
- Independent development comparator: **933 observations** across **65 initial CSV registry entries / 18 v0.1 batches**, and **429 observations** across **30 entries / eight v0.2 batches**. Runtime adapters receive only runtime evidence; labels enter the separate post-run comparator. Compared values, results, candidate scopes, duplicate IDs, participant inclusion and authored raw text/column support agree. Planted result/metric errors fail comparison.
- Root `backend/.venv/bin/python scripts/contracts.py check`: independent exporters, releases and consumer provenance passed; no released HTTP contract changed.
- Existing diagnostic, business skeleton, normalized extraction and all four matching walkthroughs exited zero. All four reconciliation walkthroughs exited zero with zero calls and false production eligibility: clean (14 checks, no blockers), cumulative (26 checks, one shared coverage blocker), uncertainty (15 checks, five blockers), duplicates (26 checks, three blockers).
- Offline Linux/Docker `tests.reconciliation.linux_probe`: classic, variant and five-line/missing-tax PDFs replayed through recorded extraction/matching and reconciliation; 14/14/43 checks, zero reconciliation provider calls, modified matching results rejected. Existing isolated parser and cleanup behavior remain unchanged.
- `openspec validate implement-deterministic-reconciliation --strict`, backlog renderer consistency and `git diff --check` passed. All **159 local links/anchors across 10 scoped Markdown files** resolve; no scoped trailing whitespace. Backlog comparison with HEAD confirms only 048 changed, from To Do to In Review; task/index agree and 047 remains unchanged.

Limitations: this is a local synthetic fixture-policy slice. Registry completeness, rejection and reviewer authority are supplied assertions, not current application authorization. PDF parsing remains Linux-only. Structured conformance covers initial CSV snapshots, not PDF-only fixture cases, rendered EML/TXT effects, action-step replays, reviewer disposition applicability or held-out/private acceptance. No allocation/reservation, explanations, durable jobs, application result import, production clearance, payment action or live model call is delivered. Dependency 047 stays In Review. No commit or push was performed.

## Specification sync and archive

On November 18, 2026, the user requested sync and archival of the verified change. All four artifacts and 17/17 tracked tasks were complete. Synced nine added reconciliation requirements into the [maintained bounded-business-analysis specification](../openspec/specs/bounded-business-analysis/spec.md), preserving its existing Purpose, requirements and scenarios; verified all delta blocks match before moving the change to the archive linked above. Story/task/index are Done; dependency 047 remains In Review.

The changed capability and change passed strict validation. Maintained-spec validation passed 31/31; repository-wide strict validation reports the existing workspace-navigation requirement-length warning, unchanged from HEAD. Post-archive links, active inventory, backlog consistency and whitespace are checked as part of finalization. Runtime verification evidence above remains the implementation evidence; no runtime code changed during sync/archive.
