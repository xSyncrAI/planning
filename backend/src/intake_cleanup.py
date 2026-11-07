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
        rows = (
            c.execute(
                text(
                    "SELECT id FROM app.intake_attempts WHERE organization_id=:org AND"
                    " state<>'admitted' AND deadline<=clock_timestamp() AND "
                    "cleanup_state IN ('pending','failed') FOR UPDATE"
                ),
                dict(org=p.organization_id),
            )
            .scalars()
            .all()
        )
        result = dict(removed=0, failed=0)
        for attempt in rows:
            try:
                remove_attempt(root, attempt)
                state = "removed"
                result["removed"] += 1
            except (OSError, ValueError):
                state = "failed"
                result["failed"] += 1
            c.execute(
                text(
                    "UPDATE app.intake_attempts SET cleanup_state=:state WHERE id=:id "
                    "AND organization_id=:org"
                ),
                dict(state=state, id=attempt, org=p.organization_id),
            )
        c.execute(
            text(
                "INSERT INTO "
                "app.audit_events(id,organization_id,actor_kind,user_id,event_type,correlation_id,metadata)"
                " VALUES(:id,:org,'owner',:uid,'intake_cleanup',:corr,CAST(:meta "
                "AS jsonb))"
            ),
            dict(
                id=uuid4(),
                org=p.organization_id,
                uid=p.user_id,
                corr=uuid4(),
                meta=canonical(result),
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
