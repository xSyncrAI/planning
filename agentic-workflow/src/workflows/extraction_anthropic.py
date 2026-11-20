"""Optional, explicitly selected Anthropic extraction boundary (xSyncrAI-070).

Same seam, prompt content, parsed-region payload, local citations and proposal
verification as the OpenAI adapter. Only the request transport, the recorded
model settings and one documented schema transformation differ. No PDF bytes,
tools, hidden retries, fallbacks or repair loops.
"""

import asyncio
import copy
import json
import os
import time

from anthropic import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AsyncAnthropic,
)

from src.contracts.extraction import Proposal, ProposalField, ProviderRecord
from src.workflows.business_budget import TransientError
from src.workflows.extraction import pdf_citation
from src.workflows.extraction_provider import (
    PROMPT,
    PROMPT_VERSION,
    OpenAIExtractor,
    WireResponse,
    retry_after,
    wire_schema,
)

BASE_URL = "https://api.anthropic.com"
# Recorded per-model request settings. Unknown models fail closed. Thinking is
# omitted (model-default adaptive; it cannot be disabled on this model), so
# effort is the only depth control. No server-side fallbacks: the configured
# model is the attributed and replayed model.
MODEL_PROFILES = {
    "claude-opus-5-5": dict(effort="low"),
}
# Unverified framing allowance for the input estimate (see estimate()).
FRAMING_ALLOWANCE = 2048
THINKING_BLOCKS = {"thinking", "redacted_thinking"}
# Closed local vocabulary for provider records: provider-supplied text (stop
# reasons, model names, messages) is never copied into records or results.
STOP_STATUS = {
    "end_turn": "completed",
    "max_tokens": "incomplete_output",
    "refusal": "refusal",
}
STOP_FAILURE = {
    "max_tokens": "incomplete_provider_output",
    "refusal": "provider_refusal",
}


class AttemptRecords(list):
    """Provider records for one run, plus an explicit count of dispatched attempts
    for which no record at all could be built (their usage is unknown). The runner
    clears both at the start of each run."""

    def __init__(self):
        super().__init__()
        self.unrecorded = 0

    def clear(self):
        super().clear()
        self.unrecorded = 0


def usage_tokens(usage):
    """(input, output) only when both are nonnegative integers, else None.

    Booleans, negatives, missing values and other types are rejected, so a
    malformed report becomes unknown usage instead of negative or lost accounting.
    """
    values = []
    for name in ("input_tokens", "output_tokens"):
        value = getattr(usage, name, None) if usage is not None else None
        if type(value) is not int or value < 0:
            return None
        values.append(value)
    return tuple(values)


def anthropic_wire_schema():
    """Main's wire schema with ONLY `properties.fields.maxItems` removed.

    The Claude structured-output documentation does not list array item-count
    constraints as supported. The 100-field cap is still enforced locally by
    `WireResponse` on every response. Provider acceptance of this schema is
    unverified until an approved live run records it.
    """
    schema = copy.deepcopy(wire_schema())
    del schema["properties"]["fields"]["maxItems"]
    return schema


class AnthropicExtractor:
    method = "anthropic"
    prompt_version = PROMPT_VERSION

    def __init__(self, settings, client=None):
        if (
            settings.model not in MODEL_PROFILES
            or not settings.api_key.get_secret_value().strip()
        ):
            raise ValueError("unsupported_or_missing_provider_configuration")
        # The SDK merges this variable into every request even when the key and
        # base URL are explicit, so refuse rather than send unreviewed headers.
        if "ANTHROPIC_CUSTOM_HEADERS" in os.environ:
            raise ValueError("unsupported_or_missing_provider_configuration")
        self.settings = settings
        # Explicit key and base URL: the SDK then reads no other credential
        # source (auth token, profiles, federation) and ignores ANTHROPIC_BASE_URL.
        self.client = client or AsyncAnthropic(
            api_key=settings.api_key.get_secret_value(),
            base_url=BASE_URL,
            max_retries=0,
            timeout=30,
        )
        self.schema = anthropic_wire_schema()
        self.records = AttemptRecords()

    # Main's exact region payload serialization (field paths + region text).
    payload = OpenAIExtractor.payload

    def estimate(self, parsed):
        """Unverified input estimate, NOT a guaranteed token or spending bound.

        UTF-8 bytes of the prompt, payload and provider schema plus a fixed
        framing allowance. It assumes each content token covers at least one
        byte and structured-output framing fits the allowance; neither is
        documented for Claude. Reported usage above it fails closed after the
        request (see extract), so a wrong estimate is detected but still paid.
        """
        return (
            len(
                (PROMPT + self.payload(parsed) + json.dumps(self.schema)).encode(
                    "utf-8"
                )
            )
            + FRAMING_ALLOWANCE
        )

    def preflight(self, parsed):
        estimate = self.estimate(parsed)
        if estimate > self.settings.input_tokens:
            raise ValueError("extraction_input_limit")
        return estimate

    def params(self, parsed, timeout):
        return dict(
            model=self.settings.model,
            max_tokens=self.settings.output_tokens,
            system=PROMPT,
            messages=[dict(role="user", content=self.payload(parsed))],
            output_config=dict(
                format=dict(type="json_schema", schema=self.schema),
                **MODEL_PROFILES[self.settings.model],
            ),
            timeout=timeout,
        )

    async def extract(self, doc, parsed, timeout):
        estimate = self.preflight(parsed)
        start = time.monotonic()
        returned = None
        tokens = None
        status = "failed"
        recorded = False
        try:
            message = await self.client.messages.create(**self.params(parsed, timeout))
            tokens = usage_tokens(getattr(message, "usage", None))
            if tokens is None:
                status = "invalid_usage"
                raise ValueError("invalid_provider_usage")
            # No fallbacks are requested, so any other returned model is refused
            # and never recorded as text.
            if getattr(message, "model", None) != self.settings.model:
                status = "unexpected_returned_model"
                raise ValueError("unexpected_returned_model")
            returned = self.settings.model
            if tokens[0] > estimate or tokens[1] > self.settings.output_tokens:
                status = "accounting_limit"
                raise ValueError("provider_accounting_limit")
            stop = getattr(message, "stop_reason", None)
            stop = stop if isinstance(stop, str) else None
            status = STOP_STATUS.get(stop, "unsupported_stop_reason")
            if stop != "end_turn":
                raise ValueError(STOP_FAILURE.get(stop, "unsupported_stop_reason"))
            status = "invalid_output"  # until the content validates below
            blocks = [b for b in message.content if b.type not in THINKING_BLOCKS]
            if len(blocks) != 1 or blocks[0].type != "text":
                raise ValueError("incomplete_provider_output")
            wire = WireResponse.model_validate_json(blocks[0].text)
            regions = {r["region"]: r for r in parsed["regions"]}
            proposal = Proposal(
                fields=tuple(
                    ProposalField(
                        field_path=f.field_path,
                        raw=f.raw,
                        uncertain=f.uncertain,
                        references=tuple(
                            pdf_citation(doc, regions[s.region], s.start, s.end)
                            for s in f.spans
                        ),
                    )
                    for f in wire.fields
                )
            )
            status = "completed"
            # A completed attempt must leave a record that replay can verify, and
            # every earlier attempt of this run must be recorded too; otherwise the
            # result would be unreplayable, so fail explicitly instead.
            recorded = True
            if (
                not self._append(returned, tokens, status, start)
                or self.records.unrecorded
            ):
                raise ValueError("provider_record_unavailable")
            return proposal
        except asyncio.CancelledError:
            status = "cancelled"  # e.g. the budget's attempt deadline fired first
            raise
        except APITimeoutError as e:  # before APIConnectionError (its subclass)
            status = "timeout"
            raise TransientError("timeout") from e
        except APIConnectionError as e:
            status = "connection"
            raise TransientError("connection") from e
        except APIStatusError as e:
            body = e.body if isinstance(e.body, dict) else {}
            error = body.get("error") if isinstance(body.get("error"), dict) else {}
            if error.get("type") == "billing_error":
                status = "permanent_provider_error"
                raise ValueError("permanent_provider_error") from e
            if e.status_code == 429:
                status = "rate_limit"
                raise TransientError(
                    "rate_limit", retry_after(e.response.headers)
                ) from e
            if e.status_code >= 500:
                status = "server"
                raise TransientError("server", retry_after(e.response.headers)) from e
            status = "permanent_provider_error"
            raise ValueError("permanent_provider_error") from e
        finally:
            if not recorded:
                self._append(returned, tokens, status, start)

    def _append(self, returned, tokens, status, start):
        """Record one dispatched attempt; never raises, so recording can neither
        replace the attempt's own failure nor change its retry classification.

        Tiers: the full record; else a degraded record that keeps every value
        replay checks (requested and returned model, prompt version, closed
        status) and marks usage unknown; else no record, counted in
        `records.unrecorded` as unknown-accounting evidence. Returns whether a
        record was stored."""
        values = dict(
            requested_model=self.settings.model,
            returned_model=returned,
            prompt_version=PROMPT_VERSION,
            status=status,
        )
        for usage in (
            dict(
                input_tokens=tokens[0] if tokens else None,
                output_tokens=tokens[1] if tokens else None,
                latency_seconds=max(0.0, float(time.monotonic() - start)),
            ),
            dict(input_tokens=None, output_tokens=None, latency_seconds=0.0),
        ):
            try:
                self.records.append(ProviderRecord(**values, **usage))
                return True
            except Exception:
                continue
        try:
            self.records.unrecorded += 1
        except Exception:
            pass
        return False

    async def close(self):
        await self.client.close()
