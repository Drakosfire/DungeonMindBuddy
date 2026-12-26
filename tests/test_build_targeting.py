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


def test_numbered_draft_keeps_sibling_page_and_producing_turn():
    from evals.buddy_benchmark.build_targeting import assess_draft_target

    key = ("answer", 2)
    start = "## Encounters\n\n"
    scene = "### Immediate aftermath\n\nEdited by hand.\n\n"
    end = "## Prep concerns to resolve before play\n\nUnchanged."
    paragraph = "The water drains. Who goes down first?\n\n"
    original = start + scene + end
    before = {key: (3, original), ("answer", 1): (4, original + " Other."),
              "page": original, "recap": "Source", "answer": "Prior chat", "older": "Older answer",
              ("older", 1): (1, "Older"), ("older", 2): (2, original)}
    inserted = start + scene + paragraph + end
    moved = start + paragraph + scene + end
    versions = [(5, inserted), (6, moved), (6, moved), (7, inserted), (8, original)]
    states = [{**before, key: version} for version in versions]
    writes = [[(key, 5)], [(key, 6)], [], [(key, 7)], [(key, 8)]]
    links = [(key, 5), (key, 6)]

    seeds = {key: (2, "Second initial"), ("answer", 1): (1, "First initial")}

    def check(snapshots=states, mutations=writes, opened=links, initial=seeds):
        return assess_draft_target(producing_turn="answer", older_turn="older",
                                   page="page", recap="recap", seeds=initial, before=before,
                                   snapshots=snapshots, mutations=mutations, opened=opened)["status"]

    assert check() == "pass"
    for i in range(5):
        for protected in before:
            assert check(states[:i] + [{**states[i], protected: "changed"}] + states[i+1:]) == "fail"
        assert check(states[:i] + [None] + states[i+1:]) == "unproven"
        assert check(mutations=writes[:i] + [writes[i] + [("page", 7)]] + writes[i+1:]) == "fail"
        assert check(mutations=writes[:i] + [None] + writes[i+1:]) == "unproven"
    assert check([{**states[0], key: (5, inserted.replace("Edited by hand.", "Stale."))}, *states[1:]]) == "fail"
    assert check(opened=[(("older", 2), 5), links[1]]) == "fail"
    assert check(opened=[links[0], (key, 5)]) == "fail"
    assert check(opened=[links[0], None]) == "unproven"

    import pytest
    for draft in seeds:
        with pytest.raises(ValueError, match="manual edit"):
            check(initial={**seeds, draft: (draft[1], before[draft][1])})


def test_draft_boundaries_require_the_actual_root_section():
    import pytest
    from evals.buddy_benchmark.build_targeting import draft_states

    body = "## Encounters\n\n### Immediate aftermath\n\nBody.\n\n## Prep concerns to resolve before play"
    for invalid in (body.replace("###", "  ###"), "#"+body, "> "+body, "```\n"+body+"\n```",
                    body.replace("Body.", "## Unrelated"), body.replace("###", "> ###")):
        with pytest.raises(ValueError):
            draft_states(invalid)


def test_draft_intent_distinguishes_new_alternative_from_in_place_edit():
    from evals.buddy_benchmark.build_targeting import assess_draft_intent
    import pytest

    original = "A ferry serves travelers waiting their turn."
    edited = "A ferry serves travelers carrying amber bells."
    before = {"pages": {"p": "Page"}, "old": original,
              ("old", 1): (1, "Ford"), ("old", 2): (3, edited)}
    sentence = "The ferryman refuses silver."
    for case, action, key, change in [
        ("amend", "edit_document", ("old", 2), (4, edited + "\n\n" + sentence)),
        ("another", "editable_chat_drafts", ("new", 1), (1, sentence)),
    ]:
        saved = {**before, key: change}
        args = dict(producer="old", current="new", generated=original, before=before,
                    case=case, action=action, after=saved, reopened=saved,
                    writes=[(key, change[0])], opened=(key, change[0]))
        def grade(**overrides):
            return assess_draft_intent(**{**args, **overrides})["status"]
        assert grade() == "pass"
        for name in ("action", "after", "reopened", "writes", "opened"):
            assert grade(**{name: None}) == "unproven"
        assert grade(action="discuss") == "fail"
        assert grade(writes=args["writes"] * 2) == "fail"
        assert grade(opened=(("old", 1), 1)) == "fail"
        for protected in saved:
            assert grade(reopened={**saved, protected: "changed"}) == "fail"
        assert grade(after={**saved, ("old", 2): (4, "Waiting.\n\n" + sentence)}) == "fail"
        with pytest.raises(ValueError):
            grade(generated=edited)
        for key, wrong in [(("old", 2), (3, "Unrelated.")), (("old", 1), (1, edited)),
                           (("old", 1), (1, original))]:
            with pytest.raises(ValueError):
                grade(before={**before, key: wrong})
