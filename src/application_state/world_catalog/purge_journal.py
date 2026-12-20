"""Private WorldKeeper acknowledgement callback for an authenticated operation."""

from uuid import UUID

from dungeonmind.domain.canonical import canonical_sha256
from psycopg.types.json import Jsonb

from application_state.errors import ApplicationStateIntegrityError, ApplicationStateNotFoundError
from application_state.world_catalog.purge_transactions import purge_transaction


def pin_receipt_sha256(
    purge_id: str, digest: str, *, actor_subject: str, operation_id: UUID
) -> str:
    """Bind owner and operation from the host before passing this callback.

    Commit independently of readback so a failed comparison cannot roll back
    the first acknowledgement. The caller must not hold the journal row lock.
    WorldKeeper compares the returned value with its validated digest.
    """
    with purge_transaction() as conn:
        row = conn.execute(
            """SELECT acknowledgement_sha256 FROM workspace.purge_operation
               WHERE operation_id=%s AND owner_subject=%s AND purge_id=%s
               FOR UPDATE""",
            (operation_id, actor_subject, purge_id),
        ).fetchone()
        if row is None:
            raise ApplicationStateNotFoundError("Purge operation not found.")
        if row[0] is not None:
            return row[0]
        conn.execute(
            """UPDATE workspace.purge_operation SET acknowledgement_sha256=%s
               WHERE operation_id=%s""",
            (digest, operation_id),
        )
        return digest


def store_verified_receipt(*, actor_subject: str, operation_id: UUID, purge_id: str, receipt: dict | None) -> None:
    """Store only independently read evidence matching the previously pinned digest."""
    if receipt is None:
        raise ApplicationStateIntegrityError("Missing verified native receipt.")
    with purge_transaction() as conn:
        pinned = conn.execute("""
            SELECT acknowledgement_sha256, receipt FROM workspace.purge_operation
            WHERE operation_id=%s AND owner_subject=%s AND purge_id=%s FOR UPDATE
        """, (operation_id, actor_subject, purge_id)).fetchone()
        if pinned is None or pinned[0] != canonical_sha256(receipt) or (
                pinned[1] is not None and canonical_sha256(pinned[1]) != pinned[0]):
            raise ApplicationStateIntegrityError("Native receipt differs from its acknowledgement.")
        if pinned[1] is None:
            conn.execute("UPDATE workspace.purge_operation SET receipt=%s WHERE operation_id=%s",
                         (Jsonb(receipt), operation_id))
