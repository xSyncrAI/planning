# 058 activity/correction history — author verification

Base main: **10da8b5500cf0679257db4f52c4c5ef5c01b45d0**. This follows merged
PR #14 without reopening its two Low focus follow-ups or the deferred session reset.
Implementation uses a separate Linux source snapshot. Publication is based on the
complete remote tree plus the explicit changed paths, not the partial local history.

## Observed checks

| Check | Author result |
| --- | --- |
| Frontend check | Typecheck passed; lint passed with no errors and 7 existing react(refs) warnings; **339 tests passed** (main's 300 unchanged plus 39 history tests); release 13.0.0 manifest and **3 Node contract tests passed** |
| Production build | Passed; existing chunk warning remains |
| Focused history suite | **39 passed**, including the real frontend App route with distinct case, batch, actor and accepted-result identities |
| Targeted mutations | **6 caught**: remove post-read fence, ignore accepted-result identity, remove foreign-cursor guard, retain data after denial, round historical decimals, pass batch identity as case identity; source files restored byte-for-byte |
| Backlog | Generated Markdown matches JSON; story status/owner/dependencies unchanged |
| Existing implementation | Overview, matching assistance, session runtime, existing case API and package/lockfile match their unchanged main blobs |

No existing test was rewritten. The existing frontend dependency installation was
reused by symlink; a fresh npm install was not performed in this executor. Runtime
source does not import synthetic test values or answers.

## Behavior exercised with mocks

- Explicit activity/correction selection, keyboard tablist use and StrictMode attachment;
  no history read is dispatched solely by mounting the panel.
- Server page order, visited-page back navigation, correction-operation paging and
  heading focus, including preserving deliberate movement during a held request.
- Original activity IDs and actor uncertainty; current-user equality, rather than
  invented display names. Other actor identifiers remain recorded references.
- Corrected versus no-op commands; selected summary/detail metadata and receipt
  case/command identity agreement. The API's initial empty operations stub is distinct
  from an ordinary continuation page.
- All four activity context fields, before/after context fences for context-free
  correction reads, command-bound operations and rejection of foreign continuations
  before any dispatch. A detail view requests one operation page, not the full history.
- Exact long decimal strings, safe integer values, null versus empty versus zero,
  historical currency omission and typed link-state projection. Unknown object fields
  do not become rendered metadata. Rationale canaries remain plain text.
- Denied/missing/conflicting/unavailable reads, data clearing, safe explicit Refresh
  case, error-heading focus, aborted/late reads and late 401 not ending a new scope.
- Real frontend App routing supplies the context and viewer ID to the new component;
  the test's batch ID differs from the case ID and all requests remain guarded GETs.

The two Low replacement/error-focus gaps retained from PR #14 are not claimed fixed
globally. New-panel error recovery has its own focus destination; focusing content
that will later be replaced can still inherit the known narrow focus limitation.

## Independent review required

Keep the follow-up PR draft. These are DOM tests with mocked API shapes, not actual
PostgreSQL permission/provenance evidence. No service, migration, policy, database,
HTTP contract, dependency, workflow or provider behavior changed. No live provider,
real credential, demo correction, review decision or external message was used.
The retained Mac demo, its data/volumes and frozen worktrees were not execution targets.

Before approval, independently inspect the exact head and perform a fresh install,
frontend check/build and strict OpenSpec validation. The author's earlier CLI command
was auto-review-rejected for an additional external host and unknown transmitted
metadata; it was not retried. This new change's strict CLI validation remains pending.

Use actual services at desktop and 390px to verify activity order, correction/no-op
entries, recorded reasons, field and relationship history, access denial and version
changes. Existing six-case data may contain no corrections: use an isolated disposable
synthetic fixture/environment if new history is needed, leaving retained demo data
intact and making no provider call. Verify original lineage IDs are retained without
being presented as current quotes. Real historical/revised data, role matrix, native
keyboard/screen-reader/browser checks are not established here.

The full 058 mutation/decision/rerun workflow remains incomplete. This slice does not
complete 040, 041 or 069, and no merge into main or archive is performed.

## Review follow-up — missing-value wording at 518516e

Parent: **518516e59ec0a34c6832b665ea75ca53d5d38434**. The independent summary
supplied by Hao reports fresh install/checks (339 tests), strict network-blocked
validation and actual-service verification in a separate disposable stack. The author
did not directly read the Mac report or reuse/change that environment.

### Reviewer evidence at the parent

Real synthetic input was uploaded/validated/finalized/analyzed without providers.
Recorded corrections included price 105→100.5 with raw input 100.50, a no-op, clearing
and restoring PO, filling missing PO fields and a 4096-emoji rationale. Stale writes
were rejected. At desktop/390px, exact values/reasons/actors, order, pagination and
keyboard behavior worked. Real concurrent revision change and membership revocation
failed safely; injected 403/404/409/503 and late 401 behavior also passed.

The Medium finding was semantic: a recorded null value was labeled Not recorded,
although the correction history correctly recorded either clearing an existing PO
or supplying one previously missing. The display now says **No value (missing)**.
This changes only the null-value formatter; Actor not recorded, empty-string and
zero labels remain separate. No persisted value or business calculation changes.

### Author reproduction and verification

- Before the production fix, the six targeted additions gave **2 failures / 4 passes**
  (39 earlier tests skipped by the filter). Both failures reproduced the clearing
  and supplying PO directions using the exact before/after columns.
- **345 tests passed** (339 existing plus six additions), typecheck passed and lint had no errors (7 existing react(refs) warnings); current
  contract manifest and **3 Node contract tests passed**. Build passed with the
  existing large-chunk warning; backlog rendering matches JSON.
- The existing null/empty/zero assertion was deliberately updated for the new label.
  Added tests cover both PO directions, non-self/null actor labels without invented
  names, revision-only reset on the same case, and three operation pages traversed
  forward twice/back twice with rationale preserved.
- Three targeted mutants are caught: inventing another user's name, removing revision
  context from the component scope key, and returning to the first change page instead
  of the previous one. Production bytes were restored after every mutation.
- This environment restored an earlier partial source snapshot after startup. Before
  editing, 116 materialized runtime/config/docs/current-contract blobs were verified
  against 518516e. Required historical fixtures remain available; unused historical
  releases are not all materialized. Dependencies were reused, not freshly installed.

### Scope and remaining limits

The reviewer identified a Low focus loss when Shift+Tab enters history content that
will be replaced. It is the same known pattern retained from PR #14 and remains open;
403 clearing only the history panel and the foreground-session reset are also existing
behaviors, not new regressions. This follow-up does not change focus or access code.

The parent was independently checked with actual services, including read-role and
revocation behavior, but link-correction history, native OS focus, Safari/devices and
screen readers remain unverified. Rationales are not paginated by the backend, and
no unsupported continuation behavior is claimed. Strict validation passed for the
parent; this follow-up changes design/tasks text without changing spec requirements,
and local strict CLI validation is not claimed.

The disposable reviewer stack is stopped with data retained; its lifecycle and cleanup
were not operated here. xsyncrai-demo, the walkthrough and frozen worktrees were not
touched. No provider call, mutation, demo rebuild, merge or archive. Keep the PR draft
for focused independent closure of this wording/test delta.

## Independent closure at a0e29fc

Reviewed code/test head: **a0e29fce19beed221677ec93f5404a8270600a52**.
The independent re-review summary supplied by Hao closes the Medium wording finding
and reports no regressions. This record attributes the observations to that reviewer;
the author did not read the Mac report directly or rerun the disposable environment.

- Clearing PO reads PO-33837 → No value (missing); supplying PO reads
  No value (missing) → PO-77001. Null means a missing stored value, while actor
  uncertainty, empty strings and zero remain distinct.
- A fresh locked install with an empty cache passed **345 tests**, typecheck,
  contract manifest/3 checks, build and lint. Lint had **7 existing react(refs)
  warnings and no errors**, unchanged from 518516e. The existing build chunk warning
  remains. Strict OpenSpec change validation passed with network access blocked.
- The reviewer caught **13 of 15** targeted mutants, covering actor identity,
  revision-context reset and multi-step change-page navigation/rationale.
- Two surviving scope-key mutants are a test-precision gap: the reset test changes
  case_version and input_revision together, and does not independently vary only
  accepted_result_id or analysis_current. Production uses the full context and the
  reader rejects drift; no runtime defect was found.
- Link-correction nulls also mean no relationship. The generic missing-value wording
  is understandable but remains a copy nit; real link-history verification is absent.

The reviewer did not restart the disposable stack for the one-string production
delta. Actual-service evidence remains from 518516e; this focused re-review does not
claim a new live-service run. The Low replacement-focus gap and deferred foreground
session reset remain open. Native OS focus, Safari/devices and screen readers remain
unverified.

No blocking findings remain in this read-only slice. Production and tests are frozen
at the reviewed head; this closure changes records only. Full 058 stays In Progress.
No provider, retained-demo/data change, GitHub review submission, merge or archive was
performed by this closure.
