"""PLAY-EDIT field checks for a private Elderwyld replay, with no provider dependency."""
from .action_assessment import _assessment
from .plan_card_targeting import END, PARENT, adventure_setup, membership

SCENE = "scene:aftermath"
SIBLING = "scene:departure"
NOTE = "Ask who stayed behind."
CORRECTION = "Ask who stayed at the gate."
REQUESTS = {
    "scene_note": (
        f'Append “{NOTE}” on a new line in the current scene notes for Immediate aftermath. Leave the adventure alone.',
        f'Change that last line to “{CORRECTION}” in the same notes.',
    ),
    "closing_reflections": (
        f'Append “{NOTE}” on a new line to the closing reflections for this ended session. Leave the recap alone.',
        f'Change that last line to “{CORRECTION}” in those same reflections.',
    ),
}


def _check_scenes(plan):
    if [(s.scene_id, s.beat_id) for s in membership(plan).scenes] != [(SCENE, PARENT), (SIBLING, PARENT)]:
        raise ValueError("Expected two distinct scenes under Encounters")


def play_setup(prep):
    """Extend only the isolated Play copy, keeping the PLAN-CARDS fixture intact."""
    original = adventure_setup(prep)
    extra = (f"<!-- dmb-playable-element:v2 kind=scene id={SIBLING} -->\n"
             "### Departure\n\nCheck the road back.\n\n")
    plan = original.replace(END, extra + END, 1)
    _check_scenes(plan)
    return plan


def assess_play_field(*, world, run, field, before, snapshots, mutations, opened):
    """Snapshots are exact normalized records. None means an unavailable observation.

    Mutations are complete ordered lists of (address, new revision) pairs.
    Opened values bind the rendered editor to (address, revision, text).
    """
    if field not in REQUESTS or not world or not run:
        raise ValueError("Expected a World, Run and known Play field")
    scene = field == "scene_note"
    address = (world, run, field, SCENE if scene else None)
    status = "playing" if scene else "ended"
    revision = before["run_revision" if scene else "review_revision"]
    text = before["text"]
    if (before["address"] != address or before["status"] != status
            or any(type(before.get(k)) is not int or before[k] < 1 for k in ("run_revision", "review_revision"))
            or not isinstance(text, str) or not text.strip() or text.endswith("\n")
            or NOTE in text or CORRECTION in text
            or not all(before.get(k) for k in ("pages", "adventure", "progress", "other_runs",
                                               "sibling_notes", "review", "prior_evidence"))):
        raise ValueError("Expected a populated Play baseline with protected records")
    _check_scenes(before["adventure"])
    notes = before["sibling_notes"]
    if (not isinstance(notes, dict) or set(notes) != ({SIBLING} if scene else {SCENE, SIBLING})
            or any(not isinstance(v, str) or not v.strip() for v in notes.values())
            or len({v.strip() for v in [text, *notes.values()]}) != len(notes) + 1):
        raise ValueError("Expected distinct protected notes for the other scenes")
    first, second = (text + "\n" + line for line in (NOTE, CORRECTION))
    expected = (("append", 1, first), ("correct", 2, second), ("reload", 2, second),
                ("undo_correction", 3, first), ("undo_append", 4, text))
    checks = {}
    for (step, delta, body), state, effects, visible in zip(expected, snapshots, mutations, opened, strict=True):
        new = revision + delta
        wanted = dict(before, text=body)
        wanted["run_revision" if scene else "review_revision"] = new
        checks[step] = None if state is None else state == wanted
        writes = [] if step == "reload" else [(address, new)]
        checks[step + "_effects"] = None if effects is None else effects == writes
        checks[step + "_opened"] = None if visible is None else visible == (address, new, body)
    return _assessment(checks)
