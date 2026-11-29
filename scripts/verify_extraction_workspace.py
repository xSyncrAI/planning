"""072 owned Linux/browser acceptance. Default is OFFLINE SDK injection, no paid calls."""

# SQL remains intact for inspection.

import argparse
import json
import os
import re
import secrets
import subprocess
import tempfile
from collections import Counter
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import httpx

from database.settings import Target
from localdev.owner_acceptance.evidence import evidence_path
from scripts.verify_demo import ROOT, Project, passed
from scripts.verify_validation_demo import wait_for


def export_audit(project, evidence, selection, live, *, complete):
    with project.db() as c:
        replay = c.execute(
            "SELECT input_payload,result FROM workflow.jobs WHERE job_kind='pdf' AND state='completed' ORDER BY request_id"
        ).fetchall()
        calls = c.execute(
            "SELECT extraction_id::text,ordinal,reserved::text,response FROM workflow.pdf_calls ORDER BY extraction_id,ordinal"
        ).fetchall()
        totals = c.execute(
            "SELECT requests,reserved::text,spend_limit::text FROM workflow.matching_runs WHERE configuration->>'capability'='pdf-extraction'"
        ).fetchall()
        records = c.execute(
            "SELECT payload FROM app.pdf_interpretations ORDER BY id"
        ).fetchall()
        if complete:
            assert replay and records and calls
            summary = json.loads((evidence / "browser-summary.json").read_text())
            controls = {check.get("control") for check in summary["checks"]}
            if not live:
                assert controls >= {
                    "restart-cached-rerun",
                    "explicit-owner-transient-recovery",
                    "indeterminate-no-redispatch",
                }
                # Exactly three successes, two known-outage attempts and one
                # crash-held reservation. Cache reruns cannot silently add calls.
                assert len(calls) == 6
                assert Counter(
                    record["outcome"] if record else "unrecorded"
                    for _, _, _, record in calls
                ) == {"completed": 3, "server": 2, "unrecorded": 1}
                assert sum(n for n, _, _ in totals) == 6
        assert all(
            n <= selection["run_requests"] and Decimal(cost) <= Decimal(cap)
            for n, cost, cap in totals
        )
        (evidence / "workflow-replay.json").write_text(
            json.dumps([{"envelope": e, "result": r} for e, r in replay], indent=2)
            + "\n"
        )
        (evidence / "provider-audit.json").write_text(
            json.dumps(
                {
                    "mode": "live" if live else "offline-sdk-mock",
                    "acceptance_complete": complete,
                    "configuration": selection,
                    "calls": [
                        {
                            "extraction_id": i,
                            "ordinal": n,
                            "reserved_usd": cost,
                            "record": record,
                        }
                        for i, n, cost, record in calls
                    ],
                    "interpretations": [r[0] for r in records],
                    "reservations": totals,
                },
                indent=2,
            )
            + "\n"
        )


def run(*, live_config=None, key_file=None, outage_only=False, run_label=None):
    if bool(live_config) != bool(key_file):
        raise ValueError(
            "Live acceptance requires both explicit config and private key file"
        )
    live = live_config is not None
    if live:
        from src.contracts.business_v4 import ExtractionConfiguration

        selection = ExtractionConfiguration.model_validate_json(
            Path(live_config).read_text()
        ).model_dump(mode="json")
        if selection["mode"] != "openai":
            raise ValueError("Live acceptance requires explicit openai mode")
    else:
        from src.contracts.business_v4 import ExtractionConfiguration

        selection = ExtractionConfiguration.model_validate_json(
            json.dumps(
                {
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
            )
        ).model_dump(mode="json")
    evidence = ROOT / "tasks/evidence/xSyncrAI-072" / ("live" if live else "offline")
    if run_label:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", run_label):
            raise ValueError("Invalid run label")
        evidence = evidence / run_label
    if outage_only:
        if not live:
            raise ValueError(
                "Outage-only continuation requires explicit live configuration"
            )
        evidence = evidence / "outage-control"
    evidence = evidence_path(evidence)
    evidence.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="xs072-browser-") as temp:
        project = Project("extraction-workspace", secrets.token_hex(4), temp)
        try:
            print(
                "STAGE "
                + ("explicitly authorized live" if live else "OFFLINE SDK mock")
                + " disposable browser environment",
                flush=True,
            )
            project.demo("accounts", ok=True)
            override = {
                "services": {
                    "api": {
                        "environment": {
                            "SYNCRAI_EXTRACTION_CONFIGURATION": json.dumps(selection)
                        }
                    },
                    "workflow": {
                        "environment": {"SYNCRAI_WORKFLOW_EXTRACTION_ENABLED": "true"}
                    },
                    "sync-worker": {
                        "environment": {
                            "SYNCRAI_EXTRACTION_CONFIGURATION": json.dumps(selection)
                        }
                    },
                    "workflow-worker": {
                        "environment": {"SYNCRAI_WORKFLOW_EXTRACTION_ENABLED": "true"}
                    },
                }
            }
            if live:
                override["services"]["workflow-worker"]["environment"].update(
                    SYNCRAI_WORKFLOW_EXTRACTION_KEY_FILE="/run/secrets/extraction_openai",
                    SYNCRAI_WORKFLOW_EXTRACTION_ALLOWED_MODELS=json.dumps(
                        [selection["model"]]
                    ),
                )
                override["services"]["workflow-worker"]["secrets"] = [
                    "extraction_openai"
                ]
                override["secrets"] = {
                    "extraction_openai": {"file": str(Path(key_file).resolve())}
                }
            else:
                override["services"]["workflow-worker"].update(
                    command=["python", "/app/extraction_acceptance_worker.py"],
                    volumes=[
                        str(
                            ROOT
                            / "agentic-workflow/tests/extraction/acceptance_worker.py"
                        )
                        + ":/app/extraction_acceptance_worker.py:ro"
                    ],
                )
            path = Path(temp) / "extraction.compose.json"
            path.write_text(json.dumps(override))
            project.extra_compose_files = [path]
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
            target.host = "127.0.0.1"
            target.port = project.ports["DB"]
            profile = Path(temp) / ".env.database-analysis072.json"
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
                        "worker": project.compose(
                            "ps", "-q", "workflow-worker"
                        ).stdout.strip(),
                        "passwords": json.loads(
                            (project.config / "demo-owners.json").read_text()
                        ),
                        "evidence": str(evidence),
                        "live": live,
                        "outageOnly": outage_only,
                        "model": selection["model"],
                        "pdfs": str(ROOT / "agentic-workflow/examples/extraction"),
                    }
                )
            )
            fixture.chmod(0o600)
            subprocess.run(
                ["node", "acceptance/extraction-pipeline.mjs"],
                cwd=ROOT / "frontend",
                env=dict(os.environ, XS_EXTRACTION_FIXTURE=str(fixture)),
                check=True,
                timeout=650,
            )
            export_audit(project, evidence, selection, live, complete=True)
            passed(
                "072 "
                + ("LIVE" if live else "OFFLINE SDK mock")
                + (
                    " separate browser outage control"
                    if outage_only
                    else " browser upload, durable PDF extraction, guarded persistence and case display"
                )
            )
        except Exception:
            try:
                project.compose("stop", "workflow-worker", check_result=False)
                export_audit(project, evidence, selection, live, complete=False)
                with project.db() as c:
                    for query in (
                        "SELECT state,disposition,last_error,count(*) FROM app.sync_jobs GROUP BY 1,2,3",
                        "SELECT state,last_error,count(*) FROM app.business_promotions GROUP BY 1,2",
                        "SELECT state,terminal_error,count(*) FROM workflow.jobs GROUP BY 1,2",
                    ):
                        print(
                            "072 sanitized state:",
                            c.execute(query).fetchall(),
                            flush=True,
                        )
            except Exception:  # noqa: BLE001 - best-effort diagnostics preserve the original failure
                print("072 sanitized state unavailable", flush=True)
            raise
        finally:
            project.remove()
            assert not project.compose(
                "ps", "-aq", check_result=False
            ).stdout.strip(), "Harness containers remain"
            print(
                "PASS removed only harness-owned 072 services and volumes", flush=True
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-config")
    parser.add_argument("--key-file")
    parser.add_argument("--outage-only", action="store_true")
    parser.add_argument("--run-label")
    args = parser.parse_args()
    run(
        live_config=args.live_config,
        key_file=args.key_file,
        outage_only=args.outage_only,
        run_label=args.run_label,
    )
