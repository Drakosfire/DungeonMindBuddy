"""Lease APP sessions only for the lifetime of a World deletion request."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock

import psycopg

from application_state.cli import assert_connection_at_head
from application_state.engine import connect
from application_state.unit_of_work import checked_unit_of_work


class _Sessions:
    def __init__(self):
        self.lock = Lock()
        self.idle: list[psycopg.Connection] = []
        self.closed = False

    def take(self):
        with self.lock:
            if self.idle:
                return self.idle.pop()
        return connect()

    def release(self, conn):
        # A cancelled request can finish before its worker thread returns.
        with self.lock:
            if not self.closed and conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE:
                self.idle.append(conn)
                return
        conn.close()

    def close(self):
        with self.lock:
            self.closed = True
            idle, self.idle = self.idle, []
        for conn in idle:
            conn.close()


_sessions: ContextVar[_Sessions | None] = ContextVar("world_deletion_sessions", default=None)


@contextmanager
def deletion_connections() -> Iterator[None]:
    sessions = _Sessions()
    token = _sessions.set(sessions)
    try:
        yield
    finally:
        _sessions.reset(token)
        sessions.close()


@contextmanager
def purge_transaction(dsn: str | None = None) -> Iterator[psycopg.Connection]:
    """Never share transactions, settlement credentials, or failed connections."""
    sessions = _sessions.get()
    if sessions is None or dsn is not None:
        with checked_unit_of_work(dsn) as conn:
            yield conn
        return
    conn = sessions.take()
    try:
        with conn.transaction():
            assert_connection_at_head(conn)
            yield conn
    except BaseException:
        conn.close()
        raise
    else:
        sessions.release(conn)
