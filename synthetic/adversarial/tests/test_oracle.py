"""Independent oracle under the committed seed, disposable seeds, and planted errors."""

import pytest

from synthetic.adversarial.tests.oracle import oracle_problems
from synthetic.adversarial.tests.support import batch_of, build, case_of, edited, fresh_seed


def test_labels_agree_with_generated_rows(files):
    assert oracle_problems(files) == []


@pytest.mark.parametrize("_round", range(4))
def test_labels_agree_under_fresh_disposable_seeds(_round, cat):
    _, files = build(cat, seed=fresh_seed())
    assert oracle_problems(files) == []


@pytest.mark.parametrize(
    "plant, case",
    [
        (lambda c: case_of(c, "DC70")["metrics"]["1"].update(price_variance="401"), "DC70"),
        (lambda c: case_of(c, "DC70")["metrics"]["2"].update(unsupported_quantity_value="1"), "DC70"),
        (
            lambda c: case_of(c, "DC70")["checks"]["invoice"]["set"]["invoice_total_arithmetic"].update(
                expected_total="14601.00"
            ),
            "DC70",
        ),
        (
            lambda c: batch_of(c, "DB22")["po_lines"]["P74/1"]["metrics"].update(coverage_shortfall_quantity="11"),
            "DC74",
        ),
        (lambda c: batch_of(c, "DB22")["po_lines"]["P74/1"]["receipt_coverage"].update(limit="80"), "DC74"),
        (lambda c: batch_of(c, "DB22")["po_lines"]["P75/1"]["receipt_coverage"].update(limit="45"), "DC75"),
        (lambda c: case_of(c, "DC72").update(initial_outcome="awaiting_review"), "DC72"),
        (lambda c: case_of(c, "DC74").update(initial_outcome="auto_cleared"), "DC74"),
        (lambda c: case_of(c, "DC79")["issues"].clear(), "DC79"),
        (
            lambda c: case_of(c, "DC81")["checks"]["invoice"].update(
                set={
                    "duplicate_detection": {
                        "result": "fail",
                        "code": "possible_duplicate",
                        "category": "business",
                        "candidates": ["DC82"],
                    }
                }
            ),
            "DC81",
        ),
        (lambda c: case_of(c, "DC87")["links"]["lines"]["1"].update(candidates=["P87A/1"]), "DC87"),
        (lambda c: batch_of(c, "DB26")["po_lines"]["P87B/1"]["receipt_coverage"].update(potential_demand="60"), "DC89"),
    ],
)
def test_planted_wrong_figure_fails_and_names_the_case(plant, case):
    _, files = build(edited(plant))
    problems = oracle_problems(files)
    assert any(case in problem for problem in problems), problems


def test_oracle_imports_no_label_code():
    import ast
    from pathlib import Path

    import synthetic.adversarial.tests.oracle as module

    tree = ast.parse(Path(module.__file__).read_text())
    imported = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module} | {
        alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names
    }
    assert not imported & {"synthetic.build", "synthetic.contract", "synthetic.render.build"}
