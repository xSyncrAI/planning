"""Narrow persistence adapter. No raw password or token is sent to PostgreSQL."""

import hashlib
import hmac

from sqlalchemy import text

from src.account_config import load_database
from src.database import make_engine, transaction


def digest(value):
    return hashlib.sha256(value.encode("ascii")).digest()


class AccountStore:
    def __init__(self, path):
        self.settings = load_database(path)
        self.engine = make_engine(self.settings)

    def close(self):
        self.engine.dispose()

    def bootstrap(self, cookie, proof, old):
        with transaction(self.engine, self.settings) as c:
            c.execute(
                text("SELECT app.create_prelogin(:cookie,:proof,:old)"),
                {
                    "cookie": digest(cookie),
                    "proof": digest(proof),
                    "old": digest(old) if old else None,
                },
            )

    def valid(self, cookie, proof):
        with transaction(self.engine, self.settings) as c:
            expected = c.scalar(
                text("SELECT app.prelogin_proof(:cookie)"), {"cookie": digest(cookie)}
            )
        return expected is not None and hmac.compare_digest(
            bytes(expected), digest(proof)
        )

    def register(self, data, password_hash):
        with transaction(self.engine, self.settings) as c:
            c.execute(
                text("SELECT app.register_owner(:key,:email,:name,:org,:hash)"),
                {
                    "key": data.email.lower(),
                    "email": data.email,
                    "name": data.name,
                    "org": data.organization_name,
                    "hash": password_hash,
                },
            )

    def cleanup(self):
        with transaction(self.engine, self.settings) as c:
            return c.scalar(text("SELECT app.cleanup_prelogin()"))
