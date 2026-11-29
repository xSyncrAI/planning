"""Harness-owned disposable PostgreSQL instances; no caller-supplied reset target."""

import json
import os
import secrets
import subprocess
import time
from dataclasses import dataclass, field

import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo

from database.settings import Target


@dataclass(repr=False)
class DisposableCluster:
    token: str = field(default_factory=lambda: secrets.token_hex(12))
    container_id: str | None = None
    password: str = field(default_factory=lambda: secrets.token_hex(24), repr=False)
    target: Target | None = None

    def __repr__(self):
        return "DisposableCluster(credentials=<redacted>)"

    def start(self):
        from localdev.owner_acceptance.resources import register

        # Planned exact ownership survives interruption before Docker returns ID.
        register("cluster", self.token)
        env = dict(os.environ, POSTGRES_PASSWORD=self.password)
        r = subprocess.run(
            [
                "docker",
                "run",
                "--detach",
                "--name",
                "xsyncrai-006-test-" + self.token,
                "--label",
                "org.xsyncrai.run=" + self.token,
                "--tmpfs",
                "/var/lib/postgresql",
                "--publish",
                "127.0.0.1::5432",
                "--env",
                "POSTGRES_PASSWORD",
                "--env",
                "POSTGRES_DB=xs006",
                "postgres:18.6",
            ],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        self.container_id = r.stdout.strip()
        from localdev.owner_acceptance.resources import register

        register("container", self.container_id)
        data = self.inspect()
        port = int(data["NetworkSettings"]["Ports"]["5432/tcp"][0]["HostPort"])
        self.target = Target.generate("127.0.0.1", port, "xs006")
        self.target.disposable_token = self.token
        deadline = time.monotonic() + 40
        while True:
            try:
                with self.admin() as c:
                    c.execute(
                        sql.SQL("COMMENT ON DATABASE xs006 IS {}").format(
                            sql.Literal("xsyncrai-disposable:" + self.token)
                        )
                    )
                return self
            except psycopg.OperationalError:
                if time.monotonic() > deadline:
                    raise RuntimeError(
                        "Disposable PostgreSQL did not become ready"
                    ) from None
                time.sleep(0.2)

    def admin_url(self):
        return make_conninfo(
            host=self.target.host,
            port=self.target.port,
            dbname=self.target.database,
            user="postgres",
            password=self.password,
        )

    def admin(self):
        return psycopg.connect(self.admin_url(), autocommit=True)

    def inspect(self):
        if not self.container_id:
            raise ValueError("No harness-owned container to inspect")
        r = subprocess.run(
            ["docker", "inspect", self.container_id],
            check=True,
            capture_output=True,
            text=True,
        )
        info = json.loads(r.stdout)[0]
        if (
            info["Config"]["Labels"].get("org.xsyncrai.run") != self.token
            or info["Id"] != self.container_id
        ):
            raise ValueError("Disposable resource provenance mismatch")
        return info

    def close(self):
        if self.container_id:
            self.inspect()  # Never remove a caller-supplied name/ordinary target.
            subprocess.run(
                ["docker", "rm", "-f", self.container_id],
                check=True,
                capture_output=True,
            )
            self.container_id = None
