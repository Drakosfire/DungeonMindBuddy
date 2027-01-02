"""Make request wording v2 for World openings with document creation available."""

DESCRIPTIONS = {
    "write_document": "Create a new Build page, recap, outline, brief or other named document. "
                      "Write it from scratch, supplied notes or ideas developed together. "
                      "Choose this when asked to create the document or save an existing draft as a new page.",
    "discuss": "Respond in chat. Give ideas, ask questions or write prose when conversation is the "
               "destination or no document or other operation is requested. Keep unsaved drafts here.",
    "editable_chat_drafts": "Produce one or more explicitly requested editable drafts for review in chat.",
    "read_source": "Consult World records or rules to ground the requested content in a chat reply.",
    "read_saved_work": "Use the open saved page as the sole source for the chat reply.",
    "read_saved_work_and_source": "Combine the open saved page and independent World records for the reply.",
    "read_current_draft": "Use the current unsaved draft or selection to compose the reply in chat.",
    "read_draft_and_source": "Combine the current unsaved draft and independent World evidence for the reply.",
    "inspect_relationship": "Check an existing Graph connection before answering in chat.",
    "graph_add": "Create one named person or location as a standalone World Graph object.",
    "graph_create_and_connect": "Create a named Graph object and its directed relationship to an existing object together.",
    "prepare_combat": "Prepare a saved combat roster for the current scene.",
    "preview_prepare_combat": "Show the proposed combat roster without saving it.",
}


REQUEST_FIRST = (
    "Requested help: Make. Identify the user's instruction separately from the material they supplied. "
    "If they only provide material, choose discuss unless an earlier user instruction is still waiting "
    "for that material. A completed task, a request for information or an assistant suggestion is not "
    "a request to create a document. "
    "When asked to create a named document, choose write_document even without the word save. "
    "Questions and ideas requested inside it are content. Respect chat-only requests, corrections and cancellations."
)


MAKE_SCOPE = (
    "Does the requested work need facts from saved World records? "
    "Exclude for invention, brainstorming, or writing from the conversation alone. "
    "A name or setting alone does not require research. Include when the request depends on "
    "established facts, continuity or checking records. Respect explicit source restrictions."
)


CREATIVE_SCOPE = (
    "May Buddy consult saved World records if needed? Include by default, including brainstorming and "
    "requests for a reply in chat. The destination of the reply does not restrict its sources. Exclude "
    "when the user rules out lookup or limits you to specific material, the conversation or fresh "
    "invention without campaign context. Respect restrictions carried forward from earlier turns. This "
    "choice never requires a lookup."
)


REPLY_SCOPE = (
    "Requested help: Make. Choose the immediate action. Where should the result go? "
    "A reply to the user belongs in discuss, even when the reply is polished, structured or intended for later use. "
    "Choose write_document to create a persistent page when the user asks to create the document itself "
    "or to save content. Creating a named document does not require the word save. "
    "A project mentioned as background is not a destination. Respect corrections, cancellation and chat-only instructions. "
    "Material supplied alone continues an outstanding user request for it, otherwise discuss."
)
REPLY_DISCUSSION = "Respond here in conversation. Ask the user a question, brainstorm, summarize or draft the requested content here without saving it."


def describe_make(action, *, wording=None):
    work, *rest = action.questions
    if "write_document" not in work.options:
        return action
    descriptions = {key: DESCRIPTIONS[key] for key in work.options}
    creative = wording in ("creative_scope_v3", "creative_scope_v4")
    reply = wording == "reply_scope_v2" or creative
    if reply:
        descriptions["discuss"] = REPLY_DISCUSSION
    if (wording == "save_scope_v1" or reply) and "graph_add" in descriptions:
        # The shared catalog distinguishes invention from saving a named object.
        descriptions["graph_add"] = work.option_descriptions["graph_add"]
        scope = CREATIVE_SCOPE if creative else MAKE_SCOPE
        rest = [
            question.model_copy(update={"question": scope}) if question.name == "source_scope" else question
            for question in rest
        ]
    rewritten = work.model_copy(update={
        "question": REPLY_SCOPE if reply else REQUEST_FIRST,
        "option_descriptions": descriptions,
    })
    return action.model_copy(update={"questions": (rewritten, *rest)})
