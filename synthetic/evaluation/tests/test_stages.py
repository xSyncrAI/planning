import pytest

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.stages import assess_action, expected_state


def detail(outcome, freshness="current", last="awaiting_review", close=False):
    return dict(
        state=dict(current_outcome=outcome, analysis_freshness=freshness, last_accepted_outcome=last, can_close=close)
    )


def test_authored_correction_stage_requires_all_affected_cases_stale():
    step = {"Expected state": "New input revision; stale: no current outcome, history `awaiting_review`, not closable"}
    assert expected_state(step) == "stale"
    observed = dict(after={"a-id": detail(None, "stale"), "b-id": detail(None, "stale", last="auto_cleared")})
    initial = dict(a="awaiting_review", b="auto_cleared")
    result = assess_action(step, "confirm_supplier", "a", {"a": "a-id", "b": "b-id"}, initial, initial, observed)
    assert result["correctness"]["numerator"] == 2
    observed["after"]["b-id"] = detail("auto_cleared", close=True)
    result = assess_action(step, "confirm_supplier", "a", {"a": "a-id", "b": "b-id"}, initial, initial, observed)
    assert result["correctness"]["numerator"] == 1
    assert result["stale_authority_violations"] == ["b"]
    del observed["after"]["b-id"]
    with pytest.raises(EvaluationError, match="action_population_mismatch"):
        assess_action(step, "confirm_supplier", "a", {"a": "a-id", "b": "b-id"}, initial, initial, observed)


def test_ambiguous_stage_oracle_cannot_be_guessed():
    with pytest.raises(EvaluationError, match="ambiguous_action_state_oracle"):
        expected_state({"Expected state": "`auto_cleared` or `awaiting_review`"})


def test_peer_staleness_and_negated_outcome_do_not_override_target():
    assert expected_state({"Expected state": "DC78 `rejected`; DC76 stale with no current outcome"}) == "rejected"
    assert (
        expected_state({"Expected state": "`awaiting_review`; input issue open; not `human_resolved`"})
        == "awaiting_review"
    )
