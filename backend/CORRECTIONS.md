# Owner case corrections (037)

Explicitly deploy `app_0013` using the [database guide](../database/README.md). Startup never migrates. Initial case creation remains 038; acceptance uses disposable persisted synthetic cases.

The current review candidate is **8.0.0**. Its [migration note](contracts/migration-plans/8.0.0.md) explains the required-header/detail-query metadata correction relative to the preserved intermediate 7.4.0 candidate. The capability is additive relative to 7.3.0.

`POST /api/v1/organizations/{organization_id}/cases/{case_id}/corrections` requires a current owner session, trusted Origin and X-CSRF-Token. Reviewers/viewers/client sessions cannot write. Publication reauthorizes after bounded body reception. JSON is limited to 128 KiB, 100 combined operations, 32 existing citation UUIDs per operation and a 1–4096 character rationale. Unknown keys, duplicate JSON members and conflicting targets return `422 validation_error`.

```json
{
  "expected_case_version": "1",
  "idempotency_key": "verify-po-1",
  "rationale": "Compared the synthetic invoice with its source evidence.",
  "fields": [{
    "field": "po_number",
    "replacement_raw": "PO-1045",
    "citation_ids": ["00000000-0000-4000-8000-000000000001"]
  }],
  "links": []
}
```

Replace IDs with authorized persisted case/evidence identities. Header allowlist: invoice_number, supplier_id, supplier_name, remit_to_address, po_number, invoice_date, currency, tax, shipping, discount, invoice_total. Line operations add stable line_id and allow line_number, po_line_number, item_code, quantity, unit, unit_price, line_amount. No line addition/deletion or reference-master editing. Omission means unchanged; explicit null records missingness. Empty strings and invalid replacements fail. Current fixture rules use USD, EA/BOX, strict dates, positive quantities/prices and nonnegative amounts. Decimals are strings; meaningful excess precision is rejected without rounding. Missing tax is not zero. Arithmetic discrepancies remain for analysis.

Link operations carry action (candidate/confirm/reject/remove), relation (supplier/po/po_line/receipt/email), target_id and citation_ids. PO-line/receipt require an existing line_id; supplier/PO/email are case-scoped. Reject/remove also require the current link_id. Targets and citations must be organization- and batch-scoped, included in finalized evidence, with current successful security and normalization authority. Confirmations require consistent supplier/PO/line/item references and unambiguous logical targets. Source reference edits alone never confirm a target. Superseded links and candidates remain inspectable; incompatible carried confirmations become candidates. Content access independently verifies current authority and original byte integrity under 025.

## Finding eligible field citations (14.0.0)

Use owner-only GET `/{case_id}/correction-sources?field=po_number` under the
organization's cases prefix. For line fields, also supply the stable `line_id`. The
response binds to the current revision and contains up to 100 original CSV cells,
in row order, with the source value (up to 1024 characters), document and citation
IDs. If more cells exist, `has_more` is true. An empty list means this route cannot
offer evidence for the target. Other records and unrelated columns are excluded.

A fresh field correction rechecks every citation against the case's original invoice
record, field/column, and source row for a line edit. A mismatched or unprovable
citation returns `422 validation_error`. This scope applies even when the same CSV
contains multiple invoices. Corrections require source lineage; the application
retains original inputs and matches the receipt for already-recorded retries before
checking the current version or citation policy. Pure link changes retain their
existing checks. See the [14.0.0 migration plan](contracts/releases/14.0.0/migration-plan.md).

## Atomic state and retries

The transaction locks the batch, then cases in stable UUID order. An identical organization/case/key command replays its original receipt before version comparison. Changed payload under that key returns `409 idempotency_conflict`; a new stale command returns `409 version_conflict`. New edits to rejected cases return `409 case_not_editable`. Replay requires current owner authority.

Material commands append a full immutable header/line revision, effective evidence membership, before/after correction records, actor/authority, rationale and original citation/correction lineage. The edited input revision advances once. Batch context generation and concurrency versions of every non-rejected batch case advance once; existing accepted analyses become stale. Rejected peers are unchanged, never-analyzed peers remain pending, and actual processing state is retained. Historical results/decisions are preserved; stale results cannot authorize closure. No-op receipts create no revision, context change or case event. Publication and peer invalidation commit or roll back together.

No analysis request, dispatch, result import, business resolution or clearance is created. 038/039 must freeze the corrected input revision plus `batches.context_generation` and fence result acceptance against both and current case version. Prior immutable snapshots remain unchanged. Clearance never authorizes payment.

## Bounded inspection

Under the case prefix, GET `/corrections` lists summaries; `/corrections/{command_id}` exposes metadata and operation/rationale links; `/corrections/{command_id}/operations` exposes before/after values and original/new provenance IDs; `/corrections/{command_id}/rationale` returns exact bounded text. GET `/revisions/{revision_id}` exposes the immutable header with independently traversable `/lines` and `/evidence` collections. Unprovable legacy historical membership is explicitly unknown.

Collections accept limit 1–100 (default 25) and version-bound opaque cursors. Current evidence reads use revision membership. Responses exclude credentials, private storage identifiers and labels; required persistence/capability absence returns `503 dependency_unavailable`.

The [Harbor Packaging walkthrough](../mocks/README.md#review-workflow-update-walkthrough) informs correction/history behavior. Its simulated Save & rerun/clearance and correction UI belong to later stories.

## Verification and rollout

Run `backend/.venv/bin/python -m database.verify_corrections` from the repository root. It creates/removes its own PostgreSQL Docker target and checks populated adoption, retries/no-ops, exact values, batch invalidation, links, history, authorization, concurrency and rollback. It accepts no reset target; failures and cleanup failures exit nonzero. Docker, local loopback access and the existing backend environment are required; model credentials and labels are unnecessary.

Deploy schema before routes/read projections. New case producers must explicitly publish a case_revision_link_sets marker and complete immutable case_revision_evidence_links membership, including empty sets. GETs never backfill. Migration snapshots known current legacy membership, leaves unprovable history unknown and initializes context generation from existing snapshots. Ordinary rollback disables routes and uses a forward corrective migration; populated correction history cannot be downgraded. Empty correction storage can exercise downgrade/re-upgrade only on harness-owned targets.

## Owner relationship target discovery (058)

Under the case prefix, GET `/link-targets` requires `relation` (`supplier`, `po`,
`po_line`, `receipt`, `email`); `po_line`/`receipt` require an existing `line_id`,
while case-level relations forbid it. Optional literal `q` is 1–200 Unicode
characters. `limit` defaults to 25 and is 1–100; use the returned `next_url`/cursor.
GET `/link-targets/{relation}/{target_id}/citations` pages direct provenance for
that target's eligible source document, with the same line rule. Excerpts are at
most 1024 code points and identify incompleteness, not exact full source values.

Both reads require current owner membership and return no-store, closed bounded
models. Context binds case version, input revision, shared batch generation,
relation and line; cursors also bind organization, case, search/limit and selected
target. Only currently usable evidence included in the same finalized batch is
offered. Compatibility/ambiguity use existing correction policy and remain advisory
until commit. Candidate selection does not confirm identity. A returned citation
or target grants no original-content access. Reads create no links, revisions,
runs or decisions. Unknown/duplicate queries fail safely; context drift requires
fresh selection. Existing current evidence/history reads remain available to
read-authorized roles; target discovery is owner-only.

The 058 browser now exposes all published field allowlists and one reviewed typed
relationship operation at a time. It does not change correction mutation policy,
line identity, supplier/PO masters, document-content authority or rerun behavior.
The shared writer freezes command bytes/key for explicit uncertain retries and
validates the correction receipt before showing success. Tab-memory foreground
recovery is authority-scoped; no automatic replay is permitted. Contract candidate
21.1.1 adds bounded discovery examples (including safe denial/conflict/unavailable
responses) and immutable deployment/rollback notes; prior candidates are retained.
