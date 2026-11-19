"""Pure fixture-policy rules. No labels, providers, database or application state."""

import hashlib
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal, Inexact, localcontext
from uuid import NAMESPACE_URL, uuid5

from src.contracts.reconciliation import (
    Check,
    Participant,
    Provenance,
    ReconciliationResult,
    RegistryObservation,
)
from src.workflows.matching_links import invoice_fields, value


def wire(number):
    if number is None:
        return None
    s = format(number, "f")
    return s.rstrip("0").rstrip(".") if "." in s else s


def quantity_result(limit, confirmed, potential, unbounded):
    if limit is None:
        return "unable_to_evaluate"
    if confirmed > limit:
        return "fail"
    if unbounded:
        return "unable_to_evaluate"
    return "pass" if confirmed + potential <= limit else "unable_to_evaluate"


class Engine:
    def __init__(self, request, budget):
        self.request, self.budget = request, budget
        self.checks, self.nodes = [], {}
        self.context = self.node("context", value=request.model_dump_json())
        self.entries = []
        for entry in sorted(
            request.entries, key=lambda e: e.matching_result.identity.case_id
        ):
            m = entry.matching_result
            fields = entry.matching_request.extraction_result.fields
            header, lines = invoice_fields(fields)
            self.entries.append(
                dict(
                    entry=entry,
                    case=m.identity.case_id,
                    header=header,
                    lines=lines,
                    links={
                        (link_item.relation, link_item.source): link_item
                        for link_item in m.links
                    },
                    candidates={c.source: c for c in m.candidates},
                    refs=m.references,
                )
            )
        self.refs = {r.record_ids[0]: r for r in self.entries[0]["refs"]}

    def node(self, kind, *, citation=None, authority_id=None, parents=(), value=None):
        # Context hashes bind supplied assertions without copying the batch into output.
        if kind == "context":
            value = hashlib.sha256(value.encode()).hexdigest()
        raw = repr((kind, citation, authority_id, parents, value))
        key = hashlib.sha256(raw.encode()).hexdigest()
        self.nodes[key] = Provenance(
            id=key,
            kind=kind,
            citation=citation,
            authority_id=authority_id,
            parents=tuple(parents),
            value=value,
        )
        return key

    def evidence(self, fields=(), refs=(), links=()):
        nodes = {self.context}
        for f in fields:
            sources = tuple(
                self.node("source", citation=c) for c in f.original.references
            )
            nodes.update(sources)
            if f.correction:
                nodes.add(
                    self.node(
                        "correction",
                        authority_id=f.correction.correction_id,
                        parents=(self.context, *sources),
                        value=str(f.value),
                    )
                )
        for ref in refs:
            nodes.update(self.node("source", citation=c) for c in ref.references)
        for link in links:
            nodes.update(self.node("source", citation=c) for c in link.references)
            if link.confirmation_id:
                nodes.add(
                    self.node(
                        "confirmation",
                        authority_id=link.confirmation_id,
                        parents=(self.context,),
                    )
                )
        return tuple(sorted(nodes))

    def check(
        self,
        typ,
        scope,
        subject,
        participants,
        result,
        *,
        fields=(),
        refs=(),
        links=(),
        compared=None,
        codes=(),
        category=None,
        applicability="fixture-v0.1 prerequisites",
    ):
        self.budget.remaining("rules")
        compared = compared or {}
        basis = self.evidence(fields, refs, links)
        derived = tuple(
            self.node("derived", parents=basis, value=k + "=" + str(v))
            for k, v in sorted(compared.items())
            if v is not None
        )
        identifier = str(
            uuid5(
                NAMESPACE_URL,
                "|".join(
                    (
                        self.request.snapshot_id,
                        self.request.batch_context_version,
                        scope,
                        subject,
                        typ,
                    )
                ),
            )
        )
        self.checks.append(
            Check(
                id=identifier,
                check_type=typ,
                scope=scope,
                subject=subject,
                participants=tuple(participants),
                result=result,
                issue_category=(
                    "input" if category in {"structure", "uncertainty"} else category
                )
                or ("business" if result == "fail" else None),
                failure_code=next(iter(sorted(set(codes))), None),
                codes=tuple(sorted(set(codes))),
                compared=compared,
                applicability=applicability,
                references=(*basis, *derived),
            )
        )

    @staticmethod
    def known(row, name):
        f = row.get(name)
        return f.value if f and f.status == "present" else None

    def invoice_checks(self):
        for e in self.entries:
            case, h, lines = e["case"], e["header"], e["lines"]
            fs = e["entry"].matching_request.extraction_result.fields
            part = (Participant(case_id=case),)

            def hv(n, header=h):
                return value(header.get(n, []))

            structural = [
                i for f in fs for i in f.findings if i.category == "structure"
            ]
            limitations = e["entry"].matching_request.extraction_result.limitations
            self.check(
                "record_structure",
                "invoice",
                case,
                part,
                "fail"
                if structural
                else ("unable_to_evaluate" if limitations or not lines else "pass"),
                fields=fs,
                codes=tuple(i.code for i in structural) or limitations,
                category="structure" if structural else None,
            )
            for f in fs:
                issues = f.findings
                if issues:
                    self.check(
                        "input_validation",
                        "field",
                        case + ":" + f.field_path,
                        part,
                        "fail",
                        fields=(f,),
                        codes=tuple(i.code for i in issues),
                        category=issues[0].category,
                    )
            missing = [
                n
                for n in (
                    "invoice_number",
                    "invoice_date",
                    "currency",
                    "tax",
                    "shipping",
                    "discount",
                    "invoice_total",
                )
                if not h.get(n) or any(f.value is None for f in h[n])
            ]
            self.check(
                "required_fields",
                "invoice",
                case,
                part,
                "unable_to_evaluate" if missing else "pass",
                fields=fs,
                links=e["links"].values(),
                codes=("missing_required_field",) if missing else (),
                applicability="required gates: " + ",".join(missing),
            )
            currency_fields = h.get("currency", [])
            raw_currency = {f.value for f in currency_fields if f.value is not None}
            unsupported = bool(raw_currency - {"USD"})
            self.check(
                "currency_supported",
                "invoice",
                case,
                part,
                "fail"
                if unsupported
                else ("pass" if hv("currency") == "USD" else "unable_to_evaluate"),
                fields=currency_fields,
                codes=("unsupported_currency",) if unsupported else (),
                category="unsupported" if unsupported else None,
            )
            for relation, typ in (("supplier", "supplier_identity"), ("po", "po_link")):
                link = e["links"][relation, "invoice"]
                mismatch = relation == "po" and "po_supplier_mismatch" in link.issues
                self.check(
                    typ,
                    "invoice",
                    case,
                    part,
                    "pass"
                    if link.confirmed
                    else ("fail" if mismatch else "unable_to_evaluate"),
                    links=(link,),
                    codes=link.issues,
                    category="business" if mismatch else None,
                )
            amounts = [self.known(row, "line_amount") for row in lines.values()]
            header_amounts = [
                hv(n) for n in ("tax", "shipping", "discount", "invoice_total")
            ]
            good = (
                bool(lines)
                and all(a is not None for a in amounts + header_amounts)
                and not any(i.code == "repeated_line_number" for i in structural)
            )
            expected = (
                sum((Decimal(a) for a in amounts), Decimal(0))
                + Decimal(header_amounts[0])
                + Decimal(header_amounts[1])
                - Decimal(header_amounts[2])
                if good
                else None
            )
            stated = Decimal(header_amounts[3]) if good else None
            result = (
                "unable_to_evaluate"
                if not good
                else ("pass" if expected == stated else "fail")
            )
            self.check(
                "invoice_total_arithmetic",
                "invoice",
                case,
                part,
                result,
                fields=fs,
                compared={
                    "expected_total": wire(expected),
                    "stated_total": wire(stated),
                },
                codes=("invoice_total_mismatch",) if result == "fail" else (),
            )
            mapped = Counter(
                link_item.target_id
                for link_item in e["links"].values()
                if link_item.relation == "po_line" and link_item.confirmed
            )
            for source, row in lines.items():
                lp = (Participant(case_id=case, line=source),)
                subject = case + ":" + source
                line_missing = [
                    n
                    for n in (
                        "line_number",
                        "item_code",
                        "quantity",
                        "unit",
                        "unit_price",
                        "line_amount",
                    )
                    if n not in row or row[n].value is None
                ]
                line_structure = any(
                    i.category == "structure"
                    for name, f in row.items()
                    if name in {"line_number", "source_invoice_record_id"}
                    for i in f.findings
                )
                self.check(
                    "required_fields",
                    "line",
                    subject,
                    lp,
                    "unable_to_evaluate" if line_missing or line_structure else "pass",
                    fields=row.values(),
                    codes=("missing_required_field",) if line_missing else (),
                )

                vals = [
                    self.known(row, n)
                    for n in ("quantity", "unit_price", "line_amount")
                ]
                good = all(v is not None for v in vals) and not line_structure
                if good:
                    with localcontext() as rounding:
                        rounding.traps[Inexact] = False
                        expected = (Decimal(vals[0]) * Decimal(vals[1])).quantize(
                            Decimal(".01"), rounding=ROUND_HALF_UP
                        )
                    stated = Decimal(vals[2])
                else:
                    expected = stated = None
                result = (
                    "unable_to_evaluate"
                    if not good
                    else ("pass" if expected == stated else "fail")
                )
                self.check(
                    "line_arithmetic",
                    "line",
                    subject,
                    lp,
                    result,
                    fields=row.values(),
                    compared={
                        "expected_line_amount": wire(expected),
                        "stated_line_amount": wire(stated),
                    },
                    codes=("line_arithmetic_mismatch",) if result == "fail" else (),
                )
                link = e["links"]["po_line", source]
                target = self.refs.get(link.target_id)
                # Detect item contradictions without promoting unresolved links.
                po = e["links"]["po", "invoice"]
                po_ref = self.refs.get(po.target_id)
                item_mismatch = bool(
                    not target
                    and po_ref
                    and any(
                        r.kind == "po"
                        and r.usable
                        and r.values["po_number"] == po_ref.values["po_number"]
                        and r.values["po_line_number"]
                        == self.known(row, "po_line_number")
                        and self.known(row, "item_code") is not None
                        and r.values["item_code"] != self.known(row, "item_code")
                        for r in self.refs.values()
                    )
                )
                repeated = bool(target and mapped[link.target_id] > 1)
                self.check(
                    "po_line_link",
                    "line",
                    subject,
                    lp,
                    "unable_to_evaluate"
                    if repeated or line_structure
                    else (
                        "pass"
                        if target
                        else ("fail" if item_mismatch else "unable_to_evaluate")
                    ),
                    links=(link,),
                    codes=("po_line_item_mismatch",) if item_mismatch else link.issues,
                )
                if repeated:
                    self.check(
                        "record_structure",
                        "line",
                        subject,
                        lp,
                        "fail",
                        fields=row.values(),
                        links=(link,),
                        codes=("unsupported_repeated_po_line_mapping",),
                        category="unsupported",
                    )
                unit = self.known(row, "unit")
                other_unit = target.values.get("unit") if target else None
                compatible = (
                    not line_structure
                    and unit is not None
                    and other_unit is not None
                    and unit == other_unit
                )
                bad_unit = (
                    not line_structure
                    and unit is not None
                    and other_unit is not None
                    and unit != other_unit
                )
                self.check(
                    "unit_compatibility",
                    "line",
                    subject,
                    lp,
                    "fail"
                    if bad_unit
                    else ("pass" if compatible else "unable_to_evaluate"),
                    fields=row.values(),
                    refs=(target,) if target else (),
                    codes=("unsupported_unit_conversion",) if bad_unit else (),
                    category="unsupported" if bad_unit else None,
                )
                price = self.known(row, "unit_price")
                po_price = target.values.get("unit_price") if target else None
                supported = (
                    not repeated
                    and not line_structure
                    and compatible
                    and price is not None
                    and po_price is not None
                    and hv("currency") == "USD"
                    and target.values.get("currency") == "USD"
                )
                result = (
                    "unable_to_evaluate"
                    if not supported
                    else ("pass" if Decimal(price) == Decimal(po_price) else "fail")
                )
                compared = {"invoice_price": price, "po_price": po_price}
                if supported and self.known(row, "quantity") is not None:
                    compared["price_variance"] = wire(
                        (Decimal(price) - Decimal(po_price))
                        * Decimal(self.known(row, "quantity"))
                    )
                self.check(
                    "unit_price_vs_po",
                    "line",
                    subject,
                    lp,
                    result,
                    fields=row.values(),
                    refs=(target,) if target else (),
                    compared=compared,
                    codes=("price_mismatch",) if result == "fail" else (),
                )
        for ref in self.refs.values():
            if ref.issues:
                self.check(
                    "input_validation",
                    "reference",
                    ref.record_ids[0],
                    (),
                    "fail",
                    refs=(ref,),
                    codes=ref.issues,
                    category="unsupported"
                    if any(i.startswith("unsupported") for i in ref.issues)
                    else "input",
                )

    def shared_checks(self):
        pos = [r for r in self.refs.values() if r.kind == "po"]
        receipts = [r for r in self.refs.values() if r.kind == "receipt"]
        for po in pos:
            confirmed = potential = Decimal(0)
            unbounded = not self.request.registry_complete or any(
                not e["lines"] and not e["entry"].rejection for e in self.entries
            )
            participants, fields, links = [], [], []
            for e in self.entries:
                if e["entry"].rejection:
                    continue
                mapped = Counter(
                    link_item.target_id
                    for link_item in e["links"].values()
                    if link_item.relation == "po_line" and link_item.confirmed
                )
                for source, row in e["lines"].items():
                    c = e["candidates"][source]
                    link = e["links"]["po_line", source]
                    affected = (
                        link.target_id == po.record_ids[0]
                        if link.confirmed
                        else not c.complete or po.record_ids[0] in c.candidate_ids
                    )
                    if not affected:
                        continue
                    q, unit = self.known(row, "quantity"), self.known(row, "unit")
                    bounded = (
                        not any(
                            i.category == "structure"
                            for name, f in row.items()
                            if name in {"line_number", "source_invoice_record_id"}
                            for i in f.findings
                        )
                        and (link.confirmed or c.complete)
                        and q is not None
                        and unit == po.values.get("unit")
                    )
                    role = "unbounded"
                    if bounded:
                        if (
                            link.confirmed
                            and link.target_id == po.record_ids[0]
                            and mapped[link.target_id] == 1
                        ):
                            confirmed += Decimal(q)
                            role = "confirmed"
                        else:
                            potential += Decimal(q)
                            role = "potential"
                    else:
                        unbounded = True
                    participants.append(
                        Participant(case_id=e["case"], line=source, role=role)
                    )
                    fields.extend(row.values())
                    links.append(link)
            related = []
            trustworthy = (
                self.entries[0]["entry"].matching_request.context.receipts and po.usable
            )
            received = Decimal(0)
            for ref in receipts:
                if (
                    not ref.po_keys
                    or any(not all(k) for k in ref.po_keys)
                    or po.key in ref.po_keys
                ):
                    related.append(ref)
                    q = ref.values.get("received_quantity")
                    valid = (
                        ref.usable
                        and q is not None
                        and Decimal(q) > 0
                        and not ref.issues
                    )
                    if not valid:
                        trustworthy = False
                    elif po.key in ref.po_keys:
                        received += Decimal(q)
            for typ, limit in (
                ("receipt_coverage", received if trustworthy else None),
                (
                    "po_quantity_ceiling",
                    Decimal(po.values["ordered_quantity"])
                    if po.usable
                    and po.values.get("unit") in {"EA", "BOX"}
                    and po.values.get("ordered_quantity") is not None
                    and Decimal(po.values["ordered_quantity"]) > 0
                    else None,
                ),
            ):
                result = quantity_result(limit, confirmed, potential, unbounded)
                self.check(
                    typ,
                    "po_line",
                    po.record_ids[0],
                    participants,
                    result,
                    fields=fields,
                    refs=(po, *related) if typ == "receipt_coverage" else (po,),
                    links=links,
                    compared={
                        "confirmed_demand": wire(confirmed),
                        "potential_demand": wire(potential),
                        "limit": wire(limit),
                        "shortfall": wire(confirmed - limit)
                        if result == "fail"
                        else None,
                    },
                    applicability="untrustworthy limit"
                    if limit is None
                    else (
                        "proven excess"
                        if result == "fail"
                        else ("unbounded demand" if unbounded else "bounded demand")
                    ),
                    codes=(
                        (
                            "receipt_coverage_shortfall"
                            if typ == "receipt_coverage"
                            else "po_quantity_exceeded"
                        ),
                    )
                    if result == "fail"
                    else (),
                )
        # Own repeated mappings remain blocked even where the shared upper bound passes.
        for e in self.entries:
            counts = Counter(
                link_item.target_id
                for link_item in e["links"].values()
                if link_item.relation == "po_line" and link_item.confirmed
            )
            for source, row in e["lines"].items():
                link = e["links"]["po_line", source]
                if not link.confirmed or counts[link.target_id] > 1:
                    for typ in ("receipt_coverage", "po_quantity_ceiling"):
                        self.check(
                            typ,
                            "line",
                            e["case"] + ":" + source,
                            (Participant(case_id=e["case"], line=source),),
                            "unable_to_evaluate",
                            fields=row.values(),
                            links=(link,),
                            codes=("unsupported_repeated_po_line_mapping",)
                            if link.confirmed
                            else ("po_line_unresolved",),
                        )

    def duplicates(self):
        for e in self.entries:
            supplier = e["links"]["supplier", "invoice"].target_id
            number = value(e["header"].get("invoice_number", []))
            candidates = []
            uncertain = (
                not self.request.registry_complete or supplier is None or number is None
            )
            fields = list(e["header"].get("invoice_number", []))
            links = [e["links"]["supplier", "invoice"]]
            for other in self.entries:
                if other is e:
                    continue
                os = other["links"]["supplier", "invoice"].target_id
                on = value(other["header"].get("invoice_number", []))
                if (
                    supplier is not None
                    and number is not None
                    and (supplier, number) == (os, on)
                ):
                    candidates.append(other["case"])
                if (
                    (os is None and on is None)
                    or (os is None and (number is None or on == number))
                    or (on is None and (supplier is None or os == supplier))
                ):
                    uncertain = True
                fields.extend(other["header"].get("invoice_number", []))
                links.append(other["links"]["supplier", "invoice"])
            result = (
                "fail"
                if candidates
                else ("unable_to_evaluate" if uncertain else "pass")
            )
            self.check(
                "duplicate_detection",
                "invoice",
                e["case"],
                (Participant(case_id=e["case"]),),
                result,
                fields=fields,
                links=links,
                compared={"candidate_case_ids": ",".join(sorted(candidates))},
                codes=("possible_duplicate",) if candidates else (),
            )

    def run(self):
        with localcontext() as ctx:
            ctx.prec = 64
            ctx.traps[Inexact] = True
            self.invoice_checks()
            self.shared_checks()
            self.duplicates()
        return ReconciliationResult(
            organization_id=self.request.organization_id,
            batch_id=self.request.batch_id,
            snapshot_id=self.request.snapshot_id,
            batch_context_version=self.request.batch_context_version,
            registry=tuple(
                RegistryObservation(
                    identity=e["entry"].matching_result.identity,
                    rejection=e["entry"].rejection,
                    extraction=e["entry"].matching_request.extraction_result,
                    matching=e["entry"].matching_result,
                )
                for e in self.entries
            ),
            checks=tuple(sorted(self.checks, key=lambda c: c.id)),
            provenance=tuple(self.nodes[k] for k in sorted(self.nodes)),
            blockers=tuple(
                sorted(
                    {
                        c.check_type + ":" + c.subject
                        for c in self.checks
                        if c.result != "pass"
                    }
                )
            ),
            steps=("verify_evidence", "run_checks", "validate_result"),
        )
