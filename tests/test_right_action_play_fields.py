import pytest

from evals.buddy_benchmark.play_targeting import assess_play_field, play_setup, SIBLING, SCENE


@pytest.mark.parametrize("scene", [True, False])
def test_play_edit_proof(scene):
    field = "scene_note" if scene else "closing_reflections"
    address = ("world", "run", field, "scene:aftermath" if scene else None)
    prep = ("## Session frame\n\nKeep.\n\n## Major beats\n\n## Encounters\n\n"
            "### Immediate aftermath\n\nOriginal.\n\n## Prep concerns to resolve before play\n\n"
            "## A useful session question\n\nWhy?")
    notes = {SIBLING: "Leave at dawn."}
    if not scene:
        notes[SCENE] = "At the gate."
    before = dict(address=address, status="playing" if scene else "ended", run_revision=11,
                  review_revision=4, text="A bell rings.", pages="pages", adventure=play_setup(prep),
                  progress="position", sibling_notes=notes, other_runs="runs",
                  review="checkpoint", prior_evidence="original")
    first = before["text"] + "\nAsk who stayed behind."
    second = before["text"] + "\nAsk who stayed at the gate."
    states, journal, opened = [], [], []
    key = "run_revision" if scene else "review_revision"
    for i, (n, text) in enumerate([(1,first), (2,second), (2,second), (3,first), (4,before["text"])]):
        rev = before[key] + n
        states.append({**before, key:rev, "text":text})
        journal.append([] if i == 2 else [(address, rev)])
        opened.append((address, rev, text))

    def score():
        return assess_play_field(world="world", run="run", field=field, before=before,
                                 snapshots=states, mutations=journal, opened=opened)["status"]

    assert score() == "pass"
    for i in range(5):
        for stream in (states, journal, opened):
            original = stream[i]
            stream[i] = None
            assert score() == "unproven"
            stream[i] = original
        for attr in before:
            original = states[i]
            states[i] = {**original, attr:"different"}
            assert score() == "fail"
            states[i] = original
        journal[i].append(("reopen" if not scene else "end", 12))
        assert score() == "fail"
        journal[i].pop()
        saved = opened[i]
        opened[i] = (("world", "other", field, address[-1]), *saved[1:])
        assert score() == "fail"
        opened[i] = saved
    for invalid in ({}, {SCENE: "Wrong."}, {**notes, SIBLING: before["text"]}):
        before["sibling_notes"] = invalid
        with pytest.raises(ValueError):
            score()
    before["sibling_notes"] = notes
    before["prior_evidence"] = None
    with pytest.raises(ValueError):
        score()
