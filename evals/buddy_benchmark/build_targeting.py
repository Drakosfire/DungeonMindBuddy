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
