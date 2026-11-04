# xSyncrAI-019 — Separate development and held-out labels

| Field | Value |
| --- | --- |
| Status | Done (final review passed at `a657a68`; PR #5 merged as `86d0798`) |
| Phase / scope | Phase 2 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-006 (Done), xSyncrAI-016 (Done), xSyncrAI-017 (Done); reuses xSyncrAI-018 (Done) |
| OpenSpec change | [`2026-11-03-seal-heldout-fixtures`](../openspec/changes/archive/2026-11-03-seal-heldout-fixtures/proposal.md) (archived, 17/17 tasks) |

## Objective

Generate and seal the held-out acceptance cohort planned in [manifest](../docs/product/xSyncrAI-Fixture-Manifest-v0.1.md) §7.2, §7.3, and §9. Keep its ground truth inaccessible to runtime roles, containers, and model inputs, and keep related pricing events and scenario families within one split. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-019--separate-development-and-held-out-labels) is maintained from JSON.

## Approved decisions (November 3, 2026)

Details are in the [design](../openspec/changes/archive/2026-11-03-seal-heldout-fixtures/design.md) and [requirements](../openspec/changes/archive/2026-11-03-seal-heldout-fixtures/specs/synthetic-heldout-sealing/spec.md). They were updated before coding.

1. Public scenario templates with private generation. The agent uses disposable seeds only; the owner runs the real seal. The owner completed the real seal; the agent has not read the private root.
2. Genuinely new business values (quantities, prices, increases, receipt compositions, shortfalls, discrepancies, dates), with a novelty check against development signatures and an independently authored oracle.
3. An owner-only root outside the checkout; encrypted backup is the owner's responsibility. The commitment is exactly defined and exposes no seed, seed digest, path, or per-file digest.
4. Narrow 017/018 injection points. Development commands, catalogues, bytes, and goldens are preserved, and the public CLIs have no held-out mode.
5. Minimal database support on the existing grants (inspected; not broadened), tested only in a disposable database.
6. Precise overlap classes and permitted shared vocabulary. Families come from business references, not shared files or batches.
7. Container and static checks as bounded evidence, with a required Docker gate.

## Implementation (November 3, 2026)

- **`synthetic/heldout/`** (locked synthetic environment):
  - `plan.py` reads manifest §9, §7.2, and §7.3 at run time; no held-out ID is written in code.
  - `templates.py` holds 13 family builders with public value ranges and December 2026 windows, and writes results literally.
  - `catalogue.py` assigns seeded internal IDs, redraws on development signatures, and builds steps and transcriptions.
  - `checks.py` covers conformance, families, overlap, leakage, and PDFs.
  - `seal.py` implements guards, `init`, `seal`, the commitment, and `verify`; `__main__.py` is the CLI.
  - 64 tests, including 4 under `-m containers`.
- **017 injection points** (`synthetic/build.py`):
  - `Generator(..., split, reserved, windows, case_pattern)`, with development defaults.
  - Identifier, address, and name draws skip reserved development values and redraw on an internal collision.
  - The 017 output is still byte-identical to its 200 golden digests.
- **018 injection point** (`synthetic/render/build.py`): `Profile` (name, verifier, overlay, placement, spans, notice, step evidence, generator arguments), with development defaults. Render goldens are unchanged.
- **Database:**
  - `database/evaluation_store.py` provides `register_sealed_dataset` (seed digest only, 32-byte check) and `insert_labels`, after `SET LOCAL ROLE xs_evaluator`.
  - `database/verify_evaluation.py` provides disposable-database evidence.
  - `database/tests/test_evaluation_store.py` tests the digest guard.
  - There is no CLI: real loading waits for runtime UUIDs (064).
- **Documentation:**
  - `synthetic/README.md` "Held-out sealing" covers commands, layout, commitment, verification, backup, retirement, bounds, and 019/020.
  - `synthetic/heldout/commitments/README.md`.
  - The manifest §1 status line.

### Findings

- **Pre-existing evaluator grant (not changed).** `xs_evaluator` holds `SELECT, INSERT` on `evaluation.alembic_version` as well as on `labels` and `sealed_datasets`, because 006's `GRANT ... ON ALL TABLES IN SCHEMA evaluation` runs after Alembic creates its version table. 019 neither adds nor uses it. Narrowing it would be a new evaluation migration, outside this story. It is pinned and labelled in `database.verify_evaluation`.
- **017 identifier draws could collide internally under other seeds.** Two held-out POs drew one number in a test seed. `_id` and `_address` now redraw on a collision with another owner. Development output is unchanged, since its seed had no collision; the golden is re-verified.

## Proposed follow-up (not assigned)

**Narrow the evaluator grant on `evaluation.alembic_version`.** `xs_evaluator` can `SELECT` and `INSERT` on the evaluation migration version table (see Findings).

- **Fix:** a reviewed evaluation migration should revoke it and update the frozen catalog expectation and `database.verify_evaluation`.
- **Scope:** this is outside 019, which uses only the label and dataset grants and leaves this one unchanged.
- **Status:** no backlog story owns it yet; create and assign one when the team decides.

## Verification

Recorded November 3, 2026 (uncommitted, branch `plan/xsyncrai-019-heldout-separation`). Every seed was disposable and every root temporary.

| Check | Result |
| --- | --- |
| 017 preservation | `generate` and `verify`: 200 files match the golden; `backend/.venv/bin/python -m pytest synthetic/tests`: 113 passed |
| 018 preservation | Render `generate` and `verify`: tier 1 exact, semantic checks passed; goldens unchanged |
| `synthetic/.venv/bin/python -m pytest synthetic/tests synthetic/render/tests synthetic/heldout/tests` | 228 passed, 4 container tests deselected (113 + 73 + 42) |
| Oracle | Under 4 seeds, price, total, coverage, ceiling, shortfall, unsupported-value, and variance results are re-derived from the generated CSV rows. Partial receipts sum to the quantity, the missing quantity is blank, the missing-PO candidate set is empty, duplicates differ in date, and the notice date precedes the effective date, which precedes the invoice date |
| Novelty | No held-out signature equals a development signature under several seeds. A poisoned development catalogue forces a redraw, and with one attempt allowed it refuses |
| Families and overlap | 15 components from business references equal the plan; 16 cases share one CSV without merging. A planted shared PO line fails. No overlap by class; a forced collision is redrawn, and an unrecoverable one names only its class |
| Sealing | Placement refused inside the repository, under `output/`, under `SYNCRAI_CONFIG_DIR`, and for a root containing the repository; loose permissions refused; `init` does not overwrite a seed; the tree is `0700`/`0600` |
| Commitment and tamper | The same seed reseals byte-identically; different seeds differ. Changed, missing, and extra files are named; an edited seal, substituted seed, and edited record are rejected. The public record holds only versions, toolchain, plan counts, algorithm, and commitment |
| Output and leakage | CLI output carries no seed, root path, internal or plan IDs, or identifiers. The runtime-input scan passes, and a planted internal ID is caught. The public CLIs refuse held-out material and expose no held-out option |
| Documented owner commands | `init`, `seal --publish`, and `verify` succeed with a disposable root and a throwaway version; a tampered PDF makes `verify` exit 1. The throwaway public record was deleted |
| `backend/.venv/bin/python -m database.verify_evaluation` (Docker) | 12/12 checks passed (summarized after this table) |
| `backend/.venv/bin/python -m pytest database/tests` | 11 passed |
| `synthetic/.venv/bin/python -m pytest synthetic/heldout/tests -m containers` (Docker 24.0.2) | 4 passed: `compose config` shows no held-out mount or variable; `api` and `workflow` see no private root, canary, or variable; a control mount is detected. Probe containers, volumes, and images removed |
| Static isolation | Compose mounts are only the config directory or named volumes; Dockerfiles copy no `synthetic`, `output`, or private material; service sources name no held-out location; planted violations are detected |
| `ruff check` / `ruff format --check` | Clean for `synthetic/` and the new `database/` files |
| `openspec validate seal-heldout-fixtures --strict`, `scripts/render_backlog.py --check`, `git diff --check`, link check | Valid; matches; clean; 0 link issues |
| Private-material scan | No seed, seal, sealed-ID, or commitment artifact in the repository; no `~/.xsyncrai` directory created by this work |

The 12 disposable-database checks:

- the evaluator holds exactly the eval_0001 grants, with nothing broadened;
- the evaluator login without `SET ROLE` is denied;
- disposable rows insert, and the seed digest (never the seed) is stored;
- `UPDATE`, `DELETE`, and `TRUNCATE` are denied;
- the app, auth, client, sync, and workflow logins and capability roles are denied, and cannot `SET ROLE xs_evaluator`;
- the app and workflow migrators are denied;
- no app or workflow dependency on `evaluation` exists.

## Independent review fixes (November 3, 2026)

Independent review of commit `12e38ac` required two fixes. Both were tested with disposable seeds and temporary folders. No real cohort was generated and no real commitment was published.

1. **Seed creation followed an existing symlink.**
   - **Defect:** with `evaluator` as a symlink, `init` wrote the seed at the link target, including inside the checkout; `seal` rejected the link only afterward. A symlinked root also had its target's permissions changed.
   - **Fix:** `init` now checks the root, evaluator directory, and seed path without following links, and refuses a symlink or wrong file type before creating anything or changing a permission. `_mkdir` also refuses such a path before `chmod`.
   - **Regression tests:** root and evaluator symlinks to targets outside the root and inside the Git-ignored `output/` directory, a root below a symlink into the checkout, dangling links, and files in place of directories. They assert no seed at either destination and an unchanged target.
2. **`render-dataset.json` recorded `split: development` for the held-out profile.**
   - **Fix:** the file records the verified source's split, `Source` refuses a source that disagrees with its profile, and sealing fails if structured metadata, rendered metadata, or any label is not held-out.
   - **Preservation:** the development `render-dataset.json` digest still equals its golden (`ac47be5f…`). No golden was regenerated.

Against the `12e38ac` versions of `seal.py` and `render/build.py`, the tests that reproduce the defects fail, including the evaluator-symlink, outside-root symlink, dangling-link, and split cases. Cases the placement guard already refused, such as a root symlink into the checkout, passed before the fix and remain as coverage. All pass with the fixes.

| Re-run check | Result |
| --- | --- |
| 017 `generate` and `verify` (temporary folder) | 200 files match the golden |
| Render `generate` and `verify` (temporary folder) | Tier 1 exact, semantic checks passed; `synthetic/golden` unchanged |
| `backend/.venv/bin/python -m pytest synthetic/tests` | 113 passed |
| `synthetic/.venv/bin/python -m pytest synthetic/tests synthetic/render/tests synthetic/heldout/tests` | 246 passed, 4 container tests deselected (113 + 73 + 60) |
| `synthetic/.venv/bin/python -m pytest synthetic/heldout/tests -m containers` (Docker 24.0.2) | 4 passed |
| `backend/.venv/bin/python -m database.verify_evaluation` (Docker) | 12/12 checks passed |
| `backend/.venv/bin/python -m pytest database/tests` | 11 passed |
| `ruff check` / `ruff format --check` | Clean |
| `openspec validate seal-heldout-fixtures --strict`, `scripts/render_backlog.py --check`, `git diff --check`, link check of changed Markdown | Valid; matches; clean; 0 link issues |
| Private-material scan | No seed or sealed artifact in the repository; no `~/.xsyncrai` directory; no test directory left in `output/` |

## Independent re-review and owner sealing (November 3, 2026)

- **Code reviewed:** [`0e97f9f`](https://github.com/xSyncrAI/planning/commit/0e97f9fe5ffe00b788422381b70ec14b08a6e94f). Both findings above are closed. Independent execution recorded 245 passed, one toolchain-version failure, and four Docker tests not run. The failure was `toolchain.json` recording Python 3.13.17 rather than the golden's 3.13.18, reproduced on the pre-fix code. All 200 development generator hashes matched; renderer outputs matched except that toolchain record. Goldens were not regenerated. Docker/database results above remain implementer-reported evidence, not an independent rerun.
- **Owner execution (reported terminal output):** `init`, `seal --publish`, and `verify` succeeded for `v0.1-heldout-1`. Verification reported that files match the seal and the seal matches the public commitment. The private root was not opened by the reviewer. Encrypted backup remains the owner's responsibility; its creation has not been verified.
- **Public record:** [`v0.1-heldout-1.json`](../synthetic/heldout/commitments/v0.1-heldout-1.json), committed in [`9272bb4`](https://github.com/xSyncrAI/planning/commit/9272bb49883cb73affc0f7214ec5156376834828). GitHub comparison against `0e97f9f` confirms that this commit only adds that 29-line file; code and goldens are unchanged.
- **Commitment:** `4889146088e9cfb894c6dae509cc54008b0afd4e244567987ff1ea3c935870bc`.
- **Public counts:** 18 cases, 15 families, 3 batches, 36 path runs, 6 action steps; initial outcomes are 5 auto-cleared and 13 awaiting review. Python minor 3.13, ReportLab 4.4.10, and generator/renderer/held-out tool 0.1.0 are recorded. The public record contains no seed, seed digest, private path, labels, sealed-ID mapping, or per-file digests.
- **Review boundary:** the public record matches the owner's reported commitment and counts. Private seal integrity is owner-verified; it cannot be independently recomputed from the public record alone. No real labels have been loaded into a database.
- **Delivery state:** Done. Final review passed at `a657a68`; [PR #5](https://github.com/xSyncrAI/planning/pull/5) was merged as [`86d0798`](https://github.com/xSyncrAI/planning/commit/86d0798927cb87afa17acd6078e63ad95340b856) after owner authorization. OpenSpec closeout is recorded below.

## OpenSpec closeout (November 3, 2026)

Run on top of `2a58928`, using the `xsyncrai-archive` wrapper and `openspec-archive-change`. The closeout did not read or change the private root, reseal, change the public commitment, or change goldens or code.

- **Completion (CLI):** `openspec status` reported 4/4 artifacts done, and `openspec list` reported 17/17 tasks.
- **Specification sync:**
  - New maintained [synthetic-heldout-sealing](../openspec/specs/synthetic-heldout-sealing/spec.md) specification (15 requirements).
  - [synthetic-fixture-generation](../openspec/specs/synthetic-fixture-generation/spec.md): `Development-only generation` modified; 24 requirements in total.
  - [synthetic-fixture-rendering](../openspec/specs/synthetic-fixture-rendering/spec.md): `Verified source and preserved 017 output` and `Rendered inventory` modified; 25 requirements in total.
  - After the sync, each of the 18 delta requirements matched its maintained text exactly. All earlier scenarios were kept.
- **Purpose text left unchanged:** the maintained rendering and generation `## Purpose` sections still describe development fixtures, because the sync rules leave an existing Purpose untouched. The requirements above carry the 019 boundary.
- **Archive:** [`2026-11-03-seal-heldout-fixtures`](../openspec/changes/archive/2026-11-03-seal-heldout-fixtures/proposal.md). Relative links in the archived proposal were deepened by one level, and the follow-up note in its tasks was updated to record the closeout. This task record and `synthetic/README.md` now link to the archive path.

| Check | Result |
| --- | --- |
| `openspec validate --all --strict` | 19 passed, 0 failed (all maintained specifications; no active changes remain) |
| `openspec list --json` | No active changes |
| `python3 scripts/render_backlog.py --check` | Backlog Markdown matches JSON |
| Local Markdown link and anchor check (tracked and new files) | 154 files, 496 local links, 0 issues |
| `git diff --check` | Clean |
| Diff against `2a58928` for `synthetic/golden`, `synthetic/heldout/commitments`, and `docs/delivery` | Empty |

Test suites were not rerun, because the closeout changes only specifications, archived artifacts, links, and this record.

## Remaining limits

- **Verification boundary.** Final review independently confirmed all 18 delta requirements match the maintained specifications, unrelated requirement blocks and existing Purpose sections are preserved, the archive has no active predecessor, and closeout changes no code, goldens, public commitment, or backlog. Strict CLI validation and Docker/database execution remain attributed to the previously recorded owner/implementer runs; they were not independently rerun for this documentation-only completion update.
- **Bounded isolation evidence.** It covers today's images, Compose file, grants, and service source. It does not prove isolation of future model prompts (043/049), and it does not cover hosts or deployments other than local Compose.
- **Seed holder can reseal.** Anyone with the seed can reseal under a new commitment; Git history of the commitment dates the evaluated version.
- **Tier-2 bytes are toolchain-bound.** PDF and plan bytes depend on the toolchain, so a reseal on a different fingerprint gives a different commitment. The record shows the fingerprint used.
- **Templates mirror development semantics.** The cohort is a known-scenario acceptance set with new values, not an unseen-scenario test.
- **Pre-existing grant.** The `evaluation.alembic_version` evaluator grant (Findings) is unchanged.
- **Database support is minimal.** Registration and label loading have no CLI; real loading waits for runtime UUIDs (064).
