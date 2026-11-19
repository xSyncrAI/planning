"""Deterministic links and conservative candidate scopes."""

from collections import defaultdict

from src.contracts.matching import Candidates, Link, SuggestedLink, SuggestionInput


def invoice_fields(fields):
    header = defaultdict(list)
    lines = defaultdict(dict)
    for f in fields:
        parent, name = f.field_path.rsplit(".", 1)
        if parent == "header" or parent.startswith("records."):
            header[name].append(f)
        if parent.startswith(("records.", "lines.")):
            lines[parent][name] = f
    return header, dict(sorted(lines.items()))


def value(fields):
    values = {f.value for f in fields if f.status == "present"}
    return (
        next(iter(values))
        if len(values) == 1 and len(values) == len({f.value for f in fields})
        else None
    )


def basis(fields):
    return dict(
        field_paths=tuple(sorted(f.field_path for f in fields)),
        correction_ids=tuple(
            sorted(f.correction.correction_id for f in fields if f.correction)
        ),
        references=tuple(
            sorted(
                {r for f in fields for r in f.original.references},
                key=lambda r: (
                    r.document_id,
                    r.source_record_id,
                    r.location.model_dump_json(),
                ),
            )
        ),
    )


def deterministic(request, fields, refs):
    header, lines = invoice_fields(fields)
    confirmed = {(c.relation, c.source): c for c in request.confirmations}
    consumed = set()
    all_refs = {r for ref in refs for r in ref.references} | {
        r for f in fields for r in f.original.references
    }
    suppliers = [r for r in refs if r.kind == "supplier"]
    pos = [r for r in refs if r.kind == "po"]
    links = []

    def link(relation, source, matches, input_fields, issue):
        candidates = [r for r in matches if r.usable]
        target = candidates[0] if len(candidates) == 1 else None
        method = "exact" if target else None
        c = confirmed.get((relation, source))
        if c:
            consumed.add((relation, source))
            chosen = next(
                (r for r in refs if c.target_id in r.record_ids and r.usable), None
            )
            expected_kind = "supplier" if relation == "supplier" else "po"
            if (
                chosen is None
                or chosen.kind != expected_kind
                or not set(c.references) <= all_refs
            ):
                raise ValueError("invalid_confirmation_target")
            if not set(c.references) & set(chosen.references):
                raise ValueError("missing_target_evidence")
            if (
                target
                and c.target_id not in target.record_ids
                and not (
                    relation == "po"
                    and chosen.values["po_number"] == target.values["po_number"]
                )
            ):
                raise ValueError("confirmation_exact_conflict")
            # Confirmations cannot erase an explicit reference or item contradiction.
            if relation == "po" and chosen.values["supplier_id"] != supplier_value:
                raise ValueError("confirmation_supplier_conflict")
            if relation == "po_line":
                if po_value is None or chosen.values["po_number"] != po_value:
                    raise ValueError("confirmation_po_conflict")
                item = (
                    value([lines[source]["item_code"]])
                    if "item_code" in lines[source]
                    else None
                )
                if item is not None and item != chosen.values["item_code"]:
                    raise ValueError("confirmation_item_conflict")
            if relation == "supplier" and target is None:
                address = value(header.get("remit_to_address", []))
                if (
                    not address
                    or address != chosen.values.get("remit_to_address")
                    or sum(
                        r.usable and r.values.get("remit_to_address") == address
                        for r in suppliers
                    )
                    != 1
                ):
                    raise ValueError("missing_supplier_corroboration")
                invoice_refs = {
                    r
                    for f in header.get("remit_to_address", [])
                    for r in f.original.references
                }
                if not set(c.references) & invoice_refs:
                    raise ValueError("missing_invoice_corroboration")
            target, method = chosen, "reviewer"
        evidence = basis(input_fields)
        evidence["references"] = tuple(
            sorted(
                set(evidence["references"])
                | (set(target.references) if target else set())
                | (set(c.references) if c else set()),
                key=lambda r: (
                    r.document_id,
                    r.source_record_id,
                    r.location.model_dump_json(),
                ),
            )
        )
        result = Link(
            relation=relation,
            source=source,
            target_id=target.record_ids[0] if target else None,
            confirmed=target is not None,
            method=method,
            confirmation_id=c.confirmation_id if c else None,
            issues=() if target else (issue,),
            **evidence,
        )
        links.append(result)
        return target

    supplier_id = value(header.get("supplier_id", []))
    supplier_value = None
    supplier = link(
        "supplier",
        "invoice",
        [r for r in suppliers if r.key == (supplier_id,)],
        header.get("supplier_id", []),
        "supplier_unresolved",
    )
    supplier_value = supplier.values["supplier_id"] if supplier else None
    po_number = value(header.get("po_number", []))
    matching_po = [
        r
        for r in pos
        if r.values["po_number"] == po_number
        and supplier
        and r.values["supplier_id"] == supplier_value
    ]
    # PO header identity is supported by every usable line, not a single arbitrary line.
    usable_po = [r for r in matching_po if r.usable]
    po_basis = (
        sorted(usable_po, key=lambda r: r.key)[:1]
        if len(usable_po) == len(matching_po)
        else []
    )
    po = link(
        "po",
        "invoice",
        po_basis,
        header.get("po_number", []),
        "po_supplier_mismatch"
        if po_number
        and supplier
        and any(r.values["po_number"] == po_number for r in pos)
        else "missing_po",
    )
    po_value = po.values["po_number"] if po else None
    candidates = []
    for source, row in lines.items():
        item_field = row.get("item_code")
        item = value([item_field]) if item_field else None
        number_field = row.get("po_line_number")
        number = value([number_field]) if number_field else None
        verified_item = bool(
            item_field and item_field.method == "normalized" and item is not None
        )
        eligible = [r for r in pos if po and r.values["po_number"] == po_value]
        if number is not None:
            matches = [
                r
                for r in eligible
                if r.values["po_line_number"] == number
                and item is not None
                and r.values["item_code"] == item
            ]
        elif number_field is None or number_field.status == "missing":
            matches = [
                r for r in eligible if verified_item and r.values["item_code"] == item
            ]
        else:
            matches = []
        target = link(
            "po_line",
            source,
            matches,
            [f for f in (number_field, item_field) if f],
            "po_line_unresolved",
        )
        verified_item = verified_item or target is not None
        if target:
            pool, why, scope = [target], "confirmed_po_line", "none"
        elif supplier:
            pool = [r for r in pos if r.values["supplier_id"] == supplier_value]
            why, scope = "confirmed_supplier", "supplier"
            if verified_item:
                pool = [
                    r
                    for r in pool
                    if r.values["item_code"] == item
                    and (not po or r.values["po_number"] == po_value)
                ]
                why, scope = "verified_item", "candidates"
        else:
            pool, why, scope = pos, "supplier_unconfirmed", "batch"
        complete = bool(
            supplier
            and request.context.suppliers
            and request.context.purchase_orders
            and all(r.usable for r in pos + suppliers)
        )
        if not complete:
            scope = "batch"
        candidates.append(
            Candidates(
                source=source,
                candidate_ids=tuple(sorted(r.record_ids[0] for r in pool)),
                complete=complete,
                basis=why,
                uncertainty_scope=scope,
            )
        )
    if set(confirmed) != consumed:
        raise ValueError("unknown_confirmation_source")
    if sum(len(c.candidate_ids) for c in candidates) > 5000:
        raise ValueError("candidate_edge_limit")
    return tuple(links), tuple(candidates)


def suggestion_input(links, candidates, refs, fields=()):
    allowed = []
    for link in links:
        if link.confirmed:
            continue
        if link.relation == "supplier":
            pool = [r for r in refs if r.kind == "supplier" and r.usable]
        elif link.relation == "po":
            pool = [r for r in refs if r.kind == "po" and r.usable]
        else:
            ids = next(c.candidate_ids for c in candidates if c.source == link.source)
            pool = [r for r in refs if r.record_ids[0] in ids and r.usable]
        for ref in pool:
            allowed.append(
                SuggestedLink(
                    relation=link.relation,
                    source=link.source,
                    target_id=ref.record_ids[0],
                    references=ref.references,
                )
            )
    if len(allowed) > 5000:
        raise ValueError("suggestion_edge_limit")
    return SuggestionInput(
        allowed=tuple(allowed),
        source_references=tuple(
            sorted(
                {
                    r
                    for f in fields
                    if f.field_path.rsplit(".", 1)[-1]
                    in {
                        "supplier_id",
                        "supplier_name",
                        "remit_to_address",
                        "po_number",
                        "po_line_number",
                        "item_code",
                    }
                    for r in f.original.references
                },
                key=lambda r: (
                    r.document_id,
                    r.source_record_id,
                    r.location.model_dump_json(),
                ),
            )
        ),
    )
