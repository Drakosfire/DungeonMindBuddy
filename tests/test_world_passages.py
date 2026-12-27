from types import SimpleNamespace
from application_state.agent_conversation import evidence_selection as selection
from application_state.agent_conversation.world_passages import relevant_pages, passages
from application_state.agent_conversation.build_related_pages import RECAP_ROLE


def test_saved_pages_do_not_exhaust_catalog_on_generic_session_hits():
    pages = {i: SimpleNamespace(title=f"Session {i}", document_id=i, registry_revision=1,
                                recap=SimpleNamespace(session=i)) for i in range(1, 60)}
    matches = {(i, 1): ["session"] for i in pages}
    query = "What happened in the market last session?"
    assert relevant_pages(query, pages, matches) == set()
    matches[4, 1] = ["market", "session"]
    assert relevant_pages(query, pages, matches) == {4}
    assert relevant_pages("Tell me about Session 31", pages, {}) == {31}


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
    page = SimpleNamespace(title="Canals", document_id=4, registry_revision=1,
                           recap=SimpleNamespace(session=31))
    assert relevant_pages("Session 31", {"a": page}, {}) == {"a"}
    choices = {"p1.1": "Mira was at the pier.", "p1.1.21": "That report was false.",
               "p1.3": "Mira feeds birds."}
    assert list(passages("Where is Mira?", "Port", choices, recap=False)) == ["p1.1", "p1.1.21"]
    assert not passages("Mira?", "Port", {"p1.1": "Mira left.", "p1.1.10": "Mira returned."}, recap=False)



def test_single_line_does_not_expand_and_numbers_do_not_redirect():
    choices = {"p1.1": "Mira left.", "p1.1.10": "That was a rumor.", "p1.1.29": "Unused."}
    assert list(passages("Mira?", "Port", choices, recap=False)) == ["p1.1", "p1.1.10"]
    pages = {i: SimpleNamespace(title="Canals", document_id=i, registry_revision=1,
                                recap=SimpleNamespace(session=i)) for i in (3, 8)}
    assert relevant_pages("Which 3 guards saw Mira?", pages, {(8, 1): ["mira"]}) == {8}


def test_distinctive_subject_outranks_more_common_matches():
    pages = {i: SimpleNamespace(title=f"Report {i}", document_id=i, registry_revision=1,
                                recap=None) for i in range(6)}
    matches = {(i, 1): ["about", "what", "the", "before"] for i in pages}
    matches[5, 1] = ["the", "lighthouse"]
    assert relevant_pages("What about the lighthouse before dawn?", pages, matches) == {5}


def test_independent_details_on_separate_lines_keep_source_order():
    choices = {"p1.1": "The stairs behind the gate.",
               "p1.2": "The previous ruler left.",
               "p1.3": "The bronze valve releases steam."}
    result = passages("Check the bronze steam valve and the gate stairs.",
                      "Report", choices, recap=False)
    assert list(result) == ["p1.1", "p1.3"]


def test_other_number_and_ordinary_title_do_not_suppress_attendance_evidence():
    pages = {i: SimpleNamespace(title=f"Session {i}", document_id=i, registry_revision=1,
                                recap=SimpleNamespace(session=i)) for i in (1, 2)}
    pages[3] = SimpleNamespace(title="Mira", document_id=3, registry_revision=1, recap=None)
    matches = {(1, 1): ["mira", "guards", "siege"]}
    assert relevant_pages("Did Mira attend the siege?", pages, matches) == {1}
    assert relevant_pages("Which 2 guards saw Mira last session?", pages, matches) == {1}


def test_no_unmatched_or_oversized_single_sentence():
    assert not passages("Where is Mira?", "Port", {"p1.1": "A ferry departed."}, recap=False)
    assert not passages("Where is Mira?", "Port", {"p1.1": "Mira " + "á" * 3000}, recap=False)


def test_follow_up_uses_gm_context_without_promoting_assistant_claims():
    conversation = [{"role": "user", "content": "Session 32. What was planned for the bath house?"},
                    {"role": "assistant", "content": "Session 14 involved a flooded quarry."}]
    pages = {i: SimpleNamespace(title=f"Session {i}", document_id=i, registry_revision=1,
                                recap=SimpleNamespace(session=i)) for i in (14, 32)}
    question = "Which ones did I actually run?"
    assert relevant_pages(question, pages, {}, dialogue=conversation) == {32}
    assert relevant_pages("Session 14 please", pages, {}, dialogue=conversation) == {14}
    choices = {"p1.1": "The bath house collapsed.", "p1.3": "An orb, which glowed.",
               "p1.4": "A flooded quarry."}
    assert list(passages(question, "Journal", choices, recap=True, dialogue=conversation)) == ["p1.1"]
    assert not passages(question, "Journal", {"p1.1": "A flooded quarry.", "p1.2": "Rain."},
                        recap=True, dialogue=conversation)


def test_only_presented_original_passages_can_be_bound():
    import pytest
    work = {"related_authored_pages": {"pages": [
        dict(title="Report", read_id="r", markdown="A ship arrived.\nMira left.\nRain fell.")
    ]}}
    row = dict(kind="related_page_claim", text="Mira departed.", passage_id="p1.2")
    wire = selection.page_wire(work, question="Where is Mira?")
    assert selection.bind_page(row, work, offered=wire)[0]["supporting_quotes"] == ["Mira left."]
    other = row | {"passage_id": "p1.1"}
    assert selection.bind_page(other, work, offered=selection.page_wire(work))[1].text == "A ship arrived."
    with pytest.raises(ValueError, match="Unpresented"):
        selection.bind_page(other, work, offered=wire)
    wire["related_authored_pages"]["pages"][0]["passages"]["p1.2"] = "Mira stayed."
    with pytest.raises(ValueError, match="Unpresented"):
        selection.bind_page(row, work, offered=wire)


def test_current_subject_beats_an_old_subject_and_a_heading():
    conversation = [{"role": "user", "content": "The hidden red bridge?"}]
    for distractor in ("The hidden red bridge collapsed.", "# Mira"):
        choices = {"p1.1": distractor, "p1.2": "Mira sailed to Longport."}
        assert list(passages("Where did Mira go?", "Port", choices, recap=True,
                             dialogue=conversation)) == ["p1.2"]
