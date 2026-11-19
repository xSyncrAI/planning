import json
from uuid import uuid4

import pytest

from src.correction_models import BODY_LIMIT, parse_command


def payload(**changes):
    result = dict(
        expected_case_version="1",
        idempotency_key="correction-1",
        rationale="Verified synthetic invoice",
        fields=[
            dict(
                field="po_number",
                replacement_raw="PO-1045",
                citation_ids=[str(uuid4())],
            )
        ],
    )
    result.update(changes)
    return result


def parse(value):
    return parse_command(json.dumps(value).encode())


@pytest.mark.parametrize(
    "field,raw,expected",
    [
        ("quantity", "40.0000", "40"),
        ("unit_price", "1.1234", "1.1234"),
        ("line_amount", "0.00", "0"),
        ("po_line_number", "2", 2),
        ("quantity", None, None),
    ],
)
def test_exact_replacements(field, raw, expected):
    value = payload(
        fields=[
            dict(
                line_id=str(uuid4()),
                field=field,
                replacement_raw=raw,
                citation_ids=[str(uuid4())],
            )
        ]
    )
    command = parse(value)
    assert command.fields[0].effective()[0] == expected
    assert command.fields[0].replacement_raw == raw


@pytest.mark.parametrize(
    "field,raw",
    [
        ("quantity", "40.0001"),
        ("quantity", "0"),
        ("quantity", "-1"),
        ("quantity", "1e2"),
        ("quantity", "1000000000000"),
        ("unit_price", "0.12345"),
        ("line_amount", "1.001"),
        ("line_number", "01"),
        ("unit", "UNKNOWN"),
        ("quantity", "NaN"),
    ],
)
def test_invalid_exact_values(field, raw):
    with pytest.raises(ValueError):
        parse(
            payload(
                fields=[
                    dict(
                        line_id=str(uuid4()),
                        field=field,
                        replacement_raw=raw,
                        citation_ids=[str(uuid4())],
                    )
                ]
            )
        )


@pytest.mark.parametrize(
    "field,raw",
    [
        ("currency", "EUR"),
        ("invoice_date", "2026-02-30"),
        ("version", "2"),
        ("po_number", ""),
        ("supplier_name", "bad\x00name"),
    ],
)
def test_invalid_header_or_structural_fields(field, raw):
    with pytest.raises(ValueError):
        parse(
            payload(
                fields=[
                    dict(field=field, replacement_raw=raw, citation_ids=[str(uuid4())])
                ]
            )
        )


def test_duplicate_and_empty_commands():
    value = payload()
    value["fields"] *= 2
    with pytest.raises(ValueError):
        parse(value)
    with pytest.raises(ValueError):
        parse(payload(fields=[]))
    with pytest.raises(ValueError):
        parse(payload(expected_case_version=1))
    with pytest.raises(ValueError):
        parse(payload(expected_case_version="9223372036854775808"))
    with pytest.raises(ValueError):
        parse(payload(actor_id=str(uuid4())))


def test_duplicate_json_members_and_body_limit():
    with pytest.raises(ValueError):
        parse_command(b'{"fields":[],"fields":[]}')
    with pytest.raises(ValueError):
        parse_command(b" " * (BODY_LIMIT + 1))
    with pytest.raises(ValueError):
        parse_command(b'{"value":NaN}')


def test_link_scope_and_singleton_conflict():
    link = dict(
        action="confirm",
        relation="po",
        target_id=str(uuid4()),
        citation_ids=[str(uuid4())],
    )
    assert parse(payload(fields=[], links=[link])).links[0].relation == "po"
    with pytest.raises(ValueError):
        parse(payload(fields=[], links=[link, {**link, "target_id": str(uuid4())}]))
    with pytest.raises(ValueError):
        parse(payload(fields=[], links=[{**link, "relation": "po_line"}]))
    with pytest.raises(ValueError):
        parse(payload(fields=[], links=[{**link, "action": "remove"}]))
