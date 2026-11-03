# xSyncrAI-008 verification

Executed October 31, 2026. Current candidate release **1.0.1** is immutable and awaiting user review. The earlier 1.0.0 candidate is retained unchanged. Patch 1.0.1 adds explicit valid Swagger success examples; the conservative comparator classified this as documentation-only, with unchanged wire shapes.

## Executed checks

| Check | Result |
| --- | --- |
| Backend `.venv/bin/poetry run make check` | Formatting/lint passed; 123 tests passed; local snapshot/digest/schema/semantic checks passed. |
| Workflow `.venv/bin/poetry run make check` | Formatting/lint passed; 63 tests passed; independent live export, local digests and schema consumption passed. |
| Frontend `npm run check` using Node 24 | Typecheck/lint passed; 28 Vitest tests plus 1 Node consumer-drift test passed; local JSON Schema checks passed. |
| `backend/.venv/bin/python scripts/contracts.py check` | Canonical generated/live snapshots, consumer copies, manifest provenance, all local references and examples passed. Check mode left release bytes unchanged. |
| Re-publish existing 1.0.0 | Refused with immutable-release error; snapshots stayed intact. |
| Conservative compatibility fixtures | Removal, status/type/header changes, closed response additions and result enum expansion rejected as compatible updates; independent operation addition accepted only at a higher minor/major; unsupported external references required review. |
| Synthetic foundation examples | 40 wire examples checked for schema validity and backend semantic invariants, plus 11 retry truth-table assertions. No real business writes, queueing, account endpoints or held-out labels were used. |
| Compose build / live parity | Three isolated service images built successfully on linux/arm64. Both live `/openapi.json` documents exactly matched candidate 1.0.1. No PostgreSQL or model credentials were needed for these processes. |
| Real HTTP correlation | Frontend proxy returned operation `8989ae38-8673-4e5b-9af4-3ef6daea5873` with separate correlation `c880839e-ff3c-40d7-915b-9a722232f682`. |
| Browser / service logs | Overview returned `Hello xSyncrAI` for operation `e4245e52-3d21-4b8a-9f77-9d18df866330`; API and workflow logs both carried transport correlation `7bff95a6-14e8-4690-810a-441f723be16d`. Stopping only the isolated workflow produced visible unavailable feedback without stale success. |
| Swagger UI | Both `/docs` pages rendered the correlation parameter, response headers and typed status-specific failures. Reloaded 1.0.1 showed the real normalize_message/build_result example instead of Swagger's default tuple placeholders. |
| Existing host launcher | Started on alternate 55173/55174/55175 ports; a real correlated diagnostic returned `Host contract check`; Ctrl+C stopped all host processes. |

Browser evidence: [application Swagger](../../tasks/evidence/xSyncrAI-008/application-swagger.jpg), [workflow Swagger](../../tasks/evidence/xSyncrAI-008/workflow-swagger.jpg), [round trip](../../tasks/evidence/xSyncrAI-008/browser-success.jpg), [dependency failure](../../tasks/evidence/xSyncrAI-008/browser-workflow-unavailable.jpg).

## Scope and limitations

The business foundation is component-only and explicitly planned. JSON Schema validation checks wire structure; backend model validators additionally check revision capacity and cross-field semantics. Future endpoint implementations must enforce the same semantic rules. Retry examples assert the contract, not implemented authorization, idempotency persistence, concurrency or exactly-once processing. Session policy remains 009, full graph payloads 043, runtime enforcement with the owning stories, and 016 agreement with its owner.

Python and Node development validators are locked independently. The frontend build retains its existing bundle-size advisory. Verification did not migrate or reset a developer database. The isolated Compose project, network and two evidence volumes were removed after evidence capture. Host processes stopped cleanly. Strict OpenSpec validation, local Markdown targets, generated backlog consistency and whitespace checks passed; the task record links the review handoff. No archive, commit or push occurred.

## Review and archive

User review and archival were authorized November 1, 2026. Aggregate contract checks passed again; both maintained specifications passed strict validation. See the [archive record](../../tasks/xSyncrAI-008.md#review-and-archive). Immutable release manifests retain their original candidate publication state.

## Follow-up: intake mapping and citation semantics (unpublished, November 2, 2026)

Executed in an isolated worktree for change [`clarify-intake-document-mapping`](../../openspec/changes/archive/2026-11-02-clarify-intake-document-mapping/proposal.md). Each service environment was created by its documented locked install. Nothing was published. All existing releases, consumer copies, and `CURRENT` pointers are byte-identical to `origin/main`, and no lockfile changed.

| Check | Result |
| --- | --- |
| Backend `make check` | Format and lint passed; 183 tests passed. These include 31 new semantic tests: 10 mapping cases, 16 citation cases, validators, schema export, comparator classification, all four existing releases rechecked, and the post-1.2.0 example requirement. The final local contract step **failed with `Foundation schema drift`**, as expected until a release is published |
| Workflow `make check` | 63 tests passed; local contract check against its 1.2.0 consumer copy passed |
| Frontend `npm run check` (Node 24.20.0) | Typecheck and lint passed; 28 tests and the consumer check passed |
| `backend/.venv/bin/python scripts/contracts.py check` | **Failed: `Generated contract drift: business-foundation.openapi.json`**. The application and workflow snapshots, compared first, still match 1.2.0 |
| Comparator, 1.2.0 to the working foundation | `breaking: [components/schemas/IntakeOccurrence]` (the `uniqueItems` declaration), no additive paths; publish at 1.3.0 would be refused by `enforce_version` |

The drift failures are the publication gate, not suppressed defects. The version decision and the 1.2.0 review are recorded as open in the change design.

## Candidate 2.0.0 publication (November 2, 2026; not reviewed)

Authorized by the user as an unreviewed candidate. It was published with `scripts/contracts.py publish --version 2.0.0 --migration-plan backend/contracts/migration-plans/2.0.0.md`, which ran consumer sync itself. Manifest `state: candidate`, `previous: 1.2.0`, plan digest `23c3791c…`.

| Check | Result |
| --- | --- |
| Pre-publication exports | Live application and workflow exports byte-identical to 1.2.0. Only contract tooling differs from `origin/main` in service sources |
| Pre-publication comparator | Application and workflow: no changes. Foundation: breaking `components/schemas/IntakeOccurrence`, no additive paths. The only non-description difference is `document_ids.uniqueItems`. `enforce_version` refuses 1.3.0 and 2.0.0 without a plan, and accepts 2.0.0 with the plan |
| Tooling defects found before publication | Consumer sync dropped `migration-plan.md` while keeping its digest, so the aggregate check failed with `FileNotFoundError`. The workflow consumer rejected the extra example files. Both were reproduced in temporary trees, fixed, and covered by tests; no snapshot changed |
| `scripts/contracts.py check` | PASS |
| Backend `make check` | Format, lint, 184 tests, and local contracts PASS |
| Workflow `make check` | 65 tests and consumer check PASS |
| Frontend `npm run check` (Node 24.20.0) | Typecheck, lint, 28 tests, and consumer check PASS |
| Release immutability | 1.0.0–1.2.0 backend releases and all earlier consumer copies unchanged from `origin/main`; only 2.0.0 directories and `CURRENT` pointers are new or changed |
| Release hashes | 2.0.0 application `d8f3c03f…` and workflow `72e2d063…`, identical to 1.2.0 |

2.0.0 carries the unreviewed 1.1.0 and 1.2.0 application operations unchanged. Publication approves neither them nor 2.0.0.
