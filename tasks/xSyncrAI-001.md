# xSyncrAI-001 — Scaffold the FastAPI application API

| Field | Value |
| --- | --- |
| Status | Done |
| Phase / scope | Phase 1 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner | Unassigned |
| Estimate | Unestimated |
| Dependencies | None |
| OpenSpec change | [complete-application-api-scaffold](../openspec/changes/complete-application-api-scaffold/proposal.md) — implementation complete; awaiting review/archival |

## Objective

Establish a locally runnable FastAPI application API with validated configuration,
process-health endpoints, automated checks, and reproducible setup instructions.
This is the foundation for the application service that will later own accounts,
intake, business records, and reviewer decisions.

Source: [delivery backlog — xSyncrAI-001](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-001--scaffold-the-fastapi-application-api).
Technical direction: [architecture plan](../docs/architecture/SyncrAI-MVP1-Architecture.md).

## Acceptance criteria

The backlog defines acceptance as: “Service starts locally with configuration
validation, health routes, a test, and an example environment file.”

- [x] A teammate can follow the backend README to install dependencies and start the service locally using Python 3.13 and Poetry 2.x.
- [x] Configuration loads documented defaults and optional environment overrides; invalid configuration prevents application startup.
- [x] `/health` and `/health/live` return HTTP 200 with `{"status":"ok"}` when the application is running.
- [x] Automated tests verify the health responses and rejection of invalid configuration.
- [x] `.env.example` documents supported settings without real credentials.
- [x] Record check results and local startup evidence below before marking this task Done.

Health endpoints establish process liveness only. They do not establish database,
workflow-service, authentication, or complete-system readiness.

## Existing work to review

The following files already exist in the working tree. Their presence is not
completion evidence; execution has not been verified as part of this planning task.

| Area | Existing artifact | Review focus |
| --- | --- | --- |
| ASGI entry point and factory | [application.py](../backend/application.py), [src/apis/__init__.py](../backend/src/apis/__init__.py) | Application creation, router registration, documented startup command |
| Settings | [src/config.py](../backend/src/config.py) | Pydantic settings, `SYNCRAI_` prefix, defaults, `.env`, invalid values |
| Health routes | [src/apis/health.py](../backend/src/apis/health.py) | Both routes and response contract; accurate liveness wording |
| Tests | [tests/test_application.py](../backend/tests/test_application.py) | Health responses and invalid-configuration behavior |
| Tooling | [pyproject.toml](../backend/pyproject.toml), [Makefile](../backend/Makefile) | Supported Python/Poetry versions; install, start, formatting, lint, tests |
| Setup | [README.md](../backend/README.md), [.env.example](../backend/.env.example) | Virtual-environment activation and Poetry installation; safe settings |

## Work plan

1. Review the existing scaffold against the acceptance criteria before adding or replacing code.
2. Verify setup from `backend/`: activate the Python 3.13 `.venv`, install Poetry with `python -m pip install "poetry>=2,<3"`, then run `make install`. The lockfile now exists; confirm installation uses it consistently and include it in version control with the scaffold.
3. Check configuration defaults, supported overrides, and fail-fast validation. Confirm application naming matches xSyncrAI while preserving established configuration keys unless a compatibility change is agreed.
4. Review the health routes and focused tests; address only gaps necessary for this scaffold.
5. Run `make check`, then `make start`. Verify both health routes and inspect `/docs` and `/openapi.json` locally. Record results and any setup corrections.
6. Review the final diff, capture acceptance evidence, and update this task, its index, and the backlog Markdown/JSON together when the status changes.

## Scope boundaries

This task covers the application API scaffold only. Frontend scaffolding is
xSyncrAI-002; the separate workflow service is xSyncrAI-003; connecting the three
applications is xSyncrAI-004. DDL, migrations, Compose orchestration, shared API
contracts, accounts, uploads, and reconciliation remain their own backlog work.

The current scaffold is under `backend/` in this checkout. The architecture's
separate application repositories remain the planned target; repository extraction
is not implicitly part of this task.

## Verification record

| Check | Result / evidence |
| --- | --- |
| Source inspection | Scaffold, settings, health routes, tests, Make targets, and example environment file inspected for this plan |
| Dependency installation | Passed in a fresh disposable Python 3.13 environment using Poetry 2.5.1 and the existing lockfile |
| `make check` | Passed: formatting (7 files), lint, and 10 tests |
| Local startup and HTTP checks | Passed: HTTP checks on ports 8000 and 8081; both health routes, docs, and OpenAPI |
| Acceptance review | All six task acceptance criteria have recorded evidence; implementation complete |

## OpenSpec planning artifacts

The user approved the exploration's recommended scope on October 27, 2026.
The following artifacts formalize that scope; their completion is not evidence
that the backend meets it yet.

- [Proposal](../openspec/changes/complete-application-api-scaffold/proposal.md): purpose, capability boundary, and affected areas.
- [Runtime specification](../openspec/changes/complete-application-api-scaffold/specs/application-api-runtime/spec.md): observable requirements and scenarios.
- [Design](../openspec/changes/complete-application-api-scaffold/design.md): existing layout, configuration compatibility, tooling, and verification approach.
- [Implementation tasks](../openspec/changes/complete-application-api-scaffold/tasks.md): ordered checklist with verification for each item.

Planning validation: `openspec validate complete-application-api-scaffold --strict`
passed. OpenSpec reports all four planning artifacts complete. Implementation
checkboxes were initially unchecked at proposal creation. The apply evidence below
records subsequent execution; the implementation is now complete and backlog status
is Done. The change remains active pending review and a separate archival request.

## Exploration — October 27, 2026

The user requested OpenSpec exploration of xSyncrAI-001 and a record of related
changes in `tasks/`. This section records source inspection, recommendations,
and open checks; recommendations are not automatically approved decisions.

### OpenSpec state at exploration

`openspec list --json` resolves this project and reports no active changes.
`openspec list --specs --json` reports no maintained specifications. The configured
schema is `spec-driven`; no project-specific context or rules are configured.
Exploration does not itself create a proposal or implement a feature.

### What already exists

The current startup path is:

```text
make start
    --> Poetry runs Uvicorn
    --> application.py calls create_app()
    --> Settings validates defaults / environment / optional .env
    --> FastAPI registers the health router
    --> GET /health or /health/live returns {"status":"ok"}
```

- `create_app` accepts an explicit Settings object for tests, or constructs one
  before creating FastAPI. Settings are available through `app.state.settings`.
- Settings currently cover application name, environment, and debug mode. An
  unsupported environment raises validation errors during application creation.
- Tests cover both health routes and an invalid environment. They do not yet
  demonstrate every documented configuration override or the Uvicorn launch path.
- Python is constrained to `>=3.13,<3.14`; Poetry's in-project environment setting
  is enabled. The user selected Poetry installation inside the backend `.venv`.
- `backend/poetry.lock` exists and identifies Poetry 2.5.1 as its generator.
  Presence of the lockfile does not establish a successful dependency installation.
- At inspection, `backend/` is untracked. No completed implementation commit or
  successful runtime check is asserted by this record.

### Recommended approach — accepted after exploration

Treat this as completing and verifying the existing scaffold. Retain
`application.py`, `create_app`, and `src/apis` for this task: renaming directories
to match the architecture's suggested layout would add churn without advancing
the acceptance criteria. Keep repository separation as a later explicit decision.

| Topic | Recommendation | Reason |
| --- | --- | --- |
| Service scope | Independently runnable application API, with no required external services | Matches xSyncrAI-001 and allows early local verification |
| Health | Retain the two existing process-health routes | Their success must not claim PostgreSQL or workflow readiness |
| Configuration | Verify existing defaults, documented overrides, and fail-fast errors | Establish reliable local startup without adding unused settings |
| Naming | Align visible API title and documentation with xSyncrAI; preserve existing `SYNCRAI_` keys | Fix product wording without inventing a configuration migration |
| Dependencies | Keep Python 3.13, Poetry 2.x, and the generated lockfile | Follow the current project setup and make teammate installs repeatable |
| Tests | Verify observable configuration, health, and startup behavior; add focused coverage only for real gaps | Avoid expanding this foundation task into future integration tests |

### Remaining questions and verification

These require evidence during the later implementation/verification stage, not
assumed answers during exploration:

- Does a fresh environment complete the documented install and `make check`?
- Do configured values reach the created application, and do invalid values fail
  before the service starts accepting requests?
- Can Uvicorn start through the documented Make target, serve both health routes,
  and expose usable documentation/OpenAPI?
- Are the example environment file, generated lockfile, and setup notes consistent
  with that observed behavior?

No additional product-policy decision is needed to explore this narrow scaffold.
Database readiness, shared HTTP errors, logging infrastructure, CORS for the UI,
authentication, workers, and business endpoints should be considered in their
own tasks when required, rather than added speculatively here.

### Recording work and OpenSpec handoff

Keep this task file as the task-level record: findings, confirmed decisions,
changed-file summaries, check results, and links to commits or OpenSpec artifacts.
Do not copy secrets, `.env` contents, or virtual-environment files into the record.
When a formal OpenSpec change is requested, use the CLI to create it and link its
proposal, design, requirements, and checklist here. Those artifacts remain under
`openspec/`; this folder retains the task history without duplicating their detailed
checklists. Suggested change name: `complete-application-api-scaffold`.

### Change log

| Date | Activity | Files / evidence | Outcome |
| --- | --- | --- | --- |
| 2026-10-27 | Initial task plan | `tasks/xSyncrAI-001.md`, task index | Acceptance criteria and verification plan recorded; no completion claim |
| 2026-10-27 | OpenSpec exploration | Read OpenSpec inventory/configuration, backlog, architecture, backend source/tests/tooling | Existing scaffold and lockfile identified; no active change or maintained spec |
| 2026-10-27 | Exploration captured at user request | `tasks/xSyncrAI-001.md` | Findings, proposed approach, remaining checks, and handoff recorded; backend unchanged |
| 2026-10-27 | User accepted the exploration scope | Conversation; this task's recommended approach | Complete and verify the existing scaffold; preserve current structure and defer integrations |
| 2026-10-27 | OpenSpec planning created | `openspec/changes/complete-application-api-scaffold/`; artifact links above | Proposal, runtime specification, design, and implementation checklist created; strict validation passed; backend unchanged |

At the end of planning, task status remained **To Do** and runtime checks were
pending. The apply evidence below records subsequent implementation and verification.
No commit or push was made during planning or apply.

## Apply evidence — October 27, 2026

- Tracking changed to In Progress across task, index, and backlog Markdown/JSON.
- Fresh Python 3.13 environment `/tmp/xsyncrai-001-verify-venv`: installed Poetry 2.5.1 using the documented pip command.
- Copied the scaffold (excluding `.env`, existing `.venv`, and caches) into `/tmp/xsyncrai-001-verify-backend`; activated the disposable environment and ran `make install` successfully against the existing lockfile. No dependency updates or removals were required. Network access required sandbox approval.
- `make help` passed. README now documents settings, precedence, activation, install/check/start commands, lockfile use, and process-only health semantics.

- `make test` in the disposable scaffold: 10 passed. Covers default/file/environment configuration, invalid environment/name/debug settings, both health routes, and documentation/OpenAPI with default and overridden titles.
- `poetry check --lock` passed; existing legacy `[tool.poetry]` metadata emits deprecation warnings. No lockfile regeneration was necessary.
- `make check` on the workspace backend: formatting passed (7 files), lint passed, 10 tests passed. An existing formatting issue in `src/config.py` was corrected using Ruff. No dependencies, endpoint contracts, or configuration keys changed.

- Runtime smoke check on a current copy of the scaffold: `make start` (8000) and `make start PORT=8081` both passed. `/health`, `/health/live`, `/docs`, and `/openapi.json` returned HTTP 200 on both ports; health bodies, schema title, and health paths were asserted. No `.env` or external services were present. All verification process groups were stopped. Local socket access required sandbox approval.

### Delivered changes

- `backend/src/config.py`: visible default title is xSyncrAI API; formatted with Ruff. Existing configuration keys, validation model, factory, and router layout retained.
- `backend/.env.example`, `backend/pyproject.toml`, `backend/README.md`: product naming aligned; README explains supported settings, precedence, runtime independence, and HTTP verification. Lockfile checked without changes.
- `backend/tests/test_application.py`: 10 tests covering configuration, invalid input, health, and API discovery; tests isolate developer environment variables and use temporary directories.
- This task, task index, and backlog Markdown/JSON: status synchronized to Done, with evidence recorded here. OpenSpec checklist reflects completed implementation.

### Completion and limitations

All six acceptance criteria are satisfied. This establishes the standalone API
scaffold only; no database or workflow readiness, business endpoints, or production
readiness is claimed. Legacy Poetry metadata deprecation warnings remain advisory;
lockfile validation succeeds. The task-tracking PowerPoint remains a planning
snapshot and has not been regenerated by this backend change.

Implementation is complete and ready for review. OpenSpec archival, Git commit,
and push have not been performed. The user's existing virtual environment and
local environment files were preserved; verification used disposable copies.

| Date | Activity | Result |
| --- | --- | --- |
| 2026-10-27 | Applied `complete-application-api-scaffold` | Setup verified, naming/documentation aligned, tests extended, formatting corrected, HTTP smoke checks passed, tracking set to Done |
