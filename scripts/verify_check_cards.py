"""076 browser acceptance on exclusively owned real Compose services."""

import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from database.verify_check_outcomes import populate
from localdev.owner_acceptance.evidence import evidence_path
from scripts.verify_demo import ROOT, Project
from scripts.verify_queue_refresh import business_snapshot


def run():
    with tempfile.TemporaryDirectory(prefix="xs076-browser-") as temp:
        project = Project("check-cards", secrets.token_hex(4), temp)
        try:
            print("STAGE build disposable 076 real-session services", flush=True)
            project.demo("accounts", ok=True)
            project.compose("build", "frontend")
            project.compose("up", "-d", "--wait", "--wait-timeout", "120", "frontend")
            org, f, _, _, _, result, _ = populate(SimpleNamespace(admin=project.db))
            with project.db() as c:
                owner = c.execute(
                    "SELECT id FROM app.users WHERE email_key='owner@alder-demo.test'"
                ).fetchone()[0]
                c.execute("DELETE FROM app.memberships WHERE user_id=%s", (owner,))
                c.execute(
                    "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'viewer')",
                    (uuid4(), org, owner),
                )
                c.execute(
                    "UPDATE app.organizations SET name='Outcome cards' WHERE id=%s",
                    (org,),
                )
                canonical = c.execute(
                    "SELECT canonical_check_id FROM app.check_results WHERE result_id=%s AND check_type=%s",
                    (result, "unit_price_vs_po"),
                ).fetchone()[0]
                explanation = {
                    "case_findings": [str(canonical)],
                    "findings": [
                        {
                            "check_id": str(canonical),
                            "sentence": "Synthetic retained price comparison. Invoice 105.00; purchase order 100.00.",
                        }
                    ],
                }
                c.execute(
                    "INSERT INTO app.business_explanations(organization_id,case_id,result_id,payload) VALUES(%s,%s,%s,%s)",
                    (org, f["case"], result, json.dumps(explanation)),
                )
            config = {
                "origin": project.origin,
                "org": str(org),
                "case": str(f["case"]),
                "passwords": json.loads(
                    (project.config / "demo-owners.json").read_text()
                ),
                "evidence": str(evidence_path(ROOT / "tasks/evidence/xSyncrAI-076")),
            }
            fixture = Path(temp) / "browser.json"
            fixture.touch(mode=0o600)
            fixture.write_text(json.dumps(config))
            before = business_snapshot(project)
            subprocess.run(
                ["node", "acceptance/check-cards.mjs"],
                cwd=ROOT / "frontend",
                env=dict(os.environ, XS_CASE_FIXTURE=str(fixture)),
                check=True,
                timeout=240,
            )
            after = business_snapshot(project)
            assert after == before, "Browser read fingerprint changed: " + str(
                [k for k in before if before[k] != after[k]]
            )
            print(
                "PASS 076 actual-service browser and unchanged business fingerprint",
                flush=True,
            )
        finally:
            project.remove()
            assert not project.compose(
                "ps", "-aq", check_result=False
            ).stdout.strip(), "Harness containers remain"
            print("PASS removed 076 harness-owned containers and volumes", flush=True)


if __name__ == "__main__":
    run()
