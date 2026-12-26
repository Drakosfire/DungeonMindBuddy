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
