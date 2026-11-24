# xSyncrAI-072 — Integrate live OpenAI invoice-field extraction into the owner workflow

| Field | Value |
| --- | --- |
| Status | Done — 19/19 complete; accepted and archived November 24, 2026 |
| Owner | Unassigned |
| Priority / scope | P1 / Core — current agentic workflow deliverable order 01 |
| Dependencies | xSyncrAI-046, 023, 025, 027, 037, 038, 039, 045, 050, 057 |
| OpenSpec change | [integrate-live-invoice-extraction](../openspec/changes/archive/2026-11-24-integrate-live-invoice-extraction/proposal.md) |

## Objective and existing coverage

Connect live OpenAI invoice header/line extraction to the persisted owner evidence workflow. See [backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-072--integrate-live-openai-invoice-field-extraction-into-the-owner-workflow).

[046](xSyncrAI-046.md) already delivers standalone supported text-layer PDF extraction, exact citations, validation and recorded live synthetic evidence. Reuse that implementation rather than creating another extraction adapter. [070](xSyncrAI-070.md) adds an optional Anthropic provider; it is not a prerequisite. [071](xSyncrAI-071.md) remains live matching assistance over deterministic CSV/EML inputs and does not depend on this story.

The original integration gap spanned PDF intake/readiness, case publication, immutable source hydration, durable execution/accounting, replay, guarded import and case inspection. This change extends [Start analysis](../backend/ANALYSIS.md) and the [integrated pipeline](../agentic-workflow/PIPELINE.md) with explicit PDF contracts; activation remains opt-in and live acceptance is pending.

## Original capture boundaries and planning questions (November 20)

- Use supported text-layer PDF invoices with authorized reference evidence. Keep CSV extraction, reconciliation arithmetic and application clearance authority deterministic. Missing or uncertain required fields remain blockers; no fabricated values or payment authority.
- Retain independently validated exact source citations, correction lineage, immutable extraction output and actual provider/model/usage metadata. Existing case inspection should show extracted values, source links and truthful failure/unavailable state.
- Resolve where PDF extraction occurs relative to finalization and initial case creation: the current start lifecycle expects completed normalized invoice records. Define stable case/line identities and correction behavior before implementation.
- Define versioned request/result transport, persistence and replay compatibility, server-controlled live configuration, parser isolation, durable retry/lease limits and batch-level spend reservations. Replay/import must not spend again to verify recorded output.
- Review the inherited OpenAI metadata/usage validation follow-ups documented in [070](xSyncrAI-070.md#limitations) and its re-review notes before enabling integrated live execution.
- Proposed priority is P1; no demo order or dependency on 072 is added to 069/071. Confirm scheduling during proposal. OCR/scanned PDFs, general email interpretation, another provider and a full review workspace are outside this scope.

## Verification and next workflow

Planning capture authorized November 20, 2026. Existing 046 live evidence establishes the standalone capability, not integrated acceptance. Implementation, service verification and new live calls remain pending.

Plan offline tests for authorization, unsupported evidence, forged citations, invalid fields, correction/staleness, credential isolation, usage validation, deadlines, lease loss, replay without provider calls and idempotent import. Then separately authorize a bounded synthetic browser upload → finalization → Start analysis → actual OpenAI extraction → persisted case inspection smoke, including missing-field and outage evidence. Select the model and current pricing and obtain explicit total spend/request/retry limits before paid execution; earlier 046 authorization does not carry over.

Next workflow after the November 22 proposal: `$xsyncrai-apply xSyncrAI-072`. No implementation or new paid execution is authorized by the proposal itself.


## Proposal — November 22, 2026

The user confirmed one **Start analysis** action after credential-free supported PDF structural preparation; live extraction runs durably after start. Finalization retains its existing security-based boundary. Pending cases use stable document-occurrence/technical-line identities and unknown business fields. Original extraction remains immutable and reusable across jobs/reruns, while authorized corrections retain separate lineage. These decisions supersede the lifecycle/scheduling questions in the original capture above.

Plan: [proposal](../openspec/changes/archive/2026-11-24-integrate-live-invoice-extraction/proposal.md), [design](../openspec/changes/archive/2026-11-24-integrate-live-invoice-extraction/design.md), [four capability deltas](../openspec/changes/archive/2026-11-24-integrate-live-invoice-extraction/specs/) and [implementation checklist](../openspec/changes/archive/2026-11-24-integrate-live-invoice-extraction/tasks.md). The design covers bounded v4 transport, independent replay/import, supervisor-only credentials, durable document/batch/run reservations and inherited OpenAI adapter hardening. Existing mock Batches/Evidence/Case citation flows apply; 074 animation and full review decisions remain separate.

The proposed initial live PDF slice caps each frozen context at three supported PDFs within existing stricter byte/document/registry/line limits. Per-document extraction reuse preserves a future scaling path; increased capacity and large-batch performance verification are outside 072. This is proposed implementation design, not delivered capacity.

Remaining execution choices: supported model/token caps, current pricing and explicit total live spend/request/retry authorization. Prior 046/071 authorization does not transfer. Implementation, service/browser verification and live integrated acceptance remain pending; standalone extraction evidence is not integrated acceptance.

Planning verification: `openspec validate integrate-live-invoice-extraction --strict` passed. Backlog consistency and local link/diff checks are recorded with the proposal handoff. Story remains **To Do**, owner **Unassigned**; no implementation checkboxes are complete.


## Apply progress — November 22, 2026

Change `integrate-live-invoice-extraction`: **1/19 tasks complete**. Task 1.1 hardens the existing OpenAI adapter: strict usage types, reviewed returned-model identities, closed local response statuses and non-masking degraded/unrecorded attempt accounting. Added 31 zero-call SDK/compiled-graph regressions and documented standalone failure behavior. No PDF application integration is delivered by this prerequisite.

Verification from `agentic-workflow/`: `make check POETRY=.venv/bin/poetry` passed formatting/lint, **734 tests** and workflow contracts. The focused extraction plus matching/reconciliation attribution regression run passed **337 tests**. No live model calls occurred.

Pending design clarification before task 1.2 defines durable identities: how an explicit owner rerun recovers a known transient extraction failure after its call allowance is exhausted. Existing matching terminal-result reuse would otherwise retain the failed result. Recommended: an explicit owner rerun can create a new bounded attempt generation for known transient failures using remaining authorized-run allowance; completed extractions remain reusable and indeterminate dispatched calls never automatically repeat. The original failure and all reservations remain immutable. This is an open proposal, not an accepted plan revision or implementation.


Retry clarification accepted during apply: explicit owner reruns may retry known transient failures within remaining authorized batch/run budgets. Successful extraction is reused; indeterminate calls remain held for explicit recovery. The design/spec now define owner-submission-bound attempt generations without resetting aggregate accounting. This supersedes the pending clarification above; implementation continues.


Continued apply after the accepted retry clarification: **3/19 tasks complete**
(1.1, 1.2, 2.1). Added independent service-local v4 PDF contracts, explicit
owner-submission retry generation and planned-only frozen candidate schemas.
Aggregate checks compare both exporters without changing CURRENT or advertising
PDF runtime readiness. Both services passed 35 candidate tests; aggregate
`backend/.venv/bin/python scripts/contracts.py check` passed.

The backend now packages the canonical 046 parser as a narrow shared build input
with pdfplumber pinned to the workflow's 0.11.10. Eight parent-process tests pass.
The built `xsyncrai-pdf-072-api:local` image (`60daa89b4ded…`) passed actual
credential-free Linux preparation against all three synthetic workflow fixtures
with identical fingerprints and explicit unsupported-layout rejection. The
canonical Linux probe also passed timeout/cancellation reaping, output/memory
caps, denied filesystem/network/fork and scrubbed environment. No paid calls.

Durable preparation storage, readiness/publication, ledgers, orchestration,
application import, browser acceptance and live acceptance remain pending. These
foundation checks do not establish integrated PDF processing.


Preparation persistence/consumer completed: **4/19 tasks complete**. Explicit
`app_0022` adds separately fenced work, immutable preparations/technical source
anchors and interpretation storage reserved for guarded import. A separate PDF
slot runs alongside CSV/EML normalization without changing its deferred status.
`database.verify_pdf_preparation` passed disposable upgrade/rollback/re-upgrade,
concurrent claim/reclaim, invalid/fenced publication, post-lock expiry, atomic
anchors, role denials and populated-downgrade refusal. The Linux service probe
passed actual sealed admitted-byte reads and exact preparation publication.

Full checks now pass: backend `make check POETRY=.venv/bin/poetry` (**612 passed,
10 Linux-only skips**, lint/format/contracts); workflow same command (**769
passed**, lint/format/contracts). Backend socket tests required unsandboxed local
loopback access; their rerun passed. No provider calls or runtime PDF Start
activation occurred. Readiness/publication and later integration remain pending.


Pending PDF publication completed: **5/19 tasks complete**. `app_0023` preserves
historical producers and adds separate PDF readiness/publication with server-only
configuration, a PDF-specific capability gate and immutable owner-submission
retry generation. `database.verify_pdf_analysis_requests` passed real owner HTTP
readiness/capability denial, security-based finalization before preparation,
distinct identical-document cases, unknown initial values, injection rejection,
exact replay, stale context/capacity rollback and unchanged-input explicit rerun.
The capability peer is controlled test input; no runtime execution/live result
is claimed. Focused backend analysis/application/matching regressions: 55 passed.
Pending-field correction, durable provider execution/import and browser/live
acceptance remain open.


Pending-field corrections completed: **6/19 tasks complete**. `app_0024` adds
immutable, correctly typed prepared-region/document-anchor references without
adopting model values. The existing correction API/form distinguishes genuine
PDF references from extracted field values; case/field/line guards, rationale,
expected versions and unchanged original snapshots remain enforced. Contract
candidate **15.0.0** preserves actual CSV source responses and adds typed PDF
page/purpose metadata. Independent contract checks passed.

`database.verify_pdf_analysis_requests` passed pending header/line correction,
real missing-tax document anchors, foreign-case/line denial, exact replay and
stale-version checks with no provider calls. `database.verify_corrections` passed
the full CSV correction/source/version/role/CSRF/rollback regression suite. Its
historical reversible adoption test now pins 0013 before testing current head,
respecting later snapshot-retention guards. UI source/correction tests: **67
passed**; TypeScript checks passed. Durable extraction/accounting, execution,
guarded import and final browser/live acceptance remain pending.


Durable extraction ownership completed: **7/19 tasks complete**. `wf_0006`
adds private semantic document keys, owner-generation attempts, immutable call
records and persistent batch/run reservations using the existing shared
capability authorization namespace. `database.verify_pdf_extraction` passed
empty downgrade/re-upgrade, concurrent claims, runtime mutation denial,
explicit-only transient reopening, successful reuse across owner commands/run
budgets, crash-after-reservation charging, lease fencing and indeterminate
non-redispatch. Populated downgrade is refused. No SDK/provider calls occurred.
The supervisor broker, transport activation and end-to-end acceptance remain
pending; this ledger migration alone does not advertise PDF execution.


Supervisor protocol/budget enforcement completed: **9/19 tasks complete**.
The real Linux v4 supervisor/isolated graph child passed mock-SDK extraction,
complete mixed-registry execution, saved-record comparison and independent
provider-free replay. The separate IPC probe passed TSYNC secret-file/socket
denial and scrubbed credentials. `wf_0007` gates PDF job claims/capability;
legacy workers exclude PDF jobs. The key stays in the supervisor only.

Focused worker/broker/pipeline regressions: **46 passed**. Eleven broker cases
include one transient retry, generation reuse, saved-proposal crash recovery,
lease loss/cancellation, foreign/oversized frames and independently mismatched
preparation. The disposable verifier also passed concurrent final-slot batch/run
reservations, no second dispatch with unknown preceding outcome, immutable
charges and explicit-only transient generations. Limits/deployment/recovery are
documented in workflow README. HTTP/hydration/import activation and final
service/browser/live acceptance remain pending. All provider activity used SDK
mocks; no paid calls occurred.


Frozen transport, complete-context pipeline and replay completed: **12/19 tasks
complete**. `app_0025` retains historical helpers and adds exact PDF preparation/
security/origin authority for bounded admitted-byte hydration and frozen replay.
Real PostgreSQL verification passed revoked validation authority, preparation
fingerprint tampering, separate identical occurrences and historical envelope
reuse. The sync worker observes PDF-specific capability only when configured.
Local immutable contract candidate **16.0.0** adds gated v4 HTTP variants while
retaining prior releases and both planned schema candidates.

Focused workflow lint/format and transport/pipeline/broker/contracts checks:
**78 passed**. Backend sync/candidate regressions: **48 passed**. Complete-context
cases include mixed CSV/PDF shared quantity and duplicates, authoritative rejected
demand, target-independent shared checks, terminal failures retained in registry,
provider-free replay and forged value/span/profile/document/omission rejection.
Supervisor replay also rejects omitted blockers and changed comparison facts.
Guarded application adoption, accepted PDF inspection/UI and integrated browser/
live acceptance remain open; no paid calls occurred.


Guarded adoption and bounded inspection completed: **14/19 tasks complete**.
`app_0026` independently verifies stored preparation/source/line authority and
field support, then atomically adopts immutable interpretations and guarded
outcomes. The application owns decimal/correction/arithmetic/blocker validation
and a database clearance guard over actual inputs/shared demand. Positive clean
clearance and unsafe/unknown/duplicate denial passed; a partial-write injection
rolled back every artifact, reference and outcome. Equal replay is stable; late
output after an owner correction remains historical. Initial revisions stay
unknown and unchanged.

`app_0027` exposes an authorized current projection plus separate original
interpretation/correction metadata. Real owner API tests passed pending unknowns,
accepted values, exact page/region quotes, queue filters, cursor/version fencing,
original-versus-corrected values and revoked content authority. Quote fragments
bind record and case version. Four focused failure/read tests and fifteen
independent acceptance tests passed; combined focused backend regressions:
**43 passed**. Local contract **17.0.0** adds inspection/preparation models; a
follow-up contract candidate will declare mandatory quote binding parameters.

Full workflow check: **791 passed**, formatting/lint/contracts passed. Frontend
check: **461 passed**, typecheck/contracts passed; existing React ref warnings
remain. Backend full run: **630 passed, 10 skipped**, with one old route-list
assertion; after adding the two new declared routes, **27 case tests passed**.
No provider calls occurred. Full browser acceptance and the bounded live smoke
remain pending; UI unit coverage alone is not browser acceptance.


Acceptance follow-up (2026-11-23): real-service browser run `integrated-v4`
confirmed mixed PDF/CSV upload, exact-command lost-response recovery, pending
unknowns, clean independent clearance, keyboard quote navigation and original
PDF preview. It then exposed hidden unchanged-rerun controls for current PDF
cases. The UI now permits an explicit readiness/confirmation flow for completed
PDFs while preserving current CSV behavior; **22 rerun tests** and TypeScript
passed. Full browser recovery acceptance is still pending. Earlier failed runs
remain retained as failure evidence, not acceptance.

The database guard now resolves persisted PO lines through their PO header
identity; real persisted envelope/result fixtures prevent flattened-test-only
clearance. `database.verify_pdf_analysis_requests` passed the corrected independent
clearance/denial, atomic rollback/replay, stale-correction, scoped inspection and
owner HTTP boundaries with no provider calls. app_0026/app_0027 catalog parity
passed. Aggregate release **18.0.0** checks passed. The completed full backend
run was **631 passed, 10 skipped**. Rollout/disable/forward-repair guidance now
links from architecture, root README and localdev setup. The concrete bounded
[live plan](evidence/xSyncrAI-072/live-plan/README.md) remains unauthorized;
no paid calls occurred.


Further acceptance repair: `integrated-v5` reached supported/missing-field/outage
inspection and exposed a `shared_result_conflict` on explicit transient recovery.
PDF check IDs and shared storage now bind the complete immutable extraction set;
cached reruns preserve identity, recovered evidence receives a distinct scope,
and previous unknown observations remain intact. Historical CSV scope remains
empty and keeps its original semantics. A workflow regression verifies stable
cached checks and distinct recovered IDs with unchanged comparison facts.
`integrated-v6` was deliberately interrupted for the accompanying storage fix;
its owned environment was removed and it is not acceptance evidence.

Updated migration catalogs, PDF database verifier and full CSV correction verifier
passed. Empty app_0027/app_0026 downgrade to app_0025 and re-upgrade passed catalog
parity. This also caught and repaired inherited matching guard drift in the new
migration: the recorded 071 expanded projection passes and attempt overflow is
rejected with zero provider calls. Frontend **463/463 passed** with one worker;
the earlier simultaneous Docker-build/full-suite run had 32 timing failures and
is not a passing run. Typecheck, lint (existing ref warnings) and frontend contract
checks passed. Backend PDF contracts/acceptance/inspection: **54 passed**.


Offline integrated acceptance passed in
[integrated-v7](evidence/xSyncrAI-072/offline/integrated-v7/README.md): eight
completed workflow results, three completed interpretations, one retained
transient failure and one indeterminate interpretation. The strict audit found
exactly six reservations (three successes, two server-failure attempts and one
unrecorded dispatched call), USD 0.170304000 at synthetic offline prices. Cached
and indeterminate reruns added no calls. Harness-owned resources were removed.
Visual review caught a blank indeterminate screenshot after reload; a follow-up
run adds an explicit visible-message wait before capturing that state.

Final service checks: workflow **792 passed** plus lint/format/contracts; backend
**631 passed, 10 skipped** plus lint/format/contracts (rerun with required local
socket access after five sandbox-blocked scanner tests); frontend **463 passed**
with one worker, TypeScript/lint/contracts passed. Aggregate release 18.0.0,
strict OpenSpec, backlog consistency and owning-document/task/evidence file links
passed. Existing frontend React ref warnings remain. The story stays In Progress;
paid approval and live acceptance remain open. No large-batch or held-out
evaluation claim is made; no commit, push or archive was performed.


Final offline review: **17/19 tasks complete**. Follow-up
[integrated-v8](evidence/xSyncrAI-072/offline/integrated-v8/README.md) passed every
browser scenario, the explicit visible indeterminate warning, exact six-call
reservation audit and owned-resource cleanup. The final screenshot was visually
reviewed and shows unknown values, review state and the explicit recovery message.
Owning rollout documentation, compatibility/recovery checks and evidence are
complete. Only 6.2 authorization and 6.3 actual live acceptance remain open.
The next step is explicit approval of the prepared GPT-6-luna profile: at most
six total calls including one known-transient retry per document generation,
USD 0.04 ceiling (maximum six full reservations USD 0.031776). No paid calls have
been made for 072, and no prior budget is reused.


The user explicitly approved the proposed live profile with “yes go ahead”.
[Authorization](evidence/xSyncrAI-072/live-plan/authorization.json) binds the
existing run UUID, GPT-6-luna, six total requests including bounded retries and
USD 0.04 ceiling. **18/19 complete**; live execution/inspection remains pending.


## Final delivery and review readiness

**19/19 implementation tasks complete; In Review.** The separately authorized
[live browser run](evidence/xSyncrAI-072/live/authorized-v1/README.md) passed the
actual owner upload/finalize/Start flow, mixed PDF/CSV guarded clearance, exact
page-text/original-PDF navigation, worker restart/cached rerun, missing-tax
blockers and controlled connectivity failure. Requested/returned model was
GPT-6-luna on both successful responses. Five persisted workflow results replayed
exactly with provider invocation forbidden and passed independent application
validation. Offline acceptance separately proves transient/crash/indeterminate
recovery and no redispatch.

Live accounting: **4 total attempts** (2 successful provider responses and 2
controlled connection failures including one permitted retry), **USD 0.021184000
reserved**, within 6 requests/USD 0.04. Recorded successful usage: 2,259 input and
2,424 output tokens, estimated **USD 0.0014379** at frozen prices; actual billing
was not queried. Unknown failure usage remains conservatively reserved. The
connectivity control is not a claimed OpenAI service incident. Both zero-call
execution results reused extraction. No additional paid runs are needed, and
unused allowance is not reset or transferred.

All synthetic evidence and review limitations are linked above. Service checks:
792 workflow, 631 backend (10 skips) and 463 frontend tests passed, plus relevant
real PostgreSQL/Linux/browser checks, contracts and documentation validation.
Default deployment remains paid-extraction disabled; rollout requires explicit
migrations/configuration and compatible workers. Large-batch capacity, OCR/general
PDFs, held-out evaluation and the full review/carousel UI remain outside scope.
Next step: review implementation and acceptance evidence. No commit, push or
archive was performed; archive only on a separate request.


## Specification sync — November 24, 2026

Synced twelve added and five modified requirements into maintained
[analysis persistence](../openspec/specs/analysis-persistence/spec.md),
[bounded business analysis](../openspec/specs/bounded-business-analysis/spec.md),
[case inspection](../openspec/specs/case-inspection/spec.md) and
[structured normalization](../openspec/specs/structured-evidence-normalization/spec.md).
Established purposes, unrelated requirements and prior scenarios were preserved.
Post-sync comparison confirms all deltas are applied. `openspec validate --specs`
passed **35/35**, with three description-length warnings (including the modified
PDF readiness statement); no validation errors. This sync alone does not change
implementation status. The user's separate archive request authorizes closure
based on the recorded 19/19 completion and offline/live acceptance evidence.


## Review closure and archival — November 24, 2026

The user requested both specification sync and archival after the completed
implementation/acceptance handoff. All CLI artifacts and **19/19 tasks** were
complete, and the recorded offline/live evidence supports closure. Archived to
[2026-11-24-integrate-live-invoice-extraction](../openspec/changes/archive/2026-11-24-integrate-live-invoice-extraction/proposal.md),
including the original metadata, design, deltas and checklist. Post-sync comparison
verified all four capabilities before the move. Status is **Done**, owner remains
**Unassigned**. Current callers and archived relative links were refreshed;
verification evidence is retained. No new provider calls, commit or push occurred.
Maintained-spec validation passes with the description-length warnings recorded
above. No implementation or review items remain for this scoped change.
