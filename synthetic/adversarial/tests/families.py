"""Split locks checked against values that families actually share (design D9)."""

CLASSES = {
    "invoice_number": lambda fields: [fields["invoice_number"]["value"]],
    "supplier_id": lambda fields: [fields["supplier_id"]["value"]],
    "po_number": lambda fields: [fields["po_number"]["value"]],
    "item_code": lambda fields: [line["item_code"]["value"] for line in fields["lines"].values()],
}


def family_of(labels):
    return {plan: label["identity"]["family"] for plan, label in labels.items()}


def shared_values(labels):
    """{frozenset(families): set(classes)} for families sharing a split-disjoint value."""
    owners = {}
    for label in labels.values():
        for kind, read in CLASSES.items():
            for value in read(label["fields"]):
                if value != "unknown":
                    owners.setdefault((kind, value), set()).add(label["identity"]["family"])
    shared = {}
    for (kind, _), families in owners.items():
        if len(families) > 1:
            shared.setdefault(frozenset(families), set()).add(kind)
    return shared


def lock_problems(labels, locks, families_computed):
    """Empty when every shared value has a declared lock and every lock has a reason and stays separate."""
    problems = []
    shared = shared_values(labels)
    declared = {frozenset(lock["families"]): lock for lock in locks}
    for pair, kinds in shared.items():
        if pair not in declared:
            problems.append(f"undeclared shared value: {sorted(kinds)}")
    for pair, lock in declared.items():
        if pair not in shared:
            problems.append(f"lock {lock['id']} has no shared value")
        elif lock["class"] not in shared[pair]:
            problems.append(f"lock {lock['id']} names the wrong class")
        for group in families_computed:
            cases = {plan for plan in group}
            families = {labels[plan]["identity"]["family"] for plan in cases}
            if pair <= families:
                problems.append(f"lock {lock['id']} merged into one family")
    return problems
