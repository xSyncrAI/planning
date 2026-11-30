# xSyncrAI tasks

## Expanded processing pipeline — November 29, 2026

[xSyncrAI-078](xSyncrAI-078.md) is **Done**, owner Unassigned. All 24 items in [expand-visual-processing-pipeline](../openspec/changes/archive/2026-11-29-expand-visual-processing-pipeline/proposal.md) are complete: approved stage illustrations, visual request distribution, concurrent/blocked activity, independent live/recap state and freshness, immutable accepted-run outcome categories, expandable real request inspection and post-terminal recovery. [Verification evidence](evidence/xSyncrAI-078/verification.md) records 661 frontend tests, 77 backend tests, disposable database/API checks, contract validation, final-build matched 1440px/390px captures and legacy 074 browser regression. User review accepted the pipeline, scroll correction and card styling. Both maintained capabilities are synced and the change is archived; the local demo frontend is updated. The existing 074 delivery remains Done.

## Current E2E gate — November 28, 2026

[069](xSyncrAI-069.md) now covers the current delivered owner application, superseding the narrower prototype scope and deferrals in the historical plans below. Treat Done/In Review as completed for its coverage baseline; the user also confirms 077 is completed despite stale tracking. Include supported PDF processing, live-assistance recorded replay, full review actions/history, Evaluation capability and 073–077 experience regressions. Preserve 060 quick smoke and reuse 063 recovery coverage. **064 is independent and does not block 069**; genuine held-out results are not required for this gate. Historical order tags do not add that dependency.

Next: propose/run 069, fix and rerun E2E failures, then perform the final visual/documentation pass and rehearse the demo against a pinned build. Full client intake and 065 full-MVP acceptance remain separate. No new E2E result or other-story status change is asserted by this update.


## Review experience visual parity — November 26, 2026

[xSyncrAI-077](xSyncrAI-077.md) captures the user-requested correction of shared-shell, review-queue and case-workspace differences from the final mock. Its detailed brief inventories G01–G14 and requires a complete gap audit, real data/authority preservation, matched desktop/390px visual evidence and independent comparison before completion. Status **In Progress**, owner Unassigned; [proposal](../openspec/changes/archive/2026-11-27-align-review-workspace-with-mock/proposal.md) archived November 27 with explicit user authorization and three incomplete acceptance tasks. Specs are synced, implementation and manual validation are recorded; final visual evidence, full matrix coverage and retained-build reconciliation remain open. It is additional to the earlier dated 12-story list below, whose order tags are unchanged.

073/075 retain their delivered and archived behavior; new correction notes clarify that their checks did not establish complete mock parity. 058 is now In Review with archived functional completion and links this presentation work while retaining separate maintainer acceptance. Do not use this follow-up to mark any of those scopes complete without their own evidence.

## Agentic workflow completion — November 22, 2026

Shared backlog labels: **`next-deliverable`** and **`agentic-workflow-completion`**. Filter JSON stories by `labels`, or search these words in the generated Markdown. These labels identify the current 12-story deliverable scope; older `demo_focus` tags refer to the previous demo. Priorities and dependencies still determine execution order.

Current working list: the eight previously identified unfinished stories plus four mock-refresh follow-ups, **12 stories total**. This combines workflow/backend, UI and verification work; it is a scope list, not a promised one-week delivery schedule or a change to existing priorities/demo tags. 058 is In Progress with Hao Huynh; 072 is In Progress with its approved extraction plan; the other 10 stories are To Do after reconciling the incoming branch. Story dependencies in the backlog determine implementation order; rows below are grouped by responsibility.

| Order | Area | Story | Work |
| --- | --- | --- | --- |
| 01 | Workflow and backend | [xSyncrAI-072](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-072--integrate-live-openai-invoice-field-extraction-into-the-owner-workflow) | Integrate live OpenAI invoice-field extraction into the owner workflow |
| 02 | Workflow and backend | [xSyncrAI-040](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-040--implement-scoped-reviewer-decisions) | Implement scoped reviewer decisions |
| 03 | Workflow and backend | [xSyncrAI-041](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-041--implement-reruns-and-case-history-apis) | Implement reruns and case history APIs |
| 04 | Review experience and mock refresh | [xSyncrAI-073](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-073--apply-the-refreshed-blue-slate-and-indigo-application-theme) | Apply the refreshed blue-slate and indigo application theme |
| 05 | Review experience and mock refresh | [xSyncrAI-074](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-074--show-durable-batch-progress-with-an-animated-stage-carousel) | Show durable batch progress with an animated stage carousel |
| 06 | Review experience and mock refresh | [xSyncrAI-075](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-075--refresh-review-queue-cards-row-navigation-and-pending-badges) | Refresh review queue cards, row navigation and pending badges |
| 07 | Review experience and mock refresh | [xSyncrAI-076](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-076--present-reconciliation-checks-as-prioritized-outcome-cards) | Present reconciliation checks as prioritized outcome cards |
| 08 | Review experience and mock refresh | [xSyncrAI-058](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-058--build-the-case-review-workspace) | Build the case review workspace |
| 09 | Verification and evaluation | [xSyncrAI-063](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-063--test-workflow-recovery-and-stale-result-safety) | Test workflow recovery and stale-result safety |
| 10 | Verification and evaluation | [xSyncrAI-059](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-059--build-the-evaluation-page) | Build the evaluation page |
| 11 | Verification and evaluation | [xSyncrAI-064](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-064--run-held-out-reconciliation-and-ai-evaluation) | Run held-out reconciliation and AI evaluation |
| 12 | Verification and evaluation | [xSyncrAI-069](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-069--automate-first-prototype-acceptance-verification) | Automate first-prototype acceptance verification |

Order tags run from **`next-deliverable-order-01`** through **`next-deliverable-order-12`**, with a numeric `deliverable_order` in JSON for sorting. This is the recommended completion sequence and respects dependencies within the selected set; independent preparation can proceed in parallel. 058 remains In Progress; this ordering does not undo work already started. Story 069 is scheduled last as the integration checkpoint, but its current prototype acceptance must be revised before it can verify the entire new deliverable.

073 supplies the shared theme; 076 supplies the refreshed checks presentation reused by 058, which retains full review actions. 074 must use real job telemetry, not the mock’s timing or designer controls. Existing 069 acceptance covers the earlier prototype and must be reviewed during planning before claiming it verifies every newly added feature.

**Unassigned backlog gap:** user-configurable exception handling and guardrails are documented in the product plan but still need a dedicated story. They are additional to these 12, not silently counted as implemented or covered by the UI refresh. The separately discussed batch-results destination also remains a design gap.

## Mock refresh follow-up — November 22, 2026

Stories [073](xSyncrAI-073.md)–[076](xSyncrAI-076.md) capture the approved mock refresh for production: shared theme, real batch progress/carousel, summary-card queue filtering and row navigation, and prioritized check cards. All are To Do; original completed stories retain their status. 076 coordinates with existing 058 for the full review workspace. Mock animation Previous/Next and Auto-play remain design tools, not production job controls. The separately discussed batch-results destination remains a design gap, not an implemented mock screen or an acceptance claim in these four stories.

## Review acceptance — November 22, 2026

The user accepted the stable, working current version and requested all 15 stories in review be marked Done: xSyncrAI-013, xSyncrAI-015, xSyncrAI-022, xSyncrAI-023, xSyncrAI-024, xSyncrAI-025, xSyncrAI-026, xSyncrAI-036, xSyncrAI-037, xSyncrAI-038, xSyncrAI-045, xSyncrAI-047, xSyncrAI-057, xSyncrAI-070, xSyncrAI-071. The backlog JSON, generated Markdown, task status summaries, and index now reflect that acceptance. Earlier dated pending-review statements below and in task narratives are historical and superseded by this acceptance; recorded scope and implementation limitations remain. No PR merge or OpenSpec archival is implied.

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
| [xSyncrAI-013](xSyncrAI-013.md) | Enforce organization and role authorization | Done | Unassigned |
| [xSyncrAI-014](xSyncrAI-014.md) | Implement local password recovery | Done | Unassigned |
| [xSyncrAI-015](xSyncrAI-015.md) | Test the complete owner account lifecycle | Done | Unassigned |
| [xSyncrAI-016](xSyncrAI-016.md) | Define the synthetic scenario and label contract | Done | Hao Huynh |
| [xSyncrAI-017](xSyncrAI-017.md) | Generate deterministic structured records | Done | Unassigned |
| [xSyncrAI-018](xSyncrAI-018.md) | Generate invoice PDFs and supplier emails | Done | Unassigned |
| [xSyncrAI-019](xSyncrAI-019.md) | Separate development and held-out labels | Done | Unassigned |
| [xSyncrAI-020](xSyncrAI-020.md) | Generate repeated and adversarial exceptions | Done | Unassigned |
| [xSyncrAI-021](xSyncrAI-021.md) | Provide seed, reset, and demo fixtures | Done | Unassigned |
| [xSyncrAI-022](xSyncrAI-022.md) | Implement owner batches and file staging | Done | Unassigned |
| [xSyncrAI-023](xSyncrAI-023.md) | Validate and quarantine uploaded files | Done | Unassigned |
| [xSyncrAI-024](xSyncrAI-024.md) | Normalize structured records and source metadata | Done | Unassigned |
| [xSyncrAI-025](xSyncrAI-025.md) | Serve scoped evidence safely | Done | Unassigned |
| [xSyncrAI-026](xSyncrAI-026.md) | Record intake audit and field provenance | Done | Unassigned |
| [xSyncrAI-027](xSyncrAI-027.md) | Finalize intake and recover partial uploads | Done | Unassigned |
| [xSyncrAI-028](xSyncrAI-028.md) | Create owner-managed client upload requests | Done | Hao Huynh |
| [xSyncrAI-036](xSyncrAI-036.md) | Implement case list and detail APIs | Done | Unassigned |
| [xSyncrAI-037](xSyncrAI-037.md) | Implement validated corrections and evidence links | Done | Unassigned |
| [xSyncrAI-038](xSyncrAI-038.md) | Submit immutable analysis requests | Done | Unassigned |
| [xSyncrAI-040](xSyncrAI-040.md) | Implement scoped reviewer decisions | In Review | Unassigned |
| [xSyncrAI-041](xSyncrAI-041.md) | Implement reruns and case history APIs | In Review | Unassigned |
| [xSyncrAI-042](xSyncrAI-042.md) | Implement summary and evaluation read APIs | Done | Unassigned |
| [xSyncrAI-043](xSyncrAI-043.md) | Design the bounded LangGraph pipeline | Done | Unassigned |
| [xSyncrAI-044](xSyncrAI-044.md) | Build a simple end-to-end graph | Done | Unassigned |
| [xSyncrAI-045](xSyncrAI-045.md) | Implement durable workflow jobs and leases | Done | Unassigned |
| [xSyncrAI-046](xSyncrAI-046.md) | Implement source-aware extraction and validation | Done | Unassigned |
| [xSyncrAI-047](xSyncrAI-047.md) | Implement exact-first matching and ambiguity handling | Done | Unassigned |
| [xSyncrAI-048](xSyncrAI-048.md) | Implement deterministic reconciliation rules | Done | Unassigned |
| [xSyncrAI-049](xSyncrAI-049.md) | Generate grounded explanations with a fallback | Done | Unassigned |
| [xSyncrAI-050](xSyncrAI-050.md) | Integrate workflow output and auto-clear policy | Done | Unassigned |
| [xSyncrAI-051](xSyncrAI-051.md) | Build the authenticated Material UI shell | Done | Unassigned |
| [xSyncrAI-052](xSyncrAI-052.md) | [Build account and organization onboarding pages](../openspec/changes/archive/2026-11-05-build-owner-account-pages/proposal.md) | Done | Unassigned |
| [xSyncrAI-053](xSyncrAI-053.md) | Build the overview page | Done | Unassigned |
| [xSyncrAI-054](xSyncrAI-054.md) | Build batches and evidence-library pages | Done | Unassigned |
| [xSyncrAI-057](xSyncrAI-057.md) | Build the exception queue page | Done | Unassigned |
| [xSyncrAI-058](xSyncrAI-058.md) | Build the case review workspace ([functional completion](../openspec/changes/archive/2026-11-27-complete-case-review-functionality/proposal.md)) | In Review | Hao Huynh |
| [xSyncrAI-059](xSyncrAI-059.md) | [Build the evaluation page](../openspec/changes/archive/2026-11-28-build-evaluation-workspace/proposal.md) | In Review | Unassigned |
| [xSyncrAI-060](xSyncrAI-060.md) | Automate the three-service connectivity smoke test | Done | Unassigned |
| [xSyncrAI-063](xSyncrAI-063.md) | [Test workflow recovery and stale-result safety](../openspec/changes/archive/2026-11-27-test-workflow-recovery-safety/proposal.md) | In Review | Unassigned |
| [xSyncrAI-064](xSyncrAI-064.md) | [Run held-out reconciliation and AI evaluation](../openspec/changes/run-heldout-reconciliation-evaluation/proposal.md) | In Progress | Unassigned |
| [xSyncrAI-069](xSyncrAI-069.md) | [Automate first-prototype acceptance verification](../openspec/changes/archive/2026-11-29-automate-owner-application-acceptance/proposal.md) | Done | Unassigned |
| [xSyncrAI-070](xSyncrAI-070.md) | Add an optional Anthropic extraction provider | Done | Hao Huynh |
| [xSyncrAI-071](xSyncrAI-071.md) | [Integrate live agentic matching into the owner workflow](../openspec/changes/integrate-live-agentic-matching/proposal.md) | Done | Unassigned |
| [xSyncrAI-072](xSyncrAI-072.md) | [Integrate live OpenAI invoice-field extraction into the owner workflow](../openspec/changes/archive/2026-11-24-integrate-live-invoice-extraction/proposal.md) | Done | Unassigned |
| [xSyncrAI-073](xSyncrAI-073.md) | Apply the refreshed blue-slate and indigo application theme — [archived](../openspec/changes/archive/2026-11-25-apply-blue-slate-indigo-theme/proposal.md) | Done | Unassigned |
| [xSyncrAI-074](xSyncrAI-074.md) | [Show durable batch progress with an animated stage carousel](../openspec/changes/archive/2026-11-25-show-durable-batch-progress/proposal.md) | Done | Unassigned |
| [xSyncrAI-075](xSyncrAI-075.md) | [Refresh review queue cards, row navigation and pending badges](../openspec/changes/archive/2026-11-25-refresh-review-queue/proposal.md) | Done | Unassigned |
| [xSyncrAI-076](xSyncrAI-076.md) | Present reconciliation checks as prioritized outcome cards — [archive](../openspec/changes/archive/2026-11-25-present-prioritized-check-outcomes/proposal.md) | Done | Unassigned |
| [xSyncrAI-077](xSyncrAI-077.md) | [Align the review queue and case workspace with the mock](../openspec/changes/archive/2026-11-27-align-review-workspace-with-mock/proposal.md) | In Progress | Unassigned |
| [xSyncrAI-078](xSyncrAI-078.md) | [Expand the animated processing pipeline with visual workload and outcomes](../openspec/changes/archive/2026-11-29-expand-visual-processing-pipeline/proposal.md) | Done | Unassigned |

For work planned through OpenSpec, link the corresponding change from the task file. OpenSpec proposals, specifications, designs, and implementation checklists remain under `openspec/`; link to those artifacts rather than duplicating their checklists here.

For project-aware planning and delivery, use the [xSyncrAI OpenSpec wrappers](../README.md#project-specific-openspec-skills). They link task records to OpenSpec artifacts and keep JSON-backed story tracking consistent without duplicating designs/checklists.

New to this workflow? Follow the [first-story walkthrough](../README.md#walk-through-your-first-story) for copyable prompts and expected results at each step.
