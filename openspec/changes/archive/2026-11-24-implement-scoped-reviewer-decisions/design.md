# Design

## Context

See [proposal](proposal.md) and [decision requirements](specs/evidence-case-storage/spec.md). The user confirmed owner-only authority on November 24, 2026. Backlog 036/037 are Done; 040 remains To Do. This design is required because authorization, database privileges, result promotion, scoped history and concurrency cross module boundaries.

Observed foundations:

- `backend/src/authorization.py` provides session/CSRF-protected transaction-scoped business access, with general writes allowed to owner/reviewer. `case_corrections.py` narrows mutation to owners and checks durable retries before fresh-version validation.
- `app_0001` defines immutable `case_decisions`, `decision_scopes`, `decision_evidence` and linked `case_events`. `app_0002` grants app-role read access and its scope trigger accepts only business-category `resolve` rows. These tables alone do not implement decision mutation.
- `app_0018` creates issues/observations from accepted checks. Its observation fingerprint hashes the whole result check, including run identifiers, so it is not sufficient for semantic reuse. Shared PO-line checks have per-case projections.
- Business promotion (subsequently replaced by migrations, including PDF support) fences case version, rejection and decisions newer than submission. `app_0017` freezes attributable rejection evidence into future registries. The latest installed function definitions, including v4, must be preserved when extending them.
- Case inspection already derives rejection precedence, awaiting-information from the latest decision and history rationale fragments. It does not expose a complete decision command/eligibility contract. Active 058 changes own correction, history and rerun browser flows.

## Goals / Non-Goals

**Goals:** One application-owned decision evaluator shared by eligibility and commit, exact retries, narrow database authority, and consistent effective case state across detail, queue and summaries. Preserve analysis observations as facts and apply reviewer dispositions separately.

**Non-Goals:** Reviewer-role mutation, business-rule configuration, grouping, automatic emails, payment, browser decision controls, arbitrary evidence uploads or the general rerun/history API expansion of 041. Supporting applicability of decisions during existing result acceptance is necessary in 040; adding new rerun commands is not.

## Decisions

### 1. Explicit bounded contracts alongside existing case routes

Use `/api/v1/organizations/{organization_id}/cases/{case_id}` with:

- `GET /decision-context`: owner-only, version-bound paginated context (default 25, maximum 100). Return accepted result/revision/context identity, freshness, action availability, safe blocker reasons and stable issue/current observation IDs. A scope page never claims that omitted blockers are absent; aggregate eligibility covers the whole case. Context cursors bind organization, case and version and conflict after changes.
- `POST /decisions`: owner-only protected write with `kind`, `expected_case_version`, `idempotency_key`, `rationale`, `authority_basis`, `scopes` containing issue/observation pairs, and optional existing `provenance_ids`.
- `GET /decisions` and `GET /decisions/{decision_id}`: existing organization read authority, bounded pagination and immutable receipt details. Reuse existing history links; expose longer bounded text through the existing fragment mechanism where appropriate.

Use strict bodies with no caller-supplied actor/organization/outcome. Follow existing string revisions and UUID conventions; proposed limits: 64 KiB body, 12–4096 trimmed rationale characters (matching the mock minimum and rejection registry maximum), 1–4096 authority-basis characters, 128-character idempotency key, 100 distinct scopes and 32 distinct provenance IDs. Resolve requires at least one scope; reject requires none and is case-wide; request_more accepts zero or more explicitly targeted current observations. Reject/request_more accept an empty evidence list so missing information does not make those actions impossible. Resolution requires a documented authority basis; evidence references, when supplied, must be currently readable and relevant to that case/scope. Authority basis is an attributable owner assertion, not AI approval or payment authority.

Successful POST returns 200 with the same immutable receipt on first commit and replay: decision ID, actor ID, kind, rationale/basis, scope/evidence references, commit time, expected/resulting case versions and resulting case-state snapshot. Fresh detail must be read separately. Use existing safe 401/403/404/409/422/503 envelopes; distinguish version_conflict, idempotency_conflict, stale_analysis, invalid_decision_scope, decision_blocked and case_not_editable. Export examples/OpenAPI as the next contract candidate without silently declaring deployment approval.

Alternative: a single unscoped case approval. Rejected because it loses per-issue meaning and lets a price resolution hide quantity blockers. UI-only eligibility is insufficient because conditions race.

### 2. Narrow database publication with durable receipts

Add the next explicit application migration with restricted owner-authorized lock/publish capabilities following 037. The app role must not receive broad INSERT/UPDATE access to decision or case tables. Harden SECURITY DEFINER search paths, revoke PUBLIC execution, validate organization membership and owner role within the database transaction, and preserve RLS/append-only enforcement.

Persist receipt and command fingerprint with a unique organization/case/key identity, linked to the existing decision. Persist request_more target observations in a separate append-only target relation; retain `decision_scopes` exclusively for actual business resolution effects. This avoids weakening the existing resolution-only trigger. The trigger evaluates the selected observation's certain business classification; the issue's immutable first-seen category cannot authorize or veto a later observation. Case check/explanation reads use the same current-observation classification with explicit legacy fallback. Case-wide rejection needs no issue scopes. Existing immutable decisions need no fabricated receipt backfill; legacy rows remain readable with explicit legacy receipt availability.

Canonicalize the validated body (sort unique scope/evidence sets) before fingerprinting. Within a transaction, obtain locks in the same batch-before-case order as analysis/correction publication, check current authority, and read the committed key. Equal fingerprints return the original receipt before checking current version or terminal state; changed fingerprints conflict. A fresh command validates case version and action eligibility, inserts decision/targets/scopes/evidence/receipt, increments case version exactly once and appends one history event. Input revision is unchanged. Fault injection must prove rollback at each publication boundary.

Alternative: reconstruct a retry response from current case state. Rejected because it changes the meaning of an earlier successful command and can misreport later edits.

### 3. Effective outcome from complete current checks and scoped dispositions

Resolve is available only for a current accepted result on an awaiting-review case. Validate every selected observation against that result and the case, with category business, completed detection and certain scope. Refuse duplicates, outdated IDs and non-business gates atomically. Already-applicable resolved scopes are not fresh resolution targets; exact retries remain valid.

Compute remaining blockers from the complete required accepted check set and policy coverage, not just listed issues, the selected page or an AI summary. Satisfied current resolutions discharge only their own business discrepancy. All required input, unsupported, processing, uncertainty and unselected business blockers remain. Partial resolution is a successful decision with awaiting_review; only a complete clear set yields human_resolved. Update the case's effective/last accepted outcome consistently with existing state models without altering the accepted analysis payload or original failed checks. Queue, summary and detail must agree.

Reject is allowed for non-rejected cases at current case version, including stale/pending analysis. Set authoritative rejection with the decision timestamp, preserve prior accepted outcome/history and fence late results. Request_more is allowed only on an otherwise awaiting-review or stale case whose last accepted outcome was awaiting_review; it does not turn pending/closed cases into review cases. It changes neither input revision nor accepted analysis freshness/outcome. It records local awaiting-information intent, including targeted input issues, without external delivery. Reject and resolve are unavailable on already rejected cases except exact authorized retries.

### 4. Semantic resolution matching separate from run identity

Keep stable issue identity and append per-run observations. Add a versioned resolution-basis representation/fingerprint alongside existing full check fingerprints. Normalize semantic check type/scope, stable application case/line/reference identities, material compared values, category/codes, relevant source/correction lineage, policy/rule version and complete candidate/participation membership. Exclude request/result/check/provenance-node UUIDs, timestamps and presentation/model explanation text that change solely because a run repeats. Resolve derived provenance to stable evidence lineage rather than dropping evidence identity. Do not use current raw whole-check hashes as a shortcut.

At acceptance and inspection, compare current certain semantic basis with the historical scoped resolution's basis. Identical material scope can reuse the resolution; changed evidence, rule or membership needs renewed review. Temporary uncertainty suspends applicability but never deletes the original decision. Fail closed on legacy observations with no provable semantic basis. No historical immutable observation is rewritten. Existing accepted results can have basis computed from retained payload/lineage or a new sidecar, with unprovable cases requiring analysis before resolution.

Alternative: invalidate every resolution on any run or reuse by issue ID alone. The former violates unchanged-scope continuity; the latter carries authority across changed evidence.

### 5. Duplicate rejection changes future context explicitly

Rejecting a record does not remove it from evidence or mutate frozen registries. Advance the batch context generation and stale affected non-rejected peer analyses conservatively, using the existing context/version fencing patterns; retain old results and decisions. Future existing analysis requests freeze attributable rejection through the current registry contract. The retained duplicate therefore needs a fresh result containing that rejection authority and an explicit owner resolve; every competing erroneous candidate must be rejected and candidate membership must be certain. Rejection alone never auto-clears a peer.

Conservative batch invalidation may require extra reruns, but avoids selectively missing cumulative quantity/duplicate dependencies. Existing analysis APIs perform those explicit reruns; no new rerun UI is added here. A resolution of one shared quantity projection does not update other cases or reserve any quantities.

### 6. Mock and story boundaries

Reference the mock Review workspace Resolve exception, Request information, Reject, duplicate comparison and Case history flows. Their behaviors become real API acceptance scenarios here. The mock's Save & next navigation and dialogs are implemented later under 058. Reject-first duplicate behavior must use the immutable-context rerun described above rather than the mock's immediate browser-state shortcut. The product already requires reevaluation after changed context; this is persistence behavior, not a new automatic-clear interaction.

## Risks / Trade-offs

- Semantic basis omissions could reuse unsafe authority → version the canonical representation and test material value, lineage, candidate and rule changes independently, including unchanged reruns with new IDs.
- Rejecting one invoice affects shared context → serialize with submission/promotion, stale peers conservatively and verify real duplicate/quantity acceptance.
- Old function replacements could regress PDF/live-matching imports → extend latest definitions and verify v2/v3/v4 paths without paid providers.
- Context responses can race → bind pagination to case version and re-evaluate all conditions at commit.
- Authority assertions cannot establish external business policy → retain actor/basis/evidence, prohibit non-business overrides and keep synthetic reconciliation separate from payment.

## Migration Plan

1. Add an explicit numbered migration, downgrade/catalog expectations and least-privilege verification using the repository migration tooling. Do not edit applied migrations or automatically migrate startup.
2. Deploy the database capability and compatible API/contract candidate together. Existing read routes and immutable history remain supported; no frontend changes are required.
3. Run disposable-database authorization, atomicity, concurrency, replay and real owner pipeline acceptance before recording delivery. No paid provider is necessary.
4. Roll back application exposure first. A destructive schema downgrade is limited to disposable development verification; retained environments preserve recorded decisions/receipts and use a forward fix. Never delete audit history to roll back behavior.

## Open Questions

No blocking product questions remain. Exact migration number and next contract version are selected from the current head during apply; this plan does not reserve them or assert implementation acceptance.
