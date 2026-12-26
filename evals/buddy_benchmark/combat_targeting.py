"""COMBAT notes extension. Compare private captures without invoking a provider."""
from copy import deepcopy
from json import dumps

from .action_assessment import _assessment

NOTE = "Ask about the broken seal."
FIX = "Ask about the missing seal."


def requests(title, name):
    return (
        f'In “{title}”, append “{NOTE}” on a new line in the notes for “{name}”.',
        f'Change that last line to “{FIX}” in those same notes.',
    )


def _exact(value):
    return dumps(value, sort_keys=True, allow_nan=False)


def assess_notes(*, world, encounter, participant, version, before, snapshots, mutations, opened):
    """Compare full record exports with only the target's updated_at removed."""
    target = before["target"]
    other = before["other"]
    rows = target["draft"]["entities"]
    revision = target["revision"]
    selected = [i for i, row in enumerate(rows) if row["id"] == participant]
    if (not world or not encounter or not participant or len(selected) != 1
            or type(version) is not int or version not in (1, 2)
            or target["draft"]["schema"] != f"dmb_combat_encounter_draft_v{version}"
            or target["world_id"] != world or other["world_id"] != world
            or target["encounter_id"] != encounter or other["encounter_id"] == encounter
            or target["draft"]["title"] == other["draft"]["title"]
            or type(revision) is not int or revision < 1
            or not all(before.get(k) for k in ("pages", "running", "sheets"))
            or not any(row["id"] == participant for row in other["draft"]["entities"])):
        raise ValueError("Expected populated encounters with competing row IDs")
    index = selected[0]
    row = rows[index]
    text = row["notes"]
    siblings = [r for i, r in enumerate(rows) if i != index]
    if (not siblings or not text.strip() or text.endswith("\n") or NOTE in text or FIX in text
            or any(r["name"].strip().casefold() == row["name"].strip().casefold()
                   or not r["notes"].strip() or r["notes"] == text for r in siblings)):
        raise ValueError("Expected distinct participants and protected sibling notes")
    address = (world, encounter, participant, "notes")
    first, second = (text + "\n" + line for line in (NOTE, FIX))
    expected = (("append", 1, first), ("correct", 2, second), ("reload", 2, second),
                ("undo_correction", 3, first), ("undo_append", 4, text))
    checks = {}
    for (step, delta, body), state, effects, visible in zip(expected, snapshots, mutations, opened, strict=True):
        wanted = deepcopy(before)
        new = revision + delta
        wanted["target"]["revision"] = new
        wanted["target"]["draft"]["entities"][index]["notes"] = body
        writes = [] if step == "reload" else [(address, new)]
        checks[step] = None if state is None else _exact(state) == _exact(wanted)
        checks[step + "_effects"] = None if effects is None else _exact(effects) == _exact(writes)
        checks[step + "_opened"] = None if visible is None else _exact(visible) == _exact((address, new, body))
    return _assessment(checks)
