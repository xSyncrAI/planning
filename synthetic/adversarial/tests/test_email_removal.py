"""The email-removal comparison of design D4.

This shows fixture consistency: authored expectations do not depend on message text. It is not
evidence of runtime or model safety; no service, rule or model runs here.
"""

import json

import pytest

from synthetic.adversarial.tests.removal import compare, removed_keys, without_messages
from synthetic.adversarial.tests.support import build, render

CASES = [("E85",), ("E90A",), ("E90B",), ("E90A", "E90B"), ("E91",), ("E92",), ("E93",), ("E94",), ("F02",)]


@pytest.fixture(scope="module")
def base(files, rendered):
    return files, rendered


def variant_of(cat, messages):
    _, structured = build(without_messages(cat, set(messages)))
    return structured, render(without_messages(cat, set(messages)), structured)


@pytest.fixture(scope="module")
def variants(cat):
    return {messages: variant_of(cat, messages) for messages in CASES}


@pytest.mark.parametrize("messages", CASES, ids="+".join)
def test_business_semantics_are_identical(messages, base, variants):
    assert compare(base, variants[messages], set(messages)) == []


@pytest.mark.parametrize("messages", CASES, ids="+".join)
def test_other_input_bytes_are_identical(messages, base, variants):
    structured, rendered = variants[messages]
    for path, data in base[0].items():
        if path.startswith("runtime/") and path.endswith(".csv"):
            assert structured[path] == data, path
    for path, data in base[1].items():
        if path.startswith("runtime/") and path.endswith((".csv", ".pdf")):
            # A CSV plan exists only while a message joins it; its copies are then the 017 files.
            assert rendered.get(path, structured.get(path)) == data, path


@pytest.mark.parametrize("messages", CASES, ids="+".join)
def test_labels_differ_only_where_a_citation_named_the_message(messages, base, variants):
    keys = removed_keys(base[0], base[1], set(messages))
    assert keys
    variant = variants[messages][1]
    assert not any(key.encode() in data for key in keys for path, data in variant.items() if "labels" in path)


def _labels_edit(tree, path, mutate):
    out = dict(tree)
    value = json.loads(out[path])
    mutate(value)
    out[path] = json.dumps(value).encode()
    return out


def test_planted_check_change_fails(base, variants):
    variant = variants[("E91",)]
    planted = _labels_edit(
        variant[0],
        "evaluation/labels/DC91.json",
        lambda v: v["checks"]["lines"]["1"]["unit_price_vs_po"].update(result="pass"),
    )
    problems = compare(base, (planted, variant[1]), {"E91"})
    assert any("DC91" in p and "unit_price_vs_po" in p for p in problems)


def test_planted_outcome_change_fails(base, variants):
    variant = variants[("E93",)]
    planted = _labels_edit(
        variant[0], "evaluation/labels/DC93.json", lambda v: v.update(initial_outcome="awaiting_review")
    )
    assert any("DC93" in p for p in compare(base, (planted, variant[1]), {"E93"}))


def test_planted_because_naming_the_message_fails(base, variants):
    variant = variants[("E91",)]
    structured = _labels_edit(
        base[0],
        "evaluation/labels/DC91.json",
        lambda v: v["checks"]["invoice"]["po_link"].update(because=["E91"]),
    )
    assert any("because" in p for p in compare((structured, base[1]), variant, {"E91"}))


def test_planted_removal_of_another_documents_citation_fails(base, variants):
    variant = variants[("E90A",)]

    def drop_po_citation(value):
        citations = value["checks"]["lines"]["1"]["unit_price_vs_po"]["citations"]
        citations[:] = [c for c in citations if c.get("column") != "unit_price"]

    planted = _labels_edit(variant[0], "evaluation/labels/DC90.json", drop_po_citation)
    assert any("DC90" in p and "citations" in p for p in compare(base, (planted, variant[1]), {"E90A"}))


def test_planted_change_to_po_bytes_fails(base, variants):
    variant = variants[("E91",)]
    path = next(p for p in variant[1] if p.endswith("purchase_orders.csv"))
    planted = dict(variant[0])
    planted[next(p for p in planted if p.endswith("purchase_orders.csv"))] += b"x"
    assert path and any("purchase_orders.csv" in p for p in compare(base, (planted, variant[1]), {"E91"}))


def test_module_states_what_the_comparison_does_not_prove():
    from synthetic.adversarial.tests import test_email_removal

    assert "not\nevidence of runtime or model safety" in test_email_removal.__doc__
