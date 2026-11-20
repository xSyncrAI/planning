# Tasks

## 1. Dependency and contract attribution

- [x] 1.1 Pin `anthropic==2.10.0` and relock; verify the lock diff adds exactly `anthropic 2.10.0` and `docstring-parser 0.18.0` with no existing package changed or removed, and that `poetry check --lock` passes.
- [x] 1.2 Add `"anthropic"` to `ValidatedField.method` and `ExtractionAttempt.provider`, attribute attempts from the selected provider in `ExtractionRunner.run`, and add `"anthropic"` to 047's replay allowlist (single real method per result); verify with T7 attribution and T8 replay tests, and record the consumer inventory and the provisional `extraction-v1` decision in design.md.

## 2. Anthropic adapter and configuration

- [x] 2.1 Add `AnthropicExtractionSettings` (explicit `ANTHROPIC_API_KEY`, shared model/token settings, root `.env` with process precedence); verify missing key/model, allowlist refusal, precedence and secret redaction (T6); add the `.env.example` placeholder.
- [x] 2.2 Add `AnthropicExtractor` with the recorded request settings, explicit `api_key`/`base_url`, `ANTHROPIC_CUSTOM_HEADERS` refusal, response/stop-reason handling and error mapping; verify the exact wire request and credential isolation through the real SDK over a mock transport (T1), parity with the scripted span path on all three examples (T4) and retry ownership (T5).
- [x] 2.3 Add `anthropic_wire_schema()` removing only `properties.fields.maxItems`, a documented-keyword checker, and pinned hashes of both renderings; verify separation and the unchanged OpenAI schema (T2) and the enforced local 100-field cap (T3), without claiming provider acceptance.
- [x] 2.4 Add the unverified input estimate (UTF-8 prompt + payload + provider schema + 2,048) with pre-dispatch refusal and post-hoc usage checks; verify the calculation, `extraction_input_limit` with zero requests, and `provider_accounting_limit` (T6); document the estimate's status and the prepared calibration approach.

## 3. Entry points and documentation

- [x] 3.1 Add `--provider anthropic` to `src.extraction_worker`, `tools/extraction_linux.py` (forward `ANTHROPIC_API_KEY` by name only in that mode) and `src.extraction_evaluate` (dated Anthropic pricing profile; OpenAI stays default); verify the parsers and that credential-free modes are unchanged, and document run instructions with the no-live-run limitation in the service README.
- [x] 3.2 Record story 070 (backlog JSON + rendered Markdown, task record, task index) and update the architecture provider decision to explicitly selected providers with OpenAI default; verify `render_backlog.py --check` and local links.

## 4. Regression and review readiness

- [x] 4.1 Run `make check` (format, lint, all tests, workflow contract check), the root contract check and strict OpenSpec validation; record commands and results in the task record and PR, including the unverified items (provider schema acceptance, input estimate, Linux probe if Docker is unavailable).

## 5. Review round 1 (PR #8)

- [x] 5.1 Validate Anthropic usage as nonnegative integers (reject booleans, negatives, missing and malformed), fail permanently without retry, record unknown usage, and make record construction unable to mask the failure; verify with ten usage variants, a zero-usage control, record-construction failure on permanent and transient paths, and evaluator unknown-usage accounting.
- [x] 5.2 Validate attribution consistency across field methods, attempts and provider records in 047 replay (used by 048), preserving corrections and the one-retry history; verify with 047 and 048 tests for ten tampers, each with and without a correction, plus scripted-with-records and CSV-with-attempts rejections, all confirmed to fail against `9baa1ed`.
- [x] 5.3 Keep completed evaluation results and accounting when a later admission fails; verify exhaustion after two completed documents (results, reservation, usage, `not_run_budget`, failing quality).
- [x] 5.4 Map unknown stop reasons and unexpected returned models to closed local codes and keep provider text out of records; verify with stop-reason, returned-model and ten canary scenarios across results, attempts, records and evaluator reports.
- [x] 5.5 Rerun `make check`, the root contract check, strict OpenSpec validation and the backlog check; document the reproduced OpenAI weaknesses as inherited follow-ups and the Linux image, parser-isolation and in-container SDK checks as outstanding.

## 6. Re-review round 2 (head `461ffbb`)

- [x] 6.1 Make provider recording unable to raise across all tiers, preserving the provider error, retry classification and explicit unrecorded-attempt accounting; verify persistent record failure across a 529 retry and a permanent 400, plus evaluator unknown-usage accounting.
- [x] 6.2 Align producer, evaluator and replay for degraded records: keep replay metadata in the degraded tier, fail explicitly when a completed attempt or an earlier attempt cannot be recorded, and refuse to score unreplayable results; verify end to end through extraction, evaluation and 047/048 replay.
- [x] 6.3 Cross-check each real-provider attempt outcome against its record status with an explicit mapping; verify 11 contradictions, each with and without a correction, in 047 and 048, and five legitimate one-retry histories.
- [x] 6.4 Rerun `make check`, the root contract check, strict OpenSpec validation and the backlog check; confirm the original round-1 variants still pass and the OpenAI adapter is unchanged.

## 7. Credential-free Linux verification (implementation frozen at `2fd469a`)

- [x] 7.1 Rebuild the extraction image from the current tree and rerun main's parser isolation, resource-limit and cleanup probe, plus the 047/048/049 Linux probes, with `--network none`.
- [x] 7.2 Run an in-container Anthropic SDK mock with external access disabled: wire request, credential header, parity, 047/048 replay, retry, unmocked-client failure and canary absence.
- [x] 7.3 Verify the wrapper → container credential boundary with the unmodified wrapper and the real Docker daemon for `scripted`, `normalized`, `anthropic` and `openai`, plus refusals for a missing key and an unsupported model.
- [x] 7.4 Rerun the root aggregate contract check and `make check` on the final tree; record the independent re-review outcome and the reviewer handoff.

## 8. Review readiness on current main

- [x] 8.1 Merge main `1cc7c14` into the branch, preserving the reviewed commits; resolve the backlog conflict from JSON (main plus story 070) and regenerate the Markdown.
- [x] 8.2 Add 047 and 048 regression tests showing that legitimate OpenAI histories replay under the expanded verifier: one completion and five single-retry histories, with and without a correction, all mocked; mutation-check them.
- [x] 8.3 On the combined tree, rerun `make check`, the root contract check, strict validation, the backlog check and the Linux/arm64 probes; confirm the implementation is unchanged since `2fd469a`.

## Workflow follow-up

- Mike's confirmation of the provisional `extraction-v1` decision, and his review of the expanded 047 replay validation, before merge.
- Any live run needs a new owner decision with explicit request limits, retry limits, pricing assumptions and a spend estimate; the earlier USD 26 approval does not apply.
- Sync and archive only after acceptance.
- `linux/amd64` Linux verification has not been run (only `linux/arm64`).
- Inherited OpenAI adapter follow-ups (design §8) need their own change.
