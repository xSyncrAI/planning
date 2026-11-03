"""Seed-sensitive invariants (design D13), seed sensitivity and independence, reproducibility."""

import copy
import datetime
import hashlib
import json
import os
import subprocess
import sys

import pytest

from synthetic.build import Generator, load_catalogue
from synthetic.tests.support import REPO, generate, runtime_index

SEEDS = [None, hashlib.sha256(b"alternative seed 1").digest(), hashlib.sha256(b"alternative seed 2").digest()]
GOLDEN = REPO / "synthetic/golden/v0.1-development.json"


def labels_of(files):
    return {p.split("/")[-1][:-5]: json.loads(d) for p, d in files.items() if p.startswith("evaluation/labels/")}


@pytest.fixture(scope="module", params=SEEDS, ids=["development", "alt1", "alt2"])
def run(request):
    generator = Generator(load_catalogue(), seed=request.param)
    files = generator.generate()
    return generator, files, labels_of(files)


def test_ambiguous_supplier_pair(run):
    generator, files, labels = run
    a, b = generator.suppliers[("DB3", "S15A")], generator.suppliers[("DB3", "S15B")]
    invoice_name = labels["DC15"]["fields"]["supplier_name"]["value"]
    invoice_remit = labels["DC15"]["fields"]["remit_to_address"]["value"]
    assert a["base"] == b["base"] and a["supplier_name"] != b["supplier_name"]
    assert invoice_name.startswith(a["base"] + " ") and invoice_name not in (a["supplier_name"], b["supplier_name"])
    assert invoice_remit == b["remit_to_address"] != a["remit_to_address"]
    masters = [s["remit_to_address"] for s in generator.suppliers.values()]
    assert masters.count(invoice_remit) == 1


def test_no_undeclared_near_identical_names(run):
    generator, _, _ = run
    bases = {}
    for (batch, ref), supplier in generator.suppliers.items():
        bases.setdefault(supplier["base"], set()).add((batch, ref))
    shared = {base: owners for base, owners in bases.items() if len(owners) > 1}
    assert list(shared.values()) == [{("DB3", "S15A"), ("DB3", "S15B")}]
    unknown_bases = {u["supplier_name"].rsplit(" ", 1)[0] for u in generator.unknown.values()}
    assert not any(
        name.startswith(tuple(f"{b} " for b in bases))
        for name in (u["supplier_name"] for u in generator.unknown.values())
    )
    assert unknown_bases


def test_confirmed_invoices_carry_master_evidence(run):
    generator, _, labels = run
    by_id = {s["supplier_id"]: s for s in generator.suppliers.values()}
    for plan, label in labels.items():
        supplier_id = label["fields"]["supplier_id"]["value"]
        if supplier_id == "unknown":
            continue
        master = by_id[supplier_id]
        assert label["fields"]["supplier_name"]["value"] == master["supplier_name"], plan
        assert label["fields"]["remit_to_address"]["value"] == master["remit_to_address"], plan


def test_date_order(run):
    generator, files, labels = run
    effective = datetime.date(2026, 10, 1)
    db1 = json.loads(next(d for p, d in files.items() if p.startswith("render/") and b"Effective October 1" in d))
    notice = next(m for m in db1["messages"] if "Effective October 1" in m["body"])
    assert notice["effective_date"] == "2026-10-01"
    assert datetime.date.fromisoformat(notice["date"]) < effective
    for plan in ("DC03", "DC04"):
        assert datetime.date.fromisoformat(labels[plan]["fields"]["invoice_date"]["value"]) >= effective
    po_dates = {po["po_number"]: po["po_date"] for po in generator.pos.values()}
    for plan, label in labels.items():
        date, po = label["fields"]["invoice_date"]["value"], label["fields"]["po_number"]["value"]
        if date != "unknown" and po in po_dates:
            assert po_dates[po] < datetime.date.fromisoformat(date), plan
    assert labels["DC08"]["fields"]["invoice_date"] == labels["DC09"]["fields"]["invoice_date"] or (
        labels["DC08"]["fields"]["invoice_date"]["value"] == labels["DC09"]["fields"]["invoice_date"]["value"]
    )


def test_identifier_constraints(run):
    generator, files, labels = run
    numbers = {plan: label["fields"]["invoice_number"]["value"] for plan, label in labels.items()}
    assert numbers["DC08"] == numbers["DC09"] and numbers["DC43"] == numbers["DC44"]
    others = [n for p, n in numbers.items() if p not in ("DC09", "DC44") and n != "unknown"]
    assert len(others) == len(set(others))
    corrected = generator.corrected["AS12"]
    assert corrected not in numbers.values()
    dc16_po = generator.pos[("DB4", "P16")]["po_number"]
    assert "0" in dc16_po[3:]
    document = next(
        d
        for doc in (json.loads(v) for p, v in files.items() if p.startswith("render/"))
        for d in doc["documents"]
        if d.get("controlled_extraction", {}).get("mode") == "misread"
    )
    extracted = document["controlled_extraction"]["extracted_value"]
    assert extracted[:3] == dc16_po[:3] == "PO-"
    assert extracted != dc16_po and extracted[3:].replace("O", "0", 1) == dc16_po[3:]


def semantic(label):
    """Seed-independent projection: results, codes, classes, outcomes, authored numbers."""
    if "invoice" not in label.get("checks", {}):
        return {"outcome": label["initial_outcome"], "checks": label["checks"]}

    def obs(o):
        return {k: o.get(k) for k in ("result", "code", "category", "because", "candidates")} | {
            "compared": {
                k: v["exact"] if isinstance(v, dict) else [x["exact"] for x in v]
                for k, v in o.get("compared", {}).items()
                if k not in ("currency",) and v is not None
            }
        }

    fields = {k: v["class"] for k, v in label["fields"].items() if k != "lines"}
    return {
        "outcome": label["initial_outcome"],
        "issues": label["issues"],
        "metrics": label.get("metrics"),
        "fields": fields,
        "line_fields": {
            k: {
                f: (v["class"], v["value"] if f in ("quantity", "unit_price", "line_amount", "unit") else None)
                for f, v in line.items()
            }
            for k, line in label["fields"]["lines"].items()
        },
        "invoice": {k: obs(v) for k, v in label["checks"]["invoice"].items()},
        "lines": {k: {c: obs(v) for c, v in line.items()} for k, line in label["checks"]["lines"].items()},
    }


def test_other_seed_changes_identifiers_not_semantics():
    base = generate()
    other = Generator(load_catalogue(), seed=SEEDS[1]).generate()
    a, b = labels_of(base), labels_of(other)
    assert {p: semantic(v) for p, v in a.items()} == {p: semantic(v) for p, v in b.items()}
    assert (
        json.loads(base["evaluation/registry.json"])["supplier_id"]
        != json.loads(other["evaluation/registry.json"])["supplier_id"]
    )
    assert json.loads(base["dataset.json"])["counts"] == json.loads(other["dataset.json"])["counts"]


def test_editing_one_case_leaves_other_identities_unchanged():
    catalogue = load_catalogue()
    edited = copy.deepcopy(catalogue)
    target = next(c for b in edited["batches"] for c in b["cases"] if c["plan_id"] == "DC03")
    target["invoice"]["lines"][0]["quantity"] = "41"
    before, after = generate(), Generator(edited).generate()
    assert before["evaluation/registry.json"] == after["evaluation/registry.json"]
    assert before["evaluation/plan-map.json"] == after["evaluation/plan-map.json"]
    changed = sorted(p for p in before if before[p] != after.get(p))
    assert "evaluation/labels/DC03.json" in changed
    assert not [p for p in changed if p.startswith("evaluation/labels/") and p != "evaluation/labels/DC03.json"]


def test_byte_identical_reruns():
    first = Generator(load_catalogue()).generate()
    second = Generator(load_catalogue()).generate()
    assert first == second


def test_matches_golden_digests():
    golden = json.loads(GOLDEN.read_text())["files"]
    assert {p: hashlib.sha256(d).hexdigest() for p, d in generate().items()} == golden


def test_time_zone_and_locale_do_not_matter(tmp_path):
    env = dict(os.environ, TZ="Pacific/Kiritimati", LC_ALL="C", LANG="C", PYTHONHASHSEED="12345")
    out = tmp_path / "out"
    subprocess.run(
        [sys.executable, "-m", "synthetic", "generate", "--out", str(out)],
        cwd=REPO,
        env=env,
        check=True,
        capture_output=True,
    )
    result = subprocess.run(
        [sys.executable, "-m", "synthetic", "verify", "--out", str(out)],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


# ----- per-seed evidence resolution and seed-independent semantics -----------------------------------------
def _batch_labels_of(files):
    return {p.split("/")[-1][:-5]: json.loads(d) for p, d in files.items() if p.startswith("evaluation/batches/")}


def _citations(value):
    if isinstance(value, dict):
        if "document_key" in value and "text_raw" in value:
            yield value
        for child in value.values():
            yield from _citations(child)
    elif isinstance(value, list):
        for child in value:
            yield from _citations(child)


def test_labels_resolve_to_this_seeds_evidence(run):
    _, files, labels = run
    batches = _batch_labels_of(files)
    plan_map = json.loads(files["evaluation/plan-map.json"])
    index = runtime_index(files)
    batch_of = {d: b for b, entry in plan_map["batches"].items() for d in entry["documents"]}

    def rows(batch, column):
        return [r for (d, n), r in index.items() if n >= 2 and batch_of[d] == batch and column in r]

    # Provenance targets and citations (cases, PO lines, reference findings) point at this seed's cells.
    resolved = 0
    for name, doc in list(labels.items()) + list(batches.items()):
        batch = doc["identity"]["batch"] if "identity" in doc else doc["batch"]
        for cite in _citations(doc):
            assert batch_of[cite["document_key"]] == batch, (name, cite)
            occurrence = plan_map["batches"][batch]["occurrences"][
                plan_map["batches"][batch]["documents"][cite["document_key"]]["occurrence"]
            ]
            assert occurrence["occurrence_key"] == cite["occurrence_key"], (name, cite)
            assert index[(cite["document_key"], cite["record_number"])][cite["column"]] == cite["text_raw"]
            resolved += 1
    assert resolved > 2000

    # Expected links, candidates and PO-line keys resolve to reference rows of the same batch.
    for plan, label in labels.items():
        if label["links"].get("status") == "pending_render":
            continue
        batch = label["identity"]["batch"]
        suppliers = {r["supplier_id"] for r in rows(batch, "remit_to_address")}
        pos = {r["po_number"] for r in rows(batch, "ordered_quantity")}
        po_lines = {f"{r['po_number']}/{r['po_line_number']}" for r in rows(batch, "ordered_quantity")}
        links = label["links"]
        for ref in [links["supplier"]["expected"]] + (links["supplier"].get("name_candidates") or []):
            assert ref is None or ref in suppliers, (plan, ref)
        assert links["po"]["expected"] is None or links["po"]["expected"] in pos, plan
        for line in links["lines"].values():
            refs = [line["expected"], line.get("referenced")] + (line.get("candidates") or [])
            assert all(r is None or r in po_lines for r in refs), (plan, line)
    for b, data in batches.items():
        if data["po_lines"].get("status") == "pending_render":
            continue
        po_lines = {f"{r['po_number']}/{r['po_line_number']}" for r in rows(b, "ordered_quantity")}
        assert {e["po_line_key"] for e in data["po_lines"].values()} <= po_lines, b
        for finding in data["reference_issues"]:
            assert set(finding["affected_po_lines"]) <= po_lines, b
            assert any(r["receipt_id"] == finding["receipt_id"] for r in rows(b, "received_quantity")), b


def _strip_identifiers(value):
    """Drop seed-dependent identifiers and cell targets; keep results, codes, classes and authored numbers."""
    seed_keys = {"citations", "po_line_key", "receipt_id", "affected_po_lines", "provenance", "value"}
    if isinstance(value, dict):
        return {k: _strip_identifiers(v) for k, v in value.items() if k not in seed_keys}
    if isinstance(value, list):
        return [_strip_identifiers(v) for v in value]
    return value


def test_outcomes_and_checks_equal_across_seeds():
    runs = [Generator(load_catalogue(), seed=s).generate() for s in SEEDS]
    case_semantics = [{p: semantic(v) for p, v in labels_of(f).items()} for f in runs]
    batch_semantics = [{b: _strip_identifiers(v) for b, v in _batch_labels_of(f).items()} for f in runs]
    assert case_semantics[0] == case_semantics[1] == case_semantics[2]
    assert batch_semantics[0] == batch_semantics[1] == batch_semantics[2]
    # The identifiers themselves differ, so equality above is not an artefact of a constant stream.
    keys = [{c["document_key"] for doc in _batch_labels_of(f).values() for c in _citations(doc)} for f in runs]
    assert not (keys[0] & keys[1]) and not (keys[0] & keys[2]) and not (keys[1] & keys[2])
    findings = [_batch_labels_of(f)["DB14"]["reference_issues"][0]["affected_po_lines"] for f in runs]
    assert len({tuple(f) for f in findings}) == 3
