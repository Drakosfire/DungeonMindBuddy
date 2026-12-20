"""Final transaction only. Remove saved work after dependent domains have been cleared."""

from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from application_state.errors import ApplicationStateConflictError
from application_state.media_deletion import check_foreign_image_links
from application_state.world_catalog.purge_transactions import purge_transaction
from application_state.world_catalog.purge import WorldBinding, _lock_review_binding, require_world_reservation
from application_state.world_catalog.purge_content import CONVERSATION_CONFLICT
from application_state.world_catalog.purge_sessions import SESSION_CONFLICT


def finish_world_cleanup(binding: WorldBinding, operation_id: UUID, verified_receipt: dict) -> None:
    """Commit APP retirement after native verification and public image erasure.

    Only the trusted coordinator supplies the verified native receipt. A
    lost commit response can be retried after the catalog entry disappears.
    Conversation file erasure must still be drained after commit.
    """
    actor, world, space = binding.owner_subject, binding.managed_world_id, binding.space_id
    try:
        with purge_transaction() as conn:
            row = conn.execute("""
                SELECT cleaned_at, request FROM workspace.purge_operation
                WHERE operation_id=%s AND owner_subject=%s AND world_id=%s AND space_id=%s
                  AND request->>'target_kind'='world' AND receipt=%s
                FOR UPDATE NOWAIT
            """, (operation_id, actor, world, space, Jsonb(verified_receipt))).fetchone()
            if row is None:
                raise ApplicationStateConflictError("Expected the verified World removal receipt.")
            require_world_reservation(binding, row[1])
            if row[0] is not None:
                if conn.execute("SELECT 1 FROM workspace.managed_world WHERE world_id=%s", (world,)).fetchone():
                    raise ApplicationStateConflictError("World still present after recorded cleanup.")
                return
            # Row-level NOWAIT alone can still queue behind Create's table
            # lock. Take the final write modes before the alias scan to avoid
            # two concurrent cleanups upgrading SHARE locks against each other.
            conn.execute("LOCK TABLE workspace.managed_world IN ROW EXCLUSIVE MODE NOWAIT")
            conn.execute("LOCK TABLE workspace.world_native_binding IN SHARE ROW EXCLUSIVE MODE NOWAIT")
            if _lock_review_binding(conn, actor, world) != binding:
                raise ApplicationStateConflictError("World binding changed before cleanup.")
            conn.execute("UPDATE workspace.purge_operation SET cleaned_at=clock_timestamp() WHERE operation_id=%s",
                         (operation_id,))
            remove_saved_work(conn, binding, operation_id)
            conn.execute("SELECT workspace.remove_world_catalog(%s,%s,%s,%s,%s,%s)",
                         (operation_id, actor, world, space, binding.catalog_revision, binding.binding_version))
    except psycopg.errors.LockNotAvailable as exc:
        raise ApplicationStateConflictError("World cleanup is busy. Retry this operation.") from exc


def remove_saved_work(conn: psycopg.Connection, binding: WorldBinding, operation_id: UUID) -> None:
    """Run under the reauthorized owner lock following verified native receipt recovery.

    The coordinator owns the transaction and must roll back on any failure.
    APP 0264 checks saved work and retires support at transaction end.
    """
    world = binding.managed_world_id
    if conn.autocommit or not conn.execute(
        """SELECT 1 FROM workspace.purge_operation p
           JOIN workspace.managed_world w USING (world_id, owner_subject)
           JOIN workspace.world_native_binding b USING (world_id)
           WHERE p.operation_id=%s AND p.world_id=%s AND p.owner_subject=%s AND p.space_id=%s
             AND b.native_world_id=p.space_id AND b.binding_version=%s AND w.revision=%s
             AND p.request->>'target_kind'='world' AND p.receipt IS NOT NULL
             AND p.cleaned_at IS NOT NULL AND p.phase_xid=pg_current_xact_id_if_assigned()
             AND current_setting('transaction_isolation')='read committed'
           FOR UPDATE OF w,b NOWAIT""",
        (operation_id, world, binding.owner_subject, binding.space_id,
         binding.binding_version, binding.catalog_revision),
    ).fetchone():
        raise ApplicationStateConflictError("Expected the current World cleanup transaction.")

    check_foreign_image_links(conn, world)
    conn.execute("SELECT workspace.remove_world_images(%s,%s,%s)", (operation_id, binding.owner_subject, world))

    # Exclude new inbound foreign keys. A fresh snapshot after the parent
    # locks sees children committed while acquiring them. Lock existing
    # ingest rows too, since changing only their World does not recheck FKs.
    for table in ("content.work_object", "content.work_revision"):
        conn.execute(f"SELECT count(*) FROM (SELECT 1 FROM {table} WHERE world_id=%s FOR UPDATE NOWAIT) locked",
                     (world,))
    crossed = conn.execute(
        """SELECT bool_or(owner IS DISTINCT FROM source OR owner IS DISTINCT FROM revision)
           FROM (
               SELECT d.world_id AS owner, w.world_id AS source, r.world_id AS revision
               FROM ingest.document_revision_work d
               JOIN content.work_object w ON w.work_object_id=d.source_id
               JOIN content.work_revision r ON r.work_revision_id=d.revision_id
               WHERE %s IN (d.world_id, w.world_id, r.world_id)
               FOR UPDATE OF d NOWAIT
           ) locked""", (world,),
    ).fetchone()[0]
    if crossed:
        raise ApplicationStateConflictError("A saved work dependency crosses World boundaries.")

    _remove_conversations(conn, world)
    _remove_sessions(conn, world)

    # These document links have no FK to stop an accidental orphan.
    # The coordinator must exclude new publication and Play writes first.
    if conn.execute(
        """SELECT 1 FROM content.connected_page_operation c
             JOIN content.work_object w ON w.work_object_id=c.page_id
             WHERE %(world)s IN (c.world_id, w.world_id) AND c.world_id IS DISTINCT FROM w.world_id
           UNION ALL SELECT 1 FROM content.connected_page_operation c
             JOIN content.page_metadata m ON m.connected_page_operation_id=c.operation_id
             JOIN content.work_object w USING (work_object_id)
             WHERE %(world)s IN (c.world_id, w.world_id) AND c.world_id IS DISTINCT FROM w.world_id
           UNION ALL SELECT 1 FROM play.run p JOIN content.work_object w ON w.work_object_id=p.playable_work_object_id
             WHERE w.world_id=%(world)s
           UNION ALL SELECT 1 FROM agent.lore_page_confirmation a
             JOIN content.work_object w ON w.work_object_id=a.document_id
             WHERE w.world_id=%(world)s LIMIT 1""", {"world": world},
    ).fetchone():
        raise ApplicationStateConflictError("A saved work dependency remains.")

    # Release the Page's layout protection before its working copy. These
    # statements operate on the entire selection, independent of page count.
    for table in ("page_layout_writer_profile", "working_copy", "page_metadata"):
        conn.execute(
            f"""DELETE FROM content.{table} child USING content.work_object w
                WHERE w.world_id=%s AND child.work_object_id=w.work_object_id""", (world,),
        )
    conn.execute(
        """DELETE FROM content.page_presentation p USING content.work_revision r
           WHERE r.world_id=%s AND p.work_revision_id=r.work_revision_id""", (world,),
    )
    conn.execute("DELETE FROM ingest.statement_proposal_operation WHERE world_id=%s", (world,))
    conn.execute("DELETE FROM content.connected_page_operation WHERE world_id=%s", (world,))
    # Heads reference revisions and revisions reference documents. Delete
    # both in one statement so the immediate NO ACTION constraints see the
    # final state without a forbidden UPDATE to clear the head.
    conn.execute(
        """WITH removed AS (DELETE FROM content.work_revision WHERE world_id=%s)
           DELETE FROM content.work_object WHERE world_id=%s""", (world, world),
    )
    if conn.execute(
        """SELECT 1 FROM content.work_object WHERE world_id=%(world)s
           UNION ALL SELECT 1 FROM content.work_revision WHERE world_id=%(world)s
           UNION ALL SELECT 1 FROM content.connected_page_operation WHERE world_id=%(world)s
           UNION ALL SELECT 1 FROM ingest.statement_proposal_operation WHERE world_id=%(world)s
           UNION ALL SELECT 1 FROM ingest.document_revision_work WHERE world_id=%(world)s LIMIT 1""",
        {"world": world},
    ).fetchone():
        raise ApplicationStateConflictError("Saved World work remains after cleanup.")


def _remove_sessions(conn, world: str) -> None:
    """Only called inside the checked saved-work transaction, before releasing its sources."""
    # The source pins and active scope have no ownership FK. Exclude changes
    # from foreign sessions until commit, without waiting on busy writers.
    conn.execute("""LOCK TABLE play.run, play.run_manifest, play.run_edition, play.active_run
                    IN SHARE MODE NOWAIT""")
    if conn.execute("SELECT EXISTS (" + SESSION_CONFLICT + ")", {"world": world}).fetchone()[0]:
        raise ApplicationStateConflictError("A session or encounter crosses World boundaries.")
    for table in ("run_scene_encounter", "run_scene_cancellation", "mechanics_adoption", "scene_template_cancellation"):
        conn.execute(f"DELETE FROM combat.{table} WHERE world_id=%s", (world,))
    for table in ("scene_roster_receipt", "scene_template_version"):
        conn.execute(f"""DELETE FROM combat.{table} h USING combat.scene_template t
                         WHERE h.encounter_id=t.encounter_id AND t.world_id=%s""", (world,))
    for table in ("scene_template", "encounter"):
        conn.execute(f"DELETE FROM combat.{table} WHERE world_id=%s", (world,))
    for table in ("active_run", "prepared_table_receipt", "session_review_revision", "run_edition_revision",
                  "run_manifest"):
        conn.execute(f"""DELETE FROM play.{table} h USING play.run r
                         WHERE h.run_id=r.run_id AND r.world_id=%s""", (world,))
    # The edition head FK is deferred until both ends have been removed.
    for table in ("scene_edit_proposal", "session_preparation", "session_creation_cancellation", "run_edition", "run"):
        conn.execute(f"DELETE FROM play.{table} WHERE world_id=%s", (world,))


def _remove_conversations(conn, world: str) -> None:
    if conn.execute("SELECT EXISTS (" + CONVERSATION_CONFLICT + ")", {"world": world}).fetchone()[0]:
        raise ApplicationStateConflictError("Conversation history crosses World boundaries.")
    # The existing erasure trigger retires turns, proposals and recovery
    # records and enqueues evidence before releasing each conversation.
    conn.execute("""UPDATE agent.conversation SET status='trashed', archived_at=coalesce(archived_at,now())
                    WHERE world_id=%s AND status<>'trashed'""", (world,))
    conn.execute("DELETE FROM agent.conversation WHERE world_id=%s", (world,))
    for table in ("command_resolution", "command_receipt", "import_receipt", "world_state"):
        conn.execute(f"DELETE FROM agent.{table} WHERE world_id=%s", (world,))
    conn.execute("DELETE FROM plan_action.action WHERE world_id=%s", (world,))
