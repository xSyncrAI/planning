"""075 real-session browser acceptance in an exclusively harness-owned project."""

import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from database.verify_cases import fixtures
from database.verify_validation import seed
from localdev.owner_acceptance.evidence import evidence_path
from scripts.verify_demo import ROOT, Project, passed


def populate(project, org, doc):
    """Test-only persisted cases, never invoked from an application endpoint."""
    fs, batch, user = fixtures(
        SimpleNamespace(admin=project.db),
        org,
        doc,
        42,
        header_values=[
            (None if i == 11 else "4200.01", "EUR" if i == 10 else "USD")
            for i in range(42)
        ],
    )
    with project.db() as c:
        rule, snapshot, analysis = [uuid4() for _ in range(3)]
        c.execute(
            "INSERT INTO app.rule_sets(id,organization_id,business_pack_id,pack_version,rule_version,definition) VALUES(%s,%s,'procure_to_pay','1','1','{}')",
            (rule, org),
        )
        c.execute(
            "INSERT INTO app.batch_snapshots(id,organization_id,batch_id,context_version,schema_version,composition,content_fingerprint) VALUES(%s,%s,%s,1,'1',%s,%s)",
            (
                snapshot,
                org,
                batch,
                json.dumps(
                    {
                        "registry": [],
                        "reference_records": [],
                        "receipts": [],
                        "links": [],
                        "findings": [],
                        "completeness": {},
                    }
                ),
                "a" * 64,
            ),
        )
        c.execute(
            "INSERT INTO app.snapshot_analyses(id,organization_id,batch_id,snapshot_id,rule_set_id,execution_key,evaluator_version) VALUES(%s,%s,%s,%s,%s,'browser075','1')",
            (analysis, org, batch, snapshot, rule),
        )
        for i, f in enumerate(fs):
            # Retain pending cases and explicitly publish accepted fixture results for others.
            if i < 3:
                continue
            request, result = uuid4(), uuid4()
            c.execute(
                "INSERT INTO app.analysis_requests(id,organization_id,case_id,batch_id,case_revision_id,snapshot_analysis_id,idempotency_key,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,expected_case_version) VALUES(%s,%s,%s,%s,%s,%s,'browser075','{}',%s,'1','procure_to_pay','1',1)",
                (request, org, f["case"], batch, f["revision"], analysis, "b" * 64),
            )
            c.execute(
                "INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition) VALUES(%s,%s,%s,%s,'{\"transport_version\":\"synthetic-legacy\"}',%s,'accepted')",
                (result, org, f["case"], request, "c" * 64),
            )
            outcome = (
                "auto_cleared"
                if i in (3, 7)
                else "human_resolved"
                if i == 4
                else "awaiting_review"
            )
            c.execute(
                "UPDATE app.cases SET accepted_result_id=%s,last_accepted_outcome=%s,processing=%s,accepted_is_stale=%s,rejected_at=CASE WHEN %s THEN now() END WHERE id=%s",
                (
                    result,
                    outcome,
                    "failed" if i == 7 else "completed",
                    i == 6,
                    i == 5,
                    f["case"],
                ),
            )
            c.execute(
                "INSERT INTO app.check_results(id,organization_id,case_id,result_id,line_id,check_type,execution_state,result,reason_code,compared_values) VALUES(%s,%s,%s,%s,%s,'price','completed','fail','price_mismatch','{}')",
                (uuid4(), org, f["case"], result, f["line"]),
            )
            if i == 8:
                c.execute(
                    "INSERT INTO app.case_decisions(id,organization_id,case_id,actor_id,kind,authority_basis,rationale,expected_version,idempotency_key,payload_fingerprint) VALUES(%s,%s,%s,%s,'request_more','synthetic fixture','Synthetic request for information',1,'browser075',%s)",
                    (uuid4(), org, f["case"], user, "d" * 64),
                )
    return str(batch), str(fs[0]["case"])


def business_snapshot(project):
    # Session touches are outside business evidence/case ownership.
    return {
        k: v
        for k, v in project.snapshot().items()
        if k.startswith("app.")
        and not any(
            x in k
            for x in (
                "session",
                "audit",
                "rate_limit",
                "user",
                "credential",
                "membership",
                "owner_",
            )
        )
    }


def run():
    with tempfile.TemporaryDirectory(prefix="xs075-browser-") as temp:
        project = Project("queue-refresh", secrets.token_hex(4), temp)
        try:
            print("STAGE build disposable real-session environment", flush=True)
            project.demo("accounts", ok=True)
            project.compose("build", "frontend")
            project.compose("up", "-d", "--wait", "--wait-timeout", "120", "frontend")
            cluster = SimpleNamespace(admin=project.db)
            org, doc = seed(cluster, document_state="validated", admitted=False)
            foreign, foreign_doc = seed(
                cluster, document_state="validated", admitted=False
            )
            (org, doc), (foreign, foreign_doc) = sorted(
                [(org, doc), (foreign, foreign_doc)], key=lambda pair: str(pair[0])
            )
            with project.db() as c:
                c.execute(
                    "UPDATE app.organizations SET name='Queue A' WHERE id=%s", (org,)
                )
                c.execute(
                    "UPDATE app.organizations SET name='Queue B' WHERE id=%s",
                    (foreign,),
                )
                owner = c.execute(
                    "SELECT id FROM app.users WHERE email_key='owner@alder-demo.test'"
                ).fetchone()[0]
                c.execute("DELETE FROM app.memberships WHERE user_id=%s", (owner,))
                for target in (org, foreign):
                    c.execute(
                        "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'viewer')",
                        (uuid4(), target, owner),
                    )
            config = {
                "origin": project.origin,
                "org": str(org),
                "other": str(foreign),
                "passwords": json.loads(
                    (project.config / "demo-owners.json").read_text()
                ),
                "evidence": str(evidence_path(ROOT / "tasks/evidence/xSyncrAI-075")),
                "phase": "empty",
            }
            fixture = Path(temp) / "browser.json"
            fixture.touch(mode=0o600)
            env = dict(os.environ, XS_CASE_FIXTURE=str(fixture))

            def browser():
                fixture.write_text(json.dumps(config))
                subprocess.run(
                    ["node", "acceptance/queue-refresh.mjs"],
                    cwd=ROOT / "frontend",
                    env=env,
                    check=True,
                    timeout=240,
                )

            browser()
            config["batch"], config["case"] = populate(project, org, doc)
            _, config["foreign_case"] = populate(project, foreign, foreign_doc)
            config["phase"] = "populated"
            before = business_snapshot(project)
            browser()
            assert before == business_snapshot(project), (
                "Case browsing changed business data"
            )
            passed("075 browser acceptance and business read-only fingerprint")
        finally:
            project.remove()
            assert not project.compose(
                "ps", "-aq", check_result=False
            ).stdout.strip(), "Harness containers remain"
            print(
                "PASS removed exclusively harness-owned containers/volumes", flush=True
            )


if __name__ == "__main__":
    run()
