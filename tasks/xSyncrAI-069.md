# xSyncrAI-069 — Automate first-prototype acceptance verification

| Field | Value |
| --- | --- |
| Status | Done — accepted change archived |
| Owner | Unassigned |
| Phase / scope | Phase 2 / MVP 1 core; historical demo order 22 |
| Dependencies | 001–028, 036–054, 057–060, 063, 070–077; see the authoritative [backlog record](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-069--automate-first-prototype-acceptance-verification) |
| Independent work | 064 remains In Progress and is not a dependency or completion condition |
| OpenSpec change | [automate-owner-application-acceptance](../openspec/changes/archive/2026-11-29-automate-owner-application-acceptance/proposal.md) |

## Objective and confirmed scope — November 28, 2026

Expand the November 19 CSV prototype gate to cover the current delivered application before the final pass and demo rehearsal. The user confirms Done and In Review stories are completed for this scope, and 077 is completed despite its stale tracking status. This task update does not change other stories' statuses or claim fresh acceptance evidence. Full criteria and exact dependencies live in the [backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-069--automate-first-prototype-acceptance-verification).

Plan one documented command with a story-to-scenario coverage matrix across accounts/access, supported CSV/EML/PDF intake, safe evidence/provenance, real durable processing, matching assistance, integrated PDF extraction, overview/queue/progress, full correction/rerun/decision/history review, Evaluation publication/browsing and recovery. Include delivered 073–077 presentation and interactions against the [mock](../mocks/index.html) and [walkthrough](../mocks/README.md), with desktop/narrow and keyboard/focus/reduced-motion regressions. Reuse completed story evidence and focused API/offline checks where a capability is standalone: 028 owner request APIs and 070 optional extraction provider do not imply a completed client journey or integrated Anthropic browser path.

Evaluation capability is covered with clearly identified development reports, including unavailable/unmeasured/zero distinctions, authorized reads and persistence. Genuine held-out execution, model-quality metrics and independent report publication remain owned by 064 and do not block 069. Link its real report only if available; do not fabricate measured quality or turn development evidence into a held-out claim.

## Verification approach and boundaries

Reuse [060 connectivity lifecycle](xSyncrAI-060.md), [063 recovery matrix](xSyncrAI-063.md), existing `scripts/verify_*` runners and `frontend/acceptance/` flows instead of duplicating their implementations. Preserve the quick smoke command. Run real service/database/browser paths with isolated synthetic fixtures; cover interruption, retries, stale/superseded results, denied origins/roles/tenants, source safety and owned-resource cleanup. Record current source/build/schema identity, stage results, coverage and platform limitations; unexpected assertion or cleanup failure must fail the command.

Provider coverage defaults to deterministic/offline recorded replay with existing [071 live evidence](xSyncrAI-071.md) and [072 live evidence](xSyncrAI-072.md) linked. New paid calls require separately bounded authorization. Runtime inputs never include evaluation answer labels; model suggestions are not confirmed relationships, and clearance never authorizes payment.

Client-intake completion and the full client scope of 061/062, stretch work and the complete MVP demonstration under 065 remain separate. Retain owner file-safety checks here. The sequence is 069 E2E execution and failure fixes, then the final visual/documentation pass and demo rehearsal against an identified build; 064 continues independently.

## Implementation and review handoff — November 29, 2026

**27/27 implementation tasks complete.** Implemented [the acceptance command and guide](../localdev/owner_acceptance/README.md) under [automate-owner-application-acceptance](../openspec/changes/archive/2026-11-29-automate-owner-application-acceptance/tasks.md). Run from the repository root:

```bash
./scripts/acceptance.sh
```

The full command passed A01–A10 in **32 minutes 42 seconds** on fixed source: [reviewed result](evidence/xSyncrAI-069/acceptance-result.json), [complete local report](../output/owner-acceptance/xs069-e0300cdc51d64c158c28bc46cad3619c/report.json). It reconciles 60 dependencies and 12 required assertion groups, retains 111 captures, records actual schema heads and deployment/input hashes, and reports all 57 remaining registered resource checks passed. Source and frontend build identity matched; paid calls were zero; neighboring sentinel survived; temporary credentials were removed.

The user approved an exact exception for three 064 host-side verifier imports. Negative import tests, build-context checks and real runtime-image probes preserve the runtime boundary; 064 implementation and dependency status remain unchanged. Harness corrections cover current Compose mounts/bootstrap/liveness, retained-demo preservation, bounded DOM transitions, explicit pending-PDF keyboard navigation and a history wait covering lease recovery. Earlier failures and their diagnoses remain in [implementation evidence](evidence/xSyncrAI-069/implementation-progress.md); none were relabeled as passes.

Additional executed verification includes 403 local tooling tests, 502 fixture tests plus six actual container probes, 806 workflow checks, 630 frontend tests plus five contract-consumer checks, and 805 backend tests with ten documented platform skips. Focused real startup/interruption/cleanup-failure controls exited nonzero, removed owned resources and preserved neighbors. See the evidence log for commands, source timing and limitations.

Reviewed desktop/narrow captures and sampled comparisons to the pinned mock. Platform: macOS arm64, Python 3.13.18, Node 24.22.1, pinned Chromium and Docker Linux probes. Native screen-reader/OS-focus behavior remains manual. Mixed-currency totals wrap more heavily than the illustrative narrow mock; retain that observation for the separate final visual pass. Offline/development evidence establishes no live-model reliability or held-out quality claim.

At implementation handoff, status was In Review and no commit, push, spec sync or archive had been performed.

## Sync and archive — November 29, 2026

User authorized sync and archival. Sync assessment found no delta specs (`skip_specs: true`): maintained specifications remain unchanged. All 37 maintained specs validated, with four existing long-requirement warnings; the completed change passed strict validation and CLI task counts confirmed 27/27. Archived as [2026-11-29-automate-owner-application-acceptance](../openspec/changes/archive/2026-11-29-automate-owner-application-acceptance/proposal.md). Full-gate acceptance evidence above is preserved.

Status **Done**, owner Unassigned. Final visual/documentation pass and demo rehearsal remain separate; 064 remains independent. No commit or push.
