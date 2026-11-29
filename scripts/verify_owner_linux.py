"""069 Linux parser/graph boundaries on current source with network disabled."""

import os
import secrets
import subprocess
import tempfile
from pathlib import Path

from localdev.owner_acceptance.manifest import ROOT
from localdev.owner_acceptance.resources import register, unregister


def command(*args, **kwargs):
    return subprocess.run(
        ["docker", *args],
        check=True,
        capture_output=True,
        text=True,
        timeout=900,
        **kwargs,
    )


def run():
    token = "xs069-linux-" + secrets.token_hex(12)
    image = token + ":local"
    register("image", image)
    try:
        command(
            "build",
            "--label",
            "org.xsyncrai.acceptance=" + image,
            "--tag",
            image,
            str(ROOT / "agentic-workflow"),
        )
        env = dict(os.environ, PYTHONPATH=str(ROOT / "agentic-workflow"))
        payload = subprocess.check_output(
            [
                str(ROOT / "agentic-workflow/.venv/bin/python"),
                "-c",
                "import json;from tests.test_matching_contracts import wire;print(json.dumps(wire(live=True)))",
            ],
            cwd=ROOT / "agentic-workflow",
            env=env,
            text=True,
            timeout=30,
        )
        with tempfile.TemporaryDirectory(prefix=token) as temp:
            secret = Path(temp) / "synthetic-runtime"
            secret.write_text("synthetic-canary-not-a-credential")
            secret.chmod(0o644)
            for name in ("extraction", "matching", "reconciliation", "explanation"):
                args = [
                    "create",
                    "--rm",
                    "-i",
                    "--label",
                    "org.xsyncrai.acceptance=" + image,
                    "--network",
                    "none",
                    "--read-only",
                    "--tmpfs",
                    "/tmp:rw,noexec,nosuid,size=32m",
                    "--cap-drop",
                    "ALL",
                    "--security-opt",
                    "no-new-privileges",
                ]
                for source, target in (
                    (ROOT / "agentic-workflow/src", "/app/src"),
                    (ROOT / "agentic-workflow/tests", "/app/tests"),
                    (ROOT / "agentic-workflow/examples", "/app/examples"),
                    (secret, "/run/secrets/workflow_runtime"),
                ):
                    args += ["--mount", f"type=bind,src={source},dst={target},readonly"]
                args += [image, "python", "-m", "tests." + name + ".linux_probe"]
                container = command(*args).stdout.strip()
                register("container", container)
                try:
                    command(
                        "start",
                        "--attach",
                        "--interactive",
                        container,
                        input=payload if name == "matching" else "",
                    )
                    print(
                        "PASS 069 Linux "
                        + name
                        + " network/secret/parser/replay boundary",
                        flush=True,
                    )
                finally:
                    found = command(
                        "ps", "-aq", "--filter", "id=" + container
                    ).stdout.strip()
                    if found:
                        command("rm", "-f", container)
                    unregister("container", container)
    finally:
        result = subprocess.run(
            ["docker", "image", "inspect", image],
            check=False,
            capture_output=True,
            timeout=30,
        )
        if result.returncode == 0:
            command("image", "rm", image)
        unregister("image", image)


if __name__ == "__main__":
    run()
