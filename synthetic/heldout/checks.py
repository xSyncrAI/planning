"""Fail-closed checks for a held-out build: plan conformance, families, overlap, leakage, PDFs.

Problems name classes, counts and relative paths only, never a concrete held-out value.
"""

import csv
import io
import json
import re
from collections import Counter

from synthetic.render.checks import leak_problems, pdf_problems

HELD_OUT_PATTERNS = [
    r"\bH\d{2}\b",
    r"\bHF\d+\b",
    r"\bHB\d+\b",
    r"\bHA\d+-\d+\b",
    r"\bHQ\d+\b",
    r"\bX[CFBAEQ]\d",
    r"evaluator",
    r"held_out",
    r"heldout",
]


def _json(files, path):
    return json.loads(files[path])


def labels_of(files):
    return {p.split("/")[-1][:-5]: _json(files, p) for p in files if p.startswith("evaluation/labels/")}


# ----- plan conformance --------------------------------------------------------------------------------
def split_problems(files, rendered):
    """Structured metadata, rendered metadata and every label must all name the held-out split."""

    def label_splits(tree):
        # Per file, not labels_of: the same case stem recurs across path directories.
        return {_json(tree, rel)["identity"]["split"] for rel in tree if rel.startswith("evaluation/labels/")}

    named = {
        "structured metadata": {_json(files, "dataset.json")["split"]},
        "rendered metadata": {_json(rendered, "render-dataset.json")["split"]},
        "structured labels": label_splits(files),
        "rendered labels": label_splits(rendered),
    }
    return [f"split: {name} is not entirely held-out" for name, found in named.items() if found != {"held_out"}]


def conformance_problems(plan, files, rendered, private_map):
    problems = []
    labels = labels_of(files)
    batches = [p for p in files if p.startswith("evaluation/batches/")]
    ids = private_map["ids"]
    rows = {c["plan_id"]: c for c in plan["cases"]}
    expected = {
        "cases": len(rows),
        "families": len({c["family"] for c in rows.values()}),
        "batches": len({c["batch"] for c in rows.values()}),
        "path_runs": sum(len(c["paths"]) for c in rows.values()),
        "steps": len(plan["steps"]),
        "layouts": Counter(c["layout"] for c in rows.values()),
        "outcomes": Counter(c["initial_outcome"] for c in rows.values()),
    }
    actual = {
        "cases": len(labels),
        "families": len({lb["identity"]["family"] for lb in labels.values()}),
        "batches": len(batches),
        "path_runs": sum(len(lb["identity"]["paths"]) for lb in labels.values()),
        "steps": len(_json(files, "evaluation/action-steps.json")["inputs"]),
        "layouts": Counter(lb["identity"]["layout"] for lb in labels.values()),
        "outcomes": Counter(lb["initial_outcome"] for lb in labels.values()),
    }
    for key in expected:
        if expected[key] != actual[key]:
            problems.append(f"plan conformance: {key} differs from manifest")
    pdfs = json.loads(rendered["render-dataset.json"])["counts"]["invoice_pdfs"]
    if pdfs != sum(1 for c in rows.values() if "pdf_real" in c["paths"]):
        problems.append("plan conformance: rendered invoice PDF count differs from the PDF path runs")
    problems += split_problems(files, rendered)
    for internal, label in labels.items():
        row = rows.get(ids.get(internal))
        identity = label["identity"]
        if row is None:
            problems.append("plan conformance: a generated case has no plan entry")
            continue
        checks = (
            (identity["family"], row["family"]),
            (identity["batch"], row["batch"]),
            (identity["layout"], row["layout"]),
            (label["initial_outcome"], row["initial_outcome"]),
            (identity["paths"], row["paths"]),
            (identity["split"], "held_out"),
        )
        for mine, planned in checks:
            if (ids.get(mine, mine) if isinstance(mine, str) else mine) != planned:
                problems.append("plan conformance: a case's identity differs from its plan entry")
                break
    return problems


# ----- families from business references (design D4) -------------------------------------------------
class _Union:
    def __init__(self, items):
        self.parent = {i: i for i in items}

    def find(self, item):
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def join(self, a, b):
        self.parent[self.find(a)] = self.find(b)

    def groups(self):
        out = {}
        for item in self.parent:
            out.setdefault(self.find(item), set()).add(item)
        return {frozenset(g) for g in out.values()}


def _csv_rows(files, name):
    for path, data in files.items():
        if path.startswith("runtime/") and path.endswith("/" + name):
            yield from csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""))


def family_components(files, generator):
    """Connected components over concrete business references; sharing a file or batch is not an edge."""
    labels = labels_of(files)
    union = _Union(labels)
    by_key = {}

    def link(kind, key, case):
        if key is None:
            return
        first = by_key.setdefault((kind, key), case)
        union.join(first, case)

    po_price = {(r["po_number"], r["po_line_number"]): r["unit_price"] for r in _csv_rows(files, "purchase_orders.csv")}
    bases = {s["supplier_id"]: s["base"] for s in generator.suppliers.values()}
    all_bases = set(generator.base_names.values())
    for case, label in labels.items():
        fields = label["fields"]
        supplier = fields["supplier_id"]["value"]
        for line in label["links"]["lines"].values():
            for ref in [line.get("expected"), line.get("referenced"), *(line.get("candidates") or [])]:
                link("po_line", ref, case)
        if supplier != "unknown" and fields["invoice_number"]["value"] != "unknown":
            link("duplicate", (supplier, fields["invoice_number"]["value"]), case)
        name = fields["supplier_name"]["value"]
        base = bases.get(supplier) or next((b for b in all_bases if name.startswith(b + " ")), None)
        link("supplier_base", base, case)
        po = fields["po_number"]["value"]
        for line in fields["lines"].values():
            price = po_price.get((po, line["po_line_number"]["value"]))
            if (
                price is not None
                and line["unit_price"]["value"] != "unknown"
                and price != line["unit_price"]["provenance"][0]["text_raw"]
            ):
                link("pricing_event", (supplier, line["item_code"]["value"]), case)
    for batch in (p for p in files if p.startswith("evaluation/batches/")):
        for entry in _json(files, batch)["po_lines"].values():
            for part in entry["participants"]:
                link("po_line", entry["po_line_key"], part["case"])
    plan_map = _json(files, "evaluation/plan-map.json")
    for meta in plan_map["messages"].values():
        if meta["for"] in labels:  # a notice cites its case's pricing event
            label = labels[meta["for"]]
            for line in label["fields"]["lines"].values():
                link(
                    "pricing_event", (label["fields"]["supplier_id"]["value"], line["item_code"]["value"]), meta["for"]
                )
    steps = _json(files, "evaluation/action-steps.json")
    for replay in steps["replays"]:
        acted = []
        for step in re.split(r",\s*", replay["Steps, in order"]):
            spec = steps["inputs"].get(step, {})
            acted += [v["case"] for v in spec.values() if isinstance(v, dict) and "case" in v]
        for case in acted[1:]:
            union.join(acted[0], case)
    return union.groups()


def family_problems(files, generator, plan, private_map):
    ids = private_map["ids"]
    planned = {}
    for case in plan["cases"]:
        planned.setdefault(case["family"], set()).add(case["plan_id"])
    expected = {frozenset(g) for g in planned.values()}
    actual = {frozenset(ids[c] for c in group) for group in family_components(files, generator)}
    problems = [] if actual == expected else ["families: components from business references differ from the plan"]
    batch_of = {}
    for label in labels_of(files).values():
        batch_of.setdefault(label["identity"]["batch"], set()).add(label["identity"]["split"])
    if any(splits != {"held_out"} for splits in batch_of.values()):
        problems.append("families: a batch is not single-split")
    return problems


# ----- overlap with development (design D4) ----------------------------------------------------------
def pricing_events(generator):
    events = set()
    for batch in generator.catalogue["batches"]:
        b = batch["batch"]
        for po in batch.get("purchase_orders", {}).values():
            for line in po["lines"]:
                events.add(
                    (
                        generator.suppliers[(b, po["supplier"])]["supplier_id"],
                        generator.items[(b, line["item"])]["item_code"],
                    )
                )
    return events


def message_ids(files):
    out = set()
    for path, data in files.items():
        if path.startswith("render/"):
            for message in json.loads(data).get("messages", []):
                if "headers" in message:
                    out.add(message["headers"]["Message-ID"])
    return out


def overlap_problems(generator, files, render_keys, dev):
    problems = []
    for kind, values in generator.registry.items():
        if set(values) & dev["registry"].get(kind, set()):
            problems.append(f"overlap: {kind}")
    if set(generator.base_names.values()) & dev["bases"]:
        problems.append("overlap: supplier_base")
    if set(render_keys) & (dev["render_keys"] | dev["keys"]):
        problems.append("overlap: render_key")
    if message_ids(files) & dev["message_ids"]:
        problems.append("overlap: message_id")
    if pricing_events(generator) & dev["pricing_events"]:
        problems.append("overlap: pricing_event")
    return problems


# ----- leakage and PDFs ------------------------------------------------------------------------------
def leak_scan(runtime_files, forbidden):
    problems = []
    for path, data in sorted(runtime_files.items()):
        found = leak_problems(path, data, forbidden)
        text = data.decode("latin-1")
        found += [f"{path}: matches a held-out pattern" for p in HELD_OUT_PATTERNS if re.search(p, text)]
        problems += [f"leak: {path}" for _ in found[:1]]
    return problems


def pdf_check(rendered):
    problems = []
    targets = json.loads(rendered["evaluation/targets.json"])["documents"]
    plan_map = json.loads(rendered["evaluation/plan-map.json"])
    for batch in plan_map["batches"].values():
        for run in batch["runs"].values():
            for occ in run["occurrences"]:
                for doc in occ["documents"]:
                    if doc["file_name"].endswith(".pdf") and doc["document_key"] in targets:
                        data = rendered[f"runtime/{batch['token']}/{occ['occurrence_key']}/{doc['file_name']}"]
                        title = "Invoice" if doc["role"] == "invoice_document" else "Document"
                        if pdf_problems(data, targets[doc["document_key"]], title):
                            problems.append(f"pdf: {doc['document_key'][:6]}… fails text-layer checks")
    return problems
