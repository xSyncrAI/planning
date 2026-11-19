"""Opt-in private capabilities; never load administrative target profiles."""

import json
import re
from pathlib import Path

from pydantic import SecretStr
from sqlalchemy import URL

from src.database import DatabaseSettings


def database_file(path):
    try:
        data = json.loads(Path(path).read_text())
        if (
            set(data)
            != {"host", "port", "database", "capability", "username", "password"}
            or data["capability"] != "workflow"
        ):
            raise ValueError
        url = URL.create(
            "postgresql+psycopg",
            username=data["username"],
            password=data["password"],
            host=data["host"],
            port=data["port"],
            database=data["database"],
        )
        return DatabaseSettings(
            url=url.render_as_string(hide_password=False), capability="workflow"
        )
    except Exception:
        raise ValueError("Invalid private workflow runtime capability") from None


def service_secret(path):
    try:
        value = Path(path).read_text().strip()
        if not re.fullmatch(r"[a-f0-9]{64}", value):
            raise ValueError
        return SecretStr(value)
    except Exception:
        raise ValueError("Invalid private workflow service secret") from None
