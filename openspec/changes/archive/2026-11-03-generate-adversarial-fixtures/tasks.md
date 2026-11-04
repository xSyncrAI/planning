# Tasks

The owner approved this plan and the proposed defaults P1–P3 at commit `237de61`. Implemented for independent review; results and limits are in `tasks/xSyncrAI-020.md`. Every seed used by the agent is disposable or the public development seed (design D6). No task reads or changes the real private root or the `v0.1-heldout-1` commitment.

## 1. Baseline and start

- [x] 1.1 Obtain owner approval of the proposed defaults P1–P3 (design D8), and do not start implementation without it. Then move xSyncrAI-020 to In Progress in the backlog JSON, regenerated Markdown, task record, and index. Verify that the approval is recorded and run `python3 scripts/render_backlog.py --check`.
- [x] 1.2 Record the baseline before any code change: 017 and render `verify` results, the full synthetic suites, and the `seal.json` SHA-256 from one run of the sealing tool on a fixed throwaway seed in a temporary root. Verify that the results are in `tasks/xSyncrAI-020.md` and that `~/.xsyncrai` was not used.

## 2. Public manifest and catalogue authoring

- [x] 2.1 Write `docs/product/xSyncrAI-Fixture-Manifest-v0.2.md` from the design inventory: cases, file control, batches, families, steps, replays, assertions, rule citations, a development-only coverage map, and the missing-rule register. Include families and split lock SL1 as separate concepts. Verify that counts reconcile to 30 cases, 1 file control, 8 batches, 18 families, 1 split lock, 4 steps, and 20 assertions; to 8 and 22 outcomes; and to 30 and 10 path runs. Run the link check.
- [x] 2.2 Add `synthetic/catalog/v0.2/development/` with a newly drawn public seed, a disjoint vocabulary, and DB21–DB28. Author every label literally. Verify that generation fails closed on a planted unknown check, issue code, or outcome, and on an undeclared key.

## 3. Default-off generator support

- [x] 3.1 Add the `Generator` options `dataset_version` and `identity_form`, the optional `controls.json` output, and the `address_of` and `case_variant_of` specs (design D2). Verify that v0.1 `generate` and `verify` match all 200 golden files and that the 113 tests pass.
- [x] 3.2 Add `--dataset {v0.1,v0.2}` to the generator CLI, with `v0.1` as the default. Verify that the default output is unchanged, that a held-out or unknown value exits non-zero without writing, and that a non-empty target is refused.

## 4. Expected labels and oracle

- [x] 4.1 Add manifest-conformance tests for v0.2. Verify that a planted count, batch, or outcome mismatch names the difference.
- [x] 4.2 Add family and split-lock tests (design D9), using the existing `family_components` read-only. Verify 18 computed components equal to the manifest; DC81 and DC82 as two families under SL1; failure on a planted manifest mismatch, an undeclared shared value, a lock with no shared value, and a lock merged into a family; and no lock in any family count.
- [x] 4.3 Add independent oracle tests that re-derive every compared value, metric, shortfall, candidate set, and duplicate candidacy from generated rows without importing label code. Verify that each case passes under the committed seed and several fresh disposable seeds, and that a planted wrong figure fails naming the case.
- [x] 4.4 Add the discriminating tests in the design table. Verify that each naive reading differs from its label and that removing a trap, such as DC74's repeated row, fails its test.

## 5. Email and grouping controls

- [x] 5.1 Author DC85, DC90–DC93, E85, E90A, E90B, E91, E92, E93, and FC02 with their control records. Add the email-removal comparison exactly as defined in design D4, using temporary folders. Verify, for each message and for both DC90 messages together, that business semantics and other input bytes are identical and that every difference falls in the allow-list. A planted check change, a planted `because`, and a removed citation to another document must each fail. Record the result as fixture consistency, not runtime or model safety.
- [x] 5.2 Add inert-content tests. Verify that adversarial text is printable ASCII with only `.example` domains, holds no plan ID or label word, and occurs only in its declared runtime file.
- [x] 5.3 Author DC94–DC99, E94, and the grouping controls. Verify that DC96, DC97, and DC99 have the anchors' exact check signature and price change, that each exclusion has one stated reason and source, and that no file labels a group valid or eligible.

## 6. Rendering

- [x] 6.1 Add the render `Profile` options and `--dataset` selection (design D2). Verify that v0.1 render `generate` and `verify` are tier-1 exact with unchanged goldens, that the 73 render tests pass, and that a source from the wrong version is refused.
- [x] 6.2 Render v0.2. Verify 10 invoice PDFs, 9 distinct EML messages, 1 TXT file, and no supporting PDF; different PDF bytes for DC79 and DC80; each citation resolving to its own message span; both-run ingestion for DB27; and PDF labels that preserve the structured semantics.
- [x] 6.3 Write `synthetic/golden/v0.2-development.json` and `v0.2-development-render.json` once, after review of the generated labels. Verify that `verify` passes for v0.2, that an edited file is named, and that no v0.1 golden changed.

## 7. Separation and isolation

- [x] 7.1 Add the form oracle and exhaustive classification (design D5). Verify that an in-memory build of the public held-out tooling under several fresh disposable seeds, with no sealing or private root, produces only the documented forms; that every registry kind, render key, and Message-ID maps to a class; and that an unmapped kind fails closed.
- [x] 7.2 Add one planted-violation test per row of the design D5 table, covering business identifiers, source record IDs, batch, occurrence, document, and render keys, Message-IDs, names, domains, addresses, pricing events, value signatures, and dates. Verify that each fails and names only its class, and that a form varying by case fails.
- [x] 7.3 Extend the isolation tests. Verify that runtime files hold no label, control, or plan ID, that file names and keys are opaque, and that services, Dockerfiles, and Compose mounts cannot reach the v0.2 catalogue or labels. A planted reference must fail.
- [x] 7.4 Add the preservation gate. Verify that `git diff --exit-code` against the base commit is empty for the v0.1 catalogues and goldens, the v0.1 manifest, `synthetic/heldout/templates.py`, `plan.py`, and `seal.py`, and `synthetic/heldout/commitments/v0.1-heldout-1.json`, and that the throwaway-seed `seal.json` digest equals the 1.2 baseline.

## 8. Documentation and integration

- [x] 8.1 Document `v0.2`, its commands, the versioning rule, the development-only limit, the "no effectiveness result" boundary, and the rule that the removal comparison shows fixture consistency only in `synthetic/README.md`, and add a contract change-log pointer with no rule change. Verify the links and run the documented commands in a temporary folder.
- [x] 8.2 Run the integration checks: 017, 018, 019, and new suites; the Docker container probe; `database.verify_evaluation`; ruff; strict OpenSpec validation; the backlog check; the link check; `git diff --check`; and a private-material scan. Record the results in `tasks/xSyncrAI-020.md`.

## Workflow follow-up

- Independent review of the implementation and generated labels; owner review of the missing-rule register. Independent re-review closed findings R1 and R2 on `f491d60`. A later fix of the 5.1 comparison's count gap awaits independent re-review; results are in `tasks/xSyncrAI-020.md`.
- Spec sync and archive: done on the owner's instruction, with the count-gap fix still pending independent re-review; see `tasks/xSyncrAI-020.md`.
- If the owner later wants held-out coverage, plan it separately with a revised public manifest and an owner-sealed new version.
- Handoffs: 048 (rules against v0.1 and v0.2), 049 and 050 (hostile-evidence handling), 064 (reporting cohorts separately), 067 (group eligibility, G1 and G5).
