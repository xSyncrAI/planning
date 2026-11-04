"""Structural separation (design D5): form oracle, exhaustive classification, planted violations.

The real private root is never read. Held-out forms come from building the public tooling in a
temporary folder under fresh disposable seeds, without sealing.
"""

import copy
import tempfile
from pathlib import Path

import pytest

from synthetic.adversarial.tests import separation as sep
from synthetic.adversarial.tests.support import fresh_seed
from synthetic.build import Generator, load_catalogue
from synthetic.build import write_tree as write_017
from synthetic.heldout import seal as sealing
from synthetic.render import build as render_build


@pytest.fixture(scope="module")
def v01():
    generator = Generator(load_catalogue())
    files = generator.generate()
    with tempfile.TemporaryDirectory() as tmp:
        write_017(files, Path(tmp) / "development")
        rendered = render_build.generate(Path(tmp) / "development")
    return generator, files, rendered


@pytest.fixture(scope="module")
def ref(v01):
    return sep.reference(*v01)


@pytest.fixture(scope="module")
def values(generator, files, rendered):
    return sep.inventory(generator, files, rendered)


@pytest.fixture(scope="module")
def heldout_builds():
    dev = sealing.development_reference()
    builds = []
    for _ in range(2):
        with tempfile.TemporaryDirectory() as tmp:
            result = sealing.build(Path(tmp), fresh_seed(), dev)
            builds.append((result["generator"], result["files"], result["rendered"]))
    return builds


def test_v02_has_no_violation(values, ref):
    assert sep.separation_problems(values, ref) == []


def test_every_registry_kind_is_classified(generator):
    assert set(generator.registry) <= set(sep.CLASSES)


def test_unmapped_identity_kind_fails_closed(values, ref):
    planted = {**values, "new_identity": {"x"}}
    assert sep.separation_problems(planted, ref) == ["unmapped identity kind: new_identity"]


# ----- form oracle ------------------------------------------------------------------------------------
def test_v01_produces_only_the_documented_old_forms(v01):
    values = sep.inventory(*v01)
    for kind, form in sep.OLD_FORMS.items():
        assert all(sep.re.fullmatch(form, v) for v in values[kind]), kind


def test_held_out_tooling_produces_only_the_documented_old_forms(heldout_builds):
    for build_ in heldout_builds:
        values = sep.inventory(*build_)
        for kind, form in sep.OLD_FORMS.items():
            assert values[kind] and all(sep.re.fullmatch(form, v) for v in values[kind]), kind


def test_held_out_forms_cannot_match_v02_forms(heldout_builds):
    for build_ in heldout_builds:
        values = sep.inventory(*build_)
        for kind, form in sep.FORMS.items():
            assert not any(sep.re.fullmatch(form, v) for v in values[kind]), kind


def test_held_out_prices_and_dates_stay_on_the_other_side(heldout_builds):
    from decimal import Decimal

    for build_ in heldout_builds:
        values = sep.inventory(*build_)
        assert all(Decimal(p) <= sep.PRICE_BOUND for p in values["unit_price"])
        assert all(d > sep.LATEST_DATE.isoformat() for d in values["date"])


def test_held_out_names_come_from_the_v01_vocabulary(heldout_builds, ref):
    for build_ in heldout_builds:
        values = sep.inventory(*build_)
        assert all(sep._vocabulary_problem("supplier_base", v, ref["vocabulary"]) for v in values["supplier_base"])


def test_v02_values_are_absent_from_a_held_out_build(heldout_builds, values):
    for build_ in heldout_builds:
        other = sep.inventory(*build_)
        for kind in (*sep.FORMS, "supplier_base", "supplier_name", "email_domain", "address", "pricing_event"):
            assert not values[kind] & other[kind], kind


# ----- planted violations: one per design D5 row ---------------------------------------------------------
PLANTS = [
    ("supplier_id", "SUP-123456", "form: supplier_id"),
    ("item_code", "ITM-12345", "form: item_code"),
    ("po_number", "PO-12345", "form: po_number"),
    ("receipt_id", "RCV-12345", "form: receipt_id"),
    ("invoice_number", "INV-123456", "form: invoice_number"),
    ("source_invoice_record_id", "a" * 26, "form: source_invoice_record_id"),
    ("batch_token", "a" * 26, "form: batch_token"),
    ("occurrence_key", "a" * 26, "form: occurrence_key"),
    ("document_key", "a" * 26, "form: document_key"),
    ("render_key", "a" * 26, "form: render_key"),
    ("message_id", "<" + "a" * 16 + "@owner-org.example>", "form: message_id"),
    ("unit_price", "200.00", "signature: unit price not above the held-out bound"),
    ("unpriced_case", "evaluation/labels/DC70.json", "signature: case without a priced line"),
    ("date", "2026-08-01", "date: outside the v0.2 window"),
]


@pytest.mark.parametrize("kind, value, message", PLANTS, ids=[p[0] for p in PLANTS])
def test_planted_violation_names_only_its_class(kind, value, message, values, ref):
    planted = copy.deepcopy(values)
    planted.setdefault(kind, set()).add(value)
    problems = sep.separation_problems(planted, ref)
    assert problems == [message]
    assert value not in " ".join(problems)


@pytest.mark.parametrize(
    "kind, build_value, message",
    [
        ("supplier_base", lambda v: f"{v['adjectives'][0]} {v['nouns'][0]}", "vocabulary: supplier_base"),
        ("supplier_name", lambda v: f"{v['adjectives'][0]} {v['nouns'][0]} Trading Co", "vocabulary: supplier_name"),
        ("email_domain", lambda v: f"{v['adjectives'][0].lower()}-x.example", "vocabulary: email_domain"),
        ("address", lambda v: f"1 {v['streets'][0]}, Nowhere", "vocabulary: address"),
    ],
)
def test_planted_vocabulary_violation_names_only_its_class(kind, build_value, message, values, ref):
    planted = copy.deepcopy(values)
    planted[kind].add(build_value(ref["vocabulary"]))
    assert sep.separation_problems(planted, ref) == [message]


def test_planted_v01_pricing_event_fails(values, ref):
    planted = copy.deepcopy(values)
    planted["pricing_event"].add(next(iter(ref["values"]["pricing_event"])))
    assert sep.separation_problems(planted, ref) == ["overlap with v0.1: pricing_event"]


def test_planted_v01_value_of_the_new_form_fails(values, ref):
    planted = copy.deepcopy(values)
    planted["occurrence_key"].add(next(iter(ref["values"]["occurrence_key"])))
    problems = sep.separation_problems(planted, ref)
    assert "overlap with v0.1: occurrence_key" in problems


def test_form_varying_by_case_fails(values, ref):
    planted = copy.deepcopy(values)
    planted["document_key"].add("a" * 29)
    assert sep.separation_problems(planted, ref) == ["form: document_key"]


def test_identity_form_is_constant_and_non_semantic(values):
    for kind in ("batch_token", "occurrence_key", "document_key", "source_invoice_record_id", "render_key"):
        assert {len(v) for v in values[kind]} == {30}, kind
    assert {len(v.split("-")[1]) for v in values["supplier_id"]} == {8}


def test_public_held_out_bounds_are_as_documented():
    from decimal import Decimal

    from synthetic.heldout import templates

    assert Decimal(templates.RANGES["price_cents"][1] + templates.RANGES["increase_cents"][1]) / 100 == sep.PRICE_BOUND
    earliest = min(start for start, _ in templates.WINDOWS.values())
    assert earliest > sep.LATEST_DATE
