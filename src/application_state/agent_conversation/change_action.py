"""Versioned Change wording. Only replace descriptions on the already authorized menu."""

INSTRUCTIONS = ("Requested help: Change. What should Buddy do now? Distinguish a change of mind from a request to change a saved item. "
 "A preference, fact or correction updates the conversation. It only directs a write if the user asks Buddy to apply it or supplies a missing detail for an outstanding edit. "
 "A preview, an assistant suggestion or an already completed save is not an outstanding edit. Follow the latest instruction, including cancellation or deferral.")
DESCRIPTIONS = {
 "discuss":"Acknowledge a preference, corrected fact or wording, develop it in chat, or remember a change for later. Choose this when the user has not asked Buddy to apply the change.",
 "edit_document":"The user directs Buddy to change a known saved document now. They may name the page or refer to a previous save. Apply the requested edit, including a correction described earlier, to any part of the page.",
 "preview_document":"Explore what a proposed edit would look like. Read the named or previously identified saved document and show the result in chat without saving."
}


def describe_change(action):
    work, *rest = action.questions
    if "edit_document" not in work.options:
        return action
    revised = work.model_copy(update={
        "question": INSTRUCTIONS,
        "option_descriptions": {
            key: DESCRIPTIONS.get(key, text) for key, text in work.option_descriptions.items()
        },
    })
    return action.model_copy(update={"questions": (revised, *rest)})
