"""Evidence check for xSyncrAI-070 (not a repo test).

Do legitimate OpenAI-adapter results replay under the expanded 047/048
attribution check? Offline: OpenAI SDK over an httpx mock transport.
Usage (from agentic-workflow/): .venv/bin/python <this file> "$PWD"
"""

import asyncio
import json
import sys

sys.path.insert(0, sys.argv[1])

import httpx  # noqa: E402

from src.contracts.reconciliation import Entry, ReconciliationRequest  # noqa: E402
from src.workflows.extraction_pdf import parse_pdf  # noqa: E402
from src.workflows.matching import MatchingRunner  # noqa: E402
from src.workflows.reconciliation import ReconciliationRunner  # noqa: E402
from tests.extraction.test_anthropic_provider import matching_request  # noqa: E402
from tests.extraction.test_pdf import EXAMPLES, local_parser  # noqa: E402
from tests.extraction.test_provider import run_mock, transport_response  # noqa: E402
from tests.matching.test_extraction_attribution import (  # noqa: E402
    short_first_provider_window,
)

parsed = parse_pdf((EXAMPLES / "classic.pdf").read_bytes())


def handler_for(kind):
    calls = []

    async def handler(req):
        calls.append(req)
        if len(calls) == 1 and kind != "completed":
            if kind == "server":
                return httpx.Response(503, json=dict(error=dict(message="x")))
            if kind == "rate_limit":
                return httpx.Response(
                    429,
                    json=dict(error=dict(message="x")),
                    headers={"retry-after": "0"},
                )
            if kind == "connection":
                raise httpx.ConnectError("x", request=req)
            if kind == "timeout":
                raise httpx.ReadTimeout("x", request=req)
            if kind == "budget_timeout":
                await asyncio.sleep(1)
        return httpx.Response(200, json=transport_response(parsed))

    return handler


def replay(result):
    # run_mock builds its request from tests.extraction.helpers.request(classic pdf)
    from tests.extraction.helpers import request

    req = request((EXAMPLES / "classic.pdf").read_bytes(), "pdf")
    m = matching_request(req, result)
    matched = MatchingRunner(parser=local_parser)(m)
    batch = ReconciliationRequest(
        organization_id=req.identity.organization_id,
        batch_id=req.identity.snapshot_id,
        snapshot_id=req.identity.snapshot_id,
        batch_context_version=req.identity.batch_context_version,
        registry_complete=True,
        entries=(Entry(matching_request=m, matching_result=matched),),
    )
    ReconciliationRunner(parser=local_parser)(batch)


rows = []
for kind in (
    "completed",
    "server",
    "rate_limit",
    "connection",
    "timeout",
    "budget_timeout",
):
    if kind == "budget_timeout":
        with short_first_provider_window():
            result = asyncio.run(run_mock(handler_for(kind)))
    else:
        result = asyncio.run(run_mock(handler_for(kind)))
    pairs = [
        (a.outcome, r.status)
        for a, r in zip(result.attempts, result.provider_records, strict=True)
    ]
    try:
        replay(result)
        ok = True
    except Exception as e:
        ok = f"REJECTED {type(e).__name__}: {e}"
    rows.append(dict(history=kind, pairs=pairs, replay_047_048=ok))
print(json.dumps(rows, indent=1))
