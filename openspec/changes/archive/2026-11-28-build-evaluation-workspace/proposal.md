# Proposal

## Why

[xSyncrAI-059](../../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-059--build-the-evaluation-page) requires real held-out metrics, sample sizes and failure breakdowns, but the protected Evaluation route is a placeholder and 042 deliberately publishes only unavailability. A safe aggregate publication boundary must precede the real evaluation in 064.

## What Changes

- Build a responsive Material UI Evaluation workspace using the mock's Quality / Evaluation layout and current application theme, with real availability states and separate operational review activity.
- Add immutable, organization-scoped publication of strictly allowlisted aggregate evaluation reports through evaluator-only tooling; runtime services never read labels or private held-out artifacts.
- Add organization run discovery/detail reads and retain the existing batch evaluation endpoint and its unavailable contract when no eligible report exists.
- Display dataset/run identity, case/family/batch and execution counts, CSV/PDF paths, stages, metric numerators/denominators, per-category failures and independence limitations. Distinguish measured zero, undefined and unmeasured values.
- Define the report interface consumed from 064. This change does not run, tune or unseal held-out evaluation; real-result acceptance remains pending until 064 supplies an eligible report.

## Capabilities

### New Capabilities

- `evaluation-publication`: Validated immutable aggregate publication, scoped discovery and measured-report reads without runtime label access.
- `evaluation-workspace`: Mock-aligned evaluation browsing, availability semantics, sample context and failure presentation.

### Modified Capabilities

- `reconciliation-summary`: Extend the explicitly unavailable batch evaluation representation to return eligible published measurements while preserving operational/evaluation separation.

## Impact

Frontend route/render integration and a new evaluation feature module; backend summary models/routes, contracts and a dedicated publication reader; explicit application database migrations and narrowly privileged publisher tooling. Existing evaluation label tables/grants remain isolated. Dependencies 019, 042 and 051 are Done. 064 remains the producer of genuine held-out evidence, not a prerequisite for building publication/UI support. Sources: [architecture](../../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [dataset evaluation contract](../../../specs/synthetic-dataset-evaluation/spec.md), [mock](../../../../mocks/index.html) and [walkthrough](../../../../mocks/README.md).
