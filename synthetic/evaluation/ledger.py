"""Transactional private accounting. Reservations survive crashes and are never released."""

import json
import os
import sqlite3
from contextlib import contextmanager
from decimal import Decimal

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.config import Configuration, money
from synthetic.evaluation.preparation import digest
from synthetic.evaluation.private import PrivateStore, canonical

TERMINAL = {"completed", "extraction_failed", "processing_failed", "abstained"}


class Ledger:
    def __init__(self, store: PrivateStore, frozen):
        self.store = store
        self.config = Configuration.parse(frozen["config"])
        self.frozen = frozen
        path = store.root / "ledger.sqlite3"
        directory = store._directory()
        try:
            try:
                fd = os.open(
                    "ledger.sqlite3", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory
                )
                os.close(fd)
            except FileExistsError:
                pass
        finally:
            os.close(directory)
        self.path = path
        with self.transaction() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS identity(freeze_digest TEXT PRIMARY KEY);
                CREATE TABLE IF NOT EXISTS executions(id TEXT PRIMARY KEY, plan TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS reservations(
                    execution_id TEXT REFERENCES executions(id), stage TEXT, ordinal INTEGER,
                    amount TEXT NOT NULL, PRIMARY KEY(execution_id,stage,ordinal));
                CREATE TABLE IF NOT EXISTS observations(
                    execution_id TEXT PRIMARY KEY REFERENCES executions(id),
                    state TEXT NOT NULL, payload TEXT NOT NULL);
            """)
            # executescript ends SQLite's implicit transaction: start explicitly.
            conn.execute("BEGIN IMMEDIATE")
            identity = conn.execute("SELECT freeze_digest FROM identity").fetchall()
            if identity and identity != [(frozen["freeze_digest"],)]:
                raise EvaluationError("ledger_freeze_mismatch")
            if not identity:
                conn.execute("INSERT INTO identity VALUES(?)", (frozen["freeze_digest"],))
                for entry in frozen["plan"]["executions"]:
                    conn.execute(
                        "INSERT INTO executions VALUES(?,?)", (entry["execution_id"], canonical(entry).decode())
                    )

    @contextmanager
    def transaction(self):
        # Validate every time; no trusting a replaced/symlinked database path.
        from synthetic.evaluation.private import guard_root

        guard_root(self.store.root, forbidden=self.store.forbidden)
        conn = sqlite3.connect(self.path, timeout=30)
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def reserve(self, execution_id, stage, ordinal):
        """True only for a newly reserved attempt. Duplicate/uncertain attempts MUST NOT redispatch."""
        provider = next((p for p in self.config.providers if p.stage == stage), None)
        if provider is None or type(ordinal) is not int or not 1 <= ordinal <= provider.max_attempts:
            raise EvaluationError("attempt_limit_exceeded")
        amount = money(provider.reserve_per_attempt_usd)
        with self.transaction() as conn:
            if not conn.execute("SELECT 1 FROM executions WHERE id=?", (execution_id,)).fetchone():
                raise EvaluationError("unplanned_execution")
            if conn.execute("SELECT 1 FROM observations WHERE execution_id=?", (execution_id,)).fetchone():
                raise EvaluationError("execution_already_terminal")
            args = (execution_id, stage, ordinal)
            if conn.execute(
                "SELECT 1 FROM reservations WHERE execution_id=? AND stage=? AND ordinal=?", args
            ).fetchone():
                return False
            previous = conn.execute(
                "SELECT count(*) FROM reservations WHERE execution_id=? AND stage=?", (execution_id, stage)
            ).fetchone()[0]
            if ordinal != previous + 1:
                raise EvaluationError("nonsequential_attempt")
            total = sum((Decimal(row[0]) for row in conn.execute("SELECT amount FROM reservations")), Decimal(0))
            if total + amount > money(self.config.spend_ceiling_usd):
                raise EvaluationError("evaluation_budget_exhausted")
            conn.execute("INSERT INTO reservations VALUES(?,?,?,?)", (*args, str(amount)))
        return True

    def observe(self, execution_id, state, payload):
        if state not in TERMINAL:
            raise EvaluationError("invalid_terminal_state")
        encoded = canonical(payload).decode()
        with self.transaction() as conn:
            if not conn.execute("SELECT 1 FROM executions WHERE id=?", (execution_id,)).fetchone():
                raise EvaluationError("unplanned_execution")
            old = conn.execute(
                "SELECT state,payload FROM observations WHERE execution_id=?", (execution_id,)
            ).fetchone()
            if old:
                if old != (state, encoded):
                    raise EvaluationError("conflicting_observation")
                return False
            conn.execute("INSERT INTO observations VALUES(?,?,?)", (execution_id, state, encoded))
        return True

    def snapshot(self):
        with self.transaction() as conn:
            rows = conn.execute(
                "SELECT e.id,e.plan,o.state,o.payload FROM executions e LEFT JOIN observations o "
                "ON e.id=o.execution_id ORDER BY e.id"
            ).fetchall()
            attempts = [
                dict(execution_id=e, stage=s, ordinal=n, amount=a)
                for e, s, n, a in conn.execute("SELECT * FROM reservations ORDER BY execution_id,stage,ordinal")
            ]
        return dict(
            executions=[
                dict(execution_id=i, plan=json.loads(p), state=s or "pending", observation=json.loads(o) if o else None)
                for i, p, s, o in rows
            ],
            reservations=attempts,
            observation_digest=digest(rows),
        )
