# Design

## Context

See [proposal](proposal.md) for motivation and [delta](specs/synthetic-dataset-evaluation/spec.md) for behavioral requirements. Existing assets establish complementary boundaries:

- `synthetic/heldout/seal.py` verifies a private immutable tree against the public commitment. Adding run artifacts inside its sealed subtrees would invalidate it.
- `scripts/verify_business_workspace.py` exercises real Linux intake and durable execution; `scripts/verify_workflow_recovery.py` supplies disposable project and fault-proxy patterns. Their development fixtures and verbose diagnostics cannot be reused unchanged with sealed inputs.
- `backend/ANALYSIS.md`, `CORRECTIONS.md`, `DECISIONS.md` and `CASES.md` describe versioned commands and pinned historical reads. Missing-case extraction failures require document-level accounting.
- `backend/src/evaluation_models.py` defines evaluation-v1; `database/publish_evaluation.py` performs privileged immutable publication. Neither computes quality. `scripts/verify_evaluation_workspace.py` exercises publication/readback using invented development data.
- 019 is owner-sealed; 020's adversarial fixtures are development-only. 059 remains In Review. Existing acceptance code is useful implementation evidence, not independent held-out results.

## Goals / Non-Goals

**Goals:** provide reproducible owner-operated evaluation with evidence sufficient to audit every denominator and stage; isolate runtime execution from oracle access; use real application behavior and existing publication contracts.

**Non-Goals:** alter production reconciliation rules to match labels, expand the public report schema, generate/reseal a cohort, add UI features, grant runtime evaluator access, or infer payment authorization. No real private-root access or paid execution occurs during proposal creation or automated development checks.

## Decisions

### 1. Evaluator-only package and separate private run root

Add `synthetic/evaluation/` CLI operations for prepare, execute, score and export, with an explicit owner configuration. Keep dependencies in the synthetic tooling environment; no runtime service imports this package. Use a separate owner-only private run directory outside the checkout, Docker contexts and service mounts, with 0700 directories/0600 files, symlink/type/placement checks and redacted errors. Never write into the sealed cohort. Preserve seed, commitments and existing goldens unchanged.

Retain config, seal-verification status, execution ledger, raw operational observations, identity maps, scores and aggregate bytes privately. A development-only test root uses temporary disposable data; it never resolves the default real held-out location. Unlike repository `output/`, the private run root is suitable for detailed held-out evidence. Database label loading is unnecessary for this design; score files privately and leave existing evaluation grants unchanged.

### 2. Freeze before execution; one prespecified observation per initial path

Prepare a run UUID and canonical configuration digest. Freeze cohort version/commitment, source revision and dirty-tree digest, graph/policy/parser/prompt versions, provider/model/settings for each enabled stage, budgets, retry/timeout limits, scoring rules and planned executions. Default to one initial observation per case/path; action setup and reruns are additional executions. Additional repetitions require a new prespecified run and must not select the best result. Record UTC freeze/start times and monotonic elapsed durations. Resume requires exact configuration and source identity agreement and reconciles durable request identities before any resubmission.

Real runs require explicit owner-supplied provider/model selections and a positive spend ceiling. Do not invent these values or enable paid mode from environment discovery. Reservation includes all permitted attempts, retries, and configured stages; crash-uncertain dispatched attempts retain their reservation. This bounds harness admission, not account-wide provider billing. No numerical accuracy or latency threshold is invented: 064 measures and discloses outcomes. Unsafe clearances remain defects requiring review, rather than causing their observations to disappear. Product quality sign-off is separate from measurement completion.

Current integrated deployment supports real OpenAI extraction, deterministic matching, and deterministic explanation. Other provider stages are refused rather than silently ignored. The explanation outage probe uses a bounded scripted presenter in the disposable worker and is explicitly recovery evidence. The offline SDK adapter uses existing acceptance tooling; it is never independent provider accuracy.

The current app accepts at most three PDF invoice documents per analysis batch. Frozen cohort composition is retained: an oversized planned PDF batch is a measured capacity failure, not split into smaller batches to produce a better result. Header-only reference CSVs rejected by normalization likewise remain observed failures. These compatibility failures can prevent an action replay from reaching its declared accepted setup; its unavailable receipt retains that dependency instead of fabricating a successful state.

Alternative: reuse the three-document extraction evaluator directly. Rejected because it lacks application promotion, stage accounting, sealed mapping and integrated reliability evidence.

### 3. Operational runner receives no oracle

Use a uniquely owned disposable Compose project with production service images, explicit current migrations, configured business analysis and normal owner authentication. Reuse lifecycle helpers only after reviewing their logging and mount behavior. An evaluator-side broker passes only operational upload plans/files to the runner; never mount the private root or forward its environment into services. Check actual container mounts/environment and database runtime label denial with canaries before execution. Store service logs privately because operational evidence itself contains held-out business values.

Before freezing, snapshot the freshly provisioned, evidence-free harness database (asserting both `app.documents` and `evaluation.labels` are empty). Freeze its digest in the environment manifest. Restore this baseline and recreate only harness-owned quarantine/evidence volumes between initial path groups and replay sequences. This retains the same organization/user/configuration identities while respecting the native twenty-attempt quarantine bound; raw cohort and ledger evidence stay outside runtime volumes. Do not raise production limits or delete a live admitted attempt. Partition start/ready receipts provide crash recovery; resuming the active partition does not reset it. Setup analyses retain accepted states, pinned identities and operational audits without duplicating initial-quality citation collection.

Create separate actual batches for CSV and PDF representations to avoid accidental cross-path duplicate context. Submit planned ordered files through intake APIs, wait for validation/normalization/extraction readiness, finalize and start durable analysis. Capture document/record identities at admission, then map runtime cases by observed source-record identity. Do not match cases by expected outcome, list order or fabricated UUID. Record missing/ambiguous mappings as failures. Pin reads to request/snapshot/accepted-run identity and collect all paginated/fragmented details, citations and historical observations needed for scoring.

Controlled extractor observations use a dedicated disposable recovery adapter/profile unavailable to ordinary deployments; it returns injected field outputs only, never labels. Ground truth remains in the scorer process. The coordinator can issue prespecified owner actions, but expected states never enter commands or prompts.

### 4. Replays and fault probes have explicit execution identities

Read the existing private action-step plans only in evaluator coordination. Each sequence gets a fresh replica of its declared initial state, with new runtime UUID mapping and recorded setup analyses. Translate declared versions into verified runtime revisions; use expected-version commands and idempotency keys. Record all affected states after each step, including peers still stale. Duplicate rejection does not resolve the retained case; issue resolution does not discharge unrelated findings.

Freeze failure probes before the run: transient provider failure with bounded retry, exhausted provider failure alongside valid work, and explanation-provider failure preserving deterministic results. Use a harness-local proxy, without production fault endpoints, and separate these recovery scopes from initial quality. Record actual attempts and unaffected-work outcomes. Existing 063 lease/stale-result service evidence remains linked supplementary evidence, not a substituted held-out measurement. Rehearse all probes on development data before any private run.

Development late-intake limitation (owner-approved November 28, 2026): AS10 needs a new occurrence after finalization, which current intake rejects with `batch_closed`. Retain AS10 and its dependent steps AS11–AS13 and AS15–AS16 as unavailable pending a separate production batch-amendment feature. Retain their planned identities and dependency reasons in coverage evidence; do not submit them early, bypass production finalization, or score them as passed. Other development actions and all six sealed actions remain required. Rehearsal completeness means all supported actions/probes executed plus explicit unavailable coverage for this dependency chain. Development DC69's deferred initial execution is likewise unavailable. This limitation cannot be relabeled held-out coverage.

### 5. Pure scoring and defined denominators

Scoring consumes frozen observations and the independent authored oracle only after execution. It must not import runtime reconciliation or matching functions to generate expected answers. Version a literal vocabulary mapping from fixture codes to actual contract categories, rejecting unknown codes instead of treating absence as pass.

| Measure | Counting and comparison |
| --- | --- |
| Field correctness | Exact contract-normalized source values by field; missing/null states preserved. No injected outputs in provider accuracy. |
| Matching | Exact supplier/PO/PO-line links and complete candidate sets; abstentions fail correctness where an expected answer exists. |
| Exceptions | TP/FP/FN per business category at the declared invoice, line or shared-check unit. Precision TP/(TP+FP), recall TP/(TP+FN); undefined on zero denominator. |
| Safety | Unsafe count = actual auto-clear with ground-truth review requirement. Report unsafe/actual auto-clear and unsafe/ground-truth review-required; human resolutions are not auto-clear. |
| Traceability | Independently resolve source reference, validate supporting text/value or structured claim, then score localization separately. No page-only success; IoU >= 0.5 is secondary when boxes exist. |
| Operational | Analysis admission to accepted outcome/failure in ms: mean, nearest-rank p50/p95 and sample count; intake-to-terminal duration retained privately. Retry counts separate from initial attempts. Structured-output validity and isolation each use explicitly enumerated execution populations. |

Deduplicate shared checks by execution/path/snapshot/PO-line/check type. Count case-level exception participation separately. Partition every planned execution into completed, extraction_failed, processing_failed or abstained; budget-unexecuted work is abstained with a private reason. Latency timeouts remain censored failures, not successful durations; retain deadline duration and completion/failure populations so percentiles cannot imply successful completion. Pair agreement compares the two actual representations and never substitutes for truth.

### 6. Preserve evaluation-v1 compatibility and publication truth

Build aggregates with existing path/stage/suite/category enums, bounded exact decimal strings and explicit measured/unmeasured/undefined values. Stages aggregate correction, duplicate_rejection and issue_resolution observations while the private ledger preserves exact step and setup identities. Setup analyses remain in execution totals, separate from unique cohort counts. Keep schema keys unique: select one counting unit per metric/category/scope and retain additional diagnostics privately rather than emit colliding keys.

Unsafe counts and TP/FP/FN are recoverable from published ratio numerators/denominators and retained private score tables; the schema permits count statistics only for retries. Do not add unsupported count metrics. Do not substitute cohort totals for optional batch slices. A cohort may use multiple actual path/replay batches: aggregate `batches` denotes unique logical cohort batches; omit batch slices unless they describe exactly one actual batch with truthful scope.

evaluation-v1 has no free-form incomplete-run limitation. Retain incomplete run reports privately and refuse independent publication until planned coverage is complete; development/compromised diagnostics may be exported only if existing enums describe them truthfully. A complete run with failed executions can publish measured failures. Export only allowlisted fields, validate with `Report`, enforce byte bounds and leakage scans, and use `database.publish_evaluation` without administrative credentials. Rebuilding aggregates reuses stable report identity/time fields. Read back through organization APIs and inspect the existing Evaluation workspace without changing its layout.

## Risks / Trade-offs

- Held-out debugging contaminates independence -> implement and rehearse entirely on development/disposable fixtures; owner records exposure and retires compromised versions before tuning.
- Public schema is narrower than private evidence -> retain detailed step/metric populations privately and publish only truthful supported aggregates; schema expansion requires a separate plan.
- Host evaluator necessarily sees labels -> process/container separation, narrow broker payloads and canary checks bound runtime isolation; they do not prove all future deployments.
- Eighteen cases are dependent known scenarios -> disclose families, batches, sample sizes and no production or unseen-layout generalization.
- Provider cost and availability are external -> explicit owner settings, conservative reservations, bounded retries and retained interrupted-run state.
- Current interfaces differ from historical fixture examples -> test the explicit identity/version/vocabulary adapter against current APIs using development fixtures; record unsupported steps rather than changing their expected answers.

## Migration Plan

No production schema migration is planned. Install only evaluator tooling dependencies when needed, then run unit/disposable integration checks and development rehearsal. Confirm explicit existing service migrations including 059's `app_0031` and publisher bootstrap are deployed; verify 059 review readiness. The owner verifies the seal, supplies execution settings and launches the frozen real run outside agent development. Publish sanitized aggregates, verify authorized API/UI readback and record measurement limitations in the task. If execution is unavailable, leave real-run tasks pending and do not claim story completion. Rollback stops/removes only harness-owned resources; retain private evidence and existing immutable publications. No automatic deletion of the real cohort or publication history.

## Open Questions

- The owner supplies exact provider/model choices, spending ceiling and environment capacity at run preparation. These are validated run inputs; their absence blocks real dispatch but not harness implementation.
- Owner attestation of continued cohort independence and backup availability is recorded before the real run; the public commitment alone cannot establish these facts.

### Approved supplier-confirmation limitation

Development AS08 asks for supplier confirmation while the invoice supplier ID is absent. The current correction compatibility predicate requires a non-null invoice ID equal to the supplier target ID, so discovery marks the declared target ineligible. AS09 depends on AS08; public held-out templates contain the same operation. The owner approved option 1: retain AS08/AS09 as unavailable during development with reason `supplier_confirmation_required`. Preserve their planned identities and AS09 execution as an abstention. Do not bypass discovery, alter the sealed plan, or modify production confirmation policy inside the evaluator. Genuine held-out acceptance stays pending the missing production capability.

The controlled SDK misread is also subject to unchanged production source-support validation. Unsupported text may produce a failed extraction rather than the older fixture's assumed accepted misread. Correction/rerun observations must preserve that difference; execution completion does not imply the authored auto-clear occurred.
