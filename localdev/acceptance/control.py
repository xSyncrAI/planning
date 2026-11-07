"""Parent-harness database controls, not HTTP endpoints or runtime capabilities."""

import hashlib
import json
import os
import sys
from pathlib import Path
from uuid import uuid4

import psycopg


def main():
    config = json.loads(open(os.environ["XS_ACCEPTANCE_CONTROL"]).read())
    request = json.load(sys.stdin)
    with psycopg.connect(config["url"], autocommit=True) as c:
        marker = c.execute(
            "SELECT shobj_description(oid,'pg_database') FROM pg_database "
            "WHERE datname=current_database()"
        ).fetchone()[0]
        if marker != "xsyncrai-disposable:" + config["token"]:
            raise ValueError("Unowned database")
        if request["operation"] == "seed":
            uid, org = c.execute(
                "SELECT user_id,organization_id FROM app.memberships WHERE "
                "user_id=(SELECT id FROM app.users WHERE email_key=%s)",
                (request["email"],),
            ).fetchone()
            bid = str(uuid4())
            c.execute(
                "INSERT INTO app.batches(id,organization_id,name,created_by) "
                "VALUES(%s,%s,%s,%s)",
                (bid, org, "Acceptance batch", uid),
            )
            print(json.dumps(dict(org=str(org), id=bid)))
        elif request["operation"] == "expire":
            c.execute(
                "UPDATE app.owner_sessions SET created_at=now()-interval '9 "
                "hours', expires_at=now()-interval '1 hour' WHERE secret_digest=%s",
                (hashlib.sha256(request["cookie"].encode()).digest(),),
            )
            print("{}")
        elif request["operation"] == "snapshot":
            # Hash all security/business state, never return row contents or secrets.
            effects = Path(config["effects"])
            state = [effects.read_text() if effects.exists() else ""]
            for table in [
                "users",
                "user_credentials",
                "memberships",
                "account_tokens",
                "owner_sessions",
                "batches",
                "owner_login_attempts",
                "owner_send_events",
                "recovery_send_events",
                "recovery_attempts",
            ]:
                rows = c.execute(
                    f"SELECT row_to_json(t)::text FROM app.{table} t ORDER BY 1"
                ).fetchall()
                state.append(rows)
            print(
                json.dumps(
                    dict(digest=hashlib.sha256(repr(state).encode()).hexdigest())
                )
            )
        else:
            raise ValueError("Unknown control")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("Harness database control failed", file=sys.stderr)
        sys.exit(1)
