"""Private WorldKeeper acknowledgement callback for an authenticated operation."""

from uuid import UUID

from application_state.errors import ApplicationStateNotFoundError
from application_state.unit_of_work import checked_unit_of_work


def pin_receipt_sha256(
    purge_id: str, digest: str, *, actor_subject: str, operation_id: UUID
) -> str:
    """Bind owner and operation from the host before passing this callback.

    Commit independently of readback so a failed comparison cannot roll back
    the first acknowledgement. The caller must not hold the journal row lock.
    WorldKeeper compares the returned value with its validated digest.
    """
    with checked_unit_of_work() as conn:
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
