# xSyncrAI-027 — Finalize intake and recover partial uploads

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | [022](xSyncrAI-022.md), [023](xSyncrAI-023.md), [026](xSyncrAI-026.md): In Review, unchanged |
| OpenSpec change | [finalize-owner-intake](../openspec/changes/archive/2026-11-11-finalize-owner-intake/proposal.md) |

## Delivered behavior

Implements [027 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-027--finalize-intake-and-recover-partial-uploads). The protected finalization API atomically records an immutable receipt, included/excluded membership, validated-document promotion, batch readiness and safe actor-attributed audit. The user accepted explicit failed-file exclusion with retained history on November 11, 2026. Current owner/reviewer write authority is preserved.

Canonical-set retries return the original receipt. New admission closes at finalization; admitted-upload replay preserves the complete original ordered mapping. Pending security validation blocks readiness; normalization/extraction remains independent. Excluded security-failed originals remain retained and inaccessible. Existing explicit expired-attempt cleanup safely recovers interrupted removal without deleting admitted evidence. No filesystem/database atomicity is claimed.

Details: [requirements](../openspec/changes/archive/2026-11-11-finalize-owner-intake/specs/owner-evidence-intake/spec.md), [storage requirements](../openspec/changes/archive/2026-11-11-finalize-owner-intake/specs/evidence-case-storage/spec.md), [design](../openspec/changes/archive/2026-11-11-finalize-owner-intake/design.md), [checklist](../openspec/changes/archive/2026-11-11-finalize-owner-intake/tasks.md) and [API/deployment guide](../backend/INTAKE.md#explicit-owner-intake-finalization-027). Relevant mock flows: New batch, progress, Batches and Evidence Library; browser implementation remains 054. No cases, analysis, client submission finalization or business outcomes are created here.

## Verification

Executed November 11, 2026 using synthetic data and disposable targets:

- Backend `make check POETRY=.venv/bin/poetry`: formatting/lint, 352 tests and local contract checks passed; 10 platform-specific skips on macOS. Initial sandbox socket denials were resolved by rerunning with localhost access.
- `docker build --target validation-check --tag xsyncrai-027-validation-check -f backend/Dockerfile .`: non-root Linux isolation/parser/content/provenance checks passed, 120 tests with one native-host check skipped. Only the existing upstream TestClient deprecation warning appeared.
- `backend/.venv/bin/python -m database.verify_finalization`: passed populated upgrade, empty downgrade/re-upgrade, populated receipt downgrade refusal, capability/tenant denial, atomic rollback, concurrent finalizers, canonical-set/lost-response replay, upload and attestation/fence races, current authority, safe HTTP inspection, deferred finalized PDF, real-byte retrieval/integrity, unchanged upload mapping and cleanup deletion-failure/crash recovery.
- Standalone `database.verify_intake`, `database.verify_validation`, `database.verify_normalization`, `database.verify_content` and `database.verify_provenance` via the backend interpreter: passed.
- `backend/.venv/bin/python -m database.verify`: all 61 acceptance groups passed, PostgreSQL 18.6; disposable clusters removed.
- Contract candidate 7.0.0 published locally with migration guidance and synchronized frontend/workflow copies; `backend/.venv/bin/python scripts/contracts.py check` passed. Prior release snapshots remain unchanged. Publication is not review approval.
- Strict OpenSpec validation, backlog consistency, local documentation targets/anchors and diff checks passed.

## Review and limitations

All 12 implementation tasks are complete, with acceptance evidence recorded above; no blocking implementation questions remain. Persistent developer databases were not migrated or reset. Deployments must explicitly apply app_0012 before this API revision; populated rollback retains receipts and uses a forward correction. Intake ready does not guarantee current filesystem availability or successful business interpretation; downstream readers still enforce integrity and authority.

On November 11, 2026 the user requested specification sync and archival after delivery. Synced five owner-intake requirements and four storage requirements into [owner-evidence-intake](../openspec/specs/owner-evidence-intake/spec.md) and [evidence-case-storage](../openspec/specs/evidence-case-storage/spec.md), preserving their existing purposes and scenarios. Verified every delta requirement before moving the complete change to the archive linked above. All 27 maintained specs validated; the two changed capabilities passed strict validation. Archive/task links, empty active-change inventory, backlog consistency and diff checks passed. Story/task/index are Done based on delivered acceptance evidence and the archival request; dependency statuses are unchanged.

No commit or push occurred. No further workflow was started. Contract candidate publication/review state is unchanged by OpenSpec archival.
