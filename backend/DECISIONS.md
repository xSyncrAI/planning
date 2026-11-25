# Owner decisions (040)

The application API records reconciliation decisions only for current owners.
General reviewer write membership does not grant this authority. Decisions never
execute payment or reserve receipt quantities. Request-more is a local recorded
request; it sends no email.

Case routes under `/api/v1/organizations/{organization_id}/cases/{case_id}`:

- `GET /decision-context`: owner-only, version-bound issue context; `limit` defaults
  to 25 and is at most 100. Aggregate blockers cover the whole accepted analysis,
  including scopes not present on the page. Context is advisory, rechecked at commit.
- `POST /decisions`: protected owner mutation with expected case version,
  idempotency key, kind (`resolve`, `reject`, `request_more`), rationale (12–4096
  trimmed characters), authority basis (1–4096), explicit issue/observation pairs
  (at most 100), and optional provenance IDs (at most 32). Bodies are at most 64 KiB.
- `GET /decisions` and `GET /decisions/{decision_id}`: immutable command receipts
  under organization read authority. Read the case separately for current state.
  Existing pre-040 decisions retain their original case-history/rationale links;
  the decision reads explicitly report receipt unavailability instead of inventing commit snapshots.

Resolve requires current accepted analysis and selected, certain business issues.
A price resolution leaves unselected quantity discrepancies open. Required input,
unsupported and processing gates cannot be overridden. Only a complete current
set of satisfied checks and applicable dispositions yields `human_resolved`.
Rejection is authoritative even with stale analysis and preserves originals.
It advances batch context and marks non-rejected peers stale, requiring explicit
fresh analysis; no peer is silently resolved. Request-more preserves freshness
and outcome and is available to an open awaiting-review case, including one whose
analysis has become stale. A rejected case accepts only exact committed retries.

Exact same-key/same-payload retries return the original receipt even after later
case advancement. A changed body conflicts; a new key with a stale version
conflicts. Actor and organization come from current server authority. Scope and
evidence lists are canonical sets for fingerprinting; duplicates are invalid.

## Semantic resolution basis

`decision-scope-v1` compares check type/scope and stable subject, exact compared
values, category, tolerance, codes, complete participants, rule definition hash
and rule version. Provenance is recursively expanded to source citation, value,
kind and correction/confirmation authority plus parents, sorted independently of
node IDs. Source identity, content hash, raw text and location remain material.
Run/check/node IDs and explanation rendering do not carry resolution authority.
The immutable issue retains its first-seen category; the selected current
observation determines eligibility and the category shown in check/explanation
inspection. A later business discrepancy is not vetoed by an earlier input issue.
Missing/cyclic lineage, depth above 128, missing rules or empty provenance fail
closed. A changed scope requires renewed review; temporary uncertainty suspends
applicability while retaining historical authority for a restored identical scope.

## Deployment and verification

Explicitly deploy application migration `app_0028` with the normal private database
profile and compatible API. Startup never migrates. The app role receives only
narrow function execution and tenant reads, never general decision-table writes.
The helper owner uses fixed search paths and server-derived owner context.

Disable decision exposure before rollback. Retained environments preserve all
receipts and audit history and use forward repair. Downgrade/re-upgrade is only for
empty harness-owned disposable databases; populated decision receipts block it.

From the repository root:

```bash
backend/.venv/bin/python -m pytest backend/tests/test_decision_models.py backend/tests/test_decision_policy.py -q
PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_decisions
```

The second command creates and cleans up its own disposable PostgreSQL and local
workflow processes. It never accepts a retained target or uses paid providers.
See [040 evidence](../tasks/xSyncrAI-040.md) for executed checks and remaining work.

## Recorded run applicability (041)

Explicit app_0029 adds immutable acceptance observations through an AFTER INSERT trigger on the canonical `analysis_accepted` event. The trigger runs inside existing fenced promotion, after normalized observations and effective outcome calculation. Any observation write failure rolls back acceptance, result effects and the event together. Exact promotion retries retain the original observation. Both partial and complete retained resolutions use 040's canonical semantic basis and eligibility; input/unsupported blockers and rejection guards remain unchanged.

Run history reports acceptance-time applicability separately from current applicability and original committed decision receipts. Multiple matching decisions retain their own identities. Missing legacy acceptance observations remain unknown and GET never backfills from today's decisions. Populated observation history requires forward repair; disable new routes for rollback and retain records. The [041 history API](CASES.md#revision-and-run-history-041) gives bounded inspection and deployment details.
