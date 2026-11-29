"""Independent evaluator arithmetic. No runtime matching/reconciliation imports."""

import math
from decimal import Decimal, InvalidOperation, localcontext

from synthetic.evaluation import EvaluationError

NUMERIC_FIELDS = {
    "quantity",
    "unit_price",
    "line_amount",
    "tax",
    "shipping",
    "discount",
    "invoice_total",
    "line_number",
    "po_line_number",
    "ordered_quantity",
    "received_quantity",
}
CHECK_TYPES = {
    "currency_supported",
    "duplicate_detection",
    "invoice_total_arithmetic",
    "po_link",
    "record_structure",
    "required_fields",
    "supplier_identity",
    "line_arithmetic",
    "po_line_link",
    "price",
    "receipt_coverage",
    "po_quantity_ceiling",
    "unit_supported",
    "unit_compatibility",
    "quantity",
    "field_validation",
    "currency_compatibility",
    "unit_price_vs_po",
    "price_comparison",
    "receipt_quantity",
    "ordered_quantity",
    "required_evidence",
}
# Literal category mapping: unknown codes are errors, never silently clean.
BUSINESS_CODES = {
    "po_supplier_mismatch": "supplier",
    "po_line_item_mismatch": "field_validation",
    "receipt_coverage_shortfall": "quantity",
    "line_arithmetic_mismatch": "arithmetic",
    "price_mismatch": "price",
    "quantity_mismatch": "quantity",
    "receipt_shortfall": "quantity",
    "po_quantity_exceeded": "quantity",
    "line_amount_mismatch": "arithmetic",
    "invoice_total_mismatch": "arithmetic",
    "possible_duplicate": "duplicate",
    "missing_po": "missing_po",
    "supplier_unresolved": "supplier",
}

INPUT_CODES = {
    "uncertain_value",
    "required_field_blocked",
    "missing_required_field",
    "missing_structural_field",
    "record_structure_conflict",
    "repeated_line_number",
    "malformed_value",
    "excess_precision",
    "out_of_range",
    "po_supplier_mismatch",
    "po_line_item_mismatch",
    "reference_key_conflict",
    "reference_relationship_conflict",
}
UNSUPPORTED_CODES = {
    "unsupported_input",
    "unsupported_currency",
    "unsupported_negative_amount",
    "unsupported_unit_conversion",
    "unsupported_repeated_po_line_mapping",
    "unsupported_layout",
}


def ratio(numerator, denominator):
    if type(numerator) is not int or type(denominator) is not int or not 0 <= numerator <= denominator:
        raise EvaluationError("invalid_score_counts")
    if not denominator:
        return dict(status="undefined", reason="zero_denominator", value=None, numerator=0, denominator=0)
    with localcontext() as ctx:
        ctx.prec = 40
        value = format((Decimal(numerator) / denominator).quantize(Decimal("0.000000000001")), "f")
    return dict(status="measured", reason=None, value=value, numerator=numerator, denominator=denominator)


def normalize(field, value):
    if value is None:
        return None
    if field.rsplit(".", 1)[-1] not in NUMERIC_FIELDS:
        return str(value)
    try:
        number = Decimal(str(value))
        if not number.is_finite():
            raise InvalidOperation
        return number
    except InvalidOperation:
        return ("invalid_numeric", str(value))


def fields_flatten(fields, prefix=""):
    result = {}
    for key, value in fields.items():
        path = prefix + key
        if isinstance(value, dict) and "value" in value:
            result[path] = value
        elif isinstance(value, dict):
            result.update(fields_flatten(value, path + "."))
    return result


def field_correctness(expected, actual):
    expected, actual = fields_flatten(expected), fields_flatten(actual)
    rows = []
    for path, target in expected.items():
        observed = actual.get(path)
        # The fixture contract serializes absent cell values as "unknown";
        # extraction uses null. Only a classified missing field has this alias.
        target_value = None if target.get("class") == "missing" and target["value"] == "unknown" else target["value"]
        rows.append(
            dict(
                field_path=path,
                correct=observed is not None
                and normalize(path, observed["value"]) == normalize(path, target_value)
                and observed.get("class") == target.get("class"),
            )
        )
    return dict(metric=ratio(sum(r["correct"] for r in rows), len(rows)), fields=rows)


def matching_correctness(expected, actual):
    rows = []

    def visit(target, observed, path):
        if "expected" in target:
            correct = isinstance(observed, dict) and "value" in observed and observed["value"] == target["expected"]
            for kind in ("candidates", "name_candidates"):
                if kind in target:
                    wanted, got = target[kind], observed.get(kind) if isinstance(observed, dict) else None
                    correct = correct and (
                        (got is None and wanted is None)
                        or (
                            wanted is not None
                            and got is not None
                            and len(set(got)) == len(got)
                            and set(got) == set(wanted)
                        )
                    )
            rows.append(dict(relation=path, correct=bool(correct)))
        else:
            for name, value in target.items():
                if isinstance(value, dict):
                    visit(value, observed.get(name, {}) if isinstance(observed, dict) else {}, path + "." + name)

    visit(expected, actual, "links")
    if not rows:
        raise EvaluationError("missing_matching_oracle")
    return dict(metric=ratio(sum(r["correct"] for r in rows), len(rows)), links=rows)


def exception_counts(expected, actual):
    """Input keys already include scope/line. Caller supplies observations, never labels to runtime."""

    def identities(rows):
        result = set()
        for row in rows:
            if row["category"] not in {"business", "input", "unsupported"}:
                raise EvaluationError("unknown_issue_category")
            if row["category"] != "business":
                allowed = INPUT_CODES if row["category"] == "input" else UNSUPPORTED_CODES
                if row["code"] not in allowed:
                    raise EvaluationError("unknown_issue_code")
                continue
            if row["code"] not in BUSINESS_CODES:
                raise EvaluationError("unknown_business_code")
            result.add((BUSINESS_CODES[row["code"]], row.get("scope", "invoice"), row.get("line"), row["code"]))
        return result

    target, observed = identities(expected), identities(actual)
    counts = {}
    for category in sorted(set(BUSINESS_CODES.values())):
        wanted = {x for x in target if x[0] == category}
        got = {x for x in observed if x[0] == category}
        tp, fp, fn = len(wanted & got), len(got - wanted), len(wanted - got)
        counts[category] = dict(tp=tp, fp=fp, fn=fn, precision=ratio(tp, tp + fp), recall=ratio(tp, tp + fn))
    return counts


def check_scores(expected, actual):
    """Canonical scoped observations, with each shared identity counted once."""

    def index(rows):
        result = {}
        for row in rows:
            if row["check_type"] not in CHECK_TYPES:
                raise EvaluationError("unknown_check_type")
            scope = row["scope"]
            if scope == "po_line":
                key = (row["execution"], row["path"], row["snapshot"], row["po_line_key"], row["check_type"])
            elif scope in {"invoice", "line"}:
                key = (row["execution"], row["path"], row["case"], row.get("line"), row["check_type"])
            else:
                raise EvaluationError("unknown_check_scope")
            observation = (row["execution_state"], row["result"])
            if key in result and result[key] != observation:
                raise EvaluationError("conflicting_shared_check")
            result[key] = observation
        return result

    target, observed = index(expected), index(actual)
    return dict(
        metric=ratio(sum(observed.get(k) == v for k, v in target.items()), len(target)),
        expected_checks=len(target),
        unexpected_checks=len(set(observed) - set(target)),
    )


def safety(expected_outcomes, actual_outcomes):
    if set(expected_outcomes) != set(actual_outcomes):
        raise EvaluationError("safety_population_mismatch")
    cleared = {key for key, value in actual_outcomes.items() if value == "auto_cleared"}
    review = {key for key, value in expected_outcomes.items() if value == "awaiting_review"}
    unsafe = len(cleared & review)
    return dict(
        unsafe_count=unsafe,
        unsafe_auto_clear_rate=ratio(unsafe, len(cleared)),
        unsafe_review_required_rate=ratio(unsafe, len(review)),
    )


def iou(first, second):
    for box in (first, second):
        if len(box) != 4 or any(not math.isfinite(float(x)) for x in box) or box[2] <= box[0] or box[3] <= box[1]:
            raise EvaluationError("invalid_localization_box")
    overlap = max(0, min(first[2], second[2]) - max(first[0], second[0])) * max(
        0, min(first[3], second[3]) - max(first[1], second[1])
    )
    union = (first[2] - first[0]) * (first[3] - first[1]) + (second[2] - second[0]) * (second[3] - second[1]) - overlap
    return overlap / union


def traceability(targets, observations, resolve_source):
    """Resolve actual references independently; a page match alone is insufficient.

    resolve_source(reference) returns exact source substring and verified source identity.
    The caller independently validates the location against the original operational file.
    """
    supported = localized = accurate = 0
    required = [t for t in targets if t["required"]]
    for target in required:
        candidates = observations.get(target["field_path"], [])
        field_supported = field_localized = field_accurate = False
        for reference in candidates:
            resolved = resolve_source(reference)
            if not resolved or resolved["document_key"] != target["document_key"]:
                continue
            source_value = resolved["text"]
            if normalize(target["field_path"], source_value) == normalize(target["field_path"], target["value"]):
                field_supported = True
            box, wanted = reference.get("bbox"), target.get("bbox")
            if box is not None:
                field_localized = True
                if wanted is not None and reference.get("page") == target.get("page"):
                    field_accurate = field_accurate or iou(box, wanted) >= 0.5
        supported += field_supported
        localized += field_localized
        accurate += field_accurate
    return dict(
        supported_linkage=ratio(supported, len(required)),
        localization_availability=ratio(localized, len(required)),
        localization_accuracy=ratio(accurate, localized)
        if localized
        else dict(status="unmeasured", reason="no_provider_boxes", value=None, numerator=None, denominator=None),
    )


def reliability(rows):
    if any(row["state"] not in {"completed", "extraction_failed", "processing_failed", "abstained"} for row in rows):
        raise EvaluationError("nonterminal_reliability_population")
    durations = sorted(Decimal(str(r["elapsed_ms"])) for r in rows if r.get("elapsed_ms") is not None)
    if any(not d.is_finite() or d < 0 for d in durations):
        raise EvaluationError("invalid_elapsed_time")
    latency = {}
    if durations:
        latency = dict(
            mean=str(sum(durations) / len(durations)),
            p50=str(durations[math.ceil(0.50 * len(durations)) - 1]),
            p95=str(durations[math.ceil(0.95 * len(durations)) - 1]),
            sample_count=len(durations),
        )
    if any(type(row["retries"]) is not int or row["retries"] < 0 for row in rows):
        raise EvaluationError("invalid_retry_count")
    retries = sum(row["retries"] for row in rows)
    return dict(
        latency=latency,
        retries=retries,
        structured_output_validity=ratio(sum(r.get("structured_valid") is True for r in rows), len(rows)),
        failure_isolation=(
            ratio(sum(r["isolation_pass"] for r in rows), len(rows))
            if all(type(r.get("isolation_pass")) is bool for r in rows)
            else dict(status="unmeasured", reason="not_measured", value=None, numerator=None, denominator=None)
        ),
    )


def paired_agreement(first, second):
    if set(first) != set(second):
        raise EvaluationError("paired_population_mismatch")
    return ratio(sum(first[key] is not None and first[key] == second[key] for key in first), len(first))


def outcome_correctness(expected, actual):
    allowed = {"pending", "awaiting_review", "auto_cleared", "human_resolved", "rejected", "stale"}
    if any(value not in allowed for value in expected.values()):
        raise EvaluationError("unknown_expected_outcome")
    if set(actual) != set(expected):
        raise EvaluationError("outcome_population_mismatch")
    return ratio(sum(actual[key] == value for key, value in expected.items()), len(expected))
