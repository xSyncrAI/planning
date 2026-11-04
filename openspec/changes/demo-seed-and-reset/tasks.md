# Tasks

Planning only. Nothing here has been implemented, and xSyncrAI-021 stays To Do until the owner approves the plan. Destructive checks run only on projects that the harness creates. No task reads or changes the private held-out root, `~/.xsyncrai`, the ordinary Compose project, or an existing demo project.

## 1. Approval and baseline

- [ ] 1.1 Record the owner's answers to O1–O7 in the design and task record, and adjust specs and tasks if an answer differs from its default. Do not start without them. Then move 021 to In Progress in the backlog JSON, regenerated Markdown, task record, and index. Verify with `python3 scripts/render_backlog.py --check`.
- [ ] 1.2 Record the baseline before code changes: `localdev`, `database/tests`, and synthetic suites; 017 and render `verify` in a temporary folder; and digests of the goldens, catalogues, held-out tooling, and commitment. Verify that the results are in `tasks/xSyncrAI-021.md` and that no developer resource was used.

## 2. Target proof and private state

- [ ] 2.1 Add `localdev/demo.py` with the fixed target, private profile, exclusive claim file, and capability exports in a demo folder. Verify with unit tests for file modes, repeat runs that keep credentials, and refusal of an ordinary profile before any connection.
- [ ] 2.2 Implement the proof checks and pristine-cluster rule as functions over observed facts (design D2). Verify with unit tests for each failed check, for no force option, and for refusal messages that hold no values.
- [ ] 2.3 Make ordinary `prepare` refuse a demo folder without writing. Verify with `localdev/tests` that the folder is unchanged and that ordinary `prepare` results are otherwise byte-identical.
- [ ] 2.4 Add `scripts/demo.sh` with the fixed project and folder, port-only overrides, and exact reset confirmation. Verify with a stub `docker` that every invocation names `xsyncrai-demo`, that override variables and target arguments exit non-zero with no Docker call, and that the real project is never used.

## 3. Prepared inputs

- [ ] 3.1 Add `synthetic/demo/` to generate and verify v0.1 in a temporary folder and write the allowlisted files, derived plans, and manifest (design D8). Verify the inventory of 4 CSV and 2 EML files for `alder` and 3 CSV and 1 PDF file for `birch`, digest matches, byte-identical repeats, and refusal of unknown content in the output folder.
- [ ] 3.2 Add the prepared-output scan and tests. Verify that one planted identifier, label word, seed value, and evaluation file each fail and name the file, that DB1's deferred occurrence is absent, and that the two organizations' identifiers are disjoint.
- [ ] 3.3 Add static checks. Verify that demo sources name no held-out location or seed input, that `localdev` has no `synthetic` reference, and that existing isolation and preservation tests still pass unchanged.

## 4. Owners through normal onboarding

- [ ] 4.1 Add `localdev/demo_inventory.py` and generate private passwords once. Verify that `.test` addresses pass the API's validator, that passwords pass the real policy, and that no password appears in Git or output.
- [ ] 4.2 Implement the HTTP client and state machine (design D3, D6). Verify with unit tests over a fake transport for each owner state, suppressed resends, invalid stale tokens, and drift refusal before any mutation.
- [ ] 4.3 Implement `accounts`, `files`, `setup`, and `status`, with file preparation first. Verify that a failed preparation makes no Docker call in a stub test and that status states that no file has been submitted.

## 5. Contained reset

- [ ] 5.1 Implement the reset sequence and recovery table (design D7) with an internal fault hook that is unreachable from the command line. Verify with unit tests for the state decisions, including refusal of an unmarked `xsyncrai_demo`.
- [ ] 5.2 Add the evidence-file refusal and API restart to the wrapper. Verify with a stub test that the refusal runs before the reset operation, and that no file-removal command exists.

## 6. Disposable acceptance

- [ ] 6.1 Add `scripts/verify_demo.py` with a unique project, temporary folder, and neighbor project, removing only those by exact name. Verify that it fails when Docker is unavailable and that a listing of ordinary and demo resources is identical before and after.
- [ ] 6.2 Accept wrong-target refusal: an unmarked database, a foreign token, a disposable marker, a copied marker on the neighbor cluster, and a populated cluster each refuse and leave sentinels unchanged.
- [ ] 6.3 Accept setup and repeats: the persisted-record inventory by a catalog-driven count; verified owners through consumed tokens; unchanged IDs, hashes, and verification times; no new mail on a repeat; and an unrelated account preserved.
- [ ] 6.4 Accept cross-organization isolation with real `xs_app` transactions: other-organization reads return nothing, and a batch insert is denied and rolled back.
- [ ] 6.5 Accept partial failure: API stopped between owners, Mailpit stopped, a cooldown rerun, and drift, each followed by the documented recovery with no duplicates.
- [ ] 6.6 Accept reset: a missing confirmation, recovery from every fault point, containment of sibling, default, neighbor, role, and private-folder sentinels, evidence refusal, and a following `setup` with the same emails, names, and passwords.
- [ ] 6.7 Accept boundaries: roles, grants, and schema objects match a fresh ordinary initialization; captured output holds no secret; and ordinary startup creates no demo material.

## 7. Documentation and integration

- [ ] 7.1 Document the demo in `localdev/README.md`, `synthetic/README.md`, and the root README: commands, ports, what is persisted and what is only prepared, reset scope, recovery, manual removal for this project only, and what is still not provided. Verify by running the documented commands in the disposable harness flow and running the link check.
- [ ] 7.2 Run the integration checks: `localdev`, `database/tests`, synthetic, adversarial, and held-out suites; 017 and render `verify`; `scripts/verify_demo.py`; existing `compose-verify` where relevant; ruff; strict OpenSpec validation; the backlog check; the link check; `git diff --check`; and preservation diffs. Record actual results and toolchain limits in `tasks/xSyncrAI-021.md`.

## Workflow follow-up

- Independent review of the implementation, then spec sync and archive after review.
- 022 extends reset before it writes demo files. 012, 013, 022–024, and 065 decide how prepared files are later submitted through real routes.
