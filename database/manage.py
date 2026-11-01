"""Explicit administrative CLI. Credentials are supplied through env/private files."""

import argparse
import os
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

from database.provision import bootstrap, initialization_authority
from database.settings import Target

ROOT = Path(__file__).resolve().parents[1]

HISTORIES = {
    "app": ("backend", "app_migration"),
    "workflow": ("agentic-workflow", "workflow_migration"),
    "evaluation": ("database/evaluation", "evaluation_migration"),
}


def configuration(target, history, *, initialize=False):
    folder, purpose = HISTORIES[history]
    config = Config(str(ROOT / folder / "alembic.ini"))
    config.attributes.update(
        database_url=target.url(purpose),
        initialize=initialize,
        disposable_token=target.disposable_token,
    )
    return config


def migrate(target, history, revision="head", *, initialize=False):
    command.upgrade(configuration(target, history, initialize=initialize), revision)


def initialize(target, admin_url, *, revisions=None):
    bootstrap(target, admin_url)
    with initialization_authority(target, admin_url):
        for history in HISTORIES:
            migrate(
                target, history, (revisions or {}).get(history, "head"), initialize=True
            )
            print(f"{history}: upgraded to head")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="operation", required=True)
    creds = sub.add_parser("credentials")
    creds.add_argument("--host", required=True)
    creds.add_argument("--port", type=int, required=True)
    creds.add_argument("--database", required=True)
    creds.add_argument("--output", required=True)
    for op in ["bootstrap", "initialize", "upgrade", "current"]:
        p = sub.add_parser(op)
        p.add_argument("--config", required=True)
        if op in ["upgrade", "current"]:
            p.add_argument("--history", choices=HISTORIES, required=True)
    args = parser.parse_args()
    try:
        if args.operation == "credentials":
            Target.generate(args.host, args.port, args.database).save(args.output)
            print("Private target credentials created; no database connection made")
            return
        target = Target.load(args.config)
        if args.operation == "bootstrap":
            bootstrap(target, os.environ.get("SYNCRAI_DB_ADMIN_URL"))
        elif args.operation == "initialize":
            initialize(target, os.environ.get("SYNCRAI_DB_ADMIN_URL"))
        elif args.operation == "upgrade":
            migrate(target, args.history)
        else:
            command.current(configuration(target, args.history))
    except Exception as exc:
        # Driver/library errors can contain connection details; do not dump secrets.
        if isinstance(exc, ValueError) and str(exc).startswith(
            (
                "Unexpected catalog drift",
                "Unexpected schema owner",
                "Unversioned schema",
                "Schema missing",
                "Migrations require",
            )
        ):
            print(str(exc), file=sys.stderr)

        print(
            f"Database operation failed ({type(exc).__name__}); "
            "verify target, credentials, ownership and migration prerequisites.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
