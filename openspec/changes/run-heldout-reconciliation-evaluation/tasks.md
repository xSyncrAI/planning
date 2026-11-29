# Tasks

## 1. Private evaluator preparation

- [x] 1.1 Add evaluator-only CLI/configuration and separate private run-root guards; verify tests reject symlinks, loose permissions, repository/mount placement and writes into the sealed tree, using disposable roots only.
- [x] 1.2 Implement seal preflight, canonical configuration/source identities, run UUID and immutable execution plan; verify tampered disposable seals and changed-config resumes dispatch nothing, and record-only resume reproduces its plan.
- [x] 1.3 Add durable private ledger and conservative per-stage/per-attempt cost reservations; verify crash-uncertain dispatch keeps reservations, exhausted budgets prevent calls and all planned work remains accounted for.
- [ ] 1.4 Document prepare/execute/score/export commands, owner inputs and independence/retirement rules in the synthetic guide; verify examples against development/disposable fixtures and scan output for private diagnostic leaks.

## 2. Real operational execution and observation

- [x] 2.1 Add a uniquely owned disposable Compose lifecycle and operational-only broker using existing helper patterns; verify container mount/environment canaries, runtime label denial, redacted failures and neighbor-resource preservation.
- [x] 2.2 Implement authorized ordered intake, readiness/finalization and durable initial CSV/PDF execution; verify development fixtures traverse real scanner, normalizer, extraction and application promotion, with separate path batches.
- [x] 2.3 Map documents/records/cases/snapshots/runs and collect paginated/fragmented historical observations; verify development failures before case creation, duplicate/ambiguous mapping, late stale results and restart reconciliation retain correct ledger identities and denominators.
- [x] 2.4 Record analysis and intake timings, provider attempts/retries and terminal partitions; verify monotonic durations, timeout accounting and no conflation of successful completion with censored failure in development tests. Document observation boundaries.

## 3. Actions and isolated reliability probes

- [ ] 3.1 Implement private action-plan translation to current correction/link/decision/rerun APIs; verify supported development sequences start independently, preserve AS08/AS09 as unavailable pending supplier confirmation and AS10/AS11–AS13/AS15–AS16 as unavailable pending batch amendments, use expected versions/idempotency keys and retain all affected stale/current observations.
- [x] 3.2 Add isolated controlled-extraction recovery profile with no expected labels in adapter payloads; verify correction/rerun recovery and that injected observations cannot enter real-provider accuracy populations or ordinary deployments.
- [x] 3.3 Add prespecified transient/exhausted provider and explanation-failure probes; verify bounded retries, unaffected-work isolation and retained deterministic findings in disposable integration tests, with recovery scopes separate from initial quality.
- [x] 3.4 Document action/setup execution counting and fault-profile invocation; verify a development replay ledger reconciles planned steps, setup analyses and reruns without inflating unique cases.

## 4. Independent scoring

- [x] 4.1 Implement explicit fixture/current-contract vocabulary mapping and pure value/link/candidate-set scoring; verify hand-authored tests catch extra candidates, wrong links, null/missing fields and unknown codes without calling runtime rule/matching logic.
- [x] 4.2 Implement scoped check/issue/outcome scores and exception TP/FP/FN; verify shared-check deduplication, per-case participation, structure/unsupported separation, failed-path denominators and undefined zero-denominator ratios.
- [x] 4.3 Implement unsafe-clearance and independent source-text/localization scoring; verify zero-auto-clear, actual unsafe-clear, unrelated citation, absent required citation, no boxes and IoU boundary cases.
- [x] 4.4 Implement latency distributions, structured-output validity, retry totals, isolation ratios and paired agreement; verify deterministic hand-calculated fixtures and explicit execution populations. Document metric definitions and sample limitations alongside scoring tooling.

## 5. Aggregate export and publication

- [ ] 5.1 Produce stable evaluation-v1 aggregates and optional truthful single-batch slices; verify existing Report validation, schema/byte limits, enum compatibility, unique metric keys, sanitized exports and byte-stable rebuild from frozen observations.
- [x] 5.2 Refuse independent export/publication of incomplete or compromised runs; verify missing planned work cannot disappear, completed failed executions remain measured, and development/compromised labeling is preserved.
- [ ] 5.3 Integrate existing privileged publisher and authorized readback; verify disposable database identical/conflicting retries, foreign/revoked access, runtime publisher denial and absence of labels/private paths in public responses.
- [ ] 5.4 Document existing bootstrap/app_0031 prerequisites, publisher invocation, retention and rollback; verify the documented development publication is displayed correctly by the existing Evaluation workspace without UI changes.

## 6. Development rehearsal and owner-held-out measurement

- [ ] 6.1 Run the development harness, including v0.2 adversarial coverage separately and all supported action/recovery probes; retain AS08/AS09 as unavailable pending supplier confirmation and AS10 and its dependent development steps plus deferred DC69 execution as unavailable pending batch amendments; verify all evaluator tests, relevant service integration checks, aggregate rebuild and resource cleanup, and record a public non-revealing rehearsal summary.
- [ ] 6.2 Confirm 059 review readiness and owner attestations/settings; have the owner verify the existing real seal and freeze the run configuration before dispatch. Completion evidence is a non-revealing preflight/freeze record; no agent opens real labels during development.
- [ ] 6.3 Have the owner execute the frozen sealed initial paths and declared replays/probes, retaining restricted evidence; verify 18 cases/15 families/3 logical batches/36 initial path runs and 6 action steps against the existing plan, with setup/retry/replay executions separately reconciled. Leave pending if unavailable.
- [ ] 6.4 Score and publish the genuine complete run using existing evaluator authority; verify required measured metrics and explicit unavailable/undefined diagnostics, truthful independence, authorized API/UI readback and a non-revealing results/limitations summary. Quality defects remain visible; do not tune against this cohort.
- [ ] 6.5 Update task evidence and owning evaluator documentation after review; verify `openspec validate run-heldout-reconciliation-evaluation --strict`, backlog consistency, local links and clean diff formatting. Record any unavailable owner-run evidence without marking the story Done.

## Workflow follow-up

- Archive/sync only after implementation, genuine measurement and required review, through the separately requested xSyncrAI archive workflow.
