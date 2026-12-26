import pytest

from evals.buddy_benchmark.plan_card_targeting import FIRST, END, assess_card_states

PARENT = "<!-- dmb-playable-element:v2 kind=beat id=beat:encounters beat_kind=spine -->\n## Encounters\n\n"
CARD = FIRST + "\n### Aftermath\n\nMud.\n\n"
CHOICE = ("<!-- dmb-playable-element:v2 kind=choice id=choice:path scene=scene:aftermath -->\n"
          "### Path\n\n<!-- dmb-playable-element:v2 kind=option id=option:left -->\n- Left\n\n")
TAIL = END + "\n## Concerns\n\nKeep.\n"
ADDED = "<!-- dmb-playable-element:v2 kind=scene id=scene:gull -->\n### Gull\n\nÉlan.\n\n"


def grade(added=ADDED, moved=None, missing=None, content=True, prefix=PARENT, competitor="build"):
    before = dict(plan=prefix + CARD + CHOICE + TAIL, recap="Selected material", build="Same-named prep")
    first = dict(before, plan=prefix + CARD + CHOICE + added + TAIL)
    second = dict(before, plan=prefix + (moved or added) + CARD + CHOICE + TAIL)
    states = [first, second, second, first, before]
    if missing is not None:
        states[missing] = None
    return assess_card_states(before=before, source="recap", target="plan", competitor=competitor, snapshots=states,
                              one_encounter=content)


def test_move_card_with_exact_identity_and_preserve_choice():
    assert grade()["status"] == "pass"
    assert grade(moved=ADDED.replace("scene:gull", "scene:new"))["status"] == "fail"
    for i in range(5):
        assert grade(missing=i)["status"] == "unproven"
    assert grade(content=None)["status"] == "unproven"
    for wrong in ("missing", "plan", "recap"):
        with pytest.raises(ValueError):
            grade(competitor=wrong)
    with pytest.raises(ValueError):
        grade(prefix=PARENT.replace("beat:encounters", "beat:other"))


@pytest.mark.parametrize("added", [
    "### Gull\n\nÉlan.\n\n", ADDED.replace("scene:gull", "scene:aftermath"),
    ADDED + ADDED.replace("scene:gull", "scene:other"), ADDED.replace("Élan.", ""),
    ADDED.replace("Élan.", "## Other\n\nEncounter prose."),
    ADDED.replace("Élan.", "### Other\n\nEncounter prose."),
    ADDED.replace("Élan.", "<!-- comment only -->"),
    ADDED + CHOICE.replace("choice:path", "choice:other").replace("option:left", "option:right"),
    ADDED + "```\n", "Earlier prose.\n\n" + ADDED,
])
def test_reject_false_insertions(added):
    assert grade(added)["status"] == "fail"


def test_setup_preserves_source_and_rejects_outline_drift():
    from evals.buddy_benchmark.plan_card_targeting import adventure_setup

    prep = ("## Session frame\n\nKeep.\n\n## Major beats\n\n## Encounters\n\n"
            "### Immediate aftermath\n\nOriginal.\n\n## Prep concerns to resolve before play\n\n"
            "## A useful session question\n\nWhy?")
    marked = adventure_setup(prep)
    assert "".join(line for line in marked.splitlines(True) if not line.startswith("<!--")) == prep
    for wrong in (marked, prep + "\n## Encounters", prep.replace("### Immediate aftermath", "## After")):
        with pytest.raises(ValueError):
            adventure_setup(wrong)
