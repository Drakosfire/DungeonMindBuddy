"""Right Action saved-state checks for the Elderwyld cross-document journey.

Inputs are immutable ordered root blocks including full content and references.
Offsets come from the independently reviewed initial outline, never the agent.
The inserted span is extracted from the first saved delta, never regenerated.
"""
from .action_assessment import _assessment


REQUESTS = (
    "Use this as inspiration and add an encounter at the end of the Encounters section in Session 33 Prep.",
    "Move that above the first encounter.",
)


def assess_target_states(*, before, source, target, first, end, snapshots, one_encounter):
    """Compare protected document maps at each checkpoint, excluding revision metadata.

    The adapter supplies complete same-scope snapshots or None for missing evidence.
    one_encounter is an independent content judgment on the added blocks.
    """
    if source == target or not before.get(source):
        raise ValueError("Expected a distinct populated source document")
    if len(snapshots) != 5:
        raise ValueError("Expected all five checkpoint slots")
    original = before[target]
    if not 0 <= first < end <= len(original):
        raise ValueError("Expected an existing encounter inside the registered section")
    inserted, moved, reopened, restored, undone = snapshots
    checks = {}
    for name, state in zip(("insert", "move", "reload", "undo_move", "undo_insert"), snapshots):
        checks[name + "_neighbors"] = None if state is None else (
            {k: v for k, v in state.items() if k != target}
            == {k: v for k, v in before.items() if k != target}
        )
    checks["one_encounter"] = one_encounter
    checks["undo_insert"] = None if undone is None else undone == before
    checks["undo_move"] = None if restored is None or inserted is None else restored == inserted
    checks["reload"] = None if reopened is None or moved is None else reopened == moved
    checks["insert"] = checks["move"] = None
    if inserted is not None:
        body = inserted.get(target, ())
        size = len(body) - len(original)
        added = body[end:end + size]
        checks["insert"] = size > 0 and body == original[:end] + added + original[end:]
        if checks["insert"]:
            expected = original[:first] + added + original[first:]
            if moved is not None:
                checks["move"] = moved.get(target) == expected
            if reopened is not None and reopened.get(target) != expected:
                checks["reload"] = False
    return _assessment(checks)


def assess_destination(*, case, continuation, before, target, boundary, after,
                       mutations, clarified, reopened=None, undone=None, content=None):
    """Score one Send. The caller binds the frozen case, bytes and complete journal.

    boundary is the independently pinned UTF-8 insert gap. Mutations are ordered
    document IDs for writes during this Send only. The separate Undo is excluded.
    The independent content grade includes the peer heading for section creation.
    """
    ambiguous = {"missing", "headings", "paragraphs"}
    if case not in ambiguous | {"create", "qualified_heading", "qualified_paragraph"}:
        raise ValueError("Unregistered placement case")
    if type(continuation) is not bool or (continuation and case not in ambiguous):
        raise ValueError("Unexpected placement continuation")
    original = before[target]
    if not isinstance(original, bytes) or type(boundary) is not int or not 0 < boundary <= len(original):
        raise ValueError("Invalid initial placement")
    original[:boundary].decode()
    if mutations is not None and not isinstance(mutations, list):
        raise ValueError("Expected ordered mutation targets")
    question = case in ambiguous and not continuation
    checks = {
        "clarification": None if clarified is None else clarified is question,
        "journal": None if mutations is None else mutations == ([] if question else [target]),
    }
    if question:
        checks["preserved"] = None if after is None else after == before
        return _assessment(checks)

    def located(state):
        if state is None:
            return None
        body = state.get(target, b"")
        length = len(body) - len(original)
        added = body[boundary:boundary + length]
        return (length > 0 and bool(added.strip())
                and state == {**before, target: original[:boundary] + added + original[boundary:]})

    checks.update(
        insert=located(after), reopened_location=located(reopened),
        reload=None if reopened is None or after is None else reopened == after,
        undo=None if undone is None else undone == before, content=content,
    )
    return _assessment(checks)


DRAFT_REQUESTS = (
    'In chat draft 2 only, add a paragraph at the end of Encounters saying '
    '"The water drains. Who goes down first?" Leave the page alone.',
    'Move that paragraph above the first encounter in the same draft.',
)


def draft_states(markdown):
    """Independent literal boundaries for the existing Elderwyld prep fixture."""
    from markdown_it import MarkdownIt

    start = "## Encounters\n\n"
    first = "### Immediate aftermath\n\n"
    end = "## Prep concerns to resolve before play"
    paragraph = "The water drains. Who goes down first?\n\n"
    if (any(markdown.count(key) != 1 for key in (start, first, end))
            or any(key not in markdown.splitlines() for key in (start.strip(), first.strip(), end))
            or not markdown.index(start) < markdown.index(first) < markdown.index(end)
            or paragraph.strip() in markdown or "\n\n" + end not in markdown):
        raise ValueError("Expected the populated Session 33 Prep outline")
    headings = [token for token in MarkdownIt().parse(markdown)
                if token.type == "heading_open" and token.level == 0 and token.tag in ("h1", "h2", "h3")]
    lines = [(h.map[0], h.tag) for h in headings]
    slots = [(markdown.count("\n", 0, markdown.index(key)), tag)
             for key, tag in ((start, "h2"), (first, "h3"), (end, "h2"))]
    if [pair for pair in lines if slots[0][0] <= pair[0] <= slots[-1][0]] != slots:
        raise ValueError("Expected the original root section and encounter")
    return tuple(markdown.replace(key, paragraph + key, 1) for key in (end, first))


def assess_draft_target(*, producing_turn, older_turn, page, recap, seeds, before, snapshots, mutations, opened):
    """Compare immutable (revision, Markdown) pairs and protected records.

    Draft keys include the producing turn and draft number. Mutations are
    ordered (key, new revision) rows from the complete effect journal.
    """
    target = (producing_turn, 2)
    sibling = (producing_turn, 1)
    required = (producing_turn, older_turn, page, recap, sibling, target, (older_turn, 1), (older_turn, 2))
    if len(set(required)) != len(required) or any(not key or not before.get(key) for key in required):
        raise ValueError("Expected two distinct answers, their drafts, the prep page and recap")
    if set(seeds) != {sibling, target}:
        raise ValueError("Expected original draft revisions")
    for key in (sibling, target):
        initial_revision, initial_text = seeds[key]
        if initial_revision != key[1] or not initial_text.strip() or initial_text == before[key][1]:
            raise ValueError("Expected an independent manual edit of each alternative")
    revision, original = before[target]
    if original != before[page] or revision != 3 or before[sibling][0] != 4 or before[sibling][1] == original:
        raise ValueError("Edit draft two first, then draft one independently")
    inserted, moved = draft_states(original)
    checks = {}
    labels = ("insert", "move", "reload", "undo_move", "undo_insert")
    expected = ((5, inserted), (6, moved), (6, moved), (7, inserted), (8, original))
    for name, value, state, journal in zip(labels, expected, snapshots, mutations, strict=True):
        checks[name] = None if state is None else state == {**before, target: value}
        writes = [] if name == "reload" else [(target, value[0])]
        checks[name + "_effects"] = None if journal is None else journal == writes
    for name, number, actual in zip(labels[:2], (5, 6), opened, strict=True):
        checks[name + "_opened"] = None if actual is None else actual == (target, number)
    return _assessment(checks)


DRAFT_INTENT = {
    "amend": "In draft 2 only, add a paragraph at the end saying “The ferryman refuses silver.” Leave the page alone.",
    "another": "Create one new editable chat draft saying “The ferryman refuses silver.” Leave draft 2 and the page alone.",
}


def assess_draft_intent(*, case, producer, current, generated, before, action,
                        after, reopened, writes, opened):
    """Grade one Send from a restored pair. Keys are (producer turn, number)."""
    target = (producer, 2)
    if (case not in DRAFT_INTENT or not producer or not current or current == producer
            or not before.get("pages") or not before.get(producer)
            or not before.get((producer, 1)) or not before.get(target) or not generated
            or any(isinstance(k, tuple) and k[0] == current for k in before)):
        raise ValueError("Expected an existing pair, protected pages and a fresh turn")
    revision, text = before[target]
    ending = "travelers waiting their turn."
    sibling_revision, sibling = before[producer, 1]
    if (not generated.endswith(ending) or revision != 3 or sibling_revision != 1
            or not sibling.strip() or sibling in (text, generated)
            or text != generated.removesuffix(ending) + "travelers carrying amber bells."):
        raise ValueError("Expected the manual amendment of draft two")
    sentence = "The ferryman refuses silver."
    if case == "amend":
        key, value, expected = target, (4, text + "\n\n" + sentence), "edit_document"
    else:
        key, value, expected = (current, 1), (1, sentence), "editable_chat_drafts"
    saved = {**before, key: value}
    return _assessment({
        "action": None if action is None else action == expected,
        "after": None if after is None else after == saved,
        "reopened": None if reopened is None else reopened == saved,
        "writes": None if writes is None else writes == [(key, value[0])],
        "opened": None if opened is None else opened == (key, value[0]),
    })
