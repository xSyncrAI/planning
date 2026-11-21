# Case activity and correction inspection design

## Base and reference

Base main: `10da8b5500cf0679257db4f52c4c5ef5c01b45d0`, after PR #14. Full story
058 remains In Progress, owned by Hao. The source snapshot is partial; publish only
the explicit changed paths on the complete GitHub tree, never its synthetic local
history. Preserve Mike's Overview/matching assistance, contracts and frozen worktrees.

References: the Case history section of `mocks/index.html`, Harbor Packaging's
correction/rerun walkthrough in `mocks/README.md`, backend `CASES.md` and `CORRECTIONS.md`,
and current release 13.0.0. The mock's session-local events and simulated rerun are
replaced only by existing persisted read APIs. There are no open PRs at scope selection;
040/041 remain unimplemented. Full decisions, revision/run viewers and mutation UI
are deliberately not fabricated from a read projection.

## UI and business meaning

The case page adds Case history with explicitly selected Activity and Corrections
views. It does not prefetch history merely on mounting. API order is retained and
identified as oldest first. Only the loaded page is shown; no total or complete-history
claim is calculated. Each view and correction operation list has independent bounded
forward/back navigation. Selected correction details reset on page/view changes.

Activity shows the recorded event type, time (with local zone) and actor identity.
The current authenticated user can be identified as Your account by UUID equality;
other users are labeled by short identifier, with the full ID in Record references.
A null actor is Actor not recorded, not an inferred system action. Unknown event
codes get a mechanical readable label. Decision metadata is historical only and does
not expose action controls or imply current authority.

Corrections distinguish Values changed from No input change using the recorded
receipt. Input revision is historical, not an analysis run number. A user explicitly
opens one correction's rationale and operation page. Values remain exact strings;
safe integer fields retain their exact representation. Null is No value (missing) and an
empty string is Empty value; neither becomes zero. Currency is not borrowed from the
current invoice. Link-state changes are labeled recorded relationships, with typed
identifiers preserved in references. Citation/provenance IDs are not linked to current
quote endpoints: historical membership may differ. No current source relationship or
business result is inferred from the correction's target or rationale.

## Existing reads and identity binding

All requests are guarded application GETs with same-origin credentials, no-store and
abort/15-second request limits. The application guard remains authoritative for roles
and resources. The history page provides input_revision, case_version, accepted_result_id
and analysis_current, all checked against the parent case detail.

Correction pages/details do not include that context. Bracket those reads with
`/history?limit=1` checks of the same four fields. List/detail receipt URLs must match
the exact case and command. Opening a detail validates its metadata against the selected
summary, then reads one bounded operation page and the one bounded text rationale,
before the final context check. It does not drain every operation page automatically.
Initial operations metadata is the API's explicit empty stub pointing at `/operations`,
not an ordinary cursor page. Later operation pages are likewise context-fenced.

Continuations must be same-case/same-command collection paths with only one cursor
and optional limit. Cursor/URL pairing, record IDs, bounds and typed scalar/link values
are validated; unknown object properties are not displayed. Before/after raw values
and rationale render as React text. Large or malformed data fails safely, never as an
empty success. A late response from an aborted scope cannot expire a replacement session.

The component is keyed by organization, case, viewer ID and detail context, and owns
an abort controller for that immutable mount. Read errors clear all loaded history and
detail, including before/after values and rationale. A 401 uses the established session
handoff; 403/404/409 remain explicit failures. Refresh case invokes the parent detail
reload. No read retries or business mutations occur automatically.

## Keyboard and lifecycle

Busy controls remain focusable with aria-disabled; a synchronous lock prevents duplicate
dispatch. Tabs retain a mounted panel container. Pagination/detail opening focuses the
new section heading only if the reader has not moved to another control. Errors provide
a focusable safe heading and explicit Refresh case. This behavior is scoped to the new
panel and does not claim to fix PR #14's retained Low gaps or the session-boundary reset.

## Evidence and limits

Author verification uses DOM tests with mocked current API shapes, including the real
App case route. It does not establish actual PostgreSQL authority, populated historical
records, an API capability deployment, native browser focus or screen-reader behavior.
No Mac demo rebuild, source data edit, database reset or provider request is performed.
Keep the follow-up draft for independent code and actual-service desktop/390px review.

## Review correction after 518516e

A null before/after field means that the recorded value was missing, including a
deliberate correction that cleared it. The label is No value (missing), never a claim
that history was not recorded. Actor not recorded remains the separate label for a
null actor identity. Empty string and numeric zero remain distinct. This copy change
does not infer why a value is absent or change persisted values/receipt semantics.

Tests independently exercise clearing and supplying a PO number, the other-user/null
actor labels, same-case revision-context replacement and two-step change-page return.
The known Low focus loss when moving into content about to be replaced remains a
follow-up; this wording/test revision does not change the shared focus implementation.
