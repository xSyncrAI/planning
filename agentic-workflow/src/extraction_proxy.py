"""Bounded child IPC for durable extraction; no provider or database imports."""

import asyncio
import json
import sys

from src.contracts.business_transport import canonical
from src.extraction_session import verify_record

MAX_FRAME = 1024 * 1024


class ExtractionProxy:
    def __init__(self, exchange=None):
        self.exchange = exchange or self.pipe
        self.dispatches = 0

    async def pipe(self, message):
        raw = canonical(message).encode()
        if len(raw) > MAX_FRAME:
            raise ValueError("extraction_protocol_capacity")
        sys.stdout.buffer.write(raw + b"\n")
        sys.stdout.buffer.flush()
        response = await asyncio.to_thread(sys.stdin.buffer.readline, MAX_FRAME + 1)
        if not response.endswith(b"\n") or len(response) > MAX_FRAME:
            raise ValueError("extraction_protocol_response_capacity")
        return json.loads(response)

    async def __call__(self, envelope, source):
        response = await self.exchange(
            dict(
                kind="extraction_document",
                document_id=str(source.document_id),
                preparation_fingerprint=source.preparation_fingerprint,
            )
        )
        if (
            response.get("kind") != "record"
            or type(response.get("dispatches")) is not int
            or not 0 <= response["dispatches"] <= 6
        ):
            raise ValueError("extraction_protocol_response")
        self.dispatches = response["dispatches"]
        return verify_record(envelope, source, response["record"])
