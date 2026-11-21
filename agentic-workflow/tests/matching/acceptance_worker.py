"""Offline acceptance-only worker. Explicit SDK mock injection; never a live run.

Mounted only by scripts.verify_matching_workspace's disposable offline harness.
Normal worker entrypoints cannot enable this through an environment setting.
"""

import asyncio
import json
import signal
from pathlib import Path

import httpx
from openai import AsyncOpenAI

from src.config import Settings
from src.contracts.business_transport import canonical
from src.durable_config import database_file
from src.durable_store import DurableStore
from src.durable_worker import Worker


def completion(output):
    return dict(
        id="resp_offline_acceptance",
        created_at=0,
        object="response",
        model="offline-test-model",
        status="completed",
        output=output,
        usage=dict(input_tokens=200, output_tokens=100, total_tokens=300),
    )


def tool(name, arguments, call):
    return dict(
        type="function_call",
        id="fc_" + call,
        call_id=call,
        name=name,
        arguments=canonical(arguments),
        status="completed",
    )


def handler(request):
    if Path("/tmp/matching-offline-outage").exists():
        return httpx.Response(
            503, json={"error": {"message": "offline acceptance outage"}}
        )
    body = json.loads(request.content)
    assert body["model"] == "offline-test-model"
    history = body["input"]
    summary = json.loads(history[0]["content"])
    relation = next(
        (r for r in summary["unresolved"] if r["relation"] == "supplier"),
        summary["unresolved"][0],
    )
    args = dict(relation=relation["relation"], source_id=relation["source_id"])
    outputs = [m for m in history if m.get("type") == "function_call_output"]
    if not outputs:
        output = [tool("list_match_candidates", args, "list-1")]
    else:
        detail = json.loads(outputs[-1]["output"])
        if "candidate_ids" in detail and detail["candidate_ids"]:
            output = [
                tool(
                    "inspect_candidate_evidence",
                    dict(**args, candidate_id=detail["candidate_ids"][0]),
                    "inspect-1",
                )
            ]
        else:
            source = next(
                (
                    (key, c)
                    for key, c in summary["source_evidence"].items()
                    if c["location"].get("column") == "supplier_name"
                    and c["text_raw"].strip()
                ),
                None,
            )
            candidate = next(
                (
                    (key, c)
                    for key, c in detail.get("evidence", {}).items()
                    if c["location"].get("column") == "supplier_name"
                    and c["text_raw"].strip()
                ),
                None,
            )
            supported = (
                source
                and candidate
                and source[1]["text_raw"] == candidate[1]["text_raw"]
            )
            decisions = []
            for unresolved in summary["unresolved"]:
                suggest = bool(
                    supported
                    and unresolved == relation
                    and unresolved["relation"] == "supplier"
                )
                decisions.append(
                    dict(
                        relation=unresolved["relation"],
                        source=unresolved["source_id"],
                        target_id=detail["candidate_id"] if suggest else None,
                        disposition="suggestion" if suggest else "abstention",
                        citation_ids=[source[0], candidate[0]] if suggest else [],
                        hypothesis="possible_supplier_alias"
                        if suggest
                        else "insufficient_evidence",
                        uncertainty="unconfirmed"
                        if suggest
                        else "insufficient_evidence",
                    )
                )
            output = [
                dict(
                    id="msg_offline_acceptance",
                    type="message",
                    role="assistant",
                    status="completed",
                    content=[
                        dict(
                            type="output_text",
                            text=canonical(dict(decisions=decisions)),
                            annotations=[],
                        )
                    ],
                )
            ]
    return httpx.Response(200, json=completion(output))


async def run():
    settings = Settings()
    assert settings.matching_enabled and settings.business_enabled
    store = DurableStore(database_file(settings.database_file))
    try:
        async with AsyncOpenAI(
            api_key="offline-acceptance-only",
            max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        ) as client:
            worker = Worker(
                store,
                business_enabled=True,
                matching_enabled=True,
                matching_api_key="offline-acceptance-only",
                matching_allowed_models=["offline-test-model"],
                matching_client=client,
                heartbeat_seconds=1,
            )
            loop = asyncio.get_running_loop()
            for signum in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(signum, worker.stopping.set)
            await worker.run()
    finally:
        store.close()


if __name__ == "__main__":
    asyncio.run(run())
