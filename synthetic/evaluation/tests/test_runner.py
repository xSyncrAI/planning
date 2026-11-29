import hashlib
import json

import pytest

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.execution import select_case
from synthetic.evaluation.runner import BatchRunner, OwnerClient, all_items, operational_batch


def test_pagination_cycles_foreign_urls_and_fragment_boundaries():
    class Client:
        def get(self, path):
            return dict(items=[], next_url=path)

    with pytest.raises(EvaluationError, match="pagination_cycle"):
        all_items(Client(), "/api/v1/collection")
    for path in ("https://example.test/api/v1/records", "//foreign/api/v1/records", "/other"):
        with pytest.raises(EvaluationError):
            OwnerClient._path(path)


def test_mapping_uses_document_and_source_identity_not_case_order():
    cases = [
        dict(id="other", document_id="doc", source_record_id="source2"),
        dict(id="correct", document_id="doc", source_record_id="source1"),
    ]
    sources = {"source1": dict(source_key="r1"), "source2": dict(source_key="r2")}
    entry = dict(path="csv", location=dict(document_key="opaque-doc", source_invoice_record_id="r1"))
    assert select_case(entry, cases, {"opaque-doc": "doc"}, sources)["id"] == "correct"
    with pytest.raises(EvaluationError, match="missing_or_ambiguous_case_mapping"):
        select_case(entry, cases + [cases[1]], {"opaque-doc": "doc"}, sources)
    with pytest.raises(EvaluationError):
        select_case(entry, [], {"opaque-doc": "doc"}, sources)


def test_wrong_accepted_request_prevents_any_result_collection():
    class Client:
        def get(self, path):
            return dict(
                id="case",
                organization_id="org",
                batch_id="batch",
                accepted_analysis=dict(request_id="old", current=True),
            )

    runner = BatchRunner(Client(), None, "org", 1)
    with pytest.raises(EvaluationError, match="accepted_run_identity_mismatch"):
        runner.collect(dict(case_id="case", processing="completed", id="new", batch_id="batch"))


def test_operational_broker_checks_digests_and_defers_late_intake(tmp_path):
    root = tmp_path / "runtime-inputs/token"
    (root / "plans").mkdir(parents=True)
    (root / "occurrence").mkdir()
    data = b"operational source"
    file = root / "occurrence/invoice.csv"
    file.write_bytes(data)
    occurrence = dict(
        occurrence_key="occurrence",
        deferred=False,
        files=[
            dict(
                document_key="opaque",
                file_name="invoice.csv",
                media_type="text/csv",
                bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(),
            )
        ],
    )
    plan = dict(occurrences=[occurrence, {**occurrence, "deferred": True}])
    (root / "plans/csv.json").write_text(json.dumps(plan))
    actual = operational_batch(tmp_path, "token", "csv")
    assert len(actual) == 1
    assert set(actual[0]["files"][0]) == {"document_key", "name", "media_type", "data"}
    file.write_bytes(b"tampered")
    with pytest.raises(EvaluationError, match="runtime_file_digest_mismatch"):
        operational_batch(tmp_path, "token", "csv")


def test_recorded_stage_uses_transport_and_registry_identities_separately():
    from synthetic.evaluation.execution import select_stages

    request = dict(id="transport-request", case_id="case", snapshot_id="snapshot", input_revision="1")
    identity = dict(request_id="registry-correlation", case_id="case", snapshot_id="snapshot", input_revision="1")
    matching = dict(extraction_request=dict(operational=True), extraction_result=dict(fields=[]))
    entry = dict(matching_result=dict(identity=identity), matching_request=matching)
    recorded = dict(
        transport_request_id="transport-request", request=dict(snapshot_id="snapshot", entries=[entry]), result={}
    )
    assert select_stages([recorded], request)["matching"]["result"]["identity"]["request_id"] == "registry-correlation"
    with pytest.raises(EvaluationError, match="stage_identity_mismatch"):
        select_stages([recorded], {**request, "snapshot_id": "late-snapshot"})


def test_stored_result_is_not_terminal_until_promotion_and_timing_excludes_collection(monkeypatch):

    class Client:
        calls = 0

        def get(self, path):
            self.calls += 1
            return dict(
                items=[
                    dict(
                        id="request",
                        processing="completed",
                        disposition="stored_unpromoted" if self.calls == 1 else "accepted",
                    )
                ],
                next_cursor=None,
            )

    client = Client()
    runner = BatchRunner(client, None, "org", 1)
    runner.admission_clock["submission"] = 10
    monkeypatch.setattr("time.monotonic", lambda: 12)
    monkeypatch.setattr("time.sleep", lambda _: None)
    receipt = dict(id="submission", batch_id="batch", request_count=1, created_at="2026-01-01T00:00:00Z")
    rows = runner.completed(receipt)
    assert client.calls == 2
    assert rows[0]["terminal_observation_ms"] == 2000
    assert rows[0]["latency_basis"] == "monotonic_observation"
    runner.admission_clock["submission"] = None
    assert runner.completed(receipt)[0]["terminal_observation_ms"] > 60000
    assert runner.completed(receipt)[0]["latency_basis"] == "recovered_wall_observation"


def test_pdf_readiness_waits_for_preparation_without_false_unsupported_failure(tmp_path, monkeypatch):
    import time

    from synthetic.evaluation.private import PrivateStore

    class Client:
        calls = 0
        posts = 0

        def get(self, path):
            if path.endswith("analysis-readiness"):
                self.calls += 1
                if self.calls == 1:
                    return dict(allowed=False, reason_codes=["interpretation_not_ready", "no_supported_invoices"])
                return dict(allowed=True, reason_codes=[], configuration={}, expected_context_generation="1")
            return dict(intakes=[dict(documents=[dict(normalization=dict(state="deferred"))])])

        def post(self, path, body, **kwargs):
            self.posts += 1
            return dict(id="admitted", created_at="2026-11-28T00:00:00Z")

    monkeypatch.setattr(time, "sleep", lambda _: None)
    client = Client()
    runner = BatchRunner(client, PrivateStore(tmp_path / "run", create=True), "org", 1)
    assert runner.start("group", "batch")["id"] == "admitted"
    assert client.calls == 2 and client.posts == 1


def test_failure_latency_requires_admission_and_preserves_monotonic_duration(tmp_path, monkeypatch):
    import time

    from synthetic.evaluation.execution import failure_elapsed_ms
    from synthetic.evaluation.private import PrivateStore

    store = PrivateStore(tmp_path / "run", create=True)
    runner = BatchRunner(None, store, "org", 1)
    assert failure_elapsed_ms(runner, "group") is None
    store.write("checkpoint-group-analysis.json", dict(created_at="2026-11-28T00:00:00Z"))
    runner.admission_clock["group"] = 10
    monkeypatch.setattr(time, "monotonic", lambda: 12.5)
    assert failure_elapsed_ms(runner, "group") == 2500


def test_partial_batch_timeout_retains_completed_requests(monkeypatch):
    import time

    class Client:
        def get(self, path):
            return dict(
                items=[
                    dict(id="done", processing="completed", disposition="accepted"),
                    dict(id="pending", processing="queued", disposition=None),
                ],
                next_cursor=None,
            )

    def deadline(callback, timeout):
        assert callback() is None
        raise EvaluationError("execution_timeout")

    monkeypatch.setattr("synthetic.evaluation.runner.wait_for", deadline)
    monkeypatch.setattr(time, "monotonic", lambda: 12)
    runner = BatchRunner(Client(), None, "org", 1)
    runner.admission_clock["submission"] = 10
    rows = runner.completed(dict(id="submission", batch_id="batch", request_count=2))
    assert rows[0]["processing"] == "completed" and not rows[0].get("censored")
    assert rows[0]["terminal_observation_ms"] == 2000
    assert rows[1]["censored"] and rows[1]["terminal_observation_ms"] == 2000
