"""Supervisor-only PDF provider boundary with durable pre-dispatch reservations."""

import asyncio
import base64
import time
from decimal import ROUND_CEILING, Decimal
from types import SimpleNamespace

from pydantic import SecretStr

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v4 import ExtractionCall, extraction_profile
from src.extraction_session import document, verify_record
from src.workflows.business_budget import TransientError
from src.workflows.extraction import verify_proposal
from src.workflows.extraction_parser import parse
from src.workflows.extraction_provider import OpenAIExtractor

MAX_FRAME = 1024 * 1024
TRANSIENT = frozenset({"connection", "timeout", "rate_limit", "server"})


class ExtractionBroker:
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
        parser=parse,
    ):
        self.envelope, self.store, self.job = envelope, store, job
        self.config = envelope.request.configuration.extraction
        self.deadline = min(
            deadline, time.monotonic() + self.config.limits.execution_seconds
        )
        self.api_key, self.allowed_models, self.client = api_key, allowed_models, client
        self.parser = parser
        self.finished = {}
        self.dispatches = 0

    def remaining(self):
        value = self.deadline - time.monotonic()
        if value <= 0:
            raise ValueError("extraction_deadline_exhausted")
        return value

    async def db(self, function, **params):
        self.remaining()
        return await asyncio.to_thread(
            self.store.extraction, function, self.job, **params
        )

    async def finish(self, source, owned, calls, fields, state):
        cfg = self.config
        value = dict(
            schema_version="durable-extraction-v1",
            id=owned["extraction_id"],
            generation=owned["generation"],
            organization_id=str(self.envelope.request.organization_id),
            document_id=str(source.document_id),
            occurrence_id=str(source.occurrence_id),
            content_hash=source.content_hash,
            preparation_fingerprint=source.preparation_fingerprint,
            configuration_fingerprint=fingerprint(extraction_profile(cfg)),
            state=state,
            failure_code=None if state == "completed" else "extraction_" + state,
            fields=fields,
            calls=calls,
        )
        record = verify_record(self.envelope, source, value)
        if not await self.db(
            "pdf_complete",
            extraction=owned["extraction_id"],
            result=record.model_dump_json(),
        ):
            raise ValueError("extraction_lost_lease")
        return record

    async def extract(self, source):
        cfg = self.config
        # Independently reproduce preparation; never trust child-supplied regions.
        parsed = await self.parser(
            base64.b64decode(source.content, validate=True), min(15, self.remaining())
        )
        if canonical(parsed) != canonical(source.preparation):
            raise ValueError("extraction_preparation_mismatch")
        if not self.api_key or cfg.model not in self.allowed_models:
            raise ValueError("extraction_provider_unavailable")
        adapter = OpenAIExtractor(
            SimpleNamespace(
                model=cfg.model,
                api_key=SecretStr(self.api_key),
                input_tokens=cfg.limits.input_tokens,
                output_tokens=cfg.limits.output_tokens,
            ),
            client=self.client,
        )
        try:
            adapter.preflight(parsed)
            while True:
                owned = await self.db(
                    "pdf_claim",
                    document=str(source.document_id),
                    profile=fingerprint(extraction_profile(cfg)),
                )
                if owned.get("error"):
                    raise ValueError("extraction_lost_lease")
                if owned.get("waiting"):
                    await asyncio.sleep(min(0.2, self.remaining()))
                    continue
                if "record" in owned:
                    return verify_record(self.envelope, source, owned["record"])
                break
            calls = [
                item["record"]
                or dict(
                    ordinal=item["ordinal"],
                    outcome="indeterminate",
                    requested_model=cfg.model,
                    returned_model=None,
                    input_tokens=None,
                    output_tokens=None,
                    reserved_usd=item["reserved_usd"],
                    timeout_seconds=None,
                    latency_seconds=None,
                )
                for item in owned["calls"]
            ]
            fields = []
            if owned["phase"] == "indeterminate":
                return await self.finish(source, owned, calls, [], "indeterminate")
            if calls and calls[-1]["outcome"] == "completed":
                fields = owned["calls"][-1]["fields"]
                return await self.finish(source, owned, calls, fields, "completed")
            # Finish a prior owner generation before considering the new owner command.
            if calls and str(owned["generation"]) != str(
                self.envelope.request.extraction_generation
            ):
                state = (
                    "transient_failed"
                    if all(c["outcome"] in TRANSIENT for c in calls)
                    else "permanent_failed"
                )
                old = await self.finish(source, owned, calls, [], state)
                if state != "transient_failed":
                    return old
                return await self.extract(source)
            if calls and calls[-1]["outcome"] not in TRANSIENT:
                return await self.finish(source, owned, calls, [], "permanent_failed")
            cost = (
                (
                    Decimal(cfg.limits.input_tokens)
                    * Decimal(cfg.input_usd_per_million)
                    + Decimal(cfg.limits.output_tokens)
                    * Decimal(cfg.output_usd_per_million)
                )
                / 1000000
            ).quantize(Decimal("0.000000001"), rounding=ROUND_CEILING)
            while len(calls) < cfg.limits.document_requests:
                ordinal = len(calls) + 1
                timeout = min(30, self.remaining())
                if (
                    self.dispatches >= cfg.limits.execution_requests
                    or not await self.db(
                        "pdf_reserve",
                        extraction=owned["extraction_id"],
                        ordinal=ordinal,
                        cost=str(cost),
                    )
                ):
                    if not calls:
                        raise ValueError("extraction_budget_exhausted")
                    break
                self.dispatches += 1
                adapter.records.clear()
                start = time.monotonic()
                outcome, retry_after, fields = "invalid_response", 0, []
                try:
                    async with asyncio.timeout(timeout):
                        response = await adapter.extract(
                            document(self.envelope, source), parsed, timeout
                        )
                    response = verify_proposal(
                        response, document(self.envelope, source), parsed
                    )
                    fields = [
                        dict(
                            field_path=f.field_path,
                            raw=f.raw,
                            uncertain=f.uncertain,
                            spans=[
                                dict(
                                    region=r.location.region,
                                    start=r.location.start,
                                    end=r.location.end,
                                )
                                for r in f.references
                            ],
                        )
                        for f in response.fields
                    ]
                    outcome = "completed"
                except TransientError as exc:
                    outcome, retry_after = exc.kind, exc.retry_after
                except TimeoutError:
                    outcome = "timeout"
                except asyncio.CancelledError:
                    # No recovery dispatch; the committed reservation remains unknown.
                    raise
                except (ValueError, KeyError, TypeError):
                    pass
                meta = (
                    adapter.records[-1]
                    if adapter.records and not adapter.records.unrecorded
                    else None
                )
                call = ExtractionCall(
                    ordinal=ordinal,
                    outcome=outcome,
                    requested_model=cfg.model,
                    returned_model=meta.returned_model if meta else None,
                    input_tokens=meta.input_tokens
                    if meta
                    and meta.input_tokens is not None
                    and meta.input_tokens <= cfg.limits.input_tokens
                    and meta.output_tokens <= cfg.limits.output_tokens
                    else None,
                    output_tokens=meta.output_tokens
                    if meta
                    and meta.input_tokens is not None
                    and meta.input_tokens <= cfg.limits.input_tokens
                    and meta.output_tokens <= cfg.limits.output_tokens
                    else None,
                    reserved_usd=str(cost),
                    timeout_seconds=timeout,
                    latency_seconds=min(180, max(0, time.monotonic() - start)),
                ).model_dump(mode="json")
                if not await self.db(
                    "pdf_record",
                    extraction=owned["extraction_id"],
                    ordinal=ordinal,
                    record=canonical(call),
                    fields=canonical(fields) if outcome == "completed" else None,
                ):
                    raise ValueError("extraction_lost_lease")
                calls.append(call)
                if outcome == "completed":
                    return await self.finish(source, owned, calls, fields, "completed")
                if outcome not in TRANSIENT:
                    return await self.finish(
                        source, owned, calls, [], "permanent_failed"
                    )
                if retry_after:
                    if retry_after >= self.remaining():
                        break
                    await asyncio.sleep(retry_after)
            return await self.finish(source, owned, calls, [], "transient_failed")
        finally:
            if self.client is None:
                await adapter.close()

    async def handle(self, message):
        if (
            not isinstance(message, dict)
            or len(canonical(message).encode()) > MAX_FRAME
            or set(message) != {"kind", "document_id", "preparation_fingerprint"}
            or message["kind"] != "extraction_document"
        ):
            raise ValueError("extraction_protocol_shape")
        source = next(
            (
                d
                for d in self.envelope.documents
                if str(d.document_id) == message["document_id"] and d.profile == "pdf"
            ),
            None,
        )
        if (
            source is None
            or source.preparation_fingerprint != message["preparation_fingerprint"]
        ):
            raise ValueError("extraction_protocol_identity")
        key = str(source.document_id)
        if key not in self.finished:
            self.finished[key] = await self.extract(source)
        return dict(
            kind="record",
            record=self.finished[key].model_dump(mode="json"),
            dispatches=self.dispatches,
        )
