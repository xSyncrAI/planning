"""Security gate regression tests use synthetic byte streams only."""

import hashlib
import io
import socket
import sys
import tempfile
import threading
import time
from contextlib import closing
from uuid import uuid4

import pytest

from src.evidence_parser import parse
from src.evidence_profile import InvalidContent, validate
from src.evidence_scanner import ScanFailure, scan
from src.intake_storage import AttemptFiles, admitted_reader, remove_attempt


def test_private_reader_integrity_and_reset_exclusion(tmp_path):
    attempt = str(uuid4())
    with closing(AttemptFiles(str(tmp_path.resolve()), attempt)) as files:
        files.start("test.txt", "text/plain")
        files.write(b"test")
        files.end()
        item = files.files[0]
    key = f"owner-intake/v1/{attempt}/{item['id']}"
    with admitted_reader(
        str(tmp_path.resolve()), key, 4, hashlib.sha256(b"test").hexdigest()
    ) as stream:
        assert stream.read() == b"test"
        with pytest.raises(BlockingIOError):
            remove_attempt(str(tmp_path.resolve()), attempt)
    (tmp_path / key).write_bytes(b"evil")
    with (
        pytest.raises(ValueError),
        admitted_reader(str(tmp_path.resolve()), key, 4, item["content_hash"]),
    ):
        pass
    (tmp_path / key).unlink()
    (tmp_path / key).symlink_to("/etc/hosts")
    with (
        pytest.raises(OSError),
        admitted_reader(str(tmp_path.resolve()), key, 4, item["content_hash"]),
    ):
        pass


@pytest.mark.parametrize(
    "profile,data",
    [
        ("txt", b"plain text"),
        ("csv", b"id,amount\nINV-1,10\n"),
        (
            "eml",
            (
                b"Subject: Synthetic\r\nContent-Type: text/plain; charset=utf-8\r"
                b"\n\r\nSynthetic evidence"
            ),
        ),
    ],
)
def test_valid_text_profiles(profile, data):
    validate(data, profile)


@pytest.mark.parametrize(
    "profile,data,reason",
    [
        ("pdf", b"MZ synthetic", "type_mismatch"),
        ("txt", b"MZ synthetic", "type_mismatch"),
        ("txt", b"\x00", "type_mismatch"),
        ("csv", b'"unterminated', "malformed_content"),
        (
            "eml",
            b"Subject: Synthetic\nContent-Type: text/html\n\n<p>unsafe</p>",
            "unsupported_content",
        ),
        (
            "eml",
            (
                b"Subject: Synthetic\nContent-Type: multipart/mixed; boundary=x"
                b"x\n\n--xx--"
            ),
            "malformed_content",
        ),
        ("txt", b"", "empty_file"),
    ],
)
def test_unsafe_profiles(profile, data, reason):
    with pytest.raises(InvalidContent) as exc:
        validate(data, profile)
    assert exc.value.reason == reason


def test_valid_and_active_pdf():
    from pypdf import PdfWriter
    from pypdf.generic import NameObject, TextStringObject

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    output = io.BytesIO()
    writer.write(output)
    validate(output.getvalue(), "pdf")
    writer._root_object[NameObject("/OpenAction")] = TextStringObject("synthetic")
    output = io.BytesIO()
    writer.write(output)
    with pytest.raises(InvalidContent) as exc:
        validate(output.getvalue(), "pdf")
    assert exc.value.reason == "unsafe_content"


@pytest.mark.parametrize(
    "response,reason",
    [
        (b"stream: OK\0", None),
        (b"stream: Synthetic-Test FOUND\0", "malware_detected"),
        (b"INSTREAM size limit exceeded. ERROR\0", "scanner_error"),
        (b"stream: OK", "scanner_error"),
    ],
)
def test_strict_scanner(response, reason):
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()

        def respond():
            with server.accept()[0] as conn:
                data = b""
                while not data.endswith(b"\0\0\0\0"):
                    data += conn.recv(65536)
                conn.sendall(response)

        worker = threading.Thread(target=respond)
        worker.start()
        try:
            if reason:
                with pytest.raises(ScanFailure) as exc:
                    scan(
                        io.BytesIO(b"synthetic"),
                        *server.getsockname(),
                        time.monotonic() + 2,
                    )
                assert exc.value.reason == reason
            else:
                scan(
                    io.BytesIO(b"synthetic"),
                    *server.getsockname(),
                    time.monotonic() + 2,
                )
        finally:
            worker.join(timeout=3)


@pytest.mark.skipif(
    sys.platform != "linux", reason="Parser isolation runs on Linux/Compose"
)
def test_real_isolated_parser():
    with tempfile.TemporaryFile() as stream:
        stream.write(b"synthetic evidence")
        stream.seek(0)
        assert parse(stream, "txt") is None


def test_unsupported_parser_fails_closed(monkeypatch):
    monkeypatch.setattr("src.evidence_parser.sys.platform", "darwin")
    with (
        tempfile.TemporaryFile() as stream,
        pytest.raises(ValueError, match="Linux/Compose"),
    ):
        parse(stream, "txt")


@pytest.mark.parametrize(
    "profile,data",
    [
        ("txt", b"text"),
        ("csv", b"id,amount\n1,2\n"),
        ("eml", b"Subject: Synthetic\r\n\r\nEvidence"),
    ],
)
def test_pipeline_scan_precedes_parser(monkeypatch, tmp_path, profile, data):
    from contextlib import closing
    from types import SimpleNamespace

    from src.evidence_validation import validate_document

    if sys.platform != "linux":
        from contextlib import nullcontext

        monkeypatch.setattr(
            "src.evidence_validation.validation_snapshot",
            lambda stream, *args: nullcontext(stream),
        )

    attempt = str(uuid4())
    with closing(AttemptFiles(str(tmp_path.resolve()), attempt)) as files:
        files.start("sample." + profile, "application/octet-stream")
        files.write(data)
        files.end()
        item = files.files[0]
    work = dict(
        item,
        storage_key=f"owner-intake/v1/{attempt}/{item['id']}",
        file_count=1,
        aggregate_bytes=len(data),
    )
    settings = SimpleNamespace(
        intake_quarantine_root=str(tmp_path.resolve()),
        validation_scanner_host="scanner",
        validation_scanner_port=3310,
    )
    events = []
    monkeypatch.setattr(
        "src.evidence_validation.scan", lambda *args: events.append("scan")
    )
    monkeypatch.setattr(
        "src.evidence_validation.parse", lambda *args, **kwargs: events.append("parse")
    )
    assert validate_document(work, settings) == (None, profile)
    assert events == ["scan", "parse"]

    def reject_scan(*args):
        raise ScanFailure("scanner_unavailable")

    monkeypatch.setattr("src.evidence_validation.scan", reject_scan)
    events.clear()
    assert validate_document(work, settings) == ("scanner_unavailable", None)
    assert events == []


def test_validation_metadata_and_changed_bytes(tmp_path):
    from types import SimpleNamespace

    from src.evidence_validation import validated_reader

    attempt = str(uuid4())
    with closing(AttemptFiles(str(tmp_path.resolve()), attempt)) as files:
        files.start("notes.txt", "text/plain")
        files.write(b"evidence")
        files.end()
        item = files.files[0]
    key = f"owner-intake/v1/{attempt}/{item['id']}"
    record = dict(
        storage_key=key,
        byte_count=8,
        content_hash=item["content_hash"],
        validated_hash=item["content_hash"],
        policy_version="evidence-v1",
    )

    class Connection:
        def execute(self, *args):
            return self

        def mappings(self):
            return self

        def first(self):
            return record

    principal = SimpleNamespace(organization_id=uuid4())
    with validated_reader(
        Connection(), principal, str(tmp_path.resolve()), uuid4()
    ) as stream:
        assert stream.read() == b"evidence"
    record["policy_version"] = "unknown"
    with (
        pytest.raises(ValueError),
        validated_reader(Connection(), principal, str(tmp_path.resolve()), uuid4()),
    ):
        pass
    record["policy_version"] = "evidence-v1"
    (tmp_path / key).write_bytes(b"changed!")
    with (
        pytest.raises(ValueError),
        validated_reader(Connection(), principal, str(tmp_path.resolve()), uuid4()),
    ):
        pass


def test_background_consumer_finishes_and_shuts_down(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    from src.evidence_validation import Validator

    async def exercise():
        validator = Validator(None, SimpleNamespace())
        finishes = []
        claimed = False

        def call(statement, **params):
            nonlocal claimed
            if "claim_validation" in statement and not claimed:
                claimed = True
                return dict(
                    organization_id=str(uuid4()),
                    document_id=str(uuid4()),
                    claim_token=1,
                    content_hash="b" * 64,
                )
            if "finish_validation" in statement:
                finishes.append(params)
                return True
            return None

        monkeypatch.setattr(validator, "call", call)
        monkeypatch.setattr(validator, "dependencies", lambda: "ready")
        monkeypatch.setattr(
            "src.evidence_validation.validate_document", lambda *args: (None, "txt")
        )
        await validator.start()
        for _ in range(100):
            if finishes:
                break
            await asyncio.sleep(0.01)
        await validator.close()
        assert len(finishes) == 1
        assert finishes[0]["hash"] == "b" * 64
        assert all(t.done() for t in validator.tasks)

    asyncio.run(exercise())


def test_validation_readiness_and_native_configuration(monkeypatch):
    from fastapi.testclient import TestClient
    from pydantic import ValidationError

    from src.apis import create_app
    from src.config import Settings

    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.get("/health/validation")
        assert response.status_code == 200
        assert response.json() == {"status": "disabled"}
        assert response.headers["cache-control"] == "no-store"
        assert client.get("/health/live").json() == {"status": "ok"}
    monkeypatch.setattr("sys.platform", "darwin")
    with pytest.raises(ValidationError, match="Linux/Compose"):
        Settings(_env_file=None, validation_enabled=True)


@pytest.mark.skipif(sys.platform != "linux", reason="Linux parser sandbox acceptance")
def test_linux_parser_limits_network_files_and_credentials():
    import json
    import subprocess

    from src.evidence_parser import CHILD, command

    _, env = command("txt")
    assert set(env) == {"LANG", "PYTHONDONTWRITEBYTECODE"}
    assert not any("SECRET" in k or "DATABASE" in k for k in env)
    code = """
import sys
sys.path.insert(0, %r)
import evidence_child as child
import resource, socket, subprocess, json, os
child.isolate()
assert resource.getrlimit(resource.RLIMIT_AS)==(268435456,268435456)
assert resource.getrlimit(resource.RLIMIT_CPU)==(30,30)
assert resource.getrlimit(resource.RLIMIT_FSIZE)==(4096,4096)
operations=(
    lambda:socket.socket(),
    lambda:open('/run/secrets/account_auth'),
    lambda:os.unlink('/not-a-real-parser-test-file'),
    lambda:subprocess.run(['/bin/true']),
)
for operation in operations:
    try:
        operation()
    except PermissionError:
        pass
    else:
        raise AssertionError('sandbox permitted forbidden operation')
try:
    data=bytearray(512*1024*1024)
except MemoryError:
    pass
else:
    raise AssertionError('memory limit ineffective')
print(json.dumps({'isolated':True}))
""" % str(CHILD.parent)
    result = subprocess.run(
        [sys.executable, "-I", "-c", code],
        env=env,
        cwd="/",
        capture_output=True,
        timeout=35,
    )
    assert result.returncode == 0, result.stderr[:1000]
    assert json.loads(result.stdout) == {"isolated": True}


def test_inspection_validation_field_is_optional():
    from src.apis.intake import DocumentState

    old = dict(
        id=uuid4(),
        ordinal=0,
        filename="synthetic.txt",
        media_type="text/plain",
        content_hash="b" * 64,
        byte_count=8,
        state="staged",
        failure_code=None,
    )
    assert DocumentState.model_validate(old).validation is None
    result = DocumentState.model_validate(dict(old, validation=dict(state="pending")))
    assert result.validation.state == "pending"


@pytest.mark.skipif(sys.platform != "linux", reason="Linux parser profile acceptance")
def test_isolated_parser_accepts_all_profiles_and_rejects_active_pdf():
    from pypdf import PdfWriter
    from pypdf.generic import NameObject, TextStringObject

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    pdf = io.BytesIO()
    writer.write(pdf)
    cases = [
        ("pdf", pdf.getvalue(), None),
        ("csv", b"id,amount\n1,2\n", None),
        ("txt", b"synthetic", None),
        ("eml", b"Subject: Synthetic\r\n\r\nEvidence", None),
    ]
    writer._root_object[NameObject("/OpenAction")] = TextStringObject("synthetic")
    active = io.BytesIO()
    writer.write(active)
    cases.append(("pdf", active.getvalue(), "unsafe_content"))
    for profile, data, expected in cases:
        with tempfile.TemporaryFile() as stream:
            stream.write(data)
            stream.seek(0)
            assert parse(stream, profile) == expected


@pytest.mark.skipif(sys.platform != "linux", reason="Linux child process acceptance")
def test_parser_deadline_kills_and_reaps_child(monkeypatch):
    import os
    import subprocess

    original = subprocess.Popen
    children = []

    def spawn(*args, **kwargs):
        process = original(*args, **kwargs)
        children.append(process)
        return process

    monkeypatch.setattr("src.evidence_parser.subprocess.Popen", spawn)
    with tempfile.TemporaryFile() as stream:
        stream.write(b"synthetic evidence")
        stream.seek(0)
        assert parse(stream, "txt", timeout=0.001) == "validation_resource_limit"
    assert len(children) == 1 and children[0].poll() is not None
    with pytest.raises(ChildProcessError):
        os.waitpid(children[0].pid, os.WNOHANG)


@pytest.mark.skipif(sys.platform != "linux", reason="Linux sealed validation bytes")
def test_validation_snapshot_is_kernel_sealed():
    import os

    from src.intake_storage import validation_snapshot

    with tempfile.TemporaryFile() as stream:
        stream.write(b"synthetic")
        stream.seek(0)
        with validation_snapshot(
            stream, 9, hashlib.sha256(b"synthetic").hexdigest()
        ) as snapshot:
            assert snapshot.read() == b"synthetic"
            with pytest.raises(PermissionError):
                os.write(snapshot.fileno(), b"changed")


@pytest.mark.parametrize(
    "response,expected",
    [
        (b"ClamAV 1.5.4/12345/Sat Nov 7 2026\0", "ClamAV 1.5.4/12345/Sat Nov 7 2026"),
        (b"ClamAV unsafe\nmetadata\0", None),
        (b"Unknown engine\0", None),
    ],
)
def test_scanner_version_is_bounded_and_sanitized(monkeypatch, response, expected):
    from src.evidence_scanner import scanner_version

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def settimeout(self, value):
            pass

        def sendall(self, value):
            assert value == b"zVERSION\0"

        def recv(self, value):
            return response

    monkeypatch.setattr(
        "src.evidence_scanner.socket.create_connection",
        lambda *args, **kwargs: Connection(),
    )
    assert scanner_version("scanner", 3310, time.monotonic() + 1) == expected


def test_validation_rechecks_count_and_aggregate_before_scanning(monkeypatch):
    from types import SimpleNamespace

    from src.evidence_validation import validate_document

    def forbidden(*args, **kwargs):
        raise AssertionError("invalid persisted bounds reached scanner")

    monkeypatch.setattr("src.evidence_validation.scan", forbidden)
    for count, total in ((11, 1), (1, 50_000_001), (0, 0)):
        assert validate_document(
            dict(filename="synthetic.txt", file_count=count, aggregate_bytes=total),
            SimpleNamespace(),
        ) == ("storage_integrity", None)


@pytest.mark.parametrize(
    "profile,data,reason",
    [
        ("txt", b"control\x7f", "type_mismatch"),
        ("csv", b",".join([b"x"] * 257), "validation_resource_limit"),
        ("csv", b"x" * 65537, "validation_resource_limit"),
        ("csv", ("é" * 40000).encode(), "validation_resource_limit"),
        ("csv", b"x\n" * 100001, "validation_resource_limit"),
        ("eml", b"Subject: " + b"x" * 8193 + b"\n\ntext", "malformed_content"),
        (
            "eml",
            b"Subject: Synthetic\nContent-Disposition: attachment\n\ntext",
            "unsupported_content",
        ),
    ],
)
def test_structural_bounds_and_unsupported_features(profile, data, reason):
    with pytest.raises(InvalidContent) as exc:
        validate(data, profile)
    assert exc.value.reason == reason


def test_encrypted_and_embedded_pdfs_rejected():
    from pypdf import PdfWriter

    for encrypted in (True, False):
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        if encrypted:
            writer.encrypt("synthetic test only")
        else:
            writer.add_attachment("synthetic.txt", b"synthetic")
        output = io.BytesIO()
        writer.write(output)
        with pytest.raises(InvalidContent) as exc:
            validate(output.getvalue(), "pdf")
        assert exc.value.reason == (
            "unsupported_content" if encrypted else "unsafe_content"
        )


def test_scanner_absolute_deadline_on_unresponsive_peer():
    release = threading.Event()
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()

        def respond():
            with server.accept()[0] as conn:
                data = b""
                while not data.endswith(b"\0\0\0\0"):
                    data += conn.recv(65536)
                release.wait(1)

        worker = threading.Thread(target=respond)
        worker.start()
        try:
            with pytest.raises(ScanFailure) as exc:
                scan(
                    io.BytesIO(b"synthetic"),
                    *server.getsockname(),
                    time.monotonic() + 0.05,
                )
            assert exc.value.reason == "scanner_unavailable"
        finally:
            release.set()
            worker.join(timeout=2)
        assert not worker.is_alive()


def test_pending_inspection_reports_live_dependency_without_rewriting_results(
    monkeypatch,
):
    from types import SimpleNamespace

    from src.apis.intake import inspect_batch

    pending = {"state": "pending", "reason": None}
    succeeded = {"state": "succeeded", "reason": None}
    result = {
        "intakes": [{"documents": [{"validation": pending}, {"validation": succeeded}]}]
    }
    monkeypatch.setattr("src.apis.intake.intake.expire", lambda *args: None)
    monkeypatch.setattr("src.apis.intake.intake.inspect", lambda *args: result)
    request = SimpleNamespace(
        path_params={"batch_id": str(uuid4())},
        app=SimpleNamespace(
            state=SimpleNamespace(
                validator=SimpleNamespace(status="scanner_unavailable")
            )
        ),
    )
    assert inspect_batch(request, None, None) is result
    assert pending["reason"] == "scanner_unavailable"
    assert succeeded == {"state": "succeeded", "reason": None}
