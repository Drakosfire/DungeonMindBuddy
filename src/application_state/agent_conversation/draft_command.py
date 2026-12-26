"""Resolve a numbered draft separately from a page and replay its patch under lock."""
from dataclasses import dataclass
from uuid import UUID

from application_state.errors import ApplicationStateConflictError as Conflict
from . import document_journal as journal, draft_document_edit, draft_journal
from .document_move import InsertedBlocks
from .document_patch import MovePatch, NewSection, ParagraphInsert, Patch, SectionInsert, SelectedPatch
from .draft_destination import DraftTarget, resolve
from .passage_action import _authorize
from .repository import get_world_state


@dataclass(frozen=True)
class DraftEdit:
    admitted: tuple[UUID, ...]
    target: DraftTarget | None  # None refers to the previous verified draft edit.
    patch: Patch


def destination(conn, turn, actor, observed, admitted, target):
    """The latest answer must still be the one visible at Send."""
    from .document_destination import _prior_rows

    latest = next(_prior_rows(conn, turn), None)
    if not observed or not latest or latest[:2] != (observed, "completed"):
        raise Conflict("Draft conversation changed")
    if target is not None:
        version, text = resolve(conn, turn, admitted, target)
        return version, text, None
    record = next(journal._records(conn, turn.world_id, turn.conversation_id,
                                   turns=[observed], include_drafts=True), None)
    if not record:
        raise Conflict("No previous draft edit")
    saved, undo, reply = record
    if (not isinstance(saved, draft_document_edit.DraftChange) or undo or saved.actor_key != actor
            or reply != draft_journal.answer(saved) or saved.after.address.turn_id not in admitted):
        raise Conflict("Expected an active edit to an admitted draft")
    current, text = saved.after.address.read(conn)
    if current != saved.after:
        raise Conflict("Draft changed after the previous edit")
    insertion = InsertedBlocks.identify(current.outline(text), saved.before.historical_text(conn), text)
    return current, text, insertion


def commit(conn, turn, command, actor, reply):
    edit = command.draft
    pointer = get_world_state(conn, turn.world_id)
    if (type(edit) is not DraftEdit or not pointer or pointer.active_conversation_id != turn.conversation_id
            or pointer.revision != command.pointer_revision or command.dispatch.capability != journal.EDIT
            or command.selector != "draft" or any(value is not None for value in (
                command.working_copy_revision, command.presentation, command.literal, command.campaign_token,
                command.card, command.caret))):
        raise Conflict("Invalid draft command")
    if not conn.execute("""SELECT 1 FROM agent.capability_claim WHERE turn_id=%s AND origin_turn=turn_id
            AND actor_key=%s AND capability=%s AND grant_basis='instruction' AND answer_to IS NULL
            AND opening->'continuation' IS NULL""", (turn.turn_id, actor, journal.EDIT)).fetchone():
        raise Conflict("Expected an original draft instruction")
    conn.execute("SET LOCAL lock_timeout = '500ms'")
    _authorize(command.principal, turn.world_id, actor)
    current, text, insertion = destination(conn, turn, actor, command.observed, edit.admitted, edit.target)
    patch = edit.patch
    if (current != command.target or type(patch) not in (
            Patch, SelectedPatch, SectionInsert, ParagraphInsert, NewSection, MovePatch)
            or patch.target != ("previous" if edit.target is None else "named")
            or patch.title != f"Draft {current.address.draft_number}"
            or (isinstance(patch, MovePatch) and (not insertion or patch.insertion != insertion))
            or (hasattr(patch, "outline") and patch.outline != current.outline(text))):
        raise Conflict("Draft destination changed")
    try:
        locked = current.locked_text(conn)
        if isinstance(patch, ParagraphInsert):
            offers = patch.outline.paragraph_offers(locked, turn.user_text).values()
            selected = [p for p in offers if p.text == patch.original and
                        (p.start if patch.operation == "before" else p.end) == patch.boundary]
            if len(selected) != 1 or sum(p.identity == selected[0].identity for p in offers) != 1:
                raise Conflict("Paragraph differs from the admitted draft placement")
        body, layout = patch.apply(locked, None)
    except ValueError as exc:
        raise Conflict("Draft placement changed") from exc
    if layout is not None or body != command.markdown:
        raise Conflict("Unexpected draft content")
    _authorize(command.principal, turn.world_id, actor)
    saved = draft_document_edit.apply(conn, current, markdown=body, turn_id=turn.turn_id,
                                      conversation_id=turn.conversation_id, actor_key=actor)
    if reply != draft_journal.answer(saved):
        raise Conflict("Wrong draft acknowledgment")
    journal._store(conn, saved, turn.turn_id)
    return draft_journal.link(saved, None)
