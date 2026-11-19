"""One frozen explanation request on stdin; optional explicit OpenAI presentation."""

import argparse
import asyncio
import json
import sys

from src.contracts.explanation import MAX_BYTES, ExplanationAttempt, ExplanationRequest
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.explanation import ExplanationRunner


def read_request(stream):
    raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("explanation_input_limit")
    return ExplanationRequest.model_validate_json(raw)


async def execute(request, mode, budget):
    provider = None
    if mode == "openai":
        from src.explanation_config import ExplanationSettings
        from src.workflows.explanation_provider import OpenAIPresenter

        try:
            provider = OpenAIPresenter(ExplanationSettings.load())
        except Exception as exc:
            raise ProcessingFailure(
                "invalid_provider_configuration", "configuration"
            ) from exc
    try:
        return await ExplanationRunner(provider).run(request, budget=budget)
    finally:
        if provider is not None:
            await provider.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider", choices=["deterministic", "openai"], default="deterministic"
    )
    args = parser.parse_args()
    budget = Budget(attempt_factory=ExplanationAttempt)
    try:
        req = read_request(sys.stdin.buffer)
        budget.remaining("read_request")
    except Exception:
        print('{"error":{"code":"invalid_explanation_request"}}', file=sys.stderr)
        return 2
    try:
        result = asyncio.run(execute(req, args.provider, budget))
        raw = result.model_dump_json()
        if len(raw.encode()) > MAX_BYTES:
            raise ValueError("explanation_output_limit")
        budget.remaining("emit_result")
    except Exception as exc:
        error = {"code": "explanation_failed"}
        if isinstance(exc, ProcessingFailure):
            error.update(reason=exc.code, stage=exc.stage, retryable=exc.retryable)
        print(json.dumps({"error": error}), file=sys.stderr)
        return 1
    print(raw)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
