# Stable workspace transitions — review candidate

Base: main `2f0cf79c427096fd64721a2eabab7d092e8dc748`. Scoped to story 051; no new backlog
story, redesign, backend policy or business behavior is introduced.

## Observed design problem

Hao reports that changing workspace tabs feels like a new layer jumps into view.
The current boundary replaces the complete workspace with a standalone current-
account loading page for every protected navigation and foreground recheck, then
mounts the whole workspace again. This disposes the header and responsive drawer,
not just the protected page. The candidate addresses that structural replacement;
its subjective appearance has not yet been verified in the native browser.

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
this follow-up still requires independent review and native visual verification.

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

## Native review still needed

The live Mac demo has not been rebuilt from this candidate. This workspace did
not perform browser/native visual verification; the previous Chromium process-
singleton socket restriction is not presented as a passing browser result.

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
