# xSyncrAI-070 — Add an optional Anthropic extraction provider

| Field | Value |
| --- | --- |
| Status | Done |
| Owner | Hao Huynh |
| Reviewer | Mike (required before merge, including the provisional `extraction-v1` decision) |
| Dependencies | xSyncrAI-046 (Done), xSyncrAI-047 (In Review), xSyncrAI-048 (Done), xSyncrAI-049 (Done) |
| OpenSpec change | [add-anthropic-extraction-provider](../openspec/changes/add-anthropic-extraction-provider/proposal.md) |
| Pull request | [#8 (draft)](https://github.com/xSyncrAI/planning/pull/8) |

## Objective and confirmed decisions

Deliver the [070 acceptance](../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-070--add-an-optional-anthropic-extraction-provider): Anthropic as an optional, explicitly selected provider inside 046's existing extraction pipeline. The [proposal](../openspec/changes/add-anthropic-extraction-provider/proposal.md), [design](../openspec/changes/add-anthropic-extraction-provider/design.md), [spec delta](../openspec/changes/add-anthropic-extraction-provider/specs/bounded-business-analysis/spec.md) and [checklist](../openspec/changes/add-anthropic-extraction-provider/tasks.md) own the detail.

Decisions by Hao Huynh, 2026-11-19:

- Create this story with Hao as owner and Mike as reviewer. Update the architecture to explicitly selected providers, with OpenAI as the default.
- Fresh branch from latest main. The earlier Anthropic branch `plan/xsyncrai-046-source-aware-extraction` stays **reference-only**, and its standalone 25-case pass stays **paused and unauthorized**.
- Pin `anthropic==2.10.0`, subject to reproducing the dependency resolution on this base (done; see Verification).
- Reuse main's prompt content and citation validation. Record the provider schema transformation and model settings (`claude-opus-5-5`, effort `low`, adaptive thinking, no fallback).
- Keep `extraction-v1` **provisionally**. Every consumer is documented in the design; Mike confirms before merge.
- Treat the byte-based input check as an **unverified estimate**. Calibration is prepared but not run, and no `count_tokens` call is made.

Not authorized: provider calls, live evaluation, merge or archive. Anthropic for 049 explanations is out of scope. Any later live run needs a new decision with explicit request limits, retry limits, pricing assumptions and a spend estimate; the earlier USD 26 authorization does not apply.

## Verification — November 19, 2026 (offline; no provider call, no credential)

Base `origin/main` `8599689`; branch `plan/xsyncrai-070-anthropic-extraction`.

- **Dependency.** `poetry add --lock anthropic==2.10.0` on this base adds exactly `anthropic 2.10.0` and `docstring-parser 0.18.0`; no existing locked package changed or was removed. `poetry check --lock` exit 0 (only pre-existing pyproject deprecation warnings). Installed into the worktree's own `.venv`: anthropic 2.10.0, openai 2.54.0, httpx2 2.16.0, httpx 0.28.1.
- **Baseline before changes.** `make check` passed: 373 tests.
- **After changes.** `make check` passed: format and lint clean, **419 tests** (main's 373 unchanged plus 46 new in `tests/extraction/test_anthropic_provider.py`), and `PASS workflow contracts`.
- **Root contract check.** `scripts/contracts.py check` → `PASS aggregate contracts`. This used the 046 worktree's backend environment through a temporary symlink, valid because backend dependencies are identical between the two bases; the symlink was removed afterwards.
- **New tests T1–T8** (real SDK over an `httpx2` mock transport):
  - **T1** exact wire request, with credential isolation under ambient `ANTHROPIC_BASE_URL` / `AUTH_TOKEN` / `PROFILE`, and `ANTHROPIC_CUSTOM_HEADERS` refused;
  - **T2** schema separation, with both schema hashes pinned;
  - **T3** local 100-field cap;
  - **T4** parity with the scripted span path on all three examples, plus nine permanent output failures and prompt injection;
  - **T5** status, connection and timeout mapping and `retry-after`;
  - **T6** configuration and the estimate (5,419 / 7,715), limitation with zero requests, and fail-closed usage;
  - **T7** attribution;
  - **T8** 047 matching and 048 reconciliation replay, with mixed and tampered results rejected.

  Also covered: the wrapper forwards only the selected key by name, and the evaluator uses the dated Anthropic reservation basis.
- **Mutation check.** Ten safeguards were each removed in turn (attribution, `maxItems` removal, 047 allowlist, custom-headers refusal, explicit base URL, usage check, thinking-block filter, billing mapping, timeout classification, preflight). Each made at least one test fail.
- **Planning and backlog.** `openspec validate add-anthropic-extraction-provider --strict` valid; `render_backlog.py --check` matches.

## Review round 1 — November 19, 2026 (offline, from `9baa1ed`)

The independent review of PR #8 raised four findings. Each was reproduced offline against `9baa1ed` before it was fixed; details are in [design §8](../openspec/changes/add-anthropic-extraction-provider/design.md).

1. **Usage validation.**
   - *Reproduced:* boolean and string usage made `ProviderRecord` construction replace the original failure and lose the record; negative usage completed with negative accounting; missing usage raised a raw `TypeError`.
   - *Fixed:* only nonnegative integers are accepted. Anything else fails permanently after one request, with a sanitized `invalid_usage` record holding unknown usage. Record construction falls back to `record_unavailable` and cannot mask the failure.
2. **Attribution consistency.**
   - *Reproduced:* 047 and 048 replay accepted 20 tampered variants (attempt provider, models, prompt or outcome; records removed or altered; attempts removed), with and without a correction.
   - *Fixed:* `attributed_provider()` checks field methods, attempts and provider records together. Corrections and the one-transient-then-completed history still replay. A scripted result with real records, and a CSV result with attempts, are rejected.
3. **Budget exhaustion.**
   - *Reproduced:* a later admission failure raised out of the evaluator and discarded completed results.
   - *Fixed:* completed results and accounting are kept, and the remaining documents are `not_run_budget` with no dispatch. A first-admission failure still refuses the run.
4. **Diagnostics.**
   - *Reproduced:* a canary stop reason reached provider records; a canary returned model reached records, attempts and the result.
   - *Fixed:* stop reasons map to closed codes (`unsupported_stop_reason` for unknown or non-string values); an unexpected returned model is refused and not recorded; record statuses are closed. Canary tests (10 scenarios) cover results, failure codes, attempts, records and evaluator reports.

**Tests added:** 80 total.

| File | Tests | Covers |
| --- | --- | --- |
| `tests/extraction/test_anthropic_provider.py` | 32 | findings 1, 3 and 4 |
| `tests/matching/test_extraction_attribution.py` | 25 | 047 attribution |
| `tests/reconciliation/test_extraction_attribution.py` | 23 | 048 attribution |

Against the `9baa1ed` code, 23 of the 32 adapter and evaluator tests, 22 of the 25 047 tests and 20 of the 23 048 tests fail. The tests that pass there are the legitimate-path controls and the canary paths that never leaked.

**Checks.**

- `make check`: format and lint clean, **499 passed**, `PASS workflow contracts`.
- Focused suites (adapter, 047/048 attribution, evaluator, OpenAI provider): 149 passed.
- Root `scripts/contracts.py check`: `PASS aggregate contracts` (temporary backend `.venv` symlink, removed afterwards).
- `openspec validate --strict`: valid, tasks 14/14.
- `render_backlog.py --check`: matches.

**Inherited OpenAI follow-ups (reproduced here; adapter not modified).** In `src/workflows/extraction_provider.py`:

- negative usage is accepted and recorded;
- boolean usage makes record construction replace the original failure and lose the record;
- the returned model text reaches records, attempts and the result;
- the response `status` text reaches records.

These need a separate change. The new replay consistency checks apply to OpenAI results but do not sanitize them.

## Re-review round 2 — November 19, 2026 (offline, exact head `461ffbb`)

Three remaining cases were reproduced on `461ffbb` before fixing; details are in [design §9](../openspec/changes/add-anthropic-extraction-provider/design.md).

1. **Persistent record failure.**
   - *Reproduced:* with both record tiers failing, a 529 became a permanent `invalid_response` after **1** call, and a 400's cause became the record error.
   - *Fixed:* recording never raises. Tiers are full record → degraded record → `records.unrecorded` count. A 529 is retried twice (`provider_unavailable`); a 400 keeps `permanent_provider_error`. Unrecorded attempts count as unknown usage and keep their reservation (evaluator `unrecorded_attempts`).
2. **Successful-response fallback.**
   - *Reproduced:* a degraded `record_unavailable` record on success gave a completed result with evaluator `quality_pass=True`, which 047 replay rejected.
   - *Fixed:*
     - the degraded tier keeps all replay metadata with unknown usage, so the result replays in 047/048 and evaluates consistently;
     - with no storable record, or an earlier unrecorded attempt, extraction fails explicitly (`provider_record_unavailable`);
     - the evaluator reports results that replay would reject as `unreplayable`, which never pass.
3. **Transient consistency.**
   - *Reproduced:* server→connection on the attempt, the same change on the record, and server→timeout were all accepted.
   - *Fixed:* an explicit outcome→record-status mapping. A budget-deadline timeout is recorded as `cancelled` (Anthropic), or as `failed` by the unchanged OpenAI adapter.

**Tests added:** 71 total.

| File | Tests | Covers |
| --- | --- | --- |
| `tests/extraction/test_anthropic_provider.py` | 7 | cases 1 and 2, including the full extraction → evaluation → 047/048 path |
| `tests/matching/test_extraction_attribution.py` | 32 | case 3 in 047 |
| `tests/reconciliation/test_extraction_attribution.py` | 32 | case 3 in 048 |

The 047 and 048 tests each cover 5 legitimate histories and 11 contradictions, every one with and without a correction.

Against the `461ffbb` sources, all 7 case 1–2 tests and all 44 contradiction tests fail. 2 of the 20 legitimate-history tests also fail there: the 047 budget-timeout assertions, because the old adapter recorded `failed`.

**Earlier evidence preserved.** All 32 round-1 adapter and evaluator tests and all 48 round-1 047/048 tests still pass. Since `461ffbb`, only two lines were removed from them: the record-construction test's final assertion (it now asserts the explicit unrecorded count, because both tiers fail under its predicate) and a docstring line. The OpenAI adapter is unchanged (0-line diff vs `main`).

**Checks.**

- `make check`: format and lint clean, **570 passed**, `PASS workflow contracts`.
- Focused suites: 220 passed.
- Root contract check: `PASS aggregate contracts`.
- `openspec validate --strict`: valid, tasks 18/18.
- `render_backlog.py --check`: matches.

## Independent re-review of `2fd469a` — November 19, 2026

Outcome as reported by Hao Huynh for the independent reviewer of exact head `2fd469aa0ca9e06e090d2a16ef9b64418714774c`:

- **No new findings** in the three round-2 fixes.
- `make check` (**570 tests**) and the listed checks were **independently reproduced** by that reviewer.
- The root aggregate contract check (`scripts/contracts.py check`) was **not rerun by that reviewer**. It was rerun on the final tree below.

Implementation stays frozen at `2fd469a`; later commits add only evidence and records.

## Linux verification — November 19, 2026 (credential-free, offline)

Evidence: [`tasks/evidence/xSyncrAI-070/linux/`](evidence/xSyncrAI-070/linux/README.md).

- **Setup.** Docker Desktop was started locally (server 29.9.3, `linux/arm64`). All keys were `canary-…` values under `env -i`, and every provider-capable container ran with `--network none`. No provider call was made and no real credential was used.
- **Image rebuilt** through the real wrapper (`--build --provider scripted`): `sha256:2dfe19e88603fb4840de0a7cae8705878fc6a1c483032ed194bc7ac062733bb1`, user uid 10001, anthropic 2.10.0, openai 2.54.0. The scripted wrapper run completed (exit 0).
- **Parser isolation, resource limits and cleanup.** Main's unchanged `tests.extraction.linux_probe` passes:
  - 3 PDFs parsed;
  - timeout and cancellation children reaped;
  - output, memory and file-size caps enforced;
  - filesystem, network and fork denied;
  - parser environment scrubbed.

  The 047, 048 and 049 Linux probes pass too.
- **In-container SDK mock** (`anthropic_linux_probe.py`): the image's SDK over an `httpx2` mock transport with the adapter's own client arguments, plus the real isolated parser. Exit 0.
  - Network-disabled preconditions hold.
  - Exact wire request, one per document.
  - The key is carried only in `Authorization: Bearer` (SDK 2.10.0 behavior).
  - No PDF bytes are sent.
  - Parity with the scripted span path on all three documents.
  - 047/048 replay passes, and tampered attribution is rejected.
  - A 529 → completed retry replays.
  - The unmocked client cannot leave the container (`provider_unavailable`, 2 `connection` attempts).
  - All parser children reaped with scrubbed environments; no canary in any output.
- **Wrapper → container credential boundary.** The unmodified wrapper ran with an observer on `subprocess.run`. The real Docker CLI and daemon then ran its argv, with `--network none` inserted (and an environment-name dump instead of the worker for `--dump` runs).
  - `scripted` and `normalized` forward no key, and the container has neither key.
  - `anthropic` forwards only `ANTHROPIC_API_KEY` by name; `openai` forwards only `OPENAI_API_KEY`.
  - No key value appears in the argv or in container output.
  - Anthropic without a key: wrapper exit 2 before Docker.
  - Anthropic with an OpenAI model: the worker refuses with exit 1 and a sanitized `extraction_failed`, as main's documented CLI contract specifies for config failures.
- **Root aggregate contracts** on the final tree: `PASS aggregate contracts` (temporary backend `.venv` symlink, removed). `make check` on the final tree: **570 passed**.
- **OpenAI replay under the expanded 047 check** (evidence only, not a repo test): with the unchanged OpenAI adapter over the SDK mock transport, one completion and five single-retry histories, including budget-deadline `timeout`/`failed`, replay through 047 and 048 ([script](evidence/xSyncrAI-070/openai_replay_check.py), [output](evidence/xSyncrAI-070/openai_replay_check.json)).
- **Main moved** to `1cc7c14` (xSyncrAI-038). A read-only merge preview conflicts only in `docs/delivery/xSyncrAI-MVP1-Backlog.{json,md}`. On the previewed merge, root contracts PASS and 570 tests pass. The branch is not rebased.

Reviewer handoff: [mike-handoff.md](evidence/xSyncrAI-070/mike-handoff.md).

## Merge with main and OpenAI replay regression tests — November 19, 2026

**Tested tree:** commit `0bf9a1b7c6fa8710a2c8fa64d70e79f772de72e8`, which contains main `1cc7c140675562043d7edd9caaf17a1e1d47876f`. The record commit that follows changes only documentation and evidence.

- **Merge** (`129661c`, a merge commit; the reviewed commits are preserved, not rebased).
  - The only conflicts were the two backlog files, as previewed. No unexpected conflicts.
  - **JSON resolution:** main's file with story 070 appended unchanged. It was the branch's only backlog change; main changed 033, 038, 039, 042, 050, 053 and 069 and did not add 070.
  - **Markdown:** regenerated with `scripts/render_backlog.py` from main's Markdown. The branch's Markdown edits were generated sections only.
  - **Auto-merged files:** the architecture document and the task index keep both sides.
  - **What main brought into `agentic-workflow/`:** only contract release `8.1.0` and `contracts/CURRENT`, identical to main.
- **Implementation unchanged.**
  - `agentic-workflow/src`, `pyproject.toml`, `poetry.lock`, the Dockerfile and the README have no diff against `2fd469a`.
  - `backend`, `frontend`, `database`, `localdev` and `scripts` have no diff against main.
  - The only test change is the new tests below, plus two reworded module docstrings.
- **Regression tests** (24 new). These turn the earlier [`openai_replay_check.py`](evidence/xSyncrAI-070/openai_replay_check.py) evidence into repo tests, which supersede it.
  - The unchanged OpenAI adapter runs through the real OpenAI SDK over an httpx mock transport.
  - Histories covered: a single completion, plus server, rate limit, connection, SDK timeout and budget-deadline (`timeout`/`failed`) retries.
  - Each runs with and without a correction, through 047 (`test_legitimate_openai_histories_replay`) and 048 (`test_legitimate_openai_histories_reconcile`).
  - Each test asserts methods, provider and every outcome/status pair before replay.
  - **Mutation check** on `matching_evidence.py` (restored after each): OpenAI interrupted status `failed`→`cancelled` fails 4 tests; OpenAI dropped from `REAL_PROVIDERS` fails 24; `rate_limit` dropped from `TRANSIENT_OUTCOMES` fails 4.
- **Checks on the combined tree:**
  - `make check`: format and lint clean, **594 passed** (570 + 24), `PASS workflow contracts`;
  - root `scripts/contracts.py check`: `PASS aggregate contracts` (temporary backend `.venv` symlink, removed);
  - `openspec validate --strict`: valid;
  - `render_backlog.py --check`: matches.
- **Linux/arm64 on the combined tree** ([rerun](evidence/xSyncrAI-070/linux/combined-tree-rerun.txt)): the image inputs are unchanged, so the same image `sha256:2dfe19e8…` was reused. The extraction, 047, 048 and 049 probes and the in-container Anthropic SDK mock all exit 0, with no canary in the output. The full Linux evidence above (rebuild and wrapper boundary) is from `2fd469a`, with identical image inputs.

**Still outstanding for Mike:** confirmation of `extraction-v1`, and review of the expanded 047 replay validation.

## Limitations

- **Provider schema acceptance is unverified.** Only consistency with documented keywords is shown. Likewise, provider acceptance of the SDK's `Authorization: Bearer` credential form is not established offline.
- **The input estimate is unverified** and is not a guaranteed token or spending bound. The calibration approach is in the design.
- **Linux verification** (image rebuild, parser isolation, resource and cleanup probes, in-container SDK mock, wrapper credential boundary) was reproduced on `linux/arm64` only (see above). `linux/amd64` was not run. Host unit tests use the in-process parser, as main's own tests do.
- **No live evidence.** No model quality, latency or usage has been observed for this adapter.
- **Assumptions for review:** backlog scope `Stretch` and priority `P2`; the shared `SYNCRAI_EXTRACTION_MODEL` setting across providers; reusing `invoice-extraction-v1` as the prompt version.

## Acceptance — November 22, 2026

The user accepted the stable, working current version and explicitly requested that all stories in review move to Done. This acceptance supersedes earlier pending-review status statements in this task; prior verification evidence, scope boundaries, and implementation limitations remain recorded above. This status update does not merge a pull request or archive an OpenSpec change.
