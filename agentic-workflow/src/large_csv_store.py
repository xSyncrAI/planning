"""Bounded large-CSV queue operations; no provider or application authority."""

import json
from uuid import uuid4, uuid5

from sqlalchemy import text

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.large_csv import BatchSnapshot, MatchingReceipt, MatchingTask


class LostCsvLease(ValueError):
    pass


def plan(snapshot):
    snapshot = BatchSnapshot.model_validate_json(canonical(snapshot))
    digest = fingerprint(snapshot)
    parent_id = uuid5(snapshot.snapshot_id, "large-csv:" + digest)
    case_ids = sorted(member["case_id"] for member in snapshot.context.registry)
    tasks = []
    size = snapshot.configuration.matching.limits.registry_cases
    for start in range(0, len(case_ids), size):
        members = case_ids[start : start + size]
        task = MatchingTask.model_validate_json(
            canonical(
                dict(
                    task_id=str(uuid5(parent_id, canonical(members))),
                    organization_id=str(snapshot.organization_id),
                    batch_id=str(snapshot.batch_id),
                    snapshot_id=str(snapshot.snapshot_id),
                    snapshot_fingerprint=digest,
                    case_ids=members,
                )
            )
        )
        task.verify_snapshot(snapshot, digest=digest)
        tasks.append(task)
    return snapshot, parent_id, tasks


class CsvStore:
    def __init__(self, durable_store):
        self.store = durable_store

    def sql(self, statement, **params):
        # Real normalized parents can require more than the legacy five-second
        # canonicalization budget. This remains below the existing lease and
        # execution deadlines and does not change any provider allowance.
        with self.store.tx() as connection:
            connection.exec_driver_sql("SET LOCAL statement_timeout='25s'")
            return connection.scalar(text(statement), params)

    def enqueue(self, snapshot):
        snapshot, parent_id, tasks = plan(snapshot)
        actual = self.sql(
            "SELECT workflow.enqueue_csv_batch(:id,CAST(:snapshot AS jsonb),"
            ":hash,CAST(:tasks AS jsonb))",
            id=parent_id,
            snapshot=canonical(snapshot),
            hash=fingerprint(snapshot),
            tasks=canonical([task.model_dump(mode="json") for task in tasks]),
        )
        if actual != parent_id:
            raise ValueError("csv_parent_identity_mismatch")
        return parent_id

    def claim(self):
        with self.store.tx() as connection:
            row = (
                connection.execute(
                    text("SELECT * FROM workflow.claim_csv_task(:token)"),
                    dict(token=uuid4()),
                )
                .mappings()
                .one_or_none()
            )
            return dict(row) if row else None

    def operation(self, job, operation, value=None):
        result = self.sql(
            "SELECT workflow.csv_task_operation(:id,:token,:generation,:op,"
            "CAST(:value AS jsonb))",
            id=job["id"],
            token=job["lease_token"],
            generation=job["lease_generation"],
            op=operation,
            value=canonical(value) if value is not None else None,
        )
        if not result or result.get("error"):
            raise LostCsvLease("csv_lost_lease")
        return result

    def read(self, job):
        snapshot = BatchSnapshot.model_validate_json(
            canonical(self.operation(job, "read"))
        )
        task = MatchingTask.model_validate_json(canonical(job["input_payload"]))
        task.verify_snapshot(snapshot)
        return snapshot, task

    def finish(self, job, receipt):
        snapshot, task = self.read(job)
        receipt = MatchingReceipt.model_validate_json(canonical(receipt))
        receipt.task.verify_snapshot(snapshot)
        if receipt.task != task:
            raise ValueError("csv_receipt_task_mismatch")
        return self.operation(job, "finish", receipt)

    def fail(self, job, code, *, retryable=False):
        return self.operation(job, "fail", dict(code=code, retryable=retryable))

    def status(self, org, parent_id):
        return self.sql(
            "SELECT workflow.csv_batch_status(:org,:id)", org=org, id=parent_id
        )

    def receipts(self, org, parent_id):
        state = self.status(org, parent_id)
        if state is None:
            return None
        if not all(task["state"] in {"completed", "failed"} for task in state["tasks"]):
            raise ValueError("csv_batch_incomplete")
        # A failed task has no complete receipt and cannot disappear from results.
        if any(task["state"] != "completed" for task in state["tasks"]):
            raise ValueError("csv_batch_task_failed")
        return [
            MatchingReceipt.model_validate_json(json.dumps(task["result"]))
            for task in state["tasks"]
        ]

    def matching(self, function, job, **extra):
        suffix = {
            "matching_claim": ",:case,:view",
            "matching_reserve": ",:investigation,:ordinal,CAST(:cost AS numeric)",
            "matching_record": ",:investigation,:ordinal,CAST(:record AS jsonb)",
            "matching_complete": ",:investigation,CAST(:result AS jsonb)",
        }[function]
        return self.sql(
            "SELECT workflow.csv_"
            + function
            + "(:task,:token,:generation"
            + suffix
            + ")",
            task=job["id"],
            token=job["lease_token"],
            generation=job["lease_generation"],
            **extra,
        )

    def claim_reconciliation(self):
        with self.store.tx() as connection:
            row = (
                connection.execute(
                    text("SELECT * FROM workflow.claim_csv_reconciliation(:token)"),
                    dict(token=uuid4()),
                )
                .mappings()
                .one_or_none()
            )
            return dict(row) if row else None

    def reconciliation_operation(self, job, operation, value=None):
        result = self.sql(
            "SELECT workflow.csv_reconciliation_operation"
            "(:id,:token,:generation,:op,CAST(:value AS jsonb))",
            id=job["parent_id"],
            token=job["lease_token"],
            generation=job["lease_generation"],
            op=operation,
            value=canonical(value) if value is not None else None,
        )
        if not result or result.get("error"):
            raise LostCsvLease("csv_lost_reconciliation_lease")
        return result

    def read_reconciliation(self, job):
        value = self.reconciliation_operation(job, "read")
        snapshot = BatchSnapshot.model_validate_json(canonical(value["snapshot"]))
        receipts = [
            MatchingReceipt.model_validate_json(canonical(r)) for r in value["receipts"]
        ]
        digest = fingerprint(snapshot)
        for receipt in receipts:
            receipt.task.verify_snapshot(snapshot, digest=digest)
        return snapshot, receipts, value["provider_attempts"]

    def finish_reconciliation(self, job, result):
        from src.contracts.large_csv import BatchOutcome

        snapshot, receipts, attempts = self.read_reconciliation(job)
        outcome = BatchOutcome.model_validate_json(canonical(result))
        outcome.verify_membership(snapshot, receipts)
        if outcome.provider_attempts != attempts:
            raise ValueError("csv_dispatch_accounting_mismatch")
        return self.reconciliation_operation(job, "finish", outcome)

    def outcome(self, org, parent_id):
        return self.sql("SELECT workflow.csv_outcome(:org,:id)", org=org, id=parent_id)

    def heartbeat(self, worker_id):
        return self.sql("SELECT workflow.csv_heartbeat(:worker)", worker=worker_id)

    def ready(self):
        return self.sql("SELECT workflow.csv_ready()")

    def summary(self, org, parent_id):
        return self.sql(
            "SELECT workflow.csv_batch_summary(:org,:id)", org=org, id=parent_id
        )
