"""Private coordination around the operational runner. No oracle enters runtime requests."""

import json
import time
from collections import defaultdict
from pathlib import Path

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.config import Configuration
from synthetic.evaluation.ledger import Ledger
from synthetic.evaluation.preparation import digest, read_json, source_identity
from synthetic.evaluation.runner import BatchRunner, OwnerClient, operational_batch


def owner_client(environment):
    manifest = environment.store.read("environment.json")
    passwords = read_json(environment.project.config / "demo-owners.json")
    client = OwnerClient(manifest["api"], manifest["origin"], store=environment.store)
    client.post("/api/v1/auth/login", dict(email="owner@alder-demo.test", password=passwords["alder"]))
    me = client.get("/api/v1/auth/me")
    if not any(m["organization_id"] == manifest["organization_id"] and m["role"] == "owner" for m in me["memberships"]):
        raise EvaluationError("environment_owner_changed")
    return client


def source_keys(environment, org, batch):
    # Observation only, using the existing app login, never runtime label grants.
    rows = environment.read(
        "app",
        "SELECT s.id,s.document_id,s.source_record_id FROM app.source_records s "
        "JOIN app.cases c ON c.organization_id=s.organization_id AND c.source_record_id=s.id "
        "WHERE c.organization_id=%s AND c.batch_id=%s",
        (org, batch),
    )
    return {str(row[0]): dict(document_id=str(row[1]), source_key=row[2]) for row in rows}


def select_case(entry, cases, documents, sources):
    document = documents.get(entry["location"]["document_key"])
    matches = []
    for case in cases:
        if case["document_id"] != document:
            continue
        if entry["path"] == "pdf":
            matches.append(case)
        elif (
            sources.get(case["source_record_id"], {}).get("source_key") == entry["location"]["source_invoice_record_id"]
        ):
            matches.append(case)
    if len(matches) != 1:
        raise EvaluationError("missing_or_ambiguous_case_mapping")
    return matches[0]


def initial_groups(frozen, kinds=("initial",), replay_id=None):
    groups = defaultdict(list)
    for entry in frozen["plan"]["executions"]:
        if entry["kind"] not in kinds or (
            replay_id is not None and (entry.get("replay_id") or entry.get("probe_id")) != replay_id
        ):
            continue
        groups[
            (entry["batch_key"], entry["path"], entry["repetition"], (entry.get("replay_id") or entry.get("probe_id")))
        ].append(entry)
    return groups


def failure_elapsed_ms(runner, group):
    """No analysis duration for readiness/intake failures; recover admission clocks explicitly."""
    name = "checkpoint-" + group + "-analysis.json"
    if not (runner.store.root / name).exists():
        return None
    started = runner.admission_clock.get(group)
    if started is not None:
        return round((time.monotonic() - started) * 1000, 3)
    from datetime import UTC, datetime

    created = datetime.fromisoformat(runner.store.read(name)["created_at"].replace("Z", "+00:00"))
    return max(0, round((datetime.now(UTC) - created).total_seconds() * 1000, 3))


def execute_initial(environment, cohort_root, frozen, *, only_groups=None, kinds=("initial",), replay_id=None):
    """Run frozen initial groups; only_groups is used by development integration tests."""
    config = Configuration.parse(frozen["config"])
    if only_groups is not None and config.cohort != "development":
        raise EvaluationError("heldout_subset_forbidden")
    manifest = environment.store.read("environment.json")
    if config.organization_id != manifest["organization_id"]:
        raise EvaluationError("environment_organization_mismatch")
    if source_identity() != frozen["source"]:
        raise EvaluationError("frozen_configuration_changed")
    environment.inspect_isolation()
    book = Ledger(environment.store, frozen)
    from datetime import UTC, datetime

    if not (environment.store.root / "execution-start.json").exists():
        environment.store.write("execution-start.json", dict(executed_at=datetime.now(UTC).isoformat()))
    client = None
    mapping = read_json(Path(cohort_root) / "evaluator/structured/evaluation/plan-map.json")
    try:
        for group_key, entries in initial_groups(frozen, kinds, replay_id).items():
            if only_groups is not None and group_key[:3] not in only_groups:
                continue
            if all(
                e["state"] != "pending"
                for e in book.snapshot()["executions"]
                if e["execution_id"] in {x["execution_id"] for x in entries}
            ):
                continue
            batch_key, path, _, _ = group_key
            group = digest([frozen["run_id"], *group_key])[:32]
            if client is not None:
                client.close()
            environment.partition(group)
            client = owner_client(environment)
            runner = BatchRunner(client, environment.store, config.organization_id, config.timeout_seconds)
            started = time.monotonic()
            phase = "intake"
            intake = None
            runner.last_intake = None
            try:
                from synthetic.evaluation.controlled import configure, profiles

                controlled = profiles(cohort_root, entries)
                configure(environment, controlled)
                payload = operational_batch(cohort_root, mapping["batches"][batch_key]["token"], path)
                intake = runner.intake(group, payload)
                phase = "analysis"
                if source_identity() != frozen["source"]:
                    raise EvaluationError("frozen_configuration_changed")

                def reserve(entries=entries):
                    for entry in entries:
                        if entry["unavailable_reason"]:
                            continue
                        for provider in config.providers:
                            if provider.provider in {"openai", "anthropic"}:
                                if manifest.get("offline_pdf"):
                                    raise EvaluationError("provider_mode_mismatch")
                                for ordinal in range(1, provider.max_attempts + 1):
                                    book.reserve(entry["execution_id"], provider.stage, ordinal)

                receipt = runner.start(group, intake["batch_id"], before_dispatch=reserve)
                requests = runner.completed(receipt)
                cases = [client.get(runner.base + "/cases/" + request["case_id"]) for request in requests]
                sources = source_keys(environment, config.organization_id, intake["batch_id"])
                for entry in entries:
                    if entry["unavailable_reason"]:
                        book.observe(entry["execution_id"], "abstained", dict(reason=entry["unavailable_reason"]))
                        continue
                    request = None
                    try:
                        case = select_case(entry, cases, intake["documents"], sources)
                        request = next(r for r in requests if r["case_id"] == case["id"])
                        if (
                            request.get("censored")
                            or request["processing"] != "completed"
                            or request["disposition"] != "accepted"
                        ):
                            audit = environment.read(
                                "workflow",
                                "SELECT attempt_count,result FROM workflow.jobs WHERE request_id=%s",
                                (request["id"],),
                            )
                            result = (audit[0][1] or {}) if audit else {}
                            book.observe(
                                entry["execution_id"],
                                "processing_failed",
                                dict(
                                    request=request,
                                    detail=case,
                                    intake=intake,
                                    reason="execution_timeout" if request.get("censored") else "analysis_not_accepted",
                                    elapsed_ms=request["terminal_observation_ms"],
                                    censored=bool(request.get("censored")),
                                    retries=max(0, audit[0][0] - 1) if audit else 0,
                                    provider_records=[
                                        dict(id=r["id"], calls=r["calls"]) for r in result.get("extractions", [])
                                    ],
                                    structured_valid=False,
                                ),
                            )
                            continue
                        observed = runner.collect(request, detailed=entry["kind"] != "setup")
                        observed["stages"] = collect_stages(environment, request)
                        wire_rows = environment.read(
                            "workflow",
                            "SELECT result,input_payload FROM workflow.jobs WHERE request_id=%s",
                            (request["id"],),
                        )
                        wire = wire_rows[0] if wire_rows else None
                        if wire is None or wire[0]["request_id"] != request["id"]:
                            raise EvaluationError("wire_result_identity_mismatch")
                        observed["wire_result"] = wire[0]
                        observed["wire_input"] = wire[1]
                        elapsed = request["terminal_observation_ms"]
                        observed.update(
                            intake=intake,
                            elapsed_ms=elapsed,
                            intake_elapsed_ms=round((time.monotonic() - started) * 1000, 3),
                            censored=False,
                        )
                        audit_rows = environment.read(
                            "workflow", "SELECT attempt_count FROM workflow.jobs WHERE request_id=%s", (request["id"],)
                        )
                        audit = audit_rows[0] if audit_rows else None
                        observed["retries"] = max(0, audit[0] - 1) if audit else 0
                        observed["structured_valid"] = request["processing"] == "completed"
                        observed["provider_records"] = [
                            {"id": r["id"], "calls": r["calls"]} for r in wire[0].get("extractions", [])
                        ]
                        book.observe(
                            entry["execution_id"],
                            (
                                "extraction_failed"
                                if any(
                                    r["state"] != "completed"
                                    for r in wire[0].get("extractions", [])
                                    if r["document_id"] == intake["documents"][entry["location"]["document_key"]]
                                )
                                else "completed"
                            )
                            if request["disposition"] == "accepted"
                            else "processing_failed",
                            observed,
                        )
                    except EvaluationError as exc:
                        book.observe(
                            entry["execution_id"],
                            "processing_failed",
                            dict(
                                reason=str(exc),
                                intake=intake,
                                elapsed_ms=request["terminal_observation_ms"]
                                if request
                                else failure_elapsed_ms(runner, group),
                                censored=False,
                            ),
                        )
            except EvaluationError as exc:
                intake = intake or getattr(runner, "last_intake", None)
                if str(exc) in {"frozen_configuration_changed", "provider_mode_mismatch"}:
                    raise
                for entry in entries:
                    state = (
                        "abstained"
                        if entry["unavailable_reason"] or str(exc) == "evaluation_budget_exhausted"
                        else ("extraction_failed" if path == "pdf" and phase == "intake" else "processing_failed")
                    )
                    book.observe(
                        entry["execution_id"],
                        state,
                        dict(
                            reason=entry["unavailable_reason"] or str(exc),
                            phase=phase,
                            intake=intake,
                            elapsed_ms=failure_elapsed_ms(runner, group),
                            intake_elapsed_ms=round((time.monotonic() - started) * 1000, 3),
                            censored=str(exc) == "execution_timeout",
                        ),
                    )
        return book.snapshot()
    finally:
        from synthetic.evaluation.controlled import configure

        configure(environment, [])
        if client is not None:
            client.close()


def collect_stages(environment, request):
    """Read actual harness-recorded stages, pinned to request and case identities."""
    import subprocess

    containers = environment.capture(environment.project.compose, "ps", "-q", "workflow-worker").stdout.split()
    code = (
        "import glob,json;rows=[]\n"
        "for p in glob.glob('/tmp/evaluation-stage-*.jsonl'):\n"
        " with open(p) as f:\n"
        "  header=f.readline()\n"
        "  if not header.endswith('\\n'):continue\n"
        "  if json.loads(header).get('transport_request_id')!=" + repr(request["id"]) + ":continue\n"
        "  rows.extend(json.loads(line) for line in f if line.endswith('\\n'))\n"
        "print(json.dumps(rows))"
    )
    rows = []
    for container in containers:
        result = subprocess.run(
            ["docker", "exec", container, "python", "-c", code], check=True, capture_output=True, text=True, timeout=30
        )
        rows.extend(json.loads(result.stdout))
    return select_stages(rows, request)


def select_stages(rows, request):
    selected = None
    for row in rows:
        if "request" not in row:
            continue
        if row["transport_request_id"] != request["id"]:
            continue
        if row["request"]["snapshot_id"] != request["snapshot_id"]:
            raise EvaluationError("stage_identity_mismatch")
        entries = [
            e for e in row["request"]["entries"] if e["matching_result"]["identity"]["case_id"] == request["case_id"]
        ]
        if len(entries) != 1:
            raise EvaluationError("stage_case_identity_mismatch")
        entry = entries[0]
        identity = entry["matching_result"]["identity"]
        if identity["input_revision"] != request["input_revision"] or identity["snapshot_id"] != request["snapshot_id"]:
            raise EvaluationError("stage_identity_mismatch")
        candidate = dict(
            extraction=dict(
                request=entry["matching_request"]["extraction_request"],
                result=entry["matching_request"]["extraction_result"],
            ),
            matching=dict(request=entry["matching_request"], result=entry["matching_result"]),
            reconciliation=row,
        )
        if selected is not None and selected != candidate:
            raise EvaluationError("conflicting_stage_observation")
        selected = candidate
    if selected is None:
        raise EvaluationError("missing_stage_observation")
    return selected


def execute_replays(environment, cohort_root, frozen, *, only_batches=None):
    from synthetic.evaluation.actions import ActionRunner
    from synthetic.evaluation.preparation import UNAVAILABLE_STEPS

    config = Configuration.parse(frozen["config"])
    book = Ledger(environment.store, frozen)
    if only_batches is not None and config.cohort != "development":
        raise EvaluationError("heldout_subset_forbidden")
    for replay in frozen["plan"]["replays"]:
        if only_batches is not None and replay["batch_key"] not in only_batches:
            continue
        execute_initial(environment, cohort_root, frozen, kinds=("setup",), replay_id=replay["id"])
        setup = [
            r
            for r in book.snapshot()["executions"]
            if r["plan"]["kind"] == "setup" and r["plan"].get("replay_id") == replay["id"]
        ]
        key = digest([frozen["run_id"], replay["id"]])[:24]
        if any(
            row["observation"] is None
            or not row["observation"].get("detail", {}).get("accepted_analysis", {}).get("current")
            for row in setup
        ):
            name = key + "-replay-unavailable.json"
            if not (environment.store.root / name).exists():
                environment.store.write(name, dict(reason="initial_accepted_state_unavailable"))
            for entry in frozen["plan"]["executions"]:
                if entry.get("replay_id") == replay["id"] and entry["kind"] == "action":
                    book.observe(entry["execution_id"], "abstained", dict(reason="initial_accepted_state_unavailable"))
            continue
        cases = {r["plan"]["case_key"]: r["observation"]["detail"]["id"] for r in setup}
        client = owner_client(environment)
        runner = BatchRunner(client, environment.store, config.organization_id, config.timeout_seconds)
        action_runner = ActionRunner(runner)
        try:
            for step in replay["steps"]:
                step_key = key + "-" + digest(step)[:8]
                if config.cohort == "development" and step in UNAVAILABLE_STEPS:
                    for entry in frozen["plan"]["executions"]:
                        if entry.get("replay_id") == replay["id"] and entry.get("step_id") == step:
                            book.observe(entry["execution_id"], "abstained", dict(reason=UNAVAILABLE_STEPS[step]))
                    runner.checkpoint(
                        step_key + "-action",
                        lambda step=step: dict(availability="unavailable", reason=UNAVAILABLE_STEPS[step]),
                    )
                    continue
                instruction = frozen["plan"]["inputs"][step]
                operations = set(instruction) - {"actor"}
                if len(operations) != 1:
                    raise EvaluationError("invalid_action_plan")
                operation = next(iter(operations))
                data = instruction[operation]
                if operation in {"rerun", "analyze"}:
                    action_entry = next(
                        e
                        for e in frozen["plan"]["executions"]
                        if e.get("step_id") == step and e.get("replay_id") == replay["id"]
                    )

                    def reserve_action(action_entry=action_entry):
                        for provider in config.providers:
                            if provider.provider in {"openai", "anthropic"}:
                                for ordinal in range(1, provider.max_attempts + 1):
                                    book.reserve(action_entry["execution_id"], provider.stage, ordinal)

                    action_runner.before_dispatch = reserve_action
                else:
                    action_runner.before_dispatch = None
                try:
                    observed = action_runner.execute(
                        cases[data["case"]], step_key, operation, data, list(cases.values())
                    )
                except EvaluationError as exc:
                    known = str(exc) in {
                        "action_issue_missing",
                        "correction_source_missing",
                        "evaluation_budget_exhausted",
                    } or str(exc).startswith("application_command_failed_4")
                    if not known:
                        raise
                    before = environment.store.read("checkpoint-" + step_key + "-before.json")
                    failure = dict(
                        before=before,
                        after={cid: client.get(runner.base + "/cases/" + cid) for cid in cases.values()},
                        receipt=dict(command_outcome="not_applied", reason=str(exc)),
                    )
                    observed = runner.checkpoint(step_key + "-action", lambda failure=failure: failure)
                    if operation in {"rerun", "analyze"}:
                        book.observe(
                            action_entry["execution_id"],
                            "abstained" if str(exc) == "evaluation_budget_exhausted" else "processing_failed",
                            dict(reason=str(exc)),
                        )
                    continue
                if observed["receipt"].get("command_outcome") == "not_applied":
                    continue
                if operation in {"rerun", "analyze"}:
                    entry = next(
                        e
                        for e in frozen["plan"]["executions"]
                        if e["kind"] == "action" and e["replay_id"] == replay["id"] and e["step_id"] == step
                    )
                    observation = observed["receipt"]["observation"]
                    if observation.get("censored") or "detail" not in observation:
                        book.observe(entry["execution_id"], "processing_failed", observation)
                        continue
                    observation["stages"] = collect_stages(environment, observation["request"])
                    audit = environment.read(
                        "workflow",
                        "SELECT attempt_count FROM workflow.jobs WHERE request_id=%s",
                        (observation["request"]["id"],),
                    )
                    observation["retries"] = max(0, audit[0][0] - 1) if audit else 0
                    observation["elapsed_ms"] = observation["request"]["terminal_observation_ms"]
                    observation["structured_valid"] = observation["request"]["processing"] == "completed"
                    observation["intake"] = setup[0]["observation"]["intake"]
                    book.observe(
                        entry["execution_id"],
                        "completed" if observation["request"]["disposition"] == "accepted" else "processing_failed",
                        observation,
                    )
        finally:
            client.close()
    return book.snapshot()
