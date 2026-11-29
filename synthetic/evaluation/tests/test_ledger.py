from concurrent.futures import ThreadPoolExecutor

import pytest

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.ledger import Ledger
from synthetic.evaluation.preparation import digest
from synthetic.evaluation.private import PrivateStore


def ledger(tmp_path, configuration):
    configuration["spend_ceiling_usd"] = "0.3"
    configuration["providers"][0]["reserve_per_attempt_usd"] = "0.1"
    frozen = dict(config=configuration, plan=dict(executions=[dict(execution_id="one"), dict(execution_id="two")]))
    frozen["freeze_digest"] = digest(frozen)
    store = PrivateStore(tmp_path / "run", create=True)
    return Ledger(store, frozen), store, frozen


def test_crash_reservation_survives_and_duplicate_is_not_dispatchable(tmp_path, configuration):
    book, store, frozen = ledger(tmp_path, configuration)
    assert book.reserve("one", "extraction", 1)
    reopened = Ledger(store, frozen)
    assert not reopened.reserve("one", "extraction", 1)
    assert reopened.reserve("one", "extraction", 2)
    assert reopened.reserve("two", "extraction", 1)
    with pytest.raises(EvaluationError, match="evaluation_budget_exhausted"):
        reopened.reserve("two", "extraction", 2)
    assert len(reopened.snapshot()["executions"]) == 2
    assert len(reopened.snapshot()["reservations"]) == 3


def test_concurrent_reservation_and_immutable_terminal_state(tmp_path, configuration):
    book, _, _ = ledger(tmp_path, configuration)
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(lambda _: book.reserve("one", "extraction", 1), range(2))) == [False, True]
    assert book.observe("one", "completed", {"run_id": "actual"})
    assert not book.observe("one", "completed", {"run_id": "actual"})
    with pytest.raises(EvaluationError, match="conflicting_observation"):
        book.observe("one", "abstained", {})
    with pytest.raises(EvaluationError, match="execution_already_terminal"):
        book.reserve("one", "matching", 1)
    book.observe("two", "abstained", {"reason": "budget"})
    assert all(e["state"] != "pending" for e in book.snapshot()["executions"])


def test_invalid_attempts_and_foreign_execution_are_rejected(tmp_path, configuration):
    book, _, _ = ledger(tmp_path, configuration)
    for args in [
        ("foreign", "extraction", 1),
        ("one", "extraction", 3),
        ("one", "extraction", 2),
        ("one", "unknown", 1),
        ("one", "extraction", True),
    ]:
        with pytest.raises(EvaluationError):
            book.reserve(*args)
