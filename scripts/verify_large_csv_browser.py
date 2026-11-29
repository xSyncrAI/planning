"""One owned real Linux stack and 100-invoice browser journey; zero paid calls."""

import json
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

from database.settings import Target
from scripts.verify_demo import ROOT, Project
from scripts.verify_validation_demo import wait_for


def run():
    run_id = secrets.token_hex(4)
    evidence = ROOT / "output/large-csv-acceptance" / run_id
    evidence.mkdir(parents=True)
    with tempfile.TemporaryDirectory(prefix="xs-csv-browser-") as temp:
        project = Project("large-csv", run_id, temp)
        project.env.update(
            SYNCRAI_LARGE_CSV_ENABLED="true", SYNCRAI_WORKFLOW_CSV_ENABLED="true"
        )
        started = time.monotonic()
        try:
            print("CSV browser: preparing one owned real-service stack", flush=True)
            project.demo("accounts", ok=True)
            project.compose(
                "build", "frontend", "workflow", "workflow-worker", "sync-worker"
            )
            project.compose(
                "up",
                "-d",
                "--wait",
                "--wait-timeout",
                "180",
                "--scale",
                "workflow-worker=2",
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
            profile = Path(temp) / ".env.database-analysis.json"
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
            fixture = Path(temp) / "browser.json"
            fixture.write_text(
                json.dumps(
                    {
                        "origin": project.origin,
                        "organization": str(org),
                        "boundaryFiles": [
                            str(p)
                            for p in sorted(
                                (ROOT / "output/openai-demo/large-1000-invoices").glob(
                                    "*.csv"
                                )
                            )
                        ],
                        "passwords": json.loads(
                            (project.config / "demo-owners.json").read_text()
                        ),
                        "evidence": str(evidence),
                        "files": [
                            str(p)
                            for p in sorted(
                                (ROOT / "output/openai-demo/large-100-invoices").glob(
                                    "*.csv"
                                )
                            )
                        ],
                    }
                )
            )
            fixture.chmod(0o600)
            print("CSV browser: uploading and analyzing 100 invoices", flush=True)
            subprocess.run(
                ["node", "acceptance/large-csv.mjs"],
                cwd=ROOT / "frontend",
                env=dict(os.environ, XS_ANALYSIS_FIXTURE=str(fixture)),
                check=True,
                timeout=4800,
            )
            with project.db() as c:
                counts = dict(
                    c.execute(
                        "SELECT last_accepted_outcome,count(*) FROM app.cases WHERE organization_id=%s GROUP BY last_accepted_outcome",
                        (org,),
                    ).fetchall()
                )
                assert counts == {"auto_cleared": 90, "awaiting_review": 10}, counts
                calls = c.execute(
                    "SELECT count(*) FROM workflow.csv_matching_calls"
                ).fetchone()[0]
                assert calls == 0
                assert (
                    c.execute(
                        "SELECT count(*) FROM workflow.csv_tasks WHERE state='completed'"
                    ).fetchone()[0]
                    == 34
                )
                assert (
                    c.execute(
                        "SELECT count(*) FROM workflow.csv_reconciliation_jobs WHERE state='completed'"
                    ).fetchone()[0]
                    == 1
                )
            seconds = round(time.monotonic() - started, 2)
            (evidence / "verification.json").write_text(
                json.dumps(
                    {
                        "platform": "Linux/Compose with macOS browser host",
                        "seconds": seconds,
                        "outcomes": counts,
                        "actual_provider_calls": 0,
                    },
                    indent=2,
                )
                + "\n"
            )
            print(
                "PASS real-service large CSV browser acceptance; duration seconds:",
                seconds,
                "evidence:",
                evidence,
                flush=True,
            )
        except Exception:
            for service in ("api", "workflow", "workflow-worker", "sync-worker"):
                log = project.compose(
                    "logs", "--no-color", "--tail", "30", service, check_result=False
                )
                private = evidence / (service + ".private.log")
                private.write_text(log.stdout + log.stderr)
                private.chmod(0o600)
                for line in log.stdout.splitlines():
                    if "_unavailable" in line or "_failed" in line:
                        print("CSV worker coded log:", line[-160:], flush=True)
                for identifier in project.compose(
                    "ps", "-aq", service, check_result=False
                ).stdout.split():
                    inspected = subprocess.run(
                        ["docker", "inspect", identifier],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    if inspected.returncode == 0:
                        state = json.loads(inspected.stdout)[0]["State"]
                        health = state.get("Health", {})
                        print(
                            "CSV worker health:",
                            service,
                            state.get("Status"),
                            health.get("Status"),
                            [
                                (h.get("ExitCode"), h.get("Output", "")[-100:])
                                for h in health.get("Log", [])[-2:]
                            ],
                            flush=True,
                        )
            try:
                with project.db() as c:
                    for query in [
                        "SELECT state,last_error,count(*) FROM app.sync_jobs GROUP BY 1,2",
                        "SELECT state,last_error,count(*) FROM app.business_promotions GROUP BY 1,2",
                        "SELECT state,terminal_error,count(*) FROM workflow.csv_tasks GROUP BY 1,2",
                        "SELECT state,terminal_error,count(*) FROM workflow.csv_reconciliation_jobs GROUP BY 1,2",
                    ]:
                        print(
                            "CSV browser sanitized state:",
                            c.execute(query).fetchall(),
                            flush=True,
                        )
            except Exception as exc:  # noqa: BLE001
                print(
                    "CSV browser diagnostics unavailable:",
                    type(exc).__name__,
                    flush=True,
                )
            raise
        finally:
            project.remove()
            print("Removed only the owned large CSV browser project", flush=True)


if __name__ == "__main__":
    run()
