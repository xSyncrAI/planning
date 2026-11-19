# xSyncrAI-070 — Add an optional Anthropic extraction provider

| Field | Value |
| --- | --- |
| Status | In Review — offline implementation complete; draft PR awaiting Mike's review |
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

## Limitations

- **Provider schema acceptance is unverified.** Only consistency with documented keywords is shown.
- **The input estimate is unverified** and is not a guaranteed token or spending bound. The calibration approach is in the design.
- **Outstanding until reproduced:** the Linux image rebuild, the parser isolation, resource and cleanup probes, and an in-container SDK mock run. The Docker daemon was unavailable. Host tests that mock `docker run` do **not** establish any of these. Tests use the in-process parser, as main's own tests do.
- **No live evidence.** No model quality, latency or usage has been observed for this adapter.
- **Assumptions for review:** backlog scope `Stretch` and priority `P2`; the shared `SYNCRAI_EXTRACTION_MODEL` setting across providers; reusing `invoice-extraction-v1` as the prompt version.
