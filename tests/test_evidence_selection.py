import pytest

from application_state.agent_conversation.evidence_selection import EvidenceSelection


def test_overlapping_recap_evidence_round_trips_in_selected_order():
    sources = [("page2", "  Common.\r\n\r\nFirst only.\nCommon."),
               ("page4", "Common.\n\tSecond only — 旅.  ")]
    catalog = EvidenceSelection(sources)
    assert catalog.by_source() == {
        "page2": {"p1.1": "Common.", "p1.3": "First only.", "p1.4": "Common."},
        "page4": {"p2.1": "Common.", "p2.2": "Second only — 旅."},
    }
    chosen = ["p2.2", "p1.4", "p1.3"]
    result = catalog.resolve(chosen)
    assert list(result) == ["page4", "page2"]
    assert result == EvidenceSelection(sources).resolve(chosen)
    assert result["page2"][0].start == sources[0][1].rindex("Common.")
    for key, passages in result.items():
        for p in passages:
            assert p.source == key and dict(sources)[key][p.start:p.end] == p.text


@pytest.mark.parametrize("keys", [None, [], "p1.1", [1], [{}], ["p1.1", "p1.1"],
                                  ["p1.1", "p2.1"], ["p1.2"], ["Common."]])
def test_invalid_selection_never_returns_partial_evidence(keys):
    with pytest.raises(ValueError):
        EvidenceSelection([("page2", "Common.\n\n")]).resolve(keys)


def test_duplicate_source_cannot_replace_prior_evidence():
    with pytest.raises(ValueError):
        EvidenceSelection([("page2", "First"), ("page2", "Second")])


def test_page_claim_has_one_owner_and_cannot_supply_a_quote_or_page():
    from application_state.agent_conversation.evidence_selection import page_wire, bind_page
    work = {"related_authored_pages": {"pages": [
        dict(read_id="page2", markdown="Shared. Only here."),
        dict(read_id="page4", markdown="Shared. Other account."),
    ]}}
    packet = page_wire(work)
    second = packet["related_authored_pages"]["pages"][1]
    assert "markdown" not in second
    key, = [key for key, value in second["passages"].items() if value == "Other account."]
    row = dict(kind="related_page_claim", text="A second account.", passage_id=key)
    bound, selected = bind_page(row, work)
    assert bound["supporting_quotes"] == ["Other account."]
    assert selected.source == bound["read_id"] == "page4"
    for bad in ({"read_id": "page2"}, {"supporting_quotes": ["Shared."]}, {"passage_id": "foreign"}):
        with pytest.raises(ValueError):
            bind_page(row | bad, work)


def test_repeated_passage_follows_chosen_utf8_occurrence():
    from application_state.agent_conversation.model_markdown import retained_quote_locator
    text = "雪. Repeat. Repeat."
    visible, locate = retained_quote_locator(text)
    catalog = EvidenceSelection([("source", visible)])
    last = list(catalog.passages.values())[-1]
    assert locate("Repeat.") is None
    assert locate("Repeat.", passage=last) == (text.rindex("Repeat."), len(text))
    with pytest.raises(ValueError):
        locate("雪.", passage=last)


def test_session_selection_uses_only_the_offered_record():
    from application_state.agent_conversation.evidence_selection import bind_session
    work = {"completed_sessions": {"records": [{"passages": [
        {"selection_id": "record0.1", "text": "The gate closed."}]}]}}
    row = dict(kind="session_record_claim", text="Closed", selection_id="record0.1")
    assert bind_session(row, work)["supporting_quote"] == "The gate closed."
    for bad in ({"selection_id": "record0.0"}, {"supporting_quote": "Open"}):
        with pytest.raises(ValueError):
            bind_session(row | bad, work)


@pytest.mark.parametrize("saved_citations", [False, True])
def test_plain_evidence_keeps_source_offsets_without_parsing(monkeypatch, saved_citations):
    from application_state.agent_conversation import model_markdown

    def unexpected_parse(*args, **kwargs):
        pytest.fail("Plain retained text should not require a Markdown parser")

    monkeypatch.setattr(model_markdown, "_retained_parser", unexpected_parse)
    text = "雪 **Map**\r\n\r\n  The gate opened.  "
    visible, locate = model_markdown.retained_quote_locator(text, saved_citations=saved_citations)
    assert visible == text
    start = text.index("gate")
    assert locate("gate") == (start, start + 4)


@pytest.mark.parametrize(("source", "visible"), [
    ("![map](dmb-media:private)", "[Image: map]"),
    ("<https://buddy.dungeonmind.net/build?documentId=00000000-0000-0000-0000-000000000001>",
     "Saved page navigation"),
    ("Original PDF SHA-256: `" + "a" * 64 + "`.", ""),
])
def test_retained_evidence_still_projects_each_control_syntax(source, visible):
    from application_state.agent_conversation.model_markdown import retained_quote_locator

    assert retained_quote_locator(source, saved_citations=True)[0] == visible
