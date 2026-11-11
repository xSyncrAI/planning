"""Normalizer-owned connections: bounded client waits even if PostgreSQL stalls."""

import time

import psycopg
from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url


class BoundedConnection(psycopg.Connection):
    io_timeout = 10.0
    deadline = None

    def wait(self, gen, interval=0.1, timeout=None):
        remaining = self.io_timeout
        if self.deadline is not None:
            remaining = min(remaining, max(0.001, self.deadline - time.monotonic()))
        if timeout is not None:
            remaining = min(remaining, timeout)
        try:
            return super().wait(gen, interval=interval, timeout=remaining)
        except psycopg.OperationalError:
            # The wait has unwound on this same owning thread. Close instead
            # of waiting for server-side cancellation/rollback on a dead peer.
            self.close()
            raise


def make_normalization_engine(settings):
    url = make_url(settings.url.get_secret_value())

    def connect():
        return BoundedConnection.connect(
            host=url.host,
            port=url.port or 5432,
            dbname=url.database,
            user=url.username,
            password=url.password,
            **{**dict(url.query), "connect_timeout": 5},
        )

    engine = create_engine(
        url,
        creator=connect,
        hide_parameters=True,
        pool_size=2,
        max_overflow=0,
        pool_timeout=5,
        pool_pre_ping=True,
    )

    @event.listens_for(engine, "checkin")
    def reset_bounds(connection, record):
        if connection is not None:
            connection.deadline = None
            connection.io_timeout = 10.0

    return engine
