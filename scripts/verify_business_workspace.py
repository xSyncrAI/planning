"""050 real business execution through owned Linux services and browser intake."""

import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

import httpx

from database.settings import Target
from localdev.owner_acceptance.evidence import evidence_path
from scripts.verify_demo import ROOT, Project, passed
from scripts.verify_validation_demo import wait_for


def run():
    with tempfile.TemporaryDirectory(prefix="xs050-browser-") as temp:
        project = Project("business-workspace", secrets.token_hex(4), temp)
        try:
            print("STAGE disposable owner analysis browser environment", flush=True)
            project.demo("accounts", ok=True)
            project.compose(
                "build", "frontend", "workflow", "workflow-worker", "sync-worker"
            )
            project.compose(
                "up",
                "-d",
                "--wait",
                "--wait-timeout",
                "120",
                "frontend",
                "workflow",
                "workflow-worker",
                "sync-worker",
            )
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
            with project.db("postgres") as c:
                c.execute("CREATE DATABASE xs050_neighbor")
            with project.db("xs050_neighbor") as c:
                c.execute("CREATE TABLE public.sentinel(value text)")
                c.execute("INSERT INTO public.sentinel VALUES('retained')")
            fixture = Path(temp) / "browser.json"
            fixture.write_text(
                json.dumps(
                    {
                        "origin": project.origin,
                        "api": project.compose("ps", "-q", "api").stdout.strip(),
                        "worker": project.compose(
                            "ps", "-q", "workflow-worker"
                        ).stdout.strip(),
                        "passwords": json.loads(
                            (project.config / "demo-owners.json").read_text()
                        ),
                        "evidence": str(
                            evidence_path(ROOT / "tasks/evidence/xSyncrAI-050")
                        ),
                    }
                )
            )
            fixture.chmod(0o600)
            subprocess.run(
                ["node", "acceptance/business-pipeline.mjs"],
                cwd=ROOT / "frontend",
                env=dict(os.environ, XS_ANALYSIS_FIXTURE=str(fixture)),
                check=True,
                timeout=650,
            )
            with project.db() as c:
                outcomes = dict(
                    c.execute(
                        "SELECT last_accepted_outcome,count(*) FROM app.cases GROUP BY last_accepted_outcome"
                    ).fetchall()
                )
                assert outcomes.get("auto_cleared", 0) >= 1, outcomes
                assert outcomes.get("awaiting_review", 0) >= 3, outcomes
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.business_explanations"
                    ).fetchone()[0]
                    >= 4
                )
            project.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
            with project.db() as c:
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.business_promotions"
                    ).fetchone()[0]
                    == 0
                )
                assert (
                    c.execute("SELECT count(*) FROM workflow.jobs").fetchone()[0] == 0
                )
            with project.db("xs050_neighbor") as c:
                assert (
                    c.execute("SELECT value FROM public.sentinel").fetchone()[0]
                    == "retained"
                )
            passed(
                "050 real CSV/EML intake, Linux execution, promotion, outage/restart and persisted workspace"
            )
        except Exception:
            with project.db() as c:
                for query in [
                    "SELECT state,disposition,last_error,count(*) FROM app.sync_jobs GROUP BY 1,2,3",
                    "SELECT state,last_error,count(*) FROM app.business_promotions GROUP BY 1,2",
                    "SELECT state,terminal_error,count(*) FROM workflow.jobs GROUP BY 1,2",
                ]:
                    print(
                        "050 sanitized state:", c.execute(query).fetchall(), flush=True
                    )
            raise
        finally:
            project.remove()
            print("Removed only harness-owned 050 project", flush=True)


if __name__ == "__main__":
    run()
