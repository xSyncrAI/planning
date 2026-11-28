"""Explicit aggregate publication; never invoked by application startup."""

import argparse
import hashlib
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

from database.settings import Target

# Administrative tools use the backend's strict public contract.
BACKEND = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
from src.evaluation_models import MAX_BYTES, Report, canonical, parse_report  # noqa: E402


def publish(connection, report: Report):
    """Caller owns the transaction. Role denial cannot be bypassed by payloads."""
    report = parse_report(canonical(report))
    raw = canonical(report)
    digest = hashlib.sha256(raw).hexdigest()
    c = connection
    c.exec_driver_sql("SET LOCAL ROLE xs_eval_publisher")
    c.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    args = dict(org=str(report.organization_id), run=str(report.run_id))
    # Serialize competing retries without granting UPDATE or granting label access.
    c.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
        dict(key=args["org"] + args["run"]),
    )
    existing = c.scalar(
        text(
            "SELECT digest FROM app.evaluation_reports "
            "WHERE organization_id=:org AND run_id=:run"
        ),
        args,
    )
    if existing is not None:
        if existing != digest:
            raise ValueError("evaluation_run_identity_conflict")
        return "already_published"
    for batch in report.batch_slices:
        if not c.scalar(
            text(
                "SELECT app.evaluation_batch_scope("
                "CAST(:org AS uuid),CAST(:batch AS uuid))"
            ),
            dict(org=args["org"], batch=str(batch.batch_id)),
        ):
            raise ValueError("invalid_evaluation_batch_scope")
    c.execute(
        text(
            "INSERT INTO app.evaluation_reports"
            "(organization_id,run_id,dataset_version,cohort,executed_at,digest,report) "
            "VALUES(:org,:run,:dataset,:cohort,:executed,:digest,"
            "CAST(:report AS jsonb))"
        ),
        dict(
            **args,
            dataset=report.dataset_version,
            cohort=report.cohort,
            executed=report.executed_at,
            digest=digest,
            report=raw.decode(),
        ),
    )
    for batch in report.batch_slices:
        c.execute(
            text(
                "INSERT INTO app.evaluation_batch_slices"
                "(organization_id,run_id,batch_id) "
                "VALUES(:org,:run,:batch)"
            ),
            dict(**args, batch=str(batch.batch_id)),
        )
    return "published"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    engine = None
    try:
        with Path(args.report).open("rb") as f:
            report = parse_report(f.read(MAX_BYTES + 1))
        target = Target.load(args.config)
        engine = create_engine(
            target.url("evaluator"), poolclass=NullPool, hide_parameters=True
        )
        with engine.begin() as c:
            status = publish(c, report)
        print(status)
    except Exception:
        # No raw payload, SQL, DSN, private input path or driver detail is echoed.
        print(
            "Evaluation publication failed; check report and publisher setup.",
            file=sys.stderr,
        )
        raise SystemExit(1) from None
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    main()
