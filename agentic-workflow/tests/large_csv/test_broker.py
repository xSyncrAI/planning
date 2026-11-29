import asyncio
import json
import time
from uuid import uuid4

import httpx
import pytest
from openai import AsyncOpenAI

from src.contracts.business_transport import canonical
from src.contracts.business_v3 import BusinessConfigurationV3, MatchingConfiguration
from src.csv_matching_broker import CsvMatchingBroker
from src.large_csv_store import plan
from src.matching_proxy import MatchingProxy
from src.workflows.business_budget import Budget
from src.workflows.csv_mapping import stage_evidence
from src.workflows.csv_stages import CsvStageSession, csv_tools
from tests.large_csv.fixtures import evidence, parent_snapshot
from tests.matching.test_agent import function, message, response
from tests.matching.test_broker import Ledger, final


def parent(
    count=4, ambiguous=True, *, prompt_version="matching-prompt-v1", case_requests=2
):
    source = evidence(count=count, ambiguous=ambiguous)
    cfg = source.configuration.model_dump(mode="json")
    cfg["matching"] = MatchingConfiguration.model_validate_json(
        canonical(
            dict(
                mode="openai",
                model="test-model",
                prompt_version=prompt_version,
                authorized_run_id=str(uuid4()),
                run_requests=48,
                run_spend_usd="2",
                batch_spend_usd="2",
                input_usd_per_million="0.25",
                output_usd_per_million="1",
                limits=dict(case_requests=case_requests, batch_requests=6),
            )
        )
    ).model_dump(mode="json")
    source = source.model_copy(
        update={
            "configuration": BusinessConfigurationV3.model_validate_json(canonical(cfg))
        }
    )
    return parent_snapshot(source)


def test_compact_stage_uses_actual_sdk_protocol_and_replays_without_new_calls():
    snapshot = parent()
    mapping, source = stage_evidence(snapshot)
    session = CsvStageSession(source)
    case = source.members[0].identity.case_id
    _, _, tasks = plan(snapshot)
    task = next(task for task in tasks if case in {str(c) for c in task.case_ids})
    job = dict(
        id=uuid4(),
        lease_token=uuid4(),
        lease_generation=1,
        input_payload=task.model_dump(mode="json"),
    )
    ledger = Ledger()
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        summary = json.loads(body["input"][0]["content"])
        return httpx.Response(200, json=response([message(final(summary))]))

    async def execute():
        async with AsyncOpenAI(
            api_key="offline-key",
            max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        ) as client:
            for iteration in range(2):
                broker = CsvMatchingBroker(
                    mapping.case_envelope(case),
                    session,
                    ledger,
                    job,
                    deadline=time.monotonic() + 180,
                    api_key="offline-key",
                    allowed_models=["test-model"],
                    client=client,
                )
                proxy = MatchingProxy(exchange=broker.handle)
                request = session.request(case)
                extracted = session.extract(request)
                tools = csv_tools(session, request, extracted)
                budget = Budget()
                budget.provider_limit = 6
                record = await proxy(tools, mapping.case_envelope(case), budget)
                assert record.state == "abstained"
                observation = session.observe(case, investigation=record)
                session.verify(observation, envelope=mapping.case_envelope(case))
                assert broker.dispatches == (1 if iteration == 0 else 0)

    asyncio.run(execute())
    assert len(calls) == 1 and ledger.reservations == 1


@pytest.mark.parametrize("prompt_version", ["matching-prompt-v1", "matching-prompt-v2"])
def test_multiturn_tool_audit_uses_fresh_views_and_cached_replay(prompt_version):
    snapshot = parent(prompt_version=prompt_version, case_requests=4)
    mapping, source = stage_evidence(snapshot)
    session = CsvStageSession(source)
    case = source.members[0].identity.case_id
    _, _, tasks = plan(snapshot)
    task = next(t for t in tasks if case in {str(c) for c in t.case_ids})
    job = dict(
        id=uuid4(),
        lease_token=uuid4(),
        lease_generation=1,
        input_payload=task.model_dump(mode="json"),
    )
    ledger, calls = Ledger(), []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        args = dict(relation="supplier", source_id="invoice")
        if len(calls) == 1:
            output = [function("list_match_candidates", args, "list-1")]
        elif len(calls) == 2:
            candidate = json.loads(body["input"][-1]["output"])["candidate_ids"][0]
            output = [
                function(
                    "inspect_candidate_evidence",
                    dict(**args, candidate_id=candidate),
                    "inspect-1",
                )
            ]
        else:
            output = [message(final(json.loads(body["input"][0]["content"])))]
        return httpx.Response(200, json=response(output))

    async def execute():
        async with AsyncOpenAI(
            api_key="offline-key",
            max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        ) as client:
            for iteration in range(2):
                broker = CsvMatchingBroker(
                    mapping.case_envelope(case),
                    session,
                    ledger,
                    job,
                    deadline=time.monotonic() + 180,
                    api_key="offline-key",
                    allowed_models=["test-model"],
                    client=client,
                )
                request = session.request(case)
                tools = csv_tools(session, request, session.extract(request))
                budget = Budget()
                budget.provider_limit = 6
                record = await MatchingProxy(exchange=broker.handle)(
                    tools, mapping.case_envelope(case), budget
                )
                assert record.state == "abstained"
                assert len(record.calls) == 3 and len(record.tools) == 2
                session.verify(
                    session.observe(case, investigation=record),
                    envelope=mapping.case_envelope(case),
                )
                assert broker.dispatches == (3 if iteration == 0 else 0)

    asyncio.run(execute())
    assert len(calls) == 3 and ledger.reservations == 3


def test_exact_cases_need_no_provider_and_foreign_task_case_is_denied():
    snapshot = parent(4, ambiguous=False)
    mapping, source = stage_evidence(snapshot)
    session = CsvStageSession(source)
    _, _, tasks = plan(snapshot)
    task = tasks[0]
    case = str(task.case_ids[0])
    job = dict(input_payload=task.model_dump(mode="json"))
    broker = CsvMatchingBroker(
        mapping.case_envelope(case),
        session,
        Ledger(),
        job,
        deadline=time.monotonic() + 180,
        api_key="offline-key",
        allowed_models=["test-model"],
    )

    async def execute():
        tools = await broker.view(case)
        assert not tools.relations
        reply = await broker.begin(
            dict(
                kind="matching_begin", case_id=case, view_fingerprint=tools.fingerprint
            )
        )
        assert reply["record"]["state"] == "not_needed" and broker.dispatches == 0
        foreign = str(next(c for t in tasks[1:] for c in t.case_ids))
        try:
            await broker.view(foreign)
        except ValueError as exc:
            assert str(exc) == "csv_foreign_task_case"
        else:
            raise AssertionError("foreign task case accepted")

    asyncio.run(execute())


def test_large_ambiguous_provider_view_keeps_its_existing_capacity_bound():
    from src.matching_session import nonparticipating

    snapshot = parent(100)
    mapping, source = stage_evidence(snapshot)
    session = CsvStageSession(source)
    case = next(
        m.identity.case_id for m in source.members if m.invoice_group == "SIR-1"
    )
    request = session.request(case)
    tools = csv_tools(session, request, session.extract(request))
    assert tools.failure == "matching_provider_input_capacity_exceeded"
    record = nonparticipating(tools, mapping.case_envelope(case), failure=tools.failure)
    assert record.state == "unavailable" and not record.calls
    assert record.failure_code == "matching_provider_input_capacity_exceeded"
    observation = session.observe(case, investigation=record)
    session.verify(observation, envelope=mapping.case_envelope(case))
    assert observation.matching.blockers
