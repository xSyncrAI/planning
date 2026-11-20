# xSyncrAI-051 — Build the authenticated Material UI shell

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Unassigned |
| Dependencies | xSyncrAI-002, xSyncrAI-008, xSyncrAI-012 — all Done |
| OpenSpec change | [build-authenticated-workspace-shell](../openspec/changes/archive/2026-11-05-build-authenticated-workspace-shell/proposal.md) |

## Objective and scope

Implement the [051 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-051--build-the-authenticated-material-ui-shell). The [design](../openspec/changes/archive/2026-11-05-build-authenticated-workspace-shell/design.md), [navigation delta](../openspec/changes/archive/2026-11-05-build-authenticated-workspace-shell/specs/workspace-navigation/spec.md), [diagnostic delta](../openspec/changes/archive/2026-11-05-build-authenticated-workspace-shell/specs/demo-connectivity/spec.md) and [checklist](../openspec/changes/archive/2026-11-05-build-authenticated-workspace-shell/tasks.md) own details.

Delivered scope: real cookie-session guards/current context, Redux session/workspace slices, active-membership selection, safe expiry/sign-out and mock-aligned responsive Material UI chrome. The [mock walkthrough](../mocks/README.md#owner-login-and-account-preview) supplies shell/account/empty/expiry references; sample data, sample sign-in and simulation controls stay outside runtime. The [002 Redux discrepancy](xSyncrAI-002.md#acceptance-discrepancy-found-during-documentation-consolidation) is addressed prospectively by this state foundation without changing 002's history/status.

The six workspace routes become protected. Public `/diagnostics` preserves the credential-free development round trip; `/login` is a truthful handoff until 052 provides account forms. Business destinations remain honestly unimplemented. Account forms/token landing pages remain 052 and full server organization authorization remains 013. 052 must reconcile token-page no-referrer and safe CSRF bootstrap requirements; 051 preserves the existing shell-page contract without server exceptions. No blocking implementation decisions remain.

## Verification and handoff — November 4, 2026

Implemented `build-authenticated-workspace-shell`; all implementation tasks are complete and story 051 is In Review. The mock's navy 224px sidebar, organization context, account footer, white header and terracotta controls are translated into Material UI with an 800px drawer breakpoint. Business content remains explicitly unavailable. Screenshots: [desktop](evidence/xSyncrAI-051/desktop.png), [390px page](evidence/xSyncrAI-051/mobile.png), [long-name drawer](evidence/xSyncrAI-051/long-mobile.png). Reviewed wrapping and no visible horizontal overflow, keyboard menu open/Escape/focus restoration, route-heading focus, and current navigation. Contrast calculations: primary/white 5.91:1, focus/warm surface 3.66:1, focus/navy 3.77:1, secondary text/warm surface 5.24:1.

Executed frontend `npm run check` (54 tests, TypeScript, lint, consumer regression), `npm run build`, and `backend/.venv/bin/python scripts/contracts.py check`: passed. Node 24 and the Redux dependency lockfile were used; no HTTP release snapshots, backend behavior or migrations changed. Vite reports a non-blocking 560 kB chunk warning. Focused tests cover session transport validation, safe errors, timeouts/cancellation, secret-field stripping, fresh serializable stores, StrictMode, late responses, fixed expiry, foreground/cross-tab checks, membership revocation/identity replacement, no-access, sign-out 200/401/403/503 and public diagnostics without auth requests.

Live browser acceptance used a disposable `xs051-verify-…` Compose project and real registration, Mailpit verification and login APIs, with separate loopback dev (5191) and built preview (5192) servers and exact trusted origins. A harness-only listener on 5193 forwarded real API-issued synthetic cookies; no application login bypass was added. The reviewed helper is [verify_workspace_shell.py](../scripts/verify_workspace_shell.py), adapted from the executed temporary harness. Native Chrome controls were used after extension navigation/snapshot errors; the documented viewport capability set 390×844 and was reset afterward.

Verified real current account context; dev navigation, direct refresh and back/forward; preview direct private navigation and sign-out; desktop and 390px dev/preview drawer behavior; long account/organization names; valid-session/no-membership view; fixed expiry after shortening only a harness-owned session; API outage guarded error/retry; signed-out public diagnostic success on dev and preview and workflow-stopped failure clearing previous success. Fixture mutations affected only the disposable project, with no changes to developer databases. Local services and harness resources are cleaned up after verification.

Additional regression: `backend/.venv/bin/python -m pytest localdev/tests/test_demo.py localdev/tests/test_demo_wrapper.py -q` needed process identity access for lock tests. With that access, 308 passed and one existing historical guard failed: `test_compose_file_and_dockerfile_are_unchanged_by_the_demo` compares backend/database sources against commit `3a9362b`, which predates delivered account stories. This change does not modify those guarded files. The failure is recorded rather than changing unrelated historical assertions.

Strict OpenSpec validation, generated backlog consistency, scoped whitespace checks and 122 local links/anchors passed. No archive, commit or push was performed. Next: review the shell/evidence, then request sync/archive when ready. 052 still owns credential and token pages and its no-referrer/bootstrap decision; 013 still owns server organization authorization. Neither story is marked complete.

## Spec sync — November 4, 2026

Synced `build-authenticated-workspace-shell` into maintained [workspace navigation](../openspec/specs/workspace-navigation/spec.md) and [demo connectivity](../openspec/specs/demo-connectivity/spec.md). Navigation gained five account/session/presentation requirements and four updated requirements; diagnostics updated two requirements for the public entry and guarded Overview. Existing Purpose sections, scenario coverage and the unchanged responsive-navigation requirement were preserved; merge idempotence was checked.

`openspec validate --specs --strict` passed all 21 maintained specs; strict change validation, backlog consistency, local links/anchors and scoped whitespace checks passed. The active change and all evidence remain in place. Status stays In Review with owner/dependencies unchanged; sync adds no new implementation or acceptance claim. Review remains the next step before requesting archive. Existing verification limitations above and pending 052/013 scope remain unchanged.

## Review and archive — November 5, 2026

The user's archive request authorized finalizing the reviewed 051 delivery. Archived `build-authenticated-workspace-shell` with all four artifacts and 11/11 CLI-tracked tasks complete; both maintained capabilities were already synced and their delta requirement blocks were verified against the main specs before moving. Story 051 is Done based on the recorded acceptance evidence, with owner and dependencies unchanged.

Archive: [2026-11-05-build-authenticated-workspace-shell](../openspec/changes/archive/2026-11-05-build-authenticated-workspace-shell/proposal.md). Strict validation passed all 21 maintained specs and the change before archival. Relative artifact links were rebased, evidence retained, active inventory/backlog consistency and local links checked. Existing launcher regression and bundle-size limitations above remain recorded. No commit or push was performed. 052 account pages and 013 server authorization remain pending; their workflows were not started.


## Navigation transition follow-up — November 20, 2026

Hao reported a full-page layer/jump when selecting workspace tabs. The candidate
retains only the inert header/sidebar frame across a warm session recheck, while
removing private content, identity, organization/role and navigation controls until
validation completes. Initial access, failure/no-access and sign-out keep their
existing guarded handoff behavior. Runtime session checks/expiry, APIs, business
rules and 050/042 are unchanged.

[Scope and verification](evidence/xSyncrAI-051/navigation-transitions-2026-11-20.md):
169 frontend tests, typecheck/lint, consumer contracts and production build pass.
Two frame-preservation regressions fail against original main source and pass on
the candidate. Existing picker/session regressions pass. The independent review supplied by Hao found no blockers at `32e04791` and
reproduced the checks, real Chrome transitions at desktop/390px, private-content
gating, keyboard/history and Finder upload/cancel. Only the demo frontend was
rebuilt; existing data, other services and policy/provider settings were preserved.
A measured placeholder-row pitch mismatch is corrected in a subsequent visual-only
follow-up using shared ListItemText/row metrics. Hao's focused native re-review
of `33775d0b` reports no blockers: all six rows have 0px position/size drift and
53.5px pitch in held/ready states at 1440px and 390px. Privacy, tab/keyboard/history,
Finder/cancel and a real app-switch recheck pass; 169 tests/checks/build and both
picker scenarios pass again. The fail-closed test also fails against base, so three of all five new
tests fail there (the author previously ran only the two frame tests). The record
retains native evidence locations, limitations and an inherited focus observation. This is a follow-up to the delivered 051 behavior; its historical
Done/archive evidence remains intact.


The demo now runs the reviewed `33775d0b` build; only its frontend was replaced.
The completion record preserves the local evidence location and remaining minor
account-footer movement (about 10px on email wrapping). No additional code change
is included, and no business policy/provider/database reset is performed. The
reviewed transition fix is ready to merge via [PR #12](https://github.com/xSyncrAI/planning/pull/12).
