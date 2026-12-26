"""Replay a typed field patch inside the authorized document transaction."""
from uuid import UUID

from application_state.errors import ApplicationStateConflictError as Conflict
from application_state.play.authored_field import FieldVersion
from . import document_journal as journal, play_document_edit, play_journal
from .document_destination import _prior_rows
from .document_patch import Patch, SelectedPatch
from .passage_action import _authorize
from .repository import get_world_state


def previous(conn, turn, actor, observed: UUID):
    """Follow a field across navigation only through its last active receipt."""
    latest = next(_prior_rows(conn, turn), None)
    if not observed or not latest or latest[:2] != (observed, "completed"):
        raise Conflict("Play conversation changed")
    record = next(journal._records(conn, turn.world_id, turn.conversation_id,
                                  turns=[observed], include_play=True, include_drafts=True), None)
    if not record:
        raise Conflict("No previous Play edit")
    saved, undo, reply = record
    if (not isinstance(saved, play_document_edit.PlayChange) or undo or saved.actor_key != actor
            or reply != play_journal.answer(saved.after.address)):
        raise Conflict("Expected an active Play edit")
    return saved.after


def render(version, text, patch, *, followup):
    label = "Scene notes" if version.address.field == "scene_note" else "Closing reflections"
    if (type(patch) not in (Patch, SelectedPatch) or patch.title != label
            or patch.target != ("previous" if followup else "named")):
        raise Conflict("Wrong Play field")
    if isinstance(patch, SelectedPatch) and patch.operation not in ("replace", "before", "after"):
        raise Conflict("Unexpected Play span")
    if patch.operation == "append":
        # Play stores plain notes. Preserve existing bytes and start a new line.
        line = patch.replacement
        if patch.original or not line.strip() or "\x00" in line or "\r" in line:
            raise Conflict("Expected a new Play note")
        gap = "\n" if text and not text.endswith("\n") and not line.startswith("\n") else ""
        return text + gap + line
    try:
        body, layout = patch.apply(text, None)
    except ValueError as exc:
        raise Conflict("Play placement changed") from exc
    if layout is not None:
        raise Conflict("Unexpected Play layout")
    return body


def commit(conn, turn, command, actor, reply):
    # The host supplies the admitted version independently of the writer's patch.
    version = command.target
    pointer = get_world_state(conn, turn.world_id)
    if (type(version) is not FieldVersion or version.address.world_id != turn.world_id
            or not pointer or pointer.active_conversation_id != turn.conversation_id
            or pointer.revision != command.pointer_revision or command.dispatch.capability != journal.EDIT
            or command.selector not in ("play", "previous_play")
            or reply != play_journal.answer(version.address)
            or any(value is not None for value in (command.working_copy_revision, command.presentation,
                command.literal, command.campaign_token, command.card, command.caret, command.draft))):
        raise Conflict("Invalid Play field command")
    if not conn.execute("""SELECT 1 FROM agent.capability_claim WHERE turn_id=%s AND origin_turn=turn_id
            AND actor_key=%s AND capability=%s AND grant_basis='instruction' AND answer_to IS NULL
            AND opening->'continuation' IS NULL""", (turn.turn_id, actor, journal.EDIT)).fetchone():
        raise Conflict("Expected an original Play instruction")
    conn.execute("SET LOCAL lock_timeout = '500ms'")
    _authorize(command.principal, turn.world_id, actor)
    followup = command.selector == "previous_play"
    if followup and previous(conn, turn, actor, command.observed) != version:
        raise Conflict("Previous Play instruction changed")
    current, text = version.address.read(conn)
    if current != version or render(version, text, command.play, followup=followup) != command.markdown:
        raise Conflict("Play field changed")
    _authorize(command.principal, turn.world_id, actor)
    saved = play_document_edit.apply(conn, current, text=command.markdown, turn_id=turn.turn_id,
                                     conversation_id=turn.conversation_id, actor_key=actor)
    journal._store(conn, saved, turn.turn_id)
    return play_journal.link(saved, None)
