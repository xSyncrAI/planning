"""Separate bounded JSON command, with explicit paid-provider selection."""

import argparse
import asyncio
import json
import sys

from src.contracts.extraction import ExtractionRequest
from src.workflows.business_budget import ProcessingFailure
from src.workflows.extraction import ExtractionRunner

MAX_INPUT = 16 * 1024 * 1024


def read_request(stream):
    raw = stream.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError("input_too_large")
    return ExtractionRequest.model_validate_json(raw)


async def execute(request, mode):
    provider = None
    if mode == "openai":
        from src.extraction_config import ExtractionSettings
        from src.workflows.extraction_provider import OpenAIExtractor

        provider = OpenAIExtractor(ExtractionSettings.load())
    if mode == "anthropic":
        from src.extraction_config import AnthropicExtractionSettings
        from src.workflows.extraction_anthropic import AnthropicExtractor

        provider = AnthropicExtractor(AnthropicExtractionSettings.load())
    if mode == "scripted":
        from src.workflows.extraction_scripted import ScriptedExtractor

        provider = ScriptedExtractor()
    try:
        return await ExtractionRunner(provider).run(request)
    finally:
        if provider and hasattr(provider, "close"):
            await provider.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider",
        choices=["normalized", "scripted", "openai", "anthropic"],
        default="normalized",
    )
    args = parser.parse_args()
    try:
        request = read_request(sys.stdin.buffer)
    except Exception:
        print('{"error":{"code":"invalid_extraction_request"}}', file=sys.stderr)
        return 2
    try:
        result = asyncio.run(execute(request, args.provider))
    except Exception as e:
        error = {"code": "extraction_failed"}
        if isinstance(e, ProcessingFailure):
            error.update(
                reason=e.code,
                stage=e.stage,
                retryable=e.retryable,
                attempts=[a.model_dump() for a in e.attempts],
            )
        print(json.dumps({"error": error}), file=sys.stderr)
        return 1
    print(result.model_dump_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
