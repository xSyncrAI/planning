"""Spool completeness and Linux adapter process integration."""

import io
import json
import sys
import tempfile

import pytest

from src.normalization_parser import items, parse
from src.structured_evidence import AdapterFailure


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"{}\n",
        b"null\n",
        b"{\n",
        b'{"type":"complete","items":1}\n',
        b'{"type":"complete","items":0}\ntrailing',
    ],
)
def test_invalid_or_truncated_spool_never_completes(data):
    with pytest.raises(AdapterFailure):
        list(items(io.BytesIO(data)))


def test_terminal_error_after_partial_output_is_not_completion():
    with pytest.raises(AdapterFailure, match="invalid_mapping"):
        list(items(io.BytesIO(b'{"type":"error","reason":"invalid_mapping"}\n')))


@pytest.mark.skipif(sys.platform != "linux", reason="Linux isolation required")
@pytest.mark.parametrize(
    "profile,data,kind",
    [
        (
            "csv",
            b"supplier_id,supplier_name,email_domain,remit_to_address\nS1,Sample,,\n",
            "supplier",
        ),
        ("eml", b"Subject: Synthetic\nContent-Type: text/plain\n\nBody", "email"),
    ],
)
def test_actual_isolated_adapter(profile, data, kind):
    with tempfile.TemporaryFile() as source:
        source.write(data)
        source.seek(0)
        with parse(source, profile) as spool:
            output = list(items(spool))
    assert len(output) == 1
    assert output[0]["kind"] == kind


@pytest.mark.skipif(sys.platform != "linux", reason="Linux isolation required")
def test_actual_mapping_failure():
    with tempfile.TemporaryFile() as source:
        source.write(b"unknown,header\n1,2\n")
        source.seek(0)
        with (
            pytest.raises(AdapterFailure, match="invalid_mapping"),
            parse(source, "csv"),
        ):
            raise AssertionError("invalid mapping exposed a spool")


@pytest.mark.skipif(sys.platform != "linux", reason="Linux isolation required")
def test_parent_deadline_reaps_owned_process(tmp_path, monkeypatch):
    import src.normalization_parser as runner

    child = tmp_path / "hung.py"
    child.write_text("import time\ntime.sleep(60)\n")
    monkeypatch.setattr(runner, "CHILD", child)
    with tempfile.TemporaryFile() as source:
        with (
            pytest.raises(AdapterFailure, match="normalization_resource_limit"),
            parse(source, "csv", timeout=0.05),
        ):
            raise AssertionError("hung child yielded")


def test_complete_marker_requires_exact_count():
    spool = io.BytesIO(json.dumps(dict(type="complete", items=0)).encode() + b"\n")
    assert list(items(spool)) == []
