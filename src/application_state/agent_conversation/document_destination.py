"""Resolve only a unique named Page or a recent saved result through plain discussion."""
from uuid import UUID

from application_state.errors import ApplicationStateConflictError as Conflict
from .revision_destination import named_original


# Keep the receipt inside the same exchange window as the editing model.
EDIT_HISTORY = 3


def _recent_save(conn, turn, observed):
    rows = conn.execute("""SELECT t.turn_id, t.status, t.user_text, t.assistant_text,
            t.completion->>'answer_context_status', t.completion->'answer_segments',
            EXISTS (SELECT 1 FROM agent.capability_claim c WHERE c.turn_id=t.turn_id)
        FROM agent.turn t WHERE t.world_id=%s AND t.conversation_id=%s AND t.sequence < %s
        ORDER BY t.sequence DESC LIMIT %s""",
        (turn.world_id, turn.conversation_id, turn.sequence, EDIT_HISTORY)).fetchall()
    if not rows or rows[0][0] != observed:
        raise Conflict("Previous answer changed")
    discussion = []
    for key, status, user, reply, context, segments, claimed in rows:
        if status != "completed":
            break
        if claimed:
            # The caller must prove this exact claim has a live document receipt.
            return key, discussion
        if (context != "discussion" or not segments
                or any(segment.get("kind") != "discussion" for segment in segments)):
            break
        discussion.extend((user, reply))
    raise Conflict("No recent document receipt")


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
    saved, discussion = _recent_save(conn, turn, observed)
    choices = list(_records(conn, turn.world_id, turn.conversation_id, turns=[saved]))
    if len(choices) != 1 or choices[0][1] or choices[0][0].actor_key != actor:
        raise Conflict("No active document receipt")
    previous = choices[0][0].after
    if discussion:
        # Discussion of another page is not authorization to resume this one.
        for text in discussion:
            if any(key != previous.document_id and named_original(text, {key: title})
                   for key, title in titles.items()):
                raise Conflict("Competing document in discussion")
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
