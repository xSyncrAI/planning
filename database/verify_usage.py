"""Disposable PostgreSQL acceptance for batch usage and least privilege."""

# ruff: noqa: E501 -- readable SQL fixtures and acceptance assertions.

import json
from pathlib import Path
from uuid import uuid4

from psycopg.types.json import Jsonb

from database.cluster import DisposableCluster
from database.manage import initialize, migrate

ROOT = Path(__file__).resolve().parents[1]


def seed(c, org, batch):
    job, case, snapshot, run, inv, doc, extraction, parent, task, csv_inv = (
        uuid4() for _ in range(10)
    )
    h = "a" * 64
    c.execute(
        """INSERT INTO workflow.jobs(id,request_id,organization_id,case_id,
        input_payload,input_fingerprint,schema_version,business_pack_id,pack_version)
        VALUES(%s,%s,%s,%s,%s,%s,'v1','p','v1')""",
        (job, uuid4(), org, case, Jsonb({"request": {"batch_id": str(batch)}}), h),
    )
    c.execute(
        "INSERT INTO workflow.matching_runs(organization_id,run_id,configuration,request_limit,spend_limit) VALUES(%s,%s,'{}',10,1)",
        (org, run),
    )
    c.execute(
        "INSERT INTO workflow.matching_batches(organization_id,snapshot_id,configuration_hash,run_id,request_limit,spend_limit) VALUES(%s,%s,%s,%s,6,1)",
        (org, snapshot, h, run),
    )
    c.execute(
        """INSERT INTO workflow.matching_investigations(id,organization_id,snapshot_id,configuration_hash,case_id,input_revision,context_hash,view_hash,owner_job,owner_token,owner_generation)
        VALUES(%s,%s,%s,%s,%s,'1',%s,%s,%s,%s,1)""",
        (inv, org, snapshot, h, case, h, h, job, uuid4()),
    )
    for ordinal, response in [
        (1, {"input_tokens": 100, "output_tokens": 20}),
        (2, None),
    ]:
        c.execute(
            "INSERT INTO workflow.matching_calls VALUES(%s,%s,%s,1,0.01,%s)",
            (inv, ordinal, job, Jsonb(response) if response else None),
        )
    c.execute(
        "INSERT INTO workflow.pdf_documents VALUES(%s,%s,%s,%s,%s,%s,%s)",
        (doc, org, uuid4(), uuid4(), h, h, h),
    )
    c.execute(
        "INSERT INTO workflow.pdf_extractions(id,document_key,generation,configuration,owner_job,owner_token,owner_generation) VALUES(%s,%s,%s,'{}',%s,%s,1)",
        (extraction, doc, uuid4(), job, uuid4()),
    )
    c.execute(
        "INSERT INTO workflow.pdf_calls VALUES(%s,1,%s,1,0.01,%s,NULL)",
        (extraction, job, Jsonb({"input_tokens": 150, "output_tokens": 30})),
    )
    c.execute(
        "INSERT INTO workflow.csv_batches(id,organization_id,batch_id,snapshot_id,input_fingerprint,input_payload) VALUES(%s,%s,%s,%s,%s,'{}')",
        (parent, org, batch, snapshot, h),
    )
    c.execute(
        "INSERT INTO workflow.csv_tasks(id,parent_id,case_ids,input_payload) VALUES(%s,%s,%s,'{}')",
        (task, parent, [case]),
    )
    c.execute(
        """INSERT INTO workflow.csv_investigations(id,organization_id,snapshot_id,configuration_hash,case_id,input_revision,context_hash,view_hash,owner_task,owner_token,owner_generation,state)
        VALUES(%s,%s,%s,%s,%s,'1',%s,%s,%s,%s,1,'running')""",
        (csv_inv, org, snapshot, h, case, h, h, task, uuid4()),
    )
    c.execute(
        "INSERT INTO workflow.csv_matching_calls VALUES(%s,1,%s,1,0.01,%s)",
        (csv_inv, task, Jsonb({"input_tokens": 50, "output_tokens": 40})),
    )


def verify():
    cluster = DisposableCluster().start()
    try:
        initialize(
            cluster.target, cluster.admin_url(), revisions={"workflow": "wf_0009"}
        )
        # Generate the reviewed catalog from the actual migrated disposable DB.
        with cluster.admin() as c:
            c.execute("SET ROLE xs_workflow_owner")
            c.execute(
                (
                    ROOT / "agentic-workflow/migrations/versions/wf_0010/upgrade.sql"
                ).read_text()
            )
            queries = json.loads(
                (ROOT / "agentic-workflow/migrations/catalog-queries.json").read_text()
            )
            catalog = {}
            for kind, query in queries.items():
                catalog[kind] = sorted(
                    json.dumps(tuple(row), default=str)
                    for row in c.execute(query).fetchall()
                    if row[0] == "workflow"
                )
            path = ROOT / "agentic-workflow/migrations/versions/wf_0010/catalog.json"
            if path.exists():
                assert json.loads(path.read_text()) == catalog
            else:
                path.write_text(json.dumps(catalog, indent=2) + "\n")
            c.execute("DROP FUNCTION workflow.batch_usage(uuid,uuid)")
        migrate(cluster.target, "workflow")
        org, batch = uuid4(), uuid4()
        with cluster.admin() as c:
            seed(c, org, batch)
            seed(c, uuid4(), batch)
            seed(c, org, uuid4())
            c.execute("SET ROLE xs_workflow")
            result = c.execute(
                "SELECT workflow.batch_usage(%s,%s)", (org, batch)
            ).fetchone()[0]
            assert (
                result["call_count"],
                result["unknown_usage_calls"],
                result["unconfirmed_calls"],
            ) == (4, 1, 1)
            assert (
                result["input_tokens"],
                result["output_tokens"],
                result["total_tokens"],
            ) == (300, 90, 390)
            assert (
                c.execute(
                    "SELECT workflow.batch_usage(%s,%s)", (org, batch)
                ).fetchone()[0]
                == result
            )
            empty = c.execute(
                "SELECT workflow.batch_usage(%s,%s)", (org, uuid4())
            ).fetchone()[0]
            assert empty["call_count"] == 0 and empty["total_tokens"] == 0
            assert not c.execute(
                "SELECT has_table_privilege('xs_workflow','workflow.matching_calls','SELECT')"
            ).fetchone()[0]
            assert not c.execute(
                "SELECT has_function_privilege('xs_app','workflow.batch_usage(uuid,uuid)','EXECUTE')"
            ).fetchone()[0]
        print(
            "Usage acceptance passed: PDF, legacy and large CSV, retries, unknown usage, stable reads, organization/batch isolation, least privilege and migration catalog."
        )
    finally:
        cluster.close()


if __name__ == "__main__":
    verify()
