"""Fenced supervisor broker; child tools have no credentials/database capability."""

import asyncio
import json

from src.contracts.business_transport import canonical
from src.contracts.business_v3 import (
    MatchingDecision,
    MatchingInvestigation,
    MatchingToolObservation,
)
from src.matching_session import FAILURES, nonparticipating, record_base, verify_record
from src.workflows.application_mapping import ApplicationMapping
from src.workflows.business_budget import Budget, TransientError
from src.workflows.extraction import ExtractionRunner
from src.workflows.matching import MatchingRunner
from src.workflows.matching_provider import OpenAIMatchingTransport
from src.workflows.matching_tools import EvidenceTools

MAX_FRAME = 1024 * 1024


class MatchingBroker:
    def __init__(
        self,
        envelope,
        store,
        job,
        *,
        deadline,
        api_key=None,
        allowed_models=(),
        client=None,
    ):
        self.envelope, self.store, self.job = envelope, store, job
        self.config = envelope.request.configuration.matching
        self.budget = Budget()
        self.budget.provider_limit = self.config.limits.batch_requests
        self.budget.deadline = deadline
        self.api_key, self.allowed_models, self.client = api_key, allowed_models, client
        self.current = None
        self.dispatches = 0
        self.finished = {}
        self.mapping = None

    async def db(self, function, **params):
        self.budget.remaining("matching_broker")
        return await asyncio.to_thread(
            self.store.matching, function, self.job, **params
        )

    async def view(self, case_id):
        if self.mapping is None:
            self.mapping = ApplicationMapping(self.envelope)
        member = next(
            (m for m in self.envelope.context.registry if m["case_id"] == case_id), None
        )
        if member is None:
            raise ValueError("matching_foreign_case")
        request = self.mapping.member(member)
        extracted = await ExtractionRunner(budget_factory=lambda: self.budget).run(
            request
        )
        matching = self.mapping.matching(member, request, extracted)
        result = await MatchingRunner().run(matching, budget=self.budget)
        return EvidenceTools(matching, result)

    async def begin(self, message):
        if (
            set(message) != {"kind", "case_id", "view_fingerprint"}
            or self.current is not None
        ):
            raise ValueError("matching_protocol_begin")
        tools = await self.view(message["case_id"])
        if tools.fingerprint != message["view_fingerprint"]:
            raise ValueError("matching_view_mismatch")
        if (
            not tools.relations
            or not self.api_key
            or self.config.model not in self.allowed_models
        ):
            record = nonparticipating(tools, self.envelope)
            self.finished[tools.identity.case_id] = record
            return dict(
                kind="record",
                record=record.model_dump(mode="json"),
                dispatches=self.dispatches,
            )
        while True:
            claimed = await self.db(
                "matching_claim", case=tools.identity.case_id, view=tools.fingerprint
            )
            if claimed.get("error"):
                raise ValueError("matching_lost_lease")
            if claimed.get("waiting"):
                await asyncio.sleep(min(0.2, self.budget.remaining("matching_wait")))
                continue
            break
        if "result" in claimed:
            record = verify_record(tools, self.envelope, claimed["result"])
            self.finished[tools.identity.case_id] = record
            return dict(
                kind="record",
                record=record.model_dump(mode="json"),
                dispatches=self.dispatches,
            )
        inv = claimed["investigation_id"]
        if claimed["state"] == "indeterminate" or claimed["calls"]:
            records = []
            for item in claimed["calls"]:
                records.append(
                    item["record"]
                    or dict(
                        ordinal=item["ordinal"],
                        requested_model=self.config.model,
                        returned_model=None,
                        outcome="indeterminate",
                        input_tokens=None,
                        output_tokens=None,
                        reserved_usd=item["reserved_usd"],
                        response_json=None,
                    )
                )
            record = MatchingInvestigation.model_validate_json(
                canonical(
                    dict(
                        **record_base(tools, self.envelope, inv),
                        provider="openai",
                        state="failed",
                        failure_code="matching_indeterminate",
                        calls=records,
                    )
                )
            )
            if not await self.db(
                "matching_complete", investigation=inv, result=record.model_dump_json()
            ):
                raise ValueError("matching_lost_lease")
            self.finished[tools.identity.case_id] = record
            return dict(
                kind="record",
                record=record.model_dump(mode="json"),
                dispatches=self.dispatches,
            )
        self.current = dict(
            tools=tools,
            investigation=inv,
            records=[],
            history=[dict(role="user", content=canonical(tools.summary()))],
            last=None,
            continuation={},
            deadline=min(
                self.budget.deadline,
                self.budget.clock() + self.config.limits.case_seconds,
            ),
        )
        return dict(kind="started", dispatches=self.dispatches)

    def advance_history(self):
        current = self.current
        last = current["last"]
        if last is None:
            return
        output = last["output"]
        if not all(item.get("type") == "function_call" for item in output):
            raise ValueError("matching_call_after_final")
        current["history"].extend(output)
        for item in output:
            result = current["tools"].execute(
                item["name"], json.loads(item["arguments"]), item["call_id"]
            )
            current["history"].append(
                dict(
                    type="function_call_output",
                    call_id=item["call_id"],
                    output=canonical(result),
                )
            )
        current["last"] = None

    async def invoke(self, message):
        if (
            set(message) != {"kind", "case_id", "history", "ordinal", "timeout_seconds"}
            or self.current is None
        ):
            raise ValueError("matching_protocol_call")
        current = self.current
        if message["case_id"] != current["tools"].identity.case_id:
            raise ValueError("matching_foreign_case")
        self.advance_history()
        if canonical(message["history"]) != canonical(current["history"]):
            raise ValueError("matching_provider_context_mismatch")
        ordinal = message["ordinal"]
        if type(ordinal) is not int or ordinal != len(current["records"]) + 1:
            raise ValueError("matching_provider_ordinal_mismatch")
        remaining = current["deadline"] - self.budget.clock()
        if remaining <= 0:
            return dict(
                kind="error",
                code="matching_deadline_exhausted",
                retryable=False,
                dispatches=self.dispatches,
            )
        timeout = message["timeout_seconds"]
        if type(timeout) not in (int, float) or not 0 < timeout <= 30:
            raise ValueError("matching_provider_timeout_mismatch")

        async def reserve(number, cost):
            self.budget.reserve_live_attempt()
            if current["deadline"] <= self.budget.clock():
                raise ValueError("matching_deadline_exhausted")
            if not await self.db(
                "matching_reserve",
                investigation=current["investigation"],
                ordinal=number,
                cost=cost,
            ):
                raise ValueError("matching_budget_exhausted")
            self.dispatches += 1
            return number

        async def commit(number, record):
            if not await self.db(
                "matching_record",
                investigation=current["investigation"],
                ordinal=number,
                record=record.model_dump_json(),
            ):
                raise ValueError("matching_lost_lease")
            current["records"].append(record)

        transport = OpenAIMatchingTransport(
            self.api_key,
            self.allowed_models,
            reserve,
            commit,
            client=self.client,
            continuation=current["continuation"],
        )
        try:
            reply = await transport.invoke(
                self.config,
                message["history"],
                ordinal,
                min(timeout, remaining, self.budget.remaining("match")),
            )
            current["last"] = reply
            return dict(kind="response", response=reply, dispatches=self.dispatches)
        except TransientError as exc:
            return dict(
                kind="error",
                code=exc.kind,
                retryable=True,
                retry_after=exc.retry_after,
                dispatches=self.dispatches,
            )
        except ValueError as exc:
            code = str(exc) if str(exc) in FAILURES else "matching_invalid_response"
            return dict(
                kind="error", code=code, retryable=False, dispatches=self.dispatches
            )
        finally:
            if self.client is None:
                await transport.client.close()

    async def complete(self, message):
        if (
            set(message) != {"kind", "case_id", "decisions", "tools", "failure_code"}
            or self.current is None
        ):
            raise ValueError("matching_protocol_complete")
        current = self.current
        if message["case_id"] != current["tools"].identity.case_id:
            raise ValueError("matching_foreign_case")
        failure = message["failure_code"]
        if current["deadline"] <= self.budget.clock():
            failure = "matching_deadline_exhausted"
        if failure is not None and failure not in FAILURES:
            failure = "matching_invalid_response"
        decisions = (
            [
                MatchingDecision.model_validate_json(canonical(d))
                for d in message["decisions"]
            ]
            if failure is None
            else []
        )
        record = MatchingInvestigation.model_validate_json(
            canonical(
                dict(
                    **record_base(
                        current["tools"], self.envelope, current["investigation"]
                    ),
                    provider="openai",
                    state="failed"
                    if failure
                    else "suggested"
                    if any(d.disposition == "suggestion" for d in decisions)
                    else "abstained",
                    failure_code=failure,
                    decisions=[d.model_dump(mode="json") for d in decisions],
                    calls=[r.model_dump(mode="json") for r in current["records"]],
                    tools=[
                        MatchingToolObservation.model_validate_json(
                            canonical(t)
                        ).model_dump(mode="json")
                        for t in message["tools"]
                    ],
                )
            )
        )
        fresh = await self.view(message["case_id"])
        verify_record(fresh, self.envelope, record)
        if not await self.db(
            "matching_complete",
            investigation=current["investigation"],
            result=record.model_dump_json(),
        ):
            raise ValueError("matching_lost_lease")
        self.finished[message["case_id"]] = record
        self.current = None
        return dict(
            kind="record",
            record=record.model_dump(mode="json"),
            dispatches=self.dispatches,
        )

    async def handle(self, message):
        if len(canonical(message).encode()) > MAX_FRAME:
            raise ValueError("matching_protocol_capacity")
        if not isinstance(message, dict):
            raise ValueError("matching_protocol_shape")
        method = {
            "matching_begin": self.begin,
            "matching_call": self.invoke,
            "matching_complete": self.complete,
        }.get(message.get("kind"))
        if method is None:
            raise ValueError("matching_protocol_kind")
        return await method(message)
