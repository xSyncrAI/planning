"""Adversarial framing and filesystem tests using only synthetic bytes."""

import hashlib
from uuid import uuid4

import pytest

from src.authorization import AccessDenied
from src.intake_multipart import Multipart
from src.intake_storage import AttemptFiles, inventory, remove_attempt


def body(name="a.csv", data=b"col\r\nx\r\n", media="text/csv"):
    return (
        b'--xs-boundary\r\nContent-Disposition: form-data; name="files"; filename="'
        + name.encode()
        + b'"\r\nContent-Type: '
        + media.encode()
        + b"\r\n\r\n"
        + data
        + b"\r\n--xs-boundary--\r\n"
    )


@pytest.mark.parametrize("step", [1, 2, 7, 64, 65536])
def test_chunk_boundaries_and_identical_bytes(tmp_path, step):
    aid = uuid4()
    storage = AttemptFiles(str(tmp_path.resolve()), aid)
    try:
        parser = Multipart("multipart/form-data; boundary=xs-boundary", storage)
        data = body(data=b"binary\r\n--xs-boundaryXdata\x00")
        for i in range(0, len(data), step):
            parser.feed(data[i : i + step])
        parser.finish()
        assert (
            storage.files[0]["content_hash"]
            == hashlib.sha256(b"binary\r\n--xs-boundaryXdata\x00").hexdigest()
        )
        with pytest.raises(BlockingIOError):
            remove_attempt(str(tmp_path.resolve()), aid)
    finally:
        storage.close()
    assert len(inventory(str(tmp_path.resolve()))) == 2
    remove_attempt(str(tmp_path.resolve()), aid)
    assert inventory(str(tmp_path.resolve())) == []


@pytest.mark.parametrize(
    "data,status",
    [
        (body(name="a.exe"), 415),
        (body().replace(b'name="files"', b'name="other"'), 422),
        (body()[:-10], 422),
        (body() + b"extra", 422),
    ],
)
def test_bad_uploads(tmp_path, data, status):
    storage = AttemptFiles(str(tmp_path.resolve()), uuid4())
    try:
        with pytest.raises(AccessDenied) as exc:
            parser = Multipart("multipart/form-data; boundary=xs-boundary", storage)
            parser.feed(data)
            parser.finish()
        assert exc.value.status == status
    finally:
        storage.close()


def test_symlink_and_traversal(tmp_path):
    private = tmp_path / "private"
    private.mkdir()
    neighbor = tmp_path / "neighbor"
    neighbor.mkdir()
    (private / "owner-intake").symlink_to(neighbor, target_is_directory=True)
    with pytest.raises(OSError):
        AttemptFiles(str(private.resolve()), uuid4())
    assert list(neighbor.iterdir()) == []


def test_traversal_filename_is_only_metadata(tmp_path):
    storage = AttemptFiles(str(tmp_path.resolve()), uuid4())
    try:
        parser = Multipart("multipart/form-data; boundary=xs-boundary", storage)
        parser.feed(body(name="../../outside.csv"))
        parser.finish()
        assert storage.files[0]["filename"] == "../../outside.csv"
        assert all("/" not in f["id"] for f in storage.files)
    finally:
        storage.close()


def test_size_count_and_unknown_length_bounds(tmp_path, monkeypatch):
    import src.intake_storage as module

    monkeypatch.setattr(module, "FILE_LIMIT", 4)
    storage = AttemptFiles(str(tmp_path.resolve()), uuid4())
    try:
        parser = Multipart("multipart/form-data; boundary=xs-boundary", storage)
        with pytest.raises(AccessDenied) as exc:
            parser.feed(body(data=b"12345"))
        assert exc.value.status == 413
    finally:
        storage.close()


def test_header_and_count_bounds(tmp_path):
    storage = AttemptFiles(str(tmp_path.resolve()), uuid4())
    try:
        parser = Multipart("multipart/form-data; boundary=xs-boundary", storage)
        # 11 file parts in one request must fail admission envelope count.
        repeated = b""
        part = body().split(b"\r\n--xs-boundary--")[0]
        repeated = b"\r\n".join([part] * 11) + b"\r\n--xs-boundary--\r\n"
        with pytest.raises(AccessDenied) as exc:
            parser.feed(repeated)
        assert exc.value.status == 413
    finally:
        storage.close()


def test_fsync_fault_and_unknown_cleanup_entry(tmp_path, monkeypatch):
    import src.intake_storage as module

    root = str(tmp_path.resolve())
    attempt = uuid4()
    storage = AttemptFiles(root, attempt)
    storage.close()
    folder = tmp_path / "owner-intake" / "v1" / str(attempt)
    (folder / "unknown").write_bytes(b"keep")
    with pytest.raises(ValueError):
        remove_attempt(root, attempt)
    assert (folder / "unknown").read_bytes() == b"keep"

    def fail(fd):
        raise OSError("controlled flush failure")

    monkeypatch.setattr(module.os, "fsync", fail)
    with pytest.raises(OSError):
        AttemptFiles(root, uuid4())


def test_capacity_rejects_before_file_creation(tmp_path):
    root = str(tmp_path.resolve())
    first = AttemptFiles(root, uuid4(), slots=1)
    first.close()
    before = inventory(root)
    with pytest.raises(AccessDenied) as exc:
        AttemptFiles(root, uuid4(), slots=1)
    assert exc.value.status == 503
    assert inventory(root) == before


def test_unknown_length_wire_and_aggregate_bounds(tmp_path, monkeypatch):
    import src.intake_multipart as framing
    import src.intake_storage as module

    monkeypatch.setattr(framing, "WIRE_LIMIT", 250)
    storage = AttemptFiles(str(tmp_path.resolve()), uuid4())
    try:
        parser = Multipart("multipart/form-data; boundary=xs-boundary", storage)
        with pytest.raises(AccessDenied) as exc:
            parser.feed(body(data=b"x" * 251))
        assert exc.value.status == 413
    finally:
        storage.close()
    monkeypatch.setattr(framing, "WIRE_LIMIT", 51_000_000)
    monkeypatch.setattr(module, "TOTAL_LIMIT", 6)
    storage = AttemptFiles(str(tmp_path.resolve()), uuid4())
    try:
        part = body(data=b"1234").split(b"\r\n--xs-boundary--")[0]
        parser = Multipart("multipart/form-data; boundary=xs-boundary", storage)
        with pytest.raises(AccessDenied) as exc:
            parser.feed(part + b"\r\n" + part + b"\r\n--xs-boundary--\r\n")
        assert exc.value.status == 413
    finally:
        storage.close()


def test_oversized_and_duplicate_headers(tmp_path):
    for value in [
        body().replace(
            b"Content-Type: text/csv",
            b"Content-Type: text/csv\r\nContent-Type: text/csv",
        ),
        b"--xs-boundary\r\n" + b"x" * 8193,
    ]:
        storage = AttemptFiles(str(tmp_path.resolve()), uuid4())
        try:
            parser = Multipart("multipart/form-data; boundary=xs-boundary", storage)
            with pytest.raises(AccessDenied) as exc:
                parser.feed(value)
                parser.finish()
            assert exc.value.status in (413, 422)
        finally:
            storage.close()
