# Tasks

The user approved the plan on November 3, 2026, with safeguards (design D1–D7). The agent develops and tests only with disposable seeds and temporary roots. The owner runs the real seal.

## 1. Start and reuse injection points

- [x] 1.1 Move xSyncrAI-019 to In Progress in the backlog JSON, regenerated Markdown, task record, and index. Verify with `python3 scripts/render_backlog.py --check`.
- [x] 1.2 Add 017 injection points: `split`, `reserved`, `windows`, `case_pattern` (design D3). Verify that 017 `verify` (200 files) and the 113 tests pass, and that a reserved collision draws the next value.
- [x] 1.3 Add the 018 render profile with development defaults (design D3). Verify that render `verify` passes with unchanged goldens, that the 73 tests pass, and that the public CLIs offer no held-out option.

## 2. Templates, values, and oracle

- [x] 2.1 Parse manifest §9, §7.2, and §7.3 at run time and write scenario-type builders with seeded ranges and windows (design D1). Verify plan conformance (18, 15, 3, 9/9, 5/13, 6 steps) with disposable seeds, and that a count mismatch names the difference.
- [x] 2.2 Build labels with 017's fail-closed builder, and add independent oracle and novelty tests. Verify the relations for every result, metric, and compared value under several disposable seeds, and that a development-signature copy fails.

## 3. Families and overlap

- [x] 3.1 Compute families from business references and check single-split batches (design D4). Verify that the components equal the plan families, that a shared CSV is not an edge, and that a planted shared PO line fails.
- [x] 3.2 Check overlap against the in-memory development registry and render keys, by identity class and pricing event. Verify that a forced collision is redrawn, that an unrecoverable one names only the class, and that permitted shared vocabulary passes.

## 4. Sealing and verification

- [x] 4.1 Implement `init` and the placement and permission guards (design D2). Verify refusal inside the repository, under `output/`, inside a build context or bind source, and with loose permissions, and that `init` refuses to overwrite a seed.
- [x] 4.2 Implement `seal`: 017 and 018 into `evaluator/`, `runtime-inputs/`, the seal record, and the HMAC commitment, with `--publish` writing only the public record. Verify with disposable seeds:
  - 36 path runs;
  - byte-identical reseals;
  - tamper, missing, and extra files named;
  - an edited seal, substituted seed, or edited commitment rejected;
  - the public record holding no seed, digest, path, or file digest.
- [x] 4.3 Add the runtime-input leakage scan and output capture. Verify that the scans pass and that stdout and stderr hold only counts, the commitment, and status.

## 5. Database (disposable)

- [x] 5.1 Add `database/evaluation_store.py` and `database/tests/test_evaluation_store.py` (design D6). Verify in a disposable cluster:
  - exact `SELECT`/`INSERT` privileges and no broadening;
  - insert of disposable rows;
  - denial for every runtime login, the evaluator login without `SET ROLE`, and the app/workflow migrators;
  - no app or workflow dependency on `evaluation`.

## 6. Container and filesystem evidence

- [x] 6.1 Add the static isolation tests (design D7). Verify that a planted absolute bind source or held-out reference fails.
- [x] 6.2 Add the Docker probe under `-m containers`, with a positive control. Verify that it passes with Docker running, and record it as bounded evidence.

## 7. Documentation and integration

- [x] 7.1 Document commands, root layout, the commitment, verification, encrypted-backup responsibility, retirement, bounds, and the 019/020 boundary in `synthetic/README.md`, plus the manifest §1 status. Verify the links and run the documented commands with a disposable seed.
- [x] 7.2 Run the integration checks: 017, 018, and 019 suites, the database test, the container probe, ruff, strict OpenSpec validation, the backlog check, link checks, and `git diff --check`. Record the results in `tasks/xSyncrAI-019.md`.

## 8. Independent review fixes (commit `12e38ac`)

- [x] 8.1 Refuse an existing root, evaluator directory, or seed path that is a symlink or the wrong file type before `init` creates a seed or changes permissions. Verify that refusal leaves no seed at either destination and does not modify the target.
- [x] 8.2 Record the validated source split in `render-dataset.json`, refuse a source that disagrees with its profile, and check split agreement while sealing. Verify that held-out structured metadata, rendered metadata, and labels agree, and that development bytes and goldens are unchanged.

## Workflow follow-up

- **Owner-run sealing completed (November 3, 2026):** the owner reported successful `init`, `seal --publish`, and `verify` for `v0.1-heldout-1`; its public record was committed as `9272bb4`. The reviewer did not read the private root.
- **Independent re-review:** both findings on `12e38ac` closed at `0e97f9f`; public-record review at `9272bb4` passed. See `tasks/xSyncrAI-019.md` for evidence and limits.
- **Closeout (November 3, 2026):** CLI completion checks passed (4/4 artifacts, 17/17 tasks), the delta specs were synced to the maintained specifications, and this change was archived. See `tasks/xSyncrAI-019.md` for results.
- Handoffs: 020 (held-out additions as new versions), 042 and 064 (registration and label loading after processing).
