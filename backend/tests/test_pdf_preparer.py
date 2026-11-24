import hashlib
from contextlib import closing
from types import SimpleNamespace
from uuid import uuid4

import pytest

from src.intake_storage import AttemptFiles
from src.pdf_preparer import PdfPreparer


def staged(tmp_path):
    data = b"Synthetic private PDF boundary bytes"
    attempt = str(uuid4())
    with closing(AttemptFiles(str(tmp_path.resolve()), attempt)) as files:
        files.start("invoice.pdf", "application/pdf")
        files.write(data)
        files.end()
        item = files.files[0]
    descriptor = dict(
        storage_key=f"owner-intake/v1/{attempt}/{item['id']}",
        byte_count=len(data),
        content_hash=hashlib.sha256(data).hexdigest(),
        profile="pdf",
    )
    worker = PdfPreparer(
        None, SimpleNamespace(intake_quarantine_root=str(tmp_path.resolve()))
    )
    calls = []

    def call(sql, **params):
        calls.append(sql)
        return descriptor

    worker.call = call
    return worker, descriptor, calls


@pytest.mark.parametrize("change", ["missing", "symlink", "changed"])
def test_private_integrity_failure_precedes_pdf_parser(tmp_path, monkeypatch, change):
    worker, descriptor, calls = staged(tmp_path)
    target = tmp_path / descriptor["storage_key"]
    if change == "changed":
        target.write_bytes(b"changed")
    else:
        target.unlink()
        if change == "symlink":
            target.symlink_to("/etc/hosts")

    def forbidden(*args, **kwargs):
        raise AssertionError("unverified PDF reached parser")

    monkeypatch.setattr("src.pdf_preparer.prepare", forbidden)
    assert worker.work({}) == "storage_integrity"
    assert len(calls) == 1 and "descriptor" in calls[0]


def test_lost_claim_does_not_open_private_bytes(tmp_path, monkeypatch):
    worker, _, _ = staged(tmp_path)
    worker.call = lambda *args, **kwargs: None

    def forbidden(*args, **kwargs):
        raise AssertionError("lost claim opened private data")

    monkeypatch.setattr("src.pdf_preparer.admitted_reader", forbidden)
    assert worker.work({}) is None
