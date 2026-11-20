"""xSyncrAI-070 in-container Anthropic SDK mock probe (evidence tooling, not runtime).

Run in the rebuilt extraction image with `--network none`; see README.md in this
directory for the exact command. It uses the image's installed anthropic SDK over an
httpx2 mock transport. Only the transport is injected, so every client constructor
argument is the adapter's own. PDFs are parsed by the real isolated Linux parser child.
It requires a canary ANTHROPIC_API_KEY and OPENAI_API_KEY in the container environment
and makes no provider request: the final check confirms that the unmocked client
cannot reach any network.
"""

import asyncio
import json
import os
import socket
import sys
from pathlib import Path

sys.path.insert(0, "/app")

import anthropic  # noqa: E402
import httpx2  # noqa: E402

import src.workflows.extraction_anthropic as module  # noqa: E402
from src.contracts.extraction import ExtractionRequest  # noqa: E402
from src.contracts.matching import Completeness, MatchingRequest  # noqa: E402
from src.contracts.reconciliation import Entry, ReconciliationRequest  # noqa: E402
from src.extraction_config import AnthropicExtractionSettings  # noqa: E402
from src.workflows import extraction_parser  # noqa: E402
from src.workflows.business_budget import ProcessingFailure  # noqa: E402
from src.workflows.extraction import ExtractionRunner  # noqa: E402
from src.workflows.extraction_anthropic import (  # noqa: E402
    BASE_URL,
    AnthropicExtractor,
    anthropic_wire_schema,
)
from src.workflows.extraction_provider import PROMPT, OpenAIExtractor  # noqa: E402
from src.workflows.extraction_scripted import ScriptedExtractor  # noqa: E402
from src.workflows.matching import MatchingRunner  # noqa: E402
from src.workflows.reconciliation import ReconciliationRunner  # noqa: E402

EXAMPLES = Path("/app/examples/extraction")
NAMES = ("classic", "variant", "five-missing-tax")
KEY = os.environ["ANTHROPIC_API_KEY"]
OTHER = os.environ["OPENAI_API_KEY"]
assert KEY.startswith("canary-") and OTHER.startswith("canary-")
MODEL = "claude-opus-5-5"


def network_disabled():
    try:
        socket.getaddrinfo("api.anthropic.com", 443)
    except OSError:
        pass
    else:
        raise AssertionError("DNS resolution available")
    s = socket.socket()
    s.settimeout(2)
    try:
        s.connect(("192.0.2.1", 443))  # TEST-NET-1, never a provider address
    except OSError:
        pass
    else:
        raise AssertionError("outbound connection available")
    finally:
        s.close()
    return True


children = []
real_create = asyncio.create_subprocess_exec


async def track(*args, **kwargs):
    env = kwargs["env"]
    assert set(env) == {"LANG", "PYTHONDONTWRITEBYTECODE"}, sorted(env)
    blob = json.dumps([list(map(str, args)), env])
    assert KEY not in blob and OTHER not in blob
    process = await real_create(*args, **kwargs)
    children.append(process)
    return process


extraction_parser.asyncio.create_subprocess_exec = track


def wire_fields(parsed):
    fields = []
    for path in parsed["field_paths"]:
        regions = [r for r in parsed["regions"] if r["field_path"] == path]
        fields.append(
            dict(
                field_path=path,
                raw=" ".join(r["text"] for r in regions) if regions else None,
                uncertain=False,
                spans=[
                    dict(region=r["region"], start=0, end=len(r["text"]))
                    for r in regions
                ],
            )
        )
    return fields


def ok_response(parsed):
    body = dict(
        id="msg_probe",
        type="message",
        role="assistant",
        model=MODEL,
        content=[
            dict(type="thinking", thinking="", signature="sig"),
            dict(type="text", text=json.dumps(dict(fields=wire_fields(parsed)))),
        ],
        stop_reason="end_turn",
        stop_sequence=None,
        usage=dict(input_tokens=500, output_tokens=100),
    )
    return httpx2.Response(200, json=body)


class Recorder:
    def __init__(self, handler):
        self.handler, self.kwargs, self.requests = handler, None, []

    def __call__(self, **kwargs):
        self.kwargs = dict(kwargs)

        def handle(req):
            self.requests.append(req)
            return self.handler(req)

        return anthropic.AsyncAnthropic(
            **kwargs,
            http_client=anthropic.DefaultAsyncHttpxClient(
                transport=httpx2.MockTransport(handle)
            ),
        )


def check_wire(req, parsed):
    assert req.method == "POST" and str(req.url) == BASE_URL + "/v1/messages"
    body = json.loads(req.content)
    assert set(body) == {"model", "max_tokens", "system", "messages", "output_config"}
    assert body["model"] == MODEL and body["system"] == PROMPT
    assert body["messages"] == [
        dict(role="user", content=OpenAIExtractor.payload(None, parsed))
    ]
    assert body["output_config"] == dict(
        format=dict(type="json_schema", schema=anthropic_wire_schema()), effort="low"
    )
    headers = {k.lower(): v for k, v in req.headers.items()}
    assert not any(k.startswith("anthropic-beta") for k in headers)
    # SDK 2.10.0 sends the API key as `Authorization: Bearer <key>` (see its
    # `_api_key_auth`); exactly one header may carry it, never the other key.
    carrying = [k for k, v in headers.items() if KEY in v]
    assert carrying == ["authorization"], carrying
    assert headers["authorization"] == f"Bearer {KEY}"
    assert not any(OTHER in v for v in headers.values())
    raw = req.content.decode()
    assert "%PDF" not in raw and KEY not in raw and OTHER not in raw
    return carrying[0]


def matching_request(req, result):
    return MatchingRequest(
        extraction_request=req,
        extraction_result=result,
        context=Completeness(
            identity=req.identity,
            batch_id=req.identity.snapshot_id,
            suppliers=False,
            purchase_orders=False,
            receipts=False,
        ),
        bindings=(),
    )


async def replay(req, result):
    matching = matching_request(req, result)
    matched = await MatchingRunner().run(matching)
    batch = ReconciliationRequest(
        organization_id=req.identity.organization_id,
        batch_id=req.identity.snapshot_id,
        snapshot_id=req.identity.snapshot_id,
        batch_context_version=req.identity.batch_context_version,
        registry_complete=True,
        entries=(Entry(matching_request=matching, matching_result=matched),),
    )
    reconciled = await ReconciliationRunner().run(batch)
    assert not reconciled.attempts and not reconciled.production_eligible
    return matched, reconciled


def without_method(result):
    return [
        {k: v for k, v in f.items() if k != "method"}
        for f in json.loads(result.model_dump_json())["fields"]
    ]


async def run_mocked(name, handler):
    recorder = Recorder(handler)
    module.AsyncAnthropic = recorder
    extractor = AnthropicExtractor(AnthropicExtractionSettings.load())
    try:
        req = ExtractionRequest.model_validate_json(
            (EXAMPLES / f"{name}-request.json").read_bytes()
        )
        return req, await ExtractionRunner(extractor).run(req), recorder
    finally:
        await extractor.close()


async def main():
    report = dict(platform=sys.platform, uid=os.getuid(), sdk=anthropic.__version__)
    report["network_disabled"] = network_disabled()
    settings = AnthropicExtractionSettings.load()
    assert settings.model == MODEL and settings.api_key.get_secret_value() == KEY
    blobs = []
    documents = []
    for name in NAMES:
        parsed = await extraction_parser.parse(
            (EXAMPLES / f"{name}.pdf").read_bytes(), 15
        )
        req, result, rec = await run_mocked(name, lambda r, p=parsed: ok_response(p))
        assert rec.kwargs == dict(
            api_key=KEY, base_url=BASE_URL, max_retries=0, timeout=30
        )
        assert len(rec.requests) == 1
        report["credential_header"] = check_wire(rec.requests[0], parsed)
        assert {f.method for f in result.fields} == {"anthropic"}
        assert [(a.provider, a.outcome) for a in result.attempts] == [
            ("anthropic", "completed")
        ]
        [record] = result.provider_records
        assert (record.requested_model, record.returned_model, record.status) == (
            MODEL,
            MODEL,
            "completed",
        )
        assert bool(result.blockers) == (name == "five-missing-tax")
        stub = await ExtractionRunner(ScriptedExtractor()).run(req)
        assert without_method(result) == without_method(stub)
        assert result.blockers == stub.blockers
        matched, reconciled = await replay(req, result)
        tampered = json.loads(matching_request(req, result).model_dump_json())
        tampered["extraction_result"]["attempts"][0]["provider"] = "openai"
        try:
            await MatchingRunner().run(
                MatchingRequest.model_validate_json(json.dumps(tampered))
            )
        except ProcessingFailure:
            rejected = True
        else:
            raise AssertionError("tampered attribution replayed")
        blobs += [result.model_dump_json(), matched.model_dump_json()]
        blobs.append(reconciled.model_dump_json())
        documents.append(
            dict(
                document=name,
                requests=1,
                fields=len(result.fields),
                parity_with_scripted=True,
                replay_047_048=True,
                tampering_rejected=rejected,
            )
        )
    report["documents"] = documents

    # One graph-owned retry after a 529, inside the container.
    calls = []
    parsed = await extraction_parser.parse((EXAMPLES / "classic.pdf").read_bytes(), 15)

    def flaky(r):
        calls.append(r)
        if len(calls) == 1:
            return httpx2.Response(
                529, json=dict(type="error", error=dict(type="overloaded_error"))
            )
        return ok_response(parsed)

    req, result, rec = await run_mocked("classic", flaky)
    assert len(rec.requests) == 2
    assert [
        (a.outcome, r.status)
        for a, r in zip(result.attempts, result.provider_records, strict=True)
    ] == [("server", "server"), ("completed", "completed")]
    await replay(req, result)
    blobs.append(result.model_dump_json())
    report["retry_529_then_completed_replays"] = True

    # Unmocked client: the real SDK transport cannot leave the container.
    module.AsyncAnthropic = anthropic.AsyncAnthropic
    extractor = AnthropicExtractor(AnthropicExtractionSettings.load())
    req = ExtractionRequest.model_validate_json(
        (EXAMPLES / "classic-request.json").read_bytes()
    )
    try:
        await ExtractionRunner(extractor).run(req)
    except ProcessingFailure as e:
        code = e.code
        outcomes = [a.outcome for a in e.attempts]
    else:
        raise AssertionError("unmocked request completed")
    finally:
        await extractor.close()
    statuses = [r.status for r in extractor.records]
    assert code == "provider_unavailable", code
    assert outcomes == ["connection", "connection"], outcomes
    assert statuses == ["connection", "connection"], statuses
    blobs.append(json.dumps([code, outcomes, statuses]))
    report["unmocked"] = dict(code=code, attempts=outcomes, records=statuses)

    assert children and all(p.returncode is not None for p in children)
    report["parser_children"] = len(children)
    report["parser_env_scrubbed"] = True
    joined = "\n".join(blobs)
    assert KEY not in joined and OTHER not in joined
    report["canaries_absent"] = True
    out = json.dumps(report)
    assert KEY not in out and OTHER not in out
    print(out)


if __name__ == "__main__":
    asyncio.run(main())
