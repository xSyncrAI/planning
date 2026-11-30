# xSyncrAI frontend

React, TypeScript, Vite, and Material UI foundation for **xSyncrAI-002**.

038 adds owner-only **Start analysis** on finalized batch pages, server-provided
readiness/configuration, exact-command retry recovery and navigation to persisted
cases. After a same-tab reload, a verified owner can explicitly retry an uncertain
Start analysis or Rerun checks command for the same target when the workspace
opens in the command's organization. Reload selects the first active organization
by ID. Switching back to another organization clears saved retries, as do
sign-out, session loss and account changes. CSV invoice/reference inputs are
supported; deferred PDFs remain blocked.
See [analysis setup and verification](../backend/ANALYSIS.md). Queued submission
does not claim workflow completion, clearance or payment.
The authenticated shell uses live cookie sessions and active organization memberships. Overview, Batches, Evidence library and read-only case browsing use application APIs; other business destinations remain placeholders. Public /diagnostics provides the development connection through the application API to the workflow demo.

## Setup

Use **Node 24 LTS** (24.19.0 or newer within major 24) and npm. The supported
range is declared in `package.json`; `.nvmrc` selects major 24 for version-manager
users. If using nvm, run `nvm install` then `nvm use` from this directory.
The lockfile pins the installed dependency graph.

From the repository root:

```bash
cd frontend
node --version
npm ci
npm run dev
```

Open http://127.0.0.1:5173. Private routes require the application API, initialized account database and a real owner session. Public `/diagnostics` requires both APIs only when Run demo is selected. Run commands from `frontend/`. If a port is occupied, select one explicitly:

```bash
npm run dev -- --port 5174 --strictPort
```

## Commands

```bash
npm run typecheck
npm run lint
npm run test
npm run check
npm run build
npm run preview
```

- `check` runs TypeScript checks, Oxlint, and non-watch Vitest tests.
- `build` checks TypeScript and generates the production assets in `dist/`.
- `preview` serves the build locally at http://127.0.0.1:4173 after `build`.
- Both local servers bind to loopback; stop with Ctrl+C.
- `node_modules/` and `dist/` are ignored; keep `package-lock.json` in version control.

The scaffold uses the official Vite React TypeScript template's Oxlint setup,
Material UI with Emotion, and React Router's declarative routing. Session guards and Redux session/workspace slices provide the account boundary. There are no paid MUI components. A small application API client supports the connectivity diagnostic.

## Routes and layout

| Route | Behavior |
| --- | --- |
| `/overview` | Overview |
| `/review` | API-backed review queue |
| `/review/{case_id}` | Read-only case inspection |
| `/batches` | Persistent batches and evidence intake |
| `/clients` | Client requests |
| `/evidence` | Persistent evidence library |
| `/evaluation` | Evaluation |

`/` redirects to Overview. Unknown routes show a recovery link to Overview.
The shared route manifest keeps labels, headings, and navigation consistent.
Unfinished destinations remain explicitly marked **Not implemented**. Delivered pages use persisted API records without sample counts or fabricated reconciliation outcomes. Current account identity comes only from auth/me.

The shared theme uses navy navigation, a restrained warm accent, and system fonts.
Desktop navigation is persistent; below the 800px `md` breakpoint it becomes a
keyboard-accessible temporary drawer. Escape dismisses the drawer and returns
focus to its trigger. Selecting a destination closes it. Current links expose
`aria-current="page"`; focus indicators and a skip-to-content link support keyboard use.

Direct links and refresh work with Vite development and local preview servers.
A future hosted server must return `index.html` for frontend routes. Vite preview
is for local build verification, not a production hosting plan.

## Verify

Automated tests cover route placeholders, the root redirect, current navigation,
unknown-route recovery, desktop navigation, and mobile menu selection/Escape/focus.
For browser verification, visit all routes on both dev and preview, refresh a nested
URL, use back/forward, then check keyboard controls and a 390px viewport for overflow.

The [task record](../tasks/xSyncrAI-002.md) tracks implementation evidence and the
[OpenSpec change](../openspec/changes/archive/2026-10-27-scaffold-react-ui/proposal.md) defines scope.
The separate [HTML mock](../mocks/index.html) remains a design reference and contains
simulated business interactions that this scaffold does not implement.

## Three-service connectivity demo

**Quick start:** after installing all three services’ dependencies, run `./scripts/dev.sh` from the repository root (or `bash scripts/dev.sh`). Open the printed URL and press Ctrl+C in that terminal to stop everything. See [launcher instructions](../README.md#run-all-three-services-for-manual-testing). The separate-terminal instructions below remain useful when testing individual dependency failures.

Open public `/diagnostics` for the **Development connectivity** panel. Click **Run demo** to send a message through the application API to the real LangGraph demo and back. The panel displays only validated diagnostic results; operational Overview remains a separate authenticated page. No diagnostic request runs on page load; public diagnostics works without an account database. Private navigation requires confirmed account access.

Start each application in a separate terminal. From this repository root, use the Python environments described in the [backend](../backend/README.md) and [workflow](../agentic-workflow/README.md) READMEs (Python 3.13, Poetry 2.x, and locked installs):

```bash
# Terminal 1
cd agentic-workflow
source .venv/bin/activate
make start
```

```bash
# Terminal 2
cd backend
source .venv/bin/activate
make start
```

```bash
# Terminal 3 — use the supported Node 24 runtime
cd frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173/diagnostics`. Submit `  Hello   xSyncrAI  ` and expect `Hello xSyncrAI`, a request UUID, workflow version `demo-v1`, and the two executed steps. A new UUID is generated for every submission. The pending state prevents duplicate submission; a retry clears old success. Stop the workflow and submit again to see an error instead of successful processing. Stop the backend to see an application-unavailable error; navigation remains usable.

The browser calls only `/api/v1/demo-runs`. Vite proxies `/api` (without rewriting the prefix) to `http://127.0.0.1:8000` in **both development and built preview**. The application API calls the workflow on 8001; its address is never sent to the browser. No wildcard CORS is required.

For preview, stop the dev server and use:

```bash
npm run build
npm run preview
```

Open `http://127.0.0.1:4173/diagnostics` and repeat the same test. These proxies are local tooling; hosted deployments will need explicit routing.

To use different API ports, start workflow with `make start PORT=8002`, backend with `SYNCRAI_WORKFLOW_BASE_URL=http://127.0.0.1:8002 make start PORT=8081`, and frontend with:

```bash
SYNCRAI_DEV_API_TARGET=http://127.0.0.1:8081 npm run dev
# Or, after building:
SYNCRAI_DEV_API_TARGET=http://127.0.0.1:8081 npm run preview
```

`SYNCRAI_DEV_API_TARGET` is a Vite-config process variable, not a browser `VITE_*` setting; restart the local server after changing it. Use a loopback HTTP origin for local overrides.

The browser aborts after 10 seconds; the application's default upstream deadline is 5 seconds. Raising the backend timeout beyond 10 seconds can still cause the browser to time out first. Aborting a request does not guarantee stopping graph execution. The demo has no model calls, stored history, database, durable queue, reconciliation, or authentication. It is intended for local loopback use.

Run `npm run check` and `npm run build` for UI checks. The full future environment/database smoke test remains story 060. Scope and evidence: [xSyncrAI-004](../tasks/xSyncrAI-004.md).

## Compose environment

See the [local Compose guide](../localdev/README.md) for container builds, persistent dependencies, private configuration, explicit initialization, and disposable verification. Compose runs built images; rebuild after source changes. The existing host setup remains available for development with hot reload.

## HTTP contracts

See the [HTTP contract guide](../docs/architecture/xSyncrAI-HTTP-Contracts.md) for live Swagger schemas, contract candidate 2.3.0, transport correlation, planned business components, and independent/aggregate contract checks. Normal checks verify local released artifacts; checking never rewrites a snapshot.

## Authenticated session foundation (051)

Delivered scope: [archived shell change](../openspec/changes/archive/2026-11-05-build-authenticated-workspace-shell/proposal.md).

All six business routes require a validated `/api/v1/auth/me` response before the private shell mounts. `/login` now provides real sign-in; registration, verification and recovery routes are described in [Account pages](ACCOUNTS.md). `/diagnostics` and unknown-route recovery are public and make no authentication requests. Root targets guarded Overview. Return targets accept only exact workspace paths, held in router state; queries, fragments and external URLs fall back to Overview.

`src/session/store.ts` creates a fresh Redux Toolkit store with typed session and workspace slices. Only validated profile, memberships, fixed expiry, safe status/error/correlation metadata and selected organization enter Redux. Drawer state remains component-local. There is no persistence middleware; state inspection is development-only. CSRF proofs live only in a session-client closure, never actions, storage or URLs. This delivers the state foundation requested in 002 prospectively, preserving its historical completion record.

`createSessionRuntime` supplies `check`, `logout`, `selectOrganization` and `refreshAfterLogin`. 052 should call `refreshAfterLogin` after real login and await the authoritative me result rather than importing membership authority from the login response. Checks abort superseded work, reject older results, hide private content during validation, and reset organization context on session replacement. Active selection stays in memory; revoked selection requires an explicit replacement. No membership gives a no-access page with sign-out. Fixed expiry uses server Date when present and an at-most-eight-hour fallback. Foreground and invalidation-only BroadcastChannel events revalidate server authority.

Sign-out obtains a fresh owner proof immediately before POST, prevents duplicates, clears context on success/401 and broadcasts invalidation. A 403 requires an explicit retry with fresh proof; a 503/network failure remains guarded and does not claim logout. The browser owns the HttpOnly cookie.

Session requests use relative same-origin paths, same-origin credentials, no-store, UUID correlation and a ten-second abort deadline. The shared client now uses POST CSRF bootstrap with exact browser Origin and no Referer fallback: do not manually set browser Origin. Existing GET remains supported for older callers. POST uses browser Origin plus X-CSRF-Token. Configure exact development/preview origins in backend account settings (including http://127.0.0.1:4173 for default preview); never use a wildcard. Both Vite modes proxy `/api` to SYNCRAI_DEV_API_TARGET. 052 uses early no-referrer/no-store documents and closure-only fragment handling with POST bootstrap. See [Account pages](ACCOUNTS.md) for the real flow and deployment order. Server organization authorization remains story 013.

For a disposable real-session browser fixture, run `backend/.venv/bin/python scripts/verify_workspace_shell.py` from the root. It creates its own Compose project and synthetic verified owner, then prints an API target. With that target, start dev on 5191 and built preview on 5192. Visit the fixture at http://127.0.0.1:5193 and use its synthetic-session button, then inspect the actual app. The fixture forwards a real API-issued cookie; it is separate from application images/routes. Stop it with Ctrl+C to remove only its own project/volumes. Never point it at a developer database. See [051 evidence](../tasks/xSyncrAI-051.md) for the completed review matrix and remaining scope.

## Batches and Evidence library (054)

Authenticated `/batches` lists persisted batches; `/batches/{batch_id}` opens their files, attempts, independent security/normalization status and finalization receipt. `/evidence` lists admitted originals across the selected organization; `/evidence?batch_id={batch_id}` filters to a batch. Lists use bounded server pagination; Refresh starts at the newest page. Owner/reviewer writes use current session CSRF; viewers browse only.

Create a named batch, choose/drop synthetic PDF, CSV, TXT or EML files, then explicitly upload. Limits are ten files, 10,000,000 bytes per file and 50,000,000 bytes per request. Transfer percentages describe bytes sent, not server admission or scanning. Security status refreshes while work is pending; scanner outages and normalization limitations are separate. Finalization requires at least one security-validated file, no pending initial transfers/validation, and explicit acknowledgement of each security-failed exclusion. It closes new uploads and retains excluded history. Ready means intake finalized only; cases and reconciliation remain planned.

An uncertain upload can be explicitly retried with its unchanged in-memory ordered payload/key. Refresh after interruption to inspect persisted history before starting a new attempt; page reload does not retain selected file bytes or mutation keys. Uncertain batch creation requires inspecting the refreshed batch list before creating another batch. A finalized receipt recovers finalization after reload. Session/organization changes clear private files, operation state and previews; no automatic mutation replay follows proof recovery.

Inspect evidence fetches the authorized verified original: PDF preview with download fallback, inert plain-text TXT/EML, or CSV attachment. Failed/unfinished evidence has no enabled open action. Normalization failures/deferred extraction alone do not prevent safe original access. Already downloaded authorized bytes cannot be recalled.

Run `npm run check` and `npm run build` under the documented Node 24. From the repository root, `backend/.venv/bin/python -m scripts.verify_intake_workspace` builds a uniquely owned disposable Docker demo, runs real Chromium/scanner intake acceptance, saves desktop/390-pixel screenshots under `tasks/evidence/xSyncrAI-054/`, and removes only its own project. It requires Docker and installed Playwright Chromium. It never selects or resets the ordinary demo environment.

## Review queue and read-only case inspection (057)

`/review` uses the free MUI Community Data Grid with organization-scoped case API reads. Search matches literal invoice, supplier or PO text (at most 200 Unicode characters); case status, exception type, exact supplier identifier and batch UUID filters compose on the server. The default is All cases. Summary cards select all cases, current Auto-cleared cases, or the combined review cohort (awaiting review plus awaiting information); both review cards highlight together. Existing single-status deep links remain supported. No client-only sorting, bulk decisions or paid grid features are offered.

Next/Previous traverse bounded live cursor pages (25, 50 or 100 rows). Exact matching totals come from the API before cursor pagination; the footer also shows the loaded-page size. Refresh or changing filters/page size starts at the newest first page. Newer insertions appear on refresh, and filter membership can change between pages. Invalid or expired positions offer Restart queue. Queue URLs preserve valid search/filter/current-cursor context; reloading without a visited stack offers First page rather than an invented previous cursor.

A native supplier button or ordinary click on a noninteractive row area navigates to `/review/{case_id}` for current persisted invoice identity, pack/revision/version and analysis state. Back to queue and browser history preserve the initiating query, visited page, row focus and grid scroll when that row remains. If it disappears, the heading receives focus and feedback explains the refresh. A direct case link has a default queue return. Account handoff accepts only validated internal case paths. Organization/session changes discard private response data and transient navigation authority; cursors are never credentials.

Amounts remain exact decimal strings with per-row currency. Discrepancy, currency and supplier unknowns remain explicit. Queue status, processing and freshness are separate; stale accepted clearance is historical, while a failed unchanged rerun can retain current clearance. Cards use authorized organization or batch summaries; their scope and observation time are visible. Suggested-review and inferred issue classifications are not fabricated. No totals are calculated from one page, and the UI does not fetch the entire queue or request detail for every row.

The destination is read-only. Full evidence comparisons, original viewers, corrections, decisions and reruns remain 058; Start analysis/case production remains 038. Finalized intake alone leaves an empty queue. New batch opens delivered Batches. Reconciliation clearance never authorizes payment.

Run `backend/.venv/bin/python -m scripts.verify_case_workspace` from the repository root for disposable real-session Chromium acceptance. It requires Docker/Compose, the existing backend Python environment and installed frontend Playwright Chromium. It builds an exclusively owned test project, verifies a real empty queue before test-only database seeding, then reads persisted synthetic cases across two tenants with current cookies. It saves desktop/390-pixel screenshots in `tasks/evidence/xSyncrAI-057/`, asserts business records are unchanged, and removes only its own project/volumes in a `finally` cleanup. Outage and delayed-response checks are explicitly labeled fault injection. It accepts no existing database/reset target and adds no runtime fixture endpoint. Normal frontend checks/build remain `npm run check` and `npm run build` under Node 24.

## Integrated reconciliation inspection (050)

The existing Batches → queue → case flow now reads actual accepted deterministic
046–049 results. Batch execution distinguishes stored output awaiting promotion,
accepted reconciliation, historical output and invalid results. A completed job
alone is not clearance. Case inspection shows bounded grounded sentences, exact
compared values, shared findings and source-evidence navigation. Long sentences
and further checks use scoped paginated reads; changed organization/case cancels
old requests. These are read-only extensions of the Batches/queue/case mock flows
in [the mock walkthrough](../mocks/README.md#review-workflow-update-walkthrough).
Persistent PDF extraction/correction and full reviewer mutation controls remain
later MVP work. Clearance never authorizes payment.

Run `backend/.venv/bin/python -m scripts.verify_business_workspace` from the root
under Node 24 for harness-owned real scanner/normalizer/Linux worker/sync/browser
acceptance. It accepts no retained target, uses no result peer and removes only
its own resources. Screenshots are in `tasks/evidence/xSyncrAI-050/`.

## Operational Overview (053)

Delivery evidence: [xSyncrAI-053](../tasks/xSyncrAI-053.md); [archived plan](../openspec/changes/archive/2026-11-20-build-overview-page/proposal.md).

`/overview` reads the active organization's summary from
`GET /api/v1/organizations/{organization_id}/summary` (HTTP 9.2.1). Scope is all
batches; observation time and invoice-case denominators are explicit. Invoices
processed means current processing completed, separate from accepted clearance.
Processing, freshness, outcomes and batch states remain inspectable. Counts and
signed decimal amounts retain exact strings, including values beyond JavaScript
Number precision. Invoice value under review is shown per currency with eligible,
included, excluded and missing-value coverage; it is neither discrepancy nor loss.
Missing amount/currency counts can overlap. No cross-currency sum or evaluation
quality claim is inferred.

Each attention category counts distinct review cases; categories overlap. The
Awaiting review and Awaiting information links open separate existing single-status
queue filters. Their combined count does not promise either link alone contains
all those cases. Queue reads are live and can differ from the summary observation.
The sidebar inspects the first server-ordered awaiting-review case, falling back
to awaiting-information only after an empty successful query. It reads at most two
25-row pages and never traverses continuations or claims priority/evidence facts
that were not retrieved. Its failure is separate from summary failure.

Refresh cancels and clears old observations; retries perform reads only. Session,
identity and organization changes discard private content and fence late reads.
An owner can use New batch to open the existing Batches creation dialog through a
one-use, user/organization-bound navigation intent. Navigation/cancel creates
nothing; explicit submission retains the existing intake safeguards. Viewers and
reviewers have no Overview creation action. Back/reload does not replay the intent.
Development connectivity stays at public `/diagnostics`.

Run `npm run check` and `npm run build` under Node 24. Run
`backend/.venv/bin/python -m scripts.verify_overview_workspace` from the repository
root for disposable real-service Chromium acceptance. It requires Docker/Compose,
the existing backend environment and installed Playwright Chromium; it accepts no
retained database target and removes only its own project. Synthetic persisted
fixtures verify summary/filter parity, real case navigation, owner creation/cancel,
read-only roles, desktop/390-pixel layouts and safe errors. Browser fault injections
are labeled separately from real-service assertions. Screenshots are stored under
`tasks/evidence/xSyncrAI-053/`. The broader connected-flow harness remains 069.

### Matching assistance (071)

Accepted `business-pipeline-v2` cases add a read-only matching-assistance section
beside the existing evidence-backed explanation. It shows unconfirmed suggestions
or abstention, uncertainty, source excerpts/links, actual model attribution and
truthful unavailable/failure state. Historical advice is labeled after edits.
There is no confirmation, resolution or payment action. Queue and Overview counts
continue to use application-owned business outcomes. The bounded matching endpoint
and opt-in workflow setup are documented in [SYNC](../backend/SYNC.md#advisory-live-matching-071).

`acceptance/matching-pipeline.mjs` is run only through the isolated
[071 harness](../scripts/verify_matching_workspace.py). Default harness evidence is
offline SDK mock evidence, distinct from separately authorized live acceptance.

## Readable case review — 058 preparatory slice

Case inspection groups attention checks before collapsed passes and uses readable
English check/comparison labels. Original accepted sentences remain under Technical
details; page counts apply only to loaded checks. Exact decimals and unknown values
are preserved. Duplicate links identify possible candidates; shared PO-line quantity
shortfalls must not be counted once per participating case.

Current invoice lines and explicitly requested case-level source citations use the
existing guarded APIs. Citation cards show source row/column/page locations and can
read an exact quoted value. Long values are labeled excerpts, with the guarded original
content link available. These are case-level references, not invented per-check joins.
Sources now show guarded filenames/document IDs, group repeated source locations and
retain all original field paths/reference IDs in details. Filters and previous/next
controls apply to the loaded block (at most 500 references); derived lineage is behind
an explicit toggle and is not presented as a direct quote. PO-line totals are labeled
as shared totals; PO ceiling excess and missing PO identifiers are visible separately.
Invoice-line headers stay intact inside a horizontally scrollable table.
Revision drift or denied reads discard loaded source material; session gating is unchanged.
Returning from another app still resets private-page UI state during the existing
session recheck; this inherited behavior remains a separate follow-up.
Historical comparisons do not borrow the current invoice's currency.

This is a read-only portion of 058, not the full decision workspace. Corrections,
review decisions, reruns/history and document highlighting remain later work.
See the [task record](../tasks/xSyncrAI-058.md) and
[design](../openspec/changes/archive/2026-11-27-improve-read-only-case-review/design.md). No Mac demo
update or browser visual acceptance is implied by local frontend checks.

Source-field search matches actual columns/terminal fields, not internal check names.
Filename-only service failures retain the authorized view with document IDs and an
explicit notice; access/version errors remain blocking. Busy source-read controls
stay focusable and ignore repeat activation.

## Case history — 058 read-only follow-up

On a case page, choose Activity or Corrections in Case history. Activity shows persisted
events in API order. Corrections distinguishes value changes from no-op commands;
open an entry to read its recorded rationale and bounded before/after operations.
Historical decimals remain exact, missing/empty values remain distinct, and current
invoice currency is not assigned to past values. Other actors are identified by record
ID when the API supplies no display name. Record references retain original identities
without implying current quote access.

This panel uses authorized GETs only. Revision drift or denial clears the history panel
and offers Refresh case. Decisions and reruns remain later 058 work. See the
[history design](../openspec/changes/archive/2026-11-27-inspect-case-activity-and-corrections/design.md).

## Owner field corrections — 058 review candidate

An owner can choose Prepare a correction on a non-rejected case. Select the invoice
header or a loaded invoice line, change one supported field, choose a direct source
citation and explain the reason. Header fields are PO number and invoice total;
line fields are PO line number, quantity, unit price and line amount. The line list loads up to 100 options at a time and sorts each page by line number.
The picker queries the selected field and stable invoice line directly. It shows only
matching source cells and includes the quoted value on the review screen. Filenames
fall back to the document ID when lookup is unavailable.

Review correction shows the original stored value and proposed raw replacement before
Save correction sends anything. Clear value sends explicit null. Backend 037 validates
formats/authority and owns immutable history, expected-version checks and batch-wide
invalidation. The browser does not round decimals or recalculate related amounts.

A validated receipt removes the old case/check/evidence/history views immediately.
Refresh case explicitly loads the new snapshot before another edit. Saving does not
rerun checks, confirm links, resolve an exception or authorize payment. A no-op is
reported separately and does not create a revision.

If the response is uncertain, do not start another correction blindly: Retry same
correction keeps the original body and key, with fresh CSRF proof. No automatic retry
is made. Refreshing, navigating away or a foreground session check discards this local
retry command; inspect the current case/history before another edit. Drafts are not
persisted. Reviewers/viewers have no write controls; the server still enforces authority.

This is an offline-tested review candidate. Actual-service/browser validation remains
pending. See the [correction design](../openspec/changes/archive/2026-11-27-correct-case-fields-in-workspace/design.md)
and [evidence](../tasks/evidence/xSyncrAI-058/field-correction-review.md).

## Shared application palette (073)

`src/theme/theme.ts` exports `surfaces` for role-specific styling alongside the
MUI theme. Use `background.paper`, `primary.main`, `text.secondary` and `divider`
for ordinary components; use `surfaces.explanation`, `surfaces.source`,
`surfaces.header` and `surfaces.navy` for specialized reading/navigation areas.
Keep semantic alerts and outcome colors separate from branding. Evidence paper
stays white. `surfaces.processing`, `processingInfo` and `guidance` are reusable
processing-dialog roles; they do not implement job progress or stage animation.
The navigation breakpoint remains 800px. Decorative button ripples are disabled;
keyboard focus remains explicit through indigo outlines. Focus uses a darker indigo than the
mock reference to retain contrast against cool surfaces.

For the isolated component preview, run
`./node_modules/.bin/vite build --config acceptance/theme-preview.config.mjs`
after the product build. For synthetic production-build visual review, start `npm run preview -- --port
5192 --strictPort`, then run `node acceptance/theme-review.mjs`. The harness
intercepts API requests with synthetic fixtures and writes screenshots under
`tasks/evidence/xSyncrAI-073/`; it does not verify live backend integration.

### Durable batch processing (074)

Start analysis opens a five-stage progress dialog backed by application telemetry.
Continue browsing closes the dialog without stopping processing; the workspace
View progress banner reopens the durable submission. Active batches are discovered
after reload on any authorized workspace route and selected separately when more
than one is running. Batch details can reopen completed submissions. The earliest
unfinished batch stage, including queued peers, is centered; concurrent request counts remain explicit.
Stages already completed before opening appear in an ordered completion recap.

Normal progress polling uses 2.5 seconds. Each observed stage remains visible for
the 1.4-second transition plus one settled second before changing to the newest reported snapshot; presentation
timing never delays the job; confirmed completed stages are visited in order. Transitions use approximately
1.4 seconds and respect reduced motion. Unchanged
polls do not repeat stage announcements or move keyboard focus. Queued, failed,
stalled and unavailable observations never imply passing checks. File/request
cohorts and accepted/historical/invalid outcomes stay separate; processing does
not finish human review or authorize payment. Polling pauses in hidden tabs and
reconnects without submitting another analysis command.

The main processing dialog follows the mock: carousel, concise explanation and
actions. Counts, timestamps and the clearance/payment clarification are available
under the collapsed **Processing details** disclosure. Outages and stalled progress
remain visible without opening details.

Recording regression follow-up: the progress presentation starts at readiness and visits each intermediate card for 2.4 seconds even if telemetry skips a stage. Missing stage details remain explicitly unobserved rather than completed. Observation outages freeze the presentation cursor; execution and result access remain independent.

## Refreshed review queue (075)

Cards retain organization, optional batch and page size, and clear search, supplier, exception and visited-page filters. Table headings expose the active cohort/refinements. The queue card “Invoices processed” counts all created invoice cases and separately discloses completed processing; Overview continues to count completed processing. Amount under review is invoice value, separately per currency with missing-value coverage, never discrepancy or payment authority.

Summary and table are independent live observations with independent retry; Refresh restarts the queue and refreshes both. Failed aggregates show unavailable, never guessed totals. Alternating rows use mint hover/focus and teal leading accents. Only Review required badges have the amber 2.4-second halo/dot pulse; awaiting information stays static blue, and reduced motion disables animations. Native supplier keyboard opening preserves return focus; row clicks ignore text selections, modified clicks and embedded controls.

Run `PYTHONPATH=backend backend/.venv/bin/python -m scripts.verify_queue_refresh` from the root with Docker and installed Chromium for exclusively owned persistent synthetic acceptance. It records desktop/390-pixel evidence under `tasks/evidence/xSyncrAI-075/`, compares scoped API counts, and checks read-only business fingerprints before cleanup. No model/provider calls are made.

075 delivery plan: [archived refresh-review-queue](../openspec/changes/archive/2026-11-25-refresh-review-queue/proposal.md); [acceptance record](../tasks/xSyncrAI-075.md).

## Prioritized reconciliation cards (076)

The case workspace consumes the additive `check-outcomes-v1` application projection.
The summary counts deterministic passes over all applicable **reported** checks across
the case, excluding explicitly not-applicable results. It is independent of the loaded
page and never claims every possible rule ran. Review-needed checks precede not evaluated,
human-resolved and passed checks globally; not-applicable checks are separately labeled.
Human resolution preserves the recorded failed result and offers the server-proven receipt.
Unknown coverage and stale analysis remain explicit. Review next opens the existing card;
correction/rerun/history flows retain their existing components and authority.

Run `npm run check` and `npm run build` under Node 24. The 076 disposable browser
harness and evidence are linked from [the story](../tasks/xSyncrAI-076.md).

076 is archived: [design and decisions](../openspec/changes/archive/2026-11-25-present-prioritized-check-outcomes/design.md); maintained requirements live in [case-inspection](../openspec/specs/case-inspection/spec.md). Verification evidence and known limits remain in the [task record](../tasks/xSyncrAI-076.md).

## Scoped case decisions — 058

Case decisions offers owners fresh eligibility, explicit issue selection, rationale
and authority basis, followed by Review decision and an explicit Save decision or
Save & next. Eligibility and whole-analysis blockers come from the server, including
observations on other pages. Resolving price alone leaves quantity issues open.
Human resolution remains distinct from automatic clearance. Rejection preserves
evidence and makes non-rejected batch peers stale; their reruns and decisions stay
explicit. Information requests are local records and send no email. No decision
authorizes payment or dispatches analysis.

Inspect recorded decisions is available to authorized readers. It shows immutable
receipts, actor IDs, recorded rationale/basis, selected issue/observation and evidence
IDs, and state at commit. These are historical records, not current applicability.
Legacy receipt unavailability remains explicit, with authorized, bounded inline rationale fragments and explicit continuation.
Pages use bounded server cursors; conflicts require a fresh read. Full revision/run
viewers remain separate work.

A lost response locks the original command/key for Retry same decision with fresh
CSRF. Retry is never automatic. The command is held in memory only: leaving or
reloading loses that local retry, so inspect recorded decisions before preparing
another. Abandon local retry warns that the original may already have committed.
A validated receipt remains saved even if current-state refresh fails; old case
views are hidden until a fresh read succeeds.

Save & next refreshes the case, then searches from the first server page within
the initiating filters and page size. It skips the saved case, waiting cases and
other nonactionable states and confirms candidate detail. This selects the first
other actionable result in server order, not necessarily the former row's successor.
Search pauses after ten pages and offers Continue search, restart, cancel or queue
return. Search failure is not exhaustion; read retries never repeat the decision.
Direct case links use the default queue. Desktop/390px keyboard and actual-service
verification are tracked in the scoped decision evidence under xSyncrAI-058.

Delivery and review results: [058 scoped decision evidence](../tasks/evidence/xSyncrAI-058/scoped-decisions-review.md).
For disposable real-service browser acceptance under Node 24, run
`PYTHONPATH=.:backend backend/.venv/bin/python -m scripts.verify_decision_workspace`
from the repository root. It requires Docker and installed Playwright Chromium,
creates its own synthetic scanner/workflow/database environment, records screenshots
under `tasks/evidence/xSyncrAI-058/decisions/`, and removes only owned resources.
It accepts no retained target and uses no paid providers.

### Remaining case-review functionality (058)

The owner workspace now offers bounded relationship target/citation discovery for
supplier, PO, PO line, receipt and email evidence. Each candidate, confirm, reject
or remove command is reviewed separately and uses the existing correction receipt
and frozen retry path. Rejection applies only to a current candidate; removal uses
its actual current link identity. Discovery never grants document access, and
source text never supplies business authority. A material edit stales batch analysis;
rerunning one case and recording a decision are explicit separate actions.

Field selection covers all published eleven header and seven line fields. Existing
stable lines are edited; no line insertion/deletion or master-data edit is offered.
Extended current detail values/immutable revisions retain exact decimal text and
explicit missing values. Optional interpretation reads recheck current context on
both sides of the bounded classification fragment.

Revisions and Analysis runs are separate paged read views. Selected runs pin their
own inputs, checks, explanations, citations, participants, configuration and versions.
No accepted current findings substitute for unavailable older content. Previews are
labeled; exact JSON uses explicit Unicode-code-point fragments, displays incomplete
raw text until complete, and stops at a 1 MiB aggregate browser limit. Committed
receipt outcome, applicability at acceptance and current applicability are separate
meanings. Legacy missing proof remains unknown. Receipts reuse validated presentation.

Foreground account checks still unmount private content. A single bounded 256 KiB
in-memory tab snapshot stores reading intent, draft text/IDs and uncertain command
bytes, outside Redux/devtools and browser storage. Same verified user/session expiry,
organization and role are required before recovery. Reads are fresh; drafts require
review; uncertain commands require explicit exact retry with fresh CSRF and block
fresh preparation. No command is submitted automatically. The verified effective
deadline has an independent purge timer, including account-service outages. Logout,
page teardown, access/session/organization/role change discard this private recovery;
the existing analysis retry mechanism retains its separately documented lifetime.
Native OS focus and screen-reader coverage are reported separately from Chromium
keyboard tests. Full visual parity remains task 077.

## Review composition and context (077)

The review queue groups supplier/invoice identity beside an authoritative result column,
with compact summary cards, a single search field/exception selector and independent supporting
context. Both review cards retain the combined server cohort. Scope/coverage details
remain in a keyboard-accessible disclosure; money remains exact and per currency.
The sidebar describes the first actionable match in server order, not model ranking.
The batch strip clearly identifies the selected batch or the suggested review's batch
and describes whole-batch counts. Unavailable reads never imply review completion.

Case sources/history and explanation/check/decision controls share the two-column
reference hierarchy with deliberate narrow stacking. Existing correction/relationship,
explicit rerun, decision, receipt, history and foreground-recovery protocols remain
separate. Source tabs use authoritative record kinds; unsupported previews retain
structured values and guarded originals rather than sample document paper.

The pinned baseline and full G01–G14/interaction matrix live in
[tasks/evidence/xSyncrAI-077](../tasks/evidence/xSyncrAI-077/baseline-review.md).
Visual acceptance remains separate from functional regression tests. The reproducible
baseline harness is `scripts.verify_review_parity_baseline`; never overwrite its baseline
captures with delivery screenshots. It uses an exclusively owned synthetic environment.

## Evaluation workspace (059)

`/evaluation` reads organization-scoped published aggregate reports, selecting the newest independent held-out run by default. Run/path/stage query selections survive reload and browser history. Development and compromised reports remain labeled; no-publication, request failure, unmeasured, undefined and measured-zero states are distinct. Cards show metric units/denominators, sample sizes and failure breakdowns; operational review actions remain unavailable until an authoritative count is supplied. Grouping and policy-learning measures retain the mock's future-scope note. See the [producer/API contract](../backend/examples/evaluation/README.md). Checked-in development examples do not establish held-out quality.

## Expanded processing pipeline (078)

The progress dialog uses the approved five-stage illustrations with a separate live
header, request counters/distribution, concurrent-stage badges, accepted/awaiting
outcome totals, compact batch activity and expandable real request inspection.
Up to 30 requests have anonymous count tiles; larger cohorts use aggregate segments.
Files, requests and repeated member work retain distinct units. No percentages,
ETAs, fixed sample outcomes, provider claims or mock scenario controls are shipped.

The carousel's presentation cursor retains the 1.4-second transition plus one
settled second, independently of actual job execution and live status. Only an
observed running stage animates. System reduced motion or Pause motion removes
animation without pausing polling or processing. View cases opens current
batch-filtered results during work and recap; recorded acceptance categories are
not today's review queue. Human-resolved remains distinct from auto-clearance.

The provider prefers additive progress v2 for blocked counts, with explicit legacy
fallback. Execution, stage, outcome-summary and request-activity reads keep separate
freshness and errors. Missing optional reads do not erase valid execution totals.
Transient outcome-summary failure recovers after execution finishes without
reopening. The shared scheduler retains nonoverlapping requests, 15-second timeouts,
2.5-second normal intervals and capped 30-second error backoff; hidden tabs pause.
Scope changes/authorization loss cancel requests and discard late responses.
Expanded activity reads bounded 25-request pages with safe execution reasons;
there is no fabricated chronological event feed. Closing the disclosure cancels
its reads independently of summary recovery.

Verification: run the progress and Start-analysis tests, typecheck, production build,
backend progress contract/projection tests and the disposable progress database
harness. Matched 1440px/390px app-versus-mock evidence belongs to task 078; synthetic
large-batch inspection does not establish increased processing capacity.

Reviewed story [078](../tasks/xSyncrAI-078.md) is complete; see its [archived change](../openspec/changes/archive/2026-11-29-expand-visual-processing-pipeline/proposal.md) and maintained [processing workspace](../openspec/specs/owner-intake-workspace/spec.md) / [analysis persistence](../openspec/specs/analysis-persistence/spec.md) specifications.
