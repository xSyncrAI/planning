"""Linux-only v3 graph/IPC policy probe. No database or model credentials."""

import asyncio
import socket
import sys

from src.contracts.business_v3 import BusinessSubmissionV3
from src.durable_isolation import isolate
from src.matching_session import nonparticipating  # noqa: F401
from src.workflows.business_pipeline import BusinessPipeline
from src.workflows.matching_tools import EvidenceTools  # noqa: F401


def blocked_read():
    try:
        with open("/run/secrets/workflow_runtime"):
            raise AssertionError("secret mount readable")
    except PermissionError:
        return True


async def probe(request):
    pipeline = BusinessPipeline()
    await asyncio.to_thread(lambda: None)
    isolate()
    assert blocked_read()
    assert await asyncio.to_thread(blocked_read)
    try:
        socket.socket()
        raise AssertionError("network socket permitted")
    except PermissionError:
        pass
    result = await pipeline.run(request)
    assert result.provider_attempts == 0
    assert all(r.state in {"unavailable", "not_needed"} for r in result.investigations)
    print("PASS Linux TSYNC secret/file/network denial and real v3 deterministic graph")


if __name__ == "__main__":
    request = BusinessSubmissionV3.model_validate_json(sys.stdin.read())
    asyncio.run(probe(request))
