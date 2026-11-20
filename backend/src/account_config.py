"""Account transport validation; secrets remain in a capability-only file."""

import ipaddress
import json
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import URL

from src.database import DatabaseSettings


def origin(value):
    p = urlsplit(value)
    if (
        p.scheme not in ("http", "https")
        or not p.hostname
        or p.username is not None
        or p.password is not None
        or p.path
        or p.query
        or p.fragment
        or "?" in value
        or "#" in value
        or "*" in value
        or any(c.isspace() for c in value)
    ):
        raise ValueError("Account origins must be exact HTTP(S) origins")
    if p.port is not None and not 1 <= p.port <= 65535:
        raise ValueError("Invalid account origin port")
    return value


def loopback(host):
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def validate_transport(settings):
    values = [settings.account_public_origin, *settings.account_trusted_origins]
    if settings.account_local_http and settings.environment not in ("local", "test"):
        raise ValueError("Insecure accounts require explicit local/test profile")
    for value in values:
        origin(value)
        p = urlsplit(value)
        if p.scheme == "http" and not (
            settings.account_local_http and loopback(p.hostname)
        ):
            raise ValueError("HTTP accounts require explicit loopback opt-in")


def load_database(path, *, capability="auth"):
    try:
        data = json.loads(Path(path).read_text())
        if (
            capability not in {"auth", "app", "sync"}
            or data["capability"] != capability
        ):
            raise ValueError
        url = URL.create(
            "postgresql+psycopg",
            username=data["username"],
            password=data["password"],
            host=data["host"],
            port=data["port"],
            database=data["database"],
            query={"connect_timeout": "3", "options": "-c statement_timeout=5000"},
        )
        return DatabaseSettings(
            url=url.render_as_string(hide_password=False), capability=capability
        )
    except Exception:
        raise ValueError("Invalid account capability file") from None
