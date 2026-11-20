"""Explicit operator provisioning; no startup or HTTP side effects."""

# SQL clauses are kept intact for review.
# ruff: noqa: E501

import argparse
import hashlib
import json
from uuid import UUID, uuid4

from sqlalchemy import create_engine, text

# Mirrors the maintained 048 fixture-v0.1-zero-v1 rule contract. These are
# reproducibility inputs only; submission never executes checks or grants clearance.
DEFINITION = {
    "rule_version": "fixture-v0.1-zero-v1",
    "currency": "USD",
    "units": ["EA", "BOX"],
    "quantity_tolerance": "0",
    "price_tolerance": "0",
    "amount_tolerance": "0",
    "money_rounding": "ROUND_HALF_UP",
    "missing_values": "unknown",
    "receipt_allocation": "none",
}


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def install(connection, organization):
    """Requires explicit application-migration authority, never a runtime login."""
    organization = UUID(str(organization))
    connection.exec_driver_sql("SET LOCAL ROLE xs_app_owner")
    connection.execute(
        text("SELECT id FROM app.organizations WHERE id=:org FOR NO KEY UPDATE"),
        dict(org=organization),
    ).one()
    definition = canonical(DEFINITION)
    existing = (
        connection.execute(
            text(
                "SELECT id,definition FROM app.rule_sets WHERE organization_id=:org "
                "AND business_pack_id='procure_to_pay' AND pack_version='fixture-v0.1' "
                "AND rule_version='fixture-v0.1-zero-v1'"
            ),
            dict(org=organization),
        )
        .mappings()
        .first()
    )
    if existing and existing["definition"] != DEFINITION:
        raise ValueError("Existing immutable policy version has different content")
    rule = existing["id"] if existing else uuid4()
    if not existing:
        connection.execute(
            text(
                "INSERT INTO app.rule_sets(id,organization_id,business_pack_id,"
                "pack_version,rule_version,definition) VALUES(:id,:org,"
                "'procure_to_pay','fixture-v0.1','fixture-v0.1-zero-v1',CAST(:d AS jsonb))"
            ),
            dict(id=rule, org=organization, d=definition),
        )
    connection.execute(
        text(
            "INSERT INTO app.analysis_configurations VALUES(:org,:id,"
            "'application-analysis-v1','fixture-v0.1-zero-v1',:hash) "
            "ON CONFLICT DO NOTHING"
        ),
        dict(
            org=organization,
            id=rule,
            hash=hashlib.sha256(definition.encode()).hexdigest(),
        ),
    )
    connection.execute(
        text(
            "INSERT INTO app.analysis_selections VALUES(:org,:id) ON CONFLICT "
            "(organization_id) DO UPDATE SET rule_set_id=excluded.rule_set_id"
        ),
        dict(org=organization, id=rule),
    )
    return rule


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--organization", required=True, type=UUID)
    args = parser.parse_args()
    from database.settings import Target

    target = Target.load(args.config)
    engine = create_engine(target.url("app_migration"), hide_parameters=True)
    try:
        with engine.begin() as c:
            install(c, args.organization)
        print("Installed and selected immutable fixture-v0.1 analysis configuration")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
