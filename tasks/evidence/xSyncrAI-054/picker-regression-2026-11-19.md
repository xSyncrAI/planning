# Native file-picker regression follow-up

Base: main `259bb1cfdeac6ab464e45a016acd0d4a2f8604f7`. This is a bug fix to
054's existing **Supported selection** behavior, not a new feature or story.
The previous November 17 fix and acceptance evidence remain historical evidence.

## User-observed failure

During the guided walkthrough in Chrome on the Mac, selecting multiple synthetic
files in Finder and pressing Open did not display their names or enable Upload
files. Dragging the same evidence into the page did work. Six dragged CSV/EML
files were subsequently admitted, security-validated, normalized and finalized
in the user's demo batch. No provider was called.

## Root cause and narrow correction

Foreground session revalidation replaces the upload form. The existing one-task
delay handles a change event delivered immediately after focus, but does not
guarantee the native picker delivers its result before replacement. React's
delegated change handler does not receive an event on the detached old input.
The previous draft cache could preserve files already captured, not files whose
change event had yet to arrive. Previous tests covered only earlier event orders.

The runtime-scoped selection owner now attaches native change/cancel listeners
when the picker opens. These listeners survive replacement of the same-authority
form and notify the current form when the result arrives. The opening identity,
session, organization, role, route and authority epoch must still match. Changed
authority, errors, expiry, new selection, cancellation and submission release the
pending listener or reject its late result. Cancellation preserves the prior
draft. File objects remain memory-only; selection never sends an upload.

An in-progress upload retains its ordered retry payload; clearing the draft does
not erase the active form's explicit retry state. Session runtime/boundary,
revalidation timing, server authorization, dependencies and HTTP contracts are
unchanged. This does not address policy installation or stories 050/042.

## Verification

- Two new UI regressions fail on the original production source: native results
  arriving after the replacement form is ready, and while revalidation is still
  pending. Both use the detached original input. The fixed source passes both.
- Fourteen new selection tests exercise native delivery/order, listener teardown,
  cancellation and late-result refusal after logout, failed checks, identity,
  session, role, organization, route, epoch, expiry, submission, replacement picker
  and drag/drop selection. Existing tests remain, with the immediate-order test
  now explicitly opening the input before delivering its change event.
- `npm ci --ignore-scripts --no-audit --no-fund` succeeded with the existing lock.
- `npm run check`: typecheck and lint pass, **164 Vitest tests pass**, consumer
  contracts and both contract-checker regressions pass.
- `npm run build` passes. Vite retains its large-chunk advisory; no bundling change
  is included. `node --check acceptance/upload-picker.mjs` passes.

## Author browser verification limits and original handoff

The standalone browser harness uses actual React and session revalidation, a
Chromium file chooser and detached input, then explicit multipart submission and
an identical retry. API responses are isolated synthetic fixtures; it does not
test database admission or native Finder itself. It creates its own loopback
Vite server and browser context, aborts external requests and cleans up in finally.

Run from `frontend/` with the Playwright Chromium installed:

```sh
node acceptance/upload-picker.mjs
```

An existing compatible Chromium may be selected through `XS_CHROMIUM_EXECUTABLE`.
In the author's Linux workspace, Playwright's browser download returned HTTP 403;
the installed Chromium then failed at launch because the environment denies its
process-singleton Unix socket. No browser scenario ran beyond that launch. This
is a verification limit, not a passing browser test.

On the Mac, independently inspect the fix, run the harness and check a real
Finder multi-selection after rebuilding only the demo frontend. Use a new staging
synthetic batch; retain the existing finalized walkthrough batch. Verify names
persist, cancellation preserves a prior selection, Upload requires an explicit
click, and same-session focus revalidation still occurs. Keep the previous review
clone, demo database, 046/048 worktrees and all existing evidence intact. Do not
reset databases, install a policy, enable providers or call paid APIs for this fix.

The statements above describe the author's original handoff. The subsequent
independent review and Mac deployment are recorded below.


## Independent review and native closure — November 19, 2026

As supplied by Hao, the independent reviewer inspected exact head
`a84b5f09dc6505e839e8c81f6c02149ab66e2b78` in a fresh clone at
`/Users/cohahzy/planning-pr11-review` and reported **no blocking findings**.

- Independently reproduced `npm run check` (164/164 tests, clean typecheck/lint
  and contracts), production build and both browser-harness scenarios. Reverting
  only the two production source files to main caused the harness to fail because
  filenames did not appear.
- Rebuilt/recreated only the demo frontend using existing Compose configuration;
  all seven other demo services kept running. Existing data and worktrees were
  preserved; no policy/provider/database configuration was changed or reset.
- In installed Google Chrome with a fresh temporary profile, real Finder
  selection of six files followed by Open preserved all six names and enabled
  Upload, despite an observed session check replacing the original input. The old
  frontend control lost the names and left Upload disabled on the same path.
- Switching apps and returning preserved the selection. Reopening Finder and
  cancelling preserved the prior six names. Selection alone sent zero upload
  requests; explicit Upload sent one request and all six files passed security
  and processing.
- Two real files delivered through Chrome's drag handling remained unsubmitted
  until explicit Upload, then were admitted. This was not a physical Finder drag.

The reviewer discarded an initial Playwright-driven native attempt because its
focus simulation suppressed the relevant real focus transitions. The reported
native results use directly driven Chrome with foreground-window checks before
keystrokes. The automated harness and real Finder evidence are distinct checks.

Evidence supplied by Hao is retained on the Mac under
`/Users/cohahzy/xsyncrai-product-review-2026-11-19/pr11-native/`, with README,
raw results and screenshots cropped to the test window. Temporary browser
profiles and a diagnostic full-screen capture showing unrelated windows were
removed. The live demo now runs the PR build; rollback image is
`xsyncrai-demo-frontend:pre-pr11-259bb1c`. Earlier batches remain intact; the
review added two synthetic upload/control batches and one empty discarded-run
batch. Synthetic picker inputs are in `/Users/cohahzy/xsyncrai-pr11-finder-files`.

Non-blocking observations: browsers without input cancel events may retain an
unused, file-free listener until a later selection or lifecycle cleanup. Picker
capture depends on the current input-click path, exercised by the UI regressions.
The stale 'Upload admitted' message after a new selection is inherited and remains
outside this fix. Native Finder verification is complete at the reviewed head.
The author completion commit updates only these records, preserving reviewed code.
