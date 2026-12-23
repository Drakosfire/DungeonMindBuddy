"""Resolve only a unique named Page or the immediately observed saved result."""
from uuid import UUID

from application_state.errors import ApplicationStateConflictError as Conflict
from .revision_destination import named_original


def locate(conn, turn, actor, observed: UUID | None, *, selector=None):
    from .document_journal import _records
    from .document_receipt import Version

    titles = dict(conn.execute("""SELECT work_object_id,title FROM content.work_object
        WHERE world_id=%s AND kind='worldbuilding_source' AND status='active'""",
        (turn.world_id,)).fetchall())
    named = named_original(turn.user_text, titles)
    # A quoted title in the requested change can also identify the last
    # result. If the writer used that reference, prove the original receipt
    # even when the title independently identified this Page.
    if named is not None and selector != "previous":
        return "named", Version.locked(conn, turn.world_id, named)
    if not observed or (named is None and any(
            named_original(turn.user_text, {key: title}) for key, title in titles.items())):
        raise Conflict("No unique document")
    row = conn.execute("""SELECT turn_id FROM agent.turn
        WHERE world_id=%s AND conversation_id=%s AND sequence < %s AND status='completed'
        ORDER BY sequence DESC LIMIT 1""", (turn.world_id, turn.conversation_id, turn.sequence)).fetchone()
    if not row or row[0] != observed:
        raise Conflict("Previous answer changed")
    choices = list(_records(conn, turn.world_id, turn.conversation_id, turns=[observed]))
    if len(choices) != 1 or choices[0][1] or choices[0][0].actor_key != actor:
        raise Conflict("No active document receipt")
    previous = choices[0][0].after
    if named is not None and named != previous.document_id:
        raise Conflict("Named document differs from previous answer")
    if Version.locked(conn, turn.world_id, previous.document_id) != previous:
        raise Conflict("Previous document changed")
    return "previous", previous


def campaign(conn, page):
    """Verify the same active campaign before composition and again at commit."""
    from apps.live_control_server.services.recap_ingest_context import (
        RecapIngestContextError, recap_binding_token, resolve_verified_recap_campaign,
    )

    meta = page.metadata
    if not (meta.document_class == "recap" or meta.recap_campaign_id or meta.recap_session):
        return None
    if (not meta.recap_campaign_id or not meta.recap_session
            or page.campaign_id not in (None, page.world_id, meta.recap_campaign_id)):
        raise Conflict("Missing or inconsistent recap destination")
    try:
        binding = resolve_verified_recap_campaign(managed_world_id=page.world_id,
                                                  campaign_id=meta.recap_campaign_id)
    except RecapIngestContextError as exc:
        raise Conflict("Campaign membership unavailable") from exc
    current = conn.execute("""SELECT native_world_id, binding_version FROM workspace.world_native_binding
        WHERE world_id=%s AND status='active' FOR SHARE""", (page.world_id,)).fetchone()
    if binding.managed_world_id != page.world_id or current != (binding.native_world_id, binding.binding_version):
        raise Conflict("Campaign binding changed")
    return recap_binding_token(binding)
