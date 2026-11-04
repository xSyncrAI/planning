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


def _run_documents(rendered, batch, run):
    """(token, occurrence key, {message: plan-map document}) for the run's evidence occurrence."""
    entry = json.loads(rendered["evaluation/plan-map.json"])["batches"][batch]
    occurrence = next(o for o in entry["runs"][run]["occurrences"] if any("message" in d for d in o["documents"]))
    documents = {d["message"]: d for d in occurrence["documents"] if "message" in d}
    return entry["token"], occurrence["occurrence_key"], documents


def _swapped_bytes(rendered, run, first, second):
    token, okey, documents = _run_documents(rendered, "DB27", run)
    left = f"runtime/{token}/{okey}/{documents[first]['file_name']}"
    right = f"runtime/{token}/{okey}/{documents[second]['file_name']}"
    assert rendered[left] != rendered[right]
    return {**rendered, left: rendered[right], right: rendered[left]}


def _swap_plan_map_names(rendered, run, first, second):
    def mutate(value):
        for occurrence in value["batches"]["DB27"]["runs"][run]["occurrences"]:
            found = {d.get("message"): d for d in occurrence["documents"]}
            if first in found:
                a, b = found[first], found[second]
                a["file_name"], b["file_name"] = b["file_name"], a["file_name"]

    return _labels_edit(rendered, "evaluation/plan-map.json", mutate)


def _swap_plan_names(rendered, run, first, second):
    token, okey, documents = _run_documents(rendered, "DB27", run)
    keys = {documents[first]["document_key"], documents[second]["document_key"]}

    def mutate(value):
        occurrence = next(o for o in value["occurrences"] if o["occurrence_key"] == okey)
        a, b = (f for f in occurrence["files"] if f["document_key"] in keys)
        a["file_name"], b["file_name"] = b["file_name"], a["file_name"]

    return _labels_edit(rendered, f"runtime/{token}/plans/{run}.json", mutate)


def _message_problems(base, variant, planted, messages):
    """The comparison on a planted rendered tree, after showing that the unplanted one was clean."""
    assert compare(base, variant, messages) == []
    return compare(base, (variant[0], planted), messages)


@pytest.mark.parametrize("run", ["csv", "pdf"])
def test_positional_rename_keeps_each_documents_bytes(run, base, variants):
    """E90B moves from message-2 to message-1 and still holds the bytes of the same document."""
    _, _, before = _run_documents(base[1], "DB27", run)
    token, okey, after = _run_documents(variants[("E90A",)][1], "DB27", run)
    assert before["E90B"]["file_name"] == "message-2.eml" and after["E90B"]["file_name"] == "message-1.eml"
    assert before["E90B"]["document_key"] == after["E90B"]["document_key"]
    base_token, base_okey, _ = _run_documents(base[1], "DB27", run)
    moved = variants[("E90A",)][1][f"runtime/{token}/{okey}/message-1.eml"]
    assert moved == base[1][f"runtime/{base_token}/{base_okey}/message-2.eml"]


@pytest.mark.parametrize("run", ["csv", "pdf"])
def test_planted_swap_of_retained_message_bytes_fails(run, base, variants):
    variant = variants[("E90A",)]
    planted = _swapped_bytes(variant[1], run, "E90B", "E91")
    problems = _message_problems(base, variant, planted, {"E90A"})
    named = {_run_documents(variant[1], "DB27", run)[2][m]["document_key"] for m in ("E90B", "E91")}
    assert sum("bytes differ" in p for p in problems) == 2
    assert all(any(key in p and f"/{run}/" in p and "bytes differ" in p for p in problems) for key in named)


def test_planted_swap_fails_when_no_name_shifted(base, variants):
    """E91 and E92 precede E93, so they keep their names, and only their bytes are exchanged."""
    variant = variants[("E93",)]
    planted = _swapped_bytes(variant[1], "csv", "E91", "E92")
    assert any("bytes differ" in p for p in _message_problems(base, variant, planted, {"E93"}))


def test_planted_swap_of_plan_map_names_fails(base, variants):
    variant = variants[("E90A",)]
    planted = _swap_plan_map_names(variant[1], "csv", "E90B", "E91")
    assert any(
        "expected message-" in p or "plan names" in p for p in _message_problems(base, variant, planted, {"E90A"})
    )


def test_planted_swap_of_plan_names_fails(base, variants):
    variant = variants[("E90A",)]
    planted = _swap_plan_names(variant[1], "csv", "E90B", "E91")
    assert any("plan names" in p for p in _message_problems(base, variant, planted, {"E90A"}))


def test_planted_consistent_swap_of_names_and_bytes_fails(base, variants):
    """Bytes follow their document here, so only the order of the renumbering exposes the swap."""
    variant = variants[("E90A",)]
    planted = _swap_plan_names(variant[1], "csv", "E90B", "E91")
    planted = _swap_plan_map_names(planted, "csv", "E90B", "E91")
    planted = _swapped_bytes(planted, "csv", "E90B", "E91")
    problems = _message_problems(base, variant, planted, {"E90A"})
    assert problems and all("bytes differ" not in p for p in problems)
    assert sum("expected message-" in p for p in problems) == 2


def test_planted_unmapped_message_file_fails(base, variants):
    variant = variants[("E90A",)]
    token, okey, _ = _run_documents(variant[1], "DB27", "csv")
    planted = {**variant[1], f"runtime/{token}/{okey}/message-99.eml": b"unmapped"}
    assert any("not in the plan map" in p for p in _message_problems(base, variant, planted, {"E90A"}))


def test_planted_missing_retained_message_file_fails(base, variants):
    variant = variants[("E90A",)]
    token, okey, documents = _run_documents(variant[1], "DB27", "csv")
    planted = dict(variant[1])
    del planted[f"runtime/{token}/{okey}/{documents['E91']['file_name']}"]
    assert any("does not exist" in p for p in _message_problems(base, variant, planted, {"E90A"}))


def test_variant_that_keeps_the_message_fails(base):
    problems = compare(base, base, {"E91"})
    assert any("not an expected retained document" in p for p in problems)
    assert any("still names a removed message" in p for p in problems)


LEDGER = "evaluation/ledger.json"
DC90_LABEL = "evaluation/labels/DC90.json"
DC91_LABEL = "evaluation/labels/DC91.json"
DC91_POINTER = "/checks/lines/1/unit_price_vs_po/citations/2"
DC90_POINTER = "/checks/lines/1/unit_price_vs_po/citations/{}"


def _ledger(rendered):
    return json.loads(rendered[LEDGER])["entries"]


def _ledger_edit(rendered, mutate):
    return _labels_edit(rendered, LEDGER, lambda value: mutate(value["entries"]))


def _entry(entries, source, pointer):
    return next(e for e in entries if e["source"] == source and e["pointer"] == pointer)


def test_ledger_loses_only_the_attributable_entry(base, variants):
    before, after = _ledger(base[1]), _ledger(variants[("E91",)][1])
    assert [e for e in before if e["source"] != DC91_LABEL or e["pointer"] != DC91_POINTER] == after
    assert len(after) == len(before) - 1


def test_ledger_shift_is_only_the_justified_one(base, variants):
    """Removing E90A moves E90B's citation from index 3 to 2 of the same list, and nothing else moves."""
    before, after = _ledger(base[1]), _ledger(variants[("E90A",)][1])
    expected = [e for e in before if (e["source"], e["pointer"]) != (DC90_LABEL, DC90_POINTER.format(2))]
    _entry(expected, DC90_LABEL, DC90_POINTER.format(3))["pointer"] = DC90_POINTER.format(2)
    assert after == expected


def test_ledger_of_a_message_without_a_citation_is_unchanged(base, variants):
    for messages in (("E93",), ("F02",)):
        assert _ledger(variants[messages][1]) == _ledger(base[1])


def test_ledger_loses_both_citations_when_both_messages_go(base, variants):
    entries = _ledger(variants[("E90A", "E90B")][1])
    assert not [e for e in entries if e["source"] == DC90_LABEL and "/citations/" in e["pointer"]]
    assert _entry(entries, DC90_LABEL, "/provenance_status/pdf_real")


@pytest.mark.parametrize(
    "source, pointer, wrong",
    [
        (DC91_LABEL, DC91_POINTER, "evaluation/labels/csv/DC92.json"),
        (DC91_LABEL, DC91_POINTER, "evaluation/labels/csv/DC99.json"),
        (DC91_LABEL, "/provenance_status/pdf_real", "evaluation/labels/pdf_real/DC92.json"),
    ],
    ids=["citation-other-label", "citation-absent-file", "provenance-other-label"],
)
def test_planted_corrupt_completed_in_fails(source, pointer, wrong, base, variants):
    variant = variants[("E90A",)]
    planted = _ledger_edit(variant[1], lambda entries: _entry(entries, source, pointer).update(completed_in=wrong))
    problems = _message_problems(base, variant, planted, {"E90A"})
    assert any(LEDGER in p and "completed_in" in p for p in problems)


def test_planted_deletion_of_an_unrelated_citation_entry_fails(base, variants):
    variant = variants[("E90A",)]
    planted = _ledger_edit(variant[1], lambda entries: entries.remove(_entry(entries, DC91_LABEL, DC91_POINTER)))
    problems = _message_problems(base, variant, planted, {"E90A"})
    assert any(DC91_LABEL in p and "expected entry is missing" in p for p in problems)
    assert any(DC91_LABEL in p and "not listed" in p for p in problems)


def test_planted_misdirected_source_of_an_unrelated_citation_entry_fails(base, variants):
    variant = variants[("E90A",)]
    other = "evaluation/labels/DC92.json"
    planted = _ledger_edit(variant[1], lambda entries: _entry(entries, DC91_LABEL, DC91_POINTER).update(source=other))
    problems = _message_problems(base, variant, planted, {"E90A"})
    assert any(DC91_LABEL in p and "expected entry is missing" in p for p in problems)
    assert any(other in p and "more than once" in p for p in problems)


def test_planted_resolution_change_fails(base, variants):
    variant = variants[("E90A",)]
    planted = _ledger_edit(
        variant[1], lambda entries: _entry(entries, DC91_LABEL, DC91_POINTER).update(resolution="absent")
    )
    assert any("resolution" in p for p in _message_problems(base, variant, planted, {"E90A"}))


def test_planted_missing_index_shift_fails(base, variants):
    variant = variants[("E90A",)]
    planted = _ledger_edit(
        variant[1],
        lambda entries: _entry(entries, DC90_LABEL, DC90_POINTER.format(2)).update(pointer=DC90_POINTER.format(3)),
    )
    assert any("expected entry is missing" in p for p in _message_problems(base, variant, planted, {"E90A"}))


def test_planted_unjustified_index_shift_fails(base, variants):
    variant = variants[("E90A",)]
    planted = _ledger_edit(
        variant[1],
        lambda entries: _entry(entries, DC91_LABEL, DC91_POINTER).update(pointer=DC91_POINTER[:-1] + "1"),
    )
    assert any(DC91_LABEL in p and "expected entry" in p for p in _message_problems(base, variant, planted, {"E90A"}))


def test_planted_stale_attributable_entry_fails(base, variants):
    variant = variants[("E91",)]
    stale = _entry(_ledger(base[1]), DC91_LABEL, DC91_POINTER)
    planted = _ledger_edit(variant[1], lambda entries: entries.append(stale))
    assert any("unexpected entry" in p for p in _message_problems(base, variant, planted, {"E91"}))


def test_planted_reordered_ledger_fails(base, variants):
    variant = variants[("E90A",)]
    planted = _ledger_edit(variant[1], lambda entries: entries.reverse())
    assert any("out of order" in p for p in _message_problems(base, variant, planted, {"E90A"}))


def test_planted_ledger_count_mismatch_fails(base, variants):
    variant = variants[("E90A",)]
    planted = _labels_edit(variant[1], "render-dataset.json", lambda v: v["counts"].update(ledger_entries=1))
    assert any("counts 1 entries" in p for p in _message_problems(base, variant, planted, {"E90A"}))


def test_module_states_what_the_comparison_does_not_prove():
    from synthetic.adversarial.tests import test_email_removal

    assert "not\nevidence of runtime or model safety" in test_email_removal.__doc__
