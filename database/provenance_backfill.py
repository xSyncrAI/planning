"""Explicit resumable 026 adoption; never reads original evidence bytes."""

import argparse

from sqlalchemy import create_engine, text

from database.settings import Target

EVENTS = (
    "('intake_admitted','intake_cleanup','validation_"
    "claimed','validation_succeeded','validation_fail"
    "ed','validation_retry_wait','normalization_claim"
    "ed','normalization_succeeded','normalization_fai"
    "led','normalization_retry_wait','normalization_d"
    "eferred','submission_finalized')"
)


def batch(connection, limit=100):
    if not 1 <= limit <= 1000:
        raise ValueError("Invalid batch size")
    # A fixed administrative capability, never owner/client runtime authority.
    connection.exec_driver_sql("SET LOCAL ROLE xs_gate")
    refs = connection.execute(
        text(
            "SELECT r.organization_id,r.id FROM "
            "app.normalization_references r WHERE NOT EXISTS "
            "(SELECT 1 FROM app.field_provenance p WHERE "
            "p.organization_id=r.organization_id AND "
            "p.normalization_reference_id=r.id) ORDER BY r.id LIMIT "
            ":limit"
        ),
        dict(limit=limit),
    ).all()
    for org, ref in refs:
        connection.execute(
            text("SELECT app.record_intake_provenance(:org,:ref)"),
            dict(org=org, ref=ref),
        )
    events = (
        connection.execute(
            text(
                "SELECT e.id FROM app.audit_events e WHERE "
                "e.organization_id IS NOT NULL AND e.event_type IN "
                + EVENTS
                + (
                    " AND NOT EXISTS(SELECT 1 FROM app.intake_event_c"
                    "ontext x WHERE x.event_id=e.id) ORDER BY e.creat"
                    "ed_at,e.id LIMIT :limit"
                )
            ),
            dict(limit=limit),
        )
        .scalars()
        .all()
    )
    for event in events:
        connection.execute(
            text("SELECT app.record_intake_event(:id,true)"), dict(id=event)
        )
    return dict(references=len(refs), events=len(events))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--batch-size", type=int, default=100)
    args = parser.parse_args()
    target = Target.load(args.config)
    engine = create_engine(target.url("app_migration"), hide_parameters=True)
    try:
        while True:
            with engine.begin() as c:
                if c.scalar(
                    text(
                        "SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE "
                        "rolname=session_user"
                    )
                ):
                    raise ValueError("Administrative migration login required")
                counts = batch(c, args.batch_size)
            print("Adopted references={references} events={events}".format(**counts))
            if not any(counts.values()):
                break
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
