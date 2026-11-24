"""Application-owned PDF field/decimal/correction validation; no workflow imports."""

import copy
import re
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal, localcontext
from uuid import UUID

from src.structured_evidence import INTEGER, NUMERIC, field_value

HEADER = frozenset(
    (
        "invoice_number supplier_id supplier_name remit_to_address po_number "
        "invoice_date currency tax shipping discount invoice_total"
    ).split()
)
LINE = frozenset(
    "line_number po_line_number item_code quantity unit unit_price line_amount".split()
)
GATE = (HEADER | LINE) - {"supplier_name", "remit_to_address"}


def source(envelope, member):
    return next(
        (
            d
            for d in envelope.documents
            if d.profile == "pdf"
            and d.source_records[0]["id"] == member["source_record_id"]
        ),
        None,
    )


def line_path(envelope, member, line_id):
    binding = next(
        b
        for b in envelope.line_sources
        if b["case_id"] == member["case_id"] and b["line_id"] == line_id
    )
    doc = source(envelope, member)
    if doc is None:
        return "records." + binding["source_row_id"]
    row = next(r for r in doc.source_rows if r["id"] == binding["source_row_id"])
    return "lines." + str(row["technical_ordinal"])


def interpreted(name, raw, *, formatted=False, uncertain=False):
    text = raw or ""
    if (
        formatted
        and name in NUMERIC
        and re.fullmatch(
            r"\$?-?(?:0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+)(?:\.[0-9]+)?", text
        )
    ):
        text = text.replace("$", "").replace(",", "")
    value, status, codes = field_value(name, text)
    if uncertain:
        value, status = None, "uncertain"
        codes = [*codes, "uncertain_value"]
    if name == "line_number" and status == "missing":
        codes = [*codes, "missing_structural_field"]
    if name in GATE and status != "present":
        codes = [*codes, "required_field_blocked"]
    return dict(value=value, status=status, codes=codes)


def effective_fields(envelope, member, record):
    doc = source(envelope, member)
    original = {f.field_path: f for f in record.fields}
    operations = {}
    for cmd in envelope.corrections:
        if cmd["case_id"] != member["case_id"]:
            continue
        if cmd["organization_id"] != str(envelope.request.organization_id):
            raise ValueError("foreign_pdf_correction")
        for op in cmd["operations"]:
            target = op["target"]
            if target == "links":
                continue
            match = re.fullmatch(r"lines\[([^]]+)\]\.([a-z_]+)", target)
            if match:
                line_id, name = match.groups()
                if name not in LINE or line_id not in {
                    line["line_id"] for line in member["lines"]
                }:
                    raise ValueError("foreign_pdf_correction_line")
                path = line_path(envelope, member, line_id) + "." + name
            elif target in HEADER:
                path = "header." + target
            else:
                raise ValueError("invalid_pdf_correction_target")
            operations[path] = op
    result = {}
    for path in doc.preparation.field_paths:
        name = path.rsplit(".", 1)[-1]
        field = original.get(path)
        raw = field.raw if field else None
        prior = interpreted(
            name, raw, formatted=True, uncertain=field.uncertain if field else False
        )
        operation = operations.get(path)
        current = (
            interpreted(name, operation["replacement_raw"])
            if operation
            else copy.deepcopy(prior)
        )
        result[path] = dict(
            **current,
            original_raw=raw,
            original_value=prior["value"],
            original_status=prior["status"],
            correction_id=operation["id"] if operation else None,
            method="correction" if operation else "openai",
        )
        frozen = (
            member["header"]
            if path.startswith("header.")
            else next(
                line
                for line in member["lines"]
                if line_path(envelope, member, line["line_id"])
                == path.rsplit(".", 1)[0]
            )
        )
        if operation:
            expected = frozen.get(name)
            actual = current["value"]
            if expected is None or actual is None:
                equal = expected is actual
            elif name in NUMERIC or name in INTEGER:
                equal = Decimal(str(expected)) == Decimal(str(actual))
            else:
                equal = expected == actual
            if not equal:
                raise ValueError("pdf_correction_snapshot_mismatch")
        elif frozen.get(name) is not None:
            raise ValueError("pdf_original_snapshot_not_pending")
    counts = Counter(
        f["value"]
        for p, f in result.items()
        if p.endswith(".line_number") and f["value"] is not None
    )
    for path, field in result.items():
        if path.endswith(".line_number") and counts[field["value"]] > 1:
            field["status"] = "structure_conflict"
            field["codes"].append("repeated_line_number")
    return result


def wire(value):
    if value is None:
        return None
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def validate_pdf_checks(result, envelope):
    checks = {(c.scope, c.check_type, c.subject): c for c in result.checks}
    records = {e.document_id: e for e in result.extractions}
    expected = set()
    for check in result.checks:
        if check.result != "pass":
            required = check.check_type + ":" + check.subject
            for participant in check.participants:
                if required not in result.blockers[participant.case_id]:
                    raise ValueError("omitted_pdf_derived_blocker")
    for member in envelope.context.registry:
        doc = source(envelope, member)
        if doc is None:
            continue
        record = records[doc.document_id]
        fields = effective_fields(envelope, member, record)
        case = member["case_id"]
        blockers = set(result.blockers[UUID(case)])
        for path, field in fields.items():
            if field["codes"]:
                key = ("field", "input_validation", case + ":" + path)
                expected.add(key)
                check = checks.get(key)
                if (
                    check is None
                    or check.result != "fail"
                    or not set(field["codes"]) <= set(check.codes)
                ):
                    raise ValueError("omitted_pdf_field_validation")
                if not {path + ":" + code for code in field["codes"]} <= blockers:
                    raise ValueError("omitted_pdf_blocker")
        if record.failure_code and record.failure_code not in blockers:
            raise ValueError("omitted_pdf_extraction_failure")

        def known(path, values=fields):
            field = values.get(path)
            return field["value"] if field and field["status"] == "present" else None

        def check_fact(scope, typ, subject, outcome, compared=None):
            check = checks.get((scope, typ, subject))
            if (
                check is None
                or check.result != outcome
                or (compared is not None and check.compared != compared)
            ):
                raise ValueError("pdf_deterministic_fact_mismatch")

        structural = any(
            set(f["codes"]) & {"missing_structural_field", "repeated_line_number"}
            for f in fields.values()
        )
        check_fact(
            "invoice",
            "record_structure",
            case,
            "fail"
            if structural
            else "unable_to_evaluate"
            if record.state != "completed" or not member["lines"]
            else "pass",
        )
        required = [
            "invoice_number",
            "invoice_date",
            "currency",
            "tax",
            "shipping",
            "discount",
            "invoice_total",
        ]
        check_fact(
            "invoice",
            "required_fields",
            case,
            "unable_to_evaluate"
            if any(fields["header." + n]["value"] is None for n in required)
            else "pass",
        )
        currency = fields["header.currency"]["value"]
        check_fact(
            "invoice",
            "currency_supported",
            case,
            "fail"
            if currency not in {None, "USD"}
            else "pass"
            if known("header.currency") == "USD"
            else "unable_to_evaluate",
        )
        amounts = [
            known(line_path(envelope, member, line["line_id"]) + ".line_amount")
            for line in member["lines"]
        ]
        totals = [
            known("header." + n)
            for n in ["tax", "shipping", "discount", "invoice_total"]
        ]
        good = (
            bool(amounts)
            and all(v is not None for v in amounts + totals)
            and not any("repeated_line_number" in f["codes"] for f in fields.values())
        )
        stated = Decimal(totals[3]) if good else None
        calculated = (
            sum((Decimal(v) for v in amounts), Decimal(0))
            + Decimal(totals[0])
            + Decimal(totals[1])
            - Decimal(totals[2])
            if good
            else None
        )
        check_fact(
            "invoice",
            "invoice_total_arithmetic",
            case,
            "unable_to_evaluate"
            if not good
            else "pass"
            if stated == calculated
            else "fail",
            dict(expected_total=wire(calculated), stated_total=wire(stated)),
        )
        for line in member["lines"]:
            path = line_path(envelope, member, line["line_id"])
            subject = case + ":" + path
            structure = bool(
                set(fields[path + ".line_number"]["codes"])
                & {"missing_structural_field", "repeated_line_number"}
            )
            missing = any(
                fields[path + "." + n]["value"] is None
                for n in [
                    "line_number",
                    "item_code",
                    "quantity",
                    "unit",
                    "unit_price",
                    "line_amount",
                ]
            )
            check_fact(
                "line",
                "required_fields",
                subject,
                "unable_to_evaluate" if missing or structure else "pass",
            )
            numbers = [
                known(path + "." + n) for n in ["quantity", "unit_price", "line_amount"]
            ]
            good = all(v is not None for v in numbers) and not structure
            if good:
                with localcontext() as context:
                    context.prec = 80
                    calculated = (Decimal(numbers[0]) * Decimal(numbers[1])).quantize(
                        Decimal(".01"), rounding=ROUND_HALF_UP
                    )
                stated = Decimal(numbers[2])
            else:
                calculated = stated = None
            check_fact(
                "line",
                "line_arithmetic",
                subject,
                "unable_to_evaluate"
                if not good
                else "pass"
                if calculated == stated
                else "fail",
                dict(
                    expected_line_amount=wire(calculated),
                    stated_line_amount=wire(stated),
                ),
            )
    return expected


def effective_member(envelope, member, record):
    value = copy.deepcopy(member)
    fields = effective_fields(envelope, member, record)
    for name in HEADER:
        field = fields["header." + name]
        value["header"][name] = field["value"]
        value["header"].setdefault("classifications", {})[name] = field["status"]
    for line in value["lines"]:
        prefix = line_path(envelope, member, line["line_id"])
        for name in LINE:
            field = fields[prefix + "." + name]
            line[name] = field["value"]
            line.setdefault("classifications", {})[name] = field["status"]
    return value
