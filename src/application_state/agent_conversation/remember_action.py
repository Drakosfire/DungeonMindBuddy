"""Versioned inventory choices on the authorized Remember ballot only."""

CHOICES = {
    "find": "Check whether a named record exists or locate it by title or name. "
            "Search the saved page and statblock catalog, including questions about imports or dedicated pages.",
    "list": "Enumerate or count saved pages or statblocks by name, title or kind. "
            "For facts inside records or lists of events or participants choose read_source.",
}


def remember(action, domain, *, lineup=None, page_scope=False):
    if domain != "remember":
        return action
    work, *rest = action.questions
    if (action.state.get("surface") != "world" or work.name != "requested_work"
            or not work.question.startswith("Requested help: Remember. ")
            or "read_source" not in work.options or set(work.options).intersection(CHOICES)
            or set(work.options) != set(work.option_descriptions)):
        raise ValueError("Expected the original Remember menu")
    descriptions = dict(work.option_descriptions)
    if page_scope:
        descriptions["read_saved_work"] = (
            "Answer from the open saved page. When the question asks what this page says, "
            "a named person, place or event is the subject within it. A quote or citation "
            "from this page needs only this action.")
        descriptions["read_saved_work_and_source"] = (
            "Only when the user asks for BOTH the open page AND independent evidence, "
            "such as comparing this page with a separate session recap. A subject name "
            "or a request to cite the passage does not request another source.")
        descriptions["read_source"] = (
            "Search World records or rules for facts without using the open page. "
            "Use this for a named document requested independently of the current page. "
            "If the question is about a subject on this page, choose read_saved_work.")
    choices = dict(CHOICES)
    if lineup == "lineup_v2":
        descriptions["read_source"] = (
            "Use the session record for what was prepared, planned or played, including a follow-up "
            "about a past encounter in Combat Tracker. A matching open encounter cannot establish "
            "its past roster. " + work.option_descriptions["read_source"])
        choices["read_saved_lineup"] = (
            "Read the current saved lineup only. Count or name combatants in the open encounter "
            "or the encounter linked to the focused Adventure card. Choose this for what is saved "
            "now, including a switch from past events to the current roster.")
    elif lineup == "lineup_v1":
        choices["read_saved_lineup"] = (
            "Count or name combatants saved in the current Combat Tracker encounter or linked to the "
            "focused Adventure card. For earlier session preparation, planned events or actual play "
            "use read_source. For page or statblock titles use find or list.")
    expanded = work.model_copy(update={
        "options": (*work.options, *choices),
        "option_descriptions": {**descriptions, **choices},
    })
    return action.model_copy(update={"questions": (expanded, *rest)})
