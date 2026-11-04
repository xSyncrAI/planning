# xSyncrAI-020 — Generate repeated and adversarial exceptions

| Field | Value |
| --- | --- |
| Status | In Review (implemented November 3, 2026 for independent review; not reviewed, archived, or merged) |
| Phase / scope | Phase 2 / MVP 1 core |
| Type / priority | Task / P0 |
| Owner / estimate | Unassigned / Unestimated |
| Dependencies | xSyncrAI-017 (Done), xSyncrAI-018 (Done), xSyncrAI-019 (Done) |
| OpenSpec change | [`generate-adversarial-fixtures`](../openspec/changes/generate-adversarial-fixtures/proposal.md) (active, 22/22 tasks) |

## Objective

Add synthetic development fixtures for multiple blockers, partial and cumulative receipts, duplicate pairs, ambiguous identities, conflicting or injected emails, and similar-but-ineligible groups. [Backlog acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-020--generate-repeated-and-adversarial-exceptions) is maintained from JSON.

## Approved decisions (November 3, 2026)

The owner approved the plan at commit `237de61`, including these defaults. Details are in the [design](../openspec/changes/generate-adversarial-fixtures/design.md).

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
- **Tests:** `synthetic/adversarial/tests/` (208 tests).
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
| `synthetic/.venv/bin/python -m pytest synthetic/adversarial/tests` | 208 passed |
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

## Limits

- **Review pending.** No independent or human review of this implementation has happened. 020 is not Done.
- **Oracle independence is limited.** It shares no code with the label builder, but the same author wrote both, so it can repeat a misreading of the contract. Independent review of the labels is needed. It is test arithmetic, not the 048 rule engine.
- **Family computation is reused.** Families use the 019 code, read-only, so a defect there would not be caught here.
- **Sealed separation rests on public code.** Forms and bounds come from public tooling and frozen templates. Sealed values were never compared directly, and only the owner could confirm against the real seal.
- **Constant forms reveal the dataset version.** They encode no scenario, family, or result, but a reader could tell v0.2 inputs from v0.1 ones. Services do not reference them.
- **Development only.** v0.2 safety rules have no independent held-out evidence (P1). A later held-out version must add v0.2 to its reserved development reference.
- **Rule-boundary controls.** DC83, DC84, and DC93 show current rules, including L3, and make no production-safety claim.
- **Missing rules remain open.** G1–G5 in the [manifest](../docs/product/xSyncrAI-Fixture-Manifest-v0.2.md#9-missing-rule-register) need their owners' review.
- **Tier-2 bytes are toolchain-bound.** v0.2 PDFs and plans that list them match only on the recorded fingerprint.
- **Fixtures only.** Steps are unexecuted, nothing is loaded into a database, and no result for a rule or model exists.
