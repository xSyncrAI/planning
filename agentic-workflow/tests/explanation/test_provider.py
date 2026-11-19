import asyncio
import json

import httpx
import pytest
from openai import AsyncOpenAI

from src.explanation_config import ExplanationSettings
from src.workflows.explanation import ExplanationRunner, projection
from src.workflows.explanation_facts import catalogue
from src.workflows.explanation_provider import OpenAIPresenter
from tests.explanation.helpers import request
from tests.explanation.test_presentation import budget


def settings(**kwargs):
    return ExplanationSettings(
        OPENAI_API_KEY="unit-secret",
        SYNCRAI_EXPLANATION_MODEL="gpt-4.1-mini",
        _env_file=None,
        **kwargs,
    )


def response(ids, *, status="completed", content=None):
    return {
        "id": "resp_test",
        "created_at": 0,
        "object": "response",
        "model": "gpt-4.1-mini-2025-04-14",
        "status": status,
        "output": [
            {
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": content
                if content is not None
                else [
                    {
                        "type": "output_text",
                        "text": json.dumps({"finding_ids": ids}),
                        "annotations": [],
                    }
                ],
            }
        ],
        "usage": {"input_tokens": 100, "output_tokens": 100, "total_tokens": 200},
    }


def run(handler, req=None, config=None):
    req = req or request()

    async def execute():
        client = AsyncOpenAI(
            api_key="unit-secret",
            max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        )
        p = OpenAIPresenter(config or settings(), client=client)
        try:
            return await ExplanationRunner(p).run(req, budget=budget())
        finally:
            await p.close()

    return asyncio.run(execute())


def test_real_sdk_transport_and_actual_metadata():
    calls = []

    def handler(req):
        data = json.loads(req.content)
        calls.append(data)
        assert data["tools"] == [] and data["store"] is False
        assert data["text"]["format"]["strict"] is True
        assert data["max_output_tokens"] == 8192
        facts = json.loads(data["input"])
        assert "unit-secret" not in data["input"]
        assert "content_hash" not in data["input"] and "text_raw" not in data["input"]
        return httpx.Response(
            200, json=response([f["check"]["id"] for f in facts["findings"]])
        )

    r = run(handler)
    assert len(calls) == 1 and r.method == "model_selected"
    assert r.model_version == "gpt-4.1-mini-2025-04-14"
    assert r.prompt_version == "check-presentation-v1"
    assert r.provider_records[0].input_tokens == 100
    assert r.provider_records[0].requested_model == "gpt-4.1-mini"


@pytest.mark.parametrize(
    "kind",
    ["refusal", "incomplete", "schema", "foreign", "quota", "auth", "output_limit"],
)
def test_permanent_provider_failures_do_not_retry(kind):
    calls = []

    def handler(req):
        calls.append(req)
        if kind in {"quota", "auth"}:
            return httpx.Response(
                429 if kind == "quota" else 401,
                json={
                    "error": {
                        "message": "private provider detail",
                        "type": "error",
                        "code": "insufficient_quota",
                    }
                },
            )
        ids = [
            f["check"]["id"]
            for f in json.loads(json.loads(req.content)["input"])["findings"]
        ]
        data = response(ids)
        if kind == "refusal":
            data = response([], content=[{"type": "refusal", "refusal": "private"}])
        if kind == "incomplete":
            data["status"] = "incomplete"
        if kind == "schema":
            data = response(
                [], content=[{"type": "output_text", "text": "{}", "annotations": []}]
            )
        if kind == "foreign":
            data = response(["foreign"])
        if kind == "output_limit":
            data["usage"]["output_tokens"] = 8193
        return httpx.Response(200, json=data)

    r = run(handler)
    assert len(calls) == 1 and r.method == "deterministic_fallback"
    assert r.provider_records and r.warnings
    assert "private" not in r.model_dump_json()


@pytest.mark.parametrize("code", [429, 500, 503])
def test_http_transient_retry(code):
    calls = []

    def handler(req):
        calls.append(req)
        if len(calls) == 1:
            return httpx.Response(
                code,
                json={
                    "error": {
                        "message": "temporary",
                        "type": "server_error",
                        "code": "rate_limit_exceeded",
                    }
                },
            )
        ids = [
            f["check"]["id"]
            for f in json.loads(json.loads(req.content)["input"])["findings"]
        ]
        return httpx.Response(200, json=response(ids))

    r = run(handler)
    assert len(calls) == 2 and len(r.attempts) == 2 and r.method == "model_selected"


def test_config_preflight_and_no_hidden_retries():
    p = OpenAIPresenter(settings())
    assert p.client.max_retries == 0
    asyncio.run(p.close())
    with pytest.raises(ValueError):
        OpenAIPresenter(
            ExplanationSettings(
                OPENAI_API_KEY="", SYNCRAI_EXPLANATION_MODEL="unknown", _env_file=None
            )
        )
    with pytest.raises(ValueError):
        ExplanationSettings(_env_file=None)
    facts, _ = catalogue(request().reconciliation_result, budget())
    p = OpenAIPresenter(settings(SYNCRAI_EXPLANATION_INPUT_TOKENS=1000))
    with pytest.raises(ValueError):
        p.preflight(projection(facts, ()))
    asyncio.run(p.close())


def test_env_precedence(tmp_path, monkeypatch):
    import src.explanation_config as config

    (tmp_path / ".env").write_text(
        "OPENAI_API_KEY=file-secret\nSYNCRAI_EXPLANATION_MODEL=gpt-4.1-mini\n"
    )
    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setenv("SYNCRAI_EXPLANATION_MODEL", "gpt-4.1-mini-2025-04-14")
    monkeypatch.setenv("OPENAI_API_KEY", "process-secret")
    s = ExplanationSettings.load()
    assert s.model == "gpt-4.1-mini-2025-04-14"
    assert s.api_key.get_secret_value() == "process-secret"


def test_records_are_scoped_to_sequential_execution():
    req = request()

    async def execute():
        def handler(http_req):
            ids = [
                f["check"]["id"]
                for f in json.loads(json.loads(http_req.content)["input"])["findings"]
            ]
            return httpx.Response(200, json=response(ids))

        client = AsyncOpenAI(
            api_key="unit-secret",
            max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        )
        provider = OpenAIPresenter(settings(), client=client)
        runner = ExplanationRunner(provider)
        try:
            one = await runner.run(req)
            two = await runner.run(req)
            assert len(one.provider_records) == len(two.provider_records) == 1
            assert len(one.attempts) == len(two.attempts) == 1
        finally:
            await provider.close()

    asyncio.run(execute())
