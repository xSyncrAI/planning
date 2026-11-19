# xSyncrAI-049 — Generate grounded explanations with a fallback

| Field | Value |
| --- | --- |
| Status | Done — verified implementation; user authorized sync and archive |
| Owner | Unassigned |
| Dependencies | xSyncrAI-046 (Done), xSyncrAI-047 (In Review), xSyncrAI-048 (Done) |
| OpenSpec change | [generate-grounded-explanations](../openspec/changes/archive/2026-11-18-generate-grounded-explanations/proposal.md) |

## Objective and confirmed scope

Deliver the [049 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-049--generate-grounded-explanations-with-a-fallback). On November 18, 2026, the user accepted structured claims with deterministic readable sentences, optional model selection/ordering, explicit uncertainty, shared findings, complete fallback and a separate runnable slice. The [design](../openspec/changes/archive/2026-11-18-generate-grounded-explanations/design.md), [spec delta](../openspec/changes/archive/2026-11-18-generate-grounded-explanations/specs/bounded-business-analysis/spec.md) and [implementation checklist](../openspec/changes/archive/2026-11-18-generate-grounded-explanations/tasks.md) own detailed behavior and verification.

The [Case detail/Apex receipt walkthrough](../mocks/README.md#review-workflow-update-walkthrough) guides the eventual explanation and source-navigation experience. This slice produces structured references; browser delivery, application import, durable jobs and integrated clearance remain with their owning stories. Snapshot consistency does not prove current application authority. Resource limits are enforced local defaults; live evaluation requires explicit bounded invocation.

## Verification and limitations

Implemented the separate compiled explanation-v1 graph/command, replay verification, complete canonical check catalogue, exact compared values, correction/derived lineage, shared case indexes, deterministic English, optional selection-only OpenAI adapter and complete fallback. The [walkthroughs](../agentic-workflow/examples/explanation/README.md) and [service guide](../agentic-workflow/README.md#grounded-explanations-049) document usage, bounds and source resolution.

Executed verification on November 18, 2026:

- Workflow `make check POETRY=.venv/bin/poetry`: **357 tests passed**, including **56 explanation tests**, plus formatting/lint and pinned workflow contract verification. Coverage includes input/result tampering, uncertainty, corrections, shared shortfalls, rejected duplicate counterparts, sentence/reference mutations, provider selection and failure handling, spending reservations, byte/token/finding limits, cancellation and stage deadlines.
- Root `backend/.venv/bin/python scripts/contracts.py check`: independent exporters, releases and consumer provenance passed. No released HTTP contract changed.
- Existing diagnostic, business skeleton, normalized extraction, four matching and four reconciliation walkthroughs exited zero. All five explanation walkthroughs exited zero with zero explanation calls and false production eligibility.
- Offline development evaluator over clean/uncertain examples: claim/reference validity and required coverage each **1.0**, fallback rate **0**, attempts **0**, reserved cost **$0**. These are deterministic development checks, not model quality or held-out metrics. Mocked real SDK transport tests verify explicit provider configuration, actual returned metadata, transient-only retry and fallback.
- Isolated offline Docker/Linux probe: classic, variant and five-line/missing-tax PDFs retained PDF citations through explanation, with **14/14/43 checks**, zero explanation provider calls and altered checks/matching rejected. Existing parser isolation/cleanup remains unchanged.
- Strict OpenSpec validation, JSON/backlog consistency, scoped local links/anchors and whitespace/diff checks passed. Only story 049's status changed; dependency 047 remains In Review.

Limitations: synthetic local snapshot consistency does not establish current application authorization. The model selects/orders supported IDs; factual sentences remain deterministic. No live provider evaluation, held-out/private acceptance, application result import, browser explanation delivery, durable jobs, production clearance or payment behavior is claimed. No commit or push was performed. Full application E2E verification remains with later integration work.

## Specification sync and archive

On November 18, 2026, the user accepted the verified slice and requested sync and archival. Synced eight added requirements into the [maintained bounded-business-analysis specification](../openspec/specs/bounded-business-analysis/spec.md), preserving its existing Purpose and requirements/scenarios. All four artifacts and 15/15 tracked tasks were complete. Post-sync comparison verified all eight delta requirement blocks and scenarios match the maintained specification. Archived the change to the path linked above, refreshed current and archived links, and marked story/task/index Done. Dependency 047 remains In Review. Runtime evidence and integration limitations above remain applicable.

The capability and change passed strict validation; maintained-spec validation passed 31/31. Repository-wide strict validation reports the pre-existing workspace-navigation requirement-length warning, unchanged from HEAD. Post-archive inventory, backlog consistency and scoped local link/diff checks are verified separately. No runtime code changed during sync/archive.
