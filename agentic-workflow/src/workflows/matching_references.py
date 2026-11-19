"""Scoped reference keys and associations; no quantity arithmetic."""

from collections import defaultdict

from src.contracts.matching import ReceiptAssociation, Reference
from src.workflows.extraction_values import SCHEMAS, STRUCTURAL

KEYS = {
    "supplier": ("supplier_id",),
    "po": ("po_number", "po_line_number"),
    "receipt": ("receipt_id", "receipt_line_id"),
}


def key_of(row, names):
    return tuple(str(row.values[n]) if row.values[n] is not None else "" for n in names)


def citations(rows):
    return tuple(
        sorted(
            {r for row in rows for r in row.references},
            key=lambda r: (
                r.document_id,
                r.source_record_id,
                r.location.model_dump_json(),
            ),
        )
    )


def semantic(row):
    return tuple(
        (
            n,
            row.classifications[n],
            row.values[n]
            if row.classifications[n] in {"present", "unsupported"}
            else row.fields[n],
        )
        for n in SCHEMAS[row.kind]
    )


def build_references(records, bindings):
    bindings = {b.source_record_id: b.record_id for b in bindings}
    groups = defaultdict(list)
    for row in records:
        if row.kind in KEYS:
            key = key_of(row, KEYS[row.kind])
            # Malformed keys must not merge unrelated unusable rows.
            group_key = key if all(key) else ("invalid", row.source_record_id)
            groups[row.kind, group_key].append(row)
    refs = []
    for (kind, key), rows in sorted(groups.items()):
        rows = sorted(rows, key=lambda r: r.source_record_id)
        issues = {f.code for row in rows for f in row.findings}
        conflict = len({semantic(r) for r in rows}) > 1
        if conflict:
            issues.add("reference_key_conflict")
        valid = all(
            all(
                row.classifications[n] in {"present", "unsupported"}
                for n in STRUCTURAL[kind]
            )
            for row in rows
        )
        po_keys = tuple(
            sorted(
                {
                    key_of(r, ("po_number", "po_line_number"))
                    for r in rows
                    if kind in {"po", "receipt"}
                }
            )
        )
        refs.append(
            Reference(
                kind=kind,
                key=key,
                record_ids=tuple(sorted(bindings[r.source_record_id] for r in rows)),
                source_record_ids=tuple(r.source_record_id for r in rows),
                values=rows[0].values,
                references=citations(rows),
                issues=tuple(sorted(issues)),
                usable=valid
                and not conflict
                and not any(
                    f.category == "structure" for row in rows for f in row.findings
                ),
                po_keys=po_keys,
            )
        )
    # Cross-document repeated PO headers need the same conflict handling as one CSV.
    by_po = defaultdict(list)
    for ref in refs:
        if ref.kind == "po":
            by_po[ref.values["po_number"]].append(ref)
    bad_po = set()
    for po, members in by_po.items():
        if len({tuple(r.values[n] for n in SCHEMAS["po"][:4]) for r in members}) > 1:
            bad_po.add(po)
    suppliers = {r.key[0]: r for r in refs if r.kind == "supplier" and r.usable}
    result = []
    for ref in refs:
        issues = set(ref.issues)
        usable = ref.usable
        if ref.kind == "po" and (
            ref.values["supplier_id"] not in suppliers
            or ref.values["po_number"] in bad_po
        ):
            usable = False
            issues.add("reference_relationship_conflict")
        result.append(
            ref.model_copy(update={"usable": usable, "issues": tuple(sorted(issues))})
        )
    pos = {r.key: r for r in result if r.kind == "po" and r.usable}
    associations = []
    for i, ref in enumerate(result):
        if ref.kind != "receipt":
            continue
        target = pos.get(key_of_values(ref.values))
        compatible = target is not None and all(
            ref.values[n] == target.values[n]
            for n in ("supplier_id", "item_code", "unit")
        )
        issues = set(ref.issues)
        if not compatible:
            issues.add("reference_relationship_conflict")
        usable = ref.usable and compatible
        result[i] = ref.model_copy(
            update={"usable": usable, "issues": tuple(sorted(issues))}
        )
        associations.append(
            ReceiptAssociation(
                receipt_id=ref.record_ids[0],
                po_line_id=target.record_ids[0] if target else None,
                usable=usable,
                complete=usable,
                issues=tuple(sorted(issues)),
            )
        )
    return tuple(result), tuple(sorted(associations, key=lambda a: a.receipt_id))


def key_of_values(values):
    return tuple(
        str(values[n]) if values[n] is not None else ""
        for n in ("po_number", "po_line_number")
    )
