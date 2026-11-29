"""064 harness worker. SDK mocking and fault files exist only in this mounted bootstrap."""

import asyncio
import importlib.util
import json
import sys
from pathlib import Path

import httpx

FAULT = Path("/tmp/evaluation-fault")
CONTROL = Path("/tmp/evaluation-controlled.json")


def fault_response():
    if not FAULT.exists():
        return None
    mode = FAULT.read_text().strip()
    if mode == "transient":
        FAULT.unlink()
    if mode in {"transient", "exhausted"}:
        return httpx.Response(
            503, json={"error": {"message": "injected evaluator outage"}}
        )
    return None


def observed_factory(original, offline=False):
    class ObservedWorker(original):
        def __init__(self, *args, **kwargs):
            kwargs["command"] = [
                sys.executable,
                "-I",
                "-c",
                "import sys;sys.path.insert(0,'/app');import src.evaluation_child",
            ]
            self.owned_client = None
            if not offline and kwargs.get("extraction_enabled"):
                from openai import AsyncOpenAI

                class FaultTransport(httpx.AsyncBaseTransport):
                    def __init__(self):
                        self.live = httpx.AsyncHTTPTransport()

                    async def handle_async_request(self, request):
                        return fault_response() or await self.live.handle_async_request(
                            request
                        )

                    async def aclose(self):
                        await self.live.aclose()

                self.owned_client = AsyncOpenAI(
                    api_key=kwargs["extraction_api_key"],
                    max_retries=0,
                    http_client=httpx.AsyncClient(transport=FaultTransport()),
                )
                kwargs["extraction_client"] = self.owned_client
            super().__init__(*args, **kwargs)

        async def run(self):
            try:
                return await super().run()
            finally:
                if self.owned_client:
                    await self.owned_client.close()

    return ObservedWorker


if "--offline" in sys.argv:
    spec = importlib.util.spec_from_file_location(
        "offline_adapter", "/app/extraction_acceptance_worker.py"
    )
    adapter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(adapter)
    original_handler = adapter.handler

    async def handler(request):
        fault = fault_response()
        if fault:
            return fault
        response = await original_handler(request)
        if CONTROL.exists() and response.status_code == 200:
            supplied = json.loads(CONTROL.read_text())
            body = response.json()
            content = body["output"][0]["content"][0]
            output = json.loads(content["text"])
            source = json.loads(json.loads(request.content)["input"])
            invoice = " ".join(
                r["text"]
                for r in source["regions"]
                if r["field_path"] == "header.invoice_number"
            )
            matching = [p for p in supplied if p["selector"] == invoice]
            if len(matching) != 1:
                raise ValueError("controlled_document_selector_mismatch")
            for field in output["fields"]:
                if field["field_path"] in matching[0]["replacements"]:
                    field["raw"] = matching[0]["replacements"][field["field_path"]]
            content["text"] = json.dumps(output)
            return httpx.Response(200, json=body)
        return response

    adapter.handler = handler
    adapter.Worker = observed_factory(adapter.Worker, offline=True)
    asyncio.run(adapter.run())
else:
    from src import durable_worker

    durable_worker.Worker = observed_factory(durable_worker.Worker)
    raise SystemExit(durable_worker.main())
