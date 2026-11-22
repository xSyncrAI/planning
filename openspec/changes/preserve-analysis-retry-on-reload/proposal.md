## Why

An owner whose Start analysis or Rerun checks response was lost could retry the identical
command, but a same-tab reload discarded that retry. The session runtime's `pagehide`
teardown reset the workspace and session state, and the recovery cleanup treated that reset
as an organization change and sign-out. It removed every saved analysis command.

## What changes

A page teardown still discards private memory, but it no longer clears scoped analysis retry
commands. After the next verified session check, saved commands are pruned to the signed-in
user and organizations where that user is still an owner, before private pages mount.
Sign-out, rejected or expired sessions, account replacement and explicit organization changes
continue to clear every saved command.

## Impact

Frontend session runtime and the shared analysis recovery store only. No API, contract,
backend, dependency or provider change. Reload never submits; a retry still needs an explicit
click and a fresh CSRF proof.
