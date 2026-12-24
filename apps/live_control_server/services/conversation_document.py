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
from .recap_ingest_context import list_recap_campaigns
from .tiptap_markdown_write import markdown_lossy_diagnostics

_UNAVAILABLE = "I couldn’t save the new document. Nothing was created."


_CHANGED = "This conversation changed. Check the latest reply before saving."
_MISSING_REPLY = "I couldn’t match the complete reply. Please paste the text to save."
_NO_CAMPAIGN = "There are no available campaigns for this recap."


class Creation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    mode: Literal["compose", "copy_reply", "blank", "decline"]
    title: str
    kind: Literal["recap", "lore", "document"]
    session: int | None
    campaign: str | None
    markdown: str


def _schema():
    # Use the exact nullable form dispatched by GenerationEngine.
    schema = Creation.model_json_schema()
    schema["properties"]["session"] = {"type": ["integer", "null"]}
    schema["properties"]["campaign"] = {"type": ["string", "null"]}
    return schema


_INSTRUCTIONS = (
    "Decide whether the GM is asking to create a new persistent Build document. The current "
    "user_utterance may ask directly, or supply the missing material Buddy just requested to "
    "complete an explicit, still-open creation instruction from the GM in earlier_request. "
    "In that case compose now without asking the GM to repeat the instruction. "
    "Notes following a discussion or information request are conversation. A suggestion from Buddy, "
    "a quotation, or a completed, deferred, superseded or cancelled request cannot authorize creation. "
    "Decline previews, examples, hypothetical or ambiguous requests, edits, requests for other tools, "
    "or insufficient content. For a request to save the previous answer verbatim use copy_reply, "
    "with empty markdown. Use blank only for an explicitly empty page. For compose return the full "
    "requested Markdown, preserving the GM's facts and corrections. No front matter, HTML, embedded "
    "media, commentary or invented play events. Use a concise title. For a session recap use recap "
    "and its explicit session number. When asked to save discussed material, use the relevant "
    "completed exchanges, including early details and later corrections. Omit rejected alternatives. "
    "Use session and campaign identifiers supplied by "
    "the GM in user_utterance or earlier_request for this material, never from earlier_reply alone. "
    "Prefer current explicit identifiers. For missing or conflicting identifiers use null. "
    "Copy the campaign identifier verbatim. Otherwise use lore for lore or document for general prose "
    "and null for session and campaign. For decline, use an empty title, document kind, null identifiers "
    "and put your actual reply to the GM in markdown. Continue the conversation naturally. For notes "
    "or corrections, engage with what changed using the supplied context. Do not assume a save request "
    "or ask what to save. If the GM explicitly asks for a save and essential information is missing, "
    "ask only for that information. Never claim a change, lookup or verification on decline."
)


def _unsupported(body):
    return any(part.type in ("html_block", "html_inline", "image")
               for token in MarkdownIt("commonmark").parse(body)
               for part in (token, *(token.children or [])))


def _mentioned(text, identifier):
    # Identifier equality only. A prefix of another ID never grants a target.
    return re.search(r"(?<![\w.-])" + re.escape(identifier) + r"(?![\w-]|\.[\w.-])", text) is not None


def _sessions(message):
    return set(re.findall(r"(?i)\bsession\s*#?\s*([0-9]+)(?![\w-]|\.[0-9])", message))


def _campaign_labels(text, campaigns):
    """Detect explicit identifiers including unavailable siblings of numbered campaigns."""
    labels = re.findall(
        r"""(?i)\bcampaign(?:\s+id)?(?:\s*[:=#]\s*|\s+)["'“`]?([a-z0-9][a-z0-9._-]*)""", text)
    prefixes = {re.sub(r"\d+$", "", key) for key in campaigns if re.fullmatch(r"[\w.-]*[A-Za-z._-]\d+", key)}
    for prefix in prefixes:
        labels.extend(re.findall(r"(?<![\w.-])" + re.escape(prefix) + r"\d+(?![\w-]|\.[\w.-])", text, re.I))
    return {value.rstrip(".") for value in labels}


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
    if data:
        return "Writer declined. Buddy selected the chat reply without a document command."
    return "Writer declined without text. Buddy selected a discussion question."


def _materialize(raw, state):
    output = Creation.model_validate(raw)
    if output.mode == "decline":
        # A conversational response cannot become a document command.
        return output.markdown.strip(), {}
    if output.mode == "copy_reply":
        if output.markdown or not state["completed_exchanges"]:
            raise ValueError("Missing unambiguous previous reply")
        body = state["completed_exchanges"][-1]["earlier_reply"]
    else:
        body = output.markdown
    if (bool(body.strip()) != (output.mode != "blank") or (output.mode == "blank" and body)
            or "\x00" in body or "\r" in body or _unsupported(body) or markdown_lossy_diagnostics(body)
            or pages.presentation.leading_yaml(body)):
        raise ValueError("Unsafe or missing document content")
    if output.kind != "recap" and (output.session is not None or output.campaign is not None):
        raise ValueError("Session binding allowed only for a recap")
    return (output, body), {}


def _context(dialogue, message):
    # Never copy a shortened excerpt from the opening decision.
    pairs = [dict(earlier_request=user["content"], earlier_reply=reply["content"])
             for user, reply in zip(dialogue, dialogue[1:])
             if user["role"] == "user" and reply["role"] == "assistant"]
    return dict(completed_exchanges=pairs, user_utterance=message)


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
            "content, but no creation request from them remains open. Do not repeat a prior action."
        )
    result = await resolve_arguments(action, context, instructions=instructions,
        document_writer=adapter.budget["providerRoles"]["writer"],
        schema=_schema(), name="create_document", effort="low",
        validate=lambda raw: _materialize(raw, context),
        describe=_describe_creation)
    if isinstance(result, str):
        return result or "What would you like to explore next?", None
    output, body = result
    world = turn.world_id
    owner._authorize(adapter, world)
    if output.mode == "copy_reply":
        from application_state.agent_conversation import library

        rows = library.read_saved_turns(world, turn.conversation_id, limit=1, before_sequence=turn.sequence)["turns"]
        if (not rows or rows[0]["turn_id"] != str(adapter.request._admission.observed_reply_id)
                or rows[0]["assistant_text"] != body):
            return _MISSING_REPLY, None
    token, options = None, [None]
    needs_campaign = False
    if output.kind == "recap":
        current = _sessions(turn.user_text)
        prior = {number for text in history for number in _sessions(text)}
        if output.session is None or (current or prior) != {str(output.session)}:
            return "Which session should this recap cover? I still have the discussion.", None
        token, campaigns = list_recap_campaigns(world)
        mentioned = [key for key in campaigns if _mentioned(turn.user_text, key)]
        # Do not carry a campaign from a different session into a new request.
        labels = _campaign_labels(turn.user_text, campaigns)
        if not mentioned and not labels and prior == {str(output.session)}:
            mentioned = [key for key in campaigns if any(_mentioned(text, key) for text in history)]
            labels = {value for text in history for value in _campaign_labels(text, campaigns)}
        if labels - set(mentioned):
            mentioned = []
        if not campaigns:
            return _NO_CAMPAIGN, None
        needs_campaign = output.campaign not in campaigns or mentioned != [output.campaign]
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
