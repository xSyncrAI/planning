"""Decision validation and retries cannot silently broaden issue scope."""

import json
from pathlib import Path
from uuid import uuid4

import pytest

from src.decision_models import BODY_LIMIT, parse_command


def command(**changes):
    return (
        dict(
            kind="resolve",
            expected_case_version="1",
            idempotency_key="decision-1",
            rationale="Verified synthetic authorization.",
            authority_basis="owner: synthetic review",
            scopes=[dict(issue_id=str(uuid4()), observation_id=str(uuid4()))],
            provenance_ids=[],
        )
        | changes
    )


def parse(value):
    return parse_command(json.dumps(value).encode())


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": "resolve", "scopes": []},
        {"kind": "approve"},
        {"expected_case_version": "0"},
        {"expected_case_version": "9223372036854775808"},
        {"expected_case_version": 1},
        {"rationale": " " * 12},
        {"rationale": "too short"},
        {"authority_basis": "  "},
        {"actor_id": str(uuid4())},
        {"idempotency_key": "invalid key"},
        {"provenance_ids": [str(uuid4())] * 2},
    ],
)
def test_reject_invalid_commands(changes):
    with pytest.raises(ValueError):
        parse(command(**changes))


def test_case_wide_rejection_and_local_request():
    with pytest.raises(ValueError):
        parse(command(kind="reject"))
    assert parse(command(kind="reject", scopes=[])).kind == "reject"
    assert parse(command(kind="request_more", scopes=[])).scopes == []


def test_duplicate_scope_and_unknown_scope_member():
    value = command()
    with pytest.raises(ValueError):
        parse(value | {"scopes": value["scopes"] * 2})
    value["scopes"][0]["outcome"] = "pass"
    with pytest.raises(ValueError):
        parse(value)


def test_canonical_replay_and_changed_payload():
    value = command()
    value["scopes"] += command()["scopes"]
    value["provenance_ids"] = [str(uuid4()), str(uuid4())]
    a = parse(value)
    b = parse(
        value
        | {
            "scopes": value["scopes"][::-1],
            "provenance_ids": value["provenance_ids"][::-1],
        }
    )
    assert a.fingerprint() == b.fingerprint()
    assert (
        a.fingerprint()
        != parse(value | {"rationale": "Different authorization."}).fingerprint()
    )


def test_json_and_size_boundaries():
    with pytest.raises(ValueError):
        parse_command(b'{"kind":"reject","kind":"resolve"}')
    with pytest.raises(ValueError):
        parse_command(b" " * (BODY_LIMIT + 1))
    for field, size in (
        ("rationale", 4097),
        ("authority_basis", 4097),
        ("idempotency_key", 129),
    ):
        with pytest.raises(ValueError):
            parse(command(**{field: "x" * size}))


def test_executable_contract_examples():
    values = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "contracts/examples/case-decisions.json"
        ).read_text()
    )
    assert set(values) == {"resolve", "reject", "request_more"}
    for kind, value in values.items():
        assert parse(value).kind == kind
