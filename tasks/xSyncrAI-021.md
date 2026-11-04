# xSyncrAI-021 — Provide seed, reset, and demo fixtures

| Field | Value |
| --- | --- |
| Status | Done (final closeout review passed at `72835a9`; PR #7 merged as `7bd8252`) |
| Phase / scope | Phase 1 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-007, xSyncrAI-010, xSyncrAI-011, xSyncrAI-017, and xSyncrAI-018 (all Done) |
| OpenSpec change | [`2026-11-04-demo-seed-and-reset`](../openspec/changes/archive/2026-11-04-demo-seed-and-reset/proposal.md) (archived, 29/29 tasks) |

## Objective

Provide a repeatable local command that creates two owners and organizations with synthetic intake data, and a reset limited to the named development database. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-021--provide-seed-reset-and-demo-fixtures) is maintained from JSON.

## Planned approach

Details are in the [design](../openspec/changes/archive/2026-11-04-demo-seed-and-reset/design.md) and [requirements](../openspec/changes/archive/2026-11-04-demo-seed-and-reset/specs/demo-environment/spec.md).

- **Target:** a separate `xsyncrai-demo` Compose project with its own cluster, private folder, and `xsyncrai_demo` database. Each write needs a private claim, a database marker, and a matching cluster identifier, and anything absent or mismatched refuses. Reset can never target the ordinary `xsyncrai`.
- **Preflight:** setup checks dependencies, a fresh fixture build, the target, and account state, including that each stored hash matches its saved password. Only listed bootstrap effects may come first, and modified accounts are rejected unchanged.
- **Accounts:** two owners through the real registration, Mailpit, and verification API. There is no bypass, flag, migration, or role change.
- **Persisted:** only the account rows that onboarding already writes.
- **Prepared, not submitted:** files from v0.1 DB1 (CSV path) and DB2 (PDF path) under the ignored `output/demo/`. No intake data is persisted, and no end-to-end workflow is claimed.
- **Reset:** replaces only `xsyncrai_demo` after an exact confirmation and a quiescence protocol that stops and fences every writer. It recovers from interruption and refuses if demo evidence files exist.

## Approved decisions (November 3, 2026)

The owner approved [O1–O7](../openspec/changes/archive/2026-11-04-demo-seed-and-reset/design.md#owner-decisions), with conditions now in the design and specs. After the independent plan re-review passed, the owner authorized implementation, with these checkpoints: no runtime database connection between the replacement's rename and a successful post-check and initialization; the journal stays whenever release or recovery is incomplete; stale-lock recovery cannot steal a live process's lock; and coverage of concurrency, interrupted reset, and credential drift stays deterministic. The first real run of `./scripts/demo.sh` needs separate owner authorization.

- **O1:** prepared files satisfy 021's scope. Submission, staging, and reconciliation are out of scope, and nothing may claim that intake data is persisted.
- **O2:** no empty staging batches.
- **O3:** the dedicated `xsyncrai_demo`. Reset never targets the ordinary `xsyncrai`.
- **O4:** both owners verified through the existing registration and email verification flow.
- **O5:** random environment-specific passwords, stored privately, never committed or logged.
- **O6:** v0.1 DB1 CSV and DB2 PDF, subject to verification from a fresh build.
- **O7:** 011 and 018 added to the backlog.
  - **011** provides the verification routes and mail delivery that O4 requires.
  - **018** renders DB1's EML files and DB2's PDF, and writes the plans that are copied.

The backlog's acceptance text is unchanged. For this story, "synthetic intake data" means prepared input files, as O1 records.

## Independent plan review of `e85261a`: changes required

All three findings were addressed in the plan. O1–O7 are unchanged, and no login, intake, or reconciliation scope was added. **Independent re-review at `3a9362b`: PASS.** R1, R2, and R3 are closed at the plan level, and the owner authorized implementation under this change.

| Finding | Resolution |
| --- | --- |
| R1 (high): reset concurrency and evidence race | [Design D7](../openspec/changes/archive/2026-11-04-demo-seed-and-reset/design.md#d7-reset-replaces-one-database-through-a-recoverable-sequence): writer inventory, host lock, journal, stopped services, database fence, final count after the fence, and a post-replacement check |
| R2 (high): credential drift | [Design D6](../openspec/changes/archive/2026-11-04-demo-seed-and-reset/design.md#d6-preflight-repeat-runs-and-failure): each stored hash is verified against the saved password through the existing lookup, with no session or write |
| R3 (medium): preflight side effects | Design D6: inspection, bootstrap, and mutation classes, with tests for both boundaries |

## Handoffs

- **022:** must extend reset [as the design requires](../openspec/changes/archive/2026-11-04-demo-seed-and-reset/design.md#handoff-to-022) before any story writes a demo file, and must keep the rule that no file is written without a successful database transaction first. Until then, reset refuses.
- **012, 013, 022–024, and 065:** decide how prepared files are later submitted through real routes.

## Implementation

- **Wrapper:** `scripts/demo.sh` has fixed project, folder, and database names, and its quiescence protocol.
- **Admin side:** `localdev/demo.py` holds target proof, private state, preflight, normal-flow onboarding, and reset steps. `localdev/demo_inventory.py` holds the owners. `localdev/manage.py` gains the operations, and ordinary `prepare` refuses a demo folder.
- **Host side:** `synthetic/demo/` builds, verifies, copies, and scans prepared inputs.
- **Tests:** `localdev/tests/test_demo.py`, `localdev/tests/test_demo_wrapper.py`, `synthetic/demo/tests/`, and the disposable acceptance `scripts/verify_demo.py`.
- **Unchanged:** `compose.yaml`, Dockerfiles, API code, migrations, roles, grants, catalogues, goldens, held-out tooling, and the commitment.

### Refinements found while implementing

These are recorded in the design and specs.

- **Runtime logins (owner checkpoint).** Runtime logins get connect rights only in the last initialization step, after the post-check and every migration. Migrator logins are bootstrapped first.
- **Lock (owner checkpoint).** The lock is an atomically created symbolic link holding host, process ID, and start time. Only a provably gone holder loses it, and a second atomic link stops two operators from both replacing it.
- **Target identity.** Acceptance found that reset steps read the claim without checking the profile's target identity. They now prove it first, before any connection.
- **Post-check.** A rerun can arrive after services restarted, so the post-check stops them again before checking.
- **Docker probe.** Docker is probed after the fixture build, so a fixture failure makes no Docker call.
- **Wrapper coverage.** The harness runs a copy of the real wrapper against real disposable projects, with only its project and folder constants replaced. This goes further than the planned stub tests.

## Verification

**Baseline before any code change (`3a9362b`), November 3, 2026:** `localdev` 10 passed; `database/tests` 11 passed; `synthetic/tests` 113 passed; 017, render, and held-out suites 246 passed, 4 deselected; adversarial 285 passed. v0.1 and v0.2 `verify` passed in a temporary folder. The digest over all 59 tracked goldens, catalogues, and held-out files was `171c4c9e…8035`. No demo, ordinary, or developer resource was used.

Results below are on Python 3.13.18, ReportLab 4.4.10, Docker 24.0.2, and Compose 2.19.1.

| Check | Result |
| --- | --- |
| `backend/.venv/bin/python scripts/verify_demo.py` (disposable projects only) | 43 of 43 acceptance checks passed, exit 0. Containers, volumes, and networks equal the baseline listing, and no harness image remained |
| `backend/.venv/bin/python -m pytest localdev/tests -c localdev/pyproject.toml --rootdir localdev` | 306 passed |
| `synthetic/.venv/bin/python -m pytest synthetic/demo/tests` | 42 passed |
| `backend/.venv/bin/python -m pytest database/tests` | 11 passed |
| `backend/.venv/bin/python -m pytest synthetic/tests` | 113 passed |
| `synthetic/.venv/bin/python -m pytest synthetic/tests synthetic/render/tests synthetic/heldout/tests` | 246 passed, 4 container tests deselected |
| `synthetic/.venv/bin/python -m pytest synthetic/heldout/tests -m containers` (Docker) | 4 passed |
| `synthetic/.venv/bin/python -m pytest synthetic/adversarial/tests` | 285 passed |
| `backend` `pytest` | 184 passed |
| 017 and render `verify` in a temporary folder | v0.1: 200 files, tier 1 exact. v0.2: 90 files, tier 1 exact. Semantic checks passed |
| Fresh v0.1 build for O6 | Matches the approved inventory; PDF bytes matched the recorded golden on this toolchain |
| `verify_demo.py` with Docker unavailable | Exit 1, not skipped |
| Unmodified `scripts/compose-verify.sh` | **Fails, exit 1**, the same way at `3a9362b` and on this code: `Invalid account origin port`. See Limits |
| Scratch copy of `compose-verify.sh` using real free ports, on this code before the last `demo.py` change | Exit 0. Its two `FAIL` lines are its deliberate stopped-workflow and stopped-scanner checks. Later changes did not touch `manage.py` |
| `ruff check` and `ruff format --check` on `localdev` and `synthetic`; `ruff check` on `scripts/verify_demo.py` | Clean |
| `openspec validate demo-seed-and-reset --strict`; `openspec validate --specs --strict` | Valid; 20 passed, 0 failed |
| `openspec list` | 29/29 tasks |
| `python3 scripts/render_backlog.py --check` | Backlog Markdown matches JSON |
| Local Markdown link and anchor check (a scratch script, not a repository tool) | 169 files, 547 local links, 0 issues |
| `git diff --check` | Clean |
| `git diff 3a9362b` | Empty for `compose.yaml`, `backend`, `database`, `agentic-workflow`, `frontend`, ordinary Compose scripts, catalogues, goldens, held-out tooling, render code, and `docs/product` |
| `git diff 279136c` | Empty for the v0.1 catalogues, goldens, and manifest, `templates.py`, `plan.py`, `seal.py`, and the `v0.1-heldout-1` record |
| Digest of 59 protected files | Equals the baseline, `171c4c9e…8035` |

**Change after the acceptance run:** one over-long string in `localdev/demo.py` was split for lint. Its parsed AST is identical before and after, so the run still describes this code.

**Not run:** the real `./scripts/demo.sh` against `xsyncrai-demo`, `database.verify_evaluation`, and `database.verify`. Database and API code are byte-identical to `3a9362b`. The private held-out root and `~/.xsyncrai` were not accessed.

| Owner checkpoint | Evidence in `scripts/verify_demo.py` |
| --- | --- |
| No runtime connection between rename and successful post-check and initialization | Every runtime login is denied after a kill at the rename and at the post-check, and at faults after migrations and before the final grant. `PUBLIC` holds no connect right |
| Journal kept when release or recovery is incomplete | A kill after lifting the fence, and one before the release finishes, each keep the journal. Setup refuses until a rerun completes the release |
| Stale-lock recovery can't steal a live lock | A live holder keeps its lock against reset, setup, accounts, and down. Fast tests cover a reused process ID, uncertain holders, a takeover in progress, and four wrappers racing for one stale lock, where exactly one proceeds |
| Deterministic coverage | Races use fixed fault points or planted actions, not timing. Credential drift uses a same-parameter Argon2id replacement. Reset kills cover 16 points |

## Independent implementation review of `0cf8ace`: R1

**Finding.** `unrelated_accounts` was captured when reset began, before writers stopped, and stayed unchanged across recovery, so reset could delete more accounts than it reported.

**Fix, in `localdev/demo.py`; independent re-review passed at `108b2f4`.** The count is now measured in `fence_and_count`, on the database that is then deleted, with every writer excluded:

1. `CONNECTION LIMIT 0` admits only a superuser, and one read-only connection is held, because a fenced database accepts no connection at all.
2. `ALLOW_CONNECTIONS false` denies new connections, and every other session ends, so uncommitted work rolls back.
3. The count runs on the held connection and is written to the journal atomically. The journal holds `null` until then, and the replacement refuses to start without a measured count.

Recovery follows the journal phase. In `quiescing`, each attempt measures again, because services may have run since an earlier attempt. From `replacing`, the count is kept, because the original is fenced or gone and a rerun may see only the empty replacement. Release restores the connection limit, and a leftover limit without a journal refuses like a leftover fence. The fence itself isn't weakened: on a rerun that must reopen a fenced database, runtime logins stay denied by the limit, and a test checks this at each fault point.

| Check, recorded November 4, 2026 | Result |
| --- | --- |
| `localdev/tests` | 319 passed (306 at `0cf8ace`) |
| `verify_demo.py --only faults denied races counts`, on this code | 30 of 30 acceptance checks passed, exit 0 |
| **Regression 1** on this code: an account committed after reset-begin, before quiescence | Reports `Removed 1` |
| **Regression 2** on this code: interrupted release after services restart, then an added account and recovery | Reports `Removed 1` |
| Regression 1 against an export of `0cf8ace`, with only the new harness added | **Fails as required:** `Removed 0` |
| Regression 2 against an export of `0cf8ace`, with only the new harness added | **Fails as required:** `Removed 0` |
| Also on this code | A commit just before the fence is counted, and an open transaction that the fence rolls back is not. The count stays right after a kill at 9 later steps, including an empty replacement after the rename, and after a fault at 3 points inside the fence, where runtime logins stay denied and setup refuses |
| `synthetic/demo/tests`; `database/tests` | 42 passed; 11 passed |
| `synthetic/tests`, render, and held-out suites; adversarial suite | 246 passed, 4 deselected; 285 passed |
| `ruff` on `localdev` and `scripts/verify_demo.py` | Clean |
| Containers, volumes, networks, and harness images | Equal the baseline; no harness image remained |
| Digest of 59 protected files; `git diff 0cf8ace` for `compose.yaml`, service code, `scripts/demo.sh`, `synthetic`, `docs`, and `localdev/manage.py` | Equals the baseline, `171c4c9e…8035`; empty |

**Docker evidence rerun, because the changed logic reaches it:** setup, repeat runs, wrong-target refusals, normal reset containment, the 16 reset kill points, runtime denial, every race, and the new count scenarios. The core flow always runs, so proof changes are covered.

**Docker evidence reused from the 43-check run at `0cf8ace`, because these paths run no fence, release, or journal step:** cross-organization isolation, modified accounts, credential drift, preflight comparisons, the copied marker, the populated cluster, first creation, partial onboarding failures, and schema and grant boundaries. The changed code adds one connection-limit read to each proof, which the rerun setup and wrong-target checks exercise. The fence adds no role, grant, or schema object.

## OpenSpec and backlog state

Spec sync and archive ran as recorded in [OpenSpec closeout](#openspec-closeout-november-4-2026). Final closeout review passed at `72835a9`; PR #7 was subsequently merged with owner authorization. Delivery status is Done.

## Independent R1 re-review (November 4, 2026)

Reviewed [`108b2f4`](https://github.com/xSyncrAI/planning/commit/108b2f4e1767ef42dc816811b526788018755327). **PASS for R1; finding closed.**

- Independent execution of `localdev/tests/test_demo.py`: 209 passed, 1 skipped on Python 3.13.17. Ruff lint and format checks on the changed demo implementation and unit tests passed.
- Code review confirms the held read-only connection, superuser-only connection limit, connection fence, termination of other sessions, and count precede replacement. Recovery remeasures during `quiescing` and preserves the measured count from `replacing`, so an empty renamed replacement cannot overwrite it.
- GitHub comparison against `0cf8ace` confirms the six reported changes only; no generator, dataset, golden, protected schema/API code, or commitment change.
- Docker evidence remains implementer-reported: 30 targeted checks passed on the fix; unaffected checks are reused from the original 43-check run with the rationale above. The reviewer did not independently rerun Docker acceptance. No new concern justified demanding a complete 25-minute rerun.
- Review environment limitations remain explicit: wrapper tests could not complete because `ps` fails in this environment; fresh fixture tests were blocked at render verification on the differing toolchain. Neither is represented as an independent pass.
- The review environment has no OpenSpec CLI. No specification sync/archive was performed here. Complete closeout using the existing CLI, refresh links, and run strict validation plus backlog/link/diff checks before final closeout review.
- No real demo environment, ordinary development database, or private held-out root was run, reset, or accessed by the reviewer.

## OpenSpec closeout (November 4, 2026)

Run on top of `8181048`, using the `xsyncrai-archive` wrapper and `openspec-archive-change`, on the owner's instruction. This closeout changes only specifications, archived artifacts, links, and this record.

- **Completion (CLI):** `openspec status` reported 4/4 artifacts done, and `openspec list` reported 29/29 tasks.
- **Specification sync:**
  - New maintained [demo-environment](../openspec/specs/demo-environment/spec.md) specification (32 requirements, 75 scenarios).
  - [local-development-environment](../openspec/specs/local-development-environment/spec.md): `Ordinary environment has no reset` added; 12 requirements in total.
  - After the sync, each of the 33 delta requirements matched its maintained text exactly. The existing requirements and `## Purpose` of `local-development-environment` were left unchanged, and no delta operation headers remain.
- **Archive:** [`2026-11-04-demo-seed-and-reset`](../openspec/changes/archive/2026-11-04-demo-seed-and-reset/proposal.md). Relative links in the archived proposal and design were deepened by one level, and the follow-up note in its tasks was updated to record the closeout. This task record and `localdev/README.md` now link to the archive path.

| Check | Result |
| --- | --- |
| `openspec validate --all --strict` | 21 passed, 0 failed (all maintained specifications; no active changes remain) |
| `openspec list --json` | No active changes |
| `python3 scripts/render_backlog.py --check` | Backlog Markdown matches JSON |
| Local Markdown link and anchor check (a scratch script, not a repository tool; tracked and new files) | 170 files, 551 local links, 0 issues |
| `git diff --check` | Clean |
| Search for the old active-change path | No references remain |
| Diff against `8181048` outside `openspec`, `localdev/README.md`, and this record | Empty, including `docs/delivery`, `tasks/README.md`, and all implementation code |

**Not run:** test suites and Docker acceptance, because no implementation changed, so the results recorded above still describe this code. The real `./scripts/demo.sh` was not run, no environment was reset, and neither the private held-out root nor `~/.xsyncrai` was accessed. The first real run still needs the owner's authorization. PR #7 stays a draft, and nothing was merged.

## Final closeout review and merge (November 4, 2026)

Independent final closeout review of [`72835a9`](https://github.com/xSyncrAI/planning/commit/72835a9c33edc232013eb18721d23a7afe9109f6): **PASS**.

- All 33 delta requirements match maintained specifications: 32 requirements and 75 scenarios in the new demo-environment specification, and one added local-development-environment requirement. Existing local-development requirement blocks and Purpose text are unchanged; no delta headers remain.
- The archive is present at `openspec/changes/archive/2026-11-04-demo-seed-and-reset/` and no active OpenSpec changes remain in the committed tree. Independently checked 26 local file links in updated documentation; all targets exist.
- GitHub comparison against `8181048` confirms specification/archive/documentation changes only; implementation, backlog, goldens and commitment are unchanged. No runtime tests were rerun for that documentation-only closeout.
- Strict CLI validation and Docker evidence were not independently rerun; their existing results and limitations remain attributed in this record. The accepted targeted reruns and reused unaffected acceptance evidence are not represented as a single full-suite run at the final commit.
- With owner authorization, [PR #7](https://github.com/xSyncrAI/planning/pull/7) merged the reviewed head as [`7bd8252`](https://github.com/xSyncrAI/planning/commit/7bd8252910b3ed7f205cafc3e3fcfc49b28c74cd). Task/index/backlog are synchronized to Done.
- The first real demo run remains separate and has not been performed by this review/merge workflow. No database reset, private held-out access, or additional feature scope is implied by completion.

## Limits

- **Review boundary.** Final closeout review passed; R1 remains independently closed. Strict CLI and Docker results remain attributed to the recorded implementer runs, with the review environment limits preserved below.
- **Commit message correction.** The message of `0cf8ace` says 354 fast tests. The correct figure at that commit was 338 new tests: 296 in `localdev` and 42 in `synthetic/demo`.
- **Real demo project never run.** Destructive tests must not use `xsyncrai-demo`. A copy of the wrapper ran on disposable projects, differing only in its project and folder constants. Its fixed default ports, and the first real `./scripts/demo.sh` run, are still unexercised and need the owner's authorization.
- **`compose-verify.sh` already fails.** The unmodified script fails the same way at `3a9362b`, because it publishes UI port `0` and the API refuses that account origin (`Invalid account origin port`). It predates this story and was not changed. A scratch copy using real free ports passed on this code.
- **Interrupted lock takeover.** A crash during the brief takeover step leaves a file that refuses further commands and names itself, so it needs a manual check and removal.
- **Local test runs.** `.pytest_cache` under `localdev` and stale bytecode are scanned by the existing held-out isolation test, so demo tests avoid spelling forbidden names in test IDs or compiled constants.
- **Quiescence bound.** A developer deliberately writing into a volume with their own tool during a reset is detected, not prevented.
