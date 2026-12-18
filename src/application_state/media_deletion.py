"""Serialize removal with new references, without holding a transaction during CDN I/O."""
from contextlib import contextmanager
from datetime import datetime
import re
from html import unescape
from uuid import UUID

from psycopg import errors

from application_state.engine import connect
from application_state.errors import ApplicationStateConflictError, ApplicationStateUnavailableError
from application_state.media import _read


def guard_links(conn, markdown: str) -> None:
    if "dmb" not in markdown and "&#" not in markdown:
        return
    for raw in sorted(set(re.findall(r"dmb-media:([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})", unescape(markdown)))):
        guard_asset(conn, UUID(raw))


def guard_asset(conn, asset_id: UUID) -> None:
    locked = conn.execute(
        "SELECT pg_try_advisory_xact_lock_shared(hashtextextended(%s,0))", ("media:" + str(asset_id),)
    ).fetchone()[0]
    if not locked:
        raise ApplicationStateConflictError("This image is being deleted. Retry after deletion finishes.")
    if not conn.execute("SELECT 1 FROM media.asset WHERE asset_id=%s", (asset_id,)).fetchone():
        raise ApplicationStateConflictError("This image was removed. Choose another image.")


def _check_links(conn, row):
    aid = row["asset_id"]
    owner = row["owner_id"]
    world = owner.removeprefix("hosted_world:") if owner.startswith("hosted_world:") else None
    link = str(aid)
    docs = conn.execute("""
        SELECT w.kind, w.title, w.world_id, w.status FROM content.work_object w
        LEFT JOIN content.work_revision r ON r.work_revision_id=w.current_revision_id
        LEFT JOIN content.working_copy c ON c.work_object_id=w.work_object_id
        WHERE strpos(r.markdown,%s)>0 OR strpos(c.markdown,%s)>0
        ORDER BY w.title LIMIT 5
    """, (link, link)).fetchall()
    uses = []
    for kind, title, wid, status in docs:
        name = {"plan": "Adventure", "runbook": "Runbook"}.get(kind, "Build")
        if not world or wid == world:
            name += f' “{title}”' + (" (Trash)" if status == "discarded" else "")
        uses.append(name)
    for location, query, value in (
        ("Graph entity", "SELECT entity_id FROM media.graph_depiction WHERE asset_id=%s", aid),
        ("Map entity", "SELECT entity_id FROM media.map_publication WHERE asset_id=%s", aid),
        ("Play run", "SELECT run_id FROM play.run_edition_revision WHERE strpos(markdown,%s)>0", link),
        ("Play run", "SELECT run_id FROM play.run p JOIN content.work_revision r ON r.work_revision_id=p.playable_work_revision_id WHERE strpos(r.markdown,%s)>0", link),
        ("Statblock", "SELECT statblock_id FROM mechanics_revision.operation WHERE state <> 'refused' AND strpos(payload::text,%s)>0", str(aid)),
        ("Variant portrait", "SELECT intent#>>'{base,statblock_id}' FROM agent.conversation_variant_portrait WHERE refusal IS NULL AND intent->>'portrait_asset_id'=%s", str(aid)),
        ("Build image preparation", "SELECT action_id FROM agent.build_proposal WHERE payload->>'schema_version'='dmb_build_image_preparation_v2' AND payload->>'asset_id'=%s", str(aid)),
    ):
        found = conn.execute(query + " LIMIT 1", (value,)).fetchone()
        if found:
            uses.append(f"{location} {found[0]}")
    if uses:
        raise ApplicationStateConflictError("Image in use. Remove its links first. " + ", ".join(uses))


@contextmanager
def removal(asset_id: UUID, owner: str, created: datetime, state: str):
    conn = connect()
    try:
        conn.autocommit = True
        if not conn.execute("SELECT pg_try_advisory_lock(hashtextextended(%s,0))", ("media:" + str(asset_id),)).fetchone()[0]:
            raise ApplicationStateConflictError("This image is being updated. Try again in a moment.")
        row = _read(conn, asset_id, owner)
        if row["created_at"] != created or row["state"] != state or state not in ("ready", "staged"):
            raise ApplicationStateConflictError("Image changed or is still saving. Refresh the library and try again.")
        _check_links(conn, row)
        if not conn.execute("""SELECT bool_and(has_table_privilege(t,'DELETE'))
                FROM unnest(ARRAY['media.asset','media.storage','media.visual_reading','media.map_original']) t""").fetchone()[0]:
            raise ApplicationStateUnavailableError("Image deletion needs database permissions. Your image is unchanged.")
        yield row
        with conn.transaction():
            locked = _read(conn, asset_id, owner, lock=True)
            if locked["state"] != state or locked["created_at"] != created:
                raise ApplicationStateConflictError("Image changed. Refresh the library and try again.")
            _check_links(conn, locked)
            conn.execute("DELETE FROM media.visual_reading WHERE asset_id=%s", (asset_id,))
            conn.execute("DELETE FROM media.map_original WHERE asset_id=%s", (asset_id,))
            conn.execute("DELETE FROM media.storage WHERE asset_id=%s", (asset_id,))
            conn.execute("DELETE FROM media.asset WHERE asset_id=%s AND owner_id=%s", (asset_id, owner))
    except errors.ForeignKeyViolation as exc:
        raise ApplicationStateConflictError("An image link was added. Refresh the library and try again.") from exc
    finally:
        conn.close()
