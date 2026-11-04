# Tasks

The owner approved decisions O1–O7 on November 3, 2026. The independent plan re-review passed at `3a9362b`, and the owner authorized implementation. Destructive checks run only on projects that the harness creates. No task reads or changes the private held-out root, `~/.xsyncrai`, the ordinary Compose project, or an existing demo project.

## 1. Approval and baseline

- [x] 1.1 Confirm that the independent plan review passed and that the owner's implementation authorization is recorded in the task record. Do not start without both. Then move 021 to In Progress in the backlog JSON, regenerated Markdown, task record, and index. Verify with `python3 scripts/render_backlog.py --check`.
- [x] 1.2 Record the baseline before code changes: `localdev`, `database/tests`, and synthetic suites; 017 and render `verify` in a temporary folder; and digests of the goldens, catalogues, held-out tooling, and commitment. Verify that the results are in `tasks/xSyncrAI-021.md` and that no developer resource was used.

## 2. Target proof and private state

- [x] 2.1 Add `localdev/demo.py` with the fixed target, private profile, exclusive claim file, and capability exports in a demo folder. Verify with unit tests for file modes, repeat runs that keep credentials, and refusal of an ordinary profile before any connection.
- [x] 2.2 Implement the proof checks and pristine-cluster rule as functions over observed facts (design D2). Verify with unit tests that each absent, malformed, or mismatched item refuses, that a failed query refuses, that `xsyncrai` and any other name are rejected before a statement is built, that a private folder with files and no claim refuses, that only setup can claim a pristine cluster, including after an interrupted first creation, that no force option exists, and that refusal messages hold no values.
- [x] 2.3 Make ordinary `prepare` refuse a demo folder without writing. Verify with `localdev/tests` that the folder is unchanged and that ordinary `prepare` results are otherwise byte-identical.
- [x] 2.4 Add `scripts/demo.sh` with the fixed project and folder, port-only overrides, and exact reset confirmation. Verify with a stub `docker` that every invocation names `xsyncrai-demo`, that override variables and target arguments exit non-zero with no Docker call, and that the real project is never used.

## 3. Prepared inputs

- [x] 3.1 Add `synthetic/demo/` to generate and verify v0.1 in a temporary folder and write the allowlisted files, derived plans, and manifest (design D8). Verify from a fresh build the inventory of 4 CSV and 2 EML files for `alder` and 3 CSV and 1 PDF file for `birch`, digest matches, byte-identical repeats, publishing only on request after the checks pass, and refusal of unknown content in the output folder. If the fresh build disagrees with the approved selection, stop and report to the owner.
- [x] 3.2 Add the prepared-output scan and tests. Verify that one planted identifier, label word, seed value, and evaluation file each fail and name the file, that DB1's deferred occurrence is absent, and that the two organizations' identifiers are disjoint.
- [x] 3.3 Add static checks. Verify that demo sources name no held-out location or seed input, that `localdev` has no `synthetic` reference, and that existing isolation and preservation tests still pass unchanged.

## 4. Owners through normal onboarding

- [x] 4.1 Add `localdev/demo_inventory.py` and generate private passwords once. Verify that `.test` addresses pass the API's validator, that passwords pass the real policy, and that no password appears in Git or output.
- [x] 4.2 Implement the HTTP client and state machine (design D3, D6). Verify with unit tests over a fake transport for each owner state, suppressed resends, and invalid stale tokens, and that each listed account modification, including a lost password file, changes neither owner.
- [x] 4.3 Implement the credential check through `app.credential_lookup` and `pwdlib` verification (design D6). Verify with unit tests for a match, a mismatch, and no row; a test in the built admin image that `pwdlib` verifies a backend hash; a static test forbidding rehash or update calls and new grants; and no value in output.
- [x] 4.4 Implement the setup preflight and effect classes of design D6. Verify with unit and stub tests that each failed check names itself; that a failure at step 1 or 2 makes no Docker call and creates no folder; that a recording fake detects any Class C call during preflight; that inspection SQL runs read-only; and that an existing private folder is byte-identical afterward.
- [x] 4.5 Implement `accounts`, `files`, `setup`, and `status`. Verify with stub tests that a fixture failure makes no Docker call, and that status states that no file has been submitted and no intake data is persisted.

## 5. Contained reset

- [x] 5.1 Implement the database steps and recovery table of design D7, with the fault argument reachable only from a function call, and use the same steps to create the first database. Verify with unit tests for every row of the state table, including a fenced database without a journal, an unmarked or foreign `xsyncrai_demo`, a replacement with data or another marker, a malformed journal, and nothing recoverable.
- [x] 5.2 Implement the wrapper's quiescence protocol: host lock, journal, stopping services, quiet check, read-only evidence count, release, post-check, and restarting recorded services. Verify with stub `docker` tests for the exact command order; that every failed or unexpected Docker result refuses and takes the design's failure action; that a live lock refuses and a stale one is replaced; that `setup` and `accounts` refuse while a journal exists; and that no file-removal command exists.
- [x] 5.3 Verify with a static test that no command-line option or environment variable reaches the fault argument, and that destructive statements appear only with the fixed names.

## 6. Disposable acceptance

- [x] 6.1 Add `scripts/verify_demo.py` with a unique project, temporary folder, and neighbor project, removing only those by exact name. Verify that it fails when Docker is unavailable and that a listing of ordinary and demo resources is identical before and after.
- [x] 6.2 Accept wrong-target refusal: a removed or malformed claim, a mismatched or missing identifier, an unmarked database, a foreign token, a disposable marker, a copied marker on the neighbor cluster, and a populated cluster each refuse and leave sentinels unchanged, including in the cluster's `xsyncrai` database.
- [x] 6.3 Accept setup and repeats: the persisted-record inventory by a catalog-driven count; verified owners through consumed tokens; unchanged IDs, hashes, and verification times; no new mail on a repeat; and an unrelated account preserved.
- [x] 6.4 Accept cross-organization isolation with real `xs_app` transactions: other-organization reads return nothing, and a batch insert is denied and rolled back.
- [x] 6.5 Accept partial failure: API stopped between owners, Mailpit stopped, and a cooldown rerun, each followed by the documented recovery with no duplicates. Each account modification from design D6 leaves both owners unchanged.
- [x] 6.6 Accept reset: a missing confirmation, recovery after a fault at each of the 12 steps and from each state in the design D7 table, refusal of a foreign replacement and of a target with nothing recoverable, containment of sibling, default, neighbor, role, and private-folder sentinels, evidence refusal, and a following `setup` with the same emails, names, and passwords.
- [x] 6.7 Accept boundaries: roles, grants, and schema objects match a fresh ordinary initialization; onboarding routes and evaluation isolation tests are unchanged and pass; captured output holds no secret; and ordinary startup creates no demo material.
- [x] 6.8 Accept the preflight boundary on real projects. **Prohibited:** one failure per check on an existing project leaves logical database content, private folder bytes and modes, inbox count, and `output/demo` digests equal. **Permitted:** a failure after services start on a new project leaves exactly the listed bootstrap effects, with a claim without an identifier, no project role, no `xsyncrai_demo`, and no password file.
- [x] 6.9 Accept credential drift: replacing a stored hash with a valid Argon2id hash of another password, using the same parameters and versions, makes setup refuse both owners, with no row changed and no mail. Also test an altered saved password and a disabled user. An untouched repeat run still passes, and captured output holds no value.
- [x] 6.10 Accept the reset race, deterministically: an open transaction rolls back at the fence; a prepared transaction refuses and releases; a one-shot container or restarted `api` after the fence refuses and releases; a capability login after the fence is denied; a restarted `api` creates no row; a file planted before the final count refuses and releases; a file planted between the final count and the drop is caught at the post-check with access withheld, and the rerun stays refused until the file is gone; and a concurrent command gets `busy`.

## 7. Documentation and integration

- [x] 7.1 Document the demo in `localdev/README.md`, `synthetic/README.md`, and the root README: commands, ports, what is persisted and what is only prepared, reset scope, recovery, manual removal for this project only, the quiescence protocol and its bound, the 022 handoff, and what is still not provided. Verify by running the documented commands in the disposable harness flow and running the link check.
- [x] 7.2 Run the integration checks: `localdev`, `database/tests`, synthetic, adversarial, and held-out suites; 017 and render `verify`; `scripts/verify_demo.py`; existing `compose-verify` where relevant; ruff; strict OpenSpec validation; the backlog check; the link check; `git diff --check`; and preservation diffs. Record actual results and toolchain limits in `tasks/xSyncrAI-021.md`.

## Workflow follow-up

- **Independent review:** finding R1 on `0cf8ace` was closed at `108b2f4`. See `tasks/xSyncrAI-021.md` for evidence and limits.
- **Closeout (November 4, 2026):** CLI completion checks passed (4/4 artifacts, 29/29 tasks), the delta specs were synced to the maintained specifications, and this change was archived. Final closeout review is pending. See `tasks/xSyncrAI-021.md` for results.
- The first real run of `./scripts/demo.sh` against `xsyncrai-demo` is manual and needs the owner's authorization, because automated tests must not use that project.
- 022, or the first story that writes demo files, extends reset first, following the design's handoff. 012, 013, 022–024, and 065 decide how prepared files are later submitted through real routes.
