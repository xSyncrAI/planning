"""Compare own-schema catalog with the immutable expected revision footprint."""

import json
from pathlib import Path

from sqlalchemy import text


def validate(connection, schema):
    root = Path(__file__).parent
    revision = connection.scalar(
        text("SELECT version_num FROM " + schema + ".alembic_version")
    )
    if revision is None:
        return
    # Revision identifiers are looked up through a fixed local file, never SQL.
    if not revision.replace("_", "").isalnum():
        raise ValueError("Invalid revision identity")
    expected_path = root / "versions" / revision / "catalog.json"
    if not expected_path.is_file():
        raise ValueError("Revision lacks its reviewed catalog expectation")
    queries = json.loads((root / "catalog-queries.json").read_text())
    actual = {}
    for kind, query in queries.items():
        rows = connection.exec_driver_sql(query).fetchall()
        actual[kind] = sorted(
            json.dumps(tuple(row), default=str) for row in rows if row[0] == schema
        )
    expected = json.loads(expected_path.read_text())
    if actual != expected:
        kinds = ", ".join(k for k in expected if expected[k] != actual[k])
        raise ValueError("Unexpected catalog drift in " + schema + ": " + kinds)
