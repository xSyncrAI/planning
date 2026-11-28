# Design

## Context

See [proposal](proposal.md) for motivation. `backend/src/summary_models.py` constrains all ten metric entries to unavailable and null values; `summary.py` does no evaluation query. Only a batch evaluation route exists. Restricted evaluation storage contains sealed datasets/labels, not publication tables. Existing evaluator tooling explicitly leaves runtime case mapping to 064. Frontend overview code supplies bounded response validation, no-store transport and session cancellation patterns; `frontend/src/app/App.tsx` owns route integration. Mock `evaluationPage()` supplies six cards but deliberately has no measured claims.

## Goals / Non-Goals

**Goals:** Provide the contract and transport needed for 064 to publish genuine results; display honest unavailable states before that run and genuine measurements afterward. Keep runtime and labels separated by database authority.

**Non-Goals:** Compute metrics from labels, inspect or unseal the real cohort, run paid providers, change reconciliation outcomes, provide grouping/policy measures, or infer historical review actions from current case state.

## Decisions

1. **Store aggregate publications in application-owned storage.** Add explicit migration-managed immutable report rows keyed by organization/run ID, with schema version, public report digest and publication time. Add report-to-batch associations only for validated same-organization batches with explicit batch-scoped aggregate slices. Runtime gets SELECT only; a separate NOLOGIN publisher capability reached by a privileged command gets INSERT and necessary scope validation reads, not ordinary runtime membership. Do not grant runtime access to `evaluation` or publisher membership. The command reads an explicitly supplied sanitized report, not labels. This is preferable to runtime joins into the restricted schema or an arbitrary JSON-file browser endpoint.

2. **Validate before insertion.** Define strict versioned models with forbidden unknown fields recursively, bounded arrays/strings, enumerated failure/reason/limitation codes and exact decimal-string values. No arbitrary free text, case identifiers, source values or private metadata. Bound report input/output to 1 MiB, metric/breakdown entries to 500 per collection and nesting to the fixed schema. Validate integer nonnegative counts, ratio arithmetic, numerator bounds where applicable, null semantics and sample reconciliation; latency summaries declare statistic/unit/sample count rather than a fictitious ratio. Enforce unsafe-rate zero-denominator rules and preserve failed executions in declared denominators. Deterministic serialization/digest makes identical publication retries idempotent and conflicting identities fail atomically. Validation establishes structure and arithmetic, not truth: authorized 064 production remains responsible for measurement correctness.

3. **Use organization-scoped immutable run reads.** Add `GET /api/v1/organizations/{organization_id}/evaluations` with bounded keyset pagination (default 25, maximum 100), and `GET .../evaluations/{run_id}` for detail. Default selection is newest eligible independent held-out run by publication timestamp then run ID; users can explicitly inspect development/compromised runs with prominent labels. Empty discovery is a successful empty state. Enforce current owner/reviewer/viewer authority, strict query parsing, consistent snapshots, no-store and existing safe error envelopes. Unknown/foreign run IDs are indistinguishable 404. Timeout/database/size failure is 503, not empty success. Never splice metrics from different runs.

4. **Preserve batch compatibility.** Existing batch evaluation reads retain the exact 042 unavailable representation without eligible batch-scoped publication. For measured reports, use a versioned discriminated response with the existing ten catalog IDs and added bounded sample/breakdown fields. Only an explicitly published slice for the selected batch can populate this endpoint; a cohort report cannot masquerade as a batch measurement. Update HTTP snapshots/examples and pinned consumers together. Organization browsing avoids forcing a multi-batch cohort through a batch-only endpoint.

5. **Report shape and 064 handoff.** Require public dataset version/run ID, execution/publication timestamps, software/graph/policy and provider/model mode identifiers, frozen/cohort independence classifications, enumerated limitations, actual cases/families/batches, path sample counts and executions. Organize metric/breakdown rows by path and stage with explicit measure/counting unit; include per-exception precision/recall, unsafe counts and rates, field/matching correctness, provenance dimensions, validity, latency, retries and failure isolation. Unsupported controls and injected recovery are separate suites. Shared check counts and paired agreement retain their own units; action reruns do not increase unique case counts. Optional measurements remain unmeasured with reasons. Planning cohort targets are never substituted for observed sizes. 064 produces this report after privileged post-run scoring and records its independent acceptance evidence elsewhere; only safe aggregates cross the boundary.

6. **Build a dedicated frontend evaluation module.** Reuse current theme/session/organization hooks and overview transport safeguards. Use mock heading, card hierarchy and future-evaluation note, replacing the design-preview disclaimer with truthful availability and synthetic-cohort context. Add run/path/stage selectors, sample context and responsive breakdown sections as required by 059. The six headline cards remain safety, exception precision/recall, traceability, validity, reliability and operational review actions. Review actions remain explicitly unavailable until an authoritative matching count exists. Render status before formatting numbers; never coerce null to zero. Clear/cancel on context changes and reject late or wrong-scope responses. Store validated run/path/stage selections in URL query parameters for reload/back navigation.

## Risks / Trade-offs

- Publication errors could imply quality unsupported by evidence → privileged producer, strict schema, immutable identity and explicit independence provenance; genuine measurement review remains 064's gate.
- New publisher privilege could weaken isolation → real restricted-login verification of SELECT/INSERT/UPDATE/DELETE and label access, with no runtime publisher grants.
- Cohort/batch or action/path counts could be conflated → explicit slice mappings, sample units and denominators; validate development examples covering cross-case checks and failures.
- 064 depends on 059 → deliver and verify publication/UI capability with explicitly labeled development reports, then leave 059's real held-out acceptance pending. Do not mark 059 Done from fixtures or empty states alone.

## Migration Plan

Add an application migration and explicit publisher capability/bootstrap instructions without altering immutable historical migrations or runtime startup migration behavior. Deploy database changes, backend contract support, then frontend. Test upgrades and downgrade in disposable databases. Roll back frontend/backend to unavailable-only reads before removing publication storage/grants; export authorized aggregates before destructive downgrade. Ordinary service startup never imports reports. Update backend summary/API documentation, database role tooling docs and frontend Evaluation setup instructions.

## Open Questions

None blocks implementation planning. The genuine run identity, measured sample sizes and values are supplied by 064, never guessed by 059.
