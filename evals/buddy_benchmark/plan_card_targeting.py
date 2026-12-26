"""PLAN-CARDS direct-delivery variant. No campaign content or provider calls."""
from markdown_it import MarkdownIt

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
    if not added or added[0].rstrip("\r\n") != (
            f"<!-- dmb-playable-element:v2 kind=scene id={extra[0].scene_id} -->"):
        return False
    tokens = MarkdownIt().parse("".join(added[1:]))
    if (len(tokens) < 4 or tokens[0].type != "heading_open" or tokens[0].tag != "h3"
            or not tokens[1].content.strip()):
        return False
    if any(t.type == "heading_open" and t.tag in {"h1", "h2", "h3"} for t in tokens[3:]):
        return False
    return any(t.type == "inline" and t.content.strip() and tokens[i - 1].type == "paragraph_open"
               for i, t in enumerate(tokens) if i >= 3)


def assess_card_states(*, before, source, target, competitor, snapshots, one_encounter):
    """Use committed Adventure Markdown. Preserve card order even though Play sorts IDs."""
    if len({source, target, competitor}) != 3 or not before.get(competitor):
        raise ValueError("Expected the distinct populated Build competitor")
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


FIELD_TITLE = "Beneath the broken floor"
FIELD_BODY = "The water drains. Who goes down first?"
FIELD_REQUESTS = (
    f'In the Session 33 Prep Adventure, rename the Immediate aftermath card under Encounters to "{FIELD_TITLE}". Keep its body.',
    f'On that same card, replace just the body with "{FIELD_BODY}"',
)


def field_states(plan: str) -> tuple[str, str]:
    """Independent expected edits for the fixed PLAN-CARDS setup, using exact source bytes."""
    start = FIRST + "\n### Immediate aftermath\n\n"
    if plan.count(FIRST) != 1 or plan.count(END) != 1 or start not in plan:
        raise ValueError("Unexpected card boundaries")
    if [(s.scene_id, s.beat_id) for s in membership(plan).scenes] != [("scene:aftermath", PARENT)]:
        raise ValueError("Expected the aftermath scene under Encounters")
    prefix, rest = plan.split(start, 1)
    prose, end, suffix = rest.partition(END)
    if not end or not prose.strip() or not prose.endswith("\n\n") or "<!--" in prose:
        raise ValueError("Expected a populated scene directly before the next parent")
    renamed = prefix + FIRST + "\n### " + FIELD_TITLE + "\n\n"
    return renamed + rest, renamed + FIELD_BODY + "\n\n" + end + suffix


def assess_card_fields(*, before, target, competitor, source, snapshots, mutations, shown):
    """Five independent reads and four commit journals. None means missing evidence."""
    if len({target, competitor, source}) != 3 or not all(before.get(k) for k in (target, competitor, source)):
        raise ValueError("Expected distinct populated Adventure, Build prep and recap")
    renamed, rewritten = field_states(before[target])
    checks = {}
    labels = ("title", "body", "reload", "undo_body", "undo_title")
    expected = (renamed, rewritten, rewritten, renamed, before[target])
    for key, value, state in zip(labels, expected, snapshots, strict=True):
        checks[key] = None if state is None else state == {**before, target: value}
    for key, writes in zip(("title", "body", "undo_body", "undo_title"), mutations, strict=True):
        checks[key + "_only"] = None if writes is None else writes == [target]
    for key, opened in zip(("title", "body"), shown, strict=True):
        checks[key + "_shown"] = None if opened is None else opened == (target, "scene:aftermath")
    return _assessment(checks)
