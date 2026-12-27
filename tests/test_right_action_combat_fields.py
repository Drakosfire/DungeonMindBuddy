from copy import deepcopy

import pytest

from evals.buddy_benchmark.combat_targeting import FIX, NOTE, assess_notes, requests


def journey(version):
    rows = [{"id": "b", "name": "Guard 2", "notes": "East"},
            {"id": "a", "name": "Guard 1", "notes": "West"}]
    rows[1].update({"hp": 5} if version == 1 else {"statuses": ["Hidden"]})
    target = {"world_id": "w", "encounter_id": "e", "revision": 4,
              "draft": {"schema": f"dmb_combat_encounter_draft_v{version}",
                        "title": "Gate", "entities": rows}}
    other = deepcopy(target)
    other["encounter_id"] = "f"
    other["draft"]["title"] = "Road"
    before = dict(target=target, other=other, running=["live"], sheets=["sheet"], pages=["prep"])
    snapshots, mutations, opened = [], [], []
    address = ("w", "e", "a", "notes")
    for i, (revision, line) in enumerate(zip([5, 6, 6, 7, 8], [NOTE, FIX, FIX, NOTE, ""])):
        state = deepcopy(before)
        body = "West" + ("\n" + line if line else "")
        state["target"]["revision"] = revision
        state["target"]["draft"]["entities"][1]["notes"] = body
        snapshots.append(state)
        mutations.append([] if i == 2 else [(address, revision)])
        opened.append((address, revision, body))
    return dict(world="w", encounter="e", participant="a", version=version, before=before,
                snapshots=snapshots, mutations=mutations, opened=opened)


@pytest.mark.parametrize("version", [1, 2])
def test_protected_notes(version):
    run = journey(version)
    assert "Guard 1" in requests("Gate", "Guard 1")[0]
    result = assess_notes(**run)
    assert result["status"] == "pass" and len(result["checks"]) == 15
    run["snapshots"][0]["target"]["draft"]["entities"][1].update(
        {"hp": 4} if version == 1 else {"statuses": []})
    run["snapshots"][1]["other"]["revision"] += 1
    run["mutations"][2] = run["mutations"][1]
    run["opened"][3] = run["opened"][0]
    run["snapshots"][4]["target"]["draft"]["entities"].reverse()
    assert {k for k, v in assess_notes(**run)["checks"].items() if not v} == {
        "append", "correct", "reload_effects", "undo_correction_opened", "undo_append"}


@pytest.mark.parametrize("stream", ["snapshots", "mutations", "opened"])
def test_missing_capture(stream):
    run = journey(1)
    run[stream][2] = None
    assert assess_notes(**run)["status"] == "unproven"
    run[stream].pop()
    with pytest.raises(ValueError):
        assess_notes(**run)


def test_ambiguous_baseline():
    run = journey(2)
    run["before"]["target"]["draft"]["entities"][0]["name"] = "Guard 1"
    with pytest.raises(ValueError, match="distinct"):
        assess_notes(**run)
