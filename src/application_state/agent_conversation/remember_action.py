"""Versioned inventory choices on the authorized Remember ballot only."""

CHOICES = {
    "find": "Check whether a named record exists or locate it by title or name. "
            "Search the saved page and statblock catalog, including questions about imports or dedicated pages.",
    "list": "Enumerate or count saved pages or statblocks by name, title or kind. "
            "For facts inside records or lists of events or participants choose read_source.",
}


def remember(action, domain):
    if domain != "remember":
        return action
    work, *rest = action.questions
    if (action.state.get("surface") != "world" or work.name != "requested_work"
            or not work.question.startswith("Requested help: Remember. ")
            or "read_source" not in work.options or set(work.options).intersection(CHOICES)
            or set(work.options) != set(work.option_descriptions)):
        raise ValueError("Expected the original Remember menu")
    expanded = work.model_copy(update={
        "options": (*work.options, *CHOICES),
        "option_descriptions": {**work.option_descriptions, **CHOICES},
    })
    return action.model_copy(update={"questions": (expanded, *rest)})
