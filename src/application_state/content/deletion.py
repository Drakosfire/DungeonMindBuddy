"""Permanent removal of World-owned Adventures under the session admission lock."""
from collections.abc import Callable
from hashlib import sha256
from uuid import UUID

from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.unit_of_work import checked_unit_of_work


def adventure_deletion(*, world_id: str, document_id: UUID, authorize: Callable[[], None],
                       confirmation: str | None = None) -> dict:
    with checked_unit_of_work() as conn:
        row = conn.execute(
            """SELECT object_revision, current_revision_id, created_at
               FROM content.work_object WHERE work_object_id=%s AND world_id=%s
               AND kind='plan' AND campaign_id IS NULL AND target_session IS NULL
               AND status='active' FOR UPDATE""", (document_id, world_id),
        ).fetchone()
        if not row:
            raise ApplicationStateNotFoundError("Adventure not found in this World.")
        authorize()
        if conn.execute(
            """SELECT 1 FROM play.run WHERE playable_work_object_id=%s
               UNION ALL SELECT 1 FROM combat.scene_template WHERE document_id=%s
               LIMIT 1""", (document_id, document_id),
        ).fetchone():
            raise ApplicationStateConflictError("This Adventure has a saved session or encounter template.")
        draft = conn.execute(
            """SELECT working_copy_revision, content_sha256 FROM content.working_copy
               WHERE work_object_id=%s FOR UPDATE""", (document_id,),
        ).fetchone()
        stamp = f"adventure:{world_id}:{document_id}:{row[0]}:{row[1]}:{row[2].isoformat()}:{draft}"
        token = sha256(stamp.encode()).hexdigest()
        result = {"world_id": world_id, "document_id": str(document_id), "revision": row[0]}
        if confirmation is None:
            return {**result, "confirmation": token}
        if token != confirmation:
            raise ApplicationStateConflictError("Adventure changed. Review it again before deleting.")
        conn.execute("DELETE FROM content.working_copy WHERE work_object_id=%s", (document_id,))
        conn.execute("UPDATE content.work_object SET current_revision_id=NULL WHERE work_object_id=%s", (document_id,))
        conn.execute(
            """DELETE FROM content.page_presentation p USING content.work_revision r
               WHERE p.work_revision_id=r.work_revision_id AND r.work_object_id=%s""", (document_id,),
        )
        conn.execute("DELETE FROM content.work_revision WHERE work_object_id=%s", (document_id,))
        conn.execute("DELETE FROM content.work_object WHERE work_object_id=%s", (document_id,))
        authorize()
        return {**result, "deleted": True}
