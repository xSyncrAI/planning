"""Explicit manual OpenAI demo setup; no automatic upload or analysis submission."""

# SQL and synthetic CSV records stay intact for inspection.
# ruff: noqa: E501

import argparse
import csv
import json
import os
import subprocess
import time
from pathlib import Path
from uuid import uuid4

import httpx
from database.settings import Target
from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from src.analysis_policy import install
from src.contracts.business_v3 import MatchingConfiguration

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / ".env.compose-demo"
CONTROL = ROOT / ".env.openai-demo"
PROJECT = "xsyncrai-demo"
OUTPUT = ROOT / "output/openai-demo"


class DemoError(ValueError):
    pass


def selection(private, spend, requests):
    path = private / "matching-run.json"
    if path.exists():
        config = MatchingConfiguration.model_validate_json(path.read_text())
        if config.run_spend_usd != spend or config.run_requests != requests:
            raise DemoError(
                "Existing demo limits differ; restart with the original limits. Budgets are never reset automatically."
            )
        return config
    config = MatchingConfiguration.model_validate_json(
        json.dumps(
            dict(
                mode="openai",
                model="gpt-6-luna",
                prompt_version="matching-prompt-v2",
                authorized_run_id=str(uuid4()),
                run_requests=requests,
                run_spend_usd=spend,
                batch_spend_usd=spend,
                input_usd_per_million="0.25",
                output_usd_per_million="1.00",
                limits=dict(case_requests=8, batch_requests=24, input_tokens=32768),
            )
        )
    )
    private.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(config.model_dump_json(indent=2) + "\n")
    return config


def files(folder):
    folder.mkdir(parents=True, exist_ok=True)
    headers = "source_invoice_record_id,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount".split(
        ","
    )
    rows = [
        [
            "r1",
            "INV-7101",
            "VEND-017",
            "Synthetic Supply",
            "12 Test Way",
            "PO-1",
            "2026-11-19",
            "USD",
            "0",
            "0",
            "0",
            "40",
            "1",
            "1",
            "ITEM-1",
            "2",
            "EA",
            "20",
            "40",
        ],
        [
            "r2",
            "INV-7102",
            "VEND-018",
            "",
            "",
            "",
            "2026-11-19",
            "USD",
            "0",
            "0",
            "0",
            "40",
            "1",
            "",
            "",
            "2",
            "EA",
            "20",
            "40",
        ],
        [
            "r3",
            "INV-7103",
            "SUP-1",
            "Synthetic Supply",
            "12 Test Way",
            "PO-1",
            "2026-11-19",
            "USD",
            "0",
            "0",
            "0",
            "40",
            "1",
            "1",
            "ITEM-1",
            "2",
            "EA",
            "20",
            "40",
        ],
    ]
    with (folder / "invoice.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)
        writer.writerows(rows)
    for name, content in {
        "supplier.csv": "supplier_id,supplier_name,email_domain,remit_to_address\r\nSUP-1,Synthetic Supply,,12 Test Way\r\n",
        "po.csv": "po_number,supplier_id,po_date,currency,po_line_number,item_code,description,ordered_quantity,unit,unit_price\r\nPO-1,SUP-1,2026-11-01,USD,1,ITEM-1,Synthetic component,100,EA,20\r\n",
        "receipt.csv": "receipt_id,receipt_line_id,receipt_date,supplier_id,po_number,po_line_number,item_code,received_quantity,unit\r\nR-1,1,2026-11-02,SUP-1,PO-1,1,ITEM-1,100,EA\r\n",
    }.items():
        (folder / name).write_bytes(content.encode())


def environment(config):
    env = dict(os.environ)
    for name in ("COMPOSE_FILE", "COMPOSE_PROJECT_NAME", "SYNCRAI_CONFIG_DIR"):
        if env.get(name):
            raise DemoError(
                "Unset COMPOSE_FILE, COMPOSE_PROJECT_NAME and SYNCRAI_CONFIG_DIR for the fixed demo target."
            )
    env["SYNCRAI_CONFIG_DIR"] = str(PRIVATE)
    for service, default in (
        ("UI", 5183),
        ("API", 8010),
        ("WORKFLOW", 8011),
        ("DB", 5443),
        ("MAIL", 8035),
    ):
        port = int(env.get(f"SYNCRAI_DEMO_{service}_PORT", default))
        if not 1 <= port <= 65535:
            raise DemoError("Invalid demo port")
        env[f"SYNCRAI_{service}_PORT"] = str(port)
    env.update(
        SYNCRAI_MATCHING_CONFIGURATION=config.model_dump_json(),
        SYNCRAI_WORKFLOW_MATCHING_ALLOWED_MODELS=json.dumps([config.model]),
        SYNCRAI_MATCHING_KEY_FILE=str(CONTROL / "matching-openai-key"),
    )
    env.setdefault("SYNCRAI_LARGE_CSV_ENABLED", "true")
    env.setdefault("SYNCRAI_WORKFLOW_CSV_ENABLED", "true")
    return env


def compose(env, *args):
    subprocess.run(
        [
            "docker",
            "compose",
            "--project-name",
            PROJECT,
            "--file",
            str(ROOT / "compose.yaml"),
            "--file",
            str(ROOT / "compose.matching.yaml"),
            "--profile",
            "tools",
            *args,
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )


def policy(env):
    target = Target.load(PRIVATE / ".env.database-demo.json")
    if (target.host, target.port, target.database) != (
        "postgres",
        5432,
        "xsyncrai_demo",
    ):
        raise DemoError("The private profile is not the fixed demo database")
    target.host, target.port = "127.0.0.1", int(env["SYNCRAI_DB_PORT"])
    engine = create_engine(target.url("app_migration"), hide_parameters=True)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE xs_app_owner")
            organizations = (
                connection.execute(
                    text(
                        "SELECT DISTINCT m.organization_id FROM app.memberships m "
                        "JOIN app.users u ON u.id=m.user_id WHERE "
                        "u.email_key='owner@alder-demo.test' "
                        "AND u.verified_at IS NOT NULL AND u.disabled_at IS NULL "
                        "AND m.role='owner' AND m.revoked_at IS NULL"
                    )
                )
                .scalars()
                .all()
            )
            if len(organizations) != 1:
                raise DemoError("Verified Alder demo owner organization was not found")
            for organization in organizations:
                install(connection, organization)
    finally:
        engine.dispose()


def up(config, env):
    key = dotenv_values(ROOT / ".env").get("OPENAI_API_KEY")
    if not key:
        raise DemoError(
            "Set OPENAI_API_KEY in the repository .env before starting the live demo."
        )
    # Reuse the existing target-proof/account/migration workflow. No reset.
    subprocess.run([str(ROOT / "scripts/demo.sh"), "accounts"], cwd=ROOT, check=True)
    key_path = CONTROL / "matching-openai-key"
    fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(key)
    key_path.chmod(0o600)
    policy(env)
    files(OUTPUT)
    compose(
        env, "build", "frontend", "api", "workflow", "workflow-worker", "sync-worker"
    )
    compose(
        env,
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
    deadline = time.monotonic() + 650
    while True:
        try:
            response = httpx.get(
                f"http://127.0.0.1:{env['SYNCRAI_API_PORT']}/health/validation",
                timeout=10,
            )
            if response.status_code == 200:
                break
        except httpx.TransportError:
            pass
        if time.monotonic() >= deadline:
            raise DemoError(
                "Scanner/parser readiness timed out; inspect demo service status."
            )
        time.sleep(2)
    print(f"\nLive OpenAI demo ready: http://127.0.0.1:{env['SYNCRAI_UI_PORT']}/login")
    print("Login: owner@alder-demo.test")
    print(
        "Password: read the 'alder' value in .env.compose-demo/demo-owners.json (not printed)."
    )
    print("Upload all four CSVs from output/openai-demo/ into ONE new batch.")
    print(
        "Finalize intake, then Start analysis. Open INV-7101 and its Matching assistance panel."
    )
    print(
        f"Model: {config.model}; run cap: ${config.run_spend_usd}, {config.run_requests} requests including retries."
    )
    print(
        "Setup submits no upload or analysis. Workers resume queued jobs; restarts preserve run ID and budget."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["up", "status", "down", "files"])
    parser.add_argument("--spend-usd")
    parser.add_argument("--requests", type=int)
    args = parser.parse_args()
    try:
        if args.action == "files":
            files(OUTPUT)
            print(
                "Prepared four synthetic CSVs in output/openai-demo/; nothing uploaded."
            )
            return
        if args.action == "up":
            if args.spend_usd is None or args.requests is None:
                raise DemoError(
                    "up requires explicit --spend-usd and --requests, including retries."
                )
            config = selection(CONTROL, args.spend_usd, args.requests)
        else:
            config = MatchingConfiguration.model_validate_json(
                (CONTROL / "matching-run.json").read_text()
            )
        env = environment(config)
        if args.action == "up":
            up(config, env)
        elif args.action == "status":
            compose(env, "ps")
            print(
                f"Configured OpenAI model: {config.model}; total run cap ${config.run_spend_usd}/{config.run_requests} requests. These are limits, not remaining usage."
            )
        else:
            compose(env, "down")
            print(
                "Stopped only xsyncrai-demo; database, files and budget history retained."
            )
    except DemoError as exc:
        raise SystemExit(str(exc)) from None
    except Exception:
        raise SystemExit(
            "OpenAI demo setup failed. Inspect the service/step output; credentials are not printed."
        ) from None


if __name__ == "__main__":
    main()
