"""054 real browser/scanner acceptance; only uniquely owned disposable projects."""

import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

import httpx
from pypdf import PdfWriter

from localdev.owner_acceptance.evidence import evidence_path
from scripts.verify_demo import ROOT, Project, passed
from scripts.verify_validation_demo import wait_for


def run():
    with tempfile.TemporaryDirectory(prefix="xs054-workspace-") as temp:
        project = Project("intake-workspace", secrets.token_hex(4), temp)
        try:
            print(
                "STAGE build and initialize disposable intake environment", flush=True
            )
            project.demo("accounts", ok=True)
            project.compose("build", "frontend")
            project.compose("up", "-d", "--wait", "--wait-timeout", "120", "frontend")
            wait_for(
                "real scanner and isolated parser ready",
                lambda: (
                    httpx.get(
                        f"http://127.0.0.1:{project.ports['API']}/health/validation",
                        timeout=10,
                    ).status_code
                    == 200
                ),
                timeout=650,
            )
            # Give the synthetic Alder owner a second read-only membership to test switching.
            with project.db() as c:
                c.execute(
                    "INSERT INTO app.memberships(id,organization_id,user_id,role) "
                    "SELECT %s,m.organization_id,u.id,'viewer' FROM app.users u "
                    "CROSS JOIN app.memberships m JOIN app.users other "
                    "ON other.id=m.user_id WHERE u.email_key='owner@alder-demo.test' "
                    "AND other.email_key='owner@birch-demo.test'",
                    (uuid4(),),
                )
            pdf = Path(temp) / "safe.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=200, height=200)
            writer.write(pdf)
            fixture = Path(temp) / "browser.json"
            fixture.write_text(
                json.dumps(
                    {
                        "origin": project.origin,
                        "pdf": str(pdf),
                        "passwords": json.loads(
                            (project.config / "demo-owners.json").read_text()
                        ),
                        "scanner": project.compose(
                            "ps", "-q", "scanner"
                        ).stdout.strip(),
                        "evidence": str(
                            evidence_path(ROOT / "tasks/evidence/xSyncrAI-054")
                        ),
                        "phase": "owner",
                    }
                )
            )
            fixture.chmod(0o600)
            env = dict(os.environ, XS_INTAKE_FIXTURE=str(fixture))
            for phase in ["owner", "viewer"]:
                if phase == "viewer":
                    with project.db() as c:
                        c.execute(
                            "UPDATE app.memberships SET role='viewer' WHERE user_id=(SELECT id FROM app.users WHERE email_key='owner@alder-demo.test')"
                        )
                    value = json.loads(fixture.read_text())
                    value["phase"] = "viewer"
                    fixture.write_text(json.dumps(value))
                print("STAGE live " + phase + " browser acceptance", flush=True)
                subprocess.run(
                    ["node", "acceptance/intake-workspace.mjs"],
                    cwd=ROOT / "frontend",
                    env=env,
                    check=True,
                    timeout=300,
                )
            passed("054 browser acceptance")
        finally:
            project.remove()
            print("Removed only harness-owned 054 project", flush=True)


if __name__ == "__main__":
    run()
