"""One user-visible commit = one PostgreSQL transaction."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
import logging

import psycopg

from application_state.cli import assert_connection_at_head
from application_state.engine import connect


_LOG = logging.getLogger(__name__)
_after_commit: ContextVar[tuple[psycopg.Connection, dict[Callable[[], None], None]] | None] = ContextVar(
    "application_state_after_commit", default=None,
)


def after_commit(conn: psycopg.Connection, callback: Callable[[], None]) -> None:
    """Register a best-effort hint for this managed transaction only."""
    owner = _after_commit.get()
    if owner is not None and owner[0] is conn:
        owner[1][callback] = None


@contextmanager
def transaction_with_commit_hints(conn: psycopg.Connection) -> Iterator[psycopg.Connection]:
    """Own a top-level commit on a fresh or idle connection."""
    callbacks: dict[Callable[[], None], None] = {}
    token = _after_commit.set((conn, callbacks))
    try:
        with conn.transaction():
            yield conn
    finally:
        _after_commit.reset(token)
    for callback in callbacks:
        try:
            callback()
        except Exception as exc:
            _LOG.warning("Post-commit hint failed (%s)", type(exc).__name__)


@contextmanager
def unit_of_work(dsn: str | None = None) -> Iterator[psycopg.Connection]:
    conn = connect(dsn)
    try:
        with transaction_with_commit_hints(conn):
            yield conn
    finally:
        conn.close()


@contextmanager
def checked_unit_of_work(dsn: str | None = None) -> Iterator[psycopg.Connection]:
    """Check the live schema on the transaction that will use it."""
    with unit_of_work(dsn) as conn:
        assert_connection_at_head(conn)
        yield conn
