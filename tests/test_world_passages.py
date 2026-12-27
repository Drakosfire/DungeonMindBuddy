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
