"""058 owner decisions in an exclusively owned synthetic Compose environment."""

import hashlib
import json
import os
import re
import secrets
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

import httpx

from database.settings import Target
from localdev.owner_acceptance.evidence import evidence_path
from scripts.verify_demo import ROOT, Project
from scripts.verify_validation_demo import wait_for


def source_digest():
    digest = hashlib.sha256()
    for path in sorted((ROOT / "frontend/src").rglob("*")):
        if path.is_file() and ".test" not in path.name:
            digest.update(str(path.relative_to(ROOT)).encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def run(complete_review=False, evidence_label=None, owner_journey=False):
    if evidence_label is not None and not re.fullmatch(
        r"[A-Za-z0-9_-]{1,64}", evidence_label
    ):
        raise ValueError("Invalid evidence label")
    with tempfile.TemporaryDirectory(prefix="xs058-decisions-") as temp:
        project = Project("decision-workspace", secrets.token_hex(4), temp)
        source = source_digest()
        print("Frontend source SHA256 " + source, flush=True)
        try:
            print("STAGE disposable 058 decision services", flush=True)
            project.demo("accounts", ok=True)
            if complete_review:
                selection = {
                    "mode": "openai",
                    "model": "gpt-4.1-mini-2025-04-14",
                    "parser_version": "pdf-regions-v1/pdfplumber-0.11.10",
                    "limits": {
                        "batch_requests": 6,
                        "input_tokens": 12000,
                        "output_tokens": 8192,
                    },
                    "authorized_run_id": str(uuid4()),
                    "run_requests": 12,
                    "run_spend_usd": "0.50",
                    "batch_spend_usd": "0.25",
                    "input_usd_per_million": "1",
                    "output_usd_per_million": "2",
                }
                override = {
                    "services": {
                        "api": {
                            "environment": {
                                "SYNCRAI_EXTRACTION_CONFIGURATION": json.dumps(
                                    selection
                                )
                            }
                        },
                        "sync-worker": {
                            "environment": {
                                "SYNCRAI_EXTRACTION_CONFIGURATION": json.dumps(
                                    selection
                                )
                            }
                        },
                        "workflow": {
                            "environment": {
                                "SYNCRAI_WORKFLOW_EXTRACTION_ENABLED": "true"
                            }
                        },
                        "workflow-worker": {
                            "environment": {
                                "SYNCRAI_WORKFLOW_EXTRACTION_ENABLED": "true"
                            },
                            "command": [
                                "python",
                                "/app/extraction_acceptance_worker.py",
                            ],
                            "volumes": [
                                str(
                                    ROOT
                                    / "agentic-workflow/tests/extraction/acceptance_worker.py"
                                )
                                + ":/app/extraction_acceptance_worker.py:ro"
                            ],
                        },
                    }
                }
                override_path = Path(temp) / "review.compose.json"
                override_path.write_text(json.dumps(override))
                project.extra_compose_files = [override_path]
            project.compose(
                "build", "api", "frontend", "workflow", "workflow-worker", "sync-worker"
            )
            project.compose(
                "up",
                "-d",
                "--wait",
                "--wait-timeout",
                "120",
                "api",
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
            target.host, target.port = "127.0.0.1", project.ports["DB"]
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
            evidence = (
                ROOT
                / "tasks/evidence/xSyncrAI-058"
                / ("functionality" if complete_review else "decisions")
            )
            if evidence_label:
                evidence = evidence / evidence_label
            evidence = evidence_path(evidence)
            fixture = Path(temp) / "browser.json"
            fixture.touch(mode=0o600)
            fixture.write_text(
                json.dumps(
                    {
                        "origin": project.origin,
                        "org": str(org),
                        "frontend_source_sha256": source,
                        "mail_origin": f"http://127.0.0.1:{project.ports['MAIL']}",
                        "passwords": json.loads(
                            (project.config / "demo-owners.json").read_text()
                        ),
                        "evidence": str(evidence),
                        "complete_review": complete_review,
                        "owner_journey": owner_journey,
                        "worker": project.compose(
                            "ps", "-q", "workflow-worker"
                        ).stdout.strip(),
                        "pdfs": str(ROOT / "agentic-workflow/examples/extraction"),
                    }
                )
            )
            subprocess.run(
                ["node", "acceptance/case-decisions.mjs"],
                cwd=ROOT / "frontend",
                env=dict(os.environ, XS_DECISION_FIXTURE=str(fixture)),
                check=True,
                timeout=900,
            )
            if owner_journey:
                project.compose("restart", "api")
                wait_for(
                    "069 restarted API",
                    lambda: (
                        httpx.get(
                            f"http://127.0.0.1:{project.ports['API']}/health", timeout=5
                        ).status_code
                        == 200
                    ),
                    timeout=60,
                )
                subprocess.run(
                    ["node", "acceptance/owner-persistence.mjs"],
                    cwd=ROOT / "frontend",
                    env=dict(os.environ, XS_DECISION_FIXTURE=str(fixture)),
                    check=True,
                    timeout=120,
                )
            if complete_review:
                data = json.loads(fixture.read_text())
                with project.db() as c:
                    user = c.execute(
                        "SELECT id FROM app.users WHERE email_key='owner@alder-demo.test'"
                    ).fetchone()[0]
                    case = c.execute(
                        "SELECT id FROM app.cases WHERE organization_id=%s ORDER BY id LIMIT 1",
                        (org,),
                    ).fetchone()[0]
                    c.execute(
                        "UPDATE app.memberships SET role='viewer' WHERE organization_id=%s AND user_id=%s",
                        (org, user),
                    )
                signal = Path(temp) / "access-signal"
                signal.write_text("waiting")
                data.update(access_case=str(case), access_signal=str(signal))
                fixture.write_text(json.dumps(data))
                process = subprocess.Popen(
                    ["node", "acceptance/case-review-access.mjs"],
                    cwd=ROOT / "frontend",
                    env=dict(os.environ, XS_DECISION_FIXTURE=str(fixture)),
                )
                try:
                    deadline = time.monotonic() + 90
                    while signal.read_text() != "ready":
                        if process.poll() is not None or time.monotonic() > deadline:
                            raise RuntimeError(
                                "Viewer browser handshake did not complete"
                            )
                        time.sleep(0.2)
                    with project.db() as c:
                        c.execute(
                            "DELETE FROM app.memberships WHERE organization_id=%s AND user_id=%s",
                            (org, user),
                        )
                    signal.write_text("revoked")
                    if process.wait(timeout=90) != 0:
                        raise RuntimeError("Revoked browser verification failed")
                finally:
                    if process.poll() is None:
                        process.terminate()
                        process.wait(timeout=10)
            with project.db() as c:
                assert (
                    c.execute("SELECT count(*) FROM app.decision_receipts").fetchone()[
                        0
                    ]
                    >= 5
                )
            if owner_journey:
                with project.db() as c:
                    assert c.execute("SELECT count(*) FROM app.cases").fetchone()[0] > 0
                    input_documents = [
                        {"id": str(row[0]), "sha256": row[1], "bytes": row[2]}
                        for row in c.execute(
                            "SELECT d.id,d.content_hash,d.byte_count FROM app.documents d WHERE organization_id=%s ORDER BY id",
                            (org,),
                        )
                    ]
                    heads = {
                        schema: [
                            r[0]
                            for r in c.execute(
                                "SELECT version_num FROM " + schema + ".alembic_version"
                            )
                        ]
                        for schema in ("app", "workflow", "evaluation")
                    }
                (evidence / "deployment.json").write_text(
                    json.dumps(
                        {
                            "migration_heads": heads,
                            "input_documents": input_documents,
                            "images": json.loads(
                                project.compose("images", "--format", "json").stdout
                            ),
                        },
                        indent=2,
                    )
                )
            print("PASS real 058 immutable receipts retained", flush=True)
        finally:
            project.remove()
            assert not project.compose("ps", "-aq", check_result=False).stdout.strip()
            print("PASS removed only owned 058 decision resources", flush=True)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--complete-review", action="store_true")
    parser.add_argument("--evidence-label")
    args = parser.parse_args()
    run(args.complete_review, args.evidence_label)
