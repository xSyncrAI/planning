"""038 real owner browser/scanner acceptance in a harness-owned Compose project."""

import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

import httpx
from pypdf import PdfWriter

from database.settings import Target
from localdev.owner_acceptance.evidence import evidence_path
from scripts.verify_demo import ROOT, Project, passed
from scripts.verify_validation_demo import wait_for


def run():
    with tempfile.TemporaryDirectory(prefix="xs038-browser-") as temp:
        project = Project("analysis-workspace", secrets.token_hex(4), temp)
        try:
            print("STAGE disposable owner analysis browser environment", flush=True)
            project.demo("accounts", ok=True)
            project.compose("build", "frontend")
            project.compose("up", "-d", "--wait", "--wait-timeout", "120", "frontend")
            wait_for(
                "real scanner/parser ready",
                lambda: (
                    httpx.get(
                        f"http://127.0.0.1:{project.ports['API']}/health/validation",
                        timeout=10,
                    ).status_code
                    == 200
                ),
                timeout=650,
            )
            with project.db() as c:
                org = c.execute(
                    "SELECT organization_id FROM app.memberships m JOIN app.users u ON u.id=m.user_id WHERE u.email_key='owner@alder-demo.test'"
                ).fetchone()[0]
            target = Target.load(project.config / ".env.database-demo.json")
            target.host = "127.0.0.1"
            target.port = project.ports["DB"]
            operator_profile = Path(temp) / ".env.database-analysis.json"
            target.save(operator_profile)
            subprocess.run(
                [
                    str(ROOT / "backend/.venv/bin/python"),
                    "-m",
                    "database.configure_analysis",
                    "--config",
                    str(operator_profile),
                    "--organization",
                    str(org),
                ],
                cwd=ROOT,
                check=True,
                timeout=30,
            )
            pdf = Path(temp) / "deferred.pdf"
            writer = PdfWriter()
            writer.add_blank_page(width=200, height=200)
            writer.write(pdf)
            fixture = Path(temp) / "browser.json"
            fixture.write_text(
                json.dumps(
                    {
                        "origin": project.origin,
                        "api": project.compose("ps", "-q", "api").stdout.strip(),
                        "pdf": str(pdf),
                        "passwords": json.loads(
                            (project.config / "demo-owners.json").read_text()
                        ),
                        "evidence": str(
                            evidence_path(ROOT / "tasks/evidence/xSyncrAI-038")
                        ),
                    }
                )
            )
            fixture.chmod(0o600)
            subprocess.run(
                ["node", "acceptance/analysis-start.mjs"],
                cwd=ROOT / "frontend",
                env=dict(os.environ, XS_ANALYSIS_FIXTURE=str(fixture)),
                check=True,
                timeout=300,
            )
            with project.db() as c:
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.analysis_submissions"
                    ).fetchone()[0]
                    == 1
                )
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.analysis_deliveries WHERE state='pending'"
                    ).fetchone()[0]
                    == 1
                )
            passed(
                "038 real upload, scanning, normalization, finalization, browser submission and recovery"
            )
        finally:
            project.remove()
            print("Removed only harness-owned 038 project", flush=True)


if __name__ == "__main__":
    run()
