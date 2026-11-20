# Integrated application business pipeline (050)

The `durable-business-v2` / `application-source-v2` executor consumes an immutable
owner CSV/EML envelope and runs the delivered extraction, exact-first matching,
reconciliation and grounded explanation stages. It makes zero provider calls;
model/prompt versions are null. Its output is advisory: only the application's
current-authority policy can accept a reconciliation outcome. No payment is
permitted. PDF/client analysis and live providers remain outside this variant.

From `agentic-workflow/`, run the synthetic application envelope without services:

```sh
.venv/bin/python -m src.integrated_worker < tests/integration/application-envelope.json
```

The example was captured from real 038 publication and 039 hydration in a
harness-owned synthetic database. It includes attributable rejection and missing
fields; successful execution produces review findings, not clearance. Failure
returns nonzero with sanitized stderr and no completed stdout.

Configured Compose runs the executor automatically after explicit app/workflow
upgrades and organization policy installation. Native opt-in processes need
`SYNCRAI_WORKFLOW_DURABLE_ENABLED=true`, `SYNCRAI_WORKFLOW_BUSINESS_ENABLED=true`,
the workflow-only private database file and (API only) internal service-secret
file. The existing durable worker receives no original-evidence mount, migration
credential, application database capability or provider key. Business readiness
requires the compatible schema and a fresh business-capable heartbeat; a skeleton
heartbeat alone is insufficient. Diagnostics and skeleton endpoints stay separate.

Mapping preserves every invoice registry member and source row, distinct document
occurrences, exact source text, correction operations, confirmed links, rejected
records and shared receipt demand. Engine row keys map reversibly to application
line UUIDs. Stable per-registry correlation is derived from snapshot/case identity;
shared check UUIDs use snapshot, rule, type and PO-line subject, independently of
the target request. Rejection excludes demand only with frozen decision authority;
duplicate detection retains rejected counterparts. Unsupported or ambiguous
mappings fail explicitly without dropping records or substituting skeleton output.

All stages and replay validation share one 180-second execution deadline and the
existing six-provider-attempt ceiling. This deterministic variant uses none. The
supervisor independently bounds/reaps its child and replays output facts before
committing under a valid lease. Three durable executions maximum and existing
transient-only retry rules remain in force; valid review/fallback is completion.

Input limits remain 16 MiB encoded, 10 MB original evidence, 100 registry cases,
16 documents, 1,000 lines/expanded rows and 256 expanded documents, with stricter
stage limits applied too. Business output is bounded to 32 MiB; skeleton output
retains its 4 MiB cap. PostgreSQL JSON storage overhead can make its effective
capacity smaller; overflow is explicit, with no truncation or shared-context split.

Retained v1 envelopes/results are immutable and never promoted by 050. An owner
explicitly reruns to create a new v2 request. The `app_0017` rejection upgrade
advances affected legacy contexts while retaining old snapshot bytes; missing
frozen rejection authority fails closed. Migration, reset and rollout commands
remain explicit. Stop consumers to disable activation; retain history and use
forward repair on populated targets.

Verification: workflow `make check POETRY=.venv/bin/poetry`, the integration tests
under `tests/integration/`, and root
`backend/.venv/bin/python -m database.verify_business_pipeline` exercise actual
stages and real authenticated HTTP/worker/application promotion on disposable
PostgreSQL. Root `backend/.venv/bin/python -m scripts.verify_business_workspace`
adds owned real Linux/Compose/browser intake, persisted outcome inspection and
correction/rerun acceptance. Neither harness is held-out evaluation or production
reliability evidence.
