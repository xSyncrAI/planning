# xSyncrAI tasks

Store and track the team's working tasks here. The [MVP 1 backlog](../docs/delivery/xSyncrAI-MVP1-Backlog.md) provides the existing story IDs, scope, dependencies, and acceptance criteria.

Create one Markdown file per task, named after its existing ID, for example `xSyncrAI-001.md`. Include status, owner, a link to backlog acceptance, a concise delivered-behavior summary, verification evidence, limitations, and the OpenSpec archive link. Avoid copying designs, API contracts, or detailed checklists already maintained elsewhere. Use **To Do**, **In Progress**, **In Review**, **Done**, or **Blocked** for status.

Add each task to the index below when its file is created. Edit story status in the backlog JSON, regenerate backlog Markdown with `python3 scripts/render_backlog.py`, and keep this index and the task summary aligned. Record completion evidence before marking a task Done.

| Task | Description | Status | Owner |
| --- | --- | --- | --- |
| [xSyncrAI-001](xSyncrAI-001.md) | Scaffold the FastAPI application API | Done | Unassigned |
| [xSyncrAI-002](xSyncrAI-002.md) | Scaffold the bare-bones React UI | Done | Unassigned |
| [xSyncrAI-003](xSyncrAI-003.md) | Scaffold the FastAPI workflow service | Done | Unassigned |
| [xSyncrAI-004](xSyncrAI-004.md) | Connect the three applications | Done | Unassigned |
| [xSyncrAI-005](xSyncrAI-005.md) | Design the DDL and ownership model | Done | Unassigned |
| [xSyncrAI-006](xSyncrAI-006.md) | Create database migrations and service roles | Done | Unassigned |
| [xSyncrAI-007](xSyncrAI-007.md) | Assemble the local development environment | Done | Unassigned |
| [xSyncrAI-008](xSyncrAI-008.md) | Define shared HTTP contracts and errors | Done | Unassigned |
| [xSyncrAI-009](xSyncrAI-009.md) | Decide owner onboarding and session policy | Done | Unassigned |
| [xSyncrAI-010](xSyncrAI-010.md) | Implement owner registration and organization creation | Done | Unassigned |
| [xSyncrAI-011](xSyncrAI-011.md) | Verify owner email through the local inbox | Done | Unassigned |
| [xSyncrAI-012](xSyncrAI-012.md) | Implement owner login, logout, and sessions | Done | Unassigned |
| [xSyncrAI-013](xSyncrAI-013.md) | Enforce organization and role authorization | In Review | Unassigned |
| [xSyncrAI-014](xSyncrAI-014.md) | Implement local password recovery | Done | Unassigned |
| [xSyncrAI-015](xSyncrAI-015.md) | Test the complete owner account lifecycle | In Review | Unassigned |
| [xSyncrAI-016](xSyncrAI-016.md) | Define the synthetic scenario and label contract | Done | Hao Huynh |
| [xSyncrAI-017](xSyncrAI-017.md) | Generate deterministic structured records | Done | Unassigned |
| [xSyncrAI-018](xSyncrAI-018.md) | Generate invoice PDFs and supplier emails | Done | Unassigned |
| [xSyncrAI-019](xSyncrAI-019.md) | Separate development and held-out labels | Done | Unassigned |
| [xSyncrAI-020](xSyncrAI-020.md) | Generate repeated and adversarial exceptions | Done | Unassigned |
| [xSyncrAI-021](xSyncrAI-021.md) | Provide seed, reset, and demo fixtures | Done | Unassigned |
| [xSyncrAI-022](xSyncrAI-022.md) | Implement owner batches and file staging | In Review | Unassigned |
| [xSyncrAI-023](xSyncrAI-023.md) | Validate and quarantine uploaded files | In Review | Unassigned |
| [xSyncrAI-051](xSyncrAI-051.md) | Build the authenticated Material UI shell | Done | Unassigned |
| [xSyncrAI-052](xSyncrAI-052.md) | [Build account and organization onboarding pages](../openspec/changes/archive/2026-11-05-build-owner-account-pages/proposal.md) | Done | Unassigned |

For work planned through OpenSpec, link the corresponding change from the task file. OpenSpec proposals, specifications, designs, and implementation checklists remain under `openspec/`; link to those artifacts rather than duplicating their checklists here.

For project-aware planning and delivery, use the [xSyncrAI OpenSpec wrappers](../README.md#project-specific-openspec-skills). They link task records to OpenSpec artifacts and keep JSON-backed story tracking consistent without duplicating designs/checklists.

New to this workflow? Follow the [first-story walkthrough](../README.md#walk-through-your-first-story) for copyable prompts and expected results at each step.
