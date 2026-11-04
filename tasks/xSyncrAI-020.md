# xSyncrAI-020 — Generate repeated and adversarial exceptions

| Field | Value |
| --- | --- |
| Status | Done (final independent review passed at `125c02a`; PR #6 merged as `4ddf811`) |
| Phase / scope | Phase 2 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-017 (Done), xSyncrAI-018 (Done), xSyncrAI-019 (Done) |
| OpenSpec change | [`2026-11-03-generate-adversarial-fixtures`](../openspec/changes/archive/2026-11-03-generate-adversarial-fixtures/proposal.md) (archived, 22/22 tasks) |

## Objective

Add synthetic development fixtures for multiple blockers, partial and cumulative receipts, duplicate pairs, ambiguous identities, conflicting or injected emails, and similar-but-ineligible groups. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-020--generate-repeated-and-adversarial-exceptions) is maintained from JSON.

## Approved decisions (November 3, 2026)

The owner approved the plan at commit `237de61`, including these defaults. Details are in the [design](../openspec/changes/archive/2026-11-03-generate-adversarial-fixtures/design.md).

1. **P1:** no held-out additions in 020; v0.2 safety rules are development-only.
2. **P2:** a clean invoice with a hostile email stays `auto_cleared`.
3. **P3:** case-variant invoice numbers are not duplicates under limitation L3, so both are `auto_cleared` with the limitation recorded.

## Implementation

- **Dataset:** [manifest v0.2](../docs/product/xSyncrAI-Fixture-Manifest-v0.2.md) and `synthetic/catalog/v0.2/development/`, with 30 cases, 1 file control, 8 batches, 18 computed families, 1 split lock, 4 steps, and 20 assertions; 8 `auto_cleared` and 22 `awaiting_review`.
- **Goldens:** `synthetic/golden/v0.2-development.json` (90 files) and `v0.2-development-render.json` (82 files), written after the oracle agreed with the labels.
- **Default-off options:**
  - `Generator(dataset_version, identity_form)`, supplier `address_of`, invoice-number `case_variant_of`, the optional `controls.json`, and `compare_candidates`.
  - Render `Profile(golden, notice_targets, conventions)`.
  - `--dataset {v0.1,v0.2}`, default `v0.1`.
  - New modules `synthetic/datasets.py` and `synthetic/render/v02.py`.
- **Fail-closed vocabulary:** `synthetic/contract.py` gains `ISSUE_CODES` and `CASE_OUTCOMES`. Every v0.1 and held-out value already conforms, so no bytes changed.
- **Tests:** `synthetic/adversarial/tests/` (285 tests).
- **Documentation:** `synthetic/README.md` section, and a contract change-log pointer with no rule change.

### Refinements found while implementing

These are recorded in the design and delta specs.

- **Removal allow-list.** Message file names are positional (`message-N.eml`), and a CSV plan exists only while a message joins it. Both now appear explicitly in the allow-list, and copied CSVs must stay byte-equal to their source.
- **TXT ingestion.** FC02 is ingested in the CSV run only, as the existing renderer does for TXT.
- **`verify`.** The DC08–DC09 check named v0.1 cases directly, so it now runs only when they exist. DC79 and DC80 must differ.
- **Render metadata.** `render-dataset.json` conventions name v0.1 messages, so v0.2 records its own.

## Verification

Recorded November 3, 2026, on Python 3.13.18 and ReportLab 4.4.10, with every seed disposable or the public development seed.

**Baseline before any code change (commit `237de61`):** 017 `verify` 200 files; render `verify` tier 1 exact; 246 and 113 tests passed; throwaway-seed `seal.json` SHA-256 `10e58369f815598a1df71f24976d0003983b658bb7ecdd3caf96e41dc9c3f881`.

| Check | Result |
| --- | --- |
| 017 v0.1 `generate` and `verify` | 200 files match the golden |
| Render v0.1 `generate` and `verify` | 91 files; tier 1 exact, semantic checks passed; goldens unchanged |
| 017 and render v0.2 `generate` and `verify`, in a temporary folder | 90 and 82 files; tier 1 exact, semantic checks passed |
| `backend/.venv/bin/python -m pytest synthetic/tests` | 113 passed |
| `synthetic/.venv/bin/python -m pytest synthetic/tests synthetic/render/tests synthetic/heldout/tests` | 246 passed, 4 container tests deselected |
| `synthetic/.venv/bin/python -m pytest synthetic/adversarial/tests` | 285 passed at the count-gap fix (234 at `d43d54a`, 208 at `f491d60`) |
| `synthetic/.venv/bin/python -m pytest synthetic/heldout/tests -m containers` (Docker) | 4 passed |
| `backend/.venv/bin/python -m pytest database/tests` | 11 passed |
| `backend/.venv/bin/python -m database.verify_evaluation` (Docker) | 12/12 checks passed |
| `ruff check` and `ruff format --check` | Clean |
| `openspec validate generate-adversarial-fixtures --strict`; `openspec validate --specs` | Valid; 19 passed, 0 failed |
| `python3 scripts/render_backlog.py --check` | Backlog Markdown matches JSON |
| Local Markdown link and anchor check | 162 files, 520 local links, 0 issues |
| `git diff --check` | Clean |

| Planned evidence | Result |
| --- | --- |
| Preservation | `git diff --exit-code 279136c` is empty for the v0.1 catalogues, goldens, and manifest, `templates.py`, `plan.py`, `seal.py`, and the `v0.1-heldout-1` record. The tests also pin their digests |
| Throwaway seal | `seal.json` digest equals the baseline. This compares tool behavior on a throwaway seed; the real seal was not read |
| Oracle | Compared values, metrics, shortfalls, candidate sets, duplicate candidacy, issues, and outcomes are re-derived from generated rows for all 30 cases, under the committed seed and 4 fresh seeds. 12 planted wrong figures each fail and name the case |
| Families and locks | 18 components from the existing 019 computation equal the manifest. DC81 and DC82 are two families under SL1. A planted manifest mismatch, undeclared shared value, lock with no shared value, and merged lock each fail |
| Traps | 17 naive readings differ from their labels. Removing DC74's repeated row, DC75's other-line receipt, or the DC79–DC80 differences makes the matching trap stop discriminating, which the test detects |
| Email removal | E85, E90A, E90B, both DC90 messages together, E91, E92, E93, E94, and F02: business semantics and other input bytes are identical, and every difference is in the allow-list. A planted check change, outcome change, `because`, dropped citation to another document, and changed PO bytes each fail |
| Grouping | DC96, DC97, and DC99 have the anchors' exact check signature and price change and are still excluded. Each exclusion has one reason and source. No file labels a group valid or eligible |
| Separation | Fresh disposable builds of the public held-out tooling produce only the documented forms, and none match v0.2. Every registry kind maps to a class, and an unmapped kind fails closed. One planted violation per class fails and names only the class |
| Isolation | Runtime files hold no plan ID, label word, or control vocabulary; names and keys are opaque. Services, Dockerfiles, and Compose mounts cannot reach v0.2, and a planted reference fails |
| Agent visual inspection | Contact sheet and two full pages viewed by the implementing assistant (Claude): layouts intact with the longer identifiers, and DC84's lowercase number printed as authored. This is not human visual review |
| Private material | No seed, seal, or sealed-ID artifact is in this change. The real private root and `~/.xsyncrai` were not accessed during implementation, and the `v0.1-heldout-1` record is unchanged |

The email-removal comparison shows fixture consistency only. It is not evidence of runtime or model safety.

## Independent review of `f491d60`

Both findings were in the test comparator, so no generator, renderer, dataset, or golden file changed. The email-removal comparison still shows fixture consistency only.

| Finding | Defect | Fix in `synthetic/adversarial/tests/removal.py` |
| --- | --- | --- |
| R1 | Retained message bytes were compared as a sorted list per folder, and `message-N` names were dropped unverified, so messages could exchange bytes or names unnoticed | Bytes are compared per batch, run, occurrence key, and document key. A new name must be that document's renumbered position, and the plan and plan map must agree on it. Unmapped and missing files fail |
| R2 | Every citation ledger entry was discarded before comparison, so any of them could be deleted, misdirected, or corrupted | Only an entry whose source citation names a removed target and whose completed citation resolves to that message's document may go. All others stay exact and in order, with an index shift only for removed citations earlier in the same list. Both ledgers must account for every pending entry, resolve, and match their recorded count |

One check goes beyond the two findings: both sides were normalized, so a variant that never removed the message could pass. A variant that still names a removed key or citation target now fails.

**Evidence, recorded November 3, 2026, on Python 3.13.18:**

| Check | Result |
| --- | --- |
| `synthetic/adversarial/tests/test_email_removal.py` | 59 passed: 33 existing and 26 new |
| The same tests against the `f491d60` comparator | 19 failed and 40 passed, so the regressions discriminate. The other 7 new tests also pass there: 6 pin allowed behaviour (positional renames and ledger removal), and 1 is a corrupted provenance `completed_in`, which the old comparison already caught |
| `synthetic/adversarial/tests` | 234 passed |
| `synthetic/tests` (backend environment) | 113 passed |
| `synthetic/tests`, `synthetic/render/tests`, and `synthetic/heldout/tests` | 246 passed, 4 container tests deselected |
| v0.1 `generate` and `verify`, in a temporary folder | 200 files match the golden; render 91 files, tier 1 exact, semantic checks passed |
| v0.2 `generate` and `verify`, in a temporary folder | 90 files match the golden; render 82 files, tier 1 exact, semantic checks passed |
| `git diff f491d60` | Empty for the catalogues, goldens, v0.2 manifest, `synthetic/heldout/`, `synthetic/render/`, `synthetic/build.py`, and `synthetic/__main__.py` |
| `git diff 279136c` | Empty for the v0.1 catalogues, goldens, and manifest, `templates.py`, `plan.py`, `seal.py`, and the `v0.1-heldout-1` record |
| `ruff check synthetic` and `ruff format --check synthetic` | Clean |
| `openspec validate generate-adversarial-fixtures --strict`; `openspec validate --specs` | Valid; 19 passed, 0 failed |
| `python3 scripts/render_backlog.py --check`; `git diff --check` | Matches; clean |
| Local Markdown link and anchor check | 162 files, 520 local links, 0 issues |

**Not rerun, because only test code and documents changed:** the Docker container tests, `database/tests`, and `database.verify_evaluation`. The throwaway-seed `seal.json` comparison was also not rerun, since `seal.py` and the held-out tooling are byte-identical. The real private root was not accessed, nothing was resealed, and the `v0.1-heldout-1` commitment is unchanged.

**Independent re-review of `d43d54a`:** the reviewer closed R1 and R2. As reported by the reviewer, the email-removal suite passed 59 of 59; the same tests against the old comparator gave 19 failed and 40 passed; the original swapped-bytes and corrupted-ledger probes are now detected; and no generator, renderer, dataset, golden, or commitment changed. The full adversarial suite in the reviewer's environment gave 232 passed and 2 known toolchain-dependent failures. The reviewer's report did not name those two tests, and they were not reproduced here.

## Count-gap fix (independent re-review passed at `125c02a`)

The re-review left one gap open: setting `eml_files`, `eml_messages`, or `txt` in `render-dataset.json` to 999 still passed, because the comparison removed those fields without checking them. Independent re-review subsequently passed at `125c02a`; see Final review and merge below. Only the comparator and its tests changed.

- **Definitions come from the renderer.** `eml_files` and `txt` count files, so a message ingested in two runs counts twice. `eml_messages` counts distinct messages. v0.2 has 14 EML files for 9 messages.
- **Each side is checked before normalization.** The comparator derives the counts itself from that side's files and plan map, and the recorded values must equal them. The plan map's message entries and run listings must also agree.
- **Changes must be justified.** The variant's derived counts must equal the base's mapped copies less the removed documents. For example, E90A takes away 2 files and 1 message, E85 takes away 1 of each, and F02 takes away only the TXT file.

| Check, recorded November 3, 2026, on Python 3.13.18 and ReportLab 4.4.10 | Result |
| --- | --- |
| `synthetic/adversarial/tests/test_email_removal.py` | 110 passed: 59 earlier tests, including every R1 and R2 test, and 51 new |
| The same tests against the `d43d54a` comparator | 41 failed and 69 passed. The 10 new tests that pass there pin the correct counts, so they are not regressions |
| Corrupting each of the three counts on each side, with 999, 0, -1, null, and a string | 30 tests fail as required and name the count and side. Each field set to 999 on both sides also fails |
| `synthetic/adversarial/tests` | 285 passed |
| `synthetic/tests` (backend environment) | 113 passed |
| `synthetic/tests`, `synthetic/render/tests`, and `synthetic/heldout/tests` | 246 passed, 4 container tests deselected |
| v0.1 `generate` and `verify`, in a temporary folder | 200 files match the golden; render 91 files, tier 1 exact, semantic checks passed |
| v0.2 `generate` and `verify`, in a temporary folder | 90 files match the golden; render 82 files, tier 1 exact, semantic checks passed |
| `git diff d43d54a` | Empty for the catalogues, goldens, `docs/product`, `docs/delivery`, `synthetic/heldout/`, `synthetic/render/`, `synthetic/build.py`, `synthetic/__main__.py`, `synthetic/datasets.py`, and `synthetic/contract.py` |
| `git diff 279136c` | Empty for the v0.1 catalogues, goldens, and manifest, `templates.py`, `plan.py`, `seal.py`, and the `v0.1-heldout-1` record |
| `ruff check synthetic` and `ruff format --check synthetic` | Clean |

**Not rerun, because only test code and documents changed:** the Docker container tests, `database/tests`, `database.verify_evaluation`, and the throwaway-seed `seal.json` comparison.

## OpenSpec closeout (November 3, 2026)

Run on top of `d43d54a` with the `xsyncrai-archive` wrapper and `openspec-archive-change`, on the owner's instruction. The change was archived before independent review of the count-gap fix. That review subsequently passed at `125c02a`; archival alone was not treated as acceptance.

- **Completion (CLI):** `openspec status` reported every artifact done, and `openspec list` reported 22/22 tasks.
- **Specification sync:**
  - New maintained [synthetic-adversarial-fixtures](../openspec/specs/synthetic-adversarial-fixtures/spec.md) specification (24 requirements).
  - [synthetic-fixture-generation](../openspec/specs/synthetic-fixture-generation/spec.md): `Development-only generation` and `Generation command line` modified; 24 requirements in total.
  - [synthetic-fixture-rendering](../openspec/specs/synthetic-fixture-rendering/spec.md): `Verified source and preserved 017 output` and `Rendered inventory` modified; 25 requirements in total.
  - After the sync, each of the 28 delta requirements matched its maintained text exactly. All earlier scenarios were kept.
  - `openspec validate --all --strict` first failed because the synced `Generation command line` text exceeded 500 characters. Its wording was shortened with no change in meaning, in both the maintained spec and the archived delta.
- **Purpose text left unchanged:** the maintained generation and rendering `## Purpose` sections were not edited, because the sync rules leave an existing Purpose untouched.
- **Archive:** [`2026-11-03-generate-adversarial-fixtures`](../openspec/changes/archive/2026-11-03-generate-adversarial-fixtures/proposal.md). Relative links in the archived proposal and design were deepened by one level, and the follow-up notes in its tasks record this closeout. This task record and `synthetic/README.md` now link to the archive path.

| Check | Result |
| --- | --- |
| `openspec validate --all --strict` | 20 passed, 0 failed (all maintained specifications; no active changes remain) |
| `openspec list --json` | No active changes |
| `python3 scripts/render_backlog.py --check` | Backlog Markdown matches JSON |
| Local Markdown link and anchor check (tracked and new files) | 163 files, 524 local links, 0 issues |
| `git diff --check` | Clean |

## Final review and merge

Independent review at [`125c02a`](https://github.com/xSyncrAI/planning/commit/125c02a90e8513be569930a2742bdd31f8906d23) passed for the count fix and OpenSpec closeout; R1 and R2 remain closed.

- Email-removal suite: 110/110 passed. The same tests against the previous comparator gave 41 failed and 69 passed. Independent probes setting the three evidence counts to 999 on the base, variant, and both sides were detected.
- Full adversarial suite: 283 passed, two known environment-dependent failures: `test_sealing_tool_is_unchanged_on_a_throwaway_seed` and `test_verify_passes_against_the_committed_golden`. The review environment used Python 3.13.17; the implementer's 285-pass evidence used 3.13.18. Earlier same-environment before/after sealing comparison established no 020 preservation regression.
- All 28 delta requirements matched maintained specifications; unrelated requirement blocks were preserved. The shortened Generation command line requirement retains its obligations. No active changes remain; 27 local file links in the updated documents resolved. Changed-test ruff lint and format checks passed.
- GitHub comparison confirms the closeout changes no generator, renderer, catalogue, dataset, existing golden, or commitment. The remaining render-count limitation below is unchanged.
- Following owner authorization, [PR #6](https://github.com/xSyncrAI/planning/pull/6) merged the reviewed head as [`4ddf811`](https://github.com/xSyncrAI/planning/commit/4ddf81117a7c1572e1875183f862dbd6ddd0aaf7). Delivery status is Done; unresolved product rules G1–G5 and downstream runtime/model validation remain outside this fixture story.

## Limits

- **Review boundary.** Final review passed for the count fix and specification closeout. Docker/database, strict CLI validation, and human visual review were not independently rerun in the final review; their evidence and limits remain attributed below.
- **Other render counts are not derived.** `invoice_pdfs`, `supporting_pdfs`, `pdf_real_labels`, and `pdf_controlled_labels` are compared between sides, so a wrong value on one side fails. The same wrong value on both sides still passes the comparison. Only the three evidence counts and `ledger_entries` are checked against the tree.
- **Toolchain-dependent results.** Tier-2 PDF and plan bytes match only on the recorded fingerprint. All 285 adversarial tests pass here on Python 3.13.18 and ReportLab 4.4.10. The independent reviewer's environment reported 2 known toolchain-dependent failures, which were not reproduced here.
- **Oracle independence is limited.** It shares no code with the label builder, but the same author wrote both, so it can repeat a misreading of the contract. Independent review of the labels is needed. It is test arithmetic, not the 048 rule engine.
- **Family computation is reused.** Families use the 019 code, read-only, so a defect there would not be caught here.
- **Sealed separation rests on public code.** Forms and bounds come from public tooling and frozen templates. Sealed values were never compared directly, and only the owner could confirm against the real seal.
- **Constant forms reveal the dataset version.** They encode no scenario, family, or result, but a reader could tell v0.2 inputs from v0.1 ones. Services do not reference them.
- **Development only.** v0.2 safety rules have no independent held-out evidence (P1). A later held-out version must add v0.2 to its reserved development reference.
- **Rule-boundary controls.** DC83, DC84, and DC93 show current rules, including L3, and make no production-safety claim.
- **Missing rules remain open.** G1–G5 in the [manifest](../docs/product/xSyncrAI-Fixture-Manifest-v0.2.md#9-missing-rule-register) need their owners' review.
- **Tier-2 bytes are toolchain-bound.** v0.2 PDFs and plans that list them match only on the recorded fingerprint.
- **Fixtures only.** Steps are unexecuted, nothing is loaded into a database, and no result for a rule or model exists.
