# 058 activity/correction history — author verification

Base main: **10da8b5500cf0679257db4f52c4c5ef5c01b45d0**. This follows merged
PR #14 without reopening its two Low focus follow-ups or the deferred session reset.
Implementation uses a separate Linux source snapshot. Publication is based on the
complete remote tree plus the explicit changed paths, not the partial local history.

## Observed checks

| Check | Author result |
| --- | --- |
| Frontend check | Typecheck/lint clean; **339 tests passed** (main's 300 unchanged plus 39 history tests); release 13.0.0 manifest and **3 Node contract tests passed** |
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
