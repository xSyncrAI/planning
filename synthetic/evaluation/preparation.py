"""Read-only cohort verification and immutable run preparation; never dispatches."""

import hashlib
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.config import Configuration, deployment_matches
from synthetic.evaluation.private import REPO, PrivateStore, canonical, compose_boundaries, guard_root

UNAVAILABLE_STEPS = {
    **dict.fromkeys(("AS10", "AS11", "AS12", "AS13", "AS15", "AS16"), "batch_amendment_required"),
    **dict.fromkeys(("AS08", "AS09"), "supplier_confirmation_required"),
}


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def source_identity():
    paths = (
        subprocess.check_output(
            [
                "git",
                "ls-files",
                "-z",
                "--cached",
                "--others",
                "--exclude-standard",
                "--",
                "backend",
                "agentic-workflow",
                "synthetic",
                "database",
                "scripts",
                "localdev",
                "frontend/src",
                "compose*.yaml",
            ],
            cwd=REPO,
        )
        .decode()
        .split("\0")
    )
    tree = hashlib.sha256()
    for relative in sorted(set(paths) - {""}):
        path = REPO / relative
        tree.update(relative.encode() + b"\0")
        tree.update(hashlib.sha256(path.read_bytes()).digest() if path.is_file() else b"deleted")
    return dict(
        revision=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO).decode().strip(),
        source_sha256=tree.hexdigest(),
    )


def read_json(path):
    return json.loads(Path(path).read_bytes())


def verify_cohort(root, config, record):
    root = guard_root(root, forbidden=compose_boundaries())
    if config.cohort == "development" and record.get("kind") == "development":
        from synthetic.evaluation.development import inventory

        if record.get("sealed_version") != config.dataset_version or inventory(root) != record.get("files"):
            raise EvaluationError("development_verification_failed")
        return root
    if config.cohort == "independent_heldout":
        expected = REPO / "synthetic/heldout/commitments" / (config.dataset_version + ".json")
        if not expected.is_file() or read_json(expected) != record:
            raise EvaluationError("unrecognized_public_commitment")
    if record.get("sealed_version") != config.dataset_version:
        raise EvaluationError("dataset_version_mismatch")
    import importlib.util

    try:
        if importlib.util.find_spec("reportlab") is None:
            # Execution uses the backend environment; sealed verification uses
            # the unchanged locked synthetic renderer environment.
            code = (
                "import json,sys;from synthetic.heldout.seal import verify;"
                "v=json.load(sys.stdin);sys.exit(1 if verify(v['root'],v['record']) else 0)"
            )
            result = subprocess.run(
                [str(REPO / "synthetic/.venv/bin/python"), "-c", code],
                input=json.dumps(dict(root=str(root), record=record)),
                capture_output=True,
                text=True,
                timeout=60,
                cwd=REPO,
            )
            if result.returncode:
                raise EvaluationError("seal_verification_failed")
        else:
            from synthetic.heldout.seal import verify

            if verify(root, record):
                raise EvaluationError("seal_verification_failed")
    except EvaluationError:
        raise
    except Exception:
        raise EvaluationError("seal_verification_failed") from None
    return root


def execution_plan(root, config):
    """Private plan; only operational subsets may later cross the runtime boundary."""
    structured = root / "evaluator/structured/evaluation"
    rendered = root / "evaluator/rendered/evaluation"
    mapping = read_json(structured / "plan-map.json")
    render_map = read_json(rendered / "plan-map.json")
    actions = read_json(structured / "action-steps.json")
    entries = []
    for path in sorted((structured / "labels").glob("*.json")):
        label = read_json(path)
        identity = label["identity"]
        key = identity["plan_id"]
        csv = mapping["cases"].get(key)
        for representation in identity["paths"]:
            if representation not in {"csv", "pdf_real", "pdf_controlled"}:
                raise EvaluationError("unsupported_fixture_path")
            location = csv if representation == "csv" else render_map["cases"][key]
            if location is None:
                raise EvaluationError("missing_fixture_location")
            for repetition in range(config.repetitions):
                entries.append(
                    dict(
                        execution_id=str(uuid4()),
                        case_key=key,
                        batch_key=identity["batch"],
                        family_key=identity["family"],
                        path="csv" if representation == "csv" else "pdf",
                        representation=representation,
                        stage="initial",
                        suite="recovery" if representation == "pdf_controlled" else "business",
                        repetition=repetition,
                        kind="initial",
                        location=location,
                        unavailable_reason="batch_amendment_required" if key == "DC69" else None,
                    )
                )
    steps = []
    for step in actions["steps"]:
        steps.append(
            dict(
                step=step,
                unavailable_reason=UNAVAILABLE_STEPS.get(step["ID"]) if config.cohort == "development" else None,
            )
        )
    if not entries:
        raise EvaluationError("empty_execution_plan")
    keys = [(e["case_key"], e["path"], e["repetition"]) for e in entries]
    if len(set(keys)) != len(keys):
        raise EvaluationError("duplicate_execution_plan")
    replays = []
    for replay in actions["replays"]:
        batch_key, representation = replay["Batch, path"].split(",", 1)
        path = "pdf" if "PDF" in representation else "csv"
        replay_id = str(uuid4())
        setup = [
            e
            for e in entries
            if e["kind"] == "initial"
            and e["batch_key"] == batch_key.strip()
            and e["path"] == path
            and not e["unavailable_reason"]
        ]
        if not setup:
            raise EvaluationError("missing_replay_setup")
        for entry in setup:
            entries.append({**entry, "execution_id": str(uuid4()), "kind": "setup", "replay_id": replay_id})
        ordered = [s.strip() for s in replay["Steps, in order"].split(",")]
        for step_key in ordered:
            instruction = actions["inputs"][step_key]
            if "rerun" not in instruction and "analyze" not in instruction:
                continue
            command = instruction.get("rerun", instruction.get("analyze"))
            target = next((e for e in setup if e["case_key"] == command["case"]), None)
            unavailable = config.cohort == "development" and step_key in UNAVAILABLE_STEPS
            if target is None and unavailable:
                continue
            if target is None:
                raise EvaluationError("missing_replay_case")
            operation_names = {op for k in ordered[: ordered.index(step_key)] for op in actions["inputs"][k]}
            if operation_names & {"confirm_supplier", "correct_field"}:
                stage = "correction"
            elif "reject" in operation_names:
                stage = "duplicate_rejection"
            elif operation_names & {"resolve_issue", "attempt_resolution"}:
                stage = "issue_resolution"
            else:
                stage = "initial"
            entries.append(
                {
                    **target,
                    "execution_id": str(uuid4()),
                    "kind": "action",
                    "replay_id": replay_id,
                    "step_id": step_key,
                    "stage": stage,
                    "unavailable_reason": UNAVAILABLE_STEPS[step_key] if unavailable else None,
                }
            )
        replays.append(dict(id=replay_id, batch_key=batch_key.strip(), path=path, steps=ordered))
    from synthetic.evaluation.runner import operational_batch

    probe_plan = []
    for batch_key, batch in sorted(mapping["batches"].items()):
        candidates = [
            e
            for e in entries
            if e["kind"] == "initial"
            and e["batch_key"] == batch_key
            and e["path"] == "pdf"
            and e["representation"] == "pdf_real"
        ]
        if len(candidates) != 1:
            continue
        payload = operational_batch(root, batch["token"], "pdf")
        if any(
            f["name"].endswith(".csv") and len(f["data"].splitlines()) < 2
            for occurrence in payload
            for f in occurrence["files"]
        ):
            continue
        csv = next(
            (
                e
                for e in entries
                if e["kind"] == "initial" and e["case_key"] == candidates[0]["case_key"] and e["path"] == "csv"
            ),
            None,
        )
        if csv is None:
            continue
        for name in ("transient", "exhausted", "unaffected", "explanation"):
            original = csv if name in {"unaffected", "explanation"} else candidates[0]
            entry = {**original, "execution_id": str(uuid4()), "kind": "probe", "probe_id": name, "suite": "recovery"}
            entries.append(entry)
            probe_plan.append(
                dict(id=name, execution_id=entry["execution_id"], batch_key=batch_key, path=entry["path"])
            )
        break
    controls = []
    for batch_key, batch in render_map["batches"].items():
        for path, run in batch["runs"].items():
            for occurrence in run["occurrences"]:
                for document in occurrence["documents"]:
                    if document.get("role") == "unsupported_control":
                        controls.append(
                            dict(
                                batch_key=batch_key,
                                path=path,
                                document_key=document["document_key"],
                                control_key=document["for"],
                            )
                        )
    return dict(
        executions=entries,
        actions=steps,
        replays=replays,
        affected=actions["affected"],
        inputs=actions["inputs"],
        probes=probe_plan,
        controls=controls,
    )


def prepare(run_root, cohort_root, raw_config, record):
    config = Configuration.parse(raw_config)
    cohort = verify_cohort(cohort_root, config, record)
    store = PrivateStore(run_root, forbidden=(cohort, *compose_boundaries()), create=True)
    existing = {p.name for p in store.root.iterdir() if not p.name.startswith(".tmp-")}
    if (
        existing
        - {"environment.json", "baseline-database.json"}
        - {name for name in existing if name.startswith("environment-log-")}
    ):
        raise EvaluationError("run_already_prepared")
    if "environment.json" in existing:
        environment = store.read("environment.json")
        deployment_matches(config, environment)
        if environment["organization_id"] != config.organization_id or environment["source"] != source_identity():
            raise EvaluationError("environment_identity_mismatch")
    frozen = dict(
        run_id=str(uuid4()),
        frozen_at=datetime.now(UTC).isoformat(),
        config=config.as_dict(),
        config_digest=digest(config.as_dict()),
        source=source_identity(),
        seal=record,
        plan=execution_plan(cohort, config),
    )
    if "environment.json" in existing:
        frozen["environment_digest"] = digest(environment)
    frozen["freeze_digest"] = digest(frozen)
    store.write("frozen.json", frozen)
    return frozen


def resume(run_root, cohort_root, raw_config, record):
    config = Configuration.parse(raw_config)
    cohort = verify_cohort(cohort_root, config, record)
    store = PrivateStore(run_root, forbidden=(cohort, *compose_boundaries()))
    frozen = store.read("frozen.json")
    body = {k: v for k, v in frozen.items() if k != "freeze_digest"}
    if digest(body) != frozen["freeze_digest"]:
        raise EvaluationError("frozen_record_changed")
    if frozen["config_digest"] != digest(config.as_dict()) or frozen["source"] != source_identity():
        raise EvaluationError("frozen_configuration_changed")
    if (
        frozen.get("environment_digest") is not None
        and digest(store.read("environment.json")) != frozen["environment_digest"]
    ):
        raise EvaluationError("frozen_environment_changed")
    if frozen["seal"] != record:
        raise EvaluationError("frozen_seal_changed")
    return frozen
