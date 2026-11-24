"""Real broker/proxy boundary with SDK mocks; no network or paid calls."""

import asyncio
from uuid import uuid4

import httpx
import pytest
from openai import APIConnectionError

from src.extraction_proxy import ExtractionProxy
from tests.extraction.broker_fixtures import fixture, response, setup


def test_proxy_broker_records_before_reply_and_reuses_success():
    async def run():
        envelope, source, store, client, broker = setup()
        proxy = ExtractionProxy(exchange=broker.handle)
        result = await proxy(envelope, source)
        assert result.state == "completed" and proxy.dispatches == 1
        assert store.events == [
            "pdf_claim",
            "pdf_reserve",
            "pdf_record",
            "pdf_complete",
        ]
        call = result.calls[0]
        assert (
            call.input_tokens == 100
            and 0 < call.timeout_seconds <= 30
            and call.latency_seconds >= 0
        )
        assert await proxy(envelope, source) == result
        # Restarted supervisor verifies and reuses the durable terminal record.
        broker.finished.clear()
        assert await proxy(envelope, source) == result
        assert client.responses.create.await_count == 1 and store.reservations == 1
        payload = client.responses.create.call_args.kwargs
        assert payload["tools"] == [] and payload["store"] is False

    asyncio.run(run())


def test_known_transient_has_exactly_one_retry():
    async def run():
        _, source = fixture()
        error = APIConnectionError(
            request=httpx.Request("POST", "https://example.invalid")
        )
        envelope, source, store, client, broker = setup([error, response(source)])
        result = await ExtractionProxy(exchange=broker.handle)(envelope, source)
        assert [c.outcome for c in result.calls] == ["connection", "completed"]
        assert store.reservations == client.responses.create.await_count == 2

    asyncio.run(run())


def test_exhausted_transient_is_terminal_for_same_generation():
    async def run():
        error = APIConnectionError(
            request=httpx.Request("POST", "https://example.invalid")
        )
        envelope, source, store, client, broker = setup([error, error])
        proxy = ExtractionProxy(exchange=broker.handle)
        result = await proxy(envelope, source)
        assert result.state == "transient_failed" and len(result.calls) == 2
        broker.finished.clear()
        assert await proxy(envelope, source) == result
        assert client.responses.create.await_count == 2

    asyncio.run(run())


def test_saved_proposal_is_completed_after_crash_without_redispatch():
    async def run():
        envelope, source, store, client, broker = setup()
        # Emulate a crash after pdf_record and before pdf_complete.
        original = store.extraction

        def crash(function, job, **params):
            if function == "pdf_complete":
                raise RuntimeError("synthetic crash")
            return original(function, job, **params)

        store.extraction = crash
        with pytest.raises(RuntimeError):
            await broker.handle(
                dict(
                    kind="extraction_document",
                    document_id=str(source.document_id),
                    preparation_fingerprint=source.preparation_fingerprint,
                )
            )
        assert store.result is None and store.calls[0]["fields"]
        store.extraction = original
        result = await ExtractionProxy(exchange=broker.handle)(envelope, source)
        assert result.state == "completed" and client.responses.create.await_count == 1

    asyncio.run(run())


def test_lease_loss_after_dispatch_cannot_publish_or_retry():
    async def run():
        envelope, source, store, client, broker = setup()

        async def lose(**kw):
            store.lost = True
            return response(source)

        client.responses.create.side_effect = lose
        with pytest.raises(ValueError, match="extraction_lost_lease"):
            await ExtractionProxy(exchange=broker.handle)(envelope, source)
        assert (
            store.result is None
            and store.reservations == 1
            and store.calls[0]["record"] is None
        )

    asyncio.run(run())


def test_cancellation_retains_unknown_reservation():
    async def run():
        envelope, source, store, client, broker = setup()
        dispatched = asyncio.Event()

        async def hang(**kw):
            dispatched.set()
            await asyncio.Future()

        client.responses.create.side_effect = hang
        task = asyncio.create_task(
            ExtractionProxy(exchange=broker.handle)(envelope, source)
        )
        await dispatched.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert (
            store.reservations == 1
            and store.calls[0]["record"] is None
            and store.result is None
        )

    asyncio.run(run())


@pytest.mark.parametrize("change", ["hash", "foreign", "extra", "oversize"])
def test_protocol_rejects_untrusted_child_inputs_before_dispatch(change):
    async def run():
        _, source, store, client, broker = setup()
        message = dict(
            kind="extraction_document",
            document_id=str(source.document_id),
            preparation_fingerprint=source.preparation_fingerprint,
        )
        if change == "hash":
            message["preparation_fingerprint"] = "0" * 64
        elif change == "foreign":
            message["document_id"] = str(uuid4())
        elif change == "extra":
            message["regions"] = []
        else:
            message["x"] = "x" * (1024 * 1024)
        with pytest.raises(ValueError):
            await broker.handle(message)
        assert not store.events and client.responses.create.await_count == 0

    asyncio.run(run())


def test_independent_preparation_mismatch_never_reserves():
    async def run():
        envelope, source, store, client, broker = setup()
        broker.parser.return_value["layout"] = "forged"
        with pytest.raises(ValueError, match="preparation_mismatch"):
            await ExtractionProxy(exchange=broker.handle)(envelope, source)
        assert not store.events and client.responses.create.await_count == 0

    asyncio.run(run())
