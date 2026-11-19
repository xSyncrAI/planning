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

## Workflow follow-up

- Mike's confirmation of the provisional `extraction-v1` decision before merge.
- Any live run needs a new owner decision with explicit request limits, retry limits, pricing assumptions and a spend estimate; the earlier USD 26 approval does not apply.
- Sync and archive only after acceptance.
