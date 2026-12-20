"""Serialize removal with new references, without holding a transaction during CDN I/O."""
from contextlib import contextmanager
from datetime import datetime
import re

from markdown_it import MarkdownIt
from uuid import UUID

from psycopg import errors

from application_state.engine import connect
from application_state.errors import ApplicationStateConflictError, ApplicationStateUnavailableError
from application_state.media import _read


def _references(markdown):
    if not markdown or ("dmb" not in markdown and "&" not in markdown):
        return set()
    # Resolve entities and reference-style destinations as the document writer does.
    return {
        UUID(match[1]) for token in MarkdownIt("commonmark").parse(markdown)
        for child in token.children or [] if child.type == "image"
        if (match := re.fullmatch(r"dmb-media:([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})", child.attrGet("src") or ""))
    }


def guard_links(conn, markdown: str) -> None:
    for asset_id in sorted(_references(markdown)):
        guard_asset(conn, asset_id)


def guard_asset(conn, asset_id: UUID) -> None:
    locked = conn.execute(
        "SELECT pg_try_advisory_xact_lock_shared(hashtextextended(%s,0))", ("media:" + str(asset_id),)
    ).fetchone()[0]
    if not locked:
        raise ApplicationStateConflictError("This image is being deleted. Retry after deletion finishes.")
    # Use the same transaction as the link write. The volatile guard
    # reads the claim after taking its shared World lock.
    try:
        row = conn.execute("""
            SELECT CASE WHEN starts_with(owner_id,'hosted_world:')
                        THEN workspace.check_world_write(substr(owner_id,length('hosted_world:')+1),false)
                   END FROM media.asset WHERE asset_id=%s
        """, (asset_id,)).fetchone()
    except (errors.LockNotAvailable, errors.ObjectNotInPrerequisiteState) as exc:
        raise ApplicationStateConflictError("The image's World is being removed.") from exc
    if row is None:
        raise ApplicationStateConflictError("This image was removed. Choose another image.")


def _check_links(conn, row):
    aid = row["asset_id"]
    owner = row["owner_id"]
    world = owner.removeprefix("hosted_world:") if owner.startswith("hosted_world:") else None
    link = str(aid)
    docs = conn.execute("""
        SELECT w.kind, w.title, w.world_id, w.status, r.markdown, c.markdown FROM content.work_object w
        LEFT JOIN content.work_revision r ON r.work_revision_id=w.current_revision_id
        LEFT JOIN content.working_copy c ON c.work_object_id=w.work_object_id
        WHERE strpos(r.markdown,%s)>0 OR strpos(c.markdown,%s)>0
        OR strpos(r.markdown,'&')>0 OR strpos(c.markdown,'&')>0
        ORDER BY w.title
    """, (link, link)).fetchall()
    uses = []
    for kind, title, wid, status, saved, draft in docs:
        if aid not in _references(saved) and aid not in _references(draft):
            continue
        name = {"plan": "Adventure", "runbook": "Runbook"}.get(kind, "Build")
        if not world or wid == world:
            name += f' “{title}”' + (" (Trash)" if status == "discarded" else "")
        uses.append(name)
        if len(uses) == 5:
            break
    runs = conn.execute("""
        SELECT run_id, markdown FROM play.run_edition_revision
        WHERE strpos(markdown,%s)>0 OR strpos(markdown,'&')>0
        UNION ALL
        SELECT run_id, r.markdown FROM play.run p
        JOIN content.work_revision r ON r.work_revision_id=p.playable_work_revision_id
        WHERE strpos(r.markdown,%s)>0 OR strpos(r.markdown,'&')>0
    """, (link, link))
    for run_id, source in runs:
        if aid in _references(source):
            uses.append(f"Play run {run_id}")
            break
    for location, query, value in (
        ("Graph entity", "SELECT entity_id FROM media.graph_depiction WHERE asset_id=%s", aid),
        ("Map entity", "SELECT entity_id FROM media.map_publication WHERE asset_id=%s", aid),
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
        if owner.startswith("hosted_world:"):
            # The dedicated connection closes in finally. Hold a session
            # lock through CDN I/O without an open database transaction.
            world = owner.removeprefix("hosted_world:")
            if not conn.execute("SELECT pg_try_advisory_lock_shared(hashtextextended(%s,0))",
                                ("buddy-world:" + world,)).fetchone()[0]:
                raise ApplicationStateConflictError("The image's World is being removed.")
            try:
                conn.execute("SELECT workspace.check_world_write(%s,false)", (world,))
            except errors.ObjectNotInPrerequisiteState as exc:
                raise ApplicationStateConflictError("The image's World is being removed.") from exc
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


def check_foreign_image_links(conn, world: str) -> None:
    """Check the entire hosted set together, including revisions available for replay."""
    owned = {row[0] for row in conn.execute(
        "SELECT asset_id FROM media.asset WHERE owner_id=%s", ("hosted_world:" + world,)
    )}
    if not owned:
        return
    # Keep identifiers, foreign titles and private content out of error responses.
    conflict = "A World image is still referenced outside this World."
    linked = conn.execute("""
        SELECT 1 FROM (
            SELECT payload->>'asset_id' AS image FROM agent.build_proposal
            WHERE world_id IS DISTINCT FROM %(world)s
              AND payload->>'schema_version'='dmb_build_image_preparation_v2'
            UNION ALL
            SELECT p.intent->>'portrait_asset_id' FROM agent.conversation_variant_portrait p
            JOIN agent.conversation_variant_review USING (review_id)
            JOIN agent.conversation_draft_revision d USING (turn_id, revision)
            WHERE d.world_id IS DISTINCT FROM %(world)s AND p.refusal IS NULL
            UNION ALL
            SELECT payload#>>'{request_body,accepted_through,buddy_portrait_asset_id}'
            FROM mechanics_revision.operation
            WHERE world_id IS DISTINCT FROM %(world)s AND state <> 'refused'
        ) refs WHERE lower(image)=ANY(%(images)s::text[]) LIMIT 1
    """, {"world": world, "images": [str(key) for key in owned]}).fetchone()
    if linked:
        raise ApplicationStateConflictError(conflict)

    # CommonMark images require literal ![ even with a reference definition.
    # A UUID can be spelled indirectly via entities or escaped hyphens.
    # Bound LIKE work for large libraries by matching the scheme instead.
    patterns = [f"%{key}%" for key in owned] if len(owned) <= 32 else ["%dmb%"]
    with conn.cursor(name="world_image_links") as cursor:
        cursor.itersize = 32
        cursor.execute("""
            SELECT markdown FROM (
                SELECT markdown FROM content.work_revision WHERE world_id IS DISTINCT FROM %(world)s
                UNION ALL
                SELECT c.markdown FROM content.working_copy c
                JOIN content.work_object w USING (work_object_id) WHERE w.world_id IS DISTINCT FROM %(world)s
                UNION ALL
                SELECT e.markdown FROM play.run_edition_revision e
                JOIN play.run r USING (run_id) WHERE r.world_id IS DISTINCT FROM %(world)s
            ) docs
            WHERE strpos(markdown,'![')>0
              AND (markdown LIKE ANY(%(patterns)s::text[])
                   OR strpos(markdown,chr(92)||'-')>0
                   OR (strpos(markdown,'&')>0 AND markdown ~ '&(#|[a-zA-Z0-9]+;)'))
        """, {"world": world, "patterns": patterns})
        for (markdown,) in cursor:
            if not owned.isdisjoint(_references(markdown)):
                raise ApplicationStateConflictError(conflict)
