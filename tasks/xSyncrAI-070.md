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

## Limitations

- **Provider schema acceptance is unverified.** Only consistency with documented keywords is shown.
- **The input estimate is unverified** and is not a guaranteed token or spending bound. The calibration approach is in the design.
- **Linux isolated-parser probe not run:** the Docker daemon was unavailable. Tests use the in-process parser, as main's own tests do. The parser child is unchanged, and the wrapper change is tested with `docker run` mocked.
- **No live evidence.** No model quality, latency or usage has been observed for this adapter.
- **Assumptions for review:** backlog scope `Stretch` and priority `P2`; the shared `SYNCRAI_EXTRACTION_MODEL` setting across providers; reusing `invoice-extraction-v1` as the prompt version.
