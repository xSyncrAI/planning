"""Offline SDK fixture generation only; never imported by runtime services."""

import asyncio
import json
from pathlib import Path

import httpx

from src.contracts.business_transport import canonical
from tests.matching.test_agent import function, message, response
from tests.matching.test_broker import Ledger, execute, final, request


def generate():
    root = Path(__file__).resolve().parents[3] / "backend/tests/integration"
    for clean in (False, True):
        req = request(not clean)
        count = 0

        def handler(wire):
            nonlocal count
            count += 1
            body = json.loads(wire.content)
            summary = json.loads(body["input"][0]["content"])
            args = dict(relation="supplier", source_id="invoice")
            if count == 1:
                output = [function("list_match_candidates", args, "list-1")]
            elif count == 2:
                target = json.loads(body["input"][-1]["output"])["candidate_ids"][0]
                output = [
                    function(
                        "inspect_candidate_evidence",
                        dict(**args, candidate_id=target),
                        "inspect-1",
                    )
                ]
            else:
                detail = json.loads(body["input"][-1]["output"])
                output = [
                    message(
                        final(
                            summary,
                            detail["candidate_id"],
                            [
                                next(
                                    k
                                    for k, c in summary["source_evidence"].items()
                                    if c["location"].get("column") == "supplier_name"
                                ),
                                next(
                                    k
                                    for k, c in detail["evidence"].items()
                                    if c["location"].get("column") == "supplier_name"
                                ),
                            ],
                        )
                    )
                ]
            return httpx.Response(200, json=response(output))

        result, _ = asyncio.run(execute(req, Ledger(), handler))
        prefix = "matching-exact" if clean else "matching-alias"
        for suffix, value in (("envelope", req), ("result", result)):
            (root / (prefix + "-" + suffix + ".json")).write_text(
                canonical(value) + "\n"
            )
    print("PASS generated offline v3 producer fixtures")


if __name__ == "__main__":
    generate()
