# Tasks

009 delivers a reviewed policy record. Runtime requirements in the delta are acceptance obligations for downstream stories, not account implementation tasks here.

## 1. Adopt the owner policy in its owning document

- [x] 1.1 Update owner onboarding and decision sections in `docs/architecture/xSyncrAI-Accounts-and-Intake.md` with the confirmed registration choice and approved defaults from design.md; verify all seven policy requirements have corresponding documented decisions and remove stale owner-policy undecided wording.
- [x] 1.2 Record hashing/token library choices, lifetimes, normalization, revocation and abuse limits in that account design; verify against existing 005/006 table fields and explicitly identify future throttle storage without changing DDL or dependencies.
- [x] 1.3 Document exact local HTTP opt-in guards, secure HTTPS cookie policy and CSRF/token-page obligations; verify the description matches the same-origin proxy and preserves the current diagnostic and client session separation.

## 2. Record downstream acceptance and review evidence

- [x] 2.1 Add a concise downstream ownership/verification matrix to the account design, linking 010–015 and 051/052; verify it includes Mailpit lifecycle, atomic reset, two-organization access, transport/CSRF negative cases and the missing owner mock coverage, without changing other story statuses.
- [x] 2.2 Validate the change with `openspec validate decide-owner-onboarding-session-policy --strict`, run `python3 scripts/render_backlog.py --check`, check modified Markdown file targets and scoped whitespace; record actual results and explicitly state runtime account checks remain pending.
- [x] 2.3 Update `tasks/xSyncrAI-009.md`, its index row and scoped backlog status to reflect the policy deliverable and review state; regenerate/check backlog if JSON changes and verify no dependent story is marked delivered from this spike.

## Workflow follow-up

- Review the policy record before requesting archive/spec synchronization.
- Plan account runtime and UI stories separately; do not begin them automatically.
