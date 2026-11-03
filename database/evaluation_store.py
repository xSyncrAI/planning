"""Evaluator-only inserts into the existing evaluation tables (xSyncrAI-019, design D6).

Uses only what eval_0001 grants: SELECT and INSERT on evaluation tables for the
NOLOGIN capability `xs_evaluator`, reached by `SET LOCAL ROLE` from the evaluator
login (INHERIT FALSE). No privilege is added. The seed itself is never accepted:
callers pass its SHA-256 digest. Real label loading needs harness-supplied runtime
case UUIDs and belongs to the evaluation run (064).
"""

import json
import uuid

from sqlalchemy import text

EVALUATOR_ROLE = "xs_evaluator"


def _as_evaluator(connection):
    connection.exec_driver_sql(f"SET LOCAL ROLE {EVALUATOR_ROLE}")


def register_sealed_dataset(connection, *, version, manifest, seed_digest, frozen_at):
    """Insert one sealed dataset row and return its id.

    `seed_digest` must be a 32-byte SHA-256 digest, never the seed.
    """
    if not isinstance(seed_digest, bytes) or len(seed_digest) != 32:
        raise ValueError("seed_digest must be a 32-byte SHA-256 digest")
    _as_evaluator(connection)
    dataset_id = uuid.uuid4()
    connection.execute(
        text(
            "INSERT INTO evaluation.sealed_datasets"
            "(id,version,manifest,seed_digest,frozen_at) VALUES(:id,:version,"
            "CAST(:manifest AS jsonb),:seed_digest,:frozen_at)"
        ),
        {
            "id": dataset_id,
            "version": version,
            "manifest": json.dumps(manifest, sort_keys=True),
            "seed_digest": seed_digest,
            "frozen_at": frozen_at,
        },
    )
    return dataset_id


def insert_labels(connection, dataset_id, labels):
    """Insert `{case_ref UUID: expected label}` rows for a registered dataset."""
    _as_evaluator(connection)
    rows = [
        {
            "id": uuid.uuid4(),
            "dataset_id": dataset_id,
            "case_ref": case_ref,
            "expected": json.dumps(expected, sort_keys=True),
        }
        for case_ref, expected in labels.items()
    ]
    if rows:
        connection.execute(
            text(
                "INSERT INTO evaluation.labels(id,dataset_id,case_ref,expected) "
                "VALUES(:id,:dataset_id,:case_ref,CAST(:expected AS jsonb))"
            ),
            rows,
        )
    return len(rows)
