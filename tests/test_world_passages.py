from types import SimpleNamespace
from application_state.agent_conversation import evidence_selection as selection
from application_state.agent_conversation.world_passages import passages
from application_state.agent_conversation.build_related_pages import RECAP_ROLE


def test_wire_preserves_original_passage_and_authority_without_other_text():
    work = {"related_authored_pages": {"pages": [
        dict(title="Session 31", session=31, role=RECAP_ROLE, read_id="r",
             markdown="A ship departed.\nThe keeper rang a bell.\nRain fell on the bridge.")
    ]}}
    old = selection.page_wire(work)
    scoped = selection.page_wire(work, question="Who rang the bell?")
    page, = scoped["related_authored_pages"]["pages"]
    assert page["passages"] == {"p1.2": "The keeper rang a bell."}
    assert page["role"] == RECAP_ROLE and page["session"] == 31
    assert "ship" not in str(scoped) and "bridge" not in str(scoped)
    assert "ship" in str(old) and "bridge" in str(old)
    assert selection.indexed(scoped) and selection.indexed(old)


def test_never_fall_back_to_the_whole_recap():
    assert not passages("Why?", "Fire", {"a": "Only one sentence."}, recap=True)
    assert not passages("Why?", "Fire", {"a": "ä" * 4097}, recap=True)


def test_named_recap_and_coherent_support():
    choices = {"p1.1": "Mira was at the pier.", "p1.1.21": "That report was false.",
               "p1.3": "Mira feeds birds."}
    assert list(passages("Where is Mira?", "Port", choices, recap=False)) == ["p1.1", "p1.1.21"]
    assert not passages("Mira?", "Port", {"p1.1": "Mira left.", "p1.1.10": "Mira returned."}, recap=False)



def test_single_line_does_not_expand():
    choices = {"p1.1": "Mira left.", "p1.1.10": "That was a rumor.", "p1.1.29": "Unused."}
    assert not passages("Mira?", "Port", choices, recap=False)
    choices["p1.1.10"] = "She took the ferry."
    assert list(passages("Mira?", "Port", choices, recap=False)) == ["p1.1", "p1.1.10"]


def test_correction_survives_line_break_without_unrelated_text():
    rows = {"p1.1": "Mira went east.", "p1.2": "Correction: she went west."}
    assert not passages("Where did Mira go?", "Mira", rows, recap=True)
    more = {**rows, "p1.3": "Another party waited at the north gate."}
    assert passages("Where did Mira go?", "Mira", more, recap=True) == rows


def test_focused_recap_applies_coverage_after_exact_span_admission():
    work = {"saved_work": {"read_id": "r"}, "related_authored_pages": {"pages": [
        dict(title="Bell", role=RECAP_ROLE, read_id="r", markdown="The bell rang.")
    ]}}
    saved = SimpleNamespace(focused_recap=SimpleNamespace(offered_spans=lambda: {(0, 14): (0, 14)}))
    def offered(**kwargs):
        return selection.page_wire(work, saved, **kwargs)["related_authored_pages"]["pages"][0]["passages"]
    assert offered() == {"p1.1": "The bell rang."}
    assert offered(question="Did the bell ring?") == {}


def test_multiline_qualification_is_indivisible():
    for rows in (
        {"p1.1": "Mira went east.", "p1.1.16": "It was midday.",
         "p1.1.31": "It was raining.", "p1.2": "Correction: she went west."},
        {"p1.1": "Mira went east.", "p1.2": "Correction: that was a lie.",
         "p1.2.28": "She went west."},
    ):
        for recap in (True, False):
            assert not passages("Where did Mira go?", "Mira", rows, recap=recap)
            single = {f"p1.1.{i}": v for i, v in enumerate(rows.values())}
            assert not passages("Where did Mira go?", "Mira", single, recap=recap)
            page = {**rows, "p1.3": "An unrelated story about a distant castle."}
            assert passages("Where did Mira go?", "Mira", page, recap=recap) == rows
