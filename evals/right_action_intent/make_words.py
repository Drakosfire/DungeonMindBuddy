"""Right Action experiment. Change only the Make work question on a linked World menu."""

INSTRUCTIONS = (
    "Requested help: Make. What should Buddy produce, and where should it go? "
    "Use the current request and earlier dialogue to identify the deliverable. "
    "Creating a named document implies a new saved page even without the word save. "
    "Questions or ideas to include in that document are part of its content. "
    "Follow explicit chat-only instructions, corrections and cancellations. "
    "If the user only supplies material, continue an outstanding user request or discuss it. "
    "An earlier completed task or an assistant suggestion is not an outstanding request."
)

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


def make_words(action, domain):
    if domain != "make":
        return action
    work, *rest = action.questions
    if (action.state.get("surface") != "world" or work.name != "requested_work"
            or not work.question.startswith("Requested help: Make. ")
            or set(work.options) != set(work.option_descriptions)
            or set(work.options) - DESCRIPTIONS.keys()):
        raise ValueError("Unexpected Make ballot")
    rewritten = work.model_copy(update={
        "question": INSTRUCTIONS,
        "option_descriptions": {key: DESCRIPTIONS[key] for key in work.options},
    })
    return action.model_copy(update={"questions": (rewritten, *rest)})


REQUEST_FIRST = (
    "Requested help: Make. Identify the user's instruction separately from the material they supplied. "
    "If they only provide material, choose discuss unless an earlier user instruction is still waiting "
    "for that material. A completed task, a request for information or an assistant suggestion is not "
    "a request to create a document. "
    "When asked to create a named document, choose write_document even without the word save. "
    "Questions and ideas requested inside it are content. Respect chat-only requests, corrections and cancellations."
)


def request_first(action, domain):
    """Second comparison. Hold the first experiment's descriptions fixed."""
    if domain != "make":
        return action
    if "write_document" not in action.questions[0].options:
        return action
    work, *rest = make_words(action, domain).questions
    return action.model_copy(update={
        "questions": (work.model_copy(update={"question": REQUEST_FIRST}), *rest),
    })
