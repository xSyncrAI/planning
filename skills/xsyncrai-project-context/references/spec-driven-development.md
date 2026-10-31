# xSyncrAI spec-driven development conventions

Shared project context for the six xSyncrAI OpenSpec wrappers. Read this alongside the selected underlying OpenSpec skill; do not treat it as a replacement for that workflow. Paths here are relative to the xSyncrAI checkout, not to an installed skill directory.

## Resolve the project and workflow

Locate the checkout from the current workspace and confirm `README.md`, `tasks/README.md`, `docs/delivery/xSyncrAI-MVP1-Backlog.json`, and `openspec/config.yaml`. Follow applicable AGENTS.md instructions. If an installed copy cannot find the checkout, ask for its location before writing.

Read the underlying skill named by the wrapper from the current skill catalog or the checkout's `.agents/skills/<name>/SKILL.md`. These are real dependencies, not OpenSpec CLI subcommands. If unavailable, report the missing dependency and stop that workflow; do not invent its procedure. Follow its current CLI instructions, root/store resolution, schema, artifact paths, validation, and confirmation requirements. Explicit user authorization and higher-priority instructions control; recognize authorization already given for the same scope rather than adding a new approval gate. Do not initialize OpenSpec or install/update tools merely because a dependency is missing.

Resolve the story ID from the user's request or existing task/change links. Look up the exact `xSyncrAI-###` record in JSON and inspect its acceptance and dependencies. Do not select the next numeric ID, silently create backlog scope, or assume the OpenSpec slug equals the story ID. A change can serve multiple explicitly identified stories; keep the mapping visible in each task. Ask only when the task/change identity is ambiguous or a missing product decision blocks progress.

## Read the sources relevant to the task

Start with the root README and the selected backlog story, not every document.

| Question | Maintained source |
| --- | --- |
| Product direction and release boundary | `docs/product/SyncrAI_Product_Context_and_Roadmap.md` |
| MVP core versus stretch | `docs/product/SyncrAI-MVP1-Features.md` |
| Service responsibilities, contracts, persistence, jobs | `docs/architecture/SyncrAI-MVP1-Architecture.md` |
| Owner accounts, client invitation/code/session controls, Mailpit | `docs/architecture/xSyncrAI-Accounts-and-Intake.md` |
| Synthetic scenarios, labels, expected outcomes | `docs/product/xSyncrAI-MVP1-Business-Scenarios.md` (proposed fixture conventions need confirmation) |
| Story acceptance, dependencies, status | `docs/delivery/xSyncrAI-MVP1-Backlog.json`; generated `.md` includes manually authored Phase 1 guidance |
| Existing behavior | Relevant source/tests and service README in `backend/`, `frontend/`, or `agentic-workflow/`; relevant maintained specs in `openspec/specs/` |
| Proposed UI | `mocks/README.md` and `mocks/index.html`; simulated behavior is not implementation evidence |

For user-facing stories, read the backlog JSON `experience_reference` and the Markdown backlog’s **Expected product experience** section, then inspect the linked `mocks/index.html` and `mocks/README.md` screens/flows. Use the mock as the source of truth for expected appearance and user-visible functionality within agreed MVP scope; resolve conflicts with acceptance or maintained product/security specifications before implementing affected behavior. Record relevant screens/flows in the story plan and review evidence.

Read historical records and presentations only when relevant. The onboarding skill supplies deeper project orientation if needed, not a second specification. Surface disagreement between acceptance, implementation, and task status rather than silently changing scope or claiming completion.

## Separate task tracking from specification artifacts

When task-note writes are authorized by the requested workflow, create or update `tasks/xSyncrAI-###.md` and its row in `tasks/README.md`. Do not overwrite an existing task. Use links to the existing backlog acceptance; do not copy full acceptance lists or contracts. Keep the working record short:

- Title: exact story ID and summary.
- Metadata: status, owner, dependencies, and linked active/archived OpenSpec change.
- Brief objective and current confirmed decisions or unresolved questions, with links to the owning artifact.
- Verification: commands/results, relevant manual evidence, and material limitations. Say when checks are pending.
- Completion/review/archive summary and updated links as those events occur.

OpenSpec owns the proposal, detailed requirements/scenarios, technical design, and implementation checklist. Use CLI-resolved artifact paths; do not move those files into `tasks/`. Do not duplicate exploration transcripts or every changed-file list in the task record. A short task decision note is enough when the full rationale lives in a design artifact. Keep existing screenshots/evidence and OpenSpec history available.

## Keep delivery tracking consistent

JSON is the editable story-data source. Change only the exact scoped story records, preserving IDs, other stories, acceptance, and dependencies unless their revision is authorized. Run from the checkout root:

```bash
python3 scripts/render_backlog.py
python3 scripts/render_backlog.py --check
```

Synchronize status and owner in each affected task and `tasks/README.md`. Do not hand-edit generated backlog story sections. A planning-only proposal normally stays To Do; implementation is In Progress; delivered work awaiting required review can be In Review. Done needs acceptance evidence. Preserve an already verified Done state when review is pending, as existing task history may do; never mark Done merely because artifacts or checkboxes exist. Use Blocked only for an actual blocker and record it. Do not mark dependent stories complete because a scaffold demonstrates a subset of their behavior.

## Project boundaries and finish checks

Use xSyncrAI in prose while preserving existing resource names and story IDs. React/Material UI, two FastAPI services, LangGraph, and PostgreSQL are the chosen direction; inspect current source for delivered behavior. The browser calls the application API; workflow analysis cannot authorize business decisions. Synthetic business evidence only; evaluation labels stay outside runtime inputs. Auto-clear never authorizes payment. Distinguish the current synchronous diagnostic graph/one-shot CLI from planned durable analysis jobs and business reconciliation. MVP 1 implementation phases are different from MVP 2/3 releases.

Update owning documentation only when the task changes its contract or decisions. Do not regenerate presentations or edit historical records by default; report a material stale snapshot instead. Run relevant service checks for implementation, OpenSpec validation appropriate to changed artifacts, backlog consistency after story edits, and local-link/diff checks for documentation. Report what was verified and what remains. Do not commit, push, archive, install skills, or start another workflow unless the user requested that action or already authorized it.
