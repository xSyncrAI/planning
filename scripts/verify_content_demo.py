"""025 real-scanner content acceptance in a uniquely owned demo project."""

import io
import secrets
import tempfile

import httpx
from pypdf import PdfWriter

from scripts.verify_demo import Project, check, passed
from scripts.verify_normalization_demo import csv_file
from scripts.verify_validation_demo import owner, wait_for


def exercise(project, inspection=None):
    base = f"http://127.0.0.1:{project.ports['API']}"
    wait_for(
        "real scanner and parser ready",
        lambda: httpx.get(base + "/health/validation", timeout=10).status_code == 200,
        timeout=650,
    )
    client, headers, path = owner(project)
    foreign, _fheaders, fpath = owner(project, "birch")
    try:
        batch = client.post(
            path, headers=headers, json={"name": "Synthetic content acceptance"}
        ).json()["id"]
        inspect = path + "/" + batch
        writer = PdfWriter()
        writer.add_blank_page(width=200, height=200)
        pdf = io.BytesIO()
        writer.write(pdf)
        good_csv = csv_file(
            "supplier",
            [
                {
                    "supplier_id": "S-025",
                    "supplier_name": "Synthetic Supplier",
                    "email_domain": "example.test",
                    "remit_to_address": (
                        "漢😀" * 9000 if inspection is not None else "Synthetic address"
                    ),
                }
            ],
        )
        files = [
            ("safe.pdf", pdf.getvalue(), "application/pdf"),
            ("safe.txt", b"Synthetic <script>inert</script>", "text/plain"),
            (
                "safe.eml",
                b"Subject: Synthetic\r\nFrom: supplier@example.test\r\nContent-Type: text/plain; charset=utf-8\r\n\r\n<script>inert</script>",
                "message/rfc822",
            ),
            ("invalid-mapping.csv", b"unknown,header\n1,2\n", "text/csv"),
            ("supplier.csv", good_csv, "text/csv"),
            (
                "unsafe.txt",
                b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$"
                + b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*",
                "text/plain",
            ),
        ]
        response = client.post(
            inspect + "/documents",
            headers={**headers, "Idempotency-Key": secrets.token_hex(12)},
            files=[("files", f) for f in files],
        )
        check(response.status_code == 201, "real whole-request admission")
        ids = response.json()["document_ids"]

        def complete():
            response = client.get(inspect, headers=headers)
            docs = response.json()["intakes"][0]["documents"]
            return (
                docs
                if all(
                    d["state"] in ("validated", "failed")
                    and (
                        d["state"] == "failed"
                        or (d.get("normalization") or {}).get("state")
                        in ("succeeded", "failed", "deferred")
                    )
                    for d in docs
                )
                else None
            )

        docs = wait_for(
            "security validation and independent normalization outcomes",
            complete,
            timeout=150,
        )
        prefix = path.rsplit("/batches", 1)[0] + "/documents/"
        for i, doc in enumerate(ids):
            result = client.get(
                prefix + doc + "/content",
                headers={"Range": "bytes=0-1", "If-None-Match": "anything"},
            )
            if i == 5:
                check(result.status_code == 409, "malware inaccessible")
                continue
            check(
                result.status_code == 200 and result.content == files[i][1],
                "verified original profile " + files[i][0],
            )
            check(
                result.headers["cache-control"] == "no-store"
                and result.headers["x-content-type-options"] == "nosniff",
                "safe headers",
            )
            check(
                result.headers["content-disposition"].startswith(
                    "attachment" if files[i][0].endswith(".csv") else "inline"
                ),
                "source disposition",
            )
            check(
                "etag" not in result.headers and "accept-ranges" not in result.headers,
                "full response without cache/range shortcuts",
            )
            denied = foreign.get(
                fpath.rsplit("/batches", 1)[0] + "/documents/" + doc + "/content"
            )
            check(denied.status_code == 404, "cross-tenant denial")
        states = [d["normalization"]["state"] for d in docs[:5]]
        check(
            states == ["deferred", "failed", "succeeded", "failed", "succeeded"],
            "PDF deferred, TXT unsupported, EML/CSV normalized and invalid CSV mapping preserved",
        )
        if inspection is not None:
            inspection(project, client, foreign, path, fpath, batch, ids)
        project.compose("restart", "api")
        wait_for(
            "retrieval persists across restart",
            lambda: client.get(prefix + ids[0] + "/content").status_code == 200,
        )
        if inspection is not None:
            inspection(project, client, foreign, path, fpath, batch, ids)
        with project.db() as c:
            key = c.execute(
                "SELECT storage_key FROM app.documents WHERE id=%s", (ids[1],)
            ).fetchone()[0]
        # Server-generated key only, used inside this harness-owned project.
        project.compose(
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            "from pathlib import Path; p=Path('/data/quarantine') / "
            + repr(key)
            + "; p.write_bytes(b'changed')",
        )
        check(
            client.get(prefix + ids[1] + "/content").status_code == 503,
            "tampered bytes fail closed",
        )
        project.compose(
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            "from pathlib import Path; p=Path('/data/quarantine') / "
            + repr(key)
            + "; p.unlink()",
        )
        check(
            client.get(prefix + ids[1] + "/content").status_code == 503,
            "missing bytes fail closed",
        )
        passed(
            "025 real scanner, all source responses, normalization independence, tenant denial, restart and tampered/missing storage"
        )
    finally:
        client.close()
        foreign.close()


def run():
    with tempfile.TemporaryDirectory(prefix="xs025-content-") as temp:
        project = Project("content", secrets.token_hex(4), temp)
        try:
            project.demo("accounts", ok=True)
            exercise(project)
        finally:
            project.remove()
            print("Removed only harness-owned content project", flush=True)


if __name__ == "__main__":
    run()
