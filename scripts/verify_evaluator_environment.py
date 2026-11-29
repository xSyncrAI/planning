"""064 disposable environment verification. Uses no cohort, labels or provider credentials."""

import json
import os
import secrets
import subprocess
import tempfile
from pathlib import Path

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.environment import Environment, assert_isolated
from synthetic.evaluation.private import PrivateStore


def run():
    old_mask = os.umask(0o077)
    try:
        with tempfile.TemporaryDirectory(prefix="xs064-environment-") as temp:
            base = Path(temp).resolve()
            store = PrivateStore(base / "run", create=True)
            store.write("canary.json", {"canary": secrets.token_hex(24)})
            env = Environment(store, base / "runtime", base / "cohort")
            neighbor = "xs064-neighbor-" + secrets.token_hex(6)
            subprocess.run(
                ["docker", "volume", "create", neighbor],
                check=True,
                capture_output=True,
            )
            try:
                manifest = env.provision()
                from synthetic.evaluation.execution import owner_client

                env.partition("first")
                client = owner_client(env)
                before = env.read(
                    "app",
                    "SELECT count(*) FROM app.batches WHERE organization_id=%s",
                    (manifest["organization_id"],),
                )[0][0]
                client.post(
                    "/api/v1/organizations/" + manifest["organization_id"] + "/batches",
                    {"name": "Partition canary"},
                )
                client.close()
                assert (
                    env.read(
                        "app",
                        "SELECT count(*) FROM app.batches WHERE organization_id=%s",
                        (manifest["organization_id"],),
                    )[0][0]
                    == before + 1
                )
                env.partition("second")
                assert (
                    env.read(
                        "app",
                        "SELECT count(*) FROM app.batches WHERE organization_id=%s",
                        (manifest["organization_id"],),
                    )[0][0]
                    == before
                )
                client = owner_client(env)
                client.post(
                    "/api/v1/organizations/" + manifest["organization_id"] + "/batches",
                    {"name": "Resume canary"},
                )
                client.close()
                env.partition("second")
                assert (
                    env.read(
                        "app",
                        "SELECT count(*) FROM app.batches WHERE organization_id=%s",
                        (manifest["organization_id"],),
                    )[0][0]
                    == before + 1
                )
                print(
                    "PASS 064 baseline reset preserves tenant identity and same-partition resume preserves work",
                    flush=True,
                )
                containers = env.inspect_isolation()
                image = next(
                    c["Image"]
                    for c in containers
                    if c["Config"]["Labels"].get("com.docker.compose.service") == "api"
                )
                control = subprocess.run(
                    [
                        "docker",
                        "create",
                        "--network",
                        "none",
                        "--mount",
                        f"type=bind,source={store.root},target=/control,readonly",
                        "--entrypoint",
                        "python",
                        image,
                        "-c",
                        "import pathlib; assert pathlib.Path('/control/canary.json').is_file()",
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                ).stdout.strip()
                try:
                    details = json.loads(
                        subprocess.check_output(["docker", "inspect", control])
                    )
                    try:
                        assert_isolated(details, [store.root])
                    except EvaluationError as exc:
                        assert str(exc) == "private_runtime_mount"
                    else:
                        raise AssertionError("mounted canary control was missed")
                    subprocess.run(
                        ["docker", "start", "-a", control],
                        check=True,
                        capture_output=True,
                    )
                finally:
                    subprocess.run(
                        ["docker", "rm", "-f", control], check=True, capture_output=True
                    )
            finally:
                env.cleanup()
                subprocess.run(
                    ["docker", "volume", "inspect", neighbor],
                    check=True,
                    capture_output=True,
                )
                subprocess.run(
                    ["docker", "volume", "rm", neighbor],
                    check=True,
                    capture_output=True,
                )
            print(
                "PASS 064 real environment, runtime label denial, mount/environment isolation, mounted canary control and scoped cleanup"
            )
    finally:
        os.umask(old_mask)


if __name__ == "__main__":
    try:
        run()
    except Exception:  # noqa: BLE001 - private diagnostics must never reach stdout
        # Never print helper/SQL/HTTP exceptions or private paths.
        raise SystemExit("FAIL 064 environment verification") from None
