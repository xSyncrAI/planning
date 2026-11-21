"""Real SDK over a mock HTTP transport; no credentials or paid provider calls."""

import asyncio
import json

import httpx
import pytest
from openai import AsyncOpenAI

from src.contracts.business_transport import canonical
from src.contracts.business_v3 import MatchingConfiguration
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.matching_provider import MatchingAgent, OpenAIMatchingTransport
from tests.matching.test_tools import tools
from tests.test_matching_contracts import live_config


def response(output, *, usage=None, model="test-model", status="completed"):
    return dict(
        id="resp_test",
        created_at=0,
        object="response",
        model=model,
        status=status,
        output=output,
        usage=usage or dict(input_tokens=100, output_tokens=50, total_tokens=150),
    )


def function(name, args, call_id):
    return dict(
        type="function_call",
        id="fc_" + call_id,
        call_id=call_id,
        name=name,
        arguments=canonical(args),
        status="completed",
    )


def message(value):
    return dict(
        id="msg_test",
        type="message",
        role="assistant",
        status="completed",
        content=[dict(type="output_text", text=canonical(value), annotations=[])],
    )


async def run(handler, tool=None, selection=None):
    tool = tool or (await asyncio.to_thread(tools))[0]
    records = []
    reservations = []
    requests = []

    async def reserve(ordinal, cost):
        reservations.append((ordinal, cost))
        return ordinal

    async def commit(reservation, record):
        records.append(record)

    def wrapped(request):
        assert request.headers["authorization"] == "Bearer offline-test-secret"
        body = json.loads(request.content)
        assert "offline-test-secret" not in canonical(body)
        assert body["store"] is False and body["parallel_tool_calls"] is False
        assert body["text"]["format"]["strict"]
        assert all(
            t["strict"] and t["parameters"]["additionalProperties"] is False
            for t in body["tools"]
        )
        requests.append(body)
        return handler(body, len(requests), tool)

    async def no_sleep(_):
        pass

    async with AsyncOpenAI(
        api_key="offline-test-secret",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(wrapped)),
    ) as client:
        transport = OpenAIMatchingTransport(
            "offline-test-secret", ["test-model"], reserve, commit, client=client
        )
        agent = MatchingAgent(transport)
        budget = Budget(sleep=no_sleep, jitter=lambda: 0)
        config = MatchingConfiguration.model_validate_json(
            canonical(selection or live_config())
        )
        budget.provider_limit = config.limits.batch_requests
        try:
            decisions = await agent.run(tool, config, budget)
            return decisions, records, reservations, requests, budget
        except Exception as exc:
            exc.records = records
            exc.reservations = reservations
            exc.requests = requests
            raise


def final_abstentions(tool):
    return dict(
        decisions=[
            dict(
                relation=r,
                source=s,
                target_id=None,
                disposition="abstention",
                citation_ids=[],
                hypothesis="insufficient_evidence",
                uncertainty="insufficient_evidence",
            )
            for r, s in tool.relations
        ]
    )


def test_model_selects_both_tools_then_returns_cited_suggestion():
    def handler(body, number, tool):
        args = dict(relation="supplier", source_id="invoice")
        if number == 1:
            output = [function("list_match_candidates", args, "list-1")]
        elif number == 2:
            ids = json.loads(body["input"][-1]["output"])["candidate_ids"]
            output = [
                function(
                    "inspect_candidate_evidence",
                    dict(**args, candidate_id=ids[0]),
                    "inspect-1",
                )
            ]
        else:
            detail = json.loads(body["input"][-1]["output"])
            final = final_abstentions(tool)
            chosen = next(d for d in final["decisions"] if d["relation"] == "supplier")
            chosen.update(
                target_id=detail["candidate_id"],
                disposition="suggestion",
                hypothesis="possible_supplier_alias",
                uncertainty="unconfirmed",
                citation_ids=[
                    next(
                        k
                        for k, c in tool.source.items()
                        if c["location"].get("column") == "supplier_name"
                    ),
                    next(
                        k
                        for k, c in detail["evidence"].items()
                        if c["location"].get("column") == "supplier_name"
                    ),
                ],
            )
            output = [message(final)]
        return httpx.Response(200, json=response(output))

    decisions, records, reservations, requests, budget = asyncio.run(run(handler))
    assert any(d.disposition == "suggestion" for d in decisions)
    assert (
        len(records) == len(reservations) == len(requests) == budget.live_attempts == 3
    )
    assert all(r.outcome == "completed" for r in records)
    assert all("offline-test-secret" not in r.model_dump_json() for r in records)


def test_genuine_abstention_and_exact_control():
    def handler(body, number, tool):
        return httpx.Response(200, json=response([message(final_abstentions(tool))]))

    result = asyncio.run(run(handler))
    assert all(d.disposition == "abstention" for d in result[0])
    from src.workflows.matching import MatchingRunner
    from src.workflows.matching_tools import EvidenceTools
    from tests.matching.helpers import make_request

    req = make_request()
    result = asyncio.run(run(handler, EvidenceTools(req, MatchingRunner()(req))))
    assert result[0] == [] and result[3] == []


def test_transient_retry_counts_every_sdk_request():
    def handler(body, number, tool):
        if number == 1:
            return httpx.Response(
                429,
                json={
                    "error": {"message": "offline outage", "type": "rate_limit_error"}
                },
            )
        return httpx.Response(200, json=response([message(final_abstentions(tool))]))

    result = asyncio.run(run(handler))
    assert [r.outcome for r in result[1]] == ["rate_limit", "completed"]
    assert len(result[2]) == 2 and len(result[3]) == 2


@pytest.mark.parametrize(
    "kind", ["refusal", "malformed", "unknown_tool", "usage", "model", "status"]
)
def test_permanent_failures_have_no_sdk_or_repair_retry(kind):
    def handler(body, number, tool):
        value = response([message(final_abstentions(tool))])
        if kind == "refusal":
            value["output"][0]["content"] = [
                dict(type="refusal", refusal="Cannot assist")
            ]
        elif kind == "malformed":
            value["output"][0]["content"][0]["text"] = "not-json"
        elif kind == "unknown_tool":
            value["output"] = [function("execute_sql", {}, "bad-1")]
        elif kind == "usage":
            value["usage"]["input_tokens"] = -1
        elif kind == "model":
            value["model"] = "unsafe\\nmetadata"
        else:
            value["status"] = "incomplete"
        return httpx.Response(200, json=value)

    with pytest.raises(ValueError) as raised:
        asyncio.run(run(handler))
    assert len(raised.value.requests) == 1
    assert len(raised.value.reservations) == 1


def test_shared_budget_stops_seventh_live_or_legacy_call():
    budget = Budget()
    for _ in range(6):
        budget.reserve_live_attempt()
    with pytest.raises(ProcessingFailure, match="provider_budget_exhausted"):
        budget.reserve_live_attempt()

    async def run_legacy():
        with pytest.raises(ProcessingFailure, match="provider_budget_exhausted"):
            await budget.call("explain", lambda timeout: asyncio.sleep(0), lambda x: x)

    asyncio.run(run_legacy())


def test_case_subdeadline_rejects_a_late_final_response():
    from src.workflows.matching_provider import MatchingAgent

    tool = tools()[0]
    now = [0.0]
    budget = Budget(clock=lambda: now[0])

    class Late:
        async def invoke(self, config, history, ordinal, timeout):
            now[0] = 61.0
            return dict(output=[message(final_abstentions(tool))])

    with pytest.raises(ProcessingFailure, match="matching_deadline_exhausted"):
        asyncio.run(
            MatchingAgent(Late()).run(
                tool,
                MatchingConfiguration.model_validate_json(canonical(live_config())),
                budget,
            )
        )


def test_input_overflow_refuses_before_reservation_or_dispatch():
    from src.workflows.matching_provider import preflight

    config = MatchingConfiguration.model_validate_json(canonical(live_config()))
    with pytest.raises(ValueError, match="input_capacity_exceeded"):
        preflight(
            config, [dict(role="user", content=canonical(dict(evidence="x" * 9000)))]
        )


def test_encrypted_reasoning_continuation_is_ephemeral_and_excludes_plaintext():
    def handler(body, number, tool):
        if number == 1:
            output = [
                dict(
                    type="reasoning",
                    id="rs_offline",
                    encrypted_content="opaque-offline-continuation",
                    summary=[
                        dict(type="summary_text", text="private-reasoning-canary")
                    ],
                ),
                function(
                    "list_match_candidates",
                    dict(relation="supplier", source_id="invoice"),
                    "list-1",
                ),
            ]
        else:
            assert body["input"][1] == dict(
                type="reasoning",
                id="rs_offline",
                encrypted_content="opaque-offline-continuation",
                summary=[],
            )
            assert "private-reasoning-canary" not in canonical(body)
            output = [message(final_abstentions(tool))]
        return httpx.Response(200, json=response(output))

    result = asyncio.run(run(handler))
    assert len(result[3]) == 2
    assert all(
        "opaque-offline-continuation" not in record.model_dump_json()
        and "private-reasoning-canary" not in record.model_dump_json()
        for record in result[1]
    )


def test_response_size_is_bounded_before_sdk_parsing_without_hidden_retry():
    from src.workflows.matching_provider import BoundedTransport

    requests = []
    records = []

    async def verify():
        def handler(request):
            requests.append(request)
            return httpx.Response(200, content=b"x" * 65537)

        async def reserve(number, cost):
            return number

        async def commit(number, record):
            records.append(record)

        config = MatchingConfiguration.model_validate_json(canonical(live_config()))
        async with AsyncOpenAI(
            api_key="offline",
            max_retries=0,
            http_client=httpx.AsyncClient(
                transport=BoundedTransport(httpx.MockTransport(handler))
            ),
        ) as client:
            transport = OpenAIMatchingTransport(
                "offline", ["test-model"], reserve, commit, client=client
            )
            with pytest.raises(ValueError, match="matching_invalid_response"):
                await transport.invoke(config, [dict(role="user", content="{}")], 1, 30)

    asyncio.run(verify())
    assert len(requests) == 1 and len(records) == 1
    assert records[0].outcome == "invalid_response"


def test_unstructured_private_prose_is_not_persisted_in_the_audit():
    def handler(body, number, tool):
        item = message({})
        item["content"][0]["text"] = "private-reasoning-canary that must not persist"
        return httpx.Response(200, json=response([item]))

    with pytest.raises(ValueError) as raised:
        asyncio.run(run(handler))
    assert len(raised.value.records) == 1
    assert raised.value.records[0].outcome == "invalid_response"
    assert "private-reasoning-canary" not in raised.value.records[0].model_dump_json()


def test_expanded_profile_allows_seven_turns_without_enlarging_old_profile():
    def handler(body, number, tool):
        if number <= 6:
            relation, source = next(iter(tool.relations))
            return httpx.Response(
                200,
                json=response(
                    [
                        function(
                            "list_match_candidates",
                            dict(relation=relation, source_id=source),
                            str(number),
                        )
                    ]
                ),
            )
        return httpx.Response(200, json=response([message(final_abstentions(tool))]))

    with pytest.raises(ProcessingFailure, match="matching_request_budget_exhausted"):
        asyncio.run(
            run(handler, selection=dict(live_config(), limits=dict(input_tokens=32768)))
        )
    selection = dict(
        live_config(),
        limits=dict(case_requests=8, batch_requests=24, input_tokens=32768),
    )
    result = asyncio.run(run(handler, selection=selection))
    assert len(result[3]) == 7 and len(result[1]) == 7
    assert result[4].live_attempts == 7


def test_expanded_shared_budget_still_stops_the_twenty_fifth_attempt():
    budget = Budget()
    budget.provider_limit = 24
    for _ in range(24):
        budget.reserve_live_attempt()
    with pytest.raises(ProcessingFailure, match="provider_budget_exhausted"):
        budget.reserve_live_attempt()
    assert budget.live_attempts == 24


def label_handler(body, number, tool):
    args = dict(relation="supplier", source_id="invoice")
    choices = body["text"]["format"]["schema"]["properties"]["decisions"]["items"][
        "properties"
    ]["citation_ids"]["items"]["enum"]
    assert choices and all(k[0] in "SC" and k[1:].isdigit() for k in choices)
    if number == 1:
        output = [function("list_match_candidates", args, "list-1")]
    elif number == 2:
        ids = json.loads(body["input"][-1]["output"])["candidate_ids"]
        output = [
            function(
                "inspect_candidate_evidence",
                dict(**args, candidate_id=ids[0]),
                "inspect-1",
            )
        ]
    else:
        summary = json.loads(body["input"][0]["content"])
        detail = json.loads(body["input"][-1]["output"])
        final = final_abstentions(tool)
        chosen = next(d for d in final["decisions"] if d["relation"] == "supplier")
        selected = [
            next(
                k
                for k, c in values.items()
                if c["location"].get("column") == "supplier_name"
            )
            for values in (summary["source_evidence"], detail["evidence"])
        ]
        assert all(k in choices for k in selected)
        chosen.update(
            target_id=detail["candidate_id"],
            disposition="suggestion",
            hypothesis="possible_supplier_alias",
            uncertainty="unconfirmed",
            citation_ids=selected,
        )
        output = [message(final)]
    return httpx.Response(200, json=response(output))


def test_short_labels_are_constrained_resolved_and_audited_without_changing_citations():
    selection = dict(
        live_config(),
        prompt_version="matching-prompt-v2",
        limits=dict(input_tokens=32768),
    )
    decisions, records, _, requests, _ = asyncio.run(
        run(label_handler, selection=selection)
    )
    assert any(d.disposition == "suggestion" for d in decisions)
    audit = json.loads(records[-1].response_json)
    labelled = json.loads(audit["provider_output"][0]["content"][0]["text"])
    stable = json.loads(audit["output"][0]["content"][0]["text"])
    for before, after in zip(labelled["decisions"], stable["decisions"], strict=True):
        assert [audit["citation_labels"][k] for k in before["citation_ids"]] == after[
            "citation_ids"
        ]
        assert all(len(k) == 64 for k in after["citation_ids"])
    assert len(requests) == 3
    for earlier, later in zip(records, records[1:], strict=False):
        old = json.loads(earlier.response_json)["citation_labels"]
        new = json.loads(later.response_json)["citation_labels"]
        assert all(new[k] == value for k, value in old.items())


@pytest.mark.parametrize("ids", [["C99999"], ["S1", "S1"], ["0" * 64]])
def test_unknown_duplicate_or_hash_citations_fail_without_repair(ids):
    def handler(body, number, tool):
        final = final_abstentions(tool)
        final["decisions"][0]["citation_ids"] = ids
        return httpx.Response(200, json=response([message(final)]))

    with pytest.raises(ValueError, match="matching_invalid_response") as error:
        asyncio.run(
            run(
                handler,
                selection=dict(live_config(), prompt_version="matching-prompt-v2"),
            )
        )
    assert len(error.value.requests) == 1 and len(error.value.records) == 1
    assert error.value.records[0].outcome == "invalid_response"
