# xSyncrAI-070 — reviewer handoff for Mike

**PR:** [#8 (draft)](https://github.com/xSyncrAI/planning/pull/8). **Implementation frozen at** `2fd469aa0ca9e06e090d2a16ef9b64418714774c`; later commits only add evidence and records. Owner: Hao Huynh. Your review is the merge gate.

Two things need your decision or review.

## 1. Provisional `extraction-v1` — please confirm or ask for `extraction-v2`

**What changes in the contract** (`agentic-workflow/src/contracts/extraction.py`):

- `ValidatedField.method` and `ExtractionAttempt.provider` each gain the literal `"anthropic"`. No field or shape change.

**What changes in behavior** (`agentic-workflow/src/workflows/extraction.py`, `run()`):

- Attempts are now attributed to the selected provider: `openai`, `anthropic` or `scripted`.
- Previously every non-OpenAI provider was labelled `scripted`. OpenAI and scripted attribution are unchanged.

**Why `extraction-v1` is kept, provisionally:**

- Every consumer is in-process: 047 `MatchingRequest`/`verify`, 048 reconciliation (through 047), and 049, which imports `ProviderRecord` only. They are listed in [design §5](../../../openspec/changes/add-anthropic-extraction-provider/design.md).
- No HTTP release carries `extraction-v1`. This holds for `8.0.0` and for main's new `8.1.0` (checked: its `ValidatedField` is the foundation business schema, without `method`).
- Bumping to `v2` would force edits to the 047/048 embedded contracts and examples, with no consumer that needs it.

**The risk you're accepting:** adding to a closed enum breaks strict clients. Once 038/039/050 carry extraction results across an HTTP release, that release's compatibility rules govern.

**Please answer:** keep `extraction-v1` (recommended), or require `extraction-v2` before merge.

## 2. Expanded 047 replay validation (also applies to your OpenAI results)

`attributed_provider()` in `agentic-workflow/src/workflows/matching_evidence.py` (lines 12–73) runs in 047 `verify`, which 048 reuses.

**For PDF results, it requires:**

- one provider across attempts, with field methods ⊆ that provider (`correction` fields excepted);
- attempt numbers `1..n`;
- zero or one transient outcome, followed by `completed`.

**Real providers additionally need:**

- one provider record per attempt;
- matching requested model, returned model and prompt version between each attempt and its record;
- a single requested model;
- each record status consistent with its attempt outcome, through the explicit `RECORD_STATUS_FOR_OUTCOME` map. A budget-deadline timeout is `cancelled` for Anthropic and `failed` for your unchanged OpenAI adapter.
- For Anthropic only, the completion must be the requested model.

**Other paths:**

- Scripted results must have no records or model metadata.
- CSV and limitation results must have no attempts or records.

**Effect on OpenAI.** Results that 047 accepted before but whose attempts, records or methods disagree are now rejected with `invalid_extraction_attribution`. Legitimate OpenAI results still replay.

- Checked offline with your adapter over the OpenAI SDK mock transport, through 047 and 048: one completion, plus the server, rate-limit, connection, SDK-timeout and budget-deadline (`timeout`/`failed`) retry histories. See [`openai_replay_check.py`](openai_replay_check.py) and its [output](openai_replay_check.json).
- That check is evidence only; **no repo test** covers OpenAI histories under the new check yet. Consider asking for one.

**Not changed:** the OpenAI adapter (0-line diff vs main). Its inherited weaknesses (design §8: negative or boolean usage, and provider text copied into records) need their own change. The new checks don't sanitize OpenAI text.

## Verification at a glance

| Check | Result |
| --- | --- |
| `make check` | 570 passed, format/lint clean, workflow contracts PASS |
| Independent re-review of `2fd469a` | no new findings; 570 tests and the listed checks reproduced by the reviewer (root aggregate contracts not rerun by them) |
| Root `scripts/contracts.py check` | PASS on the final tree |
| Linux, rebuilt image `sha256:2dfe19e8…` (`linux/arm64`) | parser isolation, resource-limit and cleanup probes pass; 047/048/049 Linux probes pass; in-container SDK mock passes; wrapper credential boundary holds. See [Linux evidence](linux/README.md) |
| Merge preview against current main `1cc7c14` | textual conflicts only in `docs/delivery/xSyncrAI-MVP1-Backlog.{json,md}` (story rows). Root contracts PASS and 570 tests pass on the previewed merge. Needs a rebase or merge before landing (not done) |

**Not established:** provider acceptance of the schema or the `Authorization: Bearer` credential form, the accuracy of the input estimate, model quality, and `linux/amd64`. No live run was made or is authorized.
