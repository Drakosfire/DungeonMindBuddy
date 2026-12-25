"""Host discovery may nominate plain prose but cannot authorize an edit."""
from hashlib import sha256
from types import SimpleNamespace as NS
from uuid import uuid4

import pytest

from application_state.agent_conversation.revision_destination import NativePageBasis, RevisionLeads
from application_state.agent_conversation.revision_discovery import _passages
from application_state.content import pages


@pytest.fixture
def discover(monkeypatch):
    saved, searches, reads = {}, {}, []

    def add(body, *, document=None, revision=2, bounds=None, **changes):
        key = document or uuid4()
        digest = sha256(body.encode()).hexdigest()
        basis = NativePageBasis(str(key), revision, digest)
        saved[key] = NS(**(dict(object_revision=revision, work_revision_id=uuid4(), working_copy_revision=2,
            title="Courier", markdown=body, content_sha256=digest, recap_session=None, dirty=False) | changes))
        start, end = bounds or (0, len(body.encode()))
        section = NS(section_id="section", byte_start=start, byte_end=end)
        catalog = NS(source=NS(revision=NS(content_sha256=digest)), sections=[section], basis=basis)
        searches[uuid4()] = (catalog, {"section": {"courier"}})
        return key

    def read(conn, key, *, world_id, direct=False):
        assert not direct, "Historical discovery must keep its original scope"
        assert world_id == "river"
        reads.append(key)
        return saved.get(key)

    monkeypatch.setattr(pages, "saved_prose_snapshot", read)

    def resolve(origin=lambda world, catalog: catalog.basis):
        return _passages(None, "river", searches, origin)

    return NS(add=add, resolve=resolve, reads=reads, saved=saved)


def test_keep_competitors_and_deduplicate_repeated_hits(discover):
    paragraph = "The courier sailed away."
    body = "🌿\r\n\r\n" + paragraph + "\r\n\r\n" + paragraph + "\r\n"
    first = discover.add(body)
    discover.add(body, document=first)
    second = discover.add(paragraph)
    discover.add(paragraph, recap_session=7)
    result = discover.resolve()
    assert isinstance(result, RevisionLeads)
    assert [p.document_id for p in result.passages] == [first, first, second]
    assert len(set(result.passages)) == 3
    assert discover.reads.count(first) == 1
    for p in result.passages:
        assert discover.saved[p.document_id].markdown.encode()[p.start_byte:p.end_byte] == paragraph.encode()
    assert paragraph not in result.model_dump_json()


@pytest.mark.parametrize("body", ["# Courier", "> The courier", ":::note\nThe courier\n:::", "The **courier**",
                                  "A reader.\n\nThe couriers.", "~~~\nThe courier.\n~~~"])
def test_ineligible_hits_cannot_supply_prose(discover, body):
    discover.add(body)
    assert discover.resolve() == "discovery_required"


def test_section_must_cover_the_matching_paragraph(discover):
    discover.add("The courier.\n\nElsewhere.", bounds=(2, 11))
    assert discover.resolve() == "discovery_required"


def test_clipped_trailing_spaces_are_part_of_the_paragraph(discover):
    discover.add("Courier.  \n", bounds=(0, 8))
    assert discover.resolve() == "discovery_required"


def test_repeated_search_snapshots_count_distinct_pages(discover):
    for _ in range(7):
        key = discover.add("Courier.")
        discover.add("Courier.", document=key)
    assert len(discover.resolve().passages) == 7
    assert len(discover.reads) == 7


def test_do_not_drop_a_changed_competitor(discover):
    discover.add("The courier lives.")
    key = discover.add("The courier died.", dirty=True)
    assert discover.resolve() == "dirty"
    discover.saved[key].dirty = False
    discover.saved[key].object_revision += 1
    assert discover.resolve() == "stale"
    del discover.saved[key]
    assert discover.resolve() == "unavailable"


def test_revoked_or_unbound_origin_never_opens_a_page(discover):
    discover.add("The courier lives.")
    def withdrawn(*args):
        raise ValueError("withdrawn")
    assert discover.resolve(withdrawn) == "unavailable"
    assert discover.resolve(lambda *_: None) == "discovery_required"
    assert not discover.reads


def test_overflow_never_truncates_to_a_winner(discover):
    discover.add("Courier.\n\n" * 13)
    assert discover.resolve() == "discovery_limit"


@pytest.mark.parametrize(("labels", "expected"), [
    (("mention", "original"), 1), (("original", "mention"), 0),
    (("original", "original"), "competing"), (("unclear", "original"), "competing"),
    (("tie", "mention"), "competing"), (("mention", "mention"), "discovery_required"),
    (("unclear", "invalid"), "invalid"),
])
def test_comparison_requires_unique_original(discover, monkeypatch, labels, expected):
    from application_state.agent_conversation import jev_retrieval_contract, revision_selection as selection

    discover.add("The courier sailed away.")
    discover.add("The courier arrived.")
    leads = discover.resolve()
    monkeypatch.setattr(jev_retrieval_contract, "validated_choice_answers", lambda result, names: None)
    answers = {}
    for i, label in enumerate(labels, 1):
        probabilities = {choice: float(label == choice) for choice in selection.OPTIONS}
        if label == "tie":
            label = "original"
            probabilities.update(original=.5, mention=.5)
        answers[f"passage{i}"] = NS(selected=label, probabilities=probabilities)
    choice = f"passage{expected+1}" if isinstance(expected, int) else "unresolved"
    answers["intended_passage"] = NS(selected=choice, probabilities={
        key: float(key == choice) for key in ("unresolved", "passage1", "passage2")})
    if expected == "invalid":
        with pytest.raises(ValueError, match="Invalid actual semantic selection"):
            selection.decide(NS(answers=answers), leads)
    else:
        assert selection.decide(NS(answers=answers), leads) == (
            leads.passages[expected] if isinstance(expected, int) else expected)


@pytest.mark.parametrize(("change", "reason"), [
    (dict(working_copy_revision=3), "stale"), (dict(object_revision=3), "stale"),
    (dict(markdown="The courier never arrived."), "stale"), (dict(dirty=True), "dirty"),
    (dict(recap_session=1), "unavailable"),
])
def test_reopen_all_competitors_before_selection(discover, change, reason):
    from application_state.agent_conversation.revision_selection import current_passages
    discover.add("The courier sailed away.", title="A")
    second = discover.add("The courier arrived.", title="B")
    leads = discover.resolve()
    assert current_passages(None, "river", leads)["passage2"] == {"title": "B", "text": "The courier arrived."}
    vars(discover.saved[second]).update(change)
    assert current_passages(None, "river", leads) == reason


def test_page_search_respects_world_recap_and_late_competitor(application_state_dsn, tmp_path):
    from tests.page_fixtures import create_page_fixture, save_page
    from application_state.agent_conversation.revision_discovery import saved_page_leads
    from application_state.agent_conversation.revision_selection import current_passages

    def add(world, text):
        created = create_page_fixture(tmp_path, world_id=world, title=str(uuid4()), campaign_id=world,
            kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
            authority_state="draft", visibility_state="internal")
        save_page(tmp_path, created.document_id, text)
        return created.document_id

    world = "harbor-" + uuid4().hex
    passage = "The courier left on foot."
    doc = add(world, "A note. 🌿\n\n" + passage + "\n\nThe fire went out.")
    add(world, "> The courier arrived by sea.")
    add("other-" + uuid4().hex, passage)
    recap = pages.create_page(world_id=world, title="Retelling", campaign_id="wharf",
        metadata=pages.PageMetadata(document_class="lore", recap_campaign_id="wharf", recap_session=5))
    save_page(tmp_path, str(recap.page.work_object_id), passage)
    proposal = NS(basis_quote="Courier", author_quote="Sailed")
    with pages.page_read_snapshot() as conn:
        results = saved_page_leads(conn, world, proposal)
        lead, = results.passages
        assert str(lead.document_id) == doc
        assert current_passages(conn, world, results)["passage1"]["text"] == passage
        from application_state.agent_conversation.corpus_source_search import terms
        assert pages.search_saved_prose(conn, world, {"courier"}, tokenize=terms, limit=1) is None
        assert pages.search_saved_prose(conn, world, {"couriers"}, tokenize=terms, limit=1) == []
    add(world, "The courier left by rail.")
    with pages.page_read_snapshot() as conn:
        assert saved_page_leads(conn, world, proposal, retained=results) == "stale"
        assert len(saved_page_leads(conn, world, proposal).passages) == 2
    # A database-only case comparison would drop one of these originals.
    add(world, "Straße at dawn.")
    add(world, "STRASSE at dawn.")
    with pages.page_read_snapshot() as conn:
        shared = saved_page_leads(conn, world, NS(basis_quote="Straße", author_quote="Dusk"))
        assert len(shared.passages) == 2


@pytest.mark.parametrize("principal", [None, NS(role="player"), NS(role="gm", managed_world_id="elsewhere")])
def test_page_search_requires_gm_in_this_world(principal):
    from apps.live_control_server.services.native_statement_clause_reads import revision_readers
    assert not revision_readers(principal).may_search_pages("harbor")


@pytest.mark.parametrize("relation", ["preview", "explain", "cancel", "amend", "unclear", "new_topic"])
def test_page_discovery_never_runs_on_other_replies(relation):
    from application_state.agent_conversation.revision_destination import bind_destination
    event = NS(revision_response=NS(relation=relation, objective=NS(awaiting_source=None)))
    assert bind_destination(None, None, event, readers=None) is event


@pytest.mark.parametrize("count", [1, 4])
def test_oversize_stops_before_comparison_without_dropping_competitors(discover, count):
    from application_state.agent_conversation.revision_discovery import MAX_COMPARISON_PROSE_BYTES
    for _ in range(count):
        discover.add("Courier " + "x" * (MAX_COMPARISON_PROSE_BYTES // count))
    assert discover.resolve() == "discovery_limit"


@pytest.mark.parametrize("answer,second,expected", [
    ("Use A.", "B", True), ("Use a.", "B", True), ("Use A and B.", "B", False),
    ("Use A.", "A", False), ("Use B.", "B", "passage2"), ("Use AB.", "B", False),
    ("Do it.", "B", False), ("", "B", False),
])
def test_title_reply_scopes_comparison_before_dispatch(discover, answer, second, expected):
    from application_state.agent_conversation.revision_selection import current_passages, named_passages
    discover.add("The courier sailed away.", title="A")
    discover.add("The courier arrived.", title=second)
    leads = discover.resolve()
    passages = current_passages(None, "river", leads)
    scoped = named_passages(leads, passages, answer)
    assert list(scoped) == (["passage1" if expected is True else expected] if expected else [])
    assert not named_passages(leads, passages, answer, exact=True)
    assert list(named_passages(leads, passages, "  a ", exact=True)) == ([] if second == "A" else ["passage1"])


def test_named_page_keeps_all_its_passages_and_rejects_foreign_votes(discover):
    from application_state.agent_conversation.revision_selection import ballot_document, current_passages, decide, named_passages
    from generationengine.types import ChoiceDecisionAnswer
    from tests.test_jev_retrieval_contract import result
    discover.add("The courier sailed away.", title="A")
    discover.add("The courier arrived.\n\nThe courier was late.", title="B")
    leads = discover.resolve()
    passages = current_passages(None, "river", leads)
    scoped = named_passages(leads, passages, "Use B.")
    assert list(scoped) == ["passage2", "passage3"]
    opening = NS(revision_destination=leads, revision_response=NS(relation="page_title", objective=NS(detail_replies=(), awaiting_source="a"*64)))
    document = ballot_document(opening, NS(state=dict(passages=scoped)))
    assert document == leads.passages[1].document_id
    with pytest.raises(ValueError, match="every lead"):
        ballot_document(opening, NS(state=dict(passages={"passage2": scoped["passage2"]})))
    def vote(label):
        return ChoiceDecisionAnswer(selected=label, probabilities={
            key: float(key == label) for key in ("original", "mention", "unclear")})
    original = vote("original")
    def intent(label, names=("passage2", "passage3")):
        return ChoiceDecisionAnswer(selected=label, probabilities={
            key: float(key == label) for key in ("unresolved", *names)})
    votes = dict(passage2=original, passage3=original, intended_passage=intent("passage3"))
    assert decide(result(answers=votes), leads, named_document_id=document) == document
    mentions = dict(passage2=vote("mention"), passage3=vote("mention"), intended_passage=intent("unresolved"))
    assert decide(result(answers=mentions), leads, named_document_id=document) == "competing"
    votes["passage2"] = vote("mention")
    assert decide(result(answers=votes), leads, named_document_id=document) == leads.passages[2]
    for label in ("passage2", "unresolved"):
        assert decide(result(answers=votes | {"intended_passage": intent(label)}),
                      leads, named_document_id=document) == document
    with pytest.raises(ValueError, match="unexpected decision answers"):
        decide(result(answers=votes | {"passage1": original}), leads, named_document_id=document)

    # An incidental hit on another page cannot remove the same-page intent check.
    mixed = dict(passage1=vote("mention"), passage2=vote("mention"), passage3=original)
    for label in ("unresolved", "passage2", "passage3"):
        answers = mixed | {"intended_passage": intent(label, mixed)}
        assert decide(result(answers=answers), leads) == (
            leads.passages[2] if label == "passage3" else document)
    mixed["passage1"] = vote("unclear")
    assert decide(result(answers=mixed | {"intended_passage": intent("unresolved", mixed)}), leads) == "competing"


def test_competition_pin_tracks_actual_revisions_not_order_or_unrelated_saves(discover):
    discover.add("The courier sailed away.")
    discover.add("The courier arrived.")
    leads = discover.resolve()
    first, second = leads.passages
    pin = leads.candidate_digest()
    assert RevisionLeads(passages=(second, first), page_catalog_sha256="1"*64).candidate_digest() == pin
    changed = first.model_copy(update={"work_revision_id": uuid4()})
    assert RevisionLeads(passages=(changed, second)).candidate_digest() != pin
    assert RevisionLeads(passages=(first,)).candidate_digest() != pin


@pytest.mark.parametrize("answer,expected", [
    ("Harbor Chronicle Revised", 2), ("Use Harbor Chronicle Revised.", 2),
    ("Harbor Chronicle and Harbor Chronicle Revised", None),
    ("Harbor Chronicle Revised or Harbor Chronicle", None), ("Harbor Chronicle", 1),
])
def test_nested_titles_do_not_hide_distinct_mentions(answer, expected):
    from application_state.agent_conversation.revision_destination import named_original
    assert named_original(answer, {1: "Harbor Chronicle", 2: "Harbor Chronicle Revised"}) == expected


def test_pinned_discovery_reopens_retellings_and_rejects_changed_originals(discover, monkeypatch):
    from application_state.agent_conversation import revision_destination as destination, revision_discovery
    discover.add("The courier sailed away.")
    discover.add("The courier arrived.")
    leads = discover.resolve()
    objective = NS(target=None, search_title=None, awaiting_source=leads.candidate_digest(), citations=("recap1", "recap2"))
    reply = NS(revision_response=NS(relation="accept", original_account=None, objective=objective),
               model_copy=lambda update: update["revision_destination"])
    readers = NS(native_origin=None, graph_claim=None)
    def recaps(conn, turn, goal, rows, *, original_account, **kwargs):
        assert goal.citations == ("recap1", "recap2")
        return "discovery_required" if original_account else "competing"
    monkeypatch.setattr(destination, "resolve_cited_page", recaps)
    monkeypatch.setattr(revision_discovery, "prior_search_leads", lambda *args: discover.resolve())
    assert destination.bind_destination(None, None, reply, readers=readers) == leads
    discover.add("The courier walked home.")
    assert destination.bind_destination(None, None, reply, readers=readers) == "stale"

def test_redirect_only_compares_unique_current_original_in_authorized_world(application_state_dsn, tmp_path):
    from tests.page_fixtures import create_page_fixture, save_page
    from application_state.agent_conversation.revision_discovery import redirected_page_leads
    from application_state.agent_conversation.revision_destination import bind_destination
    from application_state.agent_conversation.revision_selection import current_passages
    from unittest.mock import Mock

    world = "river-" + uuid4().hex
    proposal = NS(basis_quote="A courier sailed on the river.", author_quote="At dawn")
    title = "River chronicle"
    answer = "Apply that correction to River chronicle instead."
    def add(scope, title):
        page = create_page_fixture(tmp_path, world_id=scope, title=title, campaign_id=scope,
            kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
            authority_state="draft", visibility_state="internal")
        save_page(tmp_path, page.document_id, "Private preface.\n\nA courier sailed on the river.")
        return page.document_id
    add("other-" + uuid4().hex, title)
    add(world, "First account")
    with pages.page_read_snapshot() as conn:
        assert redirected_page_leads(conn, world, proposal, answer) == "unavailable"
    original = add(world, title)
    with pages.page_read_snapshot() as conn:
        leads = redirected_page_leads(conn, world, proposal, answer)
        ref, = leads.passages
        assert str(ref.document_id) == original
        assert current_passages(conn, world, leads)["passage1"]["text"] == "A courier sailed on the river."
        assert redirected_page_leads(conn, world, proposal, "First account or River chronicle") == "unavailable"
        for absent in ("Use River chronicle Revised instead.", "Apply it to “River chronicle Revised” instead.",
                       "Use Missing instead, not River chronicle.", "Do not edit River chronicle.",
                       "Use Missing or River chronicle instead."):
            assert redirected_page_leads(conn, world, proposal, absent) == "unavailable", absent
        assert redirected_page_leads(conn, world, proposal, 'Use “River chronicle” instead.') == leads
    add(world, title)
    with pages.page_read_snapshot() as conn:
        assert redirected_page_leads(conn, world, proposal, answer) == "unavailable"

    event = Mock(revision_response=NS(relation="redirect", objective=Mock()))
    bind_destination(None, NS(world_id=world, conversation_id=uuid4(), sequence=4), event,
                     readers=NS(may_search_pages=lambda scope: False))
    event.model_copy.assert_called_once_with(update={"revision_destination": "unavailable"})


@pytest.mark.parametrize("instruction", [
    "Switch to The Key in the River instead.",
    "Apply to The Key in the River instead.",
    "Move to The Key in the River instead.",
    "Save in The Key in the River instead.",
    "Write in The Key in the River instead.",
    "Update it in The Key in the River instead.",
    "Edit that passage in The Key in the River instead.",
    "Revise The Key in the River instead.",
    "Apply that correction to The Key in the River instead.",
])
def test_redirect_title_preserves_internal_prepositions(instruction):
    from application_state.agent_conversation.revision_discovery import redirect_title
    from application_state.agent_conversation.revision_destination import exact_title
    assert exact_title(redirect_title(instruction), {1: "The Key in the River", 2: "the River"}) == 1


def test_paraphrase_only_nominates_whole_prose_inside_the_citation(discover):
    from application_state.agent_conversation.revision_discovery import cited_passage_leads
    outside = "The courier sails away.\n\n"
    inside = "The courier lands at dusk.\n\n> Courier legend\n\nThe courier rests."
    body = outside + inside + "\n\nThe courier returns."
    key = discover.add(body)
    start, end = len(outside.encode()), len((outside + inside).encode())
    def leads(*spans, claim="A courier stopped there."):
        return cited_passage_leads(key, discover.saved[key], spans, claim)
    result = leads((start, end))
    assert isinstance(result, RevisionLeads)
    assert [body.encode()[p.start_byte:p.end_byte].decode() for p in result.passages] == [
        "The courier lands at dusk.", "The courier rests."]
    assert leads((start + 2, end)) == "unsupported"
    assert leads((start, end - 2)) == "unsupported"
    assert leads((start, start + 8)) == "unsupported"
    assert leads((start, end), (0, start)) == "unsupported"
    assert leads((start, end), claim="Nobody arrived by noon.") == "unsupported"


def test_cited_paraphrase_refuses_overflow_instead_of_truncating(discover):
    from application_state.agent_conversation.revision_discovery import cited_passage_leads
    from application_state.agent_conversation.revision_destination import MAX_REVISION_LEADS
    body = "\n\n".join(f"Courier {i} arrived." for i in range(MAX_REVISION_LEADS + 1))
    key = discover.add(body)
    assert cited_passage_leads(key, discover.saved[key], [(0, len(body))], "The courier visited yesterday.") == "discovery_limit"


@pytest.mark.parametrize("body,clip", [
    ("  Courier left.\n\nCourier returned.", (1, 0)),
    ("Courier left.\r\n\r\nCourier returned.  ", (0, 1)),
])
def test_cited_read_cannot_hide_competitor_by_clipping_spaces(discover, body, clip):
    from application_state.agent_conversation.revision_discovery import cited_passage_leads
    key = discover.add(body + "\r\n\r\n")
    def compare(start, end):
        return cited_passage_leads(key, discover.saved[key], [(start, end)], "The courier returned later.")
    assert len(compare(0, len(body)).passages) == 2
    assert compare(clip[0], len(body) - clip[1]) == "unsupported"


def test_skipping_leading_blank_lines_keeps_both_cited_paragraphs(discover):
    from application_state.agent_conversation.revision_discovery import cited_passage_leads
    body = "\n\nThe courier arrived.\n\nThe courier left."
    key = discover.add(body)
    leads = cited_passage_leads(key, discover.saved[key], [(2, len(body))], "The courier arrived yesterday.")
    assert [body[p.start_byte:p.end_byte] for p in leads.passages] == ["The courier arrived.", "The courier left."]


@pytest.mark.parametrize("mode", ["split", "gap", "formatted", "clipped", "repeated", "punctuated", "other", "encoded_limit"])
def test_graph_claim_can_nominate_only_a_complete_split_sentence(discover, mode):
    from application_state.agent_conversation.revision_destination import _current_paragraph

    left, right = "At dawn they crossed a frozen river", "and found a ruined mill."
    quote = "They crossed a frozen river and found a ruined mill."
    if mode == "encoded_limit":
        left = "🌿" * 1600 + left
    if mode == "formatted":
        left = "**At dawn** they crossed a frozen river"
    if mode == "punctuated":
        left += "."
        quote = quote.replace("river", "river.")
    gap = "\n\n# Meanwhile\n\n" if mode == "gap" else "\n\n\n"
    body = "# Écho\n\n" + left + gap + right + "\n\nA separate fact."
    if mode == "repeated":
        body += "\n\n" + quote
    key = discover.add(body, visibility_state="internal")
    raw = body.encode()
    a, b = raw.index(left.encode()), raw.index(right.encode())
    end = b + len(right.encode())
    witnesses = [(0, 7), (b, end + 1), (a + int(mode == "clipped"), a + len(left.encode()) + 1)]
    origin = NativePageBasis(str(key), 2, discover.saved[key].content_sha256)
    result = _current_paragraph(None, "river", [(origin, witnesses)], original_account=False,
        claim=quote, split_quote="Another account." if mode == "other" else quote)
    if mode == "encoded_limit":
        assert result == "discovery_limit"
        return
    if mode != "split":
        assert result == "unsupported"
        return
    assert isinstance(result, RevisionLeads)
    target, = result.passages
    assert (target.start_byte, target.continuation_byte, target.end_byte) == (a, b, end)
    assert target.paragraph_sha256 == sha256(raw[a:end]).hexdigest()


def test_paragraph_retry_stays_on_the_captured_revision():
    from application_state.agent_conversation.revision_destination import _retry_destination, CitedParagraph
    source = NativePageBasis(str(uuid4()), 2, "a"*64)
    ref = CitedParagraph(document_id=source.document_id, object_revision=2, work_revision_id=uuid4(),
        working_copy_revision=3, content_sha256=source.content_sha256, start_byte=1, end_byte=10,
        paragraph_sha256="b"*64)
    assert _retry_destination(ref, source) == ref
    assert _retry_destination("discovery_required", source) == "unavailable"
    for change in (dict(document_id=uuid4()), dict(object_revision=3), dict(content_sha256="c"*64)):
        other = ref.model_copy(update=change)
        assert _retry_destination(RevisionLeads(passages=(ref, other)), source) == "stale"


@pytest.mark.parametrize("mode", ["exact", "crlf", "partial", "duplicate", "clipped", "neighbor", "punctuation", "third"])
def test_one_section_requires_a_unique_whole_split_quote(discover, mode):
    from application_state.agent_conversation.revision_destination import _current_paragraph
    left = "The founders of Larkhaven repaired a bronze ferry" + ("." if mode == "punctuation" else "")
    right = "and sailed across the Sea of Glass to reach Moonpier."
    gap = "\r\n\r\n" if mode == "crlf" else "\n\n"
    sentence = left + gap + right
    if mode == "third":
        sentence = sentence.replace("Sea of", "Sea" + gap + "of")
    quote = " ".join(sentence.split())
    if mode == "partial":
        quote = quote[4:]
    body = "Écho bell.\n\n" + sentence + "\n\nA blue moth." + ("\n\n" + sentence if mode == "duplicate" else "")
    key = discover.add(body, visibility_state="internal")
    origin = NativePageBasis(str(key), 2, discover.saved[key].content_sha256)
    raw = body.encode()
    start = raw.index(left.encode())
    witness = (start + 1 if mode == "clipped" else 0, len(raw) - (2 if mode == "neighbor" else 0))
    result = _current_paragraph(None, "river", [(origin, [witness])], original_account=False,
                                claim="The original says " + quote, split_quote=quote)
    if mode in {"exact", "crlf"}:
        target, = result.passages
        assert target.continuation_byte == raw.index(right.encode())
        assert raw[target.start_byte:target.end_byte] == sentence.encode()
    else:
        assert not isinstance(result, RevisionLeads) or all(p.continuation_byte is None for p in result.passages)


@pytest.mark.parametrize("multiple", [False, True])
def test_body_citation_combines_only_a_single_full_read(discover, monkeypatch, multiple):
    from application_state.agent_conversation import revision_destination as destination
    from application_state.agent_conversation.offer_lineage import AccountCitation

    left, right = "The silver ferry sailed at midnight", "and reached the port at dawn."
    text = left + " " + right
    body = left + "\n\n" + right
    key = discover.add(body, visibility_state="internal")
    origin = NativePageBasis(str(key), 2, discover.saved[key].content_sha256)
    spans = [(0, len(left)), (len(left)+2, len(body))] if multiple else [(0, len(body))]
    monkeypatch.setattr(destination, "_native_body_claim", lambda *args: (origin, spans))
    turn = NS(world_id="river", conversation_id=uuid4(), sequence=3)
    ref = AccountCitation(uuid4(), 1, 0, "artifact", "revision")
    citation = NS(segment_index=0, source_artifact_id=ref.artifact, native_source_revision_id=ref.revision,
                  prior_reference=None)
    prior = NS(world_id="river", conversation_id=turn.conversation_id, status="completed", sequence=1,
               attempt=1, turn_id=ref.turn_id, assistant_text=text, graph_context_execution=None,
               completion=NS(answer_segments=[NS(kind="source_passage_claim", text=text)],
                             native_body_citations=[citation]))
    offer = NS(require_scope=lambda *args: None, citations=[ref], awaiting_source=None,
               offer_sequence=2, proposal=NS(basis_quote=text))
    result = destination.resolve_cited_page(None, turn, offer, {ref.turn_id: prior})
    if multiple:
        assert result == "unsupported"
    else:
        target, = result.passages
        assert target.continuation_byte == len(left) + 2


def test_one_uncertain_hit_still_requires_identifying_detail(discover):
    from application_state.agent_conversation import revision_selection as selection
    from generationengine.types import ChoiceDecisionAnswer
    from tests.test_jev_retrieval_contract import result

    discover.add("The courier sailed away.", title="A")
    leads = discover.resolve()
    goal = NS(awaiting_passage=False, correction="The courier walked.", proposal=NS(text="Revise the trip?"))
    opening = NS(revision_destination=leads, revision_response=NS(relation="passage", objective=goal))
    request = selection.request_for(opening, selection.current_passages(None, "river", leads), reply="Do it.")
    assert "earlier_account" not in request.state
    assert request.questions[0].options == ("unresolved", "passage1")
    votes = dict(passage1=ChoiceDecisionAnswer(selected="original", probabilities=dict(original=1, mention=0, unclear=0)),
                 intended_passage=ChoiceDecisionAnswer(selected="unresolved", probabilities=dict(unresolved=1, passage1=0)))
    assert selection.decide(result(answers=votes), leads, passage_answer=True) == "competing"


def test_refresh_requires_one_clean_same_scope_page(discover):
    from application_state.agent_conversation.build_related_pages import PageReference
    from application_state.agent_conversation.revision_destination import _current_paragraph

    text = "The courier carries a ledger."
    key = discover.add(text, object_revision=3, visibility_state="internal")
    saved = discover.saved[key]
    ref = PageReference(world_id="river", document_id=key, registry_revision=2,
                        content_sha256=saved.content_sha256, title=saved.title, visibility="internal")

    def resolve(basis=ref, count=1, answer=None):
        return _current_paragraph(None, "river", [(basis, [(0, len(text))])] * count,
                                  original_account=False, answer=answer)

    assert resolve().object_revision == 3
    assert resolve(count=2) == "stale"
    assert resolve(answer=saved.title) == "stale"
    for mismatch in (dict(title="Other"), dict(visibility="player_safe"), dict(world_id="other"),
                     dict(content_sha256="f"*64), dict(registry_revision=4)):
        assert resolve(ref.model_copy(update=mismatch)) == "stale"
    saved.recap_session = 1
    assert resolve() == "stale"


def test_refresh_across_sibling_changes(discover):
    from application_state.agent_conversation.build_related_pages import PageReference
    from application_state.agent_conversation.revision_destination import _current_paragraph

    line = "The courier carries a ledger."
    old = "# City\n\nMarket.\n\n## Port\n\nBoat.\n\n## Road\n\n" + line + "\n\n## Inn\n\nWine."
    start = old.index(line)
    key = uuid4()
    ref = PageReference(world_id="river", document_id=key, registry_revision=2,
                        content_sha256=sha256(old.encode()).hexdigest(), title="Courier", visibility="internal")

    def resolve(body, prior=old, **changes):
        discover.add(body, document=key, object_revision=3, visibility_state="internal", **changes)
        return _current_paragraph(None, "river", [(ref, [(start, start + len(line))])],
                                  original_account=False, previous_markdown=prior)

    new = old.replace("Boat.", "⛵ Ships.").replace("Wine.", "Ale.")
    assert resolve(new).start_byte == new.encode().index(line.encode())
    assert resolve(new, dirty=True) == "dirty"
    assert resolve(new, prior=new) == "stale"
    assert resolve(new, recap_session=1) == "stale"
    for changed in (new.replace("ledger", "letter"), new.replace("Road", "Forest"),
                    new.replace("Market.", "Palace."), new.replace("## Road", "### Road"),
                    new.replace("Ale.", line), new.replace(line, "> " + line),
                    new.replace(line, line + "\n\nBy night only."),
                    new.replace(line, "::: note\n" + line + "\n:::")):
        assert resolve(changed) == "stale"


@pytest.mark.parametrize("broad", [True, False])
def test_refresh_rechecks_unique_sentence(discover, broad):
    from application_state.agent_conversation.build_related_pages import PageReference
    from application_state.agent_conversation.revision_destination import _current_paragraph

    claim = "The courier carries a ledger."
    old = "# Road\n\nAt dawn. " + claim + "\n\n# Inn\n\nWine."
    a = old.index(claim)
    witness = (0, len(old)) if broad else (a, a + len(claim))
    for sibling in ("Ale.", "At dusk. " + claim, "At dusk. " + claim.replace(" ", "  ")):
        body = old.replace("Wine.", sibling)
        key = discover.add(body, object_revision=3, visibility_state="internal")
        ref = PageReference(world_id="river", document_id=key, registry_revision=2,
                            content_sha256=sha256(old.encode()).hexdigest(), title="Courier", visibility="internal")
        result = _current_paragraph(None, "river", [(ref, [witness])],
                                    original_account=False, previous_markdown=old, claim=claim)
        if sibling != "Ale.":
            assert result == "stale"
        else:
            assert result.start_byte == old.index("At dawn.")


def test_open_saved_paragraph_relocates_only_the_original_section(discover, monkeypatch):
    from application_state.agent_conversation.revision_commit import locate_saved_paragraph
    from application_state.agent_conversation.revision_destination import paragraph_identity
    from application_state.content import repository
    from application_state.errors import ApplicationStateConflictError

    line = "The courier arrived at dawn."
    original = "# City\n\n## Port\n\nBoat.\n\n## Road\n\n" + line
    key = discover.add(original)
    saved = discover.saved[key]
    start = original.encode().index(line.encode())
    target = paragraph_identity(key, saved, start, start + len(line), sha256(line.encode()).hexdigest())
    previous = NS(world_id="river", work_object_id=key, **vars(saved))
    reads = []

    def read(conn, revision):
        reads.append(revision)
        return previous

    monkeypatch.setattr(repository, "get_work_revision", read)
    assert locate_saved_paragraph(None, "river", target, saved) == target
    assert not reads

    def locate(body, **changes):
        discover.add(body, document=key, revision=3, **changes)
        return locate_saved_paragraph(None, "river", target, discover.saved[key])

    current = original.replace("Boat.", "⛵ Two ships.\n\nA storm.")
    moved = locate(current)
    assert reads == [saved.work_revision_id]
    offset = current.encode().index(line.encode())
    assert moved == paragraph_identity(key, discover.saved[key], offset, offset + len(line), target.paragraph_sha256)
    for body in (current + "\n\n## More\n\n" + line, current.replace("Road", "Island"),
                 current.replace("dawn", "dusk"), current.replace(line, "> " + line)):
        with pytest.raises(ApplicationStateConflictError):
            locate(body)
    for change in (dict(dirty=True), dict(recap_session=1), dict(object_revision=1)):
        with pytest.raises(ApplicationStateConflictError):
            locate(current, **change)
    for field, value in (("world_id", "elsewhere"), ("work_object_id", uuid4()),
                         ("content_sha256", "0" * 64), ("markdown", original + " edited")):
        with monkeypatch.context() as patch, pytest.raises(ApplicationStateConflictError):
            patch.setattr(previous, field, value)
            locate(current)


def test_repeated_heading_cannot_transfer_a_revision():
    from application_state.content.markdown_source_blocks import unchanged_section_span

    line = "The courier carries a ledger."
    old = f"## Road\n\n{line}\n\n## Road\n\nLetter."
    new = old.replace(line, "Box.").replace("Letter.", line)
    for before, after in ((old, new), (old.replace("## Road", "## Inn", 1), new),
                          (old, new.replace("## Road", "## Inn", 1))):
        start = before.index(line)
        assert unchanged_section_span(before, after, start, start + len(line)) is None
