"""Explicit target profiles. Secret material is never included in repr or output."""

import json
import os
import re
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import URL

CAPABILITIES = ("app", "auth", "client", "sync", "workflow", "evaluator")
OWNERS = {
    "app_migration": "xs_app_owner",
    "workflow_migration": "xs_workflow_owner",
    "evaluation_migration": "xs_eval_owner",
}
PURPOSES = (*CAPABILITIES, *OWNERS)


@dataclass(repr=False)
class Target:
    host: str
    port: int
    database: str
    credentials: dict = field(repr=False)
    disposable_token: str | None = field(default=None, repr=False)

    def __repr__(self):
        return f"Target(database={self.database!r}, credentials=<redacted>)"

    def validate(self):
        if (
            not self.host
            or not 1 <= self.port <= 65535
            or not re.fullmatch(r"[a-z][a-z0-9_]{0,23}", self.database)
        ):
            raise ValueError("Explicit valid host, port and database target required")
        if set(self.credentials) != set(PURPOSES):
            raise ValueError(
                "Separate credentials required for every capability and migrator"
            )
        names = []
        for purpose, cred in self.credentials.items():
            expected = f"xs_{self.database}_{purpose}"
            if (
                cred.get("username") != expected
                or not isinstance(cred.get("password"), str)
                or len(cred["password"]) < 24
            ):
                raise ValueError("Invalid target-specific credential profile")
            names.append(cred["username"])
        if len(set(names)) != len(names):
            raise ValueError("Credentials must have separate login identities")
        return self

    def url(self, purpose):
        c = self.credentials[purpose]
        return URL.create(
            "postgresql+psycopg",
            username=c["username"],
            password=c["password"],
            host=self.host,
            port=self.port,
            database=self.database,
        )

    @classmethod
    def generate(cls, host, port, database):
        credentials = {
            p: {"username": f"xs_{database}_{p}", "password": secrets.token_hex(24)}
            for p in PURPOSES
        }
        return cls(host, port, database, credentials).validate()

    @classmethod
    def load(cls, path):
        p = Path(path)
        if p.stat().st_mode & 0o077:
            raise ValueError("Credential file must be private (chmod 600)")
        return cls(**json.loads(p.read_text())).validate()

    def save(self, path):
        p = Path(path)
        if not p.name.startswith(".env.database"):
            raise ValueError("Use a Git-ignored .env.database-prefixed secret file")
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            json.dump(self.__dict__, f, indent=2)
            f.write("\n")
