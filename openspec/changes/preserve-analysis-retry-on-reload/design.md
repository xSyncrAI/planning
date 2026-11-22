## Cause

`attach()` registers `pagehide`, which calls `clear()`. It dispatches `workspace.reset` and
`session.cleared`. The store subscriber clears all `xsyncrai.analysis-command.v1:*` keys when
the selected organization changes or the status becomes anonymous, so every reload removed the
retry before the next document loaded.

## Fix

`hide()` marks the reset as a teardown for the duration of its synchronous dispatches, and the
subscriber skips recovery cleanup then. Every other path still clears.

After `/auth/me` succeeds, and before `session.accepted` lets private routes mount, the runtime
prunes keys whose user segment differs from the verified user or whose organization is not an
owner membership. Components still restore only their own key, which is built from the verified
user, selected organization, batch and optional case.

## Limits

The selected organization is not persisted across reload; the app selects the first membership.
A multi-organization owner who switches back to another organization after reloading clears all
retries, as an explicit organization change always has. Without session storage, the open page
keeps the retry in memory only.
