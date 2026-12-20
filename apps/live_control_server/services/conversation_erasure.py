"""Drain file erasures recorded by the conversation database transaction."""

from __future__ import annotations

import asyncio
import logging
import os
import stat
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from uuid import UUID

import psycopg

from application_state.agent_conversation.service import _ready_dsn, evidence_connection
from application_state.errors import ApplicationStateError, ApplicationStateUnavailableError
from application_state.unit_of_work import unit_of_work
from application_state.world_catalog.purge_transactions import purge_transaction
from apps.live_control_server.config import ArtifactDataRootError, artifact_data_root

_EVIDENCE_DIRECTORIES = {
    "prompt": "agent_request_evidence",
    "failure": "agent_failure_evidence",
}
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_LOG = logging.getLogger(__name__)



@contextmanager
def register_private_evidence(
    owner: tuple[str, UUID], *, kind: str, evidence_id: UUID,
) -> Iterator[None]:
    """Commit an owned file handle first, then fence its creation against deletion."""
    world_id, conversation_id = owner
    with evidence_connection() as conn:
        with conn.transaction():
            conn.execute("""
                INSERT INTO agent.conversation_evidence_file
                    (world_id, conversation_id, evidence_id, kind)
                VALUES (%s, %s, %s, %s)
            """, (world_id, conversation_id, evidence_id, kind))
        with conn.transaction():
            parent = conn.execute("""
                SELECT workspace.check_world_write(world_id, false) FROM agent.conversation
                WHERE world_id=%s AND conversation_id=%s FOR KEY SHARE
            """, (world_id, conversation_id)).fetchone()
            if parent is None:
                raise ApplicationStateUnavailableError("Conversation evidence owner is unavailable.")
            # The erasure transaction must wait for this lock before opening
            # its outbox. No file can be created after the parent vanishes.
            yield


def _erase_file(kind: str, evidence_id: UUID) -> None:
    directory_name = _EVIDENCE_DIRECTORIES[kind]
    with ExitStack() as stack:
        directory = os.open(artifact_data_root(), _DIRECTORY_FLAGS)
        stack.callback(os.close, directory)
        for name in ("out", directory_name):
            try:
                directory = os.open(name, _DIRECTORY_FLAGS, dir_fd=directory)
            except FileNotFoundError:
                return
            stack.callback(os.close, directory)
        info = os.fstat(directory)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise PermissionError("Evidence directory is not private")
        try:
            os.unlink(f"{evidence_id}.json", dir_fd=directory)
        except FileNotFoundError:
            pass
        os.fsync(directory)


def _erase_rows(conn, rows):
    removed, deferred = [], []
    for target, kind, evidence_id in rows:
        try:
            _erase_file(kind, evidence_id)
        except (OSError, ArtifactDataRootError) as exc:
            _LOG.warning("Conversation evidence cleanup deferred: %s", type(exc).__name__)
            deferred.append((target, kind, evidence_id))
        else:
            removed.append((target, kind, evidence_id))
    with conn.cursor() as cursor:
        if removed:
            cursor.executemany("""
                DELETE FROM agent.conversation_erasure_file
                WHERE conversation_id=%s AND kind=%s AND evidence_id=%s
            """, removed)
        if deferred:
            cursor.executemany("""
                UPDATE agent.conversation_erasure_file
                SET retry_after = clock_timestamp() + interval '5 minutes'
                WHERE conversation_id=%s AND kind=%s AND evidence_id=%s
            """, deferred)


def finish_world_conversation_erasure(*, actor_subject: str, world_id: str, operation_id: UUID) -> bool:
    """After commit, retry only this owner's durable pending files. False means retry later."""
    after = None
    while True:
        with purge_transaction() as conn:
            if conn.execute("""
                SELECT FROM workspace.purge_operation WHERE operation_id=%s AND owner_subject=%s
                    AND world_id=%s AND request->>'target_kind'='world'
                    AND receipt IS NOT NULL AND cleaned_at IS NOT NULL
            """, (operation_id, actor_subject, world_id)).fetchone() is None:
                raise ApplicationStateUnavailableError("Completed World cleanup receipt unavailable.")
            # Advance even past failures. Do not starve later rows or loop on
            # an inaccessible file. The existing background worker can race us.
            rows = conn.execute("""
                SELECT conversation_id, kind, evidence_id FROM agent.conversation_erasure_file
                WHERE world_operation_id=%s AND (%s::uuid IS NULL OR
                    (conversation_id,kind,evidence_id) > (%s,%s,%s))
                ORDER BY conversation_id,kind,evidence_id LIMIT 64 FOR UPDATE SKIP LOCKED
            """, (operation_id, after[0] if after else None, *(after or (None, None, None)))).fetchall()
            _erase_rows(conn, rows)
            if len(rows) < 64:
                return conn.execute("""
                    SELECT FROM agent.conversation_erasure_file WHERE world_operation_id=%s LIMIT 1
                """, (operation_id,)).fetchone() is None
            after = rows[-1]


def _drain(conversation_id: UUID | None = None) -> bool:
    with unit_of_work(_ready_dsn()) as conn:
        rows = conn.execute(
            "SELECT * FROM agent.lock_conversation_erasure_files(%s)", (conversation_id,),
        ).fetchall()
        _erase_rows(conn, rows)
        if conversation_id is None:
            return not rows
        return conn.execute("""
            SELECT NOT EXISTS (SELECT 1 FROM agent.conversation_erasure_file WHERE conversation_id=%s)
        """, (conversation_id,)).fetchone()[0]


def finish_conversation_erasure(conversation_id: UUID) -> None:
    try:
        if _drain(conversation_id):
            return
    except (OSError, ArtifactDataRootError, psycopg.Error) as exc:
        _LOG.warning("Conversation evidence cleanup deferred: %s", type(exc).__name__)
        raise ApplicationStateUnavailableError("Deletion is finishing. Retry to check its result.") from exc
    raise ApplicationStateUnavailableError("Deletion is finishing. Retry to check its result.")


async def recover_conversation_erasures(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            await asyncio.to_thread(_drain)
        except (ApplicationStateError, OSError, ArtifactDataRootError, psycopg.Error) as exc:
            _LOG.warning("Conversation evidence cleanup deferred: %s", type(exc).__name__)
        try:
            await asyncio.wait_for(stop.wait(), timeout=60)
        except TimeoutError:
            continue
