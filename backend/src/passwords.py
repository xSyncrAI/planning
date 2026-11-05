"""Exact-input offline policy and bounded Argon2id provisioning."""

import hashlib
import json
import threading
from pathlib import Path

from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

ASSETS = Path(__file__).parent / "password_data"
HASHER = PasswordHash((Argon2Hasher(memory_cost=65536, time_cost=3, parallelism=4),))


class PasswordUnavailable(Exception):
    pass


class PasswordRejected(Exception):
    pass


class PasswordService:
    def __init__(self, assets=ASSETS):
        self.slots = threading.BoundedSemaphore(2)
        self.blocked = None
        try:
            manifest = json.loads((assets / "manifest.json").read_text())
            raw = (assets / "blocked.sha256").read_bytes()
            if hashlib.sha256(raw).hexdigest() != manifest["sha256"]:
                return
            values = raw.decode("ascii").splitlines()
            if len(values) != manifest["entries"] or any(
                len(v) != 64 or any(c not in "0123456789abcdef" for c in v)
                for v in values
            ):
                return
            self.blocked = frozenset(values)
        except (OSError, ValueError, KeyError):
            pass

    def hash(self, password):
        if self.blocked is None:
            raise PasswordUnavailable
        if not 15 <= len(password) <= 128 or (
            hashlib.sha256(password.encode("utf-8")).hexdigest() in self.blocked
        ):
            raise PasswordRejected
        if not self.slots.acquire(blocking=False):
            raise PasswordUnavailable
        try:
            return HASHER.hash(password)
        finally:
            self.slots.release()

    def verify(self, password, encoded=None):
        if not self.slots.acquire(blocking=False):
            raise PasswordUnavailable
        try:
            # Same cost as provisioned hashes; never disclose unknown identities.
            dummy = (
                "$argon2id$v=19$m=65536,t=3,p=4$33p6sVHOUCdpoL++jRQcDw$"
                "Z+PPLTOc24GTIe/HYp5Q7L/xG12LAPdZg3vpsfLpW5M"
            )
            result = HASHER.verify(password, encoded or dummy)
            return bool(encoded) and result
        except Exception:
            raise PasswordUnavailable from None
        finally:
            self.slots.release()
