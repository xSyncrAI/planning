# 058 remaining functional implementation

Change: [complete-case-review-functionality](../../../openspec/changes/archive/2026-11-27-complete-case-review-functionality/proposal.md). All 20 implementation/verification tasks are complete. Story 058 is In Review, Hao Huynh, for maintainer product acceptance; no merge or full-story Done assertion is made. Story 077 remains To Do and owns full visual comparison with the pinned mock.

## Acceptance matrix

| Functional clause | Implementation / evidence | Final gate |
| --- | --- | --- |
| Owner target/citation discovery, five relations | Typed backend routes; 27 unit tests; owned discovery/correction database harness; independent all-20 action/type browser flow | Verified; no migration |
| Immutable revisions and retained runs | Typed pinned readers, Previous/More trails, immutable header/line/link views; recorded-wire/component tests; real history database and old/new browser runs | Verified |
| Pinned inputs/findings/configuration and exact values | Selected-run endpoints only; explicit Unicode fragments; incomplete text distinct from complete JSON; 1 MiB aggregate cap; real old/new PDF overlays | Verified; exact bodies asserted in browser, screenshots mainly frame run lists |
| Receipt / at-acceptance / current applicability | Reused validated receipt presenter; legacy unknown and changed-scope component cases; database semantic parity; independent actual-service three-way assertion | Verified |
| Eleven header / seven line fields | Complete published mappings; exact current/detail/revision values; bounded interpretation reads; stable line identity; real dates/tax edits | Verified |
| Candidate / confirm / reject / remove links | One reviewed operation; compatibility/citation/link identity guards; frozen retry tests; independent all-20 commands and peer invalidation | Verified |
| Foreground reading/draft/uncertain-command recovery | 256 KiB tab memory; verified authority/deadline disposal; no automatic replay; source/history/draft recovery and actual membership revocation | Verified; reproduced focus race closed on final source |
| Replaced content and pagination warning focus | Shared disconnected-node focus tests, surviving-focus guard, source/check warnings; independent keyboard and desktop/390px review | Verified within recorded Chromium coverage |
| Rerun/worker acceptance and peer staleness | Independent lost committed response → reload → identical replay → worker acceptance, with peer still stale | Separate rerun gate closed by [independent review](functional-independent-review.md) |
| Full mock parity | [077 gap matrix](../../xSyncrAI-077.md) | Separate To Do; not waived |

## Executed checks

- Frontend full regression on frozen runtime: **613 passed, 38 files** on final runtime `8076176b…`, including three-way history and delayed-focus lifecycle regressions. Independent relevant suites also passed (78 history/recovery/decision tests and 61 source/regression tests). A load-related initial decision timeout passed unchanged in isolation; no assertion or security check was removed.
- Backend full suite with local scanner sockets permitted: **754 passed, 10 skipped**. The initial sandbox run could not bind scanner sockets; the case-route enumeration was updated for the two new GETs and verified in the full rerun.
- Backend discovery unit suite: **27 passed**. Backend format/lint and selected new harness/workflow checker formatting/lint passed.
- `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_link_discovery`: PASS twice on exclusively owned disposable PostgreSQL, including ambiguity/parent assertions. Its underlying full 037 correction verification also passed. Owned resources cleaned by harness.
- `PYTHONPATH=.:backend backend/.venv/bin/python -m database.verify_history`: PASS at current head, including real HTTP worker acceptance, exact prior runs/revisions, role/revocation/tenant/capability fences, receipt/applicability fragments, SQL/Python semantic parity and atomic rollback. The harness's empty 041 roundtrip now targets app_0029 before the later forward-only progress migration; runtime checks upgrade to head. Populated downgrade still fails safely. No migration implementation changed.
- Contract candidate **21.1.1** includes success, closed/bounded negative, and safe 401/403/409/422/503 examples. All three consumer CURRENT pointers updated. Immutable 21.0.0 and 21.1.0 retained. No schema/data migration; deploy/rollback notes retained in candidate.
- Aggregate and independent workflow contract checks: PASS. Frontend contract validation and **five** digest/required-example/schema tamper checks: PASS. Workflow release/HTTP consumer tests: **16 passed**; version-relabel fixtures now remove newer artifacts when simulating older releases. Unrelated workflow execution suites were not rerun for this consumer-only change.
- Frontend production build/typecheck: PASS. Lint passes with existing/new nonblocking React ref/dependency diagnostics; the large-bundle advisory remains. These checks do not establish native OS focus or screen-reader coverage.
- Strict selected-change validation, backlog JSON/Markdown consistency, local Markdown file links and whitespace/diff checks: PASS.

### Owned browser verification progress

Production-only frontend source SHA256 (excluding test files):
`8076176b58fc971ecadd1bb02dbb7e2edd5f518b06c2bd4b3cdcc2d14b99bbcb`.

Earlier author runs passed all twenty relationship action/type combinations, wider date/tax corrections, peer staleness, real one-case worker rerun/acceptance, lost rerun response + reload + identical body/key replay, old/new revisions/runs and explicit JSON continuation at desktop/390px, foreground field draft recovery, source-summary focus/disclosure recovery, offline SDK PDF submitted/original/effective old/new tax overlays, scoped/full decisions, local request-more, lost decision response and duplicate rejection. Subsequent helper errors were corrected: external test-fixture imports, premature fragment-continuation checks, and polling that assumed every GET succeeded. Temporary 503s are surfaced honestly; bounded explicit UI finalization retry preserves the same body/key. No unavailable read is substituted with invented success.

An independent run at predecessor `c36b76…` reproduced a real focus/disclosure race: metadata cloning invalidated a queued restoration despite unchanged authority. The final source uses a lifecycle serial, retains cancellation on authority/disposal and preserves deliberately moved surviving focus. A delayed-RAF regression covers all three cases (12 recovery tests; 79 focused recovery/source/history tests passed). Task 4.2 was reopened, then closed only after the independent final-source browser run passed the exact previously failing focus/open assertion. The final frozen-source independent full run passed all 15 owner groups, viewer restrictions, actual membership revocation and cleanup. Its [independent review](functional-independent-review.md), isolated acceptance JSONs, log and eight inspected PNGs own the final claim; earlier author diagnostics and failed/interrupted runs do not substitute for that closure. Each uses random exclusively owned Compose resources, real owner sessions/API/PostgreSQL/scanner/parser and deterministic workflows. PDF uses an explicit acceptance worker with `httpx.MockTransport`, independently inspected as having no paid-provider path. The independent scanner process was killed under overlapping-stack memory pressure; only its owned scanner was restarted after author cleanup, with security readiness checks unchanged. That intervention belongs to an earlier run, not the final successful run, which required no scanner intervention. Security readiness was never bypassed.

## Independent findings and corrections

Interim review identified arbitrary confirmed-PO selection, malformed stored classifications, inaccurate inherited OpenAPI defaults, context JSON key-order comparison, automatic historical fragment crawling, missing previous/history recovery trails, expiry purge during auth outages, and uncertain-command replacement/restoration gaps. All blocking findings are corrected and independently closed on final source. The metadata-clone focus race was reproduced on actual services before its lifecycle fix. Task 6.4 closes only against the final independent zero-exit run and review, not interim author claims.

## Historical record reconciliation (read-only git evidence)

Local HEAD at reconciliation: `4aa0253` (existing 076 completion), with this apply uncommitted. Read-only `git show -s --format='%H %P %s'` confirms existing two-parent merge commits:

| Prior slice | Existing merge commit | Evidence and disposition |
| --- | --- | --- |
| PR 14 read-only review | `10da8b5500cf0679257db4f52c4c5ef5c01b45d0` | [Exact-head 8965193 closure](read-only-review.md#independent-closure-record--exact-code-head-8965193); stale merge box reconciled only |
| PR 15 activity/corrections | `358f9d5636d2ba234603b9c7b701c3a9c964e0d1` | [Exact-head a0e29fc closure](case-history-review.md#independent-closure-at-a0e29fc); wording review and stale merge boxes reconciled |
| PR 16 field corrections | `b0db730eb2204fe78213a6396816d219c1aca022` | Already recorded in task; no new claim |
| PR 17 rerun | `cefaae22f3fecb2645b79c54bc598debfef785f2` | Merge proven separately. The original independent gate was unproven at initial reconciliation; it is now closed only by the [final current-source review](functional-independent-review.md) |

Historical notes retain their original time/source scope. They do not describe the status of this later code. No git write, commit, new merge, push, retained deployment, provider call, spec sync or archive was performed by reconciliation.
