"""059 browser acceptance: disposable PostgreSQL, real API and built frontend."""

import json
import os
import secrets
import socket
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

import httpx
from sqlalchemy import create_engine

from database.cluster import DisposableCluster
from database.manage import initialize
from database.publish_evaluation import publish
from database.verify_cases import fixtures
from database.verify_validation import seed
from localdev.owner_acceptance.evidence import evidence_path

ROOT = Path(__file__).resolve().parents[1]


def port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def run():
    import sys

    sys.path.insert(0, str(ROOT / "backend"))
    from src.accounts import digest
    from src.evaluation_models import Report

    cluster = DisposableCluster().start()
    processes = []
    try:
        initialize(cluster.target, cluster.admin_url())
        org, doc = seed(cluster)
        _, _, user = fixtures(cluster, org, doc, 1)
        secret = secrets.token_urlsafe(32)
        with cluster.admin() as c:
            c.execute("UPDATE app.users SET verified_at=now() WHERE id=%s", (user,))
            c.execute(
                "INSERT INTO app.user_credentials(id,user_id,kind,password_hash,version) VALUES(%s,%s,'password','synthetic',1)",
                (uuid4(), user),
            )
            c.execute(
                "INSERT INTO app.owner_sessions(id,user_id,secret_digest,proof_digest,credential_version,expires_at) VALUES(%s,%s,%s,%s,1,now()+interval '1 hour')",
                (uuid4(), user, digest(secret), digest(secret)),
            )
            c.execute(
                "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'owner')",
                (uuid4(), org, user),
            )
        report = json.loads(
            (ROOT / "backend/examples/evaluation/development-report.json").read_text()
        )
        report["organization_id"] = str(org)
        engine = create_engine(cluster.target.url("evaluator"), hide_parameters=True)
        try:
            with engine.begin() as c:
                assert publish(c, Report.model_validate(report)) == "published"
            with engine.begin() as c:
                assert publish(c, Report.model_validate(report)) == "already_published"
        finally:
            engine.dispose()
        with tempfile.TemporaryDirectory(prefix="xs059-browser-") as folder:
            folder = Path(folder)
            profiles = {}
            for cap in ("app", "auth"):
                f = folder / (cap + ".json")
                t = cluster.target
                f.write_text(
                    json.dumps(
                        dict(
                            host=t.host,
                            port=t.port,
                            database=t.database,
                            capability=cap,
                            **t.credentials[cap],
                        )
                    )
                )
                f.chmod(0o600)
                profiles[cap] = str(f)
            apiport, uiport = port(), port()
            origin = f"http://127.0.0.1:{uiport}"
            env = dict(
                os.environ,
                SYNCRAI_ACCOUNT_LOCAL_HTTP="true",
                SYNCRAI_BUSINESS_DATABASE_FILE=profiles["app"],
                SYNCRAI_ACCOUNT_DATABASE_FILE=profiles["auth"],
                SYNCRAI_ACCOUNT_TRUSTED_ORIGINS=json.dumps([origin]),
            )
            logs = []

            def start(cmd, cwd, env):
                log = (folder / f"process-{len(logs)}.log").open("w+")
                logs.append(log)
                p = subprocess.Popen(
                    cmd,
                    cwd=cwd,
                    env=env,
                    stdout=log,
                    stderr=log,
                    start_new_session=True,
                )
                from localdev.owner_acceptance.resources import register

                register("process", str(p.pid))
                processes.append(p)
                return p

            start(
                [
                    str(ROOT / "backend/.venv/bin/python"),
                    "-m",
                    "uvicorn",
                    "application:application",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(apiport),
                ],
                ROOT / "backend",
                env,
            )
            from localdev.owner_acceptance.runtime import node_executable

            node = node_executable()
            start(
                [
                    node,
                    "node_modules/vite/bin/vite.js",
                    "preview",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(uiport),
                    "--strictPort",
                ],
                ROOT / "frontend",
                dict(os.environ, SYNCRAI_DEV_API_TARGET=f"http://127.0.0.1:{apiport}"),
            )
            deadline = time.monotonic() + 30
            while True:
                try:
                    assert httpx.get(
                        origin + "/api/v1/health", timeout=1
                    ).status_code in (200, 404)
                    assert (
                        httpx.get(
                            f"http://127.0.0.1:{apiport}/health", timeout=1
                        ).status_code
                        == 200
                    )
                    break
                except (httpx.HTTPError, AssertionError):
                    if time.monotonic() > deadline:
                        raise RuntimeError(
                            "Disposable services did not become ready"
                        ) from None
                    time.sleep(0.2)
            fixture = folder / "browser.json"
            fixture.write_text(
                json.dumps(
                    {
                        "origin": origin,
                        "org": str(org),
                        "run": report["run_id"],
                        "secret": secret,
                        "evidence": str(
                            evidence_path(ROOT / "tasks/evidence/xSyncrAI-059")
                        ),
                    }
                )
            )
            fixture.chmod(0o600)
            endpoint = f"http://127.0.0.1:{apiport}/api/v1/organizations/{org}/evaluations/{report['run_id']}"
            before = httpx.get(endpoint, cookies={"xs_owner_local": secret}, timeout=10)
            assert before.status_code == 200, "Pre-restart report unavailable"
            processes[0].terminate()
            processes[0].wait(timeout=10)
            start(
                [
                    str(ROOT / "backend/.venv/bin/python"),
                    "-m",
                    "uvicorn",
                    "application:application",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(apiport),
                ],
                ROOT / "backend",
                env,
            )
            deadline = time.monotonic() + 20
            while True:
                try:
                    after = httpx.get(
                        endpoint, cookies={"xs_owner_local": secret}, timeout=1
                    )
                    assert after.status_code == 200
                    assert after.json() == before.json()
                    break
                except (httpx.HTTPError, AssertionError):
                    if time.monotonic() > deadline:
                        raise RuntimeError(
                            "Published report did not survive API restart"
                        ) from None
                    time.sleep(0.2)
            print("PASS 059 real API restart preserves published report", flush=True)
            subprocess.run(
                [node, "acceptance/evaluation-workspace.mjs"],
                cwd=ROOT / "frontend",
                env=dict(os.environ, XS_EVALUATION_FIXTURE=str(fixture)),
                check=True,
                timeout=120,
            )
    finally:
        for p in reversed(processes):
            p.terminate()
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
            from localdev.owner_acceptance.resources import unregister

            unregister("process", str(p.pid))
        cluster.close()


if __name__ == "__main__":
    run()
