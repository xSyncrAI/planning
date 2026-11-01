import hashlib
import json

import pytest

from src.passwords import HASHER, PasswordRejected, PasswordService, PasswordUnavailable


def test_shipped_asset_and_hashes():
    service = PasswordService()
    assert service.blocked and len(service.blocked) > 1000
    password = "  synthetic glacier 81 ☃  "
    first, second = service.hash(password), service.hash(password)
    assert first != second and first.startswith("$argon2id$")
    assert HASHER.verify(password, first)
    assert not HASHER.verify(password.strip(), first)


def test_boundaries_and_saturation(tmp_path):
    blocked = "compromised value 12"
    raw = (hashlib.sha256(blocked.encode()).hexdigest() + "\n").encode()
    (tmp_path / "blocked.sha256").write_bytes(raw)
    (tmp_path / "manifest.json").write_text(
        json.dumps({"sha256": hashlib.sha256(raw).hexdigest(), "entries": 1})
    )
    service = PasswordService(tmp_path)
    for value in ("☃" * 14, "☃" * 129, blocked):
        with pytest.raises(PasswordRejected):
            service.hash(value)
    for value in ("☃" * 15, "☃" * 128):
        assert HASHER.verify(value, service.hash(value))
    service.slots.acquire()
    service.slots.acquire()
    with pytest.raises(PasswordUnavailable):
        service.hash("unique synthetic phrase")
    (tmp_path / "blocked.sha256").write_text("corrupt")
    with pytest.raises(PasswordUnavailable):
        PasswordService(tmp_path).hash("unique synthetic phrase")
    with pytest.raises(PasswordUnavailable):
        PasswordService(tmp_path / "missing").hash("unique synthetic phrase")
