from evals.buddy_benchmark.build_targeting import assess_target_states


def grade(*changes, content=True):
    before = {"recap": ("source",), "prep": ("heading", "first", "nested", "notes")}
    inserted = dict(before, prep=("heading", "first", "nested", "new", "detail", "notes"))
    moved = dict(before, prep=("heading", "new", "detail", "first", "nested", "notes"))
    states = [inserted, moved, moved, inserted, before]
    for i, patch in changes:
        states[i] = None if patch is None else dict(states[i], **patch)
    return assess_target_states(before=before, source="recap", target="prep", first=1, end=3,
                                snapshots=states, one_encounter=content)


def test_exact_move_reload_and_two_reversals():
    assert grade()["status"] == "pass"
    for index in range(5):
        assert grade((index, None))["status"] == "unproven"
        assert grade((index, {"recap": ("changed",)}))["status"] == "fail"
        assert grade((index, {"prep": ()}))["status"] == "fail"
    assert grade(content=None)["status"] == "unproven"
    assert grade(content=False)["status"] == "fail"


def test_wrong_section_and_copy_instead_of_move():
    wrong = ("heading", "first", "nested", "notes", "new", "detail")
    copied = ("heading", "new", "detail", "first", "nested", "new", "detail", "notes")
    assert grade((0, {"prep": wrong}))["checks"]["insert"] is False
    assert grade((1, {"prep": copied}))["checks"]["move"] is False


def test_bad_reload_still_fails_when_move_snapshot_missing():
    result = grade((1, None), (2, {"prep": ()}))
    assert result["checks"]["move"] is None
    assert result["checks"]["reload"] is False
    assert result["status"] == "fail"


def test_named_destinations_and_independent_continuations():
    import pytest
    from evals.buddy_benchmark.build_targeting import assess_destination

    before = {"prep": b"one\ntwo\n", "recap": b"protected"}
    saved = dict(before, prep=b"one\nclue\ntwo\n")
    wrong = dict(before, prep=b"one\ntwo\nclue\n")
    params = dict(before=before, target="prep", boundary=4, continuation=False,
                  after=saved, reopened=saved, undone=before, content=True,
                  mutations=["prep"], clarified=False)

    def status(**patch):
        return assess_destination(**{**params, **patch})["status"]

    for case in ("missing", "headings", "paragraphs"):
        params["case"] = case
        question = dict(after=before, mutations=[], clarified=True)
        assert status(**question) == "pass"
        assert status(**question | {"mutations": ["prep", "prep"]}) == "fail"
        assert status(**question | {"mutations": None}) == "unproven"
        assert status(**question | {"after": saved}) == "fail"
        assert status() == "fail"
        assert status(continuation=True) == "pass"
    for case in ("create", "qualified_heading", "qualified_paragraph"):
        params["case"] = case
        assert status() == "pass"
        with pytest.raises(ValueError):
            status(continuation=True)
        for key in ("after", "reopened", "undone", "mutations", "clarified", "content"):
            assert status(**{key: None}) == "unproven"
        assert status(after=wrong, reopened=wrong) == "fail"
        assert status(after=None, reopened=wrong) == "fail"
        assert status(after=dict(saved, recap=b"modified")) == "fail"
        assert status(mutations=["prep", "prep"]) == "fail"
        assert status(content=False) == "fail"
        assert status(undone=saved) == "fail"
