"""Canonical facts and deterministic English; no model prose or business arithmetic."""

from src.contracts.explanation import MAX_FINDINGS, Finding, Notice, Selection

TITLES = {
    "record_structure": "Invoice structure",
    "input_validation": "Input validation",
    "required_fields": "Required fields",
    "currency_supported": "Currency support",
    "supplier_identity": "Supplier identity",
    "po_link": "Purchase order link",
    "invoice_total_arithmetic": "Invoice total arithmetic",
    "line_arithmetic": "Invoice line arithmetic",
    "po_line_link": "Purchase order line link",
    "unit_compatibility": "Unit compatibility",
    "unit_price_vs_po": "Invoice price versus purchase order price",
    "receipt_coverage": "Receipt quantity coverage",
    "po_quantity_ceiling": "Purchase order quantity ceiling",
    "duplicate_detection": "Duplicate candidate check",
}
SEVERITY = {"fail": 0, "unable_to_evaluate": 1, "pass": 2}


def sentence(check):
    if check.check_type not in TITLES or check.rule_version != "fixture-v0.1-zero-v1":
        raise ValueError("unsupported_explanation_check")
    status = {
        "pass": "passed",
        "fail": "failed",
        "unable_to_evaluate": "could not be evaluated",
    }[check.result]
    text = f"{TITLES[check.check_type]} {status} for {check.subject}."
    if check.issue_category == "unsupported":
        text += " This condition is unsupported by the current rules."
    if check.check_type == "duplicate_detection" and check.result == "fail":
        text += (
            " Possible duplicate candidates; no rejection or disposition is implied."
        )
    if check.scope == "po_line":
        parts = ", ".join(
            f"{p.case_id}/{p.line or 'invoice'} ({p.role})" for p in check.participants
        )
        text += f" One shared finding; participants: {parts or 'none'}."
    values = "; ".join(
        f"{key.replace('_', ' ')}: {value if value is not None else 'unknown'}"
        for key, value in sorted(check.compared.items())
    )
    if values:
        text += " Compared values: " + values + "."
    if check.codes:
        text += " Findings: " + ", ".join(check.codes) + "."
    text += " Basis: " + check.applicability + "."
    return text


def catalogue(result, budget):
    findings, notices = [], []

    def add(origin, case, code):
        budget.remaining("build_claims")
        notices.append(
            Notice(
                origin=origin,
                case_id=case,
                code=code,
                sentence=f"Review information: {code} [{origin}].",
            )
        )
        if len(notices) + len(findings) > MAX_FINDINGS:
            raise ValueError("explanation_finding_limit")

    for c in result.checks:
        budget.remaining("build_claims")
        findings.append(Finding(check=c, sentence=sentence(c)))
    if len(findings) > MAX_FINDINGS:
        raise ValueError("explanation_finding_limit")
    for i, code in enumerate(result.blockers):
        add(f"batch.blockers.{i}", None, code)
    for entry in result.registry:
        case = entry.identity.case_id
        for i, code in enumerate(entry.extraction.blockers):
            add(f"{case}.extraction.blockers.{i}", case, code)
        for i, code in enumerate(entry.extraction.limitations):
            add(f"{case}.extraction.limitations.{i}", case, code)
        for field in entry.extraction.fields:
            for i, issue in enumerate(field.findings):
                add(f"{case}.{field.field_path}.findings.{i}", case, issue.code)
        for i, link in enumerate(entry.matching.links):
            if not link.confirmed:
                add(
                    f"{case}.matching.links.{i}",
                    case,
                    f"unresolved_{link.relation}:" + ",".join(link.issues),
                )
    return tuple(findings), tuple(notices)


def mandatory(findings):
    return {f.check.id for f in findings if f.check.result != "pass"}


def ordered(ids, findings):
    by_id = {f.check.id: f for f in findings}
    # Stable sort keeps the selected order within a severity bucket.
    return tuple(sorted(ids, key=lambda key: SEVERITY[by_id[key].check.result]))


def defaults(findings):
    required = mandatory(findings)
    cases = {
        p.case_id
        for f in findings
        if f.check.id in required
        for p in f.check.participants
    }
    ids = [
        f.check.id
        for f in findings
        if f.check.id in required
        or not required
        or any(p.case_id in cases for p in f.check.participants)
    ]
    return ordered(ids, findings)


def validate_selection(response, findings):
    selection = Selection.model_validate(response)
    ids = selection.finding_ids
    allowed = {f.check.id for f in findings}
    if (
        len(ids) != len(set(ids))
        or not set(ids) <= allowed
        or not mandatory(findings) <= set(ids)
    ):
        raise ValueError("unsupported_explanation_selection")
    # A clean registry must still contain useful passing information.
    if findings and not ids:
        raise ValueError("empty_explanation_selection")
    return ordered(ids, findings)


def render(ids, findings, notices):
    by_id = {f.check.id: f for f in findings}
    failures = tuple(
        by_id[key].sentence for key in ids if by_id[key].check.result == "fail"
    )
    uncertain = tuple(
        by_id[key].sentence
        for key in ids
        if by_id[key].check.result == "unable_to_evaluate"
    )
    passes = tuple(
        by_id[key].sentence for key in ids if by_id[key].check.result == "pass"
    )
    return (*failures, *uncertain, *(n.sentence for n in notices), *passes)


def case_index(result):
    return {
        entry.identity.case_id: tuple(
            c.id
            for c in result.checks
            if any(p.case_id == entry.identity.case_id for p in c.participants)
        )
        for entry in result.registry
    }
