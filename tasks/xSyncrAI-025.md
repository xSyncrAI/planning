# xSyncrAI-025 — Serve scoped evidence safely

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | [013](xSyncrAI-013.md), [023](xSyncrAI-023.md), [024](xSyncrAI-024.md): In Review |
| OpenSpec change | [serve-scoped-evidence](../openspec/changes/archive/2026-11-11-serve-scoped-evidence/proposal.md) |

## Objective and confirmed decisions

Deliver [025 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-025--serve-scoped-evidence-safely) using existing transaction-bound authorization and validated private readers. The user confirmed owner/reviewer/viewer read access and PDF inline, TXT/EML inert plain text, CSV attachment responses. Retrieval preserves original bytes and requires successful security validation independently of normalization outcomes.

The [requirements](../openspec/changes/archive/2026-11-11-serve-scoped-evidence/specs/evidence-content-access/spec.md), [design](../openspec/changes/archive/2026-11-11-serve-scoped-evidence/design.md) and [implementation checklist](../openspec/changes/archive/2026-11-11-serve-scoped-evidence/tasks.md) own detailed behavior, resource limits and acceptance. Experience reference: [Evidence Library and case Source evidence tabs](../mocks/index.html), [walkthrough](../mocks/README.md). UI implementation, 026 audit/provenance, 027 finalization and internal workflow access remain separate.

No unresolved product decision remains. Prerequisite foundations are delivered but still In Review; their statuses and remaining obligations are unchanged.

## Proposal verification

All four planning artifacts are complete. `openspec validate serve-scoped-evidence --strict` and `openspec validate --all --strict` passed (26 items). `python3 scripts/render_backlog.py --check`, local links/anchors, artifact containment and whitespace checks passed. Story status/owner and prerequisite statuses are unchanged; the task index adds only 025's row.

Implementation, runtime acceptance and browser review are pending; no service tests were run for this planning-only change. No persistent migration, commit, push, sync or archive is included.

## Delivery ready for review

The scoped GET endpoint serves verified original evidence to current owner,
reviewer and viewer memberships. PDF is inline, TXT/EML inert plain text and CSV
an attachment, with safe bounded filenames, exact lengths and no-store/nosniff
headers. Unsafe/unvalidated evidence remains inaccessible; normalization is an
independent state. Bounded immutable preparation finishes inside transaction
read authority; client delivery retains neither database nor original-file locks.

The existing route-policy middleware was converted to direct ASGI pass-through
to keep content-slot ownership through the actual send; a full-middleware blocked
send test verifies this. This implements the approved bounded-memory design
without changing route classification or permission policy. The restricted
application role already had required document/validation SELECT privileges;
no migration was added or applied to persistent environments.

Verification:

- Backend `make check POETRY=.venv/bin/poetry`: lint/format, **344 passed**, ten Linux-only skips on macOS and application contracts passed. Focused content tests cover 15 cases including captured-byte corruption, reader-exit failure, filename/header safety, missing/symlink storage, capacity, delivery timeout/disconnect, cancelled preparation and actual middleware send ownership.
- Non-root Linux `validation-check` image: **112 passed**, one native-platform test skipped (its macOS counterpart passed). An upstream FastAPI TestClient/httpx deprecation warning remains.
- `backend/.venv/bin/python -m database.verify_content`: real owner sessions and all read roles, restricted-role/RLS access, pool saturation, blocked-authority deadline/recovery, foreign/missing denial, security gating, tampered/missing/symlink storage, revocation serialization, reset exclusion and bounded client database I/O passed on disposable PostgreSQL.
- `backend/.venv/bin/python -m scripts.verify_content_demo`: final disposable Linux/Compose run passed real ClamAV, every source profile and exact response bytes, malware denial, normalized/deferred/unsupported/mapping-failed originals, tenant denial, restart persistence and tampered/missing private storage. Only harness-owned resources were removed.
- Database aggregate verification passed **61 acceptance groups**; focused authorization, validation and normalization verifiers passed, including fresh/prior-head/catalog and downgrade/re-upgrade checks. Persistent developer databases were not used.
- Workflow `make check` passed **65 tests**; frontend Node 24 `npm run check` passed **78 tests** plus consumer verification. HTTP candidate **6.1.0** and synchronized consumer snapshots passed aggregate checks; historical releases are unchanged.
- Strict OpenSpec validation passed **26 items**; generated-backlog consistency, scoped local links/anchors, artifact containment and whitespace checks passed. Final tracking checks repeat these after this record is updated. Local-development regressions passed **324 tests**. Socket/process inspection checks were rerun outside the sandbox after sandbox restrictions prevented local sockets and process-identity reads.

Backend-only delivery supports the mock Evidence Library/Source evidence use
cases through real content retrieval; later UI stories own rendering and no
manual browser review is claimed. Inline PDF uses the browser renderer. CSV
remains original evidence, including formula-like text. OS-level blocked local
filesystem calls cannot be forcibly interrupted; preparation checks bounded
chunks/deadlines and reset excludes owned readers. Delivery already authorized
before revocation can complete. Content slots are per process and deployment
must size aggregate capacity accordingly.

Status is **In Review**, Unassigned; prerequisite story statuses are unchanged.
User review remains pending. No commit, push, sync or archive occurred. Next
workflow after review is separately authorized `$xsyncrai-archive xSyncrAI-025`.

## Specification sync and archive — 2026-11-11

The user requested specification sync and archival of `serve-scoped-evidence`.
CLI checks confirmed all four artifacts and 11/11 implementation tasks complete.
Created the [maintained evidence-content-access specification](../openspec/specs/evidence-content-access/spec.md), preserving the authored Purpose, all nine requirements and their scenarios; post-sync comparison found no remaining delta differences. Strict maintained-spec validation passed for all 26 capabilities before archival.

Archived the change at the linked archive location and refreshed relocation-sensitive links. Story status remains **In Review**, Unassigned: this archival request does not assert a separate completed user acceptance review. Existing runtime evidence and prerequisite statuses are preserved. No runtime code changed, and service tests were not rerun for this specification/documentation operation. No commit or push occurred.

Final strict maintained-spec and archived-task validation, local links/anchors, empty active-change inventory, generated-backlog consistency and whitespace checks passed. Next step is user acceptance review and any explicitly requested delivery-status update; no further workflow was started.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
