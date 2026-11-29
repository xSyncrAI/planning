"""Independent action-state assertions from the frozen authored action table."""

import re

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.scoring import outcome_correctness


def expected_state(step):
    text = step["Expected state"]
    outcome_pattern = r"`(auto_cleared|awaiting_review|human_resolved|rejected|pending)`"
    first = re.search(outcome_pattern, text)
    if "no current outcome" in text and (first is None or text.index("stale") < first.start()):
        return "stale"
    text = re.sub(r"\bnot\s+" + outcome_pattern, "", text)
    found = set(re.findall(r"`(auto_cleared|awaiting_review|human_resolved|rejected|pending)`", text))
    if len(found) != 1:
        raise EvaluationError("ambiguous_action_state_oracle")
    return next(iter(found))


def state_name(detail):
    state = detail["state"]
    if state["analysis_freshness"] == "stale" and state["current_outcome"] is None:
        return "stale"
    return state["current_outcome"]


def assess_action(step, operation, target_key, case_ids, initial_outcomes, expected, observed):
    expected = dict(expected)
    if operation in {"reject", "correct_field", "confirm_supplier"}:
        for key in expected:
            if expected[key] != "rejected":
                expected[key] = "stale"
    expected[target_key] = expected_state(step)
    if set(observed["after"]) != set(case_ids.values()):
        raise EvaluationError("action_population_mismatch")
    actual = {key: state_name(observed["after"][cid]) for key, cid in case_ids.items()}
    if set(actual) != set(expected):
        raise EvaluationError("action_population_mismatch")
    violations = []
    for key, value in expected.items():
        if value == "stale":
            detail = observed["after"][case_ids[key]]
            if detail["state"]["can_close"] or detail["state"]["last_accepted_outcome"] != initial_outcomes[key]:
                violations.append(key)
    return dict(
        expected=expected,
        actual=actual,
        correctness=outcome_correctness(expected, actual),
        stale_authority_violations=violations,
    )
