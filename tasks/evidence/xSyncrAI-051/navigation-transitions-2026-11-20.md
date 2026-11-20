# Stable workspace transitions — review candidate

Base: main `2f0cf79c427096fd64721a2eabab7d092e8dc748`. Scoped to story 051; no new backlog
story, redesign, backend policy or business behavior is introduced.

## Observed design problem

Hao reports that changing workspace tabs feels like a new layer jumps into view.
The current boundary replaces the complete workspace with a standalone current-
account loading page for every protected navigation and foreground recheck, then
mounts the whole workspace again. This disposes the header and responsive drawer,
not just the protected page. The candidate addresses that structural replacement;
the initial candidate's native appearance was subsequently reviewed at `32e04791`,
as recorded below.

## Candidate behavior and guard ownership

- Cold/unknown sessions retain the existing standalone checking/account handoff.
- A warm ready/checking state with a prior selected membership may retain only
  the public, inert frame. No cached identity, email, organization, role, active
  navigation links, sign-out action or business page is rendered while pending.
  Static skeletons occupy the frame; loading stays in the content area. No custom
  slide/overlay animations, delay to session checks or cached page content is used.
- SessionBoundary supplies a typed checked flag to its layout Outlet. The layout
  fails closed unless that flag is explicitly true AND current session status,
  route and membership match. Only then may the layout mount its private Outlet.
  The boundary still returns standalone error/no-access/sign-out/account states.
- Existing runtime revalidation, fixed-expiry handling, request cancellation and
  page disposal are unchanged. Picker File capture remains runtime-scoped and its
  existing regressions pass. Routing, responsive menu behavior and page content
  remain the existing implementations.

Two production files change: SessionBoundary.tsx and WorkspaceLayout.tsx.
The application APIs, calculation/matching/clearance logic, policy, dependencies,
HTTP releases and Mike's 050/042 are unchanged. Story 051 retains Done status;
the initial candidate was independently reviewed at `32e04791`; the later sidebar
geometry adjustment below still requires focused visual verification.

## Verification

- Five new regressions cover stationary desktop frame nodes across route and
  foreground checks, removal of identity/navigation/private evidence while those
  checks are held, no protected data reads during the hold, error/401 disposal,
  and fail-closed rendering without a checked boundary context.
- The two frame-preservation tests fail against the exact original production
  source and pass with the candidate. The other tests are safety controls.
- `npm run check`: clean typecheck/lint, **169 Vitest tests passed** (all 164 prior
  tests retained), frontend consumer contracts and both contract-checker tests pass.
- `npm run build` passes with the existing large-chunk advisory. No dependency or
  contract snapshot change. Local link targets are checked against the repository
  inventory. No production tests require real accounts or paid APIs.

## Original native-review checklist

This checklist was the author's original handoff. The author workspace did not
perform browser/native visual verification; the previous Chromium process-
singleton socket restriction is not presented as a passing browser result.
Independent completion at `32e04791` is recorded below.

On a separate checkout of the review head:

1. Review the boundary/layout checked contract and all pending/error/membership
   paths. Run frontend checks/build and the existing upload-picker harness.
2. If no blockers, rebuild/recreate only the demo frontend with its existing
   configuration. Retain existing demo batches, services, policy and private files.
3. In actual Chrome, compare switching all six tabs before/after at desktop and
   390px widths. Verify frame stability, no new overlay, heading/current link,
   keyboard menu closure, history and reasonable loading/empty/error behavior.
4. With a delayed current-account response, verify the old page and private
   identity/navigation are absent until validation succeeds; error or sign-out
   removes the retained frame. Recheck native Finder selection/cancel and drag/drop
   so the recently fixed picker does not regress.

Record the exact tested head and any remaining visual issues. Do not infer
security correctness from smooth animation or native smoothness from unit tests.
No database reset, provider calls, policy installation or merge is part of the
current verification. The demo's existing missing policy/050 pipeline remain
separate issues.


## Independent review of `32e04791` — November 20, 2026

As supplied by Hao, the independent reviewer found **no blockers** at exact head
`32e04791d5167289561794291d98e322a9da0662`.

- Reproduced frontend checks (169/169 tests, clean typecheck/lint/contracts),
  production build and both upload-picker harness scenarios. Reverting only the
  two production files makes three of the five new tests fail: the two frame
  tests previously checked by the author, plus the fail-closed context test.
- Rebuilt only the demo frontend from a clean export. The seven other services
  retained container IDs/start times. No existing data was changed/deleted and
  no policy/provider settings changed. A new synthetic test owner and two staging
  batches were added through the local account/Mailpit flow. No providers called.
- Actual Chrome at desktop and 390px, all six tabs: header/sidebar remained
  mounted, and the former full-page checking screen (1–3 frames in the control)
  did not appear. The inert placeholders/status lasted 1–4 local frames.
- While current-account responses were held, no identity/private content appeared
  on screen or in HTML. 503, 401 and sign-out removed the frame as intended.
  Keyboard menu, Escape/focus return, Enter navigation/menu closure and browser
  history passed. Real Finder six-file selection/cancel/explicit upload passed
  at both widths; Chrome drag handling passed for two real files (not physical
  Finder dragging).
- Installed Chrome used a throwaway profile and DevTools without focus emulation,
  plus macOS keystrokes for Finder. Scripted application switching did not deliver
  native Chrome focus events, so that path was not claimed as tested. Held
  foreground checks and Finder-triggered checks provide the reported coverage.
  An affected step was rerun after a brief Mac lock.

Raw results, method and screenshots are on Hao's Mac under
`/Users/cohahzy/xsyncrai-product-review-2026-11-19/pr12-native/`.
Credentials retained locally by the reviewer are not copied into this record.
The demo runs the reviewed initial candidate; rollback image is
`xsyncrai-demo-frontend:pre-pr12-a84b5f0`.

## Sidebar row geometry follow-up

The review also measured a residual visual shift: placeholder rows had a 46px
pitch while actual links were about 53px apart, accumulating about 35px by the
last item. This follow-up removes the separate fixed-height placeholder rows.
Both states now use the same List, row padding/margin, ListItemIcon spacing and
NavigationLabel/ListItemText typography and margins. Invisible **public route
labels**, not account data, reserve the actual line height; skeleton bars are
positioned outside normal flow. No guessed replacement pixel height is used.
The checked boundary contract and private-content conditions are unchanged.

All 169 tests, typecheck/lint/contracts and production build were rerun after this
adjustment and passed. No new CSS-mirroring unit assertion is presented as proof
of browser geometry. At the author's handoff the candidate had not been installed
on the Mac; focused row measurements, privacy and tab/Finder smoke checks were
requested. Their independent completion is recorded below.

The first post-load navigation sometimes focused the body in both builds; the
reviewer could not exclude driver effects. It is recorded as an inherited
observation, not attributed to this PR or changed by this follow-up. No merge,
policy change, provider call or database reset is performed by this update.


## Focused native re-review of `33775d0b` — November 20, 2026

Hao supplied the independent delta review of `32e04791` to exact head
`33775d0bf07797837dc950ecaac28d3e5b35c3b6`: **no blockers; sidebar row drift
resolved and privacy gating preserved**. Checks (169/169 tests, clean typecheck,
lint/contracts, production build and both picker-harness scenarios) passed again.
Only WorkspaceLayout.tsx changed in production; the checked/private-render
conditions remain unchanged and public labels alone reserve row height.

Only the demo frontend was rebuilt from a clean export of `33775d0`; served bundle
matched the reviewer's build. The other seven services retained container IDs and
start times. Rollback images remain `xsyncrai-demo-frontend:pr12-32e0479` and
`xsyncrai-demo-frontend:pre-pr12-a84b5f0`.

All six rows were measured in actual Chrome in each configuration:

| Viewport / drawer | Check trigger | Largest top/height/icon-centre/label difference | Ready / held pitch |
| --- | --- | --- | --- |
| 1440px | Foreground | 0px | 53.5 / 53.5px |
| 1440px | Tab switch | 0px | 53.5 / 53.5px |
| 390px, open menu | Foreground | 0px | 53.5 / 53.5px |
| 390px, open menu | Route change | 0px | 53.5 / 53.5px |

No rows shifted when checks completed. No private text, navigation links or
sign-out button appeared on screen or in HTML during held checks; 503 still
removed the frame. All six tabs, keyboard/mobile menu and history passed at both
widths without rebuilding the frame or flashing the full-page checking screen.

Real Finder selection of six files at desktop preserved every name through the
picker's session check, cancelling a reopened panel preserved the selection, and
an actual application switch this time triggered a recheck and kept the files.
Only explicit Upload sent one request; all six files passed security/processing.
This closes the prior native app-switch verification limit for the reported run.

One new synthetic staging batch, `PR12 frame review — row-metrics smoke batch`,
was added; existing data, services, policy and provider settings were preserved.
No providers called and no merge performed by the reviewer. Method, measurements
and side-by-side evidence remain on the Mac at
`~/xsyncrai-product-review-2026-11-19/pr12-native/delta-33775d0/`.

Remaining non-blocking presentation observation: the ready email wraps to two
lines, making the account block taller and moving its avatar about 10px. No
further adjustment is included. The earlier first-tab heading-focus observation
remains separate. The author's completion commit changes records only: reviewed
source, tests, dependencies and contracts stay byte-identical to `33775d0b`.
