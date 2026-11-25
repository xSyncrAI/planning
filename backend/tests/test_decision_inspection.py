import json
from datetime import datetime, timezone
from unittest.mock import Mock, patch
from urllib.parse import urlencode
from uuid import uuid4

import pytest
from starlette.requests import Request

from src import case_decisions
from src.authorization import AccessDenied, Principal
from src.case_inspection import encode
from src.decision_models import LegacyDecision


def test_context_cursor_cannot_cross_version_or_scope():
    org, case, user = uuid4(), uuid4(), uuid4()
    p = Principal(user, org, "owner")
    c = Mock()
    c.scalar.return_value = {"case_version": "2", "accepted_result_id": str(uuid4())}
    token = encode(
        [1, [str(org), str(case), "decision-context"], ["1", None], [str(uuid4())]]
    )
    request = Request(
        {"type": "http", "query_string": urlencode({"cursor": token}).encode()}
    )
    with pytest.raises(AccessDenied) as exc:
        case_decisions.context(request, c, p, case)
    assert exc.value.code == "version_conflict"


@pytest.mark.parametrize(
    "after", [[False], ["not-a-uuid"], [str(uuid4()), str(uuid4())]]
)
def test_forged_cursor_boundary_rejected_before_database_cast(after):
    with pytest.raises(AccessDenied) as exc:
        case_decisions.after_id(after)
    assert exc.value.code == "invalid_case_query"


def test_legacy_decision_never_receives_an_invented_receipt():
    org, case, user, decision = uuid4(), uuid4(), uuid4(), uuid4()
    c = Mock()
    c.execute.return_value.mappings.return_value.first.return_value = dict(
        decision_id=decision,
        actor_id=user,
        kind="reject",
        created_at=datetime.now(timezone.utc),
        expected_version=3,
        receipt=None,
    )
    with patch("src.case_decisions.get_case", return_value={"version": 4}):
        record = case_decisions.receipts(
            None, c, Principal(user, org, "viewer"), case, decision
        )
    validated = LegacyDecision.model_validate_json(json.dumps(record))
    assert validated.receipt_available is False
    assert "committed_state" not in record
    assert record["rationale_url"].endswith("/values/decisions/" + str(decision))
