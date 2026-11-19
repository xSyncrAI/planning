# Proposal

## Why

[xSyncrAI-070](../../../docs/delivery/xSyncrAI-MVP1-Backlog.md#xsyncrai-070--add-an-optional-anthropic-extraction-provider) adds Anthropic as an optional, explicitly selected provider for 046's PDF field interpretation. Today the only real provider is OpenAI. The architecture still lists the model provider as "to select", and a separate Anthropic prototype exists only on an unmerged reference branch. That prototype sends whole PDFs and uses its own contracts, so its results cannot pass 047/048 evidence replay. This change puts Anthropic behind main's existing provider seam so it produces the same `extraction-v1` results and citations, with OpenAI unchanged and still the default real provider.

## What Changes

- Add an `AnthropicExtractor` behind the existing `ExtractionRunner` provider interface. It receives only main's parsed PDF text regions and returns region spans. Main's prompt content, local citation construction (`pdf_citation`) and proposal verification (`verify_proposal`) are reused unchanged.
- Add explicit `--provider anthropic` selection for the extraction command, the Linux wrapper and the opt-in development evaluator. It requires server-side `ANTHROPIC_API_KEY` and an allowlisted model (`claude-opus-5-5`), with fixed settings: effort `low`, model-default adaptive thinking, no server-side fallbacks, SDK retries off.
- Record a provider-specific transformation of main's wire schema: only `properties.fields.maxItems` is removed from the schema sent to Anthropic. The local 100-field cap is still enforced on every response. Provider acceptance of the transformed schema is unverified until a separately approved live run.
- Add an Anthropic input estimate (UTF-8 bytes of prompt, payload and provider schema plus a fixed framing allowance) that refuses before dispatch when the configured limit would be exceeded, and fails closed when reported usage exceeds it. It is an **unverified estimate**, not a guaranteed token or spending bound. Calibration is prepared for later review without calling `count_tokens`.
- Widen two closed `extraction-v1` literals (`ValidatedField.method`, `ExtractionAttempt.provider`) and 047's replay method allowlist to include `"anthropic"`. Attempt attribution uses the selected provider instead of defaulting to `"scripted"`. `schema_version` stays `extraction-v1` **provisionally**: every consumer is documented in the design, and Mike's confirmation is required before merge.
- Add the `anthropic==2.10.0` dependency (lock adds `anthropic` and `docstring-parser` only), offline tests, a credential placeholder, run documentation, and an architecture update allowing explicitly selected providers with OpenAI as the default.
- No provider calls, live evaluation, 25-case pass, 049 explanation provider change, persistence, HTTP release or downstream contract change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `bounded-business-analysis`: Add explicit Anthropic extraction mode, the provider-specific schema transformation and estimated input bound, and provider-attributed replay of Anthropic extraction results by matching and reconciliation. The existing OpenAI requirements are unchanged.

## Impact

Code: `agentic-workflow/src/workflows/extraction_anthropic.py` (new), `src/contracts/extraction.py`, `src/workflows/extraction.py`, `src/workflows/matching_evidence.py`, `src/extraction_config.py`, `src/extraction_worker.py`, `src/extraction_evaluate.py`, `tools/extraction_linux.py`, offline tests under `tests/extraction/`, `pyproject.toml` / `poetry.lock`, `.env.example` and the service README. Docs: architecture provider decision row, backlog story 070, task record. The OpenAI adapter, 049 explanation provider, matching/reconciliation/explanation contracts and examples, HTTP contract releases and database are unchanged.

Owning references: [architecture](../../../docs/architecture/SyncrAI-MVP1-Architecture.md), [bounded design](../../../docs/architecture/xSyncrAI-Bounded-Workflow-Design.md), [maintained spec](../../specs/bounded-business-analysis/spec.md), the archived [046 change](../archive/2026-11-17-implement-source-aware-extraction/proposal.md) and the [task record](../../../tasks/xSyncrAI-070.md). Dependencies 046, 048 and 049 are Done; 047 is In Review, and this change edits its replay allowlist, so Mike reviews that edit with the contract decision.
