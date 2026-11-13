# Design

## Context

See [proposal](proposal.md) for motivation and [requirements](specs/case-inspection/spec.md) for behavior. Existing `app.cases`, revision/line, evidence-link, accepted-result/check and event tables provide persistent identities. `backend/src/apis/intake_collections.py` demonstrates OwnerRouter reads and response whitelisting; `src/intake_collections.py` provides keyset collection patterns. Shared `CaseState` and `CheckObservation` already constrain state semantics. 024/027 deliberately stop before cases. Dependencies 008/013/024/026 have delivered foundations with review obligations preserved.

## Goals / Non-Goals

**Goals:** Consistent tenant-authorized projections over persistent business records, suitable for the mock queue/detail consumers and future writers.

**Non-Goals:** Model calls, frontend screens, case materialization, matching/rules, corrections, decisions or dispatch. No production fixtures or automatic schema migration at startup.

## Decisions

1. **Explicit lifecycle boundary.** GET never materializes cases. 038 will own initial case/line/revision publication from finalized included normalized evidence in its explicit Start analysis transaction. Document this downstream obligation without editing 038's backlog record or claiming its acceptance. Alternative creation during normalization/finalization would contradict their maintained contracts. Test-only database fixtures make read acceptance independent of the future producer.

2. **Organization-explicit routes.** Use `/api/v1/organizations/{organization_id}/cases` and `/{case_id}` beneath that prefix, consistent with current intake APIs rather than the architecture's illustrative unscoped paths. Adopt OwnerRouter and existing transaction-bound read permissions/RLS; whitelist response models. Unknown/foreign case IDs return the same 404; follow established 401/403 policy for session/membership failures and 503 for capability/database unavailability. No request-supplied tenant claim grants authority.

3. **Bounded projections.** List returns `items,next_cursor`, default 25/max 100, descending `(created_at,id)` ordering. Validate singleton query keys: `limit,cursor,status,type,supplier_id,batch_id,q`. `q` is bounded to 200 characters and uses literal substring matching of invoice number, supplier name/reference and PO number; escape SQL wildcard characters. Supplier filter compares exact source supplier identifier, not an inferred confirmed identity. Missing identifiers do not match it. Status is a documented projection of canonical outcomes plus an awaiting-information substatus from persisted decisions; no processing-to-outcome shortcut. Type filters match any accepted check issue category/code mapped to documented queue categories, not only a single primary issue. Stale observations remain historical and do not satisfy current type filters. Publish exact enums and mapping examples in the candidate contract.

4. **Cursor semantics.** Reuse the existing cursor infrastructure where compatible, binding version, organization, normalized filters, collection identity and ordering key. Reject malformed/oversized/incompatible cursors. No total-count promise or cross-request snapshot guarantee; mutable state can move cases into/out of filters. Fixed order and tie-breakers avoid offset drift; insertions newer than the cursor are visible on refresh. Query with EXISTS for checks/links to avoid join fan-out.

5. **Detail and continuation.** Detail includes scalar case/invoice/state/accepted-analysis metadata plus initial pages of lines, accepted checks, evidence links and case history. Add `/{case_id}/lines`, `/checks`, `/evidence`, `/history` under the case prefix for independent continuation, default 25/max 100. Bind cursors to case and relevant revision/accepted-result identity; changed identities return 409 `version_conflict` and require a fresh detail read. Use immutable per-collection ordering keys with identity tie-breakers; history ascends `(created_at,id)`. Read detail in a consistent transaction snapshot so headers, accepted result and collection heads agree. Paginate nested check participations/citations via scoped continuation rather than embedding unlimited arrays; contract sizes and maximum-response tests must cover these nested structures.

6. **Reuse semantic boundaries.** Derive state through shared contract semantics, including rejection precedence, stale null outcome and unchanged failed rerun. Keep input revision, concurrency version and analysis identity distinct. Use decimal strings and nullable discrepancy/exposure, never calculate reconciliation rules in the API. Evidence links reference existing content/provenance APIs; original access still performs current validation/integrity checks. Unknown historical values stay null; events and explanations come only from persisted data. No labels, private keys/paths or raw audit metadata pass through.

7. **Contract and database integration.** Export additive candidate contracts using the existing release tooling; preserve published releases, regenerate consumer snapshots and run compatibility checks. Existing tables should suffice; use only narrowly scoped new indexes/grants if real query plans or missing read privileges justify a forward migration. Do not modify frozen historical migrations. Real restricted-role PostgreSQL acceptance is mandatory; SQLite or mocked authorization is insufficient.

## Risks / Trade-offs

- Empty production queues until 038 delivers its producer -> document this explicitly; seed only disposable synthetic verification databases.
- Contract width and large evidence/checks -> bounded independent collections, capped text/excerpt representations with links to exact existing provenance fragments, and serialized response size tests.
- State drift during pagination -> bind revision/result cursors and document live-list semantics; never claim an organization-wide frozen snapshot.
- Mock terminology differs from canonical state values -> publish explicit mappings; preserve unknowns and distinguish awaiting information from closure. Mock search, amount/exposure, sources and history inform reads; mutation interactions stay in 037/040/041 and UI delivery in its own story.
- Existing dependency review remains pending -> downstream endpoint tests supply new evidence without marking those stories Done.

## Migration Plan

Implement and verify on disposable PostgreSQL with current migrations and restricted roles. If needed, add an explicit forward index/grant migration with populated upgrade and guarded rollback verification; no persistent environment is migrated by this plan. Deploy the backend and matching additive contract candidate. Roll back the route release independently of stored cases; retain business data and historical contracts. Update backend setup/API documentation and architecture route/lifecycle notes during implementation. No new infrastructure, model credentials or paid calls are required.
