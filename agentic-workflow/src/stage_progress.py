"""Bounded observational frames; no database or provider authority."""

import json

from src.contracts.progress import Stage, StageFrame


class Reporter:
    def __init__(self, write=None):
        self.sequence = 0
        self.write = write or (lambda frame: print(json.dumps(frame), flush=True))
        self.current = None

    def __call__(self, stage, state, completed, total, member_id=None):
        self.sequence += 1
        frame = StageFrame(
            sequence=self.sequence,
            stage=stage,
            state=state,
            completed=completed,
            total=total,
            member_id=member_id,
        )
        self.current = frame
        self.write(frame.model_dump(mode="json"))

    def fail(self):
        if self.current and self.current.state == "running":
            f = self.current
            self(f.stage, "failed", f.completed, f.total, f.member_id)


class Tracker:
    """Supervisor validates membership, monotonic counters and immutable totals."""

    def __init__(self, envelope):
        self.members = {str(m["case_id"]) for m in envelope.context.registry}
        self.documents = {
            str(d.document_id) for d in envelope.documents if d.profile == "pdf"
        }
        self.sequence = 0
        self.stages = {}
        self.pdf = envelope.transport_version == "durable-business-v4"

    def accept(self, raw):
        frame = StageFrame.model_validate(raw)
        if frame.sequence <= self.sequence:
            raise ValueError("out_of_order_progress")
        if (
            frame.member_id is not None
            and str(frame.member_id) not in self.members | self.documents
        ):
            raise ValueError("unknown_progress_member")
        expected = (
            len(self.documents)
            if frame.stage == "extraction" and self.pdf
            else len(self.members)
            if frame.stage in {"extraction", "matching"}
            else 1
        )
        if frame.total != expected:
            raise ValueError("invalid_progress_cohort")
        old = self.stages.get(frame.stage)
        if old is None and frame.state != "running":
            raise ValueError("stage_not_started")
        prerequisite = {
            "matching": "extraction",
            "reconciliation": "matching",
            "outcomes": "reconciliation",
        }.get(frame.stage)
        if prerequisite and (
            prerequisite not in self.stages
            or frame.stage in {"reconciliation", "outcomes"}
            and self.stages[prerequisite].state != "completed"
        ):
            raise ValueError("invalid_stage_order")
        if old and (
            old.total != frame.total
            or old.completed > frame.completed
            or old.failed > frame.failed
            or old.state == "completed"
        ):
            raise ValueError("regressive_progress")
        running = int(
            frame.state == "running" and frame.completed + frame.failed < frame.total
        )
        failed = frame.failed or int(frame.state == "failed")
        if frame.completed + running + failed > frame.total:
            raise ValueError("invalid_progress_count")
        self.stages[frame.stage] = Stage(
            stage=frame.stage,
            state=frame.state,
            unit="member_work",
            total=frame.total,
            completed=frame.completed,
            running=running,
            failed=failed,
            queued=frame.total - frame.completed - running - failed,
        )
        self.sequence = frame.sequence
        return [s.model_dump(mode="json") for s in self.stages.values()]
