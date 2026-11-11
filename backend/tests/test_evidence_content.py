import asyncio
import hashlib
import time
from contextlib import closing, contextmanager
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src import evidence_content as content
from src.apis import create_app
from src.authorization import AccessDenied
from src.config import Settings
from src.intake_storage import FILE_LIMIT, AttemptFiles


class Connection:
    def __init__(self, row):
        self.row = row

    def execute(self, *args):
        return self

    def mappings(self):
        return self

    def first(self):
        return self.row


def row_for(payload=b"synthetic", **changes):
    return dict(
        id=uuid4(),
        filename="source.txt",
        byte_count=len(payload),
        content_hash=hashlib.sha256(payload).hexdigest(),
        validated_hash=hashlib.sha256(payload).hexdigest(),
        state="validated",
        validation_state="succeeded",
        admission_state="admitted",
        policy_version="evidence-v1",
        detected_profile="txt",
        **changes,
    )


def test_missing_and_validation_denial_before_open(monkeypatch):
    opened = Mock(side_effect=AssertionError("must not open"))
    monkeypatch.setattr(content, "validated_reader", opened)
    for row, status in [
        (None, 404),
        *[
            (dict(row_for(), **change), 409)
            for change in (
                {"state": "staged"},
                {"state": "quarantined"},
                {"state": "failed"},
                {"validation_state": "running"},
                {"validation_state": "failed"},
                {"admission_state": "receiving"},
                {"policy_version": "obsolete"},
                {"validated_hash": "a" * 64},
                {"detected_profile": "html"},
            )
        ],
    ]:
        with pytest.raises(AccessDenied) as exc:
            content.prepare(
                Connection(row),
                SimpleNamespace(organization_id=uuid4()),
                "/private",
                uuid4(),
                time.monotonic() + 30,
            )
        assert exc.value.status == status
    opened.assert_not_called()


@pytest.mark.parametrize("size", [1, 65536, FILE_LIMIT])
def test_snapshot_original_and_no_live_reader(tmp_path, size):
    payload = b"x" * size
    row = row_for(payload)
    attempt = str(uuid4())
    with closing(AttemptFiles(str(tmp_path.resolve()), attempt)) as files:
        files.start("source.txt", "text/plain")
        files.write(payload)
        files.end()
        item = files.files[0]
        row["storage_key"] = (
            item["storage_key"]
            if "storage_key" in item
            else f"owner-intake/v1/{attempt}/{item['id']}"
        )
    body, _ = content.prepare(
        Connection(row),
        SimpleNamespace(organization_id=uuid4()),
        str(tmp_path.resolve()),
        row["id"],
        time.monotonic() + 30,
    )
    assert body == payload


@pytest.mark.parametrize(
    "profile,mime,kind",
    [
        ("pdf", "application/pdf", "inline"),
        ("txt", "text/plain; charset=utf-8", "inline"),
        ("eml", "text/plain; charset=utf-8", "inline"),
        ("csv", "text/csv; charset=utf-8", "attachment"),
    ],
)
def test_representations(profile, mime, kind):
    payload = b"Subject: Synthetic\r\n\r\n<script>untrusted</script>"
    row = dict(
        row_for(payload),
        detected_profile=profile,
        filename='../../private\\\r\n"évïl.html',
    )
    response = content.content_response(payload, row)
    assert response.body == payload
    assert response.headers["content-type"] == mime
    assert response.headers["content-disposition"].startswith(kind + ";")
    assert "\r" not in response.headers["content-disposition"]
    assert "\n" not in response.headers["content-disposition"]
    assert "private" not in response.headers["content-disposition"]
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["content-length"] == str(len(payload))


def test_capture_corruption_and_exit_failure(monkeypatch):
    import io

    row = row_for()

    @contextmanager
    def corrupt(*args):
        yield io.BytesIO(b"corrupted")

    monkeypatch.setattr(content, "validated_reader", corrupt)
    with pytest.raises(ValueError):
        content.prepare(
            Connection(row),
            SimpleNamespace(organization_id=uuid4()),
            "/private",
            row["id"],
            time.monotonic() + 30,
        )

    @contextmanager
    def exit_failure(*args):
        yield io.BytesIO(b"synthetic")
        raise ValueError("changed after copying")

    monkeypatch.setattr(content, "validated_reader", exit_failure)
    with pytest.raises(ValueError):
        content.prepare(
            Connection(row),
            SimpleNamespace(organization_id=uuid4()),
            "/private",
            row["id"],
            time.monotonic() + 30,
        )


def test_http_authority_headers_and_range(monkeypatch):
    app = create_app(
        Settings(_env_file=None, environment="test", account_local_http=True)
    )
    row = row_for()
    store = Mock()
    store.run.side_effect = lambda s, o, p, proof, callback, **kw: callback(
        Connection(row), SimpleNamespace(organization_id=o)
    )
    app.state.content.get_store = Mock(return_value=store)
    monkeypatch.setattr(
        "src.apis.evidence_content.prepare", lambda *args: (b"synthetic", row)
    )
    url = f"/api/v1/organizations/{uuid4()}/documents/{row['id']}/content"
    with TestClient(app) as client:
        assert client.get(url).status_code == 401
        store.run.assert_not_called()
        client.cookies.set("xs_owner_local", "a" * 43)
        result = client.get(
            url, headers={"Range": "bytes=0-1", "If-None-Match": "anything"}
        )
        assert result.status_code == 200 and result.content == b"synthetic"
        assert "etag" not in result.headers and "accept-ranges" not in result.headers
        assert result.headers["x-correlation-id"]
        for status, code in [
            (401, "unauthenticated"),
            (403, "forbidden"),
            (404, "not_found"),
            (409, "evidence_unavailable"),
        ]:
            store.run.side_effect = AccessDenied(status, code)
            response = client.get(url)
            assert (
                response.status_code == status
                and response.json()["error"]["code"] == code
            )
            assert response.headers["cache-control"] == "no-store"
        store.run.side_effect = OSError("private path")
        response = client.get(url)
        assert response.status_code == 503 and "private path" not in response.text
    assert app.state.content.slots.acquire(False)
    assert app.state.content.slots.acquire(False)
    assert not app.state.content.slots.acquire(False)


def test_delivery_slots_disconnect_and_timeout(monkeypatch):
    async def run(mode):
        runtime = content.ContentRuntime(None)
        request = SimpleNamespace(
            app=SimpleNamespace(state=SimpleNamespace(content=runtime))
        )
        lease = content.ContentLease(request)
        lease.acquire()
        response = lease.response(content.content_response(b"synthetic", row_for()))

        async def send(message):
            if message["type"] == "http.response.body":
                assert runtime.slots.acquire(False)
                assert not runtime.slots.acquire(False)
                runtime.slots.release()
                await asyncio.sleep(10)

        async def receive():
            if mode == "disconnect":
                return {"type": "http.disconnect"}
            await asyncio.sleep(10)

        if mode == "timeout":
            with pytest.raises(TimeoutError):
                await response({}, receive, send)
        else:
            await response({}, receive, send)
        assert not lease.owned and response.body == b""
        assert runtime.slots.acquire(False) and runtime.slots.acquire(False)

    monkeypatch.setattr(content, "DELIVERY_SECONDS", 0.01)
    asyncio.run(run("disconnect"))
    asyncio.run(run("timeout"))


def test_limits_deadlines_and_storage_failures(tmp_path):
    from src.intake_storage import remove_attempt

    principal = SimpleNamespace(organization_id=uuid4())
    row = row_for()
    for size in (-1, FILE_LIMIT + 1):
        with pytest.raises(ValueError):
            content.prepare(
                Connection(dict(row, byte_count=size)),
                principal,
                str(tmp_path.resolve()),
                row["id"],
                time.monotonic() + 30,
            )
    with pytest.raises(AccessDenied):
        content.prepare(
            Connection(row),
            principal,
            str(tmp_path.resolve()),
            row["id"],
            time.monotonic() - 1,
        )
    attempt = str(uuid4())
    with closing(AttemptFiles(str(tmp_path.resolve()), attempt)) as files:
        files.start("source.txt", "text/plain")
        files.write(b"synthetic")
        files.end()
        item = files.files[0]
    row["storage_key"] = f"owner-intake/v1/{attempt}/{item['id']}"
    path = tmp_path / row["storage_key"]
    path.write_bytes(b"corrupted")
    with pytest.raises(ValueError):
        content.prepare(
            Connection(row),
            principal,
            str(tmp_path.resolve()),
            row["id"],
            time.monotonic() + 30,
        )
    path.unlink()
    with pytest.raises(OSError):
        content.prepare(
            Connection(row),
            principal,
            str(tmp_path.resolve()),
            row["id"],
            time.monotonic() + 30,
        )
    path.symlink_to("/etc/hosts")
    with pytest.raises(OSError):
        content.prepare(
            Connection(row),
            principal,
            str(tmp_path.resolve()),
            row["id"],
            time.monotonic() + 30,
        )
    path.unlink()
    path.write_bytes(b"synthetic")
    body, _ = content.prepare(
        Connection(row),
        principal,
        str(tmp_path.resolve()),
        row["id"],
        time.monotonic() + 30,
    )
    remove_attempt(str(tmp_path.resolve()), attempt)
    assert body == b"synthetic"


def test_saturation_and_error_release(monkeypatch):
    app = create_app(
        Settings(_env_file=None, environment="test", account_local_http=True)
    )
    store = Mock()
    store.run.side_effect = ValueError("dependency unavailable")
    app.state.content.get_store = Mock(return_value=store)
    url = f"/api/v1/organizations/{uuid4()}/documents/{uuid4()}/content"
    with TestClient(app) as client:
        client.cookies.set("xs_owner_local", "a" * 43)
        app.state.content.slots.acquire()
        app.state.content.slots.acquire()
        assert client.get(url).status_code == 503
        store.run.assert_not_called()
        app.state.content.slots.release()
        app.state.content.slots.release()
        for _ in range(3):
            assert client.get(url).status_code == 503
        assert app.state.content.slots.acquire(False)
        assert app.state.content.slots.acquire(False)


def test_cancelled_preparation_keeps_slot_until_worker_stops(monkeypatch):
    import threading

    import httpx

    async def run():
        app = create_app(
            Settings(_env_file=None, environment="test", account_local_http=True)
        )
        entered = threading.Event()
        resume = threading.Event()
        exited = threading.Event()

        def execute(*args, **kwargs):
            entered.set()
            assert resume.wait(5)
            exited.set()
            raise ValueError("dependency unavailable")

        store = Mock()
        store.run.side_effect = execute
        app.state.content.get_store = Mock(return_value=store)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            request = asyncio.create_task(
                client.get(
                    f"/api/v1/organizations/{uuid4()}/documents/{uuid4()}/content",
                    headers={"Cookie": "xs_owner_local=" + "a" * 43},
                )
            )
            for _ in range(100):
                if entered.is_set():
                    break
                await asyncio.sleep(0.005)
            assert entered.is_set()
            request.cancel()
            await asyncio.sleep(0.02)
            assert not exited.is_set()
            assert app.state.content.slots.acquire(False)
            assert not app.state.content.slots.acquire(False)
            app.state.content.slots.release()
            resume.set()
            await asyncio.gather(request, return_exceptions=True)
            assert exited.is_set()
            assert app.state.content.slots.acquire(False)
            assert app.state.content.slots.acquire(False)

    asyncio.run(run())


def test_full_middleware_retains_lease_until_actual_send_finishes(monkeypatch):
    async def run():
        app = create_app(
            Settings(_env_file=None, environment="test", account_local_http=True)
        )
        row = row_for()
        entered = asyncio.Event()
        resume = asyncio.Event()
        store = Mock()
        store.run.side_effect = lambda s, o, p, proof, cb, **kw: cb(None, None)
        app.state.content.get_store = Mock(return_value=store)
        monkeypatch.setattr(
            "src.apis.evidence_content.prepare", lambda *a: (b"synthetic", row)
        )
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": f"/api/v1/organizations/{uuid4()}/documents/{row['id']}/content",
            "raw_path": b"/",
            "query_string": b"",
            "root_path": "",
            "headers": [(b"cookie", b"xs_owner_local=" + b"a" * 43)],
            "client": ("127.0.0.1", 1234),
            "server": ("test", 80),
        }

        async def send(message):
            if message["type"] == "http.response.body":
                entered.set()
                await resume.wait()

        async def receive():
            await asyncio.sleep(10)

        task = asyncio.create_task(app(scope, receive, send))
        await asyncio.wait_for(entered.wait(), 2)
        assert app.state.content.slots.acquire(False)
        assert not app.state.content.slots.acquire(False)
        app.state.content.slots.release()
        resume.set()
        await task
        assert app.state.content.slots.acquire(False)
        assert app.state.content.slots.acquire(False)

    asyncio.run(run())
