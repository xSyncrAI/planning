"""Fault controls available only in a harness-created private Compose profile."""

import sys
from uuid import UUID, uuid4

import psycopg

from localdev.manage import PRIVATE, admin_url, target


def main():
    operation, request_id = sys.argv[1:]
    request_id = UUID(request_id)
    if not (PRIVATE / "verification").is_file():
        raise ValueError("Disposable verification profile required")
    t = target()
    with psycopg.connect(admin_url(t)) as c:
        job = c.execute(
            "SELECT id,state FROM workflow.jobs WHERE request_id=%s", (request_id,)
        ).fetchone()
        if job is None or job[1] != "queued":
            raise ValueError("Expected isolated queued fixture")
        # Worker is stopped by the owning harness before these controls run.
        count = 3 if operation == "exhaust" else 1
        for i in range(count):
            c.execute(
                "UPDATE workflow.jobs SET available_at=clock_timestamp()"
                "-interval '1 second' WHERE id=%s",
                (job[0],),
            )
            token = uuid4()
            claimed = c.execute(
                "SELECT id,lease_generation FROM workflow.claim(%s)", (token,)
            ).fetchone()
            if claimed is None or claimed[0] != job[0]:
                raise ValueError("Unexpected fixture claim")
            if operation == "transient" or (operation == "exhaust" and i < 2):
                assert c.execute(
                    "SELECT workflow.fail(%s,%s,%s,'provider_unavailable',true)",
                    (job[0], token, claimed[1]),
                ).fetchone()[0]
            else:
                c.execute(
                    "UPDATE workflow.jobs SET lease_expires_at=clock_timestamp()"
                    "-interval '1 second' WHERE id=%s",
                    (job[0],),
                )
        print("Controlled fixture ready")


if __name__ == "__main__":
    main()
