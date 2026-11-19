"""Optional, explicitly selected Anthropic extraction boundary (xSyncrAI-070).

Same seam, prompt content, parsed-region payload, local citations and proposal
verification as the OpenAI adapter. Only the request transport, the recorded
model settings and one documented schema transformation differ. No PDF bytes,
tools, hidden retries, fallbacks or repair loops.
"""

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
        self.records = []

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
        usage = None
        status = "failed"
        try:
            message = await self.client.messages.create(**self.params(parsed, timeout))
            returned = message.model
            usage = message.usage
            status = message.stop_reason or "failed"
            if usage is not None and (
                usage.input_tokens > estimate
                or usage.output_tokens > self.settings.output_tokens
            ):
                raise ValueError("provider_accounting_limit")
            if message.stop_reason == "refusal":
                raise ValueError("provider_refusal")
            if message.stop_reason != "end_turn":
                raise ValueError("incomplete_provider_output")
            blocks = [b for b in message.content if b.type not in THINKING_BLOCKS]
            if len(blocks) != 1 or blocks[0].type != "text":
                raise ValueError("incomplete_provider_output")
            wire = WireResponse.model_validate_json(blocks[0].text)
            regions = {r["region"]: r for r in parsed["regions"]}
            return Proposal(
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
            self.records.append(
                ProviderRecord(
                    requested_model=self.settings.model,
                    returned_model=returned,
                    prompt_version=PROMPT_VERSION,
                    input_tokens=getattr(usage, "input_tokens", None),
                    output_tokens=getattr(usage, "output_tokens", None),
                    status=status,
                    latency_seconds=float(time.monotonic() - start),
                )
            )

    async def close(self):
        await self.client.close()
