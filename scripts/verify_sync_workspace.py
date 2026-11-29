"""039 isolated real intake/browser/process verification; synthetic contract peer only."""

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
    with tempfile.TemporaryDirectory(prefix="xs039-browser-") as temp:
        project = Project("sync-workspace", secrets.token_hex(4), temp)
        evidence = evidence_path(ROOT / "tasks/evidence/xSyncrAI-039")
        try:
            print("STAGE disposable 039 owner browser environment", flush=True)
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
                "scanner ready",
                lambda: (
                    httpx.get(
                        f"http://127.0.0.1:{project.ports['API']}/health/validation",
                        timeout=10,
                    ).status_code
                    == 200
                ),
                timeout=650,
            )
            from localdev.audit import audit

            identifiers = project.compose("ps", "-q").stdout.split()
            audit(
                json.loads(subprocess.check_output(["docker", "inspect", *identifiers]))
            )
            # Real empty-target reset must stop/restart sync and preserve a neighboring database.
            with project.db("postgres") as c:
                c.execute("CREATE DATABASE xs039_neighbor")
            with project.db("xs039_neighbor") as c:
                c.execute("CREATE TABLE public.sentinel(value text)")
                c.execute("INSERT INTO public.sentinel VALUES('retained')")
            previous_sync = project.compose("ps", "-q", "sync-worker").stdout.strip()
            project.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
            assert (
                project.compose("ps", "-q", "sync-worker").stdout.strip()
                == previous_sync
            )
            project.compose(
                "up", "-d", "--wait", "--wait-timeout", "120", "sync-worker"
            )
            with project.db("xs039_neighbor") as c:
                assert (
                    c.execute("SELECT value FROM public.sentinel").fetchone()[0]
                    == "retained"
                )
            project.demo("accounts", ok=True)
            passed(
                "owned empty demo reset quiesces/restarts sync and preserves neighboring database"
            )
            with project.db() as c:
                org = c.execute(
                    "SELECT organization_id FROM app.memberships m JOIN app.users u ON u.id=m.user_id WHERE u.email_key='owner@alder-demo.test'"
                ).fetchone()[0]
            target = Target.load(project.config / ".env.database-demo.json")
            target.host = "127.0.0.1"
            target.port = project.ports["DB"]
            profile = Path(temp) / ".env.database-sync.json"
            target.save(profile)
            subprocess.run(
                [
                    str(ROOT / "backend/.venv/bin/python"),
                    "-m",
                    "database.configure_analysis",
                    "--config",
                    str(profile),
                    "--organization",
                    str(org),
                ],
                cwd=ROOT,
                check=True,
                timeout=30,
            )
            config = {
                "origin": project.origin,
                "passwords": json.loads(
                    (project.config / "demo-owners.json").read_text()
                ),
                "evidence": str(evidence),
                "mode": "unavailable",
                "sync": project.compose("ps", "-q", "sync-worker").stdout.strip(),
            }
            fixture = Path(temp) / "browser.json"

            def browser():
                fixture.write_text(json.dumps(config))
                fixture.chmod(0o600)
                subprocess.run(
                    ["node", "acceptance/sync-dispatch.mjs"],
                    cwd=ROOT / "frontend",
                    env=dict(os.environ, XS_ANALYSIS_FIXTURE=str(fixture)),
                    check=True,
                    timeout=300,
                )

            browser()
            passed(
                "real workflow explicitly unavailable; owner request retained without outcomes"
            )
            override = Path(temp) / "peer.json"
            override.write_text(
                json.dumps(
                    {
                        "services": {
                            "sync-peer": {
                                "build": {
                                    "context": str(ROOT),
                                    "dockerfile": "backend/Dockerfile",
                                    "target": "sync-peer",
                                },
                                "secrets": ["workflow_service"],
                            },
                            "sync-worker": {
                                "environment": {
                                    "SYNCRAI_WORKFLOW_BASE_URL": "http://sync-peer:8002"
                                }
                            },
                        }
                    }
                )
            )
            project.extra_compose_files = [override]
            project.compose("build", "sync-peer")
            project.compose("up", "-d", "sync-peer")
            project.compose(
                "up",
                "-d",
                "--force-recreate",
                "--wait",
                "--wait-timeout",
                "120",
                "sync-worker",
            )
            config.update(
                mode="peer",
                sync=project.compose("ps", "-q", "sync-worker").stdout.strip(),
                peer=project.compose("ps", "-q", "sync-peer").stdout.strip(),
            )
            browser()
            with project.db() as c:
                rows = c.execute(
                    "SELECT state,count(*) FROM app.sync_jobs GROUP BY state"
                ).fetchall()
                assert dict(rows) == {"completed": 1, "failed": 3}, rows
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.cases WHERE accepted_result_id IS NOT NULL OR last_accepted_outcome IS NOT NULL"
                    ).fetchone()[0]
                    == 0
                )
                assert (
                    c.execute("SELECT count(*) FROM app.sync_results").fetchone()[0]
                    == 1
                )
            passed(
                "contract-peer lost acceptance, sync/peer restart, mixed results and corrupt output rejection; no business outcomes"
            )
        finally:
            project.remove()
            print("Removed only harness-owned 039 project", flush=True)


if __name__ == "__main__":
    run()
