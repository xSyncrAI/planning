import pytest

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.actions import ActionRunner
from synthetic.evaluation.private import PrivateStore
from synthetic.evaluation.runner import BatchRunner


def test_uncertain_decision_retry_preserves_exact_version_and_before_state(tmp_path):
    class Client:
        def __init__(self):
            self.version, self.commands = "1", []

        def get(self, path):
            if path.endswith("decision-context"):
                return dict(case_version=self.version, next_cursor=None, items=[])
            return dict(version=self.version, batch_id="batch")

        def post(self, path, data, **kwargs):
            self.commands.append(data)
            self.version = "2"
            if len(self.commands) == 1:
                raise EvaluationError("uncertain_write")
            return dict(decision_id="actual")

    client = Client()
    runner = ActionRunner(BatchRunner(client, PrivateStore(tmp_path / "run", create=True), "org", 1))
    with pytest.raises(EvaluationError, match="uncertain_write"):
        runner.execute("case", "opaque", "reject", {}, ["case", "peer"])
    result = runner.execute("case", "opaque", "reject", {}, ["case", "peer"])
    assert client.commands[0] == client.commands[1]
    assert client.commands[1]["expected_case_version"] == "1"
    assert result["before"]["peer"]["version"] == "1"
    assert result["after"]["peer"]["version"] == "2"
    assert not client.commands[0]["scopes"]


def test_resolve_uses_only_selected_eligible_issue(tmp_path):
    class Client:
        def get(self, path):
            if path.endswith("decision-context"):
                return dict(
                    case_version="7",
                    next_cursor=None,
                    items=[
                        dict(
                            check_type="unit_price_vs_po",
                            eligible=True,
                            resolved=False,
                            issue_id="price",
                            observation_id="p",
                        ),
                        dict(
                            check_type="receipt_coverage",
                            eligible=True,
                            resolved=False,
                            issue_id="quantity",
                            observation_id="q",
                        ),
                    ],
                )
            return dict(version="7", batch_id="batch")

        def post(self, path, data, **kwargs):
            return data

    runner = ActionRunner(BatchRunner(Client(), PrivateStore(tmp_path / "run", create=True), "org", 1))
    command = runner.command("case", "opaque", "resolve_issue", dict(code="price_mismatch"))
    assert command["scopes"] == [dict(issue_id="price", observation_id="p")]
