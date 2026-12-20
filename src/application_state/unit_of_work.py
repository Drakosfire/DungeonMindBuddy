"""One user-visible commit = one PostgreSQL transaction."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

import psycopg

from application_state.cli import assert_connection_at_head
from application_state.engine import connect


@contextmanager
def unit_of_work(dsn: str | None = None) -> Iterator[psycopg.Connection]:
    conn = connect(dsn)
    try:
        with conn.transaction():
            yield conn
    finally:
        conn.close()


@contextmanager
def checked_unit_of_work(dsn: str | None = None) -> Iterator[psycopg.Connection]:
    """Check the live schema on the transaction that will use it."""
    with unit_of_work(dsn) as conn:
        assert_connection_at_head(conn)
        yield conn
