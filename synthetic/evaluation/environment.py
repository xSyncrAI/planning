"""Disposable real-service lifecycle. No cohort/oracle data enters service configuration."""

import json
import os
import secrets
import subprocess
import time
from pathlib import Path

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.preparation import source_identity
from synthetic.evaluation.private import PrivateStore, guard_root


class Environment:
    def __init__(self, store: PrivateStore, runtime_root, cohort_root):
        from scripts.verify_demo import Project

        self.store = store
        self.runtime = guard_root(runtime_root, forbidden=(store.root, cohort_root), create=True)
        self.project = Project("evaluation", secrets.token_hex(6), self.runtime)
        # Retain only process/Docker discovery settings and generated port values.
        # In particular, never propagate host provider keys or held-out variables.
        self.project.env = {
            k: v
            for k, v in self.project.env.items()
            if k in {"PATH", "HOME", "TMPDIR", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "LANG", "USER"}
            or k.startswith("SYNCRAI_DEMO_")
        }
        self.cohort_root = Path(cohort_root).resolve()
        self.event = 0

    def capture(self, callback, *args, **kwargs):
        try:
            result = callback(*args, **kwargs)
        except Exception as exc:
            self.store.write(
                f"environment-log-{self.event:04}.json",
                dict(
                    status="failed",
                    type=type(exc).__name__,
                    detail=str(exc),
                    stdout=getattr(exc, "stdout", None),
                    stderr=getattr(exc, "stderr", None),
                ),
            )
            self.event += 1
            raise EvaluationError("environment_operation_failed") from None
        if hasattr(result, "stdout"):
            self.store.write(
                f"environment-log-{self.event:04}.json",
                dict(stdout=result.stdout, stderr=result.stderr, returncode=result.returncode),
            )
            self.event += 1
        return result

    def provision(self, *, offline_pdf=False, extraction_config=None, key_file=None, workers=1):
        import httpx
        from database.settings import Target

        if bool(extraction_config) != bool(key_file) or (offline_pdf and extraction_config):
            raise EvaluationError("explicit_extraction_configuration_required")
        if type(workers) is not int or not 1 <= workers <= 3:
            raise EvaluationError("invalid_worker_count")
        selection = None
        if extraction_config:
            import stat
            import sys

            sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))
            from src.contracts.business_v4 import ExtractionConfiguration

            from synthetic.evaluation.private import _ancestors

            key_file = Path(key_file).expanduser().absolute()
            _ancestors(key_file)
            info = key_file.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise EvaluationError("unsafe_provider_key_file")
            selection = ExtractionConfiguration.model_validate_json(Path(extraction_config).read_bytes()).model_dump(
                mode="json"
            )
        if offline_pdf:
            selection = dict(
                mode="openai",
                model="gpt-4.1-mini-2025-04-14",
                parser_version="pdf-regions-v1/pdfplumber-0.11.10",
                limits=dict(batch_requests=100, input_tokens=12000, output_tokens=8192),
                authorized_run_id=__import__("uuid").uuid4().hex,
                run_requests=100,
                run_spend_usd="10",
                batch_spend_usd="10",
                input_usd_per_million="1",
                output_usd_per_million="2",
            )
        if selection is not None:
            worker = Path(__file__).resolve().parents[2] / "agentic-workflow/tests/extraction/acceptance_worker.py"
            override = dict(
                services={
                    "api": {"environment": {"SYNCRAI_EXTRACTION_CONFIGURATION": json.dumps(selection)}},
                    "sync-worker": {"environment": {"SYNCRAI_EXTRACTION_CONFIGURATION": json.dumps(selection)}},
                    "workflow": {"environment": {"SYNCRAI_WORKFLOW_EXTRACTION_ENABLED": "true"}},
                    "workflow-worker": {
                        "environment": {"SYNCRAI_WORKFLOW_EXTRACTION_ENABLED": "true"},
                        "command": ["python", "/app/evaluation_worker.py", *(["--offline"] if offline_pdf else [])],
                        "volumes": [
                            str(worker) + ":/app/extraction_acceptance_worker.py:ro",
                            str(Path(__file__).resolve().parents[2] / "scripts/evaluation_worker.py")
                            + ":/app/evaluation_worker.py:ro",
                            str(Path(__file__).resolve().parents[2] / "scripts/evaluation_child.py")
                            + ":/app/src/evaluation_child.py:ro",
                            str(Path(__file__).resolve().parents[2] / "scripts/evaluation_explanation_probe.py")
                            + ":/app/evaluation_explanation_probe.py:ro",
                        ],
                    },
                }
            )
            if not offline_pdf:
                override["services"]["workflow-worker"]["environment"].update(
                    SYNCRAI_WORKFLOW_EXTRACTION_KEY_FILE="/run/secrets/extraction_openai",
                    SYNCRAI_WORKFLOW_EXTRACTION_ALLOWED_MODELS=json.dumps([selection["model"]]),
                )
                override["services"]["workflow-worker"]["secrets"] = ["extraction_openai"]
                override["secrets"] = {"extraction_openai": {"file": str(key_file)}}
            path = self.runtime / "evaluation-pdf.compose.json"
            path.write_text(json.dumps(override))
            self.project.extra_compose_files = [path]
        self.capture(self.project.demo, "accounts", ok=True)
        self.capture(self.project.compose, "build", "workflow", "workflow-worker", "sync-worker")
        self.capture(
            self.project.compose,
            "up",
            "-d",
            "--wait",
            "--wait-timeout",
            "120",
            "--scale",
            "workflow-worker=" + str(workers),
            "api",
            "workflow",
            "workflow-worker",
            "sync-worker",
        )
        api = f"http://127.0.0.1:{self.project.ports['API']}"
        deadline = time.monotonic() + 650
        while True:
            try:
                if httpx.get(api + "/health/validation", timeout=10).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            if time.monotonic() >= deadline:
                raise EvaluationError("validation_readiness_timeout")
            time.sleep(1)
        passwords = json.loads((self.project.config / "demo-owners.json").read_text())
        from synthetic.evaluation.runner import OwnerClient

        client = OwnerClient(api, self.project.origin)
        client.post("/api/v1/auth/login", dict(email="owner@alder-demo.test", password=passwords["alder"]))
        me = client.get("/api/v1/auth/me")
        org = me["memberships"][0]["organization_id"]
        target = Target.load(self.project.config / ".env.database-demo.json")
        target.host, target.port = "127.0.0.1", self.project.ports["DB"]
        profile = self.runtime / ".env.database-evaluation.json"
        target.save(profile)
        self.capture(
            subprocess.run,
            [
                str(Path(__file__).resolve().parents[2] / "backend/.venv/bin/python"),
                "-m",
                "database.configure_analysis",
                "--config",
                str(profile),
                "--organization",
                org,
            ],
            check=True,
            capture_output=True,
            text=True,
            timeout=30,
            env={**self.project.env, "PYTHONPATH": "backend:."},
        )
        containers = self.inspect_isolation()
        self.verify_label_denial()
        manifest = dict(
            project=self.project.name,
            runtime_root=str(self.runtime),
            base=str(self.project.base),
            config=str(self.project.config),
            ports=self.project.ports,
            api=api,
            origin=self.project.origin,
            organization_id=org,
            source=source_identity(),
        )
        from synthetic.evaluation.partitions import snapshot

        manifest["baseline_sha256"] = snapshot(self)
        manifest["partition_policy"] = "baseline-v1"
        manifest["workers"] = workers
        manifest["user_id"] = me["user"]["id"]
        manifest["extra_compose_files"] = [str(p) for p in getattr(self.project, "extra_compose_files", [])]
        manifest["offline_pdf"] = offline_pdf
        manifest["extraction_configuration"] = selection
        manifest["images"] = {c["Config"]["Labels"].get("com.docker.compose.service"): c["Image"] for c in containers}
        self.store.write("environment.json", manifest)
        client.close()
        return manifest

    def inspect_isolation(self):
        ids = self.capture(self.project.compose, "ps", "-q").stdout.split()
        if not ids:
            raise EvaluationError("missing_runtime_containers")
        inspected = subprocess.run(["docker", "inspect", *ids], check=True, capture_output=True, text=True, timeout=30)
        containers = json.loads(inspected.stdout)
        assert_isolated(containers, (self.store.root, self.cohort_root))
        if (self.store.root / "environment.json").exists():
            frozen = self.store.read("environment.json")
            expected = frozen["images"]
            worker_count = sum(
                c["Config"]["Labels"].get("com.docker.compose.service") == "workflow-worker" for c in containers
            )
            if worker_count != frozen.get("workers", 1):
                raise EvaluationError("runtime_worker_count_changed")
            actual = {c["Config"]["Labels"].get("com.docker.compose.service"): c["Image"] for c in containers}
            if actual != expected:
                raise EvaluationError("runtime_images_changed")
        return containers

    def verify_label_denial(self):
        for role in ("app", "auth", "client", "sync", "workflow"):
            with self.project.login(role) as conn:
                try:
                    with conn.transaction():
                        conn.execute("SET LOCAL ROLE xs_" + role)
                        conn.execute("SELECT 1 FROM evaluation.labels LIMIT 1")
                except Exception as exc:
                    if getattr(exc, "sqlstate", None) != "42501":
                        raise EvaluationError("label_denial_unverified") from None
                else:
                    raise EvaluationError("runtime_label_access")

    def read(self, capability, query, params=()):
        if capability not in {"app", "workflow"} or not query.lstrip().upper().startswith("SELECT "):
            raise EvaluationError("invalid_observation_query")
        manifest = self.store.read("environment.json")
        with self.project.login(capability) as connection:
            with connection.transaction():
                connection.execute("SET TRANSACTION READ ONLY")
                connection.execute("SET LOCAL ROLE xs_" + capability)
                if capability == "app":
                    connection.execute(
                        "SELECT set_config('xsyncrai.organization_id',%s,true),set_config('xsyncrai.user_id',%s,true)",
                        (manifest["organization_id"], manifest["user_id"]),
                    )
                return connection.execute(query, params).fetchall()

    def partition(self, key):
        from synthetic.evaluation.partitions import activate

        activate(self, key)

    def cleanup(self):
        self.capture(self.project.compose, "down", "--volumes", "--remove-orphans")
        if self.capture(self.project.compose, "ps", "-aq").stdout.strip():
            raise EvaluationError("environment_cleanup_failed")


def assert_isolated(containers, private_roots):
    roots = tuple(Path(p).resolve() for p in private_roots)
    for container in containers:
        for mount in container.get("Mounts", []):
            if mount.get("Type") != "bind":
                continue
            source = Path(mount["Source"]).resolve()
            if any(source == p or source.is_relative_to(p) or p.is_relative_to(source) for p in roots):
                raise EvaluationError("private_runtime_mount")
        for variable in container.get("Config", {}).get("Env", []):
            name, _, value = variable.partition("=")
            if "HELDOUT" in name.upper() or any(str(p) in value for p in roots):
                raise EvaluationError("private_runtime_environment")


def attach(store, cohort_root):
    """Recover only a recorded harness project, never select an arbitrary Compose target."""
    from scripts.verify_demo import Project

    manifest = store.read("environment.json")
    name = manifest["project"]
    if not name.startswith("xs021-verify-") or not name.endswith("-evaluation"):
        raise EvaluationError("unowned_environment")
    obj = object.__new__(Environment)
    obj.store, obj.runtime, obj.cohort_root, obj.event = store, Path(manifest["runtime_root"]), Path(cohort_root), 10000
    obj.project = object.__new__(Project)
    obj.project.name, obj.project.base = name, Path(manifest["base"])
    obj.project.config, obj.project.output = Path(manifest["config"]), Path(manifest["base"]) / "output"
    obj.project.ports, obj.project.origin = manifest["ports"], manifest["origin"]
    obj.project.extra_compose_files = manifest.get("extra_compose_files", [])
    obj.project.env = {
        k: v
        for k, v in os.environ.items()
        if k in {"PATH", "HOME", "DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG", "LANG", "USER"}
    }
    # Each attachment writes unique immutable diagnostics.
    obj.event = len(list(store.root.glob("environment-log-*.json")))
    return obj
