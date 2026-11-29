"""053 browser acceptance; uniquely owned synthetic service project, no retained target."""

import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from database.verify_validation import seed
from localdev.owner_acceptance.evidence import evidence_path
from scripts.verify_case_workspace import populate
from scripts.verify_demo import ROOT, Project, passed


def run():
    with tempfile.TemporaryDirectory(prefix="xs053-browser-") as temp:
        project = Project("overview-workspace", secrets.token_hex(4), temp)
        try:
            print("STAGE disposable Overview services", flush=True)
            project.demo("accounts", ok=True)
            project.compose("build", "frontend")
            project.compose("up", "-d", "--wait", "--wait-timeout", "120", "frontend")
            org, doc = seed(
                SimpleNamespace(admin=project.db),
                document_state="validated",
                admitted=False,
            )
            batch, case = populate(project, org, doc)
            with project.db() as c:
                owner = c.execute(
                    "SELECT id FROM app.users WHERE email_key='owner@alder-demo.test'"
                ).fetchone()[0]
                c.execute("DELETE FROM app.memberships WHERE user_id=%s", (owner,))
                c.execute(
                    "UPDATE app.organizations SET name='Overview synthetic workspace' WHERE id=%s",
                    (org,),
                )
                c.execute(
                    "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'owner')",
                    (uuid4(), org, owner),
                )
            config = {
                "origin": project.origin,
                "org": str(org),
                "batch": batch,
                "case": case,
                "passwords": json.loads(
                    (project.config / "demo-owners.json").read_text()
                ),
                "evidence": str(evidence_path(ROOT / "tasks/evidence/xSyncrAI-053")),
            }
            fixture = Path(temp) / "browser.json"
            fixture.touch(mode=0o600)
            for role in ("owner", "reviewer", "viewer"):
                with project.db() as c:
                    c.execute(
                        "UPDATE app.memberships SET role=%s WHERE organization_id=%s AND user_id=%s",
                        (role, org, owner),
                    )
                config["role"] = role
                fixture.write_text(json.dumps(config))
                subprocess.run(
                    ["node", "acceptance/overview-workspace.mjs"],
                    cwd=ROOT / "frontend",
                    env=dict(os.environ, XS_OVERVIEW_FIXTURE=str(fixture)),
                    check=True,
                    timeout=240,
                )
            passed("053 real operational Overview, owner and read-only roles")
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
