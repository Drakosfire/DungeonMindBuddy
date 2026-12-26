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


def words(text):
    """Enumerate literal spans. Only Jev decides which spans are names."""
    import string
    return tuple(word for token in text.split()
                 if (word := token.strip(string.punctuation + "“”‘’…")))


def references(state):
    return tuple(dict.fromkeys(
        word for pair in state.get("completed_exchanges", ())
        for key in ("earlier_request", "earlier_reply") for word in words(pair[key])))


def ballots(state):
    from generationengine.types import ChoiceDecisionQuestion

    def ask(key, prompt, criteria):
        return ChoiceDecisionQuestion(name="inventory_" + key, question=prompt,
                                      options=tuple(criteria), option_descriptions=criteria)

    yield ask("records", "Which saved catalog does the current lookup concern?", {
        "pages": "Page titles or character sheet documents only.",
        "statblocks": "Creature statblocks only, including imported ones.",
        "both": "Both page titles and statblock names, or neither type specified."})
    yield ask("output", "What inventory result does the user want?", {
        "names": "Check existence, locate records or enumerate names.",
        "count": "Only report how many records."})
    yield ask("scope", "What should the inventory operation match?", {
        "all": "All records of the requested kind, without any name or title filter.",
        "named": "One or more specific names, title fragments or filters.",
        "unclear": "Reference is ambiguous. Ask which name to check."})
    for index, word in enumerate(words(state["user_utterance"])):
        yield ask(f"word_{index}", f"Current request word {index + 1} «{word}» in the inventory search.", {
            "skip": "Outside the desired literal name. Ignore record types, pronouns and superseded names.",
            "start": "First or only word of a target name or distinctive title fragment.",
            "join": "Further word in the same multi-word name or title fragment."})
    prior = references(state)
    # SystemOne accepts at most 255 options including the abstention.
    for offset in range(0, len(prior), 254):
        key = f"prior_{offset}" if offset else "prior"
        yield ask(key, "Resolve an implied name or alternate spelling from prior dialogue. "
                  "Use a prior word only if it names the requested subject and adds a necessary search term.", {
            "none": "No additional name needed. Never add a superseded name.",
            **{f"ref_{i}": word for i, word in enumerate(prior[offset:offset + 254], offset)}})


def with_arguments(action):
    return action.model_copy(update={"questions": (*action.questions, *ballots(action.state))})


def resolve(state, choices):
    from .inventory_answer import InventoryQuery

    terms = []
    scope = choices["inventory_scope"]
    if scope == "named":
        active = False
        for i, word in enumerate(words(state["user_utterance"])):
            vote = choices[f"inventory_word_{i}"]
            if vote == "join" and active:
                terms[-1] += " " + word
            elif vote != "skip":
                terms.append(word)
            active = vote != "skip"
        refs = references(state)
        for name, prior in choices.items():
            if name.startswith("inventory_prior") and prior != "none":
                terms.append(refs[int(prior.removeprefix("ref_"))])
    if not terms and (scope != "all" or choices["requested_work"] != "list"):
        return None
    return InventoryQuery(records=choices["inventory_records"], terms=tuple(dict.fromkeys(terms)),
                          output=choices["inventory_output"])
