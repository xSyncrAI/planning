"""Assemble the private held-out catalogue in memory from the public plan, templates and a seed.

The result follows the 017 catalogue schema with internal IDs (`XC..`, `XF..`, `XB..`, `XA..`,
`XQ..`, `XE..`) drawn as seeded permutations, so they do not reveal plan order. The mapping to plan
IDs is returned separately and written only to the private evaluator tree.
"""

import hashlib
import json

from synthetic.heldout import templates
from synthetic.heldout.plan import map_text
from synthetic.stream import Stream
from synthetic.writers import json_bytes

CASE_PATTERN = r"XC\d{2}"
MAX_ATTEMPTS = 50


class CatalogueError(ValueError):
    pass


def signatures(batch):
    """Business-value signature per case: line quantities, unit prices, received quantities on its PO lines."""
    received = {}
    for rec in batch.get("receipts", {}).values():
        for line in rec["lines"]:
            received.setdefault((line["po"], line["po_line"]), []).append(line["received"])
    out = {}
    for case in batch["cases"]:
        inv = case["invoice"]
        quantities = tuple(_token(ln.get("quantity")) for ln in inv["lines"])
        prices = tuple(_token(ln.get("unit_price")) for ln in inv["lines"])
        po = inv.get("po_number") if isinstance(inv.get("po_number"), str) else None
        got = tuple(sorted(q for ln in inv["lines"] for q in received.get((po, ln.get("po_line_number")), [])))
        out[case["plan_id"]] = (quantities, prices, got)
    return out


def _token(value):
    return value if isinstance(value, str) or value is None else json.dumps(value, sort_keys=True)


def _permutation_ids(stream, path, keys, prefix, width):
    order = stream.permutation(path, list(range(1, len(keys) + 1)))
    return {key: f"{prefix}{number:0{width}d}" for key, number in zip(keys, order, strict=True)}


def build(seed: bytes, plan, dev_catalogue):
    stream = Stream(seed)
    cases = plan["cases"]
    case_ids = _permutation_ids(stream, "heldout/ids/cases", [c["plan_id"] for c in cases], "XC", 2)
    families = list(dict.fromkeys(c["family"] for c in cases))
    batches = list(dict.fromkeys(c["batch"] for c in cases))
    family_ids = _permutation_ids(stream, "heldout/ids/families", families, "XF", 2)
    batch_ids = _permutation_ids(stream, "heldout/ids/batches", batches, "XB", 1)
    step_ids = {s["ID"]: "X" + s["ID"][1:] for s in plan["steps"]}
    replay_ids = {r["Replay"]: "X" + r["Replay"][1:] for r in plan["replays"]}
    mapping = {**case_ids, **family_ids, **batch_ids, **step_ids, **replay_ids}

    dev_signatures = {sig for b in dev_catalogue["batches"] for sig in signatures(b).values()}
    forms = dev_catalogue["vocabulary"]["supplier_forms"]
    by_batch = {
        b: {
            "batch": batch_ids[b],
            "purpose": "Held-out batch",
            "paths": ["csv", "pdf_real"],
            "suppliers": {},
            "items": {},
            "purchase_orders": {},
            "receipts": {},
            "cases": [],
            "po_lines": {},
            "messages": [],
            "occurrences": [],
        }
        for b in batches
    }
    hints, messages_for = {}, {}
    for k, family in enumerate(families, start=1):
        rows = [c for c in cases if c["family"] == family]
        kinds = tuple(r["scenario"] for r in rows)
        builder = templates.BUILDERS.get(kinds)
        if builder is None:
            raise CatalogueError(f"no template for a family of {len(rows)} case(s) of the planned scenario types")
        plan_ids = [r["plan_id"] for r in rows]
        for attempt in range(MAX_ATTEMPTS):
            draw = templates.Draw(stream, f"{k}/{attempt}")
            extra = (forms,) if builder is templates.ambiguous_supplier else ()
            frag = builder(draw, k, plan_ids, case_ids, *extra)
            trial = _family_batch(frag, rows, case_ids, family_ids)
            if not set(signatures(trial).values()) & dev_signatures:
                break
        else:
            raise CatalogueError("could not draw values distinct from every development signature")
        batch = by_batch[rows[0]["batch"]]
        if {r["batch"] for r in rows} != {rows[0]["batch"]}:
            raise CatalogueError("a planned family spans batches")
        for key in ("suppliers", "items", "purchase_orders", "receipts", "po_lines"):
            batch[key].update(frag[key])
        batch["cases"] += trial["cases"]
        for message in frag["messages"]:
            batch["messages"].append(message)
            messages_for[message["ref"]] = message
        for plan_id, hint in frag["hints"].items():
            hints[plan_id] = hint
        for plan_id in plan_ids:
            authored = frag["outcomes"][plan_id]
            planned = next(r["initial_outcome"] for r in rows if r["plan_id"] == plan_id)
            if authored != planned:
                raise CatalogueError("a template's authored outcome differs from the plan")

    steps = _steps(plan, mapping, hints, case_ids, batch_ids, cases, messages_for)
    for batch in by_batch.values():
        batch["cases"].sort(key=lambda c: c["plan_id"])
        batch["occurrences"] = [
            {
                "ref": "O1",
                "files": ["suppliers", "purchase_orders", "receipts", "invoices"],
                "cases": [c["plan_id"] for c in batch["cases"]],
            }
        ]
        if not batch["messages"]:
            del batch["messages"]
    transcriptions = {
        "steps": [{k: map_text(v, mapping) for k, v in row.items()} for row in plan["steps"]],
        "replays": [{k: map_text(v, mapping) for k, v in row.items()} for row in plan["replays"]],
        "affected": [{k: map_text(v, mapping) for k, v in row.items()} for row in plan["affected"]],
        "assertions": [],
    }
    catalogue = {
        "seed": {"seed_hex": seed.hex()},
        "vocabulary": dev_catalogue["vocabulary"],
        "templates": dev_catalogue["templates"],
        "steps": steps,
        "transcriptions": transcriptions,
        "batches": sorted(by_batch.values(), key=lambda b: int(b["batch"][2:])),
    }
    public_part = {k: v for k, v in catalogue.items() if k != "seed"}
    catalogue["digest"] = hashlib.sha256(json_bytes(public_part)).hexdigest()
    private_map = {
        "ids": {v: k for k, v in mapping.items()},
        "messages": {ref: {"for": m["for"]} for ref, m in messages_for.items()},
    }
    return catalogue, private_map


def _family_batch(frag, rows, case_ids, family_ids):
    cases = []
    for row in rows:
        case = {
            "plan_id": case_ids[row["plan_id"]],
            "scenario": row["scenario"],
            "family": family_ids[row["family"]],
            "paths": row["paths"],
            "layout": row["layout"],
            "initial_outcome": row["initial_outcome"],
        }
        case.update(frag["cases"][row["plan_id"]])
        cases.append(case)
    return {"cases": cases, "receipts": frag["receipts"]}


def _steps(plan, mapping, hints, case_ids, batch_ids, cases, messages_for):
    batch_of = {c["plan_id"]: c["batch"] for c in cases}
    out = {}
    for row in plan["steps"]:
        step = mapping[row["ID"]]
        plan_case = row["Case"]
        case = case_ids[plan_case]
        action = row["Action"]
        actor = "system" if row["Actor"] == "System" else "synthetic_reviewer"
        if action == "Rerun":
            spec = {"rerun": {"case": case}}
        elif action == "Reject as duplicate":
            spec = {"reject": {"case": case}}
        elif action == "Resolve duplicate issue":
            spec = {"resolve_issue": {"case": case, "code": "possible_duplicate", "disposition": "retain"}}
        elif action == "Confirm supplier":
            spec = {
                "confirm_supplier": {
                    "case": case,
                    "batch": batch_ids[batch_of[plan_case]],
                    "supplier": hints[plan_case]["confirm_supplier"],
                    "evidence": ["remit_to_address", "supplier_master"],
                }
            }
        elif action == "Resolve price issue only":
            ref = hints[plan_case]["price_email"]
            messages_for[ref]["for"] = step
            spec = {"resolve_issue": {"case": case, "code": "price_mismatch", "evidence_message": ref}}
        else:
            raise CatalogueError("unsupported planned action")
        out[step] = {"actor": actor, **spec}
    return out
