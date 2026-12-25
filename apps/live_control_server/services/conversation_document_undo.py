"""Resolve the target of the selected Undo and verify the saved operation."""
from typing import Literal

from application_state.agent_conversation import document_undo
from application_state.agent_conversation.collaboration import Closed
from application_state.agent_conversation.conversation_objective import actor_key
from application_state.agent_conversation.document_destination import campaign, resolve_undo
from application_state.agent_conversation.surface_action_catalog import UNDO_DOCUMENT
from application_state.unit_of_work import checked_unit_of_work

from . import conversation_document as create, conversation_passage as owner
from .conversation_opening import Binding

_UNAVAILABLE = "I couldn’t verify a matching recent document change to undo. I left the documents unchanged."


class Selection(Closed):
    target: Literal["previous", "named", "unresolved"]
    title: str | None


async def _prepare(adapter, turn, decision, state, dialogue, action):
    if decision or state[2] or getattr(adapter.request, "authored_references", None):
        return _UNAVAILABLE, None
    observed = adapter.request._admission.observed_reply_id
    if not observed:
        return _UNAVAILABLE, None
    # Bind the exact nullable representation emitted by the structured writer.
    schema = Selection.model_json_schema()
    schema["properties"]["title"] = {"type": ["string", "null"]}
    selection = await create.resolve_arguments(action, create._context(dialogue, turn.user_text),
        instructions="The selected action is undo_document. Resolve the reference to one complete saved "
                     "document change from user_utterance and completed_exchanges. "
                     "Choose target by how the GM refers to the document in user_utterance. "
                     "Use named only for an explicit destination title in user_utterance. Copy that "
                     "title exactly, even if unknown. Never substitute another page. "
                     "Use previous with title null for references to the last result or the same "
                     "document, even when completed_exchanges reveals its title. Never copy a title "
                     "from history into this field. After a reversal, previous means the preceding "
                     "unreversed change on that same document. "
                     "If no single reversible target is identified, return unresolved with null title. "
                     "Examples, quoted material and hypothetical changes do not identify a target. "
                     "Partial, multiple, non-document or skipped changes cannot bind to one latest receipt.",
        document_writer=adapter.budget["providerRoles"]["writer"], schema=schema,
        name="undo_document", effort="low", validate=lambda raw: (Selection.model_validate(raw), {}))
    if selection.target == "unresolved":
        return document_undo.ASK_TARGET, None
    with checked_unit_of_work() as conn:
        saved = resolve_undo(conn, turn, actor_key(adapter.native_principal.subject), observed,
                             target=selection.target, title=selection.title)
        token = campaign(conn, saved.after)
    return document_undo.answer(saved), (observed, selection.target, selection.title, saved, token)


def _command(dispatch, adapter, result):
    return document_undo.Reverse(dispatch, adapter.native_principal, adapter.request._admission.pointer_revision,
                                 *result)


def _execute(adapter, turn, decision, state, dialogue, calls, transport):
    return owner.execute_page(adapter, turn, decision, state, dialogue, calls, transport,
                              capability=UNDO_DOCUMENT, prepare=_prepare, command_for=_command, unavailable=_UNAVAILABLE)


UNDO_BINDING = Binding(UNDO_DOCUMENT, owner._allows, None, _execute, owner._no_journal, None,
                       can_start=lambda adapter: owner._can_start(adapter) and
                       bool(getattr(adapter.request._admission, "observed_reply_id", None)))
