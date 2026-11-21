"""Full v3 pipeline/proxy/broker tests with offline SDK and fenced store doubles."""

import asyncio
import copy
import json
import time
from uuid import uuid4

import httpx
import pytest
from openai import AsyncOpenAI

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v3 import BusinessSubmissionV3, MatchingConfiguration
from src.matching_broker import MatchingBroker
from src.matching_proxy import MatchingProxy
from src.matching_session import RecordedInvestigator
from src.workflows.business_pipeline import BusinessPipeline
from tests.extraction.helpers import HEADER, LINE
from tests.integration.helpers import envelope
from tests.matching.test_agent import function, message, response
from tests.test_matching_contracts import live_config


class Ledger:
    def __init__(self):
        self.records = {}
        self.live = True
        self.reservations = 0

    def matching(self, fn, job, **args):
        if not self.live:
            return {"error": "lost_lease"} if fn == "matching_claim" else False
        if fn == "matching_claim":
            row = self.records.setdefault(
                args["case"],
                dict(investigation_id=str(uuid4()), state="running", calls=[]),
            )
            return copy.deepcopy(row)
        row = next(
            r
            for r in self.records.values()
            if r["investigation_id"] == args["investigation"]
        )
        if fn == "matching_reserve":
            if args["ordinal"] != len(row["calls"]) + 1 or self.reservations >= 6:
                return False
            self.reservations += 1
            row["calls"].append(
                dict(ordinal=args["ordinal"], reserved_usd=args["cost"], record=None)
            )
            return True
        if fn == "matching_record":
            row["calls"][args["ordinal"] - 1]["record"] = json.loads(args["record"])
            return True
        if fn == "matching_complete":
            row["result"] = json.loads(args["result"])
            return True
        raise AssertionError(fn)


def request(ambiguous=True, prompt_version="matching-prompt-v1"):
    old = envelope(
        invoice=[{**HEADER, **LINE, **({"supplier_id": "ALIAS"} if ambiguous else {})}]
    )
    value = old.model_dump(mode="json")
    config = MatchingConfiguration.model_validate_json(
        canonical(dict(live_config(), prompt_version=prompt_version))
    )
    value.update(
        transport_version="durable-business-v3",
        mapping_version="application-source-v3",
        graph_version="business-pipeline-v2",
    )
    value["request"]["configuration"]["matching"] = config.model_dump(mode="json")
    value["request_fingerprint"] = fingerprint(value["request"])
    return BusinessSubmissionV3.model_validate_json(canonical(value))


def final(summary, target=None, ids=None):
    return dict(
        decisions=[
            dict(
                relation=r["relation"],
                source=r["source_id"],
                target_id=target if r["relation"] == "supplier" else None,
                disposition="suggestion"
                if target and r["relation"] == "supplier"
                else "abstention",
                citation_ids=ids if target and r["relation"] == "supplier" else [],
                hypothesis="possible_supplier_alias"
                if target and r["relation"] == "supplier"
                else "insufficient_evidence",
                uncertainty="unconfirmed"
                if target and r["relation"] == "supplier"
                else "insufficient_evidence",
            )
            for r in summary["unresolved"]
        ]
    )


async def execute(req, ledger, handler, **kwargs):
    async with AsyncOpenAI(
        api_key="offline-key",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    ) as client:
        broker = MatchingBroker(
            req,
            ledger,
            {},
            deadline=time.monotonic() + 180,
            api_key="offline-key",
            allowed_models=["test-model"],
            client=client,
            **kwargs,
        )
        proxy = MatchingProxy(exchange=broker.handle)
        result = await BusinessPipeline(investigator=proxy).run(req)
        replay = await BusinessPipeline(
            investigator=RecordedInvestigator(
                result.investigations, result.provider_attempts
            )
        ).run(req)
        assert replay == result
        return result, broker


@pytest.mark.parametrize("prompt_version", ["matching-prompt-v1", "matching-prompt-v2"])
def test_full_proxy_broker_pipeline_suggestion_and_cached_zero_call_replay(
    prompt_version,
):
    req = request(prompt_version=prompt_version)
    ledger = Ledger()
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        summary = json.loads(body["input"][0]["content"])
        number = len(calls)
        args = dict(relation="supplier", source_id="invoice")
        if number == 1:
            output = [function("list_match_candidates", args, "list-1")]
        elif number == 2:
            candidate = json.loads(body["input"][-1]["output"])["candidate_ids"][0]
            output = [
                function(
                    "inspect_candidate_evidence",
                    dict(**args, candidate_id=candidate),
                    "inspect-1",
                )
            ]
        else:
            detail = json.loads(body["input"][-1]["output"])
            output = [
                message(
                    final(
                        summary,
                        detail["candidate_id"],
                        [
                            next(
                                k
                                for k, c in summary["source_evidence"].items()
                                if c["location"].get("column") == "supplier_name"
                            ),
                            next(
                                k
                                for k, c in detail["evidence"].items()
                                if c["location"].get("column") == "supplier_name"
                            ),
                        ],
                    )
                )
            ]
        return httpx.Response(200, json=response(output))

    result, broker = asyncio.run(execute(req, ledger, handler))
    assert result.provider_attempts == 3 and broker.dispatches == 3
    assert result.investigations[0].state == "suggested"
    assert result.blockers[req.request.case_id]
    assert ledger.reservations == 3
    cached, _ = asyncio.run(
        execute(
            req, ledger, lambda _: pytest.fail("cached investigation called provider")
        )
    )
    assert (
        cached.provider_attempts == 0 and cached.investigations == result.investigations
    )
    assert cached.checks == result.checks


def test_exact_control_never_creates_reservations_or_provider_calls():
    req = request(False)
    ledger = Ledger()
    result, _ = asyncio.run(
        execute(req, ledger, lambda _: pytest.fail("exact match provider call"))
    )
    assert result.investigations[0].state == "not_needed"
    assert result.provider_attempts == 0 and ledger.reservations == 0


def test_provider_outage_retains_deterministic_review_with_actual_call_records():
    req = request()
    ledger = Ledger()

    def handler(_):
        return httpx.Response(503, json={"error": {"message": "offline unavailable"}})

    result, _ = asyncio.run(execute(req, ledger, handler))
    record = result.investigations[0]
    assert (
        record.state == "failed"
        and record.failure_code == "matching_provider_unavailable"
    )
    assert [c.outcome for c in record.calls] == ["server", "server"]
    assert result.provider_attempts == 2 and result.blockers[req.request.case_id]


def test_unconfigured_broker_is_truthful_and_does_not_dispatch():
    req = request()
    ledger = Ledger()

    async def run():
        broker = MatchingBroker(req, ledger, {}, deadline=time.monotonic() + 180)
        return await BusinessPipeline(investigator=MatchingProxy(broker.handle)).run(
            req
        )

    result = asyncio.run(run())
    assert result.investigations[0].state == "unavailable"
    assert result.provider_attempts == 0 and ledger.reservations == 0


def test_indeterminate_reserved_call_is_reused_as_failure_without_dispatch():
    req = request()
    ledger = Ledger()
    case = req.context.registry[0]["case_id"]
    ledger.records[case] = dict(
        investigation_id=str(uuid4()),
        state="indeterminate",
        calls=[dict(ordinal=1, reserved_usd="0.01024", record=None)],
    )
    result, _ = asyncio.run(
        execute(req, ledger, lambda _: pytest.fail("indeterminate redispatch"))
    )
    record = result.investigations[0]
    assert record.state == "failed" and record.failure_code == "matching_indeterminate"
    assert record.calls[0].outcome == "indeterminate"
    assert result.provider_attempts == 0


def test_actual_worker_subprocess_uses_broker_and_replay_without_child_credentials(
    monkeypatch,
):
    import sys
    from pathlib import Path

    from src.durable_worker import Worker

    req = request(False)

    class Store(Ledger):
        def __init__(self):
            super().__init__()
            self.result = None
            self.errors = []

        def fenced(self, function, job, **kwargs):
            if function == "finish":
                self.result = json.loads(kwargs["result"])
            if function == "fail":
                self.errors.append(kwargs["error"])
            return True

        def matching_heartbeat(self, _):
            pass

    store = Store()
    root = str(Path(__file__).resolve().parents[2])
    bootstrap = (
        "import sys,os;sys.path.insert(0,"
        + repr(root)
        + ");assert 'OPENAI_API_KEY' not in os.environ;"
        "assert 'SYNCRAI_WORKFLOW_DATABASE_FILE' not in os.environ;"
        "from src.durable_child import main;"
        "from src.workflows.business_pipeline import BusinessPipeline;"
        "from src.matching_proxy import MatchingProxy;"
        "raise SystemExit(main(runner=BusinessPipeline(investigator=MatchingProxy())))"
    )
    monkeypatch.setenv("OPENAI_API_KEY", "offline-secret-canary")
    monkeypatch.setenv("SYNCRAI_WORKFLOW_DATABASE_FILE", "private-database-canary")
    worker = Worker(
        store,
        command=[sys.executable, "-I", "-c", bootstrap],
        business_enabled=True,
        matching_enabled=True,
        heartbeat_seconds=0.05,
        deadline_seconds=30,
    )
    asyncio.run(
        worker.execute(
            dict(
                id=uuid4(),
                lease_token=uuid4(),
                lease_generation=1,
                input_payload=req.model_dump(mode="json"),
            )
        )
    )
    assert not store.errors, store.errors
    assert store.result is not None
    assert store.result["investigations"][0]["state"] == "not_needed"
    assert "offline-secret-canary" not in canonical(store.result)
    assert "private-database-canary" not in canonical(store.result)


def test_broker_rejects_foreign_protocol_and_changed_provider_context():
    req = request()
    ledger = Ledger()

    async def run():
        broker = MatchingBroker(
            req,
            ledger,
            {},
            deadline=time.monotonic() + 180,
            api_key="offline-key",
            allowed_models=["test-model"],
        )
        for invalid_message in (
            {"kind": "execute_sql"},
            {"kind": "matching_complete"},
            {
                "kind": "matching_begin",
                "case_id": str(uuid4()),
                "view_fingerprint": "0" * 64,
            },
        ):
            with pytest.raises(ValueError):
                await broker.handle(invalid_message)
        tools = await broker.view(req.context.registry[0]["case_id"])
        await broker.handle(
            dict(
                kind="matching_begin",
                case_id=tools.identity.case_id,
                view_fingerprint=tools.fingerprint,
            )
        )
        with pytest.raises(ValueError, match="context_mismatch"):
            await broker.handle(
                dict(
                    kind="matching_call",
                    case_id=tools.identity.case_id,
                    history=[dict(role="user", content="foreign context")],
                    ordinal=1,
                    timeout_seconds=30,
                )
            )
        assert ledger.reservations == 0

    asyncio.run(run())
