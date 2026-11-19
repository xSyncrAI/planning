import pytest

from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.explanation import ExplanationRunner, validate_result
from src.workflows.explanation_facts import TITLES, defaults, sentence
from tests.explanation.helpers import request
from tests.matching.helpers import PO, RECEIPT
from tests.reconciliation.helpers import batch, invoice


@pytest.mark.parametrize(
    "req",
    [
        batch(),
        batch([invoice(quantity="")]),
        batch([invoice(unit="BOX")]),
        batch([invoice(currency="EUR")]),
        batch(complete=False),
        batch(pos=[], receipts=[]),
        batch([invoice(line_amount="21", invoice_total="21")]),
    ],
)
def test_catalogue_and_uncertainty(req):
    r = ExplanationRunner()(request(req))
    assert len(r.findings) == len(r.reconciliation.checks)
    assert r.citation_index == r.reconciliation.provenance
    assert r.selected_ids == defaults(r.findings)
    assert all(
        f.check.id in r.selected_ids for f in r.findings if f.check.result != "pass"
    )
    if r.reconciliation.blockers:
        assert r.notices
    assert all(
        f.sentence in r.sentences for f in r.findings if f.check.id in r.selected_ids
    )
    assert not r.production_eligible and not r.attempts
    assert r.model_version is r.prompt_version is None
    if any(f.check.result == "unable_to_evaluate" for f in r.findings):
        assert any("could not be evaluated" in s for s in r.sentences)
    if any(f.check.issue_category == "unsupported" for f in r.findings):
        assert any("unsupported by the current rules" in s for s in r.sentences)


def test_all_templates_and_versions():
    check = request().reconciliation_result.checks[0]
    for typ in TITLES:
        for result in ("pass", "fail", "unable_to_evaluate"):
            rendered = sentence(
                check.model_copy(update={"check_type": typ, "result": result})
            )
            assert TITLES[typ] in rendered
    with pytest.raises(ValueError):
        sentence(check.model_copy(update={"check_type": "new_check"}))


def test_shared_shortfall_and_duplicate():
    req = batch(
        [
            invoice(quantity="40", line_amount="400", invoice_total="400"),
            invoice(
                quantity="40",
                line_amount="400",
                invoice_total="400",
                invoice_number="INV-2",
            ),
        ],
        pos=[{**PO, "ordered_quantity": "100"}],
        receipts=[{**RECEIPT, "received_quantity": "50"}],
    )
    r = ExplanationRunner()(request(req))
    fs = [f for f in r.findings if f.check.check_type == "receipt_coverage"]
    assert len(fs) == 1
    f = fs[0]
    assert f.check.compared["shortfall"] == "30"
    assert "confirmed demand: 80" in f.sentence and "limit: 50" in f.sentence
    assert "shortfall: 30" in f.sentence and "One shared finding" in f.sentence
    assert len(f.check.participants) == 2
    assert all(f.check.id in ids for ids in r.case_findings.values())
    dup = ExplanationRunner()(request(batch([invoice(), invoice()])))
    assert any("Possible duplicate candidates" in s for s in dup.sentences)


def test_final_mutations_rejected():
    req = request(batch([invoice(quantity="")]))
    r = ExplanationRunner()(req)
    first = r.findings[0]
    changes = [
        {"sentences": ("Invoice approved",)},
        {"selected_ids": ()},
        {"case_findings": {}},
        {"notices": ()},
        {
            "findings": (
                first.model_copy(
                    update={"sentence": "Wrong meaning with real reference"}
                ),
                *r.findings[1:],
            )
        },
        {
            "findings": (
                first.model_copy(
                    update={
                        "check": first.check.model_copy(
                            update={"compared": {"value": "99"}}
                        )
                    }
                ),
                *r.findings[1:],
            )
        },
        {"citation_index": ()},
        {"findings": (*r.findings, first)},
    ]
    for change in changes:
        with pytest.raises(ValueError):
            validate_result(
                r.model_copy(update=change), req.reconciliation_result, Budget()
            )


def test_correction_original_lineage():
    from src.contracts.extraction import Correction
    from src.workflows.extraction import ExtractionRunner
    from src.workflows.matching import MatchingRunner
    from tests.extraction.helpers import uid

    req = batch([invoice(quantity="40.0001")])
    entry = req.entries[0]
    m = entry.matching_request
    field = next(
        f for f in m.extraction_result.fields if f.field_path.endswith(".quantity")
    )
    i = m.context.identity
    correction = Correction(
        correction_id=uid("correct"),
        organization_id=i.organization_id,
        case_id=i.case_id,
        input_revision=i.input_revision,
        field_path=field.field_path,
        replacement_raw="2",
        actor_id=uid("actor"),
        authority_reference="local:review",
        recorded_at="2026-11-18T00:00:00Z",
    )
    er = m.extraction_request.model_copy(update={"corrections": (correction,)})
    m = m.model_copy(
        update={"extraction_request": er, "extraction_result": ExtractionRunner()(er)}
    )
    entry = entry.model_copy(
        update={"matching_request": m, "matching_result": MatchingRunner()(m)}
    )
    r = ExplanationRunner()(request(req.model_copy(update={"entries": (entry,)})))
    assert any(
        p.kind == "correction" and p.authority_id == correction.correction_id
        for p in r.citation_index
    )
    original = next(
        f
        for f in r.reconciliation.registry[0].extraction.fields
        if f.field_path == field.field_path
    )
    assert original.original.raw == "40.0001" and original.value == "2"


def test_catalogue_limit(monkeypatch):
    import src.workflows.explanation_facts as facts

    monkeypatch.setattr(facts, "MAX_FINDINGS", 1)
    with pytest.raises(ProcessingFailure):
        ExplanationRunner()(request())


def test_rejected_duplicate_counterpart_is_retained():
    from tests.reconciliation.test_rules import rejection

    req = batch([invoice(), invoice()], rejections={1: rejection()})
    r = ExplanationRunner()(request(req))
    rejected = next(e for e in r.reconciliation.registry if e.rejection is not None)
    assert any(
        rejected.identity.case_id in f.check.compared.get("candidate_case_ids", "")
        for f in r.findings
        if f.check.check_type == "duplicate_detection"
    )
    assert any("Possible duplicate candidates" in text for text in r.sentences)
