# Design

## Context

See [proposal](proposal.md) for motivation and [inspection delta](specs/case-inspection/spec.md) for behavior. This design is needed because historical projections span current inspection, immutable snapshots, result acceptance and decision authority.

Observed baseline:

- `backend/src/apis/case_corrections.py` already serves `/revisions/{revision_id}`, `/lines` and `/evidence`, plus correction operation/rationale history. These reads can inspect known prior revisions; the missing capability is revision discovery. Historical membership can be explicitly unknown. Existing continuations are bound to current case revision/version.
- `backend/src/apis/analysis.py`, `analysis_requests.py` and `analysis_models.py` expose case readiness/submission and known submission request/execution metadata. They lack a case-wide retained-run index. Logical request UUIDs already exist; worker attempts are separate.
- `case_inspection.py` and `business_inspection.py` select checks, citations and explanations from the case's current accepted result. Their fragment URLs cannot serve arbitrary historical results; changing a UUID alone would still bind to current state.
- `app_0028` stores immutable decision receipts and `decision_resolution_bases`. `decision_evaluation` compares semantic bases against a specified result using decisions available now. Promotion records effective outcome in `analysis_accepted` events but does not retain a complete acceptance-time per-resolution applicability observation. Evaluating an old result today is not proof of applicability at its acceptance time.
- 072 PDF requests freeze unknown input values and later adopt a separate interpretation. Historical values must select the run's retained interpretation and correction overlay rather than today's PDF projection.
- 037, 038 and 039 are Done; 040 is In Review with implemented app_0028 interfaces and deterministic persisted acceptance evidence. The active 058 changes own browser activity/correction/rerun flows, not this API expansion.

## Goals / Non-Goals

**Goals:** Add historical selectors and discovery without changing current read semantics; retain exact values and attributable decisions; expose recorded acceptance effects separately from current authority; verify existing correction/rerun/result fencing together.

**Non-Goals:** New mutation commands, automatic reruns, arbitrary uploads, batch reopening, reference-master edits, client intake, browser viewers, directory/name lookup, new reconciliation rules or provider calls. Input revision, case concurrency, shared context, request and execution attempt remain distinct. No speculative migration or contract version number is reserved in planning.

## Decisions

### 1. Reuse commands and revision detail; add case-wide discovery

All proposed routes are relative to `/api/v1/organizations/{organization_id}/cases/{case_id}`:

| Route | Read contract |
| --- | --- |
| `GET /revisions` | Revision identity/number, recording time/known actor, membership quality, current-input marker and existing detail/line/evidence URLs |
| `GET /runs` | One row per retained application request: submission, input revision, shared snapshot/context, public configuration, safe processing/import status, result availability, active and accepted markers |
| `GET /runs/{request_id}` | Selected immutable request metadata, result identity/availability, safe execution state, links to inputs, findings and decisions, plus separately labeled current-case context |
| `GET /runs/{request_id}/inputs` | Bounded header projection and links to stable lines, effective evidence and run-specific interpretation/provenance |
| `GET /runs/{request_id}/inputs/{lines,evidence}` | Independently bounded pinned input/evidence collections |
| `GET /runs/{request_id}/{checks,explanation,citations,participations}` | Selected-result collections with historical/current labeling and availability context |
| `GET /runs/{request_id}/decisions` | Bounded resolution applicability observations at acceptance and separately evaluated applicability now; existing immutable decision receipt links |
| `GET /runs/{request_id}/values/{kind}/{value_id}` | Run-scoped exact value/text fragments; `kind` is a closed allowlist for inputs, checks, shared findings, explanations and citations |

Expose existing correction/decision collections through links rather than copying receipts into every run. Initial revisions are discoverable even without a correction command. Run identity is the request UUID, not a fabricated run counter. Do not change existing `Detail`, `/revisions/{revision_id}`, current `/checks` or submission contracts. Alternative: replace current inspection with a mode selector. Rejected because it risks existing 057/058 consumers and current-result authorization assumptions.

### 2. Project immutable content under explicit request/result scope

Create a dedicated history service/model boundary and resolve every selector through organization + case + request + result ownership. Reuse whitelisted projection helpers with an explicit historical context; never reuse current-result fallback queries unchanged. Freeze input metadata from the retained snapshot/envelope and reference immutable revision detail. Run input reads must show what execution actually received, not later effective values or mutable source interpretations.

Use retained normalized checks/explanations when present. Supported valid historical results that were stored but never promoted still need inspection: project their verified retained result and frozen envelope through a bounded, pure read mapper using the recorded transport/mapping version. It performs no promotion, model call, business rerun or backfill. For supported valid results, missing normalized rows are not an excuse for empty findings. Legacy unsupported or invalid result formats expose metadata with an explicit `unsupported` or `invalid` availability reason. Pending/failed runs with no result use `not_produced`. Missing required storage or corrupt ownership/fingerprints fail with safe 503 rather than being mislabeled as unsupported.

For PDF runs, distinguish submitted raw revision, retained extracted interpretation and effective owner correction overlay used by that run. Never bind history to the case's current preparation/extraction record. Preserve exact decimal strings, nulls, classification and source locations. Shared findings use the run's snapshot and explicit participants; no new discrepancy aggregation is introduced.

Alternative: return raw snapshot/result JSON. Rejected because it leaks internal transport fields, lacks stable contracts and can be unbounded. Alternative: recompute old results from current evidence. Rejected because that changes historical meaning and may spend provider budget.

### 3. Record acceptance applicability without changing resolution policy

Use 040's `decision-scope-v1` equivalence and current application outcome policy. Add an append-only acceptance observation header keyed by organization/case/request/result with recorded acceptance event, evaluator/basis versions, accepted outcome and completeness marker. Add child rows keyed by observation, decision and issue/observation identity for applicable and inapplicable retained resolution scopes with bounded safe reason codes. A header with zero children means a known empty set; absence means historical acceptance applicability is unknown.

The acceptance transaction records these observations using the same decision set and evaluated bases that establish the accepted outcome, under existing batch-first/case-order locking and promotion fencing. Include partial resolutions even when other blockers prevent closure. Exact repeated promotion must reuse the same observations and event. A failed or obsolete promotion cannot publish an acceptance observation. Do not weaken unsupported/input blockers, duplicate authority, rejection or current-version rules. Observation writes failure rolls back acceptance as a whole.

Historical reads expose three distinct facts: original decision receipt/committed state; recorded acceptance applicability; and applicability to the current accepted analysis in the read snapshot. The last uses the canonical evaluator under a narrowly authorized read helper and is bound to current case version/result/freshness. Stale current analysis cannot imply current closure authority. All matching decision IDs remain attributable; list entries must not pretend one arbitrary matching decision was the sole authority. Request-more and rejection retain their receipt/history semantics and are not treated as semantic issue resolutions.

Do not backfill old acceptance observations using today's decision set. Historical semantic comparisons can be shown only as explicitly derived comparisons, not as recorded acceptance facts. The default legacy representation is unknown. Alternative: infer acceptance decisions solely by timestamp. Rejected because timestamp ordering does not prove transaction visibility or the precise authority used.

### 4. Bind pages to a consistent read snapshot

Reuse `OwnerRouter` organization read authorization for owner/reviewer/viewer and repeatable-read transactions. Mutations remain owner-only with existing Origin/CSRF/idempotency guards. Reads and receipt links never confer authority. Unknown/foreign case/run/result IDs use indistinguishable 404 behavior; membership denial stays 401/403. Reauthorize each page and fragment; source retrieval separately rechecks security and integrity.

Defaults match existing inspection: limit 25, maximum 100; opaque cursors at most 4096 characters; response cap 1 MiB; exact text/JSON fragments at most 4096 Unicode code points. Include a `next_url` when continuation exists and explicit incomplete/availability markers. Reject unknown/duplicate parameters and invalid cursor scope with 422; identity drift with 409 `version_conflict`; unsafe required projections with 503. Responses use correlation and `Cache-Control: no-store`.

Revision order is numeric revision then UUID ascending; runs use created_at/UUID ascending. Revision/run discovery cursors retain a first-page high-water boundary and the observed current case version. New case state invalidates that discovery view explicitly. Run immutable-content continuations bind request/result/fingerprint/collection; if a pending run gains a result or its availability changes, require refresh rather than mixing projections. Current applicability and mutable status are clearly labeled observations and case-version bound. Legacy revision detail cursors retain their existing behavior. Do not promise cross-request frozen organization snapshots.

Use indexed organization/case/request lookups and bounded SQL keyset pages. Projection parsing is limited by existing admitted snapshot/result caps; do not parse arbitrary unbounded JSON. Exact large values use scoped fragments, not silent truncation. Exclude raw envelopes, private settings, credentials, reserved evaluation keys, provider bodies and private storage identifiers at every depth.

### 5. Preserve the finalized-evidence boundary

The accepted recommendation reuses 037 link operations to associate eligible already-included supplier/PO/PO-line/receipt/email evidence. Material association changes append a revision and invalidate non-rejected batch peers; explicit 038 case rerun creates a new request against the latest shared context. The rerun does not silently rerun peers. Same-key replay and semantic no-op do not create history duplicates. Changed semantic scope requires renewed review; unchanged applicable scopes retain authority only as determined by 040.

Finalized membership remains closed. Later documents require a separately proposed batch-amendment lifecycle; this change does not satisfy that future expansion. The architecture's general future new-receipt scenario remains intact, but no upload bypass is added here. The mock's separate input/run identities and Case history guide the API handoff; its immediate Save & rerun/clearance remains simulated and 058 owns browser integration.

## Risks / Trade-offs

- Historical result formats vary -> version-aware read mapping and explicit availability, with supported unpromoted-result fixtures and V2/V3/V4 coverage.
- Current decision sets can misrepresent past authority -> durable acceptance observations for future acceptances, explicit unknown legacy state and separate current comparison.
- New acceptance writes can disturb 040/050/072 guards -> one forward migration, preserve the existing fenced transaction, verify rejection/correction races and failure rollback against real restricted logins.
- Wide provenance or shared-context graphs can exceed page budgets -> bounded collections/fragments, input/result size caps and no unbounded embedded participant lists.
- 040 remains In Review -> verify actual app_0028 interfaces and retain its independent review/deployment obligations; stop only for a concrete incompatible interface.
- Active 058 plans include stale statements that 040 is To Do -> treat their historical scope statements as context; do not edit their artifacts or claim their completion.

## Migration Plan

1. Verify concrete 037/038/039/040 interfaces and current migration head. Add the next forward application migration for immutable acceptance observations, tenant RLS, ownership constraints, indexes and narrowly scoped helper permissions. Never rewrite app_0028 or populate inferred historical acceptance facts.
2. Extend acceptance publication atomically and add the read-only history service/routes. Preserve historical envelopes, evidence, receipts and existing response contracts. Missing new capability returns safe unavailability; ordinary startup never migrates.
3. Publish an additive versioned contract candidate using the repository comparator, exact success/error examples and synchronized frontend/workflow consumer snapshots. Allocate version at implementation from the then-current release. Review remains explicit; publication is not acceptance.
4. Verify populated adoption, empty migration round trips, populated downgrade refusal, immutable prior fingerprints, RLS/grants and deterministic real HTTP workflow acceptance on harness-owned disposable PostgreSQL. Never migrate a retained developer/demo target as part of acceptance.
5. Deploy schema explicitly before compatible API/sync acceptance code against an authorized named target. For rollback, disable new history exposure and use forward repair while retaining observations; never drop retained history. Record any capability compatibility limits for older API/sync processes.

## Open Questions

No blocking product questions remain within this boundary. Exact additive release number and next migration identifier are allocated at apply time from current repository state; this does not change the approach or acceptance.
