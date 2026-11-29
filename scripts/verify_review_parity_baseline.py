import hashlib
import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace

from database.verify_validation import seed
from localdev.owner_acceptance.evidence import evidence_path
from scripts.verify_demo import ROOT, Project
from scripts.verify_queue_refresh import business_snapshot, populate


def source_identity():
    result = {}
    for name in ("frontend", "backend"):
        digest = hashlib.sha256()
        for path in sorted((ROOT / name / "src").rglob("*")):
            if (
                path.is_file()
                and ".test" not in path.name
                and "__pycache__" not in path.parts
            ):
                digest.update(str(path.relative_to(ROOT)).encode())
                digest.update(path.read_bytes())
        result[name + "_source_sha256"] = digest.hexdigest()
    return result


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delivery", action="store_true")
    args = parser.parse_args()
    identity = source_identity()
    with tempfile.TemporaryDirectory(prefix="xs077-baseline-") as temp:
        project = Project("review-parity", secrets.token_hex(4), temp)
        try:
            project.demo("accounts", ok=True)
            project.compose("build", "frontend")
            project.compose("up", "-d", "--wait", "--wait-timeout", "120", "frontend")
            org, doc = seed(
                SimpleNamespace(admin=project.db),
                document_state="validated",
                admitted=False,
            )
            with project.db() as c:
                owner = c.execute(
                    "SELECT id FROM app.users WHERE email_key='owner@alder-demo.test'"
                ).fetchone()[0]
                c.execute("DELETE FROM app.memberships WHERE user_id=%s", (owner,))
                c.execute(
                    "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(gen_random_uuid(),%s,%s,'owner')",
                    (org, owner),
                )
            batch, _case = populate(project, org, doc)
            evidence = (
                ROOT
                / "tasks/evidence/xSyncrAI-077"
                / ("delivery" if args.delivery else "baseline")
            )
            evidence = evidence_path(evidence)
            evidence.mkdir(parents=True, exist_ok=True)
            config = {
                "origin": project.origin,
                "source_identity": identity,
                "org": str(org),
                "batch": batch,
                "delivery": args.delivery,
                "passwords": json.loads(
                    (project.config / "demo-owners.json").read_text()
                ),
                "evidence": str(evidence),
            }
            fixture = Path(temp) / "browser.json"
            fixture.touch(mode=0o600)
            fixture.write_text(json.dumps(config))
            before = business_snapshot(project)
            subprocess.run(
                ["node", "acceptance/review-parity-baseline.mjs"],
                cwd=ROOT / "frontend",
                env=dict(os.environ, XS_CASE_FIXTURE=str(fixture)),
                check=True,
                timeout=180,
            )
            if args.delivery:
                config.update(
                    parity=True,
                    phase="populated",
                    evidence=str(evidence / "queue-regression"),
                )
                fixture.write_text(json.dumps(config))
                subprocess.run(
                    ["node", "acceptance/queue-refresh.mjs"],
                    cwd=ROOT / "frontend",
                    env=dict(os.environ, XS_CASE_FIXTURE=str(fixture)),
                    check=True,
                    timeout=240,
                )
            assert identity == source_identity(), (
                "Source changed during the capture run"
            )
            assert before == business_snapshot(project), (
                "Baseline reads changed business records"
            )
            (evidence / "runtime.txt").write_text(
                project.compose("images").stdout
                + "\nRead-only business fingerprint unchanged.\n"
            )
        finally:
            project.remove()
            print("Removed only owned 077 baseline resources", flush=True)


if __name__ == "__main__":
    main()
