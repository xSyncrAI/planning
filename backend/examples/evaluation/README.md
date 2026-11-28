# Aggregate publication producer contract (059 / 064)

`development-report.json` is invented development verification data, never a held-out result. The JSON Schema is generated from `src.evaluation_models.Report`; runtime inputs and label storage are not involved. 064 must score outputs with privileged post-run tooling, then emit only this strict public aggregate representation. Do not attach labels, manifests, source text, private paths, arbitrary diagnostics or per-case outcomes.

Each sample partitions executions into completed, extraction_failed, processing_failed and abstained; failures remain in end-to-end execution denominators. Cases/families/batches count unique cohort members, not path runs or action reruns. Shared PO-line checks use `shared_po_line_check` and are counted once per declared path/stage. Paths, action stages, business exceptions, structural issues, unsupported controls and injected recovery are separate scopes. A scope can have unmeasured metrics; this is never zero. Zero-denominator ratios are undefined. Ratios use decimal strings within 1e-12 of numerator/denominator; counts are bounded integers. Latency uses milliseconds with a named statistic and sample count. Paired agreement is separate from correctness. Exception precision/recall must name a business category.

Independent held-out reports require a frozen timestamp preceding execution, actual sample sizes, public version identifiers, provider/model mode, and explicit small-synthetic-cohort limitations. This validates structure rather than measurement truth or cohort independence. 064 must retain privileged evidence supporting that truth outside runtime storage. Development and compromised reports remain labeled and cannot satisfy held-out acceptance. Optional batch slices must carry explicit single-batch aggregates; publication verifies their organization membership. No cohort-wide metric can be substituted for a batch slice.

Generate/check a report from the repository root with the backend environment and `PYTHONPATH=backend`; import instructions are added with the publisher command. Publication never computes metrics or accesses labels. Schema version changes require new compatible consumers rather than silently accepting arbitrary producer fields.

## Explicit publication

Provision `xs_eval_publisher` through the existing explicit administrative bootstrap before deploying `app_0031`. The existing private evaluator login reaches this dedicated NOLOGIN capability through `xs_evaluator` with INHERIT FALSE and SET TRUE; runtime logins have no membership. Existing profiles remain valid and no new password is needed. Bootstrap accepts the historical empty `xs_evaluator` membership solely to add this known edge; unrelated drift is still rejected. Then explicitly upgrade the app history. Ordinary startup never bootstraps or migrates.

```bash
backend/.venv/bin/python -m database.manage bootstrap --config .env.database-local.json
backend/.venv/bin/python -m database.manage upgrade --config .env.database-local.json --history app
backend/.venv/bin/python -m database.publish_evaluation --config .env.database-local.json --report /path/to/sanitized-aggregate.json
```

Bootstrap requires `SYNCRAI_DB_ADMIN_URL` supplied privately as described in the database guide. Publication uses the evaluator credential from the private profile; it does not need that administrative URL. Report input is read at most 1 MiB and strictly validated before connecting. The command emits only `published`, `already_published` or a redacted failure. A changed report under the same organization/run identity fails atomically. The publisher role has SELECT/INSERT on the two public publication tables, no UPDATE/DELETE, and a bounded boolean batch-scope helper; it cannot read business evidence or labels while assuming that role. The evaluator's separate pre-existing label capability is unchanged.

`app_0031` downgrade is permitted only in a harness-owned disposable target. Deploy rollback to unavailable-only backend/frontend before removing storage; retain/export publications on real targets and use forward repair. Restricted-login and migration verification: `PYTHONPATH=backend:. backend/.venv/bin/python -m database.verify_evaluation_publication`.

## Read contracts

- `GET /api/v1/organizations/{organization_id}/evaluations?limit=25&cursor=...`: newest-first bounded discovery, `next_cursor` plus `default_run_id` identifying the newest independent held-out publication across all pages.
- `GET /api/v1/organizations/{organization_id}/evaluations/{run_id}`: `{availability:"available", published_at, report}`; an explicitly selected development/compromised run remains clearly labeled.
- Existing batch evaluation reads return the unchanged unavailable representation if there is no eligible independent report with an explicit matching batch slice. Otherwise they return the published wrapper with only that slice's aggregate and no other batch slices.

Current owner/reviewer/viewer membership is required on every request. Unknown/foreign run identifiers within an authorized organization return the same 404. Discovery empty state is distinct from 503 dependency failure. All responses are no-store; duplicate/unknown/malformed query parameters fail with 422. Versioned snapshots reflect the new measured response alternative; old unavailable-only consumers must update before measured publications are deployed.
