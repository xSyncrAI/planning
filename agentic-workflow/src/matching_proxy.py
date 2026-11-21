"""Child-side bounded IPC proxy. No provider key, SDK client or database access."""

import asyncio
import json
import sys

from src.contracts.business_transport import canonical
from src.contracts.business_v3 import MatchingInvestigation
from src.matching_session import FAILURES
from src.workflows.business_budget import ProcessingFailure, TransientError
from src.workflows.matching_provider import MatchingAgent

MAX_FRAME = 1024 * 1024


class MatchingProxy:
    def __init__(self, exchange=None):
        self.exchange = exchange or self.pipe
        self.dispatches = 0
        self.case_id = None

    async def pipe(self, message):
        raw = canonical(message).encode()
        if len(raw) > MAX_FRAME:
            raise ValueError("matching_protocol_capacity")
        sys.stdout.buffer.write(raw + b"\n")
        sys.stdout.buffer.flush()
        response = await asyncio.to_thread(sys.stdin.buffer.readline, MAX_FRAME + 1)
        if not response.endswith(b"\n") or len(response) > MAX_FRAME:
            raise ValueError("matching_protocol_response_capacity")
        return json.loads(response)

    async def invoke(self, config, history, ordinal, timeout):
        response = await self.exchange(
            dict(
                kind="matching_call",
                case_id=self.case_id,
                history=history,
                ordinal=ordinal,
                timeout_seconds=timeout,
            )
        )
        self.dispatches = response["dispatches"]
        if response["kind"] == "error":
            if response["retryable"]:
                raise TransientError(response["code"], response.get("retry_after", 0))
            raise ValueError(response["code"])
        if response["kind"] != "response":
            raise ValueError("matching_protocol_response_kind")
        return response["response"]

    async def __call__(self, tools, envelope, budget):
        self.case_id = tools.identity.case_id
        response = await self.exchange(
            dict(
                kind="matching_begin",
                case_id=self.case_id,
                view_fingerprint=tools.fingerprint,
            )
        )
        self.dispatches = response["dispatches"]
        if response["kind"] == "record":
            return MatchingInvestigation.model_validate_json(
                canonical(response["record"])
            )
        if response["kind"] != "started":
            raise ValueError("matching_protocol_response_kind")
        decisions = []
        failure = None
        try:
            decisions = await MatchingAgent(self).run(
                tools, envelope.request.configuration.matching, budget
            )
        except ProcessingFailure as exc:
            failure = exc.code
        except ValueError as exc:
            failure = str(exc) if str(exc) in FAILURES else "matching_invalid_response"
        budget.remaining("matching_complete")
        response = await self.exchange(
            dict(
                kind="matching_complete",
                case_id=self.case_id,
                decisions=[d.model_dump(mode="json") for d in decisions],
                tools=[t.model_dump(mode="json") for t in tools.calls],
                failure_code=failure,
            )
        )
        self.dispatches = response["dispatches"]
        if response["kind"] != "record":
            raise ValueError("matching_protocol_response_kind")
        return MatchingInvestigation.model_validate_json(canonical(response["record"]))
