"""Pagination and metadata are hostile-input boundaries."""

from datetime import datetime, timezone
from uuid import uuid4

import pytest
from starlette.requests import Request

from src.authorization import AccessDenied
from src.intake_provenance import (
    PAGE_BYTES,
    encode,
    parameters,
    response,
    safe_metadata,
)


def request(query):
    return Request(dict(type="http", query_string=query.encode(), headers=[]))


def test_cursor_roundtrip_and_scope():
    org, resource = uuid4(), uuid4()
    point = [datetime.now(timezone.utc).isoformat(), str(uuid4())]
    value = dict(
        scope=["provenance", str(org), str(resource)],
        upper=point,
        last=point,
        offset=16384,
    )
    assert parameters(
        request("cursor=" + encode(value)), "provenance", org, resource
    ) == (50, value)
    for invalid in (
        dict(value, last=None),
        dict(value, offset=-1),
        dict(value, upper=[point[0].replace("+00:00", "Z"), point[1]]),
    ):
        with pytest.raises(AccessDenied) as exc:
            parameters(
                request("cursor=" + encode(invalid)), "provenance", org, resource
            )
        assert exc.value.status == 422
    for query in (
        "limit=0",
        "limit=101",
        "limit=a",
        "limit=1&limit=2",
        "cursor=!",
        "cursor=" + encode(dict(value, scope=["audit", str(org), str(resource)])),
    ):
        with pytest.raises(AccessDenied) as exc:
            parameters(request(query), "provenance", org, resource)
        assert exc.value.status == 422


@pytest.mark.parametrize(
    "name,value",
    [
        ("reason", "password=secret"),
        ("reason", {"secret": "value"}),
        ("file_count", "secret"),
        ("document_id", "secret"),
        ("claim_token", -1),
        ("claim_token", True),
    ],
)
def test_legacy_metadata_value_filter(name, value):
    assert not safe_metadata(name, value)


def test_unicode_serialized_response_bound():
    result = response(dict(text="😀" * 16000))
    assert len(result.body) < PAGE_BYTES
    assert result.headers["cache-control"] == "no-store"
    with pytest.raises(ValueError):
        response(dict(text="😀" * PAGE_BYTES))
