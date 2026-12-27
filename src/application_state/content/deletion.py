"""Permanent removal of World-owned Adventures and Pages under the document lock."""
from collections.abc import Callable
from hashlib import sha256
from uuid import UUID

from application_state.loose_ends.scene_pins import remove_adventure_pins, review_adventure_pins
from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.unit_of_work import checked_unit_of_work


def document_deletion(*, page: bool, world_id: str, document_id: UUID, authorize: Callable[[], None],
                       confirmation: str | None = None) -> dict:
    label = "Page" if page else "Adventure"
    kind = "worldbuilding_source" if page else "plan"
    with checked_unit_of_work() as conn:
        row = conn.execute(
            """SELECT object_revision, current_revision_id, created_at
               FROM content.work_object WHERE work_object_id=%s AND world_id=%s
               AND kind=%s AND (kind='worldbuilding_source' OR campaign_id IS NULL) AND target_session IS NULL
               AND status='active' FOR UPDATE""", (document_id, world_id, kind),
        ).fetchone()
        if not row:
            raise ApplicationStateNotFoundError(f"{label} not found in this World.")
        authorize()
        if page:
            metadata = conn.execute(
                """SELECT connected_page_operation_id, recap_session FROM content.page_metadata
                   WHERE work_object_id=%s FOR UPDATE""", (document_id,),
            ).fetchone()
            if not metadata or any(value is not None for value in metadata) or conn.execute(
                """SELECT 1 FROM workspace.guest_release_source_binding WHERE work_object_id=%s
                   UNION ALL SELECT 1 FROM agent.lore_page_confirmation WHERE document_id=%s
                   UNION ALL SELECT 1 FROM content.connected_page_operation WHERE page_id=%s LIMIT 1""",
                (document_id, document_id, document_id),
            ).fetchone():
                raise ApplicationStateConflictError("Page linked to a guest release, recap or publication.")
        elif conn.execute(
            """SELECT 1 FROM play.run WHERE playable_work_object_id=%s
               UNION ALL SELECT 1 FROM combat.scene_template WHERE document_id=%s
               LIMIT 1""", (document_id, document_id),
        ).fetchone():
            raise ApplicationStateConflictError("This Adventure has a saved session or encounter template.")
        draft = conn.execute(
            """SELECT working_copy_revision, content_sha256 FROM content.working_copy
               WHERE work_object_id=%s FOR UPDATE""", (document_id,),
        ).fetchone()
        stamp = f"{kind}:{world_id}:{document_id}:{row[0]}:{row[1]}:{row[2].isoformat()}:{draft}"
        pin_count, pin_stamp = (0, "") if page else review_adventure_pins(conn, world_id, document_id)
        if pin_stamp:
            stamp += f":{pin_stamp}"
        token = sha256(stamp.encode()).hexdigest()
        result = {"world_id": world_id, "document_id": str(document_id), "revision": row[0]}
        if confirmation is None:
            return {**result, "confirmation": token, **({"scene_pin_count": pin_count} if not page else {})}
        if token != confirmation:
            raise ApplicationStateConflictError(f"{label} changed. Review it again before deleting.")
        if page:
            conn.execute("SELECT set_config('dmb.page_layout_writer', %s, true)", (str(document_id),))
        conn.execute("DELETE FROM content.working_copy WHERE work_object_id=%s", (document_id,))
        conn.execute("UPDATE content.work_object SET current_revision_id=NULL WHERE work_object_id=%s", (document_id,))
        conn.execute(
            """DELETE FROM content.page_presentation p USING content.work_revision r
               WHERE p.work_revision_id=r.work_revision_id AND r.work_object_id=%s""", (document_id,),
        )
        conn.execute("DELETE FROM content.work_revision WHERE work_object_id=%s", (document_id,))
        if page:
            conn.execute("DELETE FROM content.page_layout_writer_profile WHERE work_object_id=%s", (document_id,))
            conn.execute("DELETE FROM content.page_metadata WHERE work_object_id=%s", (document_id,))
        else:
            remove_adventure_pins(conn, world_id, document_id)
        conn.execute("DELETE FROM content.work_object WHERE work_object_id=%s", (document_id,))
        authorize()
        return {**result, "deleted": True}
