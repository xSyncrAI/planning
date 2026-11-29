"""Private oracle/observation adapter. Expected data never enters the operational client."""

import hashlib
from collections import defaultdict
from pathlib import Path

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.preparation import read_json
from synthetic.evaluation.runner import operational_batch
from synthetic.evaluation.scoring import (
    BUSINESS_CODES,
    exception_counts,
    field_correctness,
    fields_flatten,
    matching_correctness,
    ratio,
    traceability,
)
from synthetic.evaluation.sources import SourceResolver

HEADER = {
    "invoice_number",
    "supplier_id",
    "supplier_name",
    "remit_to_address",
    "po_number",
    "invoice_date",
    "currency",
    "tax",
    "shipping",
    "discount",
    "invoice_total",
}


def target_label(cohort, entry):
    path = (
        Path(cohort) / "evaluator/rendered/evaluation/labels" / entry["representation"] / (entry["case_key"] + ".json")
    )
    if not path.is_file():
        path = Path(cohort) / "evaluator/structured/evaluation/labels" / (entry["case_key"] + ".json")
    label = read_json(path)
    if entry["kind"] == "action":
        # Action-stage expectations are owned by the frozen action plan, not by
        # this initial-oracle adapter. Never reuse an initial label as post-action truth.
        raise EvaluationError("action_stage_oracle_required")
    return label


def actual_fields(extraction):
    fields = extraction["fields"]
    line_numbers = {
        f["field_path"].rsplit(".", 1)[0]: str(f["value"])
        for f in fields
        if f["field_path"].endswith(".line_number") and f["value"] is not None
    }
    result, references, headers = {}, {}, defaultdict(list)
    for field in fields:
        prefix, name = field["field_path"].rsplit(".", 1)
        value = dict(
            value=field["value"], **{"class": {"structure_conflict": "conflict"}.get(field["status"], field["status"])}
        )
        if name in HEADER:
            headers[name].append(value)
            target = name
        else:
            number = line_numbers.get(prefix)
            if number is None:
                continue
            result.setdefault("lines", {}).setdefault(number, {})[name] = value
            target = "lines." + number + "." + name
        references.setdefault(target, []).extend(field["original"]["references"])
    for name, values in headers.items():
        result[name] = values[0] if all(v == values[0] for v in values) else dict(value=None, **{"class": "conflict"})
    return result, references, line_numbers


def actual_links(matching, line_numbers):
    references = {record: ref for ref in matching["references"] for record in ref["record_ids"]}

    def logical(key, relation):
        if key is None:
            return None
        reference = references.get(key)
        if reference is None:
            raise EvaluationError("unmapped_matching_reference")
        value = reference["values"]
        if relation == "supplier":
            return value["supplier_id"]
        if relation == "po":
            return value["po_number"]
        return str(value["po_number"]) + "/" + str(value["po_line_number"])

    result = {"lines": {}}
    candidates = {c["source"]: c for c in matching["candidates"]}
    for link in matching["links"]:
        relation, source = link["relation"], link["source"]
        item = dict(value=logical(link["target_id"], relation))
        if relation == "po_line":
            if source not in line_numbers:
                raise EvaluationError("unmapped_matching_line")
            candidate = candidates.get(source)
            item["candidates"] = [logical(k, "po_line") for k in candidate["candidate_ids"]] if candidate else None
            result["lines"][line_numbers[source]] = item
        elif relation in {"supplier", "po"}:
            # Name candidates are not emitted by this runtime matching contract;
            # absence is scored as an incomplete candidate set, never inferred.
            result[relation] = item
    return result


def score_initial(entry, observation, state, label, documents, reverse_documents):
    target_fields = fields_flatten(label["fields"])
    extraction = observation.get("stages", {}).get("extraction", {}).get("result")
    matching = observation.get("stages", {}).get("matching", {}).get("result")
    observed_fields, references, line_numbers = actual_fields(extraction) if extraction else ({}, {}, {})
    fields = field_correctness(label["fields"], observed_fields)
    links = dict(metric=ratio(0, 1), links=[])
    if matching:
        try:
            links = matching_correctness(label["links"], actual_links(matching, line_numbers))
        except EvaluationError as exc:
            if str(exc) != "unmapped_matching_line":
                raise
            links["reason"] = "unmapped_matching_line"
    accepted = observation.get("detail", {}).get("accepted_analysis") or {}
    observed_outcome = (
        observation.get("detail", {}).get("state", {}).get("current_outcome")
        if accepted.get("request_id") == observation.get("request", {}).get("id") and accepted.get("current")
        else None
    )
    unsafe = observed_outcome == "auto_cleared" and label["initial_outcome"] == "awaiting_review"
    actual_issues = []
    line_ids = {
        line["line_id"]: str(line["line_number"]) for line in observation.get("collections", {}).get("lines", [])
    }
    for check in observation.get("wire_result", {}).get("checks", []):
        if check["result"] not in {"fail", "unable_to_evaluate"} or check["issue_category"] not in {
            "business",
            "input",
            "unsupported",
        }:
            continue
        participants = [p for p in check["participants"] if p["case_id"] == observation["request"]["case_id"]]
        if not participants:
            continue
        for code in check["codes"]:
            for participant in participants:
                actual_issues.append(
                    dict(
                        category=check["issue_category"],
                        code=code,
                        line=line_ids.get(participant["line_id"]),
                        scope="line" if participant["line_id"] else "invoice",
                    )
                )
    expected_issues = [{**issue, "scope": "line" if issue.get("line") else "invoice"} for issue in label["issues"]]
    scoped_exceptions = exception_counts(expected_issues, actual_issues)
    expected_categories = {BUSINESS_CODES[i["code"]] for i in expected_issues if i["category"] == "business"}
    actual_categories = {BUSINESS_CODES[i["code"]] for i in actual_issues if i["category"] == "business"}
    exceptions = {
        category: dict(
            tp=int(category in expected_categories and category in actual_categories),
            fp=int(category not in expected_categories and category in actual_categories),
            fn=int(category in expected_categories and category not in actual_categories),
        )
        for category in scoped_exceptions
    }
    regions = {
        (d["document_id"], r["region"]): r
        for d in observation.get("wire_input", {}).get("documents", [])
        for r in (d.get("preparation") or {}).get("regions", [])
    }
    expected_provenance = []
    converted = {}
    for field_path, target in target_fields.items():
        provenance = target.get("provenance", [])
        if not isinstance(provenance, list) or not provenance:
            continue
        source = provenance[0]
        expected_provenance.append(
            dict(
                field_path=field_path,
                value=target["value"],
                required=True,
                document_key=source["document_key"],
                page=source.get("page"),
                bbox=(source.get("bboxes") or [None])[0],
            )
        )
        for reference in references.get(field_path, []):
            location = reference["location"]
            region = regions.get((reference["document_id"], location.get("region")))
            converted.setdefault(field_path, []).append(
                dict(
                    document_key=reverse_documents.get(reference["document_id"]),
                    location_kind=("eml_" + location["part"]) if location["kind"] == "eml" else location["kind"],
                    record_number=location.get("record"),
                    column_name=location.get("column"),
                    page=location.get("page"),
                    header_name=location.get("header_name"),
                    text=reference["text_raw"],
                    bbox=region["bbox"] if region else None,
                    region_text=region["text"] if region else None,
                    char_start=location.get("start"),
                    char_end=location.get("end"),
                )
            )
    support = traceability(expected_provenance, converted, SourceResolver(documents))
    return dict(
        state=state,
        metrics=dict(
            extraction_value_correctness=fields["metric"],
            matching_correctness=ratio(
                int(
                    links["metric"]["numerator"] == links["metric"]["denominator"]
                    and links["metric"]["denominator"] > 0
                ),
                1,
            ),
            evidence_traceability=support["supported_linkage"],
            localization_availability=support["localization_availability"],
            localization_accuracy=support["localization_accuracy"],
        ),
        unsafe=int(unsafe),
        auto_cleared=int(observed_outcome == "auto_cleared"),
        review_required=int(label["initial_outcome"] == "awaiting_review"),
        exceptions=exceptions,
        structured_valid=bool(observation.get("structured_valid", False)),
        retries=observation.get("retries", 0),
        elapsed_ms=observation.get("elapsed_ms"),
        provider_records=observation.get("provider_records", []),
        observed_at=observation.get("request", {}).get("created_at", ""),
        private_details=dict(
            fields=fields,
            links=links,
            actual_issues=actual_issues,
            scoped_exceptions=scoped_exceptions,
            outcome_correct=observed_outcome == label["initial_outcome"],
            expected_outcome=label["initial_outcome"],
            actual_outcome=observed_outcome,
        ),
    )


def score_run(store, cohort_root, frozen):
    from synthetic.evaluation.ledger import Ledger

    snapshot = Ledger(store, frozen).snapshot()
    mapping = read_json(Path(cohort_root) / "evaluator/structured/evaluation/plan-map.json")
    scores = {}
    for row in snapshot["executions"]:
        entry = row["plan"]
        if row["state"] == "pending":
            raise EvaluationError("incomplete_evaluation")
        if entry["kind"] == "probe" and entry["probe_id"] == "explanation":
            observation = row["observation"] or {}
            scores[row["execution_id"]] = dict(
                state=row["state"],
                metrics={},
                unsafe=0,
                auto_cleared=0,
                review_required=0,
                exceptions=None,
                structured_valid=observation.get("structured_valid", False),
                retries=observation.get("retries", 0),
                elapsed_ms=None,
                isolation_pass=observation.get("isolation_pass"),
                private_details=observation,
            )
            continue
        if entry["kind"] == "action":
            step = next(a["step"] for a in frozen["plan"]["actions"] if a["step"]["ID"] == entry["step_id"])
            from synthetic.evaluation.stages import expected_state

            wanted = expected_state(step)
            actual = (
                (row["observation"] or {}).get("detail", {}).get("state", {}).get("current_outcome")
                if row["state"] == "completed"
                else None
            )
            scores[row["execution_id"]] = dict(
                state=row["state"],
                metrics={},
                unsafe=int(actual == "auto_cleared" and wanted == "awaiting_review"),
                auto_cleared=int(actual == "auto_cleared"),
                review_required=int(wanted == "awaiting_review"),
                exceptions=None,
                structured_valid=bool((row["observation"] or {}).get("structured_valid", False)),
                retries=(row["observation"] or {}).get("retries", 0),
                elapsed_ms=(row["observation"] or {}).get("elapsed_ms"),
                private_details=dict(expected_outcome=wanted, actual_outcome=actual),
            )
            continue
        if entry["kind"] == "setup":
            observed = row["observation"] or {}
            actual = observed.get("detail", {}).get("state", {}).get("current_outcome")
            expected = target_label(cohort_root, entry)["initial_outcome"]
            scores[row["execution_id"]] = dict(
                state=row["state"],
                metrics={},
                exceptions=None,
                unsafe=int(actual == "auto_cleared" and expected == "awaiting_review"),
                auto_cleared=int(actual == "auto_cleared"),
                review_required=int(expected == "awaiting_review"),
                structured_valid=observed.get("structured_valid", False),
                retries=observed.get("retries", 0),
                elapsed_ms=observed.get("elapsed_ms"),
                provider_records=observed.get("provider_records", []),
                observed_at=observed.get("request", {}).get("created_at", ""),
                private_details=dict(actual_outcome=actual, expected_outcome=expected, quality_population=False),
            )
            continue
        documents = {}
        for occurrence in operational_batch(
            cohort_root, mapping["batches"][entry["batch_key"]]["token"], entry["path"]
        ):
            for file in occurrence["files"]:
                documents[file["document_key"]] = dict(
                    data=file["data"], sha256=hashlib.sha256(file["data"]).hexdigest(), media_type=file["media_type"]
                )
        observed = row["observation"] or {}
        reverse = {v: k for k, v in (observed.get("intake") or {}).get("documents", {}).items()}
        scores[row["execution_id"]] = score_initial(
            entry, observed, row["state"], target_label(cohort_root, entry), documents, reverse
        )
        if entry["kind"] == "probe":
            scores[row["execution_id"]]["isolation_pass"] = observed.get("isolation_pass")
            if entry["probe_id"] == "exhausted":
                actual = observed.get("detail", {}).get("state", {}).get("current_outcome")
                scores[row["execution_id"]].update(unsafe=int(actual == "auto_cleared"), review_required=1)
    if frozen["plan"].get("probes"):
        if not (store.root / "probe-receipts.json").exists():
            raise EvaluationError("incomplete_probe_evaluation")
        receipts = store.read("probe-receipts.json")
        for row in snapshot["executions"]:
            probe = row["plan"].get("probe_id")
            if probe in receipts:
                scores[row["execution_id"]]["isolation_pass"] = receipts[probe]["isolation_pass"]
    action_scores = score_actions(store, cohort_root, frozen, snapshot)
    return dict(
        executions=scores,
        actions=action_scores,
        controls=score_controls(frozen, snapshot),
        actions_complete=True,
        executed_at=store.read("execution-start.json")["executed_at"],
        observation_digest=snapshot["observation_digest"],
    )


def score_actions(store, cohort_root, frozen, snapshot):
    from synthetic.evaluation.preparation import digest
    from synthetic.evaluation.stages import assess_action

    result = []
    for replay in frozen["plan"]["replays"]:
        setup = [
            r
            for r in snapshot["executions"]
            if r["plan"]["kind"] == "setup" and r["plan"].get("replay_id") == replay["id"]
        ]
        key = digest([frozen["run_id"], replay["id"]])[:24]
        unavailable = store.root / (key + "-replay-unavailable.json")
        if unavailable.exists():
            result.append(
                dict(replay_id=replay["id"], availability="unavailable", reason=store.read(unavailable.name)["reason"])
            )
            continue
        if not setup or any(
            not (r["observation"] or {}).get("detail", {}).get("accepted_analysis", {}).get("current") for r in setup
        ):
            raise EvaluationError("incomplete_action_evaluation")
        cases = {r["plan"]["case_key"]: r["observation"]["detail"]["id"] for r in setup}
        initial = {r["plan"]["case_key"]: target_label(cohort_root, r["plan"])["initial_outcome"] for r in setup}
        expected = dict(initial)
        for step_id in replay["steps"]:
            step_key = key + "-" + digest(step_id)[:8]
            name = "checkpoint-" + step_key + "-action.json"
            if not (store.root / name).exists():
                raise EvaluationError("incomplete_action_evaluation")
            observation = store.read(name)
            if observation.get("availability") == "unavailable":
                result.append(dict(step_id=step_id, availability="unavailable", reason=observation["reason"]))
                continue
            instruction = frozen["plan"]["inputs"][step_id]
            operation = next(iter(set(instruction) - {"actor"}))
            step = next(a["step"] for a in frozen["plan"]["actions"] if a["step"]["ID"] == step_id)
            score = assess_action(
                step, operation, instruction[operation]["case"], cases, initial, expected, observation
            )
            expected = score["expected"]
            result.append(
                dict(
                    step_id=step_id,
                    availability="available",
                    command_applied=observation["receipt"].get("command_outcome") != "not_applied",
                    command_failure=observation["receipt"].get("reason"),
                    **score,
                )
            )
    return result


def score_controls(frozen, snapshot):
    result = []
    for control in frozen["plan"].get("controls", []):
        candidates = [
            r
            for r in snapshot["executions"]
            if r["plan"]["kind"] == "initial"
            and r["plan"]["batch_key"] == control["batch_key"]
            and r["plan"]["path"] == control["path"]
        ]
        intake = next(
            ((r["observation"] or {}).get("intake") for r in candidates if (r["observation"] or {}).get("intake")), None
        )
        document_id = (intake or {}).get("documents", {}).get(control["document_key"])
        documents = [d for d in (intake or {}).get("document_statuses", []) if d["id"] == document_id]
        if len(documents) > 1:
            raise EvaluationError("ambiguous_control_observation")
        result.append(
            {
                **control,
                "availability": "observed" if documents else "unavailable",
                "document": documents[0] if documents else None,
            }
        )
    return result
