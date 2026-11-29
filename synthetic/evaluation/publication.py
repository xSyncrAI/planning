"""Allowlisted evaluation-v1 export from private scores; no provider calls or label grants."""

import json
from collections import defaultdict
from decimal import Decimal

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.private import canonical
from synthetic.evaluation.scoring import ratio


def decimal_text(value):
    number = Decimal(str(value))
    if not number.is_finite() or number < 0:
        raise EvaluationError("invalid_public_metric")
    return format(number.quantize(Decimal("0.000000000001")), "f")


def metric(name, scope, unit, value, *, category="all", statistic="ratio"):
    return dict(
        id=name,
        path=scope[0],
        stage=scope[1],
        suite=scope[2],
        category=category,
        unit=unit,
        statistic=statistic,
        **value,
    )


def export_report(frozen, scored, *, compromised=False):
    """scored is private, independently computed output indexed by planned execution UUID."""
    from src.evaluation_models import MAX_BYTES, Report

    expected = {e["execution_id"]: e for e in frozen["plan"]["executions"]}
    if set(scored["executions"]) != set(expected) or not scored.get("actions_complete"):
        raise EvaluationError("incomplete_evaluation")
    if frozen["config"]["cohort"] == "independent_heldout" and compromised:
        raise EvaluationError("cohort_compromised")
    scopes = defaultdict(list)
    for key, entry in expected.items():
        row = scored["executions"][key]
        if row["state"] not in {"completed", "extraction_failed", "processing_failed", "abstained"}:
            raise EvaluationError("incomplete_evaluation")
        scopes[(entry["path"], entry["stage"], entry["suite"])].append((entry, row))
    samples, metrics = [], []
    provider_seen = {}
    retry_counts = {}
    for key, row in sorted(scored["executions"].items(), key=lambda item: (item[1].get("observed_at", ""), item[0])):
        retries = row["retries"]
        for record in row.get("provider_records", []):
            prior = provider_seen.get(record["id"])
            if prior is not None and prior != record["calls"]:
                raise EvaluationError("conflicting_provider_record")
            if prior is None:
                retries += max(0, len(record["calls"]) - 1)
                provider_seen[record["id"]] = record["calls"]
        retry_counts[key] = retries
    for scope, rows in sorted(scopes.items()):
        samples.append(
            dict(
                path=scope[0],
                stage=scope[1],
                suite=scope[2],
                cases=len({e["case_key"] for e, _ in rows}),
                families=len({e["family_key"] for e, _ in rows}),
                batches=len({e["batch_key"] for e, _ in rows}),
                executions=len(rows),
                **{
                    state: sum(r["state"] == state for _, r in rows)
                    for state in ("completed", "extraction_failed", "processing_failed", "abstained")
                },
            )
        )
        # Setup analyses are execution observations, never additional quality cases.
        # Choose the prespecified initial observation, not the best replay result.
        primary = {}
        for entry, row in rows:
            case_key = entry["case_key"]
            if entry.get("kind", "initial") in {"setup", "probe", "action"}:
                continue
            if case_key in primary:
                raise EvaluationError("public_repetition_scope_unsupported")
            primary[case_key] = (entry, row)
        quality_rows = list(primary.values())
        for name, unit in (
            ("extraction_value_correctness", "field"),
            ("matching_correctness", "invoice_case"),
            ("evidence_traceability", "field"),
            ("localization_availability", "field"),
            ("localization_accuracy", "field"),
        ):
            available = [r["metrics"].get(name) for _, r in quality_rows]
            if available and all(v is not None and v["status"] in {"measured", "undefined"} for v in available):
                value = ratio(sum(v["numerator"] for v in available), sum(v["denominator"] for v in available))
            else:
                value = dict(
                    status="unmeasured",
                    reason="no_provider_boxes" if name == "localization_accuracy" else "not_measured",
                    value=None,
                    numerator=None,
                    denominator=None,
                )
            if scope[2] == "recovery" and name == "extraction_value_correctness":
                value = dict(status="unmeasured", reason="not_applicable", value=None, numerator=None, denominator=None)
            metrics.append(metric(name, scope, unit, value))
        safety_rows = (
            rows
            if scope[2] == "recovery" or scope[1] != "initial"
            else [(e, r) for e, r in rows if e.get("kind", "initial") != "setup"]
        )
        safety = {}
        for entry, row in safety_rows:
            counts = safety.setdefault(entry["case_key"], dict(unsafe=0, auto_cleared=0, review_required=0))
            for name in counts:
                counts[name] = max(counts[name], row[name])
        unsafe = sum(r["unsafe"] for r in safety.values())
        metrics.extend(
            [
                metric(
                    "unsafe_auto_clear_rate",
                    scope,
                    "invoice_case",
                    ratio(unsafe, sum(r["auto_cleared"] for r in safety.values())),
                ),
                metric(
                    "unsafe_review_required_rate",
                    scope,
                    "invoice_case",
                    ratio(unsafe, sum(r["review_required"] for r in safety.values())),
                ),
            ]
        )
        if scope[2] == "business":
            for category in (
                "price",
                "quantity",
                "arithmetic",
                "duplicate",
                "missing_po",
                "supplier",
                "field_validation",
            ):
                if not quality_rows or any(r["exceptions"] is None for _, r in quality_rows):
                    value = dict(
                        status="unmeasured", reason="not_measured", value=None, numerator=None, denominator=None
                    )
                    metrics.extend(
                        [
                            metric("exception_precision", scope, "invoice_case", value, category=category),
                            metric("exception_recall", scope, "invoice_case", value, category=category),
                        ]
                    )
                    continue
                counts = [r["exceptions"].get(category, dict(tp=0, fp=0, fn=0)) for _, r in quality_rows]
                tp, fp, fn = (sum(c[k] for c in counts) for k in ("tp", "fp", "fn"))
                metrics.extend(
                    [
                        metric("exception_precision", scope, "invoice_case", ratio(tp, tp + fp), category=category),
                        metric("exception_recall", scope, "invoice_case", ratio(tp, tp + fn), category=category),
                    ]
                )
        for name, flag in (("structured_output_validity", "structured_valid"), ("failure_isolation", "isolation_pass")):
            value = (
                ratio(sum(r[flag] for _, r in rows), len(rows))
                if all(type(r.get(flag)) is bool for _, r in rows)
                else dict(status="unmeasured", reason="not_measured", value=None, numerator=None, denominator=None)
            )
            metrics.append(metric(name, scope, "execution", value))
        metrics.append(
            metric(
                "retries",
                scope,
                "attempt",
                dict(
                    status="measured",
                    reason=None,
                    numerator=sum(retry_counts[e["execution_id"]] for e, _ in rows),
                    denominator=None,
                    value=str(sum(retry_counts[e["execution_id"]] for e, _ in rows)),
                ),
                statistic="count",
            )
        )
        durations = sorted(Decimal(str(r["elapsed_ms"])) for _, r in rows if r.get("elapsed_ms") is not None)
        if durations:
            from math import ceil

            values = dict(
                mean=sum(durations) / len(durations),
                p50=durations[ceil(0.5 * len(durations)) - 1],
                p95=durations[ceil(0.95 * len(durations)) - 1],
            )
            for statistic, value in values.items():
                metrics.append(
                    metric(
                        "latency",
                        scope,
                        "milliseconds",
                        dict(status="measured", reason=None, value=decimal_text(value), sample_count=len(durations)),
                        statistic=statistic,
                    )
                )
    paired = defaultdict(dict)
    for key, entry in expected.items():
        if entry.get("kind", "initial") == "initial" and entry["suite"] == "business":
            paired[entry["case_key"]][entry["path"]] = (entry, scored["executions"][key])
    pairs = [p for p in paired.values() if set(p) == {"csv", "pdf"}]
    if pairs:
        reused = [item for pair in pairs for item in pair.values()]
        samples.append(
            dict(
                path="paired",
                stage="initial",
                suite="business",
                cases=len(pairs),
                families=len({e["family_key"] for e, _ in reused}),
                batches=len({e["batch_key"] for e, _ in reused}),
                executions=len(reused),
                **{
                    state: sum(r["state"] == state for _, r in reused)
                    for state in ("completed", "extraction_failed", "processing_failed", "abstained")
                },
            )
        )

        def signature(row):
            details = row.get("private_details", {})
            return (
                details.get("actual_outcome"),
                sorted((i["category"], i["code"], i.get("line") or "") for i in details.get("actual_issues", [])),
            )

        agreement = sum(
            pair["csv"][1]["state"] == pair["pdf"][1]["state"] == "completed"
            and signature(pair["csv"][1])[0] is not None
            and signature(pair["csv"][1]) == signature(pair["pdf"][1])
            for pair in pairs
        )
        metrics.append(
            metric("paired_agreement", ("paired", "initial", "business"), "paired_case", ratio(agreement, len(pairs)))
        )
    config = frozen["config"]
    providers = {p["provider"] for p in config["providers"]} - {"none"}
    models = {p["model"] for p in config["providers"] if p["provider"] != "none"}
    cohort = "compromised" if compromised else config["cohort"]
    limitations = ["small_synthetic_cohort", "known_scenarios_only", "dependent_families", "no_layout_generalization"]
    if cohort == "development":
        limitations.append("development_verification")
    if cohort == "compromised":
        limitations.append("cohort_compromised")
    report = dict(
        schema_version="evaluation-v1",
        organization_id=config["organization_id"],
        run_id=frozen["run_id"],
        dataset_version=config["dataset_version"],
        executed_at=scored["executed_at"],
        frozen_at=frozen["frozen_at"],
        cohort=cohort,
        versions=dict(
            software=frozen["source"]["source_sha256"],
            graph=config["versions"]["graph"],
            policy=config["versions"]["policy"],
            provider=next(iter(providers)) if len(providers) == 1 else "mixed" if providers else "none",
            model=next(iter(models)) if len(models) == 1 else "multiple",
        ),
        limitations=limitations,
        aggregate=dict(
            cases=len({e["case_key"] for e in expected.values()}),
            families=len({e["family_key"] for e in expected.values()}),
            batches=len({e["batch_key"] for e in expected.values()}),
            samples=samples,
            metrics=metrics,
        ),
        batch_slices=[],
    )
    validated = Report.model_validate(report).model_dump(mode="json")
    raw = canonical(validated)
    if len(raw) > MAX_BYTES:
        raise EvaluationError("public_report_too_large")
    return validated


def publish_and_readback(report, profile, client):
    """Existing dedicated publisher authority; runtime/browser credentials never publish."""
    from database.publish_evaluation import publish
    from database.settings import Target
    from sqlalchemy import create_engine
    from src.evaluation_models import Report

    target = Target.load(profile)
    engine = create_engine(target.url("evaluator"), hide_parameters=True)
    try:
        with engine.begin() as conn:
            status = publish(conn, Report.model_validate(report))
    finally:
        engine.dispose()
    value = client.get(f"/api/v1/organizations/{report['organization_id']}/evaluations/{report['run_id']}")
    if value.get("report") != json.loads(canonical(report)):
        raise EvaluationError("publication_readback_mismatch")
    return status
