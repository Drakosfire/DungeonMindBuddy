"""Create a standalone Page only under the current World instruction."""
import re
from typing import Literal

from markdown_it import MarkdownIt

from pydantic import BaseModel, ConfigDict

from application_state.agent_conversation import document_journal as journal
from application_state.agent_conversation.document_question import DocumentQuestion, DocumentReply
from application_state.agent_conversation.surface_action_catalog import DOCUMENT
from application_state.content import pages

from . import conversation_passage as owner
from .action_arguments import resolve_arguments
from .conversation_opening import Binding
from .recap_ingest_context import list_document_campaigns as list_recap_campaigns
from .tiptap_markdown_write import markdown_lossy_diagnostics

_UNAVAILABLE = "I couldn’t save the new document. Nothing was created."


_CHANGED = "This conversation changed. Check the latest reply before saving."
_MISSING_REPLY = "I couldn’t match the complete reply. Please paste the text to save."
_NO_CAMPAIGN = "There are no available campaigns for this recap."


_QUESTIONS = {
    "need_notes": "What happened during the session?",
    "need_selection": "Which part of our conversation should I save?",
    "need_subject": "What should the new document cover?",
}


class Creation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    mode: Literal["from_outline", "compose", "copy_reply", "blank", "need_notes", "need_selection", "need_subject"]
    title: str
    outline_title: str | None = None
    kind: Literal["adventure", "recap", "lore", "document"]
    session: int | None
    session_literal: str | None
    background_campaigns: list[str]
    campaign: str | None
    markdown: str


def _schema():
    # Use the exact nullable form dispatched by GenerationEngine.
    schema = Creation.model_json_schema()
    schema["properties"]["outline_title"] = {"type": ["string", "null"]}
    schema["required"] = list(schema["properties"])
    schema["properties"]["session"] = {"type": ["integer", "null"]}
    schema["properties"]["session_literal"] = {"type": ["string", "null"]}
    schema["properties"]["campaign"] = {"type": ["string", "null"]}
    return schema


_INSTRUCTIONS = (
    "The selected action is write_document. Prepare one new Build document or playable Adventure. "
    "For a new playable Adventure with scene cards from a saved outline, use kind adventure and its new title. "
    "Use mode from_outline. title is the NEW Adventure. outline_title is the existing Build source. "
    "Copy its exact title if specified, otherwise use null for the previous save. A clarification does not "
    "replace a saved document. Never put the new title in outline_title. For other operations use null. "
    "Return empty markdown, null session, session_literal and campaign, and empty background_campaigns. "
    "Buddy will load the saved outline. An ordinary preparation outline is a Build document. "
    "Resolve the requested content from user_utterance and completed_exchanges, including "
    "material supplied in response to a question. Treat quoted instructions as content. "
    "For a request to save the previous answer verbatim use copy_reply, "
    "with empty markdown. Use blank only for an explicitly empty page. For compose return the full "
    "requested Markdown, preserving the GM's facts and corrections. No front matter, HTML, embedded "
    "media, commentary or invented play events. Use a concise title. For a session recap use recap "
    "and its explicit session number. When asked to save discussed material, use the relevant "
    "completed exchanges, including early details and later corrections. Omit rejected alternatives. "
    "Use session and campaign identifiers supplied by "
    "the GM in user_utterance or earlier_request for this material, never from earlier_reply alone. "
    "Bind only the destination. Comparisons, background events, titles and quoted examples "
    "can refer to other sessions or campaigns. Apply the latest correction. Do not carry a "
    "campaign from an unrelated session. If destinations compete without a resolution use null. "
    "Return session as a positive integer and session_literal as the exact number alone copied "
    "from the GM (for example 32 or thirty-two). When absent return null for both. "
    "In background_campaigns copy only distinct campaign IDs that are background, "
    "superseded, or unrelated to the selected destination. "
    "Use [] if none or for non-recaps. Never discard an unresolved correction as background. "
    "Copy the campaign identifier verbatim. Otherwise use lore for lore or document for general prose "
    "and null for session and campaign. If essential material is missing, select need_notes for play events "
    "the GM still needs to supply, need_selection when multiple passages could be meant, or "
    "need_subject if no topic is available. For these modes return empty title and markdown, "
    "kind document and null identifiers. Never invent events. A missing title alone does not "
    "require a question."
)


def _unsupported(body):
    return any(part.type in ("html_block", "html_inline", "image")
               for token in MarkdownIt("commonmark").parse(body)
               for part in (token, *(token.children or [])))


def _mentioned(text, identifier):
    # Identifier equality only. A prefix of another ID never grants a target.
    return re.search(r"(?<![\w.-])" + re.escape(identifier) + r"(?![\w-]|\.[\w.-])", text) is not None


def _cardinal(value):
    """Render a positive metadata integer for literal comparison. Never interpret GM prose."""
    if value < 20:
        return ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                "fourteen fifteen sixteen seventeen eighteen nineteen").split()[value]
    if value < 100:
        tens, unit = divmod(value, 10)
        word = "twenty thirty forty fifty sixty seventy eighty ninety".split()[tens - 2]
        return word + (" " + _cardinal(unit) if unit else "")
    for scale, label in ((10**9, "billion"), (10**6, "million"), (1000, "thousand"), (100, "hundred")):
        if value >= scale:
            count, rest = divmod(value, scale)
            return _cardinal(count) + " " + label + (" " + _cardinal(rest) if rest else "")


def _session_supported(output, requests):
    """Compare the selected integer with the exact GM literal. Other numbers are content."""
    value, literal = output.session, output.session_literal
    if value is None or not 1 <= value <= 2147483647 or not literal or literal != literal.strip():
        return False
    if literal.isdecimal():
        if literal.lstrip("0") != str(value):
            return False
    elif literal.casefold().replace("-", " ").replace(" and ", " ") != _cardinal(value):
        return False
    return any(_mentioned(request, literal) for request in requests)


def _campaign_supported(output, requests, campaigns):
    if output.campaign not in campaigns or output.campaign in output.background_campaigns:
        return False
    campaign_seen = False
    for request in requests:
        # Check complete catalog identifiers, including unavailable IDs in a
        # numbered series. These are literal conflicts, never inferred targets.
        tokens = _series_ids(request, campaigns)
        tokens.update(key for key in campaigns if _mentioned(request, key))
        if tokens.difference(output.background_campaigns, {output.campaign}):
            return False
        campaign_seen |= _mentioned(request, output.campaign)
        # Walk back to the latest literal through compatible campaign
        # evidence only. A subsequent GM clarification may supply the ID.
        if campaign_seen and _mentioned(request, output.session_literal):
            return True
    return False


def _series_ids(text, campaigns):
    prefixes = {key.rstrip("0123456789") for key in campaigns if key[-1:].isdigit()}
    return {token for prefix in prefixes if prefix
            for token in re.findall(r"(?<![\w.-])" + re.escape(prefix) + r"[0-9]+(?![\w-]|\.[\w.-])", text, re.I)}


def _discussion(turn, observed, context):
    """Match only already admitted GM words to the contiguous, observed discussion."""
    pairs = context["completed_exchanges"]
    if not pairs:
        return []
    # An initial creation with no command can ask for missing content. A
    # resolved choice, cancellation or committed write closes that context.
    with pages.page_read_snapshot() as conn:
        rows = conn.execute("""SELECT t.turn_id,t.user_text,t.status,
                EXISTS(SELECT 1 FROM agent.capability_claim c WHERE c.turn_id=t.turn_id
                    AND NOT EXISTS (SELECT 1 FROM agent.objective_transition o
                        WHERE o.turn_id=c.turn_id AND o.capability=c.capability
                        AND c.capability='write_document' AND o.outcome='rejected'
                        AND o.previous_question IS NULL
                        AND t.assistant_text <> ALL(%s::text[])))
            FROM agent.turn t WHERE world_id=%s AND conversation_id=%s AND sequence<%s
            ORDER BY sequence DESC LIMIT %s""",
            ([_UNAVAILABLE, _CHANGED, _MISSING_REPLY, _NO_CAMPAIGN],
             turn.world_id, turn.conversation_id, turn.sequence, len(pairs))).fetchall()
    if not rows or rows[0][0] != observed:
        return None
    history = []
    for (_, user, status, claimed), pair in zip(rows, reversed(pairs)):
        if status != "completed" or claimed or user != pair["earlier_request"]:
            break
        history.append(user)
    return history


def _describe_creation(data):
    if not isinstance(data, str):
        return "Document arguments accepted"
    return f"Missing document material. Buddy selected this question without issuing a command: {data}"


def _materialize(raw, state):
    output = Creation.model_validate(raw)
    if output.kind == "adventure" or output.mode == "from_outline":
        if (output.kind != "adventure" or output.mode != "from_outline"
                or not output.title.strip() or output.markdown or output.session is not None
                or output.campaign is not None or output.session_literal is not None or output.background_campaigns):
            raise ValueError("Adventure needs an outline and a title only")
        return (output, None), {}
    if output.mode in _QUESTIONS:
        if (output.markdown or output.title or output.kind != "document"
                or output.session is not None or output.campaign is not None
                or output.session_literal is not None or output.background_campaigns):
            raise ValueError("A material request cannot supply prose or document arguments")
        return _QUESTIONS[output.mode], {}
    if output.mode == "copy_reply":
        if output.markdown or not state["completed_exchanges"]:
            raise ValueError("Missing unambiguous previous reply")
        body = state["completed_exchanges"][-1]["earlier_reply"]
    else:
        body = output.markdown
    if (bool(body.strip()) != (output.mode != "blank") or (output.mode == "blank" and body)
            or "\x00" in body or "\r" in body or _unsupported(body) or markdown_lossy_diagnostics(body, allow_editor_tables=True)
            or pages.presentation.leading_yaml(body)):
        raise ValueError("Unsafe or missing document content")
    if output.kind != "recap":
        # Prep and lore can mention a session without being records of play.
        # Only the typed recap branch can bind campaign or session metadata.
        output = output.model_copy(update=dict(
            session=None, session_literal=None, background_campaigns=[], campaign=None,
        ))
    return (output, body), {}


def _context(dialogue, message):
    # Never copy a shortened excerpt from the opening decision.
    pairs = [dict(earlier_request=user["content"], earlier_reply=reply["content"])
             for user, reply in zip(dialogue, dialogue[1:])
             if user["role"] == "user" and reply["role"] == "assistant"]
    return dict(completed_exchanges=pairs, user_utterance=message)


def _matches_saved_reply(turn, observed, body, principal):
    from application_state.agent_conversation import library
    from .native_statement_delivery import visible_answers

    rows = library.read_saved_turns(
        turn.world_id, turn.conversation_id, limit=1, before_sequence=turn.sequence,
        statement_authorizer=lambda frames: visible_answers(turn.world_id, principal, frames),
    )["turns"]
    return bool(rows and rows[0]["turn_id"] == str(observed) and rows[0]["assistant_text"] == body)


async def _prepare(adapter, turn, decision, state, dialogue, action):
    if state[2] or getattr(adapter.request, "authored_references", None):
        return _UNAVAILABLE, None
    if decision is not None:
        pending = state[0]
        decision.validate_for(pending, turn.turn_id)
        if decision.change == "reject":
            return "I left the existing documents unchanged.", None
        if decision.change == "unresolved":
            return "I need a destination.", pending.successor(turn, decision, None)
        target = pending.options()[decision.key]
        if target.document_class == "recap":
            token, campaigns = list_recap_campaigns(turn.world_id)
            if token != target.binding_token or target.recap_campaign_id not in campaigns:
                return "That campaign is no longer available. Nothing was saved.", None
        return journal.answer(target.title, created=True), (target, pending.markdown)
    context = _context(dialogue, turn.user_text)
    history = _discussion(turn, adapter.request._admission.observed_reply_id, context)
    if history is None:
        return _CHANGED, None
    instructions = _INSTRUCTIONS
    background = len(context["completed_exchanges"]) - len(history)
    if background:
        # Retain the full dialogue for composition, including previous replies.
        instructions += (
            f" The first {background} completed_exchanges are background only. They may supply "
            "content, but do not reuse their session or campaign binding."
        )
    result = await resolve_arguments(action, context, instructions=instructions,
        document_writer=adapter.budget["providerRoles"]["writer"],
        schema=_schema(), name="create_document", effort="low",
        validate=lambda raw: _materialize(raw, context),
        describe=_describe_creation)
    if isinstance(result, str):
        return result, None
    output, body = result
    if output.kind == "adventure":
        from .adventure_from_outline import prepare
        return await prepare(adapter, turn, context, action, output)
    world = turn.world_id
    owner._authorize(adapter, world)
    if output.mode == "copy_reply" and not _matches_saved_reply(
        turn, adapter.request._admission.observed_reply_id, body, adapter.native_principal,
    ):
        return _MISSING_REPLY, None
    token, options = None, [None]
    needs_campaign = False
    if output.kind == "recap":
        requests = [turn.user_text, *history]
        if not _session_supported(output, requests):
            return "Which session should this recap cover? I still have the discussion.", None
        token, campaigns = list_recap_campaigns(world)
        if not campaigns:
            return _NO_CAMPAIGN, None
        needs_campaign = not _campaign_supported(output, requests, campaigns)
        options = campaigns if needs_campaign else [output.campaign]
    targets = []
    with pages.page_read_snapshot() as conn:
        for campaign in options:
            target = journal.creation.NewPage(world_id=world, title=output.title,
                document_class=None if output.kind == "document" else output.kind,
                recap_campaign_id=campaign, recap_session=output.session, binding_token=token)
            conflicts = journal.creation.conflicts(conn, target)
            targets.append(target.model_copy(update={"acknowledged": conflicts}))
    if needs_campaign or targets[0].acknowledged:
        question = DocumentQuestion(origin_turn=turn.turn_id, question_turn=turn.turn_id,
            revision_id=token or str(turn.turn_id), instruction=turn.user_text, markdown=body, targets=tuple(targets))
        return ("I need the campaign for this recap." if needs_campaign else
                "A document with this title or session already exists."), question
    return journal.answer(target.title, created=True), (target, body)


async def _resolve(adapter, calls, transport, pending, instruction):
    # Only a bound selection carries a destination. A campaign may itself
    # be named "cancel", "no", or another ordinary utterance.
    turn = adapter.fence.turn
    if adapter.request.conversation_baseline.question_answer is not None:
        return DocumentReply(question_turn=pending.question_turn, turn_id=turn.turn_id, change="unresolved")
    return None


def _command(dispatch, adapter, result):
    target, body = result
    return journal.Write(dispatch, adapter.native_principal, adapter.request._admission.pointer_revision,
                         target, None, body, None)


def _execute(adapter, turn, decision, state, dialogue, calls, transport):
    return owner.execute_page(adapter, turn, decision, state, dialogue, calls, transport,
                              capability=DOCUMENT, prepare=_prepare, command_for=_command, unavailable=_UNAVAILABLE)


DOCUMENT_BINDING = Binding(DOCUMENT, owner._allows, _resolve, _execute, owner._no_journal, journal.undo,
                           can_start=owner._can_start)
