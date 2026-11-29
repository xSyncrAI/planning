"""Evaluator HTTP diagnostics remain private; no live requests."""

import pytest
from synthetic.evaluation import EvaluationError
from synthetic.evaluation.runner import OwnerClient


def test_read_error_details_are_private_and_console_code_is_redacted(tmp_path):
    import httpx
    from synthetic.evaluation.private import PrivateStore

    store = PrivateStore(tmp_path / "run", create=True)
    client = OwnerClient("http://127.0.0.1:1", "http://127.0.0.1:2", store=store)
    client.client.close()
    client.client = httpx.Client(
        base_url="http://127.0.0.1:1",
        transport=httpx.MockTransport(
            lambda _: httpx.Response(404, text="private source text")
        ),
    )
    with pytest.raises(EvaluationError, match="application_read_failed_404") as error:
        client.get("/api/v1/private/opaque")
    assert "private source" not in str(error.value)
    records = list(store.root.glob("application-read-error-*.json"))
    assert (
        len(records) == 3
        and store.read(records[0].name)["body"] == "private source text"
    )
    client.close()


def test_read_retries_preserve_url_and_stop_on_authority_denial(
    monkeypatch,
):
    import httpx

    monkeypatch.setattr("time.sleep", lambda _: None)
    for code, expected_calls in [(404, 2), (503, 2), (403, 1)]:
        calls = []

        def respond(request, code=code, calls=calls):
            calls.append(str(request.url))
            return httpx.Response(code if len(calls) == 1 else 200, json={"ok": True})

        client = OwnerClient("http://127.0.0.1:1", "http://127.0.0.1:2")
        client.client.close()
        client.client = httpx.Client(
            base_url=client.api, transport=httpx.MockTransport(respond)
        )
        if code == 403:
            with pytest.raises(EvaluationError, match="application_read_failed_403"):
                client.get("/api/v1/frozen/read")
        else:
            assert client.get("/api/v1/frozen/read") == {"ok": True}
        assert len(calls) == expected_calls and len(set(calls)) == 1
        client.close()
