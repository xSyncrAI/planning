"""Acceptance-only SDK injection. Normal deployment cannot enable this by env."""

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


async def handler(request):
    if Path("/tmp/extraction-offline-outage").exists():
        return httpx.Response(
            503, json={"error": {"message": "injected offline outage"}}
        )
    if Path("/tmp/extraction-offline-indeterminate").exists():
        Path("/tmp/extraction-offline-dispatched").touch()
        await asyncio.sleep(120)
    body = json.loads(request.content)
    assert body["tools"] == [] and body["store"] is False
    data = json.loads(body["input"])
    fields = [
        dict(
            field_path=path,
            raw=" ".join(r["text"] for r in data["regions"] if r["field_path"] == path)
            or None,
            uncertain=False,
            spans=[
                dict(region=r["region"], start=0, end=len(r["text"]))
                for r in data["regions"]
                if r["field_path"] == path
            ],
        )
        for path in data["field_paths"]
    ]
    output = [
        dict(
            id="msg_offline",
            type="message",
            role="assistant",
            status="completed",
            content=[
                dict(
                    type="output_text",
                    text=canonical(dict(fields=fields)),
                    annotations=[],
                )
            ],
        )
    ]
    return httpx.Response(
        200,
        json=dict(
            id="resp_offline",
            created_at=0,
            object="response",
            model=body["model"],
            status="completed",
            output=output,
            usage=dict(input_tokens=200, output_tokens=100, total_tokens=300),
        ),
    )


async def run():
    settings = Settings()
    assert settings.business_enabled and settings.extraction_enabled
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
                extraction_enabled=True,
                extraction_api_key="offline-acceptance-only",
                extraction_allowed_models=["gpt-4.1-mini-2025-04-14"],
                extraction_client=client,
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
