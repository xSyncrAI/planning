# xSyncrAI-044 — Build a simple end-to-end graph

| Field | Value |
| --- | --- |
| Status | Done — implementation verified; archival authorized |
| Owner | Unassigned |
| Dependencies | xSyncrAI-003, xSyncrAI-008, xSyncrAI-043 (Done) |
| OpenSpec change | [build-credential-free-business-graph](../openspec/changes/archive/2026-11-15-build-credential-free-business-graph/proposal.md) |

## Objective and confirmed scope

Deliver the [backlog story](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-044--build-a-simple-end-to-end-graph) using the [043 design](../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md). The user accepted the exploration recommendations November 15, 2026: a separate compiled business graph, validated boundaries, credential-free in-memory evidence/stage stubs, computed sample arithmetic, provider budget/failure verification and a separate one-shot command. Production extraction, matching, rules and explanations remain 046–049; jobs remain 045; application submission/import remain 038/039.

The [design](../openspec/changes/archive/2026-11-15-build-credential-free-business-graph/design.md) owns implementation defaults and limitations, the [delta spec](../openspec/changes/archive/2026-11-15-build-credential-free-business-graph/specs/bounded-business-analysis/spec.md) owns behavior, and the [checklist](../openspec/changes/archive/2026-11-15-build-credential-free-business-graph/tasks.md) owns implementation progress. Stub observations are explicit and cannot establish production clearance. No unresolved product decision blocks planning; real provider selection stays downstream.

## Verification and limitations

Planning checks passed November 15, 2026: strict change validation, OpenSpec status (4/4 artifacts complete), backlog render consistency, local Markdown links/anchors and `git diff --check`. Source inspection confirmed prerequisites and the absence of a duplicate active change.

## Implementation and review evidence

Delivered a separate compiled business graph, closed immutable local contracts, verified in-memory CSV evidence, computed Decimal line arithmetic, explicitly stubbed matching/PO observations, structured grounded explanations/fallback, source/derived lineage validation and a separate bounded-stdin command. Reviewable missing inputs retain independent checks. One budget owner enforces transient-only retry, six total/two per operation, cancellable attempt limits and the 180-second deadline. Existing diagnostic HTTP/CLI contracts remain compatible.

Checks passed November 15, 2026:

- Workflow `make check POETRY=.venv/bin/poetry`: 108 tests passed (43 new), Ruff formatting/lint passed, pinned consumer contract check passed.
- Root `backend/.venv/bin/python scripts/contracts.py check`: independent exporters, releases and consumer provenance passed; no released contract files changed.
- From `agentic-workflow`, `.venv/bin/python -m src.business_worker < examples/business-request.json`: exit 0, independently revalidated result, eight stages, computed 20.00 versus canonical stated 20, arithmetic pass, explicit PO stub, three credential-free adapter dispatches, null model/prompt and false production eligibility. No services, model credentials or database required.
- Strict OpenSpec validation, backlog render consistency, local Markdown links/anchors and `git diff --check` passed. Only 044's backlog record changed; task/index agree.

The tests cover correlation and lineage tampering, exact CSV cells/hashes, input bounds, unsupported numeric domains, ROUND_HALF_UP, review branches, invalid extraction without retry, unconfirmed suggestions, invented explanation references, transient retries and fitting/non-fitting Retry-After, call caps, cancellation, deadline expiry including final validation, repeated-run isolation and CLI exits/sanitization.

Limitations: one invoice/line from normalized CSV; unsupported formats/shapes and nonempty corrections rejected. Receipt/registry context is retained but not reconciled. Matching/PO checks are declared stubs; no production clearance, real provider calls, persistence, application import, reviewer decisions or payment actions. Real adapters and durable/application integration remain with their owning stories. The user authorized specification sync and archival after delivery. No commit or push performed.

## Specification sync and archive

On November 15, 2026, the user requested sync and archive after implementation delivery. Synced five added requirements and every scenario into [bounded-business-analysis](../openspec/specs/bounded-business-analysis/spec.md), preserving its existing purpose and nine requirements. Post-sync comparison confirmed no remaining delta; strict capability/change validation passed. The complete maintained-spec inventory passed standard validation (31/31), with the existing long-requirement warning in workspace-navigation, outside this change.

Archived all four planning artifacts and 12/12 completed tasks at [2026-11-15-build-credential-free-business-graph](../openspec/changes/archive/2026-11-15-build-credential-free-business-graph/proposal.md). Only 044 is Done; downstream production and integration limitations above remain. Final checks cover local links, active-change inventory, backlog consistency and diff whitespace. No runtime changes were made during sync/archive; the verified 108-test service result remains the implementation evidence.
