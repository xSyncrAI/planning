"""Short committed queue operations; no connection escapes a method."""

import json
from uuid import uuid4

from sqlalchemy import text

from src.contracts.durable import Acceptance, RunStatus, RunSubmission
from src.database import make_engine, transaction


class Conflict(Exception):
    pass


class DurableStore:
    def __init__(self, settings):
        self.settings = settings
        self.engine = make_engine(settings)

    def close(self):
        self.engine.dispose()

    def tx(self):
        return transaction(self.engine, self.settings)

    def operation(self, sql, **params):
        with self.tx() as c:
            return c.scalar(text(sql), params)

    def enqueue(self, request):
        m = request.input.metadata
        from sqlalchemy.exc import IntegrityError

        try:
            with self.tx() as c:
                jid = c.scalar(
                    text(
                        "SELECT workflow.enqueue(:id,:request,:org,:case,"
                        "CAST(:payload AS jsonb),:hash,:schema,:pack,:version)"
                    ),
                    dict(
                        id=uuid4(),
                        request=m.request_id,
                        org=m.organization_id,
                        case=m.case_id,
                        payload=request.canonical(),
                        hash=request.fingerprint(),
                        schema=m.schema_version,
                        pack=m.business_pack_id,
                        version=m.pack_version,
                    ),
                )
                row = (
                    c.execute(
                        text(
                            "SELECT id,request_id,state FROM workflow.jobs WHERE id=:id"
                        ),
                        dict(id=jid),
                    )
                    .mappings()
                    .one()
                )
                return Acceptance(
                    request_id=str(row["request_id"]),
                    job_id=str(jid),
                    state=row["state"],
                    status_url="/internal/v1/runs/" + str(row["request_id"]),
                )
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise Conflict from None
            raise

    def status(self, request_id):
        with self.tx() as c:
            row = (
                c.execute(
                    text("SELECT * FROM workflow.jobs WHERE request_id=:id"),
                    dict(id=request_id),
                )
                .mappings()
                .one_or_none()
            )
            if row is None:
                return None
            if row["input_payload"].get("transport_version") != "durable-skeleton-v1":
                return None
            req = RunSubmission.model_validate_json(json.dumps(row["input_payload"]))
            attempts = (
                c.execute(
                    text(
                        "SELECT attempt_number AS number,"
                        "lease_generation AS generation,"
                        "started_at,ended_at,error_code,observations "
                        "FROM workflow.job_attempts WHERE job_id=:id "
                        "ORDER BY attempt_number"
                    ),
                    dict(id=row["id"]),
                )
                .mappings()
                .all()
            )
            data = dict(
                transport_version="durable-skeleton-v1",
                request_id=str(row["request_id"]),
                job_id=str(row["id"]),
                state=row["state"],
                status_url="/internal/v1/runs/" + str(row["request_id"]),
                organization_id=str(row["organization_id"]),
                case_id=str(row["case_id"]),
                input_revision=req.input.metadata.input_revision,
                batch_context_version=req.input.metadata.batch_context_version,
                attempt_count=row["attempt_count"],
                attempt_limit=row["attempt_limit"],
                available_at=row["available_at"].isoformat(),
                created_at=row["created_at"].isoformat(),
                progress=row["progress"],
                result=row["result"],
                terminal_error=row["terminal_error"],
                attempts=[
                    {
                        **dict(a),
                        "started_at": a["started_at"].isoformat(),
                        "ended_at": a["ended_at"].isoformat()
                        if a["ended_at"]
                        else None,
                    }
                    for a in attempts
                ],
            )
            return RunStatus.model_validate_json(json.dumps(data))

    def claim(self):
        with self.tx() as c:
            c.scalar(text("SELECT workflow.recover()"))
            row = (
                c.execute(
                    text("SELECT * FROM workflow.claim(:token)"), dict(token=uuid4())
                )
                .mappings()
                .one_or_none()
            )
            return dict(row) if row else None

    def business_claim(self):
        with self.tx() as c:
            c.scalar(text("SELECT workflow.recover()"))
            row = (
                c.execute(
                    text("SELECT * FROM workflow.claim_business(:token)"),
                    dict(token=uuid4()),
                )
                .mappings()
                .one_or_none()
            )
            return dict(row) if row else None

    def fenced(self, function, job, **extra):
        allowed = {
            "renew": ",CAST(:progress AS jsonb)",
            "finish": ",CAST(:result AS jsonb)",
            "fail": ",:error,:retryable",
            "observe": ",CAST(:observations AS jsonb)",
        }
        suffix = allowed[function]
        params = dict(
            job=job["id"],
            token=job["lease_token"],
            generation=job["lease_generation"],
            **extra,
        )
        return self.operation(
            "SELECT workflow." + function + "(:job,:token,:generation" + suffix + ")",
            **params,
        )

    def heartbeat(self, worker):
        self.operation("SELECT workflow.heartbeat(:worker)", worker=worker)

    def business_heartbeat(self, worker):
        self.operation("SELECT workflow.business_heartbeat(:worker)", worker=worker)

    def business_ready(self):
        with self.tx() as c:
            if c.scalar(
                text("SELECT version_num FROM workflow.alembic_version")
            ) not in {
                "wf_0003",
                "wf_0004",
                "wf_0005",
                "wf_0006",
                "wf_0007",
                "wf_0008",
                "wf_0009",
                "wf_0010",
            }:
                return False
            return bool(
                c.scalar(
                    text(
                        "SELECT EXISTS(SELECT 1 FROM workflow.workers WHERE "
                        "heartbeat_at>clock_timestamp()-interval '60 seconds' "
                        "AND business_version='business-pipeline-v1')"
                    )
                )
            )

    def business_enqueue(self, request):
        from sqlalchemy.exc import IntegrityError

        from src.contracts.business_transport import canonical, fingerprint

        try:
            with self.tx() as c:
                req = request.request
                c.scalar(
                    text(
                        "SELECT workflow.enqueue(:id,:request,:org,:case,"
                        "CAST(:payload AS jsonb),:hash,:schema,:pack,:version)"
                    ),
                    dict(
                        id=uuid4(),
                        request=req.request_id,
                        org=req.organization_id,
                        case=req.case_id,
                        payload=canonical(request),
                        hash=fingerprint(request),
                        schema=request.transport_version,
                        pack=req.configuration.business_pack_id,
                        version=req.configuration.pack_version,
                    ),
                )
        except IntegrityError as exc:
            if getattr(exc.orig, "sqlstate", None) == "23505":
                raise Conflict from None
            raise
        return self.business_status(request.request.request_id)

    def business_status(self, request_id):
        from src.contracts.business_transport import fingerprint
        from src.contracts.business_v2 import BusinessStatusV2, BusinessSubmissionV2
        from src.contracts.business_v3 import BusinessStatusV3, BusinessSubmissionV3
        from src.contracts.business_v4 import BusinessStatusV4, BusinessSubmissionV4

        with self.tx() as c:
            row = (
                c.execute(
                    text("SELECT * FROM workflow.jobs WHERE request_id=:id"),
                    dict(id=request_id),
                )
                .mappings()
                .one_or_none()
            )
            if row is None or row["input_payload"].get("transport_version") not in {
                "durable-business-v2",
                "durable-business-v3",
                "durable-business-v4",
            }:
                return None
            pdf = row["input_payload"].get("transport_version") == "durable-business-v4"
            assisted = (
                row["input_payload"].get("transport_version") == "durable-business-v3"
            )
            request = (
                BusinessSubmissionV4
                if pdf
                else BusinessSubmissionV3
                if assisted
                else BusinessSubmissionV2
            ).model_validate_json(json.dumps(row["input_payload"]))
            return (
                BusinessStatusV4
                if pdf
                else BusinessStatusV3
                if assisted
                else BusinessStatusV2
            ).model_validate_json(
                json.dumps(
                    dict(
                        transport_version=request.transport_version,
                        request_id=str(row["request_id"]),
                        job_id=str(row["id"]),
                        organization_id=str(row["organization_id"]),
                        case_id=str(row["case_id"]),
                        envelope_fingerprint=fingerprint(request),
                        state=row["state"],
                        result=row["result"],
                        terminal_error=row["terminal_error"],
                    )
                )
            )

    def ready(self):
        with self.tx() as c:
            if c.scalar(
                text("SELECT version_num FROM workflow.alembic_version")
            ) not in {
                "wf_0002",
                "wf_0003",
                "wf_0004",
                "wf_0005",
                "wf_0006",
                "wf_0007",
                "wf_0008",
                "wf_0009",
                "wf_0010",
            }:
                return False
            c.execute(text("SELECT * FROM workflow.jobs LIMIT 0"))
            return bool(
                c.scalar(
                    text(
                        "SELECT EXISTS(SELECT 1 FROM workflow.workers WHERE "
                        "heartbeat_at>clock_timestamp()-interval '60 seconds')"
                    )
                )
            )

    def matching(self, function, job, **extra):
        suffix = {
            "matching_claim": ",:case, :view",
            "matching_reserve": ",:investigation,:ordinal,CAST(:cost AS numeric)",
            "matching_record": ",:investigation,:ordinal,CAST(:record AS jsonb)",
            "matching_complete": ",:investigation,CAST(:result AS jsonb)",
        }[function]
        return self.operation(
            "SELECT workflow." + function + "(:job,:token,:generation" + suffix + ")",
            job=job["id"],
            token=job["lease_token"],
            generation=job["lease_generation"],
            **extra,
        )

    def matching_claim_job(self):
        with self.tx() as c:
            c.scalar(text("SELECT workflow.recover()"))
            row = (
                c.execute(
                    text("SELECT * FROM workflow.claim_matching(:token)"),
                    dict(token=uuid4()),
                )
                .mappings()
                .one_or_none()
            )
            return dict(row) if row else None

    def matching_heartbeat(self, worker):
        self.operation("SELECT workflow.matching_heartbeat(:worker)", worker=worker)

    def matching_ready(self):
        with self.tx() as c:
            if c.scalar(
                text("SELECT version_num FROM workflow.alembic_version")
            ) not in {
                "wf_0004",
                "wf_0005",
                "wf_0006",
                "wf_0007",
                "wf_0008",
                "wf_0009",
                "wf_0010",
            }:
                return False
            return bool(
                c.scalar(
                    text(
                        "SELECT EXISTS(SELECT 1 FROM workflow.workers WHERE "
                        "heartbeat_at>clock_timestamp()-interval '60 seconds' "
                        "AND matching_version='business-pipeline-v2')"
                    )
                )
            )

    def extraction(self, function, job, **extra):
        suffix = {
            "pdf_claim": ",:document,:profile",
            "pdf_reserve": ",:extraction,:ordinal,CAST(:cost AS numeric)",
            "pdf_record": (
                ",:extraction,:ordinal,CAST(:record AS jsonb),CAST(:fields AS jsonb)"
            ),
            "pdf_complete": ",:extraction,CAST(:result AS jsonb)",
        }[function]
        return self.operation(
            "SELECT workflow." + function + "(:job,:token,:generation" + suffix + ")",
            job=job["id"],
            token=job["lease_token"],
            generation=job["lease_generation"],
            **extra,
        )

    def extraction_claim_job(self, matching=False):
        with self.tx() as c:
            c.scalar(text("SELECT workflow.recover()"))
            row = (
                c.execute(
                    text("SELECT * FROM workflow.claim_pdf(:token,:matching)"),
                    dict(token=uuid4(), matching=matching),
                )
                .mappings()
                .one_or_none()
            )
            return dict(row) if row else None

    def extraction_heartbeat(self, worker, matching=False):
        self.operation(
            "SELECT workflow.pdf_heartbeat(:worker,:matching)",
            worker=worker,
            matching=matching,
        )

    def extraction_ready(self):
        with self.tx() as c:
            if c.scalar(
                text("SELECT version_num FROM workflow.alembic_version")
            ) not in {"wf_0007", "wf_0008", "wf_0009", "wf_0010"}:
                return False
            return bool(
                c.scalar(
                    text(
                        "SELECT EXISTS(SELECT 1 FROM workflow.workers WHERE "
                        "heartbeat_at>clock_timestamp()-interval '60 seconds' "
                        "AND extraction_version='business-pipeline-v3')"
                    )
                )
            )

    def progress_ready(self):
        with self.tx() as c:
            return c.scalar(
                text("SELECT version_num FROM workflow.alembic_version")
            ) in {"wf_0008", "wf_0009", "wf_0010"}

    def record_progress(self, job, sequence, stages):
        return self.operation(
            "SELECT workflow.record_progress(:job,:token,:generation,"
            ":sequence,CAST(:stages AS jsonb))",
            job=job["id"],
            token=job["lease_token"],
            generation=job["lease_generation"],
            sequence=sequence,
            stages=json.dumps(stages),
        )

    def stage_status(self, request_id):
        from src.contracts.progress import Observation

        if not self.progress_ready():
            return None
        with self.tx() as c:
            row = (
                c.execute(
                    text("""SELECT j.id,j.request_id,j.organization_id,j.case_id,
                j.input_fingerprint,
                s.generation,s.sequence,s.stages,s.last_progress_at
                FROM workflow.jobs j JOIN workflow.stage_snapshots s
                ON s.job_id=j.id AND s.generation=j.lease_generation
                WHERE j.request_id=:id AND j.job_kind<>'skeleton' """),
                    dict(id=request_id),
                )
                .mappings()
                .first()
            )
            if row is None:
                return None
            return Observation(
                request_id=row["request_id"],
                job_id=row["id"],
                organization_id=row["organization_id"],
                case_id=row["case_id"],
                envelope_fingerprint=str(row["input_fingerprint"]),
                attempt_generation=row["generation"],
                sequence=row["sequence"],
                last_progress_at=row["last_progress_at"],
                stages=row["stages"],
            )
