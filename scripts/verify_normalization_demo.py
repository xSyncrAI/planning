#!/usr/bin/env python3
"""024 real-scanner normalization acceptance in a uniquely owned demo project."""

import csv
import io
import secrets
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import httpx
from pypdf import PdfWriter

from scripts.verify_demo import Project, add_sentinels, check, passed, sentinels_intact
from scripts.verify_validation_demo import owner, wait_for


def csv_file(kind, rows):
    # Input schemas are operational fixtures, without evaluation labels or IDs.
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from src.structured_evidence import SCHEMAS

    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=SCHEMAS[kind])
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode()


@contextmanager
def pending_document(project, client, headers, endpoint, payload):
    """Hold only normalization's work row while real security validation runs."""
    org = endpoint.split("/organizations/")[1].split("/")[0]
    lock = None
    try:
        with project.db() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                (org,),
            )
        response = client.post(
            endpoint,
            headers={**headers, "Idempotency-Key": secrets.token_hex(12)},
            files=[("files", ("pending.csv", payload, "text/csv"))],
        )
        check(response.status_code == 201, "admit controlled pending document")
        doc = response.json()["document_ids"][0]
        with project.db() as c:
            c.execute(
                "INSERT INTO app.document_normalizations(organization_id,document_id,validated_hash,policy_version) SELECT organization_id,id,content_hash,'evidence-v1' FROM app.documents WHERE id=%s",
                (doc,),
            )
        lock = project.db(autocommit=False)
        lock.execute(
            "SELECT id FROM app.document_normalizations WHERE document_id=%s FOR UPDATE",
            (doc,),
        )
        with project.db() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                (org,),
            )

        def scanned():
            with project.db() as c:
                return c.execute(
                    "SELECT state FROM app.document_validations WHERE document_id=%s",
                    (doc,),
                ).fetchone() == ("succeeded",)

        wait_for("real scan completes while normalization claim is held", scanned)
        yield doc, lock
    finally:
        if lock is not None:
            lock.close()
        with project.db() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                (org,),
            )


def normalized(project, doc):
    with project.db() as c:
        return c.execute(
            "SELECT state FROM app.document_normalizations WHERE document_id=%s", (doc,)
        ).fetchone() == ("succeeded",)


def exercise_races(project, client, headers, path, inspect, readiness):
    endpoint = inspect + "/documents"
    payload = csv_file(
        "supplier", [{"supplier_id": "S-race", "supplier_name": "Synthetic race"}]
    )
    org = path.split("/organizations/")[1].split("/")[0]
    # Filesystem availability failure must persist as retry_wait, not success.
    with pending_document(project, client, headers, endpoint, payload) as (doc, lock):
        hold = """import os,fcntl,time
fd=os.open('/data/quarantine',os.O_RDONLY|os.O_DIRECTORY)
fcntl.flock(fd,fcntl.LOCK_EX)
try:
 deadline=time.monotonic()+60
 while not os.path.exists('/tmp/xs024-release-storage') and time.monotonic()<deadline: time.sleep(.05)
finally: os.close(fd)
"""
        probe = """import os,fcntl,sys
fd=os.open('/data/quarantine',os.O_RDONLY|os.O_DIRECTORY)
try: fcntl.flock(fd,fcntl.LOCK_SH|fcntl.LOCK_NB)
except BlockingIOError: sys.exit(0)
sys.exit(1)
"""
        with ThreadPoolExecutor(1) as pool:
            held = pool.submit(
                project.compose, "exec", "-T", "api", "python", "-c", hold
            )
            try:
                wait_for(
                    "exclusive storage outage established",
                    lambda: (
                        project.compose(
                            "exec",
                            "-T",
                            "api",
                            "python",
                            "-c",
                            probe,
                            check_result=False,
                        ).returncode
                        == 0
                    ),
                    timeout=15,
                )
                lock.commit()

                def retrying():
                    with project.db() as c:
                        return c.execute(
                            "SELECT state,reason FROM app.document_normalizations WHERE document_id=%s",
                            (doc,),
                        ).fetchone() == ("retry_wait", "dependency_unavailable")

                wait_for(
                    "storage outage persists explicit retry state", retrying, timeout=20
                )
            finally:
                project.compose(
                    "exec",
                    "-T",
                    "api",
                    "python",
                    "-c",
                    "from pathlib import Path; Path('/tmp/xs024-release-storage').touch()",
                )
                held.result(timeout=20)
        wait_for(
            "storage recovery resumes without operator normalization",
            lambda: normalized(project, doc),
        )

    # Database stalls must affect readiness without trapping owned I/O threads.
    with project.db() as c:
        c.execute(
            "UPDATE app.organizations SET validation_enabled=false WHERE id=%s", (org,)
        )
    response = client.post(
        endpoint,
        headers={**headers, "Idempotency-Key": secrets.token_hex(12)},
        files=[("files", ("queued.csv", payload, "text/csv"))],
    )
    check(response.status_code == 201, "admit work queued across database outage")
    queued = response.json()["document_ids"][0]
    project.compose("pause", "postgres")
    try:
        wait_for(
            "database stall fails normalization readiness within client bounds",
            lambda: httpx.get(readiness, timeout=5).status_code == 503,
            timeout=55,
        )
        check(
            httpx.get(
                readiness.replace("/normalization", "/live"), timeout=5
            ).status_code
            == 200,
            "database stall preserves process liveness",
        )
    finally:
        project.compose("unpause", "postgres", check_result=False)
    with project.db() as c:
        c.execute(
            "UPDATE app.organizations SET validation_enabled=true WHERE id=%s", (org,)
        )
    wait_for(
        "queued work recovers after database outage",
        lambda: normalized(project, queued),
        timeout=120,
    )

    # A stopped scanner cannot send even well-formed CSV to normalization.
    project.compose("stop", "scanner")
    try:
        response = client.post(
            endpoint,
            headers={**headers, "Idempotency-Key": secrets.token_hex(12)},
            files=[("files", ("scanner-wait.csv", payload, "text/csv"))],
        )
        check(response.status_code == 201, "admit while scanner unavailable")
        queued = response.json()["document_ids"][0]

        def scan_wait():
            with project.db() as c:
                return c.execute(
                    "SELECT state FROM app.document_validations WHERE document_id=%s",
                    (queued,),
                ).fetchone() == ("retry_wait",)

        wait_for("scanner failure remains a security gate", scan_wait, timeout=45)
        with project.db() as c:
            check(
                c.execute(
                    "SELECT count(*) FROM app.document_normalizations WHERE document_id=%s",
                    (queued,),
                ).fetchone()[0]
                == 0,
                "no normalization without current security attestation",
            )
        project.compose("restart", "api")
    finally:
        project.compose("start", "scanner")
    wait_for(
        "validation and normalization resume after scanner/API restart",
        lambda: normalized(project, queued),
        timeout=180,
    )

    # Freeze an actual sealed-input child, expire its claim and restart the API.
    with pending_document(project, client, headers, endpoint, payload) as (doc, lock):
        stop_child = """import os,signal,time
open('/tmp/xs024-parser-monitor-ready','w').close()
deadline=time.monotonic()+20
while time.monotonic()<deadline:
 for name in os.listdir('/proc'):
  if not name.isdigit(): continue
  try:
   command=open('/proc/'+name+'/cmdline','rb').read()
   source=os.readlink('/proc/'+name+'/fd/0')
   if b'normalization_child.py' in command and source.startswith('/memfd:evidence-validation'):
    os.kill(int(name),signal.SIGSTOP); print('held sealed adapter',flush=True); raise SystemExit(0)
  except (FileNotFoundError,PermissionError,ProcessLookupError): pass
 time.sleep(.002)
raise SystemExit(1)
"""
        with ThreadPoolExecutor(1) as pool:
            stopped = pool.submit(
                project.compose, "exec", "-T", "api", "python", "-c", stop_child
            )
            wait_for(
                "sealed-parser observer ready before claim release",
                lambda: (
                    project.compose(
                        "exec",
                        "-T",
                        "api",
                        "python",
                        "-c",
                        "import os,sys; sys.exit(0 if os.path.exists('/tmp/xs024-parser-monitor-ready') else 1)",
                        check_result=False,
                    ).returncode
                    == 0
                ),
                timeout=10,
            )
            lock.commit()
            stopped.result(timeout=25)
        with project.db() as c:
            old = c.execute(
                "SELECT claim_token,state FROM app.document_normalizations WHERE document_id=%s",
                (doc,),
            ).fetchone()
            check(old[1] == "running", "actual parser owns running claim")
            c.execute(
                "UPDATE app.document_normalizations SET lease_until=clock_timestamp()-interval '1 second' WHERE document_id=%s",
                (doc,),
            )
        project.compose("restart", "api")
        wait_for(
            "expired parser claim recovers after restart",
            lambda: normalized(project, doc),
            timeout=100,
        )
        with project.db() as c:
            check(
                c.execute(
                    "SELECT claim_token FROM app.document_normalizations WHERE document_id=%s",
                    (doc,),
                ).fetchone()[0]
                > old[0],
                "replacement claim fences obsolete parser",
            )
            check(
                c.execute(
                    "SELECT count(*) FROM app.source_records WHERE document_id=%s",
                    (doc,),
                ).fetchone()[0]
                == 1,
                "competing/restarted claims publish one source",
            )

    # Reset during a real publication blocked on source storage. Both client
    # read ownership and database publication must quiesce before file removal.
    add_sentinels(project)
    with pending_document(project, client, headers, endpoint, payload) as (doc, lock):
        table_lock = project.db(autocommit=False)
        try:
            table_lock.execute("LOCK TABLE app.source_records IN ACCESS EXCLUSIVE MODE")
            lock.commit()

            def publishing():
                with project.db() as c:
                    return (
                        c.execute(
                            "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND query LIKE 'SELECT app.publish_normalization(%%' AND wait_event_type='Lock'"
                        ).fetchone()[0]
                        > 0
                    )

            wait_for(
                "live publication blocked while owning evidence reader",
                publishing,
                timeout=25,
            )
            exclusive = "import os,fcntl,sys; fd=os.open('/data/quarantine',os.O_RDONLY|os.O_DIRECTORY)\ntry: fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)\nexcept BlockingIOError: sys.exit(0)\nsys.exit(1)"
            check(
                project.compose(
                    "exec", "-T", "api", "python", "-c", exclusive, check_result=False
                ).returncode
                == 0,
                "publisher retains shared evidence ownership",
            )
            with ThreadPoolExecutor(1) as pool:
                reset = pool.submit(
                    project.demo, "reset", "--confirm", "xsyncrai_demo", ok=True
                )
                time.sleep(3)
                table_lock.rollback()
                reset.result(timeout=300)
            project.assert_reset_finished("normalizer publication reset")
            sentinels_intact(project, "normalizer reset")
            with project.db() as c:
                check(
                    c.execute(
                        "SELECT count(*) FROM app.document_normalizations"
                    ).fetchone()[0]
                    == 0,
                    "reset leaves no late normalization output",
                )
        finally:
            table_lock.close()
    passed(
        "normalizer storage/database/scanner outages, expired parser claims and live-publication reset"
    )


def exercise(project):
    readiness = f"http://127.0.0.1:{project.ports['API']}/health/normalization"
    wait_for(
        "normalizer isolated execution and database ready",
        lambda: httpx.get(readiness, timeout=10).status_code == 200,
        timeout=650,
    )
    client, headers, path = owner(project)
    foreign, fheaders, fpath = owner(project, "birch")
    try:
        result = client.post(
            path, headers=headers, json={"name": "Synthetic normalization acceptance"}
        )
        check(result.status_code == 201, "create normalization batch")
        batch = result.json()["id"]
        inspect = path + "/" + batch
        endpoint = inspect + "/documents"
        invoice = {
            "source_invoice_record_id": "source invoice α",
            "invoice_number": "INV-1",
            "supplier_id": "S1",
            "supplier_name": "Synthetic vendor",
            "po_number": "PO-1",
            "invoice_date": "2026-11-08",
            "currency": "USD",
            "tax": "",
            "shipping": "0",
            "discount": "0",
            "invoice_total": "4250",
            "line_number": "1",
            "po_line_number": "1",
            "item_code": "IT1",
            "quantity": "40.0000",
            "unit": "EA",
            "unit_price": "100",
            "line_amount": "4000",
        }
        examples = [
            (
                "invoice",
                [
                    invoice,
                    dict(invoice, line_number="2", quantity="40.0001"),
                    dict(invoice, source_invoice_record_id="", line_number="3"),
                ],
            ),
            (
                "supplier",
                [
                    {
                        "supplier_id": "S1",
                        "supplier_name": 'Synthetic "vendor"\nsecond line',
                    }
                ],
            ),
            (
                "po",
                [
                    {
                        "po_number": "PO-1",
                        "supplier_id": "S1",
                        "currency": "USD",
                        "po_line_number": "1",
                        "item_code": "IT1",
                        "ordered_quantity": "50",
                        "unit": "EA",
                        "unit_price": "100",
                    }
                ],
            ),
            (
                "receipt",
                [
                    {
                        "receipt_id": "R1",
                        "receipt_line_id": "1",
                        "supplier_id": "S1",
                        "po_number": "PO-1",
                        "po_line_number": "1",
                        "item_code": "IT1",
                        "received_quantity": "50",
                        "unit": "EA",
                    }
                ],
            ),
        ]
        files = [
            ("files", (f"source-{i}.csv", csv_file(kind, rows), "text/csv"))
            for i, (kind, rows) in enumerate(examples)
        ]
        email = "From: Synthetic <billing@example.test>\r\nDate: Sun, 08 Nov 2026 09:00:00 -0500\r\nSubject: one\r\nsubject: two\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: 8bit\r\n\r\nCafé 😀\r\nContext only".encode()
        pdf = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        writer.write(pdf)
        eicar = (
            b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$"
            + b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
        )
        files += [
            ("files", ("context.eml", email, "message/rfc822")),
            ("files", ("unsupported.txt", b"Synthetic saved text", "text/plain")),
            ("files", ("later.pdf", pdf.getvalue(), "application/pdf")),
            ("files", ("mapping.csv", b"unknown,header\n1,2\n", "text/csv")),
            ("files", ("antivirus.txt", eicar, "text/plain")),
        ]
        key = secrets.token_hex(12)
        response = client.post(
            endpoint, headers={**headers, "Idempotency-Key": key}, files=files
        )
        check(response.status_code == 201, "ordered nine-file admission")
        mapping = response.json()

        def completed():
            current = client.get(inspect, headers=headers)
            check(current.status_code == 200, "authorized normalization inspection")
            check(
                "storage_key" not in current.text
                and "/data/" not in current.text
                and "Synthetic vendor" not in current.text,
                "inspection omits paths and source content",
            )
            docs = current.json()["intakes"][0]["documents"]
            return (
                docs
                if len(docs) == 9
                and all(
                    d["normalization"]
                    and d["normalization"]["state"]
                    in {"succeeded", "failed", "deferred"}
                    for d in docs[:8]
                )
                and docs[8]["state"] == "failed"
                else None
            )

        docs = wait_for(
            "automatic validation followed by all adapter outcomes",
            completed,
            timeout=180,
        )
        check(
            [d["normalization"]["state"] for d in docs[:8]]
            == ["succeeded"] * 5 + ["failed", "deferred", "failed"],
            "independent per-file normalization states",
        )
        check(
            [docs[i]["normalization"]["reason"] for i in [5, 6, 7]]
            == ["unsupported_layout", "extraction_deferred", "invalid_mapping"],
            "safe terminal and deferred reasons",
        )
        check(docs[8]["normalization"] is None, "malware never reaches normalization")
        check(
            all(d["state"] == "validated" for d in docs[:8]),
            "mapping/unsupported outcomes preserve successful security validation",
        )
        with project.db() as c:
            check(
                c.execute("SELECT count(*) FROM app.cases").fetchone()[0] == 0,
                "normalization never creates cases",
            )
            check(
                c.execute(
                    "SELECT state FROM app.batches WHERE id=%s", (batch,)
                ).fetchone()[0]
                == "staging",
                "normalization never readies a batch",
            )
            check(
                c.execute("SELECT tax FROM app.normalized_invoice_headers").fetchone()
                == (None,),
                "missing tax remains unknown",
            )
            check(
                [
                    r[0]
                    for r in c.execute(
                        "SELECT quantity FROM app.normalized_invoice_lines ORDER BY line_number"
                    ).fetchall()
                ]
                == [40, None],
                "exact value and excess-precision unknown persist",
            )
            check(
                c.execute(
                    "SELECT count(*) FROM app.normalization_unmapped_rows"
                ).fetchone()[0]
                == 1,
                "invalid grouping key retains raw row",
            )
            check(
                c.execute(
                    "SELECT body_canonical,subject_raw FROM app.email_versions"
                ).fetchone()
                == ("Café 😀\nContext only", None),
                "canonical Unicode email and repeated subject persist",
            )
            refs = c.execute(
                "SELECT text_raw,location FROM app.normalization_references WHERE location->>'kind'='eml'"
            ).fetchall()
            check(
                any(
                    text == "Café 😀\nContext only" and loc["end"] == len(text)
                    for text, loc in refs
                ),
                "EML citations use code points and exact canonical text",
            )
            before = c.execute("SELECT count(*) FROM app.source_records").fetchone()[0]
            check(before == 5, "supported sources preserve separate identities")
        forbidden = foreign.get(fpath + "/" + batch, headers=fheaders)
        absent = foreign.get(fpath + "/" + str(uuid4()), headers=fheaders)
        check(
            forbidden.status_code == absent.status_code == 404,
            "foreign and missing normalization metadata are indistinguishable",
        )
        project.compose("restart", "api")
        wait_for(
            "normalizer ready after API restart",
            lambda: httpx.get(readiness, timeout=10).status_code == 200,
        )
        replay = client.post(
            endpoint, headers={**headers, "Idempotency-Key": key}, files=files
        )
        check(
            replay.status_code == 200 and replay.json() == mapping,
            "replay after restart retains ordered UUIDs",
        )
        with project.db() as c:
            check(
                c.execute("SELECT count(*) FROM app.source_records").fetchone()[0]
                == before,
                "restart/replay creates no duplicate normalized records",
            )
        passed(
            "real-scanner normalization, exact persistence/citations, tenant denial and replay/restart"
        )
        check(
            httpx.get(inspect, timeout=10).status_code == 401,
            "anonymous normalization inspection denied",
        )
        with project.db() as c:
            c.execute(
                "UPDATE app.memberships SET role='viewer' WHERE organization_id=%s",
                (path.split("/organizations/")[1].split("/")[0],),
            )
        check(
            client.get(inspect, headers=headers).status_code == 200,
            "viewer reads scoped normalization metadata",
        )
        check(
            client.post(
                path, headers=headers, json={"name": "Denied viewer write"}
            ).status_code
            == 403,
            "viewer cannot mutate intake",
        )
        with project.db() as c:
            c.execute(
                "UPDATE app.memberships SET role='owner' WHERE organization_id=%s",
                (path.split("/organizations/")[1].split("/")[0],),
            )
        exercise_races(project, client, headers, path, inspect, readiness)
    finally:
        client.close()
        foreign.close()


def run():
    with tempfile.TemporaryDirectory(prefix="xs024-normalization-") as temp:
        project = Project("normalization", secrets.token_hex(4), temp)
        try:
            project.demo("accounts", ok=True)
            exercise(project)
        finally:
            project.remove()
            print("Removed only harness-owned normalization project", flush=True)


if __name__ == "__main__":
    run()
