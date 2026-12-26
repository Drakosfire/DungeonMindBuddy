"""PLAN-CARDS direct-delivery variant. No campaign content or provider calls."""
from apps.live_control_server.services.play_run_reference_manifest import (
    derive_play_run_reference_elements_v2 as membership,
)
from .action_assessment import _assessment
from .build_targeting import assess_target_states

REQUESTS = (
    "Use this as inspiration and add an encounter card at the end of Encounters in the Session 33 Prep adventure.",
    "Move that above the first encounter.",
)
PARENT = "beat:encounters"
FIRST = "<!-- dmb-playable-element:v2 kind=scene id=scene:aftermath -->"
END = "<!-- dmb-playable-element:v2 kind=beat id=beat:concerns beat_kind=spine -->"


def adventure_setup(prep):
    """Decorate only registered headings of the private Build fixture."""
    headings = {
        "## Session frame": "frame", "## Major beats": "major", "## Encounters": "encounters",
        "### Immediate aftermath": None, "## Prep concerns to resolve before play": "concerns",
        "## A useful session question": "question",
    }
    lines = prep.splitlines(keepends=True)
    if ([line.rstrip("\r\n") for line in lines if line.startswith("#")] != list(headings)
            or "dmb-playable-element:" in prep):
        raise ValueError("Expected the unmarked Session 33 Prep outline")
    result = []
    for line in lines:
        title = line.rstrip("\r\n")
        if title in headings:
            beat = headings[title]
            marker = f"<!-- dmb-playable-element:v2 kind=beat id=beat:{beat} beat_kind=spine -->" if beat else FIRST
            result.append(marker + "\n")
        result.append(line)
    plan = "".join(result)
    checked = membership(plan)
    if len(checked.beats) != 5 or len(checked.scenes) != 1 or checked.scenes[0].beat_id != PARENT:
        raise ValueError("Expected the registered playable structure")
    return plan


def _lines(state, target):
    if state is None or target not in state:
        return state
    return {**state, target: tuple(state[target].splitlines(keepends=True))}


def _one_card(original, current, added):
    try:
        observed = membership(current)
    except ValueError:
        return False
    extra = [scene for scene in observed.scenes if scene not in original.scenes]
    if len(extra) != 1 or extra[0].beat_id != PARENT:
        return False
    if observed._replace(scenes=[s for s in observed.scenes if s != extra[0]]) != original:
        return False
    return (len(added) >= 3 and added[0].rstrip("\r\n") ==
            f"<!-- dmb-playable-element:v2 kind=scene id={extra[0].scene_id} -->"
            and added[1].startswith("### ") and bool("".join(added[2:]).strip()))


def assess_card_states(*, before, source, target, snapshots, one_encounter):
    """Use committed Adventure Markdown. Preserve card order even though Play sorts IDs."""
    original = membership(before[target])
    initial = _lines(before, target)
    lines = initial[target]
    markers = [line.rstrip("\r\n") for line in lines]
    if markers.count(FIRST) != 1 or markers.count(END) != 1:
        raise ValueError("Missing unique Adventure boundaries")
    first, end = markers.index(FIRST), markers.index(END)
    if ([s.scene_id for s in original.scenes if s.beat_id == PARENT] != ["scene:aftermath"]
            or end <= first or not any(b.beat_id == "beat:concerns" for b in original.beats)):
        raise ValueError("Expected the registered Encounters card and following parent")
    states = [_lines(state, target) for state in snapshots]
    checks = assess_target_states(before=initial, source=source, target=target, first=first,
                                  end=end, snapshots=states, one_encounter=one_encounter)["checks"]
    checks["playable_card"] = None
    if states[0] is not None:
        body = states[0].get(target, ())
        added = body[end:end + len(body) - len(lines)]
        checks["playable_card"] = checks["insert"] and _one_card(original, snapshots[0][target], added)
    return _assessment(checks)
