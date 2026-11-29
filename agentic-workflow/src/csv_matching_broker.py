"""Existing supervised matching protocol over fenced CSV-stage reservations."""

from src.matching_broker import MatchingBroker
from src.matching_session import nonparticipating
from src.workflows.csv_stages import csv_tools


class CsvMatchingBroker(MatchingBroker):
    def __init__(self, envelope, session, store, job, **options):
        super().__init__(envelope, store, job, **options)
        self.session = session
        self.allowed_cases = set(job["input_payload"]["case_ids"])

    async def view(self, case_id):
        if case_id not in self.allowed_cases:
            raise ValueError("csv_foreign_task_case")
        # EvidenceTools holds mutable tool-call/citation audit state. Completion
        # and cached-result verification must replay against a fresh view.
        request = self.session.request(case_id)
        extraction = self.session.extract(request)
        return csv_tools(self.session, request, extraction)

    async def begin(self, message):
        if (
            set(message) != {"kind", "case_id", "view_fingerprint"}
            or self.current is not None
        ):
            raise ValueError("matching_protocol_begin")
        tools = await self.view(message["case_id"])
        if tools.fingerprint != message["view_fingerprint"]:
            raise ValueError("matching_view_mismatch")
        failure = getattr(tools, "failure", None)
        if self.config.mode != "openai" or failure:
            record = nonparticipating(
                tools, self.envelope, failure=failure or "matching_broker_unavailable"
            )
            self.finished[tools.identity.case_id] = record
            return dict(
                kind="record",
                record=record.model_dump(mode="json"),
                dispatches=self.dispatches,
            )
        return await super().begin(message)
