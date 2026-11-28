"""Snapshot-scoped aggregate reads. No evaluator connection or label access."""

# SQL clauses stay intact for review.
# ruff: noqa: E501

from uuid import UUID

from sqlalchemy import text

from src.authorization import AccessDenied
from src.case_inspection import BASE, OUTCOME, TYPES, identifier, type_predicate
from src.intake import batch
from src.summary_models import Evaluation, Freshness, Metric, Outcomes, Processing

BATCH_STATES = ("staging", "ready", "analyzing", "failed")
REVIEW = ("awaiting_review", "awaiting_information")
MAX_CURRENCIES = 100
STATEMENT_TIMEOUT_MS = 10000
METRICS = {
    "unsafe_auto_clear_rate": "case_ratio_among_auto_clears",
    "unsafe_review_required_rate": "case_ratio_among_ground_truth_review_required",
    "exception_precision": "issue_classification_ratio",
    "exception_recall": "issue_classification_ratio",
    "extraction_value_correctness": "field_ratio",
    "evidence_traceability": "field_claim_support_ratio",
    "structured_output_validity": "execution_ratio",
    "latency": "milliseconds_per_execution",
    "retries": "attempt_count",
    "failure_isolation": "execution_ratio",
}


def selection(request):
    query = request.query_params
    path = request.path_params.get("batch_id")
    if len(query.multi_items()) != len(query) or set(query) - (
        set() if path is not None else {"batch_id"}
    ):
        raise AccessDenied(422, "invalid_summary_query")
    if path is not None:
        return identifier(path)
    if "batch_id" in query:
        try:
            return UUID(query["batch_id"])
        except ValueError:
            raise AccessDenied(422, "invalid_summary_query") from None
    return None


def scope(request, c, p):
    selected = selection(request)
    # Bound individual statements within the existing request transaction.
    c.execute(
        text("SELECT set_config('statement_timeout',:timeout,true)"),
        dict(timeout=str(STATEMENT_TIMEOUT_MS)),
    )
    if selected is not None:
        batch(c, p, selected, lock=False)
    observed = c.scalar(text("SELECT transaction_timestamp()"))
    return dict(
        organization_id=p.organization_id, batch_id=selected, observed_at=observed
    )


def projection(params):
    """One row per case; queue predicates remain the sole issue classifier."""
    types = ",".join(
        f"({type_predicate(kind, params, 'kind_' + kind + '_')}) AS issue_{kind}"
        for kind in TYPES
    )
    return (
        "WITH projected AS MATERIALIZED (SELECT c.id,c.processing,"
        + OUTCOME
        + " AS outcome, CASE WHEN c.accepted_result_id IS NULL THEN 'never_analyzed' "
        "WHEN app.business_current(c.organization_id,c.id) THEN 'current' "
        "ELSE 'stale' END AS freshness,r.invoice_total,r.currency,"
        "(c.accepted_result_id IS NOT NULL AND (a.id IS NULL OR "
        "a.disposition<>'accepted' OR c.last_accepted_outcome IS NULL)) AS invalid,"
        + types
        + " "
        + BASE
        + " WHERE c.organization_id=:org AND "
        "(CAST(:batch AS uuid) IS NULL OR c.batch_id=CAST(:batch AS uuid))) "
    )


def summary(request, c, p):
    context = scope(request, c, p)
    params = dict(org=p.organization_id, batch=context["batch_id"])
    cte = projection(params)
    groups = {
        "processing": Processing,
        "freshness": Freshness,
        "outcome": Outcomes,
    }
    expressions = ["count(*) AS total", "count(*) FILTER (WHERE invalid) AS invalid"]
    for group, model in groups.items():
        expressions += [
            f"count(*) FILTER (WHERE {group}='{key}') AS {group}_{key}"
            for key in model.model_fields
            if key != "denominator"
        ]
    review = "outcome IN ('awaiting_review','awaiting_information')"
    expressions += [f"count(*) FILTER (WHERE {review}) AS review"]
    expressions += [
        f"count(*) FILTER (WHERE {review} AND issue_{kind}) AS attention_{kind}"
        for kind in TYPES
    ]
    expressions += [
        f"count(*) FILTER (WHERE {review} AND {test}) AS {key}"
        for key, test in (
            (
                "included",
                "invoice_total IS NOT NULL AND nullif(btrim(currency),'') IS NOT NULL",
            ),
            ("missing_amount", "invoice_total IS NULL"),
            ("missing_currency", "nullif(btrim(currency),'') IS NULL"),
        )
    ]
    row = (
        c.execute(
            text(cte + "SELECT " + ",".join(expressions) + " FROM projected"), params
        )
        .mappings()
        .one()
    )
    if row["invalid"]:
        raise AccessDenied(503, "dependency_unavailable")
    currencies = (
        c.execute(
            text(
                cte
                + "SELECT currency,sum(invoice_total)::text AS amount,count(*) AS included_case_count "
                "FROM projected WHERE "
                + review
                + " AND invoice_total IS NOT NULL AND nullif(btrim(currency),'') IS NOT NULL "
                "GROUP BY currency ORDER BY currency LIMIT :currency_limit"
            ),
            dict(params, currency_limit=MAX_CURRENCIES + 1),
        )
        .mappings()
        .all()
    )
    if len(currencies) > MAX_CURRENCIES:
        raise AccessDenied(503, "dependency_unavailable")
    batch_rows = (
        c.execute(
            text(
                "SELECT state,count(*) AS n FROM app.batches WHERE organization_id=:org "
                "AND (CAST(:batch AS uuid) IS NULL OR id=CAST(:batch AS uuid)) GROUP BY state"
            ),
            params,
        )
        .mappings()
        .all()
    )
    batch_counts = dict.fromkeys(BATCH_STATES, "0")
    for b in batch_rows:
        if b["state"] not in batch_counts:
            raise AccessDenied(503, "dependency_unavailable")
        batch_counts[b["state"]] = str(b["n"])
    total = str(row["total"])
    cases = {"total": total}
    for group, model in groups.items():
        counts = {
            key: str(row[group + "_" + key])
            for key in model.model_fields
            if key != "denominator"
        }
        if sum(map(int, counts.values())) != row["total"]:
            raise AccessDenied(503, "dependency_unavailable")
        cases["outcomes" if group == "outcome" else group] = dict(
            denominator=total, **counts
        )
    batch_total = str(sum(int(x) for x in batch_counts.values()))
    return dict(
        scope=context,
        batches=dict(total=batch_total, denominator=batch_total, by_state=batch_counts),
        cases=cases,
        review_required=dict(count=str(row["review"]), denominator=total),
        attention=dict(
            items=[
                dict(
                    type=kind,
                    count=str(row["attention_" + kind]),
                    denominator=str(row["review"]),
                    filters=[
                        dict(status=status, type=kind, batch_id=context["batch_id"])
                        for status in REVIEW
                    ],
                )
                for kind in TYPES
            ]
        ),
        amount_under_review=dict(
            eligible_case_count=str(row["review"]),
            included_case_count=str(row["included"]),
            excluded_case_count=str(row["review"] - row["included"]),
            missing_amount_count=str(row["missing_amount"]),
            missing_currency_count=str(row["missing_currency"]),
            currencies=[
                dict(x, included_case_count=str(x["included_case_count"]))
                for x in currencies
            ],
        ),
    )


def evaluation(request, c, p):
    from src.evaluation import batch_report

    selected_scope = scope(request, c, p)
    published = batch_report(c, p, selected_scope["batch_id"])
    if published is not None:
        return published.model_dump(mode="json")
    return Evaluation(
        scope=selected_scope,
        metrics=[Metric(id=key, unit=unit) for key, unit in METRICS.items()],
    ).model_dump(mode="json")
