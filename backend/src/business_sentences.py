"""Independent application renderer for the versioned canonical wire facts."""

from types import SimpleNamespace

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


def render(check):
    data = check.model_dump(mode="json")
    data["rule_version"] = "fixture-v0.1-zero-v1"
    data["participants"] = [
        SimpleNamespace(case_id=p["case_id"], line=p["line_id"], role=p["role"])
        for p in data["participants"]
    ]
    return sentence(SimpleNamespace(**data))
