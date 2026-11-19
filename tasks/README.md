# xSyncrAI tasks

## Next demo deadline focus

After completing **xSyncrAI-024**, follow this suggested order. **Top** is the 13-task target; **Stretch** is optional capacity after the target. **Gate** is the final verification task after all 15 listed implementation tasks, including the two stretch items, are delivered. These deadline tags supplement P0/P1/P2 and do not change acceptance criteria, dependencies, or completion status. Reserve time for integration fixes and rehearsal; story counts are not effort estimates.

| Order | Task | Demo focus | Work |
| --- | --- | --- | --- |
| 1 | [xSyncrAI-025](../docs/delivery/xSyncrAI-MVP1-Backlog.md#story-index) | Top | Serve scoped evidence safely |
| 2 | [xSyncrAI-026](../docs/delivery/xSyncrAI-MVP1-Backlog.md#story-index) | Top | Record intake audit and field provenance |
| 3 | [xSyncrAI-027](../docs/delivery/xSyncrAI-MVP1-Backlog.md#story-index) | Top | Finalize intake and recover partial uploads |
| 4 | [xSyncrAI-054](../docs/delivery/xSyncrAI-MVP1-Backlog.md#story-index) | Top | Build batches and evidence-library pages |
| 5 | [xSyncrAI-036](../docs/delivery/xSyncrAI-MVP1-Backlog.md#story-index) | Top | Implement case list and detail APIs |
| 6 | [xSyncrAI-057](../docs/delivery/xSyncrAI-MVP1-Backlog.md#story-index) | Top | Build the exception queue page |
| 7 | [xSyncrAI-043](../docs/delivery/xSyncrAI-MVP1-Backlog.md#story-index) | Top | Design the bounded LangGraph pipeline |
| 8 | [xSyncrAI-044](../docs/delivery/xSyncrAI-MVP1-Backlog.md#story-index) | Top | Build a simple end-to-end graph |
| 9 | [xSyncrAI-060](../docs/delivery/xSyncrAI-MVP1-Backlog.md#story-index) | Top | Automate the three-service connectivity smoke test |
| 10 | [xSyncrAI-046](xSyncrAI-046.md) | Top | Implement source-aware extraction and validation |
| 11 | [xSyncrAI-047](xSyncrAI-047.md) | Top | Implement exact-first matching and ambiguity handling |
| 12 | [xSyncrAI-048](xSyncrAI-048.md) | Top | Implement deterministic reconciliation rules |
| 13 | [xSyncrAI-049](xSyncrAI-049.md) | Top | Generate grounded explanations with a fallback |
| 14 | [xSyncrAI-045](xSyncrAI-045.md) | Stretch | Implement durable workflow jobs and leases |
| 15 | [xSyncrAI-037](../docs/delivery/xSyncrAI-MVP1-Backlog.md#story-index) | Stretch | Implement validated corrections and evidence links |
| 16 | [xSyncrAI-069](xSyncrAI-069.md) | Gate | Automate acceptance for this first prototype slice |

Prerequisites: finish 024 and resolve the current reviews for 013/015/022/023. First 10 targets support owner intake, case browsing, connectivity, and a separate extraction walkthrough; targets 11–13 add matching, reconciliation checks, and explanations. Cases must come from implemented ingestion or explicit demo setup, never fabricated UI outcomes.

Demo boundary: show the intake application and workflow engine separately. Application analysis submission/result import (038/039), integrated auto-clear policy (050), and the full review workspace (058) are outside this deadline target. Their existing dependencies remain authoritative. This is a supervised local synthetic-data demo, not complete MVP acceptance. 069 verifies this first-prototype boundary after task 15; browser/API intake and case browsing are tested separately from workflow execution, with corrections exercised through their APIs. It does not add the excluded integration or later MVP acceptance scope. The PowerPoint tracker remains an earlier snapshot.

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
| [xSyncrAI-024](xSyncrAI-024.md) | Normalize structured records and source metadata | In Review | Unassigned |
| [xSyncrAI-025](xSyncrAI-025.md) | Serve scoped evidence safely | In Review | Unassigned |
| [xSyncrAI-026](xSyncrAI-026.md) | Record intake audit and field provenance | In Review | Unassigned |
| [xSyncrAI-027](xSyncrAI-027.md) | Finalize intake and recover partial uploads | Done | Unassigned |
| [xSyncrAI-036](xSyncrAI-036.md) | Implement case list and detail APIs | In Review | Unassigned |
| [xSyncrAI-037](xSyncrAI-037.md) | Implement validated corrections and evidence links | In Review | Unassigned |
| [xSyncrAI-043](xSyncrAI-043.md) | Design the bounded LangGraph pipeline | Done | Unassigned |
| [xSyncrAI-044](xSyncrAI-044.md) | Build a simple end-to-end graph | Done | Unassigned |
| [xSyncrAI-045](xSyncrAI-045.md) | Implement durable workflow jobs and leases | In Review | Unassigned |
| [xSyncrAI-046](xSyncrAI-046.md) | Implement source-aware extraction and validation | Done | Unassigned |
| [xSyncrAI-047](xSyncrAI-047.md) | Implement exact-first matching and ambiguity handling | In Review | Unassigned |
| [xSyncrAI-048](xSyncrAI-048.md) | Implement deterministic reconciliation rules | Done | Unassigned |
| [xSyncrAI-049](xSyncrAI-049.md) | Generate grounded explanations with a fallback | Done | Unassigned |
| [xSyncrAI-051](xSyncrAI-051.md) | Build the authenticated Material UI shell | Done | Unassigned |
| [xSyncrAI-052](xSyncrAI-052.md) | [Build account and organization onboarding pages](../openspec/changes/archive/2026-11-05-build-owner-account-pages/proposal.md) | Done | Unassigned |
| [xSyncrAI-054](xSyncrAI-054.md) | Build batches and evidence-library pages | Done | Unassigned |
| [xSyncrAI-057](xSyncrAI-057.md) | Build the exception queue page | In Review | Unassigned |
| [xSyncrAI-060](xSyncrAI-060.md) | Automate the three-service connectivity smoke test | Done | Unassigned |
| [xSyncrAI-069](xSyncrAI-069.md) | Automate first-prototype acceptance verification | To Do | Unassigned |
| [xSyncrAI-070](xSyncrAI-070.md) | Add an optional Anthropic extraction provider | In Review | Hao Huynh |

For work planned through OpenSpec, link the corresponding change from the task file. OpenSpec proposals, specifications, designs, and implementation checklists remain under `openspec/`; link to those artifacts rather than duplicating their checklists here.

For project-aware planning and delivery, use the [xSyncrAI OpenSpec wrappers](../README.md#project-specific-openspec-skills). They link task records to OpenSpec artifacts and keep JSON-backed story tracking consistent without duplicating designs/checklists.

New to this workflow? Follow the [first-story walkthrough](../README.md#walk-through-your-first-story) for copyable prompts and expected results at each step.
