"""Computed families and split locks (design D9), using the 019 computation read-only."""

import json

import pytest

from synthetic.adversarial.tests.families import lock_problems, shared_values
from synthetic.adversarial.tests.support import case_of, edited, labels
from synthetic.adversarial.tests.test_conformance import table
from synthetic.heldout.checks import family_components


@pytest.fixture(scope="module")
def computed(files, generator):
    return family_components(files, generator)


def groups(rows):
    by_family = {}
    for row in rows:
        by_family.setdefault(row["Family"], set()).add(row["ID"])
    return {frozenset(v) for v in by_family.values()}


def test_computed_families_equal_the_manifest(computed):
    planned = groups(table("## 4. Invoice cases", "ID"))
    assert {frozenset(g) for g in computed} == planned
    assert len(computed) == 18


def test_shared_number_across_confirmed_suppliers_is_two_families(computed, files):
    found = labels(files)
    assert found["DC81"]["fields"]["invoice_number"]["value"] == found["DC82"]["fields"]["invoice_number"]["value"]
    assert found["DC81"]["fields"]["supplier_id"]["value"] != found["DC82"]["fields"]["supplier_id"]["value"]
    assert found["DC81"]["identity"]["family"] != found["DC82"]["identity"]["family"]
    assert not any({"DC81", "DC82"} <= set(group) for group in computed)


def test_case_variant_pair_is_one_family_through_its_po_line_not_candidacy(computed, files):
    assert any({"DC83", "DC84"} <= set(group) for group in computed)
    found = labels(files)
    assert found["DC83"]["checks"]["invoice"]["duplicate_detection"]["result"] == "pass"


def test_lookalike_set_is_one_family(computed):
    assert any({"DC94", "DC95", "DC96", "DC97", "DC98", "DC99"} == set(group) for group in computed)


def test_declared_lock_is_exactly_the_shared_value(files, computed):
    controls = json.loads(files["evaluation/adversarial-controls.json"])
    assert lock_problems(labels(files), controls["split_locks"], computed) == []
    assert [lock["id"] for lock in controls["split_locks"]] == ["SL1"]
    assert shared_values(labels(files)) == {frozenset({"DF60", "DF61"}): {"invoice_number"}}


def test_lock_is_not_counted_as_a_family(files):
    dataset = json.loads(files["dataset.json"])
    assert dataset["counts"]["families"] == 18
    assert "SL1" not in {label["identity"]["family"] for label in labels(files).values()}


def test_planted_manifest_family_mismatch_fails(computed):
    rows = [dict(r) for r in table("## 4. Invoice cases", "ID")]
    next(r for r in rows if r["ID"] == "DC82")["Family"] = "DF60"
    assert {frozenset(g) for g in computed} != groups(rows)


def test_planted_undeclared_shared_value_fails(files, computed):
    problems = lock_problems(labels(files), [], computed)
    assert problems == ["undeclared shared value: ['invoice_number']"]


def test_planted_lock_without_a_shared_value_fails(files, computed):
    locks = [
        {"id": "SL1", "families": ["DF60", "DF61"], "class": "invoice_number"},
        {"id": "SL2", "families": ["DF53", "DF54"], "class": "invoice_number"},
    ]
    assert lock_problems(labels(files), locks, computed) == ["lock SL2 has no shared value"]


def test_planted_lock_merged_into_a_family_fails(files):
    merged = [{"DC81", "DC82"}]
    locks = [{"id": "SL1", "families": ["DF60", "DF61"], "class": "invoice_number"}]
    assert lock_problems(labels(files), locks, merged) == ["lock SL1 merged into one family"]


def test_related_supplier_names_would_create_a_family_edge(cat):
    """DC81 and DC82 stay two families only because their suppliers have unrelated base names."""
    from synthetic.adversarial.tests.support import batch_of, build

    def plant(variant):
        suppliers = batch_of(variant, "DB24")["suppliers"]
        suppliers["S81"] = {"name_group": "Gx", "name_form": "Supply Co"}
        suppliers["S82"] = {"name_group": "Gx", "name_form": "Supplies Co"}

    generator, files = build(edited(plant))
    assert any({"DC81", "DC82"} <= set(group) for group in family_components(files, generator))
    assert case_of(cat, "DC81")["family"] != case_of(cat, "DC82")["family"]
