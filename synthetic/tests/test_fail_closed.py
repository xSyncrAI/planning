"""Labels fail closed: missing, unknown or out-of-inventory observations stop generation."""

import copy
import json

import pytest

from synthetic.build import CATALOGUE, CatalogueError, Generator, load_catalogue
from synthetic.writers import load_json


@pytest.fixture(scope="module")
def base():
    return load_catalogue()


def mutated(base, change):
    catalogue = copy.deepcopy(base)
    change(catalogue)
    return catalogue


def batch(catalogue, name):
    return next(b for b in catalogue["batches"] if b["batch"] == name)


def case(catalogue, plan):
    return next(c for b in catalogue["batches"] for c in b["cases"] if c["plan_id"] == plan)


def expect_failure(catalogue, fragment):
    with pytest.raises(CatalogueError, match=fragment):
        Generator(catalogue).generate()


def test_template_cannot_omit_an_inventory_check(base):
    def change(c):
        c["templates"]["line_pass"].pop("po_line_link")

    expect_failure(mutated(base, change), "does not list exactly the inventory")


def test_missing_line_observation_fails(base):
    def change(c):
        case(c, "DC13")["checks"]["lines"].pop("2")

    expect_failure(mutated(base, change), "line observations")


def test_unknown_template_fails(base):
    def change(c):
        case(c, "DC01")["checks"]["invoice"]["template"] = "invoice_everything_passes"

    expect_failure(mutated(base, change), "unknown template")


def test_override_outside_inventory_fails(base):
    def change(c):
        case(c, "DC01")["checks"]["invoice"]["set"] = {"input_validation": "pass"}

    expect_failure(mutated(base, change), "outside the inventory")


def test_observation_without_result_fails(base):
    def change(c):
        case(c, "DC03")["checks"]["lines"]["1"]["set"]["unit_price_vs_po"] = {"code": "price_mismatch"}

    expect_failure(mutated(base, change), "explicit result")


def test_unable_needs_because_and_contract_code(base):
    def change(c):
        case(c, "DC06")["checks"]["lines"]["1"]["set"]["line_arithmetic"] = {"result": "unable_to_evaluate"}

    expect_failure(mutated(base, change), "because")

    def invented(c):
        case(c, "DC06")["checks"]["lines"]["1"]["set"]["line_arithmetic"] = {
            "result": "unable_to_evaluate",
            "code": "quantity_unknown",
            "because": ["quantity"],
        }

    expect_failure(mutated(base, invented), "not a contract-named unable code")


def test_missing_po_line_entry_fails(base):
    def change(c):
        batch(c, "DB1")["po_lines"].pop("P13/2")

    expect_failure(mutated(base, change), "PO-line observations missing")


def test_participant_needs_both_results(base):
    def change(c):
        batch(c, "DB1")["po_lines"]["P01/1"]["participants"][0]["results"].pop("po_quantity_ceiling")

    expect_failure(mutated(base, change), "needs results for both checks")


def test_completed_non_constructed_amount_needs_authored_expectation(base):
    def change(c):
        case(c, "DC46")["checks"]["lines"]["1"]["set"].pop("line_arithmetic")

    expect_failure(mutated(base, change), "authored expected_line_amount")


def test_duplicate_failure_needs_candidates(base):
    def change(c):
        case(c, "DC08")["checks"]["invoice"]["set"]["duplicate_detection"].pop("candidates")

    expect_failure(mutated(base, change), "authored candidates")


def test_disagreeing_rows_need_authored_field_label(base):
    def change(c):
        case(c, "DC60").pop("field_labels")

    expect_failure(mutated(base, change), "rows disagree on invoice_date")


def test_raw_cell_needs_class_and_codes(base):
    def change(c):
        case(c, "DC66")["invoice"]["lines"][0]["quantity"] = "1,000"

    expect_failure(mutated(base, change), "use a raw cell")


def test_held_out_entries_are_rejected(tmp_path):
    for path in CATALOGUE.glob("*.json"):
        (tmp_path / path.name).write_text(path.read_text())
    target = tmp_path / "DB01.json"
    data = load_json(target)
    data["cases"][0]["scenario"] = "copied from H01"
    target.write_text(json.dumps(data))
    with pytest.raises(CatalogueError, match="held-out identifier"):
        load_catalogue(tmp_path)


def test_floats_are_rejected(tmp_path):
    target = tmp_path / "x.json"
    target.write_text('{"quantity": 40.5}')
    with pytest.raises(ValueError, match="Float literal"):
        load_json(target)


def test_unknown_case_field_rejected(base):
    def change(c):
        case(c, "DC01")["expected_answer"] = "auto_cleared"

    expect_failure(mutated(base, change), "unknown fields")


# ----- batch reference findings (DC35 key conflict, DC63 relationship conflict) -----
def reference_issue(catalogue, name):
    (issue,) = batch(catalogue, name)["reference_issues"]
    return issue


@pytest.mark.parametrize(
    "name,field,value,fragment",
    [
        ("DB14", "cases", [], "affected cases"),
        ("DB20", "cases", ["DC63", "DC60"], "affected cases"),
        ("DB14", "po_lines", [], "affected PO lines"),
        ("DB20", "po_lines", ["P63/1", "P60/1"], "affected PO lines"),
        ("DB14", "blocked_checks", [], "blocked_checks"),
        ("DB14", "blocked_checks", ["receipt_coverage", "po_quantity_ceiling"], "must be unable_to_evaluate"),
        ("DB14", "conflicting_columns", ["unit"], "differ exactly on the declared columns"),
        ("DB20", "conflicting_columns", ["supplier_id", "unit"], "disagree exactly on the declared columns"),
        ("DB20", "code", "reference_key_conflict", "at least two rows"),
        ("DB14", "code", "reference_mismatch", "unknown reference issue code"),
    ],
)
def test_reference_finding_must_match_evidence_and_labels(base, name, field, value, fragment):
    def change(c):
        reference_issue(c, name)[field] = value

    expect_failure(mutated(base, change), fragment)


@pytest.mark.parametrize("field", ["po_lines", "cases", "blocked_checks", "conflicting_columns"])
def test_reference_finding_requires_affected_scope(base, field):
    def change(c):
        reference_issue(c, "DB20").pop(field)

    expect_failure(mutated(base, change), "missing fields")


def test_blocked_check_cannot_be_labeled_completed_for_a_case(base):
    def change(c):
        (part,) = batch(c, "DB20")["po_lines"]["P63/1"]["participants"]
        part["results"]["receipt_coverage"] = "pass"

    expect_failure(mutated(base, change), "DC63 receipt_coverage on P63/1 must be unable_to_evaluate")


def test_conflicting_receipt_cannot_contribute(base):
    def change(c):
        batch(c, "DB14")["po_lines"]["P35/1"]["contributing_receipts"] = ["R35/1"]

    expect_failure(mutated(base, change), "conflicting receipt row counted as contributing")
