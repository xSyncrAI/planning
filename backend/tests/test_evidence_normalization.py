"""Service boundary probes use synthetic descriptors, bytes and lease fences."""

import hashlib
import sys
from contextlib import closing
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.apis import create_app
from src.apis.intake import DocumentState
from src.config import Settings
from src.evidence_normalization import Normalizer
from src.intake_storage import AttemptFiles, remove_attempt


def staged(tmp_path):
    data = b"supplier_id,supplier_name,email_domain,remit_to_address\nS1,Sample,,\n"
    attempt = str(uuid4())
    with closing(AttemptFiles(str(tmp_path.resolve()), attempt)) as files:
        files.start("sample.csv", "text/csv")
        files.write(data)
        files.end()
        item = files.files[0]
    descriptor = dict(
        storage_key=f"owner-intake/v1/{attempt}/{item['id']}",
        byte_count=len(data),
        content_hash=hashlib.sha256(data).hexdigest(),
        profile="csv",
    )
    normalizer = Normalizer(
        None, SimpleNamespace(intake_quarantine_root=str(tmp_path.resolve()))
    )
    normalizer.call = lambda *args, **kwargs: descriptor
    return normalizer, descriptor, attempt


@pytest.mark.parametrize("change", ["missing", "symlink", "modified"])
def test_changed_private_bytes_never_reach_parser(tmp_path, monkeypatch, change):
    normalizer, descriptor, _ = staged(tmp_path)
    target = tmp_path / descriptor["storage_key"]
    if change == "modified":
        target.write_bytes(b"changed")
    else:
        target.unlink()
        if change == "symlink":
            target.symlink_to("/etc/hosts")

    def forbidden(*args, **kwargs):
        raise AssertionError("unvalidated bytes consumed")

    monkeypatch.setattr("src.evidence_normalization.parse", forbidden)
    assert normalizer.work({}) == "storage_integrity"


@pytest.mark.skipif(sys.platform != "linux", reason="Linux sealed snapshots")
def test_service_reader_holds_cleanup_exclusion_through_publication(tmp_path):
    normalizer, _, attempt = staged(tmp_path)
    observed = []

    def publish(params, spool):
        with pytest.raises(BlockingIOError):
            remove_attempt(str(tmp_path.resolve()), attempt)
        observed.append(True)
        return True

    normalizer.publish = publish
    assert normalizer.work({}) is None
    assert observed == [True]


def test_normalization_readiness_and_optional_inspection():
    app = create_app(Settings(_env_file=None))
    with TestClient(app) as client:
        assert client.get("/health/normalization").json() == {"status": "disabled"}
        assert client.get("/health/live").status_code == 200
    old = dict(
        id=uuid4(),
        ordinal=0,
        filename="source.csv",
        media_type="text/csv",
        content_hash=None,
        byte_count=1,
        state="staged",
        failure_code=None,
    )
    assert DocumentState.model_validate(old).normalization is None
    new = DocumentState.model_validate(
        dict(
            old,
            normalization=dict(
                state="succeeded",
                adapter_version="structured-v1",
                schema_version="fixture-v0.1",
                record_count=1,
                finding_count=2,
            ),
        )
    )
    assert new.normalization.finding_count == 2


@pytest.mark.skipif(sys.platform == "linux", reason="Native unsupported-host check")
def test_explicit_native_enablement_fails_without_weaker_fallback():
    with pytest.raises(ValueError, match="Linux/Compose"):
        Settings(_env_file=None, normalization_enabled=True)
