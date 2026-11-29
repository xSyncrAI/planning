"""Application-owned completeness and clearance; no workflow implementation imports."""

from collections import defaultdict

from src.analysis_policy import DEFINITION
from src.business_sentences import TITLES, render
from src.contracts.business_transport import fingerprint
from src.contracts.business_v2 import validate_business_identity
from src.structured_evidence import records

INVOICE = frozenset(
    (
        "record_structure required_fields currency_supported supplier_identity "
        "po_link invoice_total_arithmetic duplicate_detection"
    ).split()
)
LINE = frozenset(
    (
        "required_fields line_arithmetic po_line_link unit_compatibility "
        "unit_price_vs_po"
    ).split()
)
QUANTITY = frozenset({"receipt_coverage", "po_quantity_ceiling"})


def validate(value, envelope):
    pdf = envelope.transport_version == "durable-business-v4"
    if pdf:
        from src.contracts.business_v4 import validate_business_identity as validate_pdf
        from src.pdf_acceptance import line_path, validate_pdf_checks

        result = validate_pdf(value, envelope)
    elif envelope.transport_version == "durable-csv-case-v1":
        from src.contracts.business_v3 import validate_business_identity as validate_csv
        from src.contracts.csv_result import CsvCaseResult
        from src.matching_acceptance import validate_investigations

        result = validate_investigations(
            validate_csv(value, envelope, result_type=CsvCaseResult), envelope
        )
        if result.parent_fingerprint != envelope.parent_fingerprint:
            raise ValueError("csv_result_parent_mismatch")
    elif envelope.transport_version == "durable-business-v3":
        from src.contracts.business_v3 import (
            validate_business_identity as validate_assisted,
        )
        from src.matching_acceptance import validate_investigations

        result = validate_investigations(validate_assisted(value, envelope), envelope)
    else:
        result = validate_business_identity(value, envelope)
    if (
        envelope.request.rule_definition != DEFINITION
        or fingerprint(DEFINITION)
        != envelope.request.configuration.definition_fingerprint
    ):
        raise ValueError("unsupported_business_policy")
    registry = {m["case_id"]: m for m in envelope.context.registry}
    row_lines = {r["source_row_id"]: r for r in envelope.line_sources}
    case_rows = defaultdict(dict)
    expected = set()
    for case, member in registry.items():
        expected.update(("invoice", typ, case) for typ in INVOICE)
        for line in member["lines"]:
            row = next(
                (
                    r
                    for r in envelope.line_sources
                    if r["line_id"] == line["line_id"] and r["case_id"] == case
                ),
                None,
            )
            if row is None:
                raise ValueError("incomplete_policy_lineage")
            subject = (
                case
                + ":"
                + (
                    line_path(envelope, member, line["line_id"])
                    if pdf
                    else "records." + row["source_row_id"]
                )
            )
            case_rows[case][line["line_id"]] = subject
            expected.update(("line", typ, subject) for typ in LINE)
    checks = {(c.scope, c.check_type, c.subject): c for c in result.checks}
    if len(checks) != len(result.checks) or any(
        c.check_type not in TITLES for c in result.checks
    ):
        raise ValueError("unknown_or_duplicate_business_check")
    # Every frozen PO-line key has one canonical pair, even when no invoice uses it.
    pos = defaultdict(list)
    for ref in envelope.context.reference_records:
        if "ordered_quantity" in ref:
            key = (ref.get("po_number"), ref.get("po_line_number"))
            if not all(v is not None for v in key):
                key = ("invalid", ref["id"])
            pos[key].append(ref["id"])
    for ids in pos.values():
        expected.update(("po_line", typ, min(ids)) for typ in QUANTITY)
    # Own-line quantity blockers are mandatory for unresolved or repeated links.
    for case, lines in case_rows.items():
        for line, subject in lines.items():
            po_link = checks.get(("line", "po_line_link", subject))
            own_required = po_link is None or po_link.result != "pass"
            repeated = any(
                "unsupported_repeated_po_line_mapping" in c.codes
                and any(
                    str(p.case_id) == case and str(p.line_id) == line
                    for p in c.participants
                )
                for c in result.checks
            )
            if own_required or repeated:
                expected.update(("line", typ, subject) for typ in QUANTITY)
            elif not registry[case].get("rejected_at"):
                for typ in QUANTITY:
                    if not any(
                        c.scope == "po_line"
                        and c.check_type == typ
                        and any(
                            str(p.case_id) == case and str(p.line_id) == line
                            for p in c.participants
                        )
                        for c in result.checks
                    ):
                        raise ValueError("missing_shared_quantity_participation")
    if pdf:
        expected.update(validate_pdf_checks(result, envelope))
    # Replay normalization locally so omission of a source finding cannot clear a case.
    for doc in envelope.documents:
        if doc.profile == "pdf":
            continue
        parsed = list(records(doc.content.encode(), doc.profile))
        source_rows = {r["record_number"]: r for r in doc.source_rows}
        for row in parsed:
            if row["type"] != "row":
                continue
            source = source_rows.get(row["record"])
            if source is None:
                raise ValueError("incomplete_policy_source_rows")
            if row["kind"] != "invoice":
                continue
            mapping = row_lines.get(source["id"])
            if mapping is None:
                raise ValueError("incomplete_policy_registry")
            case = mapping["case_id"]
            member = registry[case]
            line = next(
                item
                for item in member["lines"]
                if item["line_id"] == mapping["line_id"]
            )
            gates = set(row["fields"]) - {
                "source_invoice_record_id",
                "supplier_name",
                "remit_to_address",
            }
            for name in gates:
                basis = (
                    line
                    if name
                    in {
                        "line_number",
                        "po_line_number",
                        "item_code",
                        "quantity",
                        "unit",
                        "unit_price",
                        "line_amount",
                    }
                    else member["header"]
                )
                if basis.get("classifications", {}).get(name) not in {
                    "present",
                    "valid",
                }:
                    expected.add(
                        (
                            "field",
                            "input_validation",
                            case + ":records." + source["id"] + "." + name,
                        )
                    )
            for finding in row["findings"]:
                name = finding["field_path"]
                # A verified correction can remove ordinary field validation findings.
                corrected = any(
                    cmd["case_id"] == case
                    and any(
                        op["target"]
                        in {name, "lines[" + mapping["line_id"] + "]." + name}
                        for op in cmd["operations"]
                    )
                    for cmd in envelope.corrections
                )
                if corrected and finding["category"] != "structure":
                    continue
                expected.add(
                    (
                        "field",
                        "input_validation",
                        case + ":records." + source["id"] + "." + name,
                    )
                )
    if not expected <= set(checks):
        raise ValueError("missing_required_business_checks")
    for key, check in checks.items():
        if key not in expected and not (
            (check.scope == "reference" and check.check_type == "input_validation")
            or (
                check.scope == "line"
                and check.check_type == "record_structure"
                and "unsupported_repeated_po_line_mapping" in check.codes
            )
        ):
            raise ValueError("unexpected_business_check_scope")
        if check.scope in {"invoice", "field", "line"}:
            case = check.subject.split(":", 1)[0]
            if case not in registry or {str(p.case_id) for p in check.participants} != {
                case
            }:
                raise ValueError("invalid_business_check_scope")
        if check.execution_state != "completed":
            raise ValueError("incomplete_business_execution")
    findings = {f.check_id: f for f in result.explanations}
    if any(findings[c.id].sentence != render(c) for c in result.checks):
        raise ValueError("ungrounded_business_sentence")
    return result


def outcome(value, envelope):
    result = validate(value, envelope)
    case = envelope.request.case_id
    involved = [
        c for c in result.checks if any(p.case_id == case for p in c.participants)
    ]
    if result.blockers[case] or any(c.result != "pass" for c in involved):
        return "awaiting_review"
    member = envelope.request.case_input
    if envelope.transport_version == "durable-business-v4":
        from src.pdf_acceptance import effective_member, source

        doc = source(envelope, member)
        if doc is not None:
            record = next(
                e for e in result.extractions if e.document_id == doc.document_id
            )
            member = effective_member(envelope, member, record)
    # Check frozen identity evidence independently of eligibility flags.
    refs = envelope.context.reference_records
    supplier = member["header"].get("supplier_id")
    supplier_proof = any(
        r.get("supplier_id") == supplier and "supplier_name" in r for r in refs
    )
    confirmed = envelope.context.links
    supplier_proof = supplier_proof or any(
        link["case_id"] == str(case)
        and link["state"] == "confirmed"
        and link.get("supplier_version_id")
        and link.get("confirmed_by")
        for link in confirmed
    )
    po = member["header"].get("po_number")
    po_proof = any(
        r.get("po_number") == po and r.get("supplier_id") == supplier and "po_date" in r
        for r in refs
    )
    if not supplier_proof or not po_proof:
        return "awaiting_review"
    return "auto_cleared"
