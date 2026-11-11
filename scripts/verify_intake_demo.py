#!/usr/bin/env python3
"""022 real uploads and file reset recovery in uniquely owned demo projects."""

import argparse
import json
import secrets
import tempfile
import time

import httpx

from scripts.verify_demo import RUNTIME, Project, check


def upload(project):
    base = f"http://127.0.0.1:{project.ports['API']}/api/v1"
    passwords = json.loads((project.config / "demo-owners.json").read_text())
    with httpx.Client(timeout=30) as client:
        headers = {"Origin": project.origin}
        proof = client.get(base + "/auth/csrf", headers=headers).json()["csrf_token"]
        response = client.post(
            base + "/auth/login",
            headers={**headers, "X-CSRF-Token": proof},
            json={"email": "owner@alder-demo.test", "password": passwords["alder"]},
        )
        check(response.status_code == 200, "normal owner login")
        proof = response.json()["csrf_token"]
        headers = {**headers, "X-CSRF-Token": proof}
        org = client.get(base + "/auth/me").json()["memberships"][0]["organization_id"]
        path = base + f"/organizations/{org}/batches"
        response = client.post(
            path, headers=headers, json={"name": "Synthetic reset evidence"}
        )
        check(response.status_code == 201, "owner batch creation")
        batch = response.json()["id"]
        response = client.post(
            path + "/" + batch + "/documents",
            headers={**headers, "Idempotency-Key": secrets.token_hex(12)},
            files=[
                ("files", ("sample.csv", b"number,total\nINV-1,10\n", "text/csv")),
                ("files", ("notes.txt", b"Synthetic evidence", "text/plain")),
            ],
        )
        check(response.status_code == 201, "whole-request staging")
        # 023 now validates automatically. Observe a stable security outcome
        # before snapshots/reset races; no analysis or batch-ready transition.
        deadline = time.monotonic() + 650
        while True:
            state = client.get(path + "/" + batch, headers=headers).json()
            documents = [d for o in state["intakes"] for d in o["documents"]]
            if len(documents) == 2 and all(
                d["state"] == "validated" for d in documents
            ):
                break
            check(time.monotonic() < deadline, "automatic security validation")
            time.sleep(1)
        check(state["state"] == "staging", "validation does not ready or analyze batch")


def passed_stream_reset(project):
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor

    base = f"http://127.0.0.1:{project.ports['API']}/api/v1"
    password = json.loads((project.config / "demo-owners.json").read_text())["alder"]
    release = threading.Event()
    with httpx.Client(timeout=60) as client:
        headers = {"Origin": project.origin}
        proof = client.get(base + "/auth/csrf", headers=headers).json()["csrf_token"]
        login = client.post(
            base + "/auth/login",
            headers={**headers, "X-CSRF-Token": proof},
            json={"email": "owner@alder-demo.test", "password": password},
        )
        check(login.status_code == 200, "stream test owner login")
        headers = {**headers, "X-CSRF-Token": login.json()["csrf_token"]}
        org = client.get(base + "/auth/me").json()["memberships"][0]["organization_id"]
        path = base + f"/organizations/{org}/batches"
        batch = client.post(
            path, headers=headers, json={"name": "Interrupted synthetic upload"}
        ).json()["id"]

        def chunks():
            yield b'--stream-boundary\r\nContent-Disposition: form-data; name="files"; filename="part.txt"\r\nContent-Type: text/plain\r\n\r\nSynthetic partial bytes'
            # Hold beyond the 180-second API shutdown grace, so this tests
            # stopping an unfinished transfer rather than a naturally finished one.
            release.wait(240)
            yield b"\r\n--stream-boundary--\r\n"

        def send():
            try:
                return client.post(
                    path + "/" + batch + "/documents",
                    headers={
                        **headers,
                        "Idempotency-Key": "pending-stream",
                        "Content-Type": "multipart/form-data; boundary=stream-boundary",
                    },
                    content=chunks(),
                ).status_code
            except httpx.HTTPError:
                return None

        with ThreadPoolExecutor() as pool:
            pending = pool.submit(send)
            try:
                deadline = time.monotonic() + 15
                while True:
                    with project.db() as c:
                        count = c.execute(
                            "SELECT count(*) FROM app.intake_operations WHERE idempotency_key='pending-stream' AND state='receiving'"
                        ).fetchone()[0]
                    if count:
                        break
                    check(time.monotonic() < deadline, "stream reservation observed")
                    time.sleep(0.1)
                project.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
            finally:
                release.set()
            check(pending.result() != 201, "stopped stream cannot admit")
    project.assert_reset_finished("existing stream")
    check(not project.snapshot()["app.documents"], "no late file admission after reset")


def run(races_only=False):
    run_id = secrets.token_hex(4)
    projects = []
    with tempfile.TemporaryDirectory(prefix="xs022-demo-") as temp:
        main = Project("intake", run_id, temp)
        projects.append(main)
        neighbor = Project("neighbor", run_id, temp)
        projects.append(neighbor)
        try:
            main.demo("accounts", ok=True)
            neighbor.demo("accounts", ok=True)
            neighbor.write_evidence()
            before = neighbor.snapshot()
            # Normal upload/reset and interruption on each side of file deletion.
            for point in (
                ()
                if races_only
                else (None, "before-file-removal", "after-file-removal")
            ):
                upload(main)
                if point:
                    result = main.kill_at(point, "reset", "--confirm", "xsyncrai_demo")
                    check(result.returncode != 0, "reset fault reached")
                    state = json.loads((main.config / "reset-state.json").read_text())
                    check(
                        state["phase"] == "removing-files",
                        "destructive file phase journal retained",
                    )
                    check(
                        all(main.denied(role) for role in RUNTIME),
                        "runtime fenced during file recovery",
                    )
                main.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
                main.assert_reset_finished("022 file reset recovery")
                check(
                    not main.snapshot()["app.documents"],
                    "documents removed only with database replacement",
                )
                check(
                    neighbor.snapshot() == before,
                    "neighbor database sentinel preserved",
                )
                result = neighbor.compose(
                    "exec", "-T", "api", "test", "-f", "/data/evidence/planted"
                )
                check(result.returncode == 0, "neighbor evidence sentinel preserved")
                main.demo("accounts", ok=True)
                print("PASS 022 real upload/reset recovery " + str(point), flush=True)
            upload(main)
            before_reset = main.snapshot()
            result = main.demo(
                "reset",
                "--confirm",
                "xsyncrai_demo",
                faults={"step-4": "compose up -d api"},
                ok=False,
            )
            check(
                "unchanged" in result.stderr,
                "restarted API stops reset before destruction",
            )
            check(
                main.snapshot() == before_reset,
                "restarted API leaves database unchanged",
            )
            main.write_evidence()
            result = main.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
            check(
                "unchanged" in result.stderr,
                "unknown evidence refuses before destruction",
            )
            check(
                main.snapshot() == before_reset,
                "unknown evidence leaves database unchanged",
            )
            main.clear_evidence()
            main.compose(
                "exec",
                "-T",
                "api",
                "python",
                "-c",
                "import os; os.symlink('/outside', '/data/evidence/unsafe-link')",
            )
            result = main.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
            check("unchanged" in result.stderr, "symlink evidence refuses")
            main.compose(
                "exec",
                "-T",
                "api",
                "python",
                "-c",
                "import os; os.unlink('/data/evidence/unsafe-link')",
            )
            main.env["COMPOSE_PROJECT_NAME"] = "foreign"
            try:
                result = main.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
                check(
                    "selects another target" in result.stderr, "wrong project refused"
                )
            finally:
                del main.env["COMPOSE_PROJECT_NAME"]
            check(
                neighbor.snapshot() == before, "neighbor untouched after refused resets"
            )
            passed_stream_reset(main)
            print(
                "PASS 022 restarted API, unknown files, symlinks, wrong targets and existing-stream quiescence",
                flush=True,
            )
        finally:
            for project in reversed(projects):
                project.remove()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--races-only", action="store_true")
    run(parser.parse_args().races_only)
