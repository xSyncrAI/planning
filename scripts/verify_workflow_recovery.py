"""063 recovery acceptance. Creates only uniquely owned disposable targets."""

import hashlib
import json
import os
import secrets
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import httpx

from database.settings import Target
from scripts.verify_demo import ROOT, Project, free_port

SCENARIOS = tuple(f"R{i:02}" for i in range(1, 13))


def wait(predicate, *, timeout=120):
    deadline = time.monotonic() + timeout
    while True:
        value = predicate()
        if value:
            return value
        if time.monotonic() >= deadline:
            raise TimeoutError("recovery boundary not observed")
        time.sleep(0.1)


def source_identity():
    digest = hashlib.sha256()
    for directory in (
        "backend/src",
        "agentic-workflow/src",
        "database",
        "scripts",
        "localdev",
    ):
        for p in sorted((ROOT / directory).rglob("*")):
            if p.is_file() and p.suffix in {".py", ".toml", ".sh", ".md"}:
                digest.update(str(p.relative_to(ROOT)).encode())
                digest.update(p.read_bytes())
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT))
    return {"revision": revision, "dirty": dirty, "source_sha256": digest.hexdigest()}


class Report:
    def __init__(self, run_id):
        from localdev.owner_acceptance.evidence import evidence_path

        self.path = evidence_path(ROOT / "output/workflow-recovery") / (
            run_id + ".json"
        )
        self.data = {
            "run_id": run_id,
            "source": source_identity(),
            "cleanup": "pending",
            "limitations": [
                "Synthetic deterministic CSV/EML business execution only.",
                "Matching/PDF recovery uses recorded fixtures with provider connections denied.",
                "No live-provider, held-out reliability or payment-authority claim.",
            ],
            "scenarios": {key: {"status": "pending"} for key in SCENARIOS},
        }

    def record(self, key, action):
        started = time.monotonic()
        try:
            observations = action()
            self.data["scenarios"][key] = {
                "status": "passed",
                "observations": observations,
                "seconds": round(time.monotonic() - started, 3),
            }
            print("PASS " + key, flush=True)
        except BaseException as exc:
            # Exception text may contain SQL, evidence or credentials.
            self.data["scenarios"][key] = {
                "status": "failed",
                "error": type(exc).__name__,
            }
            raise
        finally:
            self.save()

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, indent=2) + "\n")


class Acceptance:
    def __init__(self, project, temp, report):
        self.p, self.temp, self.report = project, Path(temp), report
        self.faults = self.temp / "faults"
        self.faults.mkdir(mode=0o777)
        self.faults.chmod(0o777)
        self.port = free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        self.client = httpx.Client(base_url=self.base, timeout=30, trust_env=False)
        self.org = None
        self.sentinel_ready = False

    def sql(self, query, params=()):
        with self.p.db() as c:
            cursor = c.execute(query, params)
            return cursor.fetchall() if cursor.description else []

    def setup(self):
        scripts = str(ROOT / "scripts")
        override = self.temp / "recovery-compose.json"
        override.write_text(
            json.dumps(
                {
                    "services": {
                        "recovery-proxy": {
                            "build": {
                                "context": str(ROOT),
                                "dockerfile": "backend/Dockerfile",
                                "target": "runtime",
                            },
                            "command": ["python", "/recovery/recovery_proxy.py"],
                            "volumes": [scripts + ":/recovery:ro"],
                            "ports": [f"127.0.0.1:{self.port}:8090"],
                        },
                        "sync-worker": {
                            "command": [
                                "python",
                                "/recovery/recovery_runtime.py",
                                "sync",
                            ],
                            "environment": {
                                "SYNCRAI_WORKFLOW_BASE_URL": "http://recovery-proxy:8090"
                            },
                            "volumes": [
                                scripts + ":/recovery:ro",
                                str(self.faults) + ":/faults",
                            ],
                        },
                        "workflow-worker": {
                            "command": [
                                "python",
                                "/recovery/recovery_runtime.py",
                                "workflow",
                            ],
                            "volumes": [
                                scripts + ":/recovery:ro",
                                str(self.faults) + ":/faults",
                            ],
                        },
                    }
                }
            )
        )
        self.p.extra_compose_files = [override]
        print("STAGE owned setup and current image build", flush=True)
        self.p.demo("accounts", ok=True)
        self.p.compose(
            "build",
            "api",
            "workflow",
            "workflow-worker",
            "sync-worker",
            "recovery-proxy",
        )
        self.p.compose(
            "up",
            "-d",
            "--wait",
            "--wait-timeout",
            "120",
            "api",
            "workflow",
            "workflow-worker",
            "sync-worker",
            "recovery-proxy",
        )
        wait(lambda: self.client.get("/_recovery").status_code == 200)
        wait(
            lambda: (
                httpx.get(
                    f"http://127.0.0.1:{self.p.ports['API']}/health/validation"
                ).status_code
                == 200
            ),
            timeout=650,
        )
        passwords = json.loads((self.p.config / "demo-owners.json").read_text())
        self.post(
            "/api/v1/auth/login",
            {"email": "owner@alder-demo.test", "password": passwords["alder"]},
        )
        me = self.client.get("/api/v1/auth/me").json()
        self.org = me["memberships"][0]["organization_id"]
        self.uid = me["user"]["id"]
        target = Target.load(self.p.config / ".env.database-demo.json")
        target.host, target.port = "127.0.0.1", self.p.ports["DB"]
        profile = self.temp / ".env.database-recovery.json"
        target.save(profile)
        subprocess.run(
            [
                str(ROOT / "backend/.venv/bin/python"),
                "-m",
                "database.configure_analysis",
                "--config",
                str(profile),
                "--organization",
                self.org,
            ],
            cwd=ROOT,
            check=True,
            timeout=30,
        )
        sync = json.loads((self.p.config / "runtime-sync.json").read_text())
        sync.update(host="127.0.0.1", port=self.p.ports["DB"])
        self.sync_profile = self.temp / "sync.json"
        self.sync_profile.write_text(json.dumps(sync))
        self.sync_profile.chmod(0o600)
        self.report.data["schema_heads"] = {
            "app": self.sql("SELECT version_num FROM app.alembic_version"),
            "workflow": self.sql("SELECT version_num FROM workflow.alembic_version"),
        }
        with self.p.db("postgres") as c:
            c.execute("CREATE DATABASE xs063_neighbor")
        with self.p.db("xs063_neighbor") as c:
            c.execute("CREATE TABLE sentinel(value text)")
            c.execute("INSERT INTO sentinel VALUES('retained063')")
        self.sentinel_ready = True
        self.sentinel()
        batch = self.intake("baseline", review=True)
        self.start(batch)
        self.accepted(batch, 2)
        outcomes = self.sql(
            "SELECT last_accepted_outcome FROM app.cases WHERE batch_id=%s", (batch,)
        )
        assert {r[0] for r in outcomes} == {"auto_cleared", "awaiting_review"}
        self.report.data["baseline"] = {"batch": batch, "accepted": 2}

    def sentinel(self):
        with self.p.db("xs063_neighbor") as c:
            assert c.execute("SELECT value FROM sentinel").fetchall() == [
                ("retained063",)
            ]
        return hashlib.sha256(b"retained063").hexdigest()

    def post(self, path, data=None, key=None, files=None, expected=200):
        proof = self.client.post("/api/v1/auth/csrf", headers={"Origin": self.p.origin})
        assert proof.status_code == 200
        headers = {"Origin": self.p.origin, "X-CSRF-Token": proof.json()["csrf_token"]}
        if key:
            headers["Idempotency-Key"] = key
        response = self.client.post(path, json=data, files=files, headers=headers)
        if response.status_code >= 400:
            print(
                "HTTP observation",
                response.status_code,
                response.json().get("error", {}).get("code"),
                flush=True,
            )
        assert response.status_code in (
            expected if isinstance(expected, tuple) else (expected,)
        ), (path, response.status_code)
        return response.json()

    def url(self, batch=None, case=None):
        return f"/api/v1/organizations/{self.org}/" + (
            f"cases/{case}" if case else f"batches/{batch}"
        )

    def intake(self, name, review=False):
        batch = self.post(
            f"/api/v1/organizations/{self.org}/batches",
            {"name": "063 " + name},
            expected=201,
        )["id"]
        header = "source_invoice_record_id,invoice_number,supplier_id,supplier_name,remit_to_address,po_number,invoice_date,currency,tax,shipping,discount,invoice_total,line_number,po_line_number,item_code,quantity,unit,unit_price,line_amount\r\n"
        rows = f"r1,{name}-A,SUP-1,Synthetic Supply,12 Test Way,PO-1,2026-11-19,USD,0,0,0,40,1,1,ITEM-1,2,EA,20,40\r\n"
        if review:
            rows += f"r2,{name}-B,SUP-1,Synthetic Supply,12 Test Way,PO-1,2026-11-19,USD,0,0,0,50,1,1,ITEM-1,2,EA,25,50\r\n"
        contents = {
            "invoice.csv": header + rows,
            "supplier.csv": "supplier_id,supplier_name,email_domain,remit_to_address\r\nSUP-1,Synthetic Supply,,12 Test Way\r\n",
            "po.csv": "po_number,supplier_id,po_date,currency,po_line_number,item_code,description,ordered_quantity,unit,unit_price\r\nPO-1,SUP-1,2026-11-01,USD,1,ITEM-1,,100,EA,20\r\n",
            "receipt.csv": "receipt_id,receipt_line_id,receipt_date,supplier_id,po_number,po_line_number,item_code,received_quantity,unit\r\nR-1,1,2026-11-02,SUP-1,PO-1,1,ITEM-1,100,EA\r\n",
            "note.eml": "From: supplier@example.test\r\nTo: owner@example.test\r\nSubject: Synthetic context\r\nContent-Type: text/plain\r\n\r\nReference only.\r\n",
        }
        files = [
            (
                "files",
                (n, b.encode(), "message/rfc822" if n.endswith(".eml") else "text/csv"),
            )
            for n, b in contents.items()
        ]
        self.post(
            self.url(batch) + "/documents",
            key="upload063",
            files=files,
            expected=(200, 201),
        )

        def ready():
            value = self.client.get(self.url(batch)).json()
            docs = [d for op in value["intakes"] for d in op["documents"]]
            if len(docs) == 5 and all(
                d.get("normalization") and d["normalization"]["state"] == "succeeded"
                for d in docs
            ):
                return [d["id"] for d in docs]
            return None

        documents = wait(ready, timeout=240)
        self.post(
            self.url(batch) + "/finalize",
            {"included_document_ids": documents, "excluded_document_ids": []},
            key="finalize063",
            expected=(200, 201),
        )
        return batch

    def command(self, batch=None, case=None):
        ready = self.client.get(self.url(batch, case) + "/analysis-readiness").json()
        body = dict(
            ready["configuration"],
            expected_context_generation=ready["expected_context_generation"],
        )
        if case:
            body["expected_case_version"] = ready["expected_case_version"]
        return body

    def start(self, batch=None, case=None, body=None, key=None):
        receipt = self.post(
            self.url(batch, case) + "/analysis",
            body or self.command(batch, case),
            key=key or str(uuid4()),
            expected=202,
        )
        self.last_request = str(
            self.sql(
                "SELECT active_request_id FROM app.cases WHERE id=%s"
                if case
                else "SELECT active_request_id FROM app.cases WHERE batch_id=%s ORDER BY id",
                (case or batch,),
            )[0][0]
        )
        return receipt

    def accepted(self, batch, count=1):
        def done():
            rows = self.sql(
                "SELECT c.id,c.active_request_id,c.accepted_result_id,c.version FROM app.cases c JOIN app.analysis_results a ON a.id=c.accepted_result_id AND a.request_id=c.active_request_id WHERE c.batch_id=%s AND NOT c.accepted_is_stale AND c.processing='completed'",
                (batch,),
            )
            return rows if len(rows) == count else None

        return wait(done, timeout=180)

    def arm(self, path):
        assert self.client.post("/_recovery", json={"path": path}).status_code == 200

    def gate(self, name, enabled):
        p = self.faults / name
        if enabled:
            (self.faults / (name + ".observed")).unlink(missing_ok=True)
            p.touch()
        else:
            p.unlink(missing_ok=True)

    def observed(self, name):
        wait(
            lambda: (
                self.faults / (name + "." + self.last_request + ".observed")
            ).exists(),
            timeout=45,
        )

    def restart(self, *services):
        self.p.compose("restart", *services)
        self.p.compose("up", "-d", "--wait", "--wait-timeout", "120", *services)

    def snapshot(self, batch):
        return self.sql(
            "SELECT id,active_request_id,accepted_result_id,version,input_revision,accepted_is_stale,last_accepted_outcome FROM app.cases WHERE batch_id=%s ORDER BY id",
            (batch,),
        )

    def r01(self):
        batch = self.intake("lost-start")
        body = self.command(batch)
        path = self.url(batch) + "/analysis"
        self.arm(path)
        try:
            self.start(batch, body=body, key="lost063")
        except httpx.RemoteProtocolError:
            pass
        else:
            raise AssertionError("response was not dropped")
        before = self.snapshot(batch)
        assert len(before) == 1
        self.restart("api")
        a = self.start(batch, body=body, key="lost063")
        b = self.start(batch, body=body, key="lost063")
        assert a == b
        changed = dict(
            body,
            expected_context_generation=str(
                int(body["expected_context_generation"]) + 1
            ),
        )
        self.post(path, changed, key="lost063", expected=409)
        self.accepted(batch)
        after = self.snapshot(batch)
        assert len(after) == 1 and after[0][0:2] == before[0][0:2]
        assert (
            self.sql(
                "SELECT count(*) FROM app.analysis_requests WHERE batch_id=%s", (batch,)
            )[0][0]
            == 1
        )
        assert (
            self.sql(
                "SELECT count(*) FROM app.case_revisions WHERE case_id=%s",
                (before[0][0],),
            )[0][0]
            == 1
        )
        return {"batch": batch, "request": str(before[0][1]), "receipt_equal": True}

    def r02(self):
        self.gate("execute", True)
        batch = self.intake("lost-enqueue")
        dropped = self.client.get("/_recovery").json()["dropped"]
        self.arm("/internal/v1/business-runs")
        self.start(batch)
        wait(lambda: self.client.get("/_recovery").json()["dropped"] == dropped + 1)
        before = self.sql(
            "SELECT request_id,input_fingerprint FROM workflow.jobs WHERE request_id IN (SELECT id FROM app.analysis_requests WHERE batch_id=%s)",
            (batch,),
        )
        assert len(before) == 1
        attempts_before = self.sql(
            "SELECT attempts FROM app.sync_jobs WHERE request_id=%s", (before[0][0],)
        )[0][0]
        assert attempts_before >= 1
        self.restart("sync-worker", "workflow")
        self.gate("execute", False)
        self.accepted(batch)
        after = self.sql(
            "SELECT request_id,input_fingerprint FROM workflow.jobs WHERE request_id IN (SELECT id FROM app.analysis_requests WHERE batch_id=%s)",
            (batch,),
        )
        assert before == after
        attempts_after = self.sql(
            "SELECT attempts FROM app.sync_jobs WHERE request_id=%s", (before[0][0],)
        )[0][0]
        assert attempts_before <= attempts_after <= 5
        return {
            "request": str(before[0][0]),
            "envelope_sha256": before[0][1],
            "one_job": True,
            "submission_attempts_before": attempts_before,
            "submission_attempts_after": attempts_after,
        }

    def r03(self):
        self.gate("execute", True)
        batch = self.intake("killed-worker")
        self.start(batch)
        self.observed("execute")
        before = self.sql(
            "SELECT id,lease_generation,attempt_count FROM workflow.jobs WHERE state='running' AND request_id IN (SELECT id FROM app.analysis_requests WHERE batch_id=%s)",
            (batch,),
        )[0]
        self.p.compose("kill", "-s", "SIGKILL", "workflow-worker")
        self.sql(
            "UPDATE workflow.jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE id=%s",
            (before[0],),
        )
        self.gate("execute", False)
        self.p.compose("start", "workflow-worker")
        self.accepted(batch)
        after = self.sql(
            "SELECT lease_generation,attempt_count FROM workflow.jobs WHERE id=%s",
            (before[0],),
        )[0]
        assert after[0] > before[1] and after[1] == before[2] + 1
        return {
            "job": str(before[0]),
            "generation_before": before[1],
            "generation_after": after[0],
            "attempts": after[1],
        }

    def stored(self, name):
        self.gate("promote", True)
        batch = self.intake(name)
        self.start(batch)
        self.observed("promote")
        receipt = self.client.get(self.url(batch) + "/analysis-readiness").json()[
            "submission"
        ]
        execution = self.client.get(
            self.url(batch) + "/analysis-submissions/" + receipt["id"] + "/execution"
        ).json()
        assert execution["completed"] == 1 and execution["outcome_pending"] == 1
        assert execution["accepted"] == 0
        row = self.sql(
            "SELECT request_id FROM app.business_promotions WHERE request_id IN (SELECT id FROM app.analysis_requests WHERE batch_id=%s)",
            (batch,),
        )[0]
        self.p.compose("kill", "-s", "SIGKILL", "sync-worker")
        self.gate("promote", False)
        self.sql(
            "UPDATE app.business_promotions SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE request_id=%s",
            (row[0],),
        )
        return batch, row[0]

    def r05(self):
        batch, request = self.stored("stored-result")
        before = self.sql(
            "SELECT attempt_count,input_fingerprint FROM workflow.jobs WHERE request_id=%s",
            (request,),
        )
        self.p.compose("start", "sync-worker")
        self.accepted(batch)
        assert (
            self.sql(
                "SELECT attempt_count,input_fingerprint FROM workflow.jobs WHERE request_id=%s",
                (request,),
            )
            == before
        )
        assert (
            self.sql(
                "SELECT count(*) FROM app.case_events WHERE request_id=%s AND event_type='analysis_accepted'",
                (request,),
            )[0][0]
            == 1
        )
        return {
            "request": str(request),
            "workflow_attempts": before[0][0],
            "acceptance_events": 1,
        }

    def promoter(self):
        from src.sync_store import SyncStore

        return SyncStore(self.sync_profile)

    def business_counts(self):
        # Fixed table inventory, never caller-provided SQL identifiers.
        return {
            table: self.sql("SELECT count(*) FROM app." + table)[0][0]
            for table in (
                "analysis_results",
                "po_line_check_results",
                "check_results",
                "check_participations",
                "case_events",
                "run_acceptances",
                "business_explanations",
                "business_shared_analyses",
            )
        }

    def r06(self):
        batch, request = self.stored("replay-promotion")
        store = self.promoter()
        try:
            job = store.call("business_claim")
            assert job["request_id"] == str(request)
            before = self.snapshot(batch)

            def promote():
                return store.owned(
                    "business_promote", job, fingerprint=job["fingerprint"]
                )

            with ThreadPoolExecutor(2) as pool:
                a, b = list(pool.map(lambda _: promote(), range(2)))
            assert a == b and a["disposition"] == "accepted"
            after = self.snapshot(batch)
            counts = self.business_counts()
            assert after[0][3] == before[0][3] + 1
            assert promote() == a and self.snapshot(batch) == after
            assert self.business_counts() == counts
            assert (
                self.sql(
                    "SELECT count(*) FROM app.case_events WHERE request_id=%s AND event_type='analysis_accepted'",
                    (request,),
                )[0][0]
                == 1
            )
        finally:
            store.close()
            self.p.compose("start", "sync-worker")
        return {"request": str(request), "acceptance_events": 1, "equal_replay": True}

    def r07(self):
        batch, request = self.stored("rollback")
        store = self.promoter()
        try:
            job = store.call("business_claim")
            before = self.snapshot(batch)
            counts = self.business_counts()
            self.sql(
                "CREATE FUNCTION app.fault063() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'fault063'; END $$"
            )
            self.sql(
                "CREATE TRIGGER fault063 BEFORE INSERT ON app.run_acceptances FOR EACH ROW EXECUTE FUNCTION app.fault063()"
            )
            try:
                try:
                    store.owned("business_promote", job, fingerprint=job["fingerprint"])
                except Exception as exc:  # noqa: BLE001 - verify injected DB rollback
                    assert "fault063" in str(getattr(exc, "orig", exc))
                else:
                    raise AssertionError("rollback fault absent")
                assert self.snapshot(batch) == before
                assert self.business_counts() == counts
                assert (
                    self.sql(
                        "SELECT count(*) FROM app.run_acceptances WHERE request_id=%s",
                        (request,),
                    )[0][0]
                    == 0
                )
            finally:
                self.sql("DROP TRIGGER fault063 ON app.run_acceptances")
                self.sql("DROP FUNCTION app.fault063()")
            assert (
                store.owned("business_promote", job, fingerprint=job["fingerprint"])[
                    "disposition"
                ]
                == "accepted"
            )
        finally:
            store.close()
            self.p.compose("start", "sync-worker")
        return {
            "request": str(request),
            "rollback": True,
            "original_claim_recovered": True,
        }

    def correct(self, case):
        base = self.url(case=case)
        detail = self.client.get(base).json()
        citation = self.client.get(
            base + "/correction-sources", params={"field": "po_number"}
        ).json()["items"][0]["id"]
        self.post(
            base + "/corrections",
            {
                "expected_case_version": detail["version"],
                "idempotency_key": str(uuid4()),
                "rationale": "Synthetic recovery correction from evidence.",
                "fields": [
                    {
                        "field": "po_number",
                        "replacement_raw": "PO-2",
                        "citation_ids": [citation],
                    }
                ],
            },
        )

    def r08(self):
        batch = self.intake("running-correction", review=True)
        self.start(batch)
        self.accepted(batch, 2)
        initial = self.snapshot(batch)
        case = str(initial[0][0])
        self.gate("execute", True)
        self.start(case=case)
        self.observed("execute")
        old = self.snapshot(batch)[0][1]
        context_before = self.sql(
            "SELECT context_generation FROM app.batches WHERE id=%s", (batch,)
        )[0][0]
        self.correct(case)
        corrected = self.snapshot(batch)
        assert all(row[5] for row in corrected)
        assert corrected[0][4] == initial[0][4] + 1
        assert corrected[1][4] == initial[1][4]
        context_after = self.sql(
            "SELECT context_generation FROM app.batches WHERE id=%s", (batch,)
        )[0][0]
        assert context_after == context_before + 1
        self.gate("execute", False)
        wait(
            lambda: (
                self.sql(
                    "SELECT disposition FROM app.sync_jobs WHERE request_id=%s", (old,)
                )[0][0]
                == "historical"
            )
        )
        assert self.snapshot(batch) == corrected
        assert (
            self.sql(
                "SELECT context_generation FROM app.batches WHERE id=%s", (batch,)
            )[0][0]
            == context_after
        )
        self.start(case=case)
        wait(
            lambda: (
                self.client.get(self.url(case=case)).json()["state"]["current_outcome"]
                == "awaiting_review"
            ),
            timeout=180,
        )
        return {
            "batch": batch,
            "old_request": str(old),
            "late_disposition": "historical",
            "corrected_rerun": True,
            "context_before": context_before,
            "context_after": context_after,
        }

    def r09(self):
        batch = self.intake("superseded")
        self.start(batch)
        self.accepted(batch)
        case = str(self.snapshot(batch)[0][0])
        self.gate("execute", True)
        self.start(case=case)
        self.observed("execute")
        old = self.snapshot(batch)[0][1]
        self.start(case=case)
        new = self.snapshot(batch)[0][1]
        assert old != new
        self.gate("execute", False)
        self.accepted(batch)
        wait(
            lambda: (
                self.sql(
                    "SELECT disposition FROM app.sync_jobs WHERE request_id=%s", (old,)
                )[0][0]
                == "historical"
            )
        )
        before = self.snapshot(batch)[0]
        self.gate("execute", True)
        self.start(case=case)
        self.observed("execute")
        failed = self.snapshot(batch)[0][1]
        self.p.compose("kill", "-s", "SIGKILL", "workflow-worker")
        self.sql(
            "UPDATE workflow.jobs SET attempt_count=3,lease_expires_at=clock_timestamp()-interval '1 second' WHERE request_id=%s",
            (failed,),
        )
        self.gate("execute", False)
        self.p.compose("start", "workflow-worker")
        wait(
            lambda: (
                self.client.get(self.url(case=case)).json()["state"]["processing"]
                == "failed"
            ),
            timeout=180,
        )
        after = self.snapshot(batch)[0]
        assert (after[2], after[5], after[6]) == (before[2], before[5], before[6])
        return {
            "old_request": str(old),
            "new_request": str(new),
            "failed_request": str(failed),
            "prior_outcome_preserved": True,
        }

    def r11(self):
        self.restart("api", "workflow")
        batch = self.report.data["baseline"]["batch"]
        case = self.snapshot(batch)[0][0]
        base = self.url(case=case)
        assert self.client.get(base).status_code == 200
        assert self.client.get(base + "/runs").status_code == 200
        receipt = self.client.get(self.url(batch) + "/analysis-readiness").json()[
            "submission"
        ]
        execution_path = (
            self.url(batch) + "/analysis-submissions/" + receipt["id"] + "/execution"
        )
        counts = self.client.get(execution_path).json()
        assert counts["accepted"] == counts["completed"] == counts["total"] == 2
        assert counts["outcome_pending"] == 0
        foreign = base.replace(self.org, str(uuid4()))
        assert self.client.get(foreign + "/runs").status_code in (403, 404)
        self.sql(
            "UPDATE app.memberships SET revoked_at=clock_timestamp() WHERE organization_id=%s AND user_id=%s",
            (self.org, self.uid),
        )
        try:
            assert self.client.get(base + "/runs").status_code == 403
            assert self.client.get(execution_path).status_code == 403
        finally:
            self.sql(
                "UPDATE app.memberships SET revoked_at=NULL WHERE organization_id=%s AND user_id=%s",
                (self.org, self.uid),
            )
        return {
            "api_restart": True,
            "history_read": True,
            "foreign_denied": True,
            "revoked_denied": True,
        }

    def cleanup(self):
        for name in ("execute", "promote"):
            self.gate(name, False)
        self.client.close()
        if self.sentinel_ready:
            self.report.data["sentinel_sha256"] = self.sentinel()
        self.p.compose("down", "--volumes", "--remove-orphans", "--rmi", "local")
        remaining = subprocess.check_output(
            [
                "docker",
                "ps",
                "-aq",
                "--filter",
                f"label=com.docker.compose.project={self.p.name}",
            ],
            text=True,
        )
        assert not remaining.strip()
        for kind in ("volume", "network"):
            remaining = subprocess.check_output(
                [
                    "docker",
                    kind,
                    "ls",
                    "-q",
                    "--filter",
                    f"label=com.docker.compose.project={self.p.name}",
                ],
                text=True,
            )
            assert not remaining.strip(), "owned resources remain after cleanup"


def probe(module, *, workflow=False, tests=()):
    print("STAGE focused " + module, flush=True)
    python = ROOT / ("agentic-workflow" if workflow else "backend") / ".venv/bin/python"
    env = {
        k: v
        for k, v in os.environ.items()
        if not any(s in k for s in ("API_KEY", "SYNCRAI_", "OPENAI", "ANTHROPIC"))
    }
    env["PYTHONPATH"] = (
        str(ROOT)
        + os.pathsep
        + str(ROOT / ("agentic-workflow" if workflow else "backend"))
    )
    # These modules use recorded fixtures only; outbound provider calls are denied.
    code = """import runpy,sys
from scripts.recovery_network import install
install()
module=sys.argv[1]
sys.argv=[module,*sys.argv[2:]]
runpy.run_module(module,run_name='__main__')
"""
    result = subprocess.run(
        [str(python), "-c", code, module, *(["-q", *tests] if tests else [])],
        cwd=ROOT,
        check=False,
        env=env,
        capture_output=True,
        text=True,
        timeout=900,
    )
    if result.returncode:
        # Preserve safe stage labels only. Exception output is intentionally private.
        print("FAIL focused probe " + module, flush=True)
        raise AssertionError("focused recovery probe failed: " + module)
    return {"module": module, "passed": True, "provider_network": "denied"}


def run():
    run_id = "xs063-" + secrets.token_hex(8)
    report = Report(run_id)
    sys.path.insert(0, str(ROOT / "backend"))
    try:
        with tempfile.TemporaryDirectory(prefix=run_id) as temp:
            p = Project("workflow-recovery", run_id, temp)
            acceptance = Acceptance(p, temp, report)
            report.data["owned_project"] = p.name
            try:
                acceptance.setup()
                for key in ("R01", "R02", "R03"):
                    report.record(key, getattr(acceptance, key.lower()))
                report.record(
                    "R04",
                    lambda: [
                        probe("database.verify_sync"),
                        probe("database.verify_workflow", workflow=True),
                        probe("database.verify_progress"),
                    ],
                )
                for key in ("R05", "R06", "R07", "R08", "R09"):
                    report.record(key, getattr(acceptance, key.lower()))
                report.record("R10", lambda: probe("database.verify_business_pipeline"))
                report.record("R11", acceptance.r11)
                report.record(
                    "R12",
                    lambda: [
                        probe(
                            "pytest",
                            tests=(
                                "backend/tests/test_history.py",
                                "backend/tests/test_matching_acceptance.py",
                                "backend/tests/test_pdf_acceptance.py",
                            ),
                        ),
                        probe(
                            "pytest",
                            workflow=True,
                            tests=(
                                "agentic-workflow/tests/matching/test_recorded_replay.py",
                                "agentic-workflow/tests/matching/test_replay_and_limits.py",
                            ),
                        ),
                        probe("database.verify_history"),
                        probe("database.verify_pdf_extraction"),
                        probe("database.verify_pdf_analysis_requests"),
                    ],
                )
                report.data["sentinel_sha256"] = acceptance.sentinel()
            finally:
                try:
                    acceptance.cleanup()
                    report.data["cleanup"] = "passed"
                except BaseException:
                    report.data["cleanup"] = "failed"
                    raise
                finally:
                    report.save()
        assert all(v["status"] == "passed" for v in report.data["scenarios"].values())
        print(
            "PASS recovery acceptance: " + str(report.path.relative_to(ROOT)),
            flush=True,
        )
        return 0
    except BaseException as exc:  # noqa: BLE001 - emit sanitized failure report
        report.data["failure_type"] = type(exc).__name__
        report.data["failure_locations"] = [
            {"file": Path(frame.filename).name, "line": frame.lineno}
            for frame in traceback.extract_tb(exc.__traceback__)
        ]
        report.save()
        print(
            "FAIL recovery acceptance ("
            + type(exc).__name__
            + "); report "
            + str(report.path.relative_to(ROOT)),
            flush=True,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(run())
