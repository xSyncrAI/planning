# xSyncrAI tasks

## Next demo deadline focus

**November 20 addition:** [071](xSyncrAI-071.md) is the P0 live agentic matching handoff, before the final demo gate. Deterministic CSV extraction and reconciliation stay intact; the model investigates ambiguous matches using restricted evidence tools. 071 must supply its live acceptance evidence alongside 069; the existing 069 baseline alone does not establish live-mode success. The user approved an expanded $2/48-request GPT-6 Luna rerun after the first $0.10 test. Larger limits worked; the 14-request rerun exposed a model citation typo and an application SQL ceiling, fixed with zero-call replay. The citation fix and final live browser acceptance passed; 071 is ready for review.

Updated November 19, 2026: the owner-only connected demo adds **038 → 039 → 050 → 042 → 053** after the original 15-task slice. **069** is now the final connected-demo verification gate. Tags supplement existing priorities; counts are not effort estimates. Existing delivered work and review statuses are preserved.

| Order | Task | Demo focus | Work |
| --- | --- | --- | --- |
| 1 | [xSyncrAI-025](xSyncrAI-025.md) | Top | Serve scoped evidence safely |
| 2 | [xSyncrAI-026](xSyncrAI-026.md) | Top | Record intake audit and field provenance |
| 3 | [xSyncrAI-027](xSyncrAI-027.md) | Top | Finalize intake and recover partial uploads |
| 4 | [xSyncrAI-054](xSyncrAI-054.md) | Top | Build batches and evidence-library pages |
| 5 | [xSyncrAI-036](xSyncrAI-036.md) | Top | Implement case list and detail APIs |
| 6 | [xSyncrAI-057](xSyncrAI-057.md) | Top | Build the exception queue page |
| 7 | [xSyncrAI-039](xSyncrAI-039.md) | Implement sync dispatch and result import | Done | Unassigned |
| [xSyncrAI-043](xSyncrAI-043.md) | Top | Design the bounded LangGraph pipeline |
| 8 | [xSyncrAI-044](xSyncrAI-044.md) | Top | Build a simple end-to-end graph |
| 9 | [xSyncrAI-060](xSyncrAI-060.md) | Top | Automate the three-service connectivity smoke test |
| 10 | [xSyncrAI-046](xSyncrAI-046.md) | Top | Implement source-aware extraction and validation |
| 11 | [xSyncrAI-047](xSyncrAI-047.md) | Top | Implement exact-first matching and ambiguity handling |
| 12 | [xSyncrAI-048](xSyncrAI-048.md) | Top | Implement deterministic reconciliation rules |
| 13 | [xSyncrAI-049](xSyncrAI-049.md) | Top | Generate grounded explanations with a fallback |
| 14 | [xSyncrAI-045](xSyncrAI-045.md) | Stretch | Implement durable workflow jobs and leases |
| 15 | [xSyncrAI-037](xSyncrAI-037.md) | Stretch | Implement validated corrections and evidence links |
| 16 | [xSyncrAI-038](xSyncrAI-038.md) | Top | Submit immutable analysis requests |
| 17 | [xSyncrAI-039](xSyncrAI-039.md) | Top | Implement sync dispatch and result import |
| 18 | [xSyncrAI-050](xSyncrAI-050.md) | Top | Integrate workflow output and auto-clear policy |
| 19 | [xSyncrAI-042](xSyncrAI-042.md) | Top | Implement summary and evaluation read APIs |
| 20 | [xSyncrAI-053](xSyncrAI-053.md) | Top | Build the overview page |
| 21 | [xSyncrAI-071](xSyncrAI-071.md) | Top | Integrate live agentic matching into the owner workflow |
| 22 | [xSyncrAI-069](xSyncrAI-069.md) | Gate | Automate first-prototype acceptance verification |

036 technical prerequisite verification passed November 19; final acceptance remains In Review and does not alone block 038. 038 no longer requires 033 for owner uploads, but still requires actual 027/036/008 interface compatibility. Its active plan includes protected owner-origin proof and the browser Start analysis control. Client-origin, mixed and unclassified inputs fail closed; 028–033 remain required later MVP work, not demo prerequisites.

Demo: log in → upload supported synthetic invoice/reference CSVs → finalize → Start analysis → durable real pipeline execution → imported outcomes → overview counts and queue/evidence navigation. 039/050 must bridge the actual application snapshot and business pipeline; the durable skeleton is insufficient. Deferred PDF extraction/import, client intake, full reviewer decisions/workspace, evaluation UI and held-out evaluation remain outside this deadline. Keep separate PDF extraction demonstration clearly labeled. 069 now verifies the connected owner flow plus the original evidence, correction and workflow checks. No fabricated outcomes, runtime answer labels or payment authority. Reserve time for fixes and rehearsal; the PowerPoint remains an older snapshot.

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
| [xSyncrAI-028](xSyncrAI-028.md) | Create owner-managed client upload requests | Done | Hao Huynh |
| [xSyncrAI-036](xSyncrAI-036.md) | Implement case list and detail APIs | In Review | Unassigned |
| [xSyncrAI-037](xSyncrAI-037.md) | Implement validated corrections and evidence links | In Review | Unassigned |
| [xSyncrAI-038](xSyncrAI-038.md) | Submit immutable analysis requests | In Review | Unassigned |
| [xSyncrAI-042](xSyncrAI-042.md) | Implement summary and evaluation read APIs | Done | Unassigned |
| [xSyncrAI-043](xSyncrAI-043.md) | Design the bounded LangGraph pipeline | Done | Unassigned |
| [xSyncrAI-044](xSyncrAI-044.md) | Build a simple end-to-end graph | Done | Unassigned |
| [xSyncrAI-045](xSyncrAI-045.md) | Implement durable workflow jobs and leases | In Review | Unassigned |
| [xSyncrAI-046](xSyncrAI-046.md) | Implement source-aware extraction and validation | Done | Unassigned |
| [xSyncrAI-047](xSyncrAI-047.md) | Implement exact-first matching and ambiguity handling | In Review | Unassigned |
| [xSyncrAI-048](xSyncrAI-048.md) | Implement deterministic reconciliation rules | Done | Unassigned |
| [xSyncrAI-049](xSyncrAI-049.md) | Generate grounded explanations with a fallback | Done | Unassigned |
| [xSyncrAI-050](xSyncrAI-050.md) | Integrate workflow output and auto-clear policy | Done | Unassigned |
| [xSyncrAI-051](xSyncrAI-051.md) | Build the authenticated Material UI shell | Done | Unassigned |
| [xSyncrAI-052](xSyncrAI-052.md) | [Build account and organization onboarding pages](../openspec/changes/archive/2026-11-05-build-owner-account-pages/proposal.md) | Done | Unassigned |
| [xSyncrAI-053](xSyncrAI-053.md) | Build the overview page | Done | Unassigned |
| [xSyncrAI-054](xSyncrAI-054.md) | Build batches and evidence-library pages | Done | Unassigned |
| [xSyncrAI-057](xSyncrAI-057.md) | Build the exception queue page | In Review | Unassigned |
| [xSyncrAI-058](xSyncrAI-058.md) | Build the case review workspace (read-only preparatory slice) | In Progress | Hao Huynh |
| [xSyncrAI-060](xSyncrAI-060.md) | Automate the three-service connectivity smoke test | Done | Unassigned |
| [xSyncrAI-069](xSyncrAI-069.md) | Automate first-prototype acceptance verification | To Do | Unassigned |
| [xSyncrAI-070](xSyncrAI-070.md) | Add an optional Anthropic extraction provider | In Review | Hao Huynh |
| [xSyncrAI-071](xSyncrAI-071.md) | [Integrate live agentic matching into the owner workflow](../openspec/changes/integrate-live-agentic-matching/proposal.md) | In Review | Unassigned |
| [xSyncrAI-072](xSyncrAI-072.md) | Integrate live OpenAI invoice-field extraction into the owner workflow | To Do | Unassigned |

For work planned through OpenSpec, link the corresponding change from the task file. OpenSpec proposals, specifications, designs, and implementation checklists remain under `openspec/`; link to those artifacts rather than duplicating their checklists here.

For project-aware planning and delivery, use the [xSyncrAI OpenSpec wrappers](../README.md#project-specific-openspec-skills). They link task records to OpenSpec artifacts and keep JSON-backed story tracking consistent without duplicating designs/checklists.

New to this workflow? Follow the [first-story walkthrough](../README.md#walk-through-your-first-story) for copyable prompts and expected results at each step.
