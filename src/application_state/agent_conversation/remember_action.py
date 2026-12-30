"""Versioned inventory choices on the authorized Remember ballot only."""

CHOICES = {
    "find": "Check whether a named record exists or locate it by title or name. "
            "Search the saved page and statblock catalog, including questions about imports or dedicated pages.",
    "list": "Enumerate or count saved pages or statblocks by name, title or kind. "
            "For facts inside records or lists of events or participants choose read_source.",
}


def remember(action, domain, *, lineup=None):
    if domain != "remember":
        return action
    work, *rest = action.questions
    if (action.state.get("surface") != "world" or work.name != "requested_work"
            or not work.question.startswith("Requested help: Remember. ")
            or "read_source" not in work.options or set(work.options).intersection(CHOICES)
            or set(work.options) != set(work.option_descriptions)):
        raise ValueError("Expected the original Remember menu")
    descriptions = dict(work.option_descriptions)
    choices = dict(CHOICES)
    if lineup == "lineup_v3":
        descriptions["read_source"] = (
            "What did I prepare, plan or run? Read the session record. Carry the session forward "
            "through follow-ups about preparation or play. Naming Combat Tracker or an encounter "
            "identifies where the preparation happened, not a switch to the current roster. "
            + work.option_descriptions["read_source"])
        choices["read_saved_lineup"] = (
            "Who is on the roster now? Count or name combatants currently saved in the open "
            "encounter or linked Adventure card. After a session question, use this only for "
            "a switch to the current lineup. For past preparation use read_source.")
    elif lineup == "lineup_v2":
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
