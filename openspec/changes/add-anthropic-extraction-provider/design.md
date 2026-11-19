# Design

## Context

See [proposal](proposal.md) for motivation. Main's extraction graph (`src/workflows/extraction.py`) parses a supported P1/P2 PDF into labelled text regions, asks a provider for one proposal per field path, and accepts it only if `verify_proposal` confirms that every present value is the full, ordered text of the regions assigned to that path. Citations are built locally by `pdf_citation`. The provider seam is narrow: `extract(doc, parsed, timeout) -> Proposal`, plus `method`, `prompt_version`, `records`, optional `preflight()` and `close()`.

The only real provider is `OpenAIExtractor` (`src/workflows/extraction_provider.py`). Attempt attribution maps any provider whose method is not `openai` to `"scripted"`. 047's replay verifier (`src/workflows/matching_evidence.py`), which 048 also uses, accepts only `{"openai", "scripted"}`.

A separate Anthropic prototype on the unmerged reference branch `plan/xsyncrai-046-source-aware-extraction` sends whole PDFs with its own contracts. It is **reference-only**: nothing is merged or copied from it as evidence. Its error-mapping and schema-limit ideas are re-implemented and reviewed here.

## Goals / Non-Goals

**Goals:** a second, explicitly selected real provider that produces byte-for-byte the same kind of `extraction-v1` result as OpenAI for the same span content. Recorded provider-specific request settings and schema transformation. A fail-closed input estimate. Downstream replay acceptance. Offline verification only.

**Non-Goals:** sending PDF bytes; changing the prompt, parser, citation rules, OpenAI adapter or 049 explanations; any provider call, live evaluation or 25-case pass in this change; HTTP contract releases, persistence or durable-job integration; a provider-neutral refactor of the OpenAI module.

## Decisions

### 1. One new adapter behind the existing seam

`src/workflows/extraction_anthropic.py` adds `AnthropicExtractor` with `method = "anthropic"`. It imports `PROMPT`, `PROMPT_VERSION`, `WireResponse`, `wire_schema` and `retry_after` from `extraction_provider.py` and `pdf_citation` from `extraction.py`, so prompt content and citation validation are reused, not copied. The provider payload is the OpenAI adapter's own `payload(parsed)` serialization: field paths plus `{region, field_path, text}` regions. No document bytes, page images, labels or metadata are sent.

*Alternative:* a shared provider-neutral base class. Rejected for this change because it would edit Mike's reviewed OpenAI module for no behavioral gain.

### 2. Request and model settings (recorded)

| Setting | Value | Reason |
| --- | --- | --- |
| Endpoint | `POST https://api.anthropic.com/v1/messages`, `base_url` passed explicitly | `ANTHROPIC_BASE_URL` cannot redirect requests |
| Credential | `api_key` passed explicitly from `ANTHROPIC_API_KEY` | The SDK then consults no other credential source (`ANTHROPIC_AUTH_TOKEN`, profiles, federation) |
| Model allowlist | `claude-opus-5-5` | Unknown models fail before dispatch |
| `system` | main's `PROMPT` | Same instruction content as OpenAI |
| `messages` | one user message: the payload JSON | Same evidence content as OpenAI |
| `output_config` | `{"format": {"type": "json_schema", "schema": anthropic_wire_schema()}, "effort": "low"}` | Structured output; `effort` is the only depth control |
| `thinking` | omitted (model-default adaptive) | Claude Opus 5.5 rejects disabled thinking |
| `max_tokens` | `SYNCRAI_EXTRACTION_OUTPUT_TOKENS` (default 8,192) | Includes thinking tokens |
| Fallbacks, tools, beta headers | none | The configured model is the attributed and replayed model; refusal is a permanent failure per spec |
| SDK retries | `max_retries=0` | The existing budget owns the single permitted retry |
| `ANTHROPIC_CUSTOM_HEADERS` | refused if set | The SDK merges it into every request even with explicit arguments |

**Response handling.** `stop_reason == "end_turn"` is required: `refusal` → `provider_refusal`, `max_tokens` → `incomplete_provider_output`, anything else → `incomplete_provider_output`. Thinking blocks (`thinking`, `redacted_thinking`) are ignored. There must be exactly one `text` block and no other block type. Its text must validate as `WireResponse`. Spans become citations through `pdf_citation`, then the existing `verify_proposal` runs inside the budget.

**Errors.** `APITimeoutError` → transient `timeout`. `APIConnectionError` → transient `connection`. 429 → transient `rate_limit` with `retry-after`. Status ≥ 500 (including 529 overloaded) → transient `server`. Error body type `billing_error`, and every other status → permanent `permanent_provider_error`. No provider message text is kept.

### 3. Provider-specific schema transformation (recorded)

`anthropic_wire_schema()` = `deepcopy(wire_schema())` with **only** `properties.fields.maxItems` removed. Reason: main's schema carries `maxItems: 100` from `WireResponse.fields` (`Field(max_length=100)`). The Claude structured-output documentation lists complex array constraints as unsupported, and documents `minItems` only for 0 or 1. An offline documented-keyword check (`tests/extraction/schema_limits.py`) reports that keyword and nothing else.

The **local cap is unchanged**: every response is validated by `WireResponse` (`max_length=100`), and `verify_proposal` still requires the exact parsed field-path set. Passing the documented-keyword check is **not** provider acceptance. Schema-size and grammar-compilation limits are undocumented, so acceptance is unverified until an approved live run records an HTTP 200 on this schema. The test suite pins both renderings' hashes, so any later change to either schema is visible.

### 4. Estimated input limit (unverified)

```
estimate = utf8_bytes(PROMPT) + utf8_bytes(payload) + utf8_bytes(json.dumps(anthropic_wire_schema())) + 2048
```

Dispatch is refused (`extraction_input_limit` limitation, no request) when `estimate > SYNCRAI_EXTRACTION_INPUT_TOKENS` (1,000–12,000; default 12,000). A response reporting `input_tokens > estimate` or `output_tokens > max_tokens` fails as permanent `provider_accounting_limit`.

**Status: unverified estimate.** It assumes each content token covers at least one UTF-8 byte and that structured-output framing fits in 2,048 tokens. Claude's tokenizer is not published and neither assumption is documented. It is not a guaranteed token bound and not a spending bound: a request that violates it is detected only after it is paid for. Offline values with main's parser: `classic` / `variant` 5,419, `five-missing-tax` 7,715 (pinned in T6).

**Calibration approach (prepared, not run).** Before the estimate is used for acceptance, a separately approved step records, for main's three example requests, the provider's own input count next to the estimate: either `messages.count_tokens` with the exact request body (no calls in this change), or the `usage.input_tokens` of the first approved live evaluation. Acceptance requires every observed count ≤ the estimate, with the ratio recorded. A count above it keeps the adapter fail-closed and requires a revised framing allowance through review.

### 5. Contract: provisional additive widening within `extraction-v1`

Changed literals: `ValidatedField.method` and `ExtractionAttempt.provider` gain `"anthropic"`. `schema_version` stays `extraction-v1` **provisionally; Mike's confirmation is required before merge.** Consumer inventory:

| Consumer | Use of `extraction-v1` | Effect |
| --- | --- | --- |
| `src/workflows/extraction.py` | produces results; `run()` attempt attribution | Attribution now `openai` / `anthropic` / `scripted`; previously non-OpenAI providers were labelled `scripted` |
| 047 `src/contracts/matching.py` `MatchingRequest` | embeds `ExtractionRequest` / `ExtractionResult` | Accepts the widened literals; no shape change |
| 047 `src/workflows/matching_evidence.py` `verify` | replays proposals; method allowlist | Allowlist gains `anthropic`; still one real method per result |
| 048 `src/contracts/reconciliation.py`, `src/workflows/reconciliation.py` | embeds results; calls 047 `verify` | Inherits the allowlist; no change |
| 049 `src/contracts/explanation.py`, `explanation_provider.py` | imports `ProviderRecord` only | Unaffected (string fields) |
| Examples (`examples/matching`, `reconciliation`, `explanation`) | `normalized` / `exact` methods only | Unchanged |
| HTTP releases (`contracts/releases/*`), `src/contracts/export.py` | do not contain `extraction-v1` | Unchanged |
| 045 durable jobs | does not run or store extraction | Unaffected |
| 038/039/050 (To Do) | future HTTP transport/import of results | When results cross an HTTP release, its compatibility rules govern (closed-enum additions are breaking for strict clients) |

*Alternative:* `extraction-v2`. Rejected provisionally: it would force changes to the 047/048 embedded contracts and examples with no consumer that needs it.

### 6. Configuration and entry points

`AnthropicExtractionSettings` in `src/extraction_config.py` reads `ANTHROPIC_API_KEY` and the existing shared `SYNCRAI_EXTRACTION_MODEL` / `_INPUT_TOKENS` / `_OUTPUT_TOKENS`, with the same root-`.env` and process-precedence rules. Selecting Anthropic with an OpenAI model name fails the allowlist before dispatch. `src.extraction_worker --provider anthropic`, `tools/extraction_linux.py --provider anthropic` (forwards `ANTHROPIC_API_KEY` by name, only in that mode) and `src.extraction_evaluate --provider anthropic` are opt-in. OpenAI remains the evaluator's default. The evaluator's Anthropic pricing profile is dated (USD 4 / 20 per million tokens for `claude-opus-5-5`); it is a reservation basis, not a billing cap.

### 7. Dependency

`anthropic==2.10.0`. Resolution on this base adds only `anthropic 2.10.0` and `docstring-parser 0.18.0`; every existing locked package is unchanged. `httpx2 2.16.0`, `httpcore2`, `truststore` and `opentelemetry-api` are already locked through existing dependencies. `openai` stays on `httpx 0.28.1`.

## Risks / Trade-offs

- [The provider rejects the transformed schema or its grammar] → Unverified by design. The first approved live run records the result; rejection is a permanent failure, not a retry.
- [The input estimate is wrong for Claude] → Fail-closed post-hoc check, explicit "unverified estimate" wording, and the calibration step before acceptance.
- [Adaptive thinking consumes the output cap] → `max_tokens` stop is a permanent `incomplete_provider_output`. The cap is configurable up to 8,192; observed usage is recorded in the first live run.
- [Enum widening breaks a strict external reader] → None exists today (inventory above). Mike confirms before merge; HTTP publication later follows release rules.
- [047 is In Review and this edits its allowlist] → One-line, test-covered edit flagged in the PR for Mike.
- [SDK environment side channels] → Explicit `api_key` / `base_url`; `ANTHROPIC_CUSTOM_HEADERS` refused; covered by T1.

## Migration Plan

Additive and opt-in: no data migration. Rollback is reverting the change. OpenAI, scripted and normalized modes are unchanged, and existing results stay valid.

## Open Questions

- Mike's confirmation of the provisional `extraction-v1` decision (merge gate, not a design change).
- Whether a later live evaluation uses `count_tokens` or first-run usage for calibration (separate decision).
