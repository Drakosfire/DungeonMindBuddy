"""Versioned Change wording. Only replace descriptions on the already authorized menu."""

INSTRUCTIONS = ("Requested help: Change. What should Buddy do now? Distinguish a change of mind from a request to change a saved item. "
 "A preference, fact or correction updates the conversation. It only directs a write if the user asks Buddy to apply it or supplies a missing detail for an outstanding edit. "
 "A preview, an assistant suggestion or an already completed save is not an outstanding edit. Follow the latest instruction, including cancellation or deferral.")
DESCRIPTIONS = {
 "discuss":"Acknowledge a preference, corrected fact or wording, develop it in chat, or remember a change for later. Choose this when the user has not asked Buddy to apply the change.",
 "edit_document":"The user directs Buddy to change a known saved document now. They may name the page or refer to a previous save. Apply the requested edit, including a correction described earlier, to any part of the page.",
 "preview_document":"Explore what a proposed edit would look like. Read the named or previously identified saved document and show the result in chat without saving."
}


DRAFT_DESCRIPTION = (" Also use for changing an existing numbered chat draft in place, including moving "
                     "the previous edit in that draft. Keep the change in the requested destination.")


def describe_change(action, *, adventure=False, placement=False, direct_caret=False, draft_action=False, drafts=False, play_fields=False, combat_notes=False):
    work, *rest = action.questions
    if "edit_document" not in work.options:
        return action
    descriptions = dict(DESCRIPTIONS)
    if placement or direct_caret:
        descriptions["edit_document"] += (
            " For placement at a cursor or selection, use a Build suggestion instead."
        )
        descriptions["propose_build_edit"] = (
            "Insert text at the cursor, replace a selection or suggest a change in the open Build editor. "
            "Use the current request for permission and earlier dialogue to identify the text. "
            "Discuss ideas in chat when the user requests no placement."
        )
        descriptions["propose_build_edit_with_source"] = (
            "The current request asks for a Build editor change such as insertion at the cursor "
            "and also requires independent World evidence or rules."
        )
    if direct_caret:
        descriptions["edit_document"] = DESCRIPTIONS["edit_document"] + (
            " Also use this for a direct instruction to insert text here or at the cursor "
            "in the open Build page. The insertion is saved immediately. Exclude requests "
            "for a suggestion, preview or review before saving."
        )
        descriptions["propose_build_edit"] = (
            "Show a suggested change in the open Build editor for review before saving. "
            "Use this for a proposed cursor insertion, a request to see it first, or replacement "
            "of selected text. A direct instruction to insert at the cursor uses edit_document."
        )
    if drafts and draft_action and "editable_chat_drafts" in work.options:
        descriptions["edit_document"] = (
            "Edit an existing item in place. Adding, removing, moving or replacing text in a "
            "numbered chat draft changes that draft alone, even when the page must stay untouched. "
            + descriptions["edit_document"]
        )
        descriptions["editable_chat_drafts"] = (
            "Create a separate new editable alternative in chat, leaving every existing draft intact. "
            "Choose this only when the user wants another version. Use dialogue alone."
        )
    elif drafts:
        descriptions["edit_document"] += DRAFT_DESCRIPTION
    if play_fields:
        descriptions["edit_document"] += (
            " Also use for a direct request to append or correct saved scene notes or closing reflections, "
            "including a follow-up to the last such edit. Editing session text does not advance play. "
            "Discuss ideas for later without saving."
        )
    if combat_notes:
        descriptions["edit_document"] += (
            " Use for a direct request to edit a named participant’s notes in a named prepared encounter, "
            "or to correct the last such edit after navigating away. This only changes note text. "
            "Exclude running encounters, changes to HP, conditions, effects or turn order, and requests for ideas."
        )
    if adventure:
        descriptions["edit_document"] += (
            " Also save a scene insertion, scene title or body change in a named Adventure or one just created. "
            "Move a just-inserted scene before a sibling. Requests for review alone stay proposals."
        )
    revised = work.model_copy(update={
        "question": INSTRUCTIONS,
        "option_descriptions": {
            key: descriptions.get(key, text) for key, text in work.option_descriptions.items()
        },
    })
    return action.model_copy(update={"questions": (revised, *rest)})
