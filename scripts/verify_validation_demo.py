#!/usr/bin/env python3
"""023 real scanning/validation in uniquely owned disposable demo projects."""

import io
import json
import secrets
import tempfile
import time

import httpx
from pypdf import PdfWriter

from scripts.verify_demo import Project, check, passed


def wait_for(label, operation, timeout=90):
    deadline = time.monotonic() + timeout
    while True:
        try:
            result = operation()
        except httpx.TransportError:
            result = None
        if result:
            passed(label)
            return result
        check(time.monotonic() < deadline, label + " timed out")
        time.sleep(1)


def owner(project, key="alder"):
    base = f"http://127.0.0.1:{project.ports['API']}/api/v1"
    passwords = json.loads((project.config / "demo-owners.json").read_text())
    client = httpx.Client(timeout=90)
    origin = {"Origin": project.origin}
    proof = client.get(base + "/auth/csrf", headers=origin).json()["csrf_token"]
    response = client.post(
        base + "/auth/login",
        headers={**origin, "X-CSRF-Token": proof},
        json={"email": f"owner@{key}-demo.test", "password": passwords[key]},
    )
    check(response.status_code == 200, "normal owner login")
    headers = {**origin, "X-CSRF-Token": response.json()["csrf_token"]}
    org = client.get(base + "/auth/me").json()["memberships"][0]["organization_id"]
    return client, headers, base + f"/organizations/{org}/batches"


def exercise(project):
    ready = f"http://127.0.0.1:{project.ports['API']}/health/validation"
    wait_for(
        "real scanner and isolated parser ready",
        lambda: httpx.get(ready, timeout=10).status_code == 200,
        timeout=650,
    )
    client, headers, path = owner(project)
    foreign, fheaders, fpath = owner(project, "birch")
    try:
        batch = client.post(
            path, headers=headers, json={"name": "Synthetic validation acceptance"}
        ).json()["id"]
        inspect = path + "/" + batch
        endpoint = inspect + "/documents"
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        pdf = io.BytesIO()
        writer.write(pdf)
        eicar = (
            b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$"
            + b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
        )
        files = [
            ("files", ("sample.pdf", pdf.getvalue(), "application/pdf")),
            ("files", ("sample.csv", b"invoice,amount\nINV-1,10\n", "text/csv")),
            ("files", ("sample.txt", b"Synthetic evidence", "text/plain")),
            (
                "files",
                (
                    "sample.eml",
                    b"Subject: Synthetic\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nEvidence",
                    "message/rfc822",
                ),
            ),
            ("files", ("antivirus.txt", eicar, "text/plain")),
            (
                "files",
                ("spoof.pdf", b"MZ synthetic executable disguise", "application/pdf"),
            ),
            (
                "files",
                (
                    "unsafe.eml",
                    b"Subject: Synthetic\r\nContent-Type: text/html\r\n\r\n<p>Synthetic</p>",
                    "message/rfc822",
                ),
            ),
        ]
        key = secrets.token_hex(12)
        response = client.post(
            endpoint, headers={**headers, "Idempotency-Key": key}, files=files
        )
        check(response.status_code == 201, "whole-request admission")
        mapping = response.json()

        def completed():
            result = client.get(inspect, headers=headers)
            check(result.status_code == 200, "authorized inspection")
            text = result.text
            check(
                "storage_key" not in text and "/data/" not in text,
                "no private storage disclosure",
            )
            docs = result.json()["intakes"][0]["documents"]
            return (
                docs
                if len(docs) == 7
                and all(d["state"] in ("validated", "failed") for d in docs)
                else None
            )

        docs = wait_for("mixed clean/EICAR/spoofed/HTML outcomes", completed)
        check(
            [d["id"] for d in docs] == mapping["document_ids"],
            "stable ordered document identities",
        )
        check(
            [d["state"] for d in docs] == ["validated"] * 4 + ["failed"] * 3,
            "all four clean profiles validated",
        )
        check(
            [d["failure_code"] for d in docs[4:]]
            == ["malware_detected", "type_mismatch", "unsupported_content"],
            "safe per-file reasons",
        )
        replay = client.post(
            endpoint, headers={**headers, "Idempotency-Key": key}, files=files
        )
        check(
            replay.status_code == 200 and replay.json() == mapping,
            "replay preserves mixed-outcome mapping",
        )
        denied = foreign.get(fpath + "/" + batch, headers=fheaders)
        missing = foreign.get(
            fpath + "/" + str(__import__("uuid").uuid4()), headers=fheaders
        )
        check(
            denied.status_code == missing.status_code == 404,
            "cross-organization inspection denial",
        )
        with project.db() as c:
            versions = c.execute(
                "SELECT scanner_version FROM app.document_validations WHERE state='succeeded'"
            ).fetchall()
            check(
                len(versions) == 4
                and all(row[0] and row[0].startswith("ClamAV ") for row in versions),
                "sanitized scanner provenance retained",
            )
            check(
                c.execute(
                    "SELECT state FROM app.batches WHERE id=%s", (batch,)
                ).fetchone()[0]
                == "staging",
                "validation never readies/analyzes batch",
            )
            check(
                c.execute("SELECT count(*) FROM app.cases").fetchone()[0] == 0,
                "validation creates no case",
            )
        with project.db() as c:
            document_count = c.execute("SELECT count(*) FROM app.documents").fetchone()[
                0
            ]
            validation_count = c.execute(
                "SELECT count(*) FROM app.document_validations"
            ).fetchone()[0]
        big = b"x" * 9_000_000
        limit_cases = [
            ("count", [("files", ("one.txt", b"x", "text/plain"))] * 11),
            ("file", [("files", ("oversize.txt", b"x" * 10_000_001, "text/plain"))]),
            (
                "aggregate",
                [("files", (f"part-{i}.txt", big, "text/plain")) for i in range(6)],
            ),
        ]
        for name, payload in limit_cases:
            result = client.post(
                endpoint,
                headers={**headers, "Idempotency-Key": "limit-" + name},
                files=payload,
            )
            check(result.status_code == 413, "streaming " + name + " limit")
            with project.db() as c:
                check(
                    c.execute("SELECT count(*) FROM app.documents").fetchone()[0]
                    == document_count,
                    "no partial document admission",
                )
                check(
                    c.execute(
                        "SELECT count(*) FROM app.document_validations"
                    ).fetchone()[0]
                    == validation_count,
                    "no validation work after rejected admission",
                )
        passed("real file/count/aggregate limits preserve whole-request admission")
        project.compose("stop", "scanner")
        wait_for(
            "scanner outage reported separately from liveness",
            lambda: httpx.get(ready, timeout=10).status_code == 503,
            timeout=45,
        )
        check(
            httpx.get(ready.replace("/validation", "/live"), timeout=10).status_code
            == 200,
            "API remains live during scanner outage",
        )
        pending_files = [
            ("files", ("pending.txt", b"Synthetic pending after outage", "text/plain"))
        ]
        pending = client.post(
            endpoint,
            headers={**headers, "Idempotency-Key": "outage-pending"},
            files=pending_files,
        )
        check(
            pending.status_code == 201,
            "admission remains available during scanner outage",
        )
        pending_id = pending.json()["document_ids"][0]
        pending_state = client.get(inspect, headers=headers).json()
        pending_doc = next(
            d
            for op in pending_state["intakes"]
            for d in op["documents"]
            if d["id"] == pending_id
        )
        check(
            pending_doc["validation"]["reason"] == "scanner_unavailable",
            "pending inspection explains unavailable scanner",
        )
        project.compose("restart", "api")
        project.compose("start", "scanner")
        wait_for(
            "scanner and consumer recover after restart",
            lambda: httpx.get(ready, timeout=10).status_code == 200,
            timeout=650,
        )

        def pending_done():
            state = client.get(inspect, headers=headers).json()
            return any(
                d["id"] == pending_id and d["state"] == "validated"
                for operation in state["intakes"]
                for d in operation["documents"]
            )

        wait_for("pending document resumes automatically after restart", pending_done)
        replay = client.post(
            endpoint, headers={**headers, "Idempotency-Key": key}, files=files
        )
        check(
            replay.status_code == 200 and replay.json() == mapping,
            "replay after API restart",
        )
        # Credentials travel only over exec stdin, never argv or tool output.
        org = path.split("/organizations/", 1)[1].split("/")[0]
        with project.db() as c:
            c.execute(
                "UPDATE app.intake_attempts SET deadline=clock_timestamp()-interval '1 second' WHERE state<>'admitted'"
            )
        cleanup_code = """
import json,sys
from uuid import UUID
from sqlalchemy import text
from src.config import Settings
from src.authorization import BusinessStore,Permission
from src.intake_cleanup import cleanup
from src.intake_storage import admitted_reader
value=json.load(sys.stdin)
settings=Settings()
store=BusinessStore(settings.business_database_file)
try:
    result=cleanup(store,value['secret'],UUID(value['org']),value['proof'],settings.intake_quarantine_root)
    rows=store.run(value['secret'],UUID(value['org']),Permission.READ,None,lambda c,p:list(c.execute(text('SELECT storage_key,byte_count,content_hash FROM app.documents WHERE organization_id=:org'),{'org':p.organization_id}).mappings()))
    for row in rows:
        with admitted_reader(settings.intake_quarantine_root,row['storage_key'],row['byte_count'],row['content_hash']):
            pass
    print(json.dumps(dict(result,retained=len(rows))))
finally:
    store.close()
"""
        clean = project.compose(
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            cleanup_code,
            input_text=json.dumps(
                {
                    "secret": client.cookies["xs_owner_local"],
                    "org": org,
                    "proof": headers["X-CSRF-Token"],
                }
            ),
        )
        clean_result = json.loads(clean.stdout)
        check(
            clean_result["failed"] == 0
            and clean_result["removed"] >= 3
            and clean_result["retained"] == 8,
            "authorized cleanup retains validated and malware-failed evidence",
        )
        passed("cleanup removes expired attempts and retains all admitted outcomes")

        project.compose("pause", "scanner")
        try:
            fenced = client.post(
                endpoint,
                headers={**headers, "Idempotency-Key": "stale-scan"},
                files=[
                    ("files", ("stale.txt", b"Synthetic claim fence", "text/plain"))
                ],
            )
            check(fenced.status_code == 201, "stale-worker scan admitted")
            fenced_id = fenced.json()["document_ids"][0]

            def current_claim():
                with project.db() as c:
                    row = c.execute(
                        "SELECT claim_token FROM app.document_validations WHERE document_id=%s AND state='running'",
                        (fenced_id,),
                    ).fetchone()
                    return row[0] if row else None

            old_token = wait_for(
                "initial in-flight claim observed", current_claim, timeout=15
            )
            with project.db() as c:
                c.execute(
                    "UPDATE app.document_validations SET lease_until=clock_timestamp()-interval '1 second' WHERE document_id=%s",
                    (fenced_id,),
                )
            wait_for(
                "competing consumer reclaims expired in-flight work",
                lambda: (current_claim() or 0) > old_token,
                timeout=15,
            )
        finally:
            project.compose("unpause", "scanner", check_result=False)

        def fenced_done():
            with project.db() as c:
                row = c.execute(
                    "SELECT state FROM app.document_validations WHERE document_id=%s",
                    (fenced_id,),
                ).fetchone()
                return row and row[0] == "succeeded"

        wait_for("only current worker publishes scan completion", fenced_done)
        with project.db() as c:
            check(
                c.execute(
                    "SELECT count(*) FROM app.audit_events WHERE event_type='validation_succeeded' AND metadata->>'document_id'=%s",
                    (fenced_id,),
                ).fetchone()[0]
                == 1,
                "stale completion is fenced",
            )
        project.compose("pause", "scanner")
        try:
            held = client.post(
                endpoint,
                headers={**headers, "Idempotency-Key": "live-reader-reset"},
                files=[("files", ("held.txt", b"Synthetic held scan", "text/plain"))],
            )
            check(held.status_code == 201, "admission before held scan")
            held_id = held.json()["document_ids"][0]

            def running_scan():
                with project.db() as c:
                    row = c.execute(
                        "SELECT state FROM app.document_validations WHERE document_id=%s",
                        (held_id,),
                    ).fetchone()
                    return row and row[0] == "running"

            wait_for(
                "active validator scan observed before reset", running_scan, timeout=15
            )
            lock_probe = "import os,fcntl,sys; fd=os.open('/data/quarantine',os.O_RDONLY|os.O_DIRECTORY)\ntry: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)\nexcept BlockingIOError: sys.exit(0)\nsys.exit(1)"
            locked = project.compose(
                "exec", "-T", "api", "python", "-c", lock_probe, check_result=False
            )
            check(
                locked.returncode == 0,
                "validator owns shared evidence root while scanning",
            )
            project.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
            project.assert_reset_finished("validation reset")
            check(
                not project.snapshot()["app.documents"],
                "reset removes admitted evidence without late publication",
            )
            passed("reset quiesces live validator before file removal")
        finally:
            project.compose("unpause", "scanner", check_result=False)
        passed("actual upload/scanning/replay/outage/restart/reset acceptance")
    finally:
        client.close()
        foreign.close()


def run():
    with tempfile.TemporaryDirectory(prefix="xs023-validation-") as temp:
        project = Project("validation", secrets.token_hex(4), temp)
        try:
            project.demo("accounts", ok=True)
            exercise(project)
        finally:
            project.remove()
            print("Removed only harness-owned validation project", flush=True)


if __name__ == "__main__":
    run()
