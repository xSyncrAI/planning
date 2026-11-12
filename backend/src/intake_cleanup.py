"""Explicit owner-authorized cleanup. Secrets come from environment, never argv."""

import argparse
import os
from uuid import UUID, uuid4

from sqlalchemy import text

from src.authorization import BusinessStore, Permission
from src.intake import expire
from src.intake_storage import canonical, remove_attempt


def cleanup(store, secret, organization, proof, root):
    def execute(c, p):
        expire(c, p)
        rows = c.execute(
            text(
                "SELECT a.id,o.batch_id FROM app.intake_attempts a JOIN "
                "app.intake_operations o ON "
                "o.organization_id=a.organization_id AND "
                "o.id=a.operation_id WHERE a.organization_id=:org AND"
                " a.state<>'admitted' AND a.deadline<=clock_timestamp() AND "
                "a.cleanup_state IN ('pending','failed') FOR UPDATE OF a"
            ),
            dict(org=p.organization_id),
        ).all()
        result = dict(removed=0, failed=0)
        batches = {}
        for attempt, batch_id in rows:
            counts = batches.setdefault(batch_id, dict(removed=0, failed=0))
            try:
                remove_attempt(root, attempt)
                state = "removed"
                result["removed"] += 1
                counts["removed"] += 1
            except (OSError, ValueError):
                state = "failed"
                result["failed"] += 1
                counts["failed"] += 1
            c.execute(
                text(
                    "UPDATE app.intake_attempts SET cleanup_state=:state WHERE id=:id "
                    "AND organization_id=:org"
                ),
                dict(state=state, id=attempt, org=p.organization_id),
            )
        for batch_id, counts in batches.items():
            c.execute(
                text(
                    "INSERT INTO "
                    "app.audit_events(id,organization_id,actor_kind,user_id"
                    ",event_type,correlation_id,metadata)"
                    " VALUES(:id,:org,'owner',:uid,'intake_cleanup',:corr,CAST(:meta "
                    "AS jsonb))"
                ),
                dict(
                    id=uuid4(),
                    org=p.organization_id,
                    uid=p.user_id,
                    corr=uuid4(),
                    meta=canonical(dict(counts, batch_id=str(batch_id))),
                ),
            )
        return result

    return store.run(secret, organization, Permission.WRITE, proof, execute)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Explicit cleanup of expired private intake attempts "
            "in one authorized organization"
        )
    )
    parser.add_argument("--organization", type=UUID, required=True)
    args = parser.parse_args()
    store = None
    try:
        store = BusinessStore(os.environ["SYNCRAI_BUSINESS_DATABASE_FILE"])
        result = cleanup(
            store,
            os.environ["SYNCRAI_OWNER_SESSION"],
            args.organization,
            os.environ["SYNCRAI_OWNER_CSRF"],
            os.environ["SYNCRAI_INTAKE_QUARANTINE_ROOT"],
        )
        print(canonical(result))
        return 1 if result["failed"] else 0
    except Exception:
        print("Cleanup refused or unavailable; no secrets disclosed")
        return 1
    finally:
        if store:
            store.close()


if __name__ == "__main__":
    raise SystemExit(main())
