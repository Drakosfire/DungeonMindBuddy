"""Executor exclusion for native recap admissions."""

from __future__ import annotations

from contextlib import ExitStack, closing, contextmanager
import fcntl
import hashlib
import os
from pathlib import Path
from typing import Iterator

import psycopg

from application_state.engine import connect
from application_state.errors import ApplicationStateUnavailableError


class NativeRecapExecutionConflict(RuntimeError):
    pass


class NativeRecapExecutionLock:
    def __init__(self, directory: Path) -> None:
        self.directory = Path(directory)

    @contextmanager
    def exclusive(self, admission_id: str) -> Iterator[None]:
        """Exclude local executors; Core fences durable effects across hosts."""
        if self.directory.is_symlink():
            raise NativeRecapExecutionConflict("execution_lock_directory_invalid")
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        lock_path = self.directory / (
            hashlib.sha256(admission_id.encode()).hexdigest() + ".lock"
        )
        descriptor = os.open(lock_path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise NativeRecapExecutionConflict("operation_busy") from exc
            yield
        finally:
            os.close(descriptor)


@contextmanager
def hosted_native_recap_lock(admission_id: str) -> Iterator[None]:
    """Hold one session lock per admission until the dedicated connection closes."""
    with ExitStack() as stack:
        try:
            connection = stack.enter_context(closing(connect()))
            connection.autocommit = True
            row = connection.execute(
                "SELECT pg_try_advisory_lock(hashtextextended(%s, 0))",
                ("native-recap-admission:" + admission_id,),
            ).fetchone()
        except (ApplicationStateUnavailableError, psycopg.Error) as exc:
            raise NativeRecapExecutionConflict("execution_lock_unavailable") from exc
        if row is None:
            raise NativeRecapExecutionConflict("execution_lock_unavailable")
        if not row[0]:
            raise NativeRecapExecutionConflict("operation_busy")
        yield
