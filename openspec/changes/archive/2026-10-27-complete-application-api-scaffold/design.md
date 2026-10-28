# Design

## Context

See `proposal.md` for motivation and `specs/application-api-runtime/spec.md` for behavior. Existing `backend/application.py` constructs a FastAPI instance through `src/apis/create_app`; settings are validated before application creation and the health router exposes both routes. Existing tests cover health responses and an invalid environment, but runtime acceptance has not been executed in this planning workflow.

A short design is useful because configuration compatibility, developer tooling, and completion evidence must be coordinated across the scaffold's modules and documentation. The visible default title and environment example still use `SyncrAI API`. A generated Poetry lockfile exists; the backend directory is currently untracked.

## Goals / Non-Goals

**Goals:** Complete the existing structure with minimal changes, preserve environment-variable compatibility, and demonstrate the documented startup path as well as isolated behavior tests.

**Non-Goals:** Reorganize modules to match illustrative architecture paths, extract a new repository, introduce unused integration settings, or establish dependency readiness. Broader scope exclusions are in the proposal.

## Decisions

1. **Retain the factory and entry point.** Keep `application:application`, `create_app`, and `src/apis`. Replacing the layout offers no acceptance benefit. Preserve explicit settings injection so tests do not depend on developer configuration.
2. **Validate before creating the application.** Retain Pydantic Settings for typed configuration. Keep `SYNCRAI_` names and the current allowed environment values; set the visible default title and example to `xSyncrAI API`. File configuration remains relative to the documented `backend/` working directory. Tests use controlled environment values and temporary files, never real `.env` contents. Silently coercing invalid known settings into defaults is rejected.
3. **Keep liveness independent.** Retain both health aliases and their response model. Adding database or workflow checks here would make xSyncrAI-001 depend on unrelated stories. Readiness can be designed when those dependencies exist.
4. **Verify the selected local tooling.** Retain Python 3.13, Poetry 2.x, the lockfile, and existing Make targets. The user selected installing Poetry inside the activated project environment; verify this documented path instead of switching package managers. Avoid destructive synchronization that removes the environment's tooling. Change dependencies only if a demonstrated scaffold gap requires it, and regenerate rather than hand-edit the lockfile if metadata changes require it.
5. **Use focused tests plus a runtime smoke check.** Extend behavior tests where necessary for defaults, environment/file precedence, invalid configuration, configured title, and discovery routes. Run the Make check target, then start through the documented target and inspect actual HTTP responses. Unit tests alone do not establish that the launch command works. Use a temporary loopback port if the default is occupied, recording that limitation rather than stopping another process.
6. **Keep tracking and evidence separate from specifications.** Implementation checkboxes live in this change's `tasks.md`. `tasks/xSyncrAI-001.md` links artifacts and records changed files, commands, results, and limitations. Synchronize its status, the task index, and backlog Markdown/JSON when work starts or completes; do not infer completion from artifact readiness. Commit and push remain separate user actions.

## Risks / Trade-offs

- Project-local Poetry can share dependency constraints with application tooling -> verify the requested installation path and record any actual conflict before proposing an alternative.
- Developer environment variables can contaminate tests -> isolate supported keys and use temporary environment files.
- Liveness can be mistaken for full readiness -> retain explicit documentation of its process-only meaning.
- An existing lockfile does not prove reproducible setup -> run the documented installation in a fresh disposable environment during apply, without altering the developer's existing environment.
- Runtime checks can encounter occupied ports or sandbox restrictions -> use controlled loopback processes, request required execution permission, clean up processes started for verification, and record unverified checks honestly.

## Migration Plan

No database or public endpoint migration is required. Apply small source/documentation/test corrections, verify the lockfile and setup, run checks, and record runtime evidence. Preserve existing settings keys and route responses. Rollback consists of reverting the change's edits; no user data is created or migrated. Do not delete or overwrite existing local configuration or virtual environments.
