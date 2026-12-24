"""Resolve only a unique named Page or a recent saved result through plain discussion."""
from uuid import UUID

from application_state.errors import ApplicationStateConflictError as Conflict
from .offer_lineage import WORLD_HISTORY_LIMIT
from .revision_destination import named_original



def _plain_discussion(conn, world, key):
    from . import repository, types
    from .native_retrieval import NativeRetrievalSelectedV1
    from .saved_outcome import project_saved_turn

    prior = repository.get_turn(conn, world, key)
    if not isinstance(prior, types.Turn) or not prior.graph_context_execution:
        return False
    execution = prior.graph_context_execution
    if not isinstance(getattr(execution.policy.action, "intent", None), types.WorldQuestionIntentV1):
        return False
    choices = [e for e in execution.events if isinstance(e, NativeRetrievalSelectedV1)]
    if len(choices) != 1 or type(choices[0]) is not NativeRetrievalSelectedV1:
        return False
    choice = choices[0]
    if (choice.operation != "finish_retrieval" or choice.world_action or choice.preview_capability
            or choice.saved_origin or choice.draft_origin or choice.graph_guidance or choice.revision_destination):
        return False
    outcome = project_saved_turn(prior, client_turn_id=None, retry_context=None, retry_lineage=None)
    return (not any(outcome.get(k) for k in ("accent_preview", "saved_statblocks", "saved_passage",
                                             "saved_document", "prepared_roster", "graph_write_receipt"))
            and [item["kind"] for item in outcome["attachments"]] == ["completion"])


def _prior_rows(conn, turn):
    before = turn.sequence
    while True:
        rows = conn.execute("""SELECT t.sequence, t.turn_id, t.status, t.user_text, t.assistant_text,
            t.completion->>'answer_context_status', t.completion->'answer_segments',
            (SELECT c.capability FROM agent.capability_claim c WHERE c.turn_id=t.turn_id)
        FROM agent.turn t WHERE t.world_id=%s AND t.conversation_id=%s AND t.sequence < %s
        ORDER BY t.sequence DESC LIMIT %s""",
            (turn.world_id, turn.conversation_id, before, WORLD_HISTORY_LIMIT)).fetchall()
        for row in rows:
            yield row[1:]
        if len(rows) < WORLD_HISTORY_LIMIT:
            return
        before = rows[-1][0]


def _restored_pair(conn, world, key, reversal):
    from . import repository
    from .dialogue_projection import completed_pair
    from .document_journal import _inverse

    prior = repository.get_turn(conn, world, key)
    if not prior or not prior.verified_change or prior.verified_change.undo != _inverse(reversal):
        raise Conflict("Missing restored document context")
    pair = completed_pair(prior)
    return pair["user"], pair["assistant"]


def _recent_save(conn, turn, observed, *, undo):
    from itertools import chain

    remaining = _prior_rows(conn, turn)
    first = next(remaining, None)
    if not first or first[0] != observed:
        raise Conflict("Previous answer changed")
    discussion = []
    pending = []
    restored = None
    for key, status, user, reply, context, segments, claimed in chain((first,), remaining):
        if status != "completed":
            break
        if claimed == "undo_document":
            from .document_undo import ASK_TARGET, read_receipts

            transition = conn.execute("""SELECT outcome, previous_question IS NULL
                FROM agent.objective_transition WHERE turn_id=%s AND capability=%s""",
                (key, claimed)).fetchone()
            if undo and reply == ASK_TARGET and transition == ("rejected", True):
                # Only the host's unresolved-target question can leave this
                # receipt open. Competing page names still invalidate it.
                discussion.append((user, reply))
                continue
            if not transition or transition[0] != "committed":
                break
            receipt = read_receipts(conn, turn.world_id, turn.conversation_id, {key: reply})[key]
            pending.append(receipt.original)
            discussion.append((user, reply))
            continue
        if claimed:
            # Pair each completed chat Undo with its original, newest edit first.
            # Button inverses alone never move the conversational target.
            if pending:
                if key != pending.pop():
                    break
                if undo or pending:
                    from .document_journal import _records

                    records = list(_records(conn, turn.world_id, turn.conversation_id, turns=[key]))
                    if len(records) != 1:
                        break
                    saved, inverse, _ = records[0]
                    if saved.before is None or not inverse:
                        break
                    if restored and restored.document_id != inverse.after.document_id:
                        break
                    if restored is None or inverse.after.revision_n > restored.revision_n:
                        restored = inverse.after
                    discussion.append(_restored_pair(conn, turn.world_id, key, inverse))
                    continue
            return key, [(user, reply), *reversed(discussion)], restored
        if (context != "discussion" or not segments
                or any(segment.get("kind") != "discussion" for segment in segments)
                or not _plain_discussion(conn, turn.world_id, key)):
            break
        discussion.append((user, reply))
    raise Conflict("No recent document receipt")


def locate(conn, turn, actor, observed: UUID | None, *, selector=None):
    kind, page, _ = resolve_edit(conn, turn, actor, observed, selector=selector)
    return kind, page


def resolve_edit(conn, turn, actor, observed, *, selector=None):
    """Return the destination and the contiguous save-to-present exchange proof."""
    return _resolve(conn, turn, actor, observed, selector=selector, undo=False)


def resolve_undo(conn, turn, actor, observed, *, target, title):
    """Lock the exact active result for reversal within the caller's transaction."""
    if target == "previous" and title is None:
        return _resolve(conn, turn, actor, observed, selector="previous", undo=True)
    if target != "named" or not isinstance(title, str) or not title.strip():
        raise Conflict("Missing Undo destination")
    return _resolve(conn, turn, actor, observed, selector="previous", undo=True, title_hint=title)


def _resolve(conn, turn, actor, observed, *, selector, undo, title_hint=None):
    from .document_journal import _intervening, _records
    from .document_receipt import Version, prove_restored

    titles = dict(conn.execute("""SELECT work_object_id,title FROM content.work_object
        WHERE world_id=%s AND kind='worldbuilding_source' AND status='active'""",
        (turn.world_id,)).fetchall())
    named = named_original(turn.user_text, titles)
    if title_hint is not None and (named is None or titles[named].casefold() != title_hint.strip().casefold()):
        raise Conflict("Unknown Undo destination")
    # A quoted title in the requested change can also identify the last
    # result. If the writer used that reference, prove the original receipt
    # even when the title independently identified this Page.
    if named is not None and selector != "previous":
        return "named", Version.locked(conn, turn.world_id, named), []
    if not observed or (named is None and any(
            named_original(turn.user_text, {key: title}) for key, title in titles.items())):
        raise Conflict("No unique document")
    saved, history, restored = _recent_save(conn, turn, observed, undo=undo)
    if undo:
        # Match button Undo lock order. Lock the selected original before the Page.
        if not conn.execute("""SELECT 1 FROM agent.turn WHERE world_id=%s AND conversation_id=%s
                AND turn_id=%s AND status='completed' FOR UPDATE""",
                (turn.world_id, turn.conversation_id, saved)).fetchone():
            raise Conflict("Document turn changed")
    choices = list(_records(conn, turn.world_id, turn.conversation_id, turns=[saved]))
    if len(choices) != 1 or choices[0][0].actor_key != actor:
        raise Conflict("No active document receipt")
    original, reversal, _ = choices[0]
    previous = original.after
    if reversal is not None:
        if undo:
            raise Conflict("Document change already undone")
        # An undone creation is discarded. Never fall through to an older page.
        if original.before is None:
            raise Conflict("Previous document discarded")
        prove_restored(original, reversal.before, _intervening(conn, original, reversal.before))
        previous = reversal.after
        # Verify against the same Undo annotation admitted to the writer.
        history[0] = _restored_pair(conn, turn.world_id, saved, reversal)
    if undo and restored is not None:
        if restored.document_id != previous.document_id:
            raise Conflict("Undo cannot cross a document switch")
        prove_restored(original, restored, _intervening(conn, original, restored))
        previous = restored
    if len(history) > 1:
        # Discussion of another page is not authorization to resume this one.
        for text in (text for pair in history[1:] for text in pair):
            if any(key != previous.document_id and named_original(text, {key: title})
                   for key, title in titles.items()):
                raise Conflict("Competing document in discussion")
    if named is not None and named != previous.document_id:
        raise Conflict("Named document differs from previous answer")
    if Version.locked(conn, turn.world_id, previous.document_id) != previous:
        raise Conflict("Previous document changed")
    if undo:
        return original
    return "previous", previous, history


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
