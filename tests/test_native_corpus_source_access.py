"""Actual Core source-only reads; no APP/retained World/provider operations."""
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

import pytest
from dungeonmind.application.vnext import (
    initialize_empty_knowledge_space,
    publish_native_text_source_evidence,
)
from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
from dungeonmind.infrastructure.memory.vnext_sources import InMemoryNativeSourceEvidenceRepository
from graph_memory.vnext.domain_runtime import (
    GM_LABEL,
    dungeonbuddy_world_domain_contract,
    dungeonbuddy_dnd5e_custom_predicate_profile,
)
from apps.live_control_server.integrations.dungeonmind import native_corpus_source as source_owner
from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
    capture_native_sources, prepare_native_source_context,
)

NOW = datetime(2026, 10, 29, tzinfo=UTC)
GM = SimpleNamespace(role="gm")
BODY = "# Source\n\nÉphanna heard the guard.\n\nThe party later reunited.\n"


@pytest.fixture
def lane():
    repo = InMemoryNativeSourceEvidenceRepository()
    domain = dungeonbuddy_world_domain_contract()
    profile = dungeonbuddy_dnd5e_custom_predicate_profile()
    initialize_empty_knowledge_space(repository=repo, space_id="world:test",
        initialization_id="test:init", created_at=NOW, domain_contract=domain,
        semantic_profile=profile)
    bound = SimpleNamespace(managed_world_id="managed", native_world_id="world:test",
        binding_version=1, provisioning_id="provisioned:not-graph-active")
    return SimpleNamespace(repo=repo, domain=domain, profile=profile, bound=bound)


def admit(lane, name="first", *, body=BODY, multiple=False, origin=None, recap=False, spans=None):
    raw = body.encode()
    first = len(body.splitlines(keepends=True)[0].encode())
    default_spans = [dict(client_ref="opening", evidence_role="support", start_byte=0,
        end_byte=first, expected_slice_sha256=sha256(raw[:first]).hexdigest())]
    if multiple:
        default_spans.append(dict(client_ref="later", evidence_role="context", start_byte=first,
            end_byte=len(raw), expected_slice_sha256=sha256(raw[first:]).hexdigest()))
    return publish_native_text_source_evidence(repository=lane.repo,
        domain_contract=lane.domain, semantic_profile=lane.profile,
        request=NativeTextSourceAdmissionV1(space_id="world:test", admission_id=name,
            expected_parent_revision_id=lane.repo.get_head("world:test").head_revision_id,
            created_at=NOW, body_text=body, expected_body_sha256=sha256(raw).hexdigest(),
            source_classification=("dungeonbuddy.source:session_recap" if recap
                                   else "dungeonbuddy.source:worldbuilding"), authority="primary",
            visibility={"kind": "labels_any", "labels": [GM_LABEL]},
            origin=origin or {"namespace": "test.source", "object_id": name, "revision_id": "1"},
            spans=default_spans if spans is None else spans))


def archived_capture(lane, **options):
    from tests.archived_native_sources import archived_sources
    prepared = options.pop('prepared', None) or prepare_native_source_context(
        managed_world_id="managed", principal=GM, repository=lane.repo, resolve_identity=lambda _: lane.bound,
        **options)
    return archived_sources(prepared)


def capture(lane, **options):
    return capture_native_sources(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound, **options)


def install_watchtower(lane, monkeypatch, body):
    from tests.test_native_direct_source_selection import install_recap_passage_reader
    data = body.encode()
    start = data.index(b'The watchtower')
    admit(lane, body=body, spans=[dict(client_ref="watch", evidence_role="support", start_byte=start,
          end_byte=len(data), expected_slice_sha256=sha256(data[start:]).hexdigest())])
    install_recap_passage_reader(monkeypatch, type(lane.repo.open_native_source_view('world:test')), [])


def test_unavailable_event_metadata_preserves_native_capture(lane, monkeypatch):
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from dungeonmind.infrastructure.postgres import selective_query

    body = BODY + "\n## Afterward\n\nThe watchtower fell."
    install_watchtower(lane, monkeypatch, body)
    admit(lane, name="ordinary", body=BODY + "\n## Later\n\nThe party returned.")
    monkeypatch.delenv("DMB_EVENT_PASSAGE_OFFERS_ENABLED", raising=False)
    calls = []

    def unavailable(repository, *, passage_request, **_):
        assert repository is lane.repo
        calls.append(passage_request)
        raise PersistenceUnavailableError("No Event proof")

    monkeypatch.setattr(selective_query, "read_selective_event_passages", unavailable)
    baseline = capture(lane, user_text=None)
    assert not calls
    monkeypatch.setenv("DMB_EVENT_PASSAGE_OFFERS_ENABLED", "1")
    assert capture(lane, user_text=None) == baseline
    request, = calls
    assert len(request.sources) == 2
    pin, = (pin for pin in request.sources if pin.content_sha256 == sha256(body.encode()).hexdigest())
    assert request.source_priority == ()

    ranked = capture(lane, user_text="What happened to the watchtower?")
    assert ranked.members == baseline.members
    assert not ranked.bodies and not baseline.bodies
    assert [e.text for _, e in ranked.published_recaps] == ["The watchtower fell."]
    assert ranked.event_passages is None
    assert calls[-1].sources == request.sources
    assert calls[-1].source_priority == (pin,)
    assert len(calls) == 2


def test_event_scope_cap_does_not_truncate_ordinary_capture(lane, monkeypatch):
    from dungeonmind.application.vnext import event_passage_reads
    from dungeonmind.infrastructure.postgres import selective_query

    preferred = BODY + "\n## Afterward\n\nThe watchtower fell."
    install_watchtower(lane, monkeypatch, preferred)
    admit(lane, name="ordinary", body=BODY + "\n## Later\n\nThe party returned.")
    monkeypatch.setenv("DMB_EVENT_PASSAGE_OFFERS_ENABLED", "1")
    monkeypatch.setattr(event_passage_reads, "MAX_EVENT_PASSAGE_SOURCES", 1)

    calls = []

    def complete(_repository, *, passage_request, **_):
        calls.append(passage_request)
        return event_passage_reads.EventPassageResult(
            passage_request.graph_revision_id, 0, True, (),
        )

    monkeypatch.setattr(selective_query, "read_selective_event_passages", complete)
    captured = capture(lane, user_text="What happened to the watchtower?")
    request, = calls
    pin, = request.sources
    assert request.source_priority == (pin,)
    assert pin.content_sha256 == sha256(preferred.encode()).hexdigest()
    assert not captured.bodies
    assert [e.text for _, e in captured.published_recaps] == ["The watchtower fell."]
    assert captured.event_passages is not None and not captured.event_passages.complete


@pytest.mark.parametrize("event_offers", [False, True])
@pytest.mark.parametrize("registered", [False, True])
def test_ordinary_search_leaves_unprepared_recaps_unexplored(lane, monkeypatch, event_offers, registered):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner

    origin = {"namespace": "dungeonbuddy.app-recap-source.v1", "object_id": "recap", "revision_id": "1"}
    recap = admit(lane, recap=True, origin=origin if registered else None)
    ordinary = admit(lane, "ordinary", body="# Notes\n\nThe party returned.")
    opened = owner.open_admitted_native_text_batch
    whole_reads = []
    event_sources = []

    def read_body(access, evidence_ids):
        whole_reads.extend(evidence_ids)
        return opened(access, evidence_ids)

    monkeypatch.setattr(owner, "open_admitted_native_text_batch", read_body)
    monkeypatch.setattr(owner, "_capture_event_passages", lambda _prepared, sources, _rank:
        event_sources.extend(artifact.source_artifact_id for artifact, _ in sources))
    monkeypatch.setenv("DMB_EVENT_PASSAGE_OFFERS_ENABLED", "1" if event_offers else "0")
    result = capture(lane, user_text="What did the party report?")
    assert not whole_reads
    assert result.published_recaps == () and result.published_recaps_incomplete
    assert not result.bodies
    expected = {ordinary.source_artifact_id, recap.source_artifact_id}
    assert set(event_sources) == (expected if event_offers else set())


def test_current_acquisition_freezes_one_exact_source_name_snapshot(lane, monkeypatch):
    from apps.live_control_server.services import native_source_display as display
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import open_native_corpus_member
    receipt = admit(lane)
    calls = []
    def names(_items, world):
        calls.append(world)
        return {(receipt.source_artifact_id, receipt.source_revision_id,
                 sha256(BODY.encode()).hexdigest()): ('Session 9 recap', 9, 'longmont-c1')}
    monkeypatch.setattr(display, 'captured_source_presentation', names)
    prepared = prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    member, text = open_native_corpus_member(prepared, receipt.bindings[0].evidence_ref_id)
    monkeypatch.setattr(display, 'captured_source_presentation', lambda *_: pytest.fail('mutable naming reread'))
    again, _ = open_native_corpus_member(prepared, receipt.bindings[0].evidence_ref_id)
    assert member.presentation_name == again.presentation_name == 'Session 9 recap'
    assert member.session_scope == again.session_scope == 9
    assert member.registered_campaign_id == again.registered_campaign_id == 'longmont-c1'
    assert calls == [prepared.authority] and text == BODY


def test_capture_validates_each_member_once_and_rejects_changed_bytes_before_naming(lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner
    from apps.live_control_server.services import native_source_display as display
    from application_state.agent_conversation.native_corpus import NativeCorpusMemberV1

    receipt = admit(lane)
    prepared = owner.prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    open_batch = owner.open_admitted_native_text_batch

    def read_changed(access, evidence_ids):
        opened, = open_batch(access, evidence_ids)
        return (opened.model_copy(update={"body_text": BODY + "\nChanged"}),)

    with monkeypatch.context() as corrupt:
        corrupt.setattr(owner, "open_admitted_native_text_batch", read_changed)
        corrupt.setattr(display, "captured_source_presentation",
            lambda *_: pytest.fail("Captured names before verifying the source bytes"))
        with pytest.raises(ValueError, match="body differs from its source revision"):
            archived_capture(lane, prepared=prepared)

    # Core also decodes a detached snapshot before Buddy captures its member.
    decode = NativeCorpusMemberV1.artifact.fget
    decoded = []

    def count_artifact_validation(member):
        decoded.append(member.artifact_json)
        return decode(member)

    monkeypatch.setattr(NativeCorpusMemberV1, "artifact", property(count_artifact_validation))
    member, = archived_capture(lane, prepared=prepared).members
    assert decoded == [member.artifact_json]
    assert member.evidence_ref_id == receipt.bindings[0].evidence_ref_id


def test_historical_catalog_bytes_remain_omitted_and_name_tampering_breaks_commitment(lane):
    import json
    from application_state.agent_conversation import native_corpus as corpus
    from application_state.agent_conversation.native_statement_input import canonical
    admit(lane)
    result = archived_capture(lane)
    source = result.members[0]
    assert source.presentation_name == 'Source name unavailable'
    historical = source.model_dump(mode='json')
    historical.pop('presentation_name')
    old = corpus.NativeCorpusMemberV1.model_validate(historical)
    assert canonical(old) == canonical(historical)
    catalog = corpus.build_native_body_catalog(result.authority, old, BODY)
    raw = canonical(catalog)
    assert 'presentation_name' not in raw
    assert canonical(corpus.NativeCorpusCatalogV1.model_validate_json(raw)) == raw
    payload = json.loads(raw)
    payload['source']['presentation_name'] = 'Session 9 recap'
    with pytest.raises(ValueError, match='digest differs'):
        corpus.NativeCorpusCatalogV1.model_validate(payload)
    for bad in ['', ' ', ' padded ']:
        with pytest.raises(ValueError):
            corpus.NativeCorpusMemberV1.model_validate(historical | {'presentation_name': bad})


def test_provisioned_source_only_admission_discovers_full_body_without_assertions(lane):
    receipt = admit(lane)
    before = lane.repo.get_head("world:test")
    result = archived_capture(lane)
    assert lane.repo.get_head("world:test") == before
    assert result.authority.provisioning_id == lane.bound.provisioning_id
    assert result.authority.revision_id == receipt.published_revision_id
    assert result.unavailable_source_count == 0
    (member,) = result.members
    assert member.campaign_scope == member.session_scope == "unestablished"
    assert result.bodies[(member.artifact.source_artifact_id, member.revision.source_revision_id)] == BODY
    # Body inspection beyond the original evidence interval is deliberate. It
    # must not create a new evidence span or claim that an assertion was read.
    assert member.access_end_byte < len(BODY.encode())
    snapshot = lane.repo.get_revision("world:test", receipt.published_revision_id)
    payload = snapshot.graph_payload
    assert not payload.get("assertions")
    assert lane.repo.get_native_source_admission_receipt("world:test", "first") == receipt


def test_old_revision_excludes_later_source_despite_current_source_epoch(lane):
    first = admit(lane)
    second = admit(lane, "second", body="# Later\n\nA different source.\n")
    old = archived_capture(lane, revision_id=first.published_revision_id)
    current = archived_capture(lane, revision_id=second.published_revision_id)
    assert len(old.members) == 1
    assert len(current.members) == 2
    assert old.authority.acquisition_epoch == current.authority.acquisition_epoch
    assert old.members[0].proof_epoch < old.authority.acquisition_epoch
    assert {m.artifact.source_artifact_id for m in old.members} == {first.source_artifact_id}


def test_multiple_evidence_intervals_deduplicate_source_pair(lane):
    admit(lane, multiple=True)
    result = archived_capture(lane)
    assert len(result.members) == len(result.bodies) == 1
    assert result.unavailable_source_count == 0


@pytest.mark.parametrize("principal", [None, SimpleNamespace(role="player")])
def test_player_refuses_before_identity_or_repository_io(principal):
    def forbidden(*_):
        pytest.fail("Source ownership must not be read for unauthorized audience")
    with pytest.raises(ValueError, match="GM authority"):
        capture_native_sources(managed_world_id="managed", principal=principal,
            repository=object(), resolve_identity=forbidden)


def test_wrong_managed_identity_refuses_before_native_io(lane):
    with pytest.raises(ValueError, match="ownership differs"):
        capture_native_sources(managed_world_id="different", principal=GM,
            repository=object(), resolve_identity=lambda _: lane.bound)


def test_missing_head_is_unavailable_not_complete_empty_inventory(lane):
    lane.bound.native_world_id = "world:missing"
    with pytest.raises(ValueError, match="no head"):
        archived_capture(lane)


def test_wrong_revision_refuses_instead_of_using_current_head(lane):
    admit(lane)
    with pytest.raises(ValueError, match="missing"):
        archived_capture(lane, revision_id="rev:not-this-world")


def test_binding_change_during_capture_refuses(lane):
    admit(lane)
    count = 0
    def changing(_):
        nonlocal count
        count += 1
        return lane.bound if count == 1 else SimpleNamespace(**(vars(lane.bound) | {"binding_version": 2}))
    with pytest.raises(ValueError, match="ownership changed"):
        capture_native_sources(managed_world_id="managed", principal=GM,
            repository=lane.repo, resolve_identity=changing)


def test_binding_change_after_discovery_batch_refuses_capture(lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner

    admit(lane)
    changed = SimpleNamespace(**(vars(lane.bound) | {"binding_version": 2}))
    current = lane.bound
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: current)
    from tests.test_native_direct_source_selection import install_recap_passage_reader
    install_recap_passage_reader(monkeypatch, type(prepared.access.source_view), [])
    search = owner.search_admitted_native_spans

    def change_after_search(*args, **kwargs):
        nonlocal current
        result = search(*args, **kwargs)
        current = changed
        return result

    monkeypatch.setattr(owner, "search_admitted_native_spans", change_after_search)
    with pytest.raises(ValueError, match="ownership changed during capture"):
        capture(lane, prepared=prepared, user_text="Source")


def test_corrupt_source_body_refuses_at_core_boundary(lane):
    receipt = admit(lane)
    key = ("world:test", receipt.source_revision_id)
    # Corrupt the actual in-memory persistence adapter, not an invented tool DTO.
    record = lane.repo._by_revision[key]
    corrupt = replace(record, body=b"corrupt")
    lane.repo._by_revision[key] = corrupt
    lane.repo._native_records[("world:test", receipt.source_artifact_id)] = corrupt
    for binding in receipt.bindings:
        span_key = ("world:test", binding.span_id)
        _, proof = lane.repo._by_span[span_key]
        lane.repo._by_span[span_key] = (corrupt, proof)
    from dungeonmind.application.vnext.errors import NativeTextSourceAccessIntegrityError
    with pytest.raises(NativeTextSourceAccessIntegrityError, match="integrity"):
        archived_capture(lane)


def test_preparation_does_not_open_body_before_search_authorization(lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner
    admit(lane)
    original = owner.open_admitted_native_text
    def forbidden(*_):
        pytest.fail("Body acquisition preceded the selected source search")
    monkeypatch.setattr(owner, "open_admitted_native_text", forbidden)
    prepared = owner.prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    monkeypatch.setattr(owner, "open_admitted_native_text", original)
    result = archived_capture(lane, prepared=prepared)
    assert result.authority == prepared.authority
    assert len(result.members) == 1


def test_captured_provenance_cannot_be_mutated_through_core_models(lane):
    admit(lane)
    member = archived_capture(lane).members[0]
    before = member.model_dump_json()
    exposed = member.artifact
    exposed.source_classification = "dungeonbuddy.source:session_recap"
    exposed.foreign_refs.append("injected:reference")
    exposed.visibility.labels.append("injected:audience")
    member.revision.content_sha256 = "0" * 64
    assert member.model_dump_json() == before
    assert member.artifact.source_classification == "dungeonbuddy.source:worldbuilding"
    assert "injected:reference" not in member.artifact.foreign_refs
    member.verify_body(BODY)


@pytest.mark.parametrize("body", [
    "# One\r\n\r\nÉphanna waited.\r\n\r\n## Two\r\nThe party reunited.\r\n",
    "Introduction\n\nHeading\n=======\n\n```md\n# Not a heading\n```\n\n## End\nLast line",
    "A source without headings.\nIts second line.\n",
])
def test_native_catalog_exact_utf8_crlf_and_existing_markdown_selectors(lane, body):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, build_native_full_document, native_body_handle,
        select_native_body_excerpt, select_native_full_document,
    )
    admit(lane, body=body)
    captured = archived_capture(lane)
    catalog = build_native_body_catalog(captured.authority, captured.members[0], body)
    direct, _ = build_native_full_document(captured.authority, captured.members[0], body)
    if len(catalog.sections) > 1:
        assert direct == catalog
        offers = {native_body_handle(c.catalog_sha256, section.section_id)
                  for c in (catalog, direct) for section in c.sections}
        assert len(offers) == len(catalog.sections)
    else:
        assert len(direct.sections) > 1
    excerpts = ([select_native_full_document(catalog, body)] if len(catalog.sections) == 1 else
        [select_native_body_excerpt(catalog, body, row.section_id) for row in catalog.sections])
    assert "".join(row.text for row in excerpts) == body
    for excerpt in excerpts:
        section = excerpt.section
        assert body.encode()[section.byte_start:section.byte_end].decode() == excerpt.text
        assert "".join(body.splitlines(keepends=True)[section.line_start-1:section.line_end]) == excerpt.text
    assert "app_source_revision_id" not in catalog.model_dump()
    assert "assertion_id" not in catalog.model_dump()


def archived_recap_capture(lane, body):
    from application_state.agent_conversation.native_corpus import NativeCorpusCapture
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import open_native_corpus_member

    receipt = admit(lane, body=body, recap=True)
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    member, text = open_native_corpus_member(prepared, receipt.bindings[0].evidence_ref_id)
    return NativeCorpusCapture(prepared.authority, (member,),
        {(receipt.source_artifact_id, receipt.source_revision_id): text}, 0)


def test_archived_recap_catalog_omits_metadata_and_splits_played_and_planned_bytes(lane):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, select_native_body_excerpt,
    )
    from application_state.agent_conversation.native_reads import score_native_body_search

    body = (
        "---\r\nsource_class: 'observed_session_recap' # recap\r\n"
        "campaign:\r\n  aliases:\r\n    - Élderwyld\r\nnotes: >\r\n  A secret clue.\r\n---\r\n\r\n"
        "# Arrival\r\nThe party arrives.\r\n\r\n"
        "# Looking Ahead: Plan the next scene\r\nThey may meet the rival.\r\n\r\n"
        "**Recap:** Éphanna negotiated the agreement.\r\n\r\nThe party recorded its terms.\r\n"
    )
    captured = archived_recap_capture(lane, body)
    catalogs, matches = score_native_body_search(captured, captured.authority, "Élderwyld secret agreement rival")
    catalog, = catalogs
    metadata, _, plan, played = catalog.sections
    assert metadata.label == "Source metadata"
    assert {word for row in matches for word in row.matched_terms} == {"agreement", "rival"}
    for section, expected in ((plan, ((13, 15),)), (played, ())):
        excerpt = select_native_body_excerpt(catalog, body, section.section_id)
        assert excerpt.selector_policy == "markdown_sections_v4"
        assert excerpt.planning_ranges.lines == expected
        assert excerpt.text.encode() == body.encode()[section.byte_start:section.byte_end]
    with pytest.raises(ValueError, match="metadata"):
        select_native_body_excerpt(catalog, body, metadata.section_id)

    legacy = build_native_body_catalog(captured.authority, captured.members[0], body)
    rebuilt, _ = score_native_body_search(captured, captured.authority, "agreement", retained_catalogs=(legacy,))
    assert rebuilt == (legacy,)


@pytest.mark.parametrize("separator", ["\n", "\r\n"])
def test_soft_wrapped_source_keeps_whole_revision_lead(lane, separator):
    from application_state.agent_conversation.corpus_source_search import terms
    from application_state.agent_conversation.native_reads import score_native_body_search
    from application_state.content.markdown_source_blocks import matching_prose_spans

    paragraph = f"A courier left at dawn.{separator}She found the agreement."
    body = paragraph + separator * 2
    admit(lane, body=body)
    captured = archived_capture(lane)
    catalogs, matches = score_native_body_search(captured, captured.authority, "agreement")
    catalog, = catalogs
    section, = catalog.sections
    match, = matches
    assert section.section_id == match.section_id
    spans = [(section.byte_start, section.byte_end, match.matched_terms)]
    assert list(matching_prose_spans(body, spans, terms)) == [(0, len(paragraph.encode()))]


@pytest.mark.parametrize(("separator", "recap"), [
    ("\r\n", True), ("\r\n\r\n", True), ("\r\n\r\n", False), ("\n \n", False)])
def test_search_reconstructs_a_heading_free_citation(lane, separator, recap):
    from application_state.agent_conversation.native_corpus import (
        NativeBodyReadObservedV1, NativeBodySearchObservedV1, NativeBodySupport,
        body_citation, resolve_retained_body_citation, select_native_body_excerpt,
    )
    from application_state.agent_conversation.native_reads import score_native_body_search

    body = f"The party left at sunrise.{separator}Éphanna found the agreement.\r\n"
    if recap:
        captured = archived_recap_capture(lane, body)
    else:
        admit(lane, body=body)
        captured = archived_capture(lane)
    catalogs, matches = score_native_body_search(captured, captured.authority, "agreement")
    catalog, = catalogs
    match, = matches
    assert catalog.selector_policy == ("markdown_sections_v4" if recap else "markdown_sections_v5")
    if not recap:
        from application_state.agent_conversation.native_corpus import build_native_body_catalog, build_native_full_document
        direct, _ = build_native_full_document(captured.authority, captured.members[0], body)
        assert direct == catalog
        prior = build_native_body_catalog(captured.authority, captured.members[0], body)
        retained, _ = score_native_body_search(captured, captured.authority, "agreement", retained_catalogs=(prior,))
        assert retained == (prior,)
    assert len(catalog.sections) == 2
    excerpt = select_native_body_excerpt(catalog, body, match.section_id)
    assert excerpt.text == "Éphanna found the agreement.\r\n"
    search = NativeBodySearchObservedV1(event_id=uuid4(), sequence=0, authorization_event_id=uuid4(),
        catalogs=catalogs, matches=matches, unavailable_source_count=0)
    read = NativeBodyReadObservedV1(event_id=uuid4(), sequence=1, authorization_event_id=uuid4(),
        excerpt=excerpt, failure_code=None)
    citation = body_citation(NativeBodySupport("p0", read, catalog), index=0, text="She found it.",
        producer=uuid4(), envelope_sha256="a" * 64)
    saved = type(citation).model_validate_json(citation.model_dump_json())
    assert resolve_retained_body_citation(SimpleNamespace(events=(search, read)), saved) == (
        catalog, excerpt.section, excerpt.text)


@pytest.mark.parametrize('published', [False, True], ids=['legacy-section', 'published-passage'])
def test_shared_recap_event_projection_reports_cross_boundary_span_as_unexplored(lane, published):
    from dungeonmind.application.vnext.event_passage_reads import EventPassage, EventPassageResult
    from application_state.agent_conversation.native_reads import _event_passage_projection, score_native_body_search

    body = "First fact.\n\nÉphanna found the agreement.\nThird line of proof.\n"
    captured = archived_recap_capture(lane, body)
    catalogs, matches = score_native_body_search(captured, captured.authority, "agreement")
    catalog, = catalogs
    raw = body.encode()
    boundary = catalog.sections[1].byte_start
    end = boundary + len("Éphanna".encode())
    key, = captured.bodies
    within = EventPassage(event_id="event", label="Agreement", placement_assertion_id="placement",
        timeline_entity_id="timeline", evidence_ref_id="evidence", source_artifact_id=key[0],
        source_revision_id=key[1], content_sha256=catalog.source.revision.content_sha256,
        span_id="span", start_byte=boundary, end_byte=end,
        slice_sha256=sha256(raw[boundary:end]).hexdigest())
    crossing = replace(within, start_byte=0, slice_sha256=sha256(raw[:end]).hexdigest())
    result = EventPassageResult(captured.authority.revision_id, captured.authority.acquisition_epoch,
        True, (within, crossing))
    if published:
        from dungeonmind.application.vnext.native_source_access import NativeTextPassage
        from dungeonmind.contracts.vnext.native_source import NativeTextSpanPin
        from application_state.agent_conversation.native_corpus import build_published_recap_passage

        section_end = catalog.sections[1].byte_end
        selected = raw[boundary:section_end]
        member = catalog.source.model_copy(update=dict(access_start_byte=boundary, access_end_byte=section_end,
            access_slice_sha256=sha256(selected).hexdigest()))
        pin = NativeTextSpanPin(evidence_ref_id=member.evidence_ref_id, span_id=member.access_span_id,
            source_artifact_id=key[0], source_revision_id=key[1], content_sha256=member.revision.content_sha256,
            start_byte=boundary, end_byte=section_end, slice_sha256=member.access_slice_sha256)
        passage = NativeTextPassage(pin, selected.decode(), member.proof_epoch, len(raw))
        catalog, excerpt = build_published_recap_passage(captured.authority, member, passage, planning='unknown')
        captured = replace(captured, members=(), bodies={}, published_recaps=((catalog, excerpt),))
        catalogs, matches = score_native_body_search(captured, captured.authority, "agreement")

    projection = _event_passage_projection(replace(captured, event_passages=result), catalogs)
    assert projection is not None and not projection.complete
    nominated, = projection.passages
    match, = matches
    assert nominated.section_id == match.section_id == catalog.sections[-1].section_id
    assert nominated.slice_sha256 == within.slice_sha256


def test_named_recap_search_interleaves_sources_before_candidate_cap(monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core

    revision = SimpleNamespace(content_sha256='digest')
    left = SimpleNamespace(source_revision=revision, evidence_ref_ids={f'a{i:02d}' for i in range(64)})
    right = SimpleNamespace(source_revision=revision, evidence_ref_ids={f'b{i:02d}' for i in range(65)})
    evidence = SimpleNamespace(domain_metadata=())
    scoped_access = SimpleNamespace(parsed=SimpleNamespace(get_evidence=lambda _: evidence))
    pin = SimpleNamespace(evidence_ref_id='b64', source_artifact_id='b', source_revision_id='revision',
                          start_byte=1, end_byte=21)
    sample = SimpleNamespace(text='A published passage.', pin=pin)

    def search(access, refs, tokens):
        assert refs == (*tuple(f'{side}{i:02d}' for i in range(64) for side in 'ab'), 'b64')
        return (SimpleNamespace(pin=pin, matched_terms=('dragon',)),), True

    def open_batch(access, refs, *, reserve_transfer):
        assert refs == ('b64',)
        return SimpleNamespace(passages=(sample,), complete=True)

    monkeypatch.setattr(core, '_published_term_matches', search)
    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_batch)
    monkeypatch.setattr(core, '_registered_recap_passage', lambda prepared, source, passage: passage)
    passages, incomplete = core._capture_named_recap_passages(SimpleNamespace(source_presentation={}), scoped_access,
        {('a', 'revision'): left, ('b', 'revision'): right}, 'dragon')
    assert passages == (sample,)
    assert incomplete


@pytest.mark.parametrize(
    'total, name_matches, chronological, promoted',
    [(34, 2, None, True), (34, 4, None, False), (34, 2, 'explicit', False),
     (34, 2, 'inferred', False), (32, 2, 'inferred', False), (32, 2, None, False)],
    ids=['rare-name-before-cutoff', 'common-name', 'explicit-chronology-first',
         'inferred-chronology-breaks-ties', 'uncapped-chronology-order', 'complete-shortlist'],
)
def test_published_recap_search_prioritizes_rare_names_at_the_read_limit(
    monkeypatch, total, name_matches, chronological, promoted,
):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    from apps.live_control_server.services import native_source_candidate_scope

    access = object()
    transfer_budget = object()
    pair = ('artifact', 'revision')
    source = SimpleNamespace(source_revision=SimpleNamespace(content_sha256='source-digest'))
    refs = tuple(f'passage-{index}' for index in range(total))
    names = set(refs[-name_matches:])
    matches = tuple(SimpleNamespace(
        pin=SimpleNamespace(evidence_ref_id=ref, source_artifact_id=pair[0], source_revision_id=pair[1]),
        matched_terms=('mara',) if ref in names else ('old', 'ruins'),
    ) for ref in refs)
    operations = []

    def search(scoped_access, candidates, tokens, **_):
        operations.append('nominate')
        assert scoped_access is access and candidates == refs
        assert {'mara', 'ruins'} <= set(tokens)
        return SimpleNamespace(matches=matches, complete=True)

    def open_passages(_prepared, scoped_access, by_ref, order, *, reserve_transfer):
        operations.append('open')
        assert scoped_access is access and reserve_transfer is transfer_budget
        assert all(by_ref[ref] is source for ref in order)
        return order, True

    if chronological:
        monkeypatch.setattr(native_source_candidate_scope, 'chronological_passage_handles',
                            lambda *_: ({refs[1], refs[-1]}, chronological == 'explicit'))
    monkeypatch.setattr(core, 'search_admitted_native_spans', search)
    monkeypatch.setattr(core, '_open_recap_passages', open_passages)
    passages, incomplete = core._search_published_recaps(
        SimpleNamespace(source_presentation={}), access, {pair: (source, refs, True)},
        'What did Mara see in the old ruins?', reserve_transfer=transfer_budget,
    )

    ordered = refs[-name_matches:] + refs[:-name_matches] if promoted else refs
    if chronological == 'explicit' or (chronological == 'inferred' and total == 32):
        ordered = (refs[1], refs[-1], refs[0], *refs[2:-1])
    elif chronological == 'inferred':
        ordered = (refs[1], refs[0], *refs[2:])
    assert passages == ordered[:32]
    assert incomplete is (total > 32)
    assert operations == ['nominate', 'open']


@pytest.mark.parametrize('mode, expected', [
    ('dominated-leading', ('long',)),
    ('independent-leading', ('short',)),
    ('dominated-trailing', ('short',)),
    ('priority-leading', ('short',)),
    ('both-fit', ('long', 'short')),
])
def test_published_recap_search_keeps_stronger_match_over_dominated_leading_range(
    monkeypatch, mode, expected,
):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    from apps.live_control_server.services import native_source_candidate_scope

    artifact = SimpleNamespace(source_artifact_id='recap',
        source_classification='dungeonbuddy.source:session_recap')
    revision = SimpleNamespace(source_revision_id='revision', content_sha256='digest')
    source = SimpleNamespace(source_artifact=artifact, source_revision=revision)
    short_start = 4000 if mode == 'dominated-trailing' else 300
    pins = {name: SimpleNamespace(evidence_ref_id=name, source_artifact_id='recap',
            source_revision_id='revision', content_sha256='digest', start_byte=lo, end_byte=hi)
        for name, lo, hi in [('long', 600, 3960), ('short', short_start, short_start + 40)]}
    short_terms = ('tower', 'key') if mode == 'independent-leading' else ('tower',)
    matches = tuple(SimpleNamespace(pin=pins[name], matched_terms=terms)
        for name, terms in [('long', ('tower', 'river', 'ruins')), ('short', short_terms)])
    size = 5000 if mode == 'both-fit' else 4481
    budget = core.NativeRecapTransferBudget(lambda: None)
    budget._extents = {('recap', 'revision'): ('digest', size, 241)}
    monkeypatch.setattr(core, 'search_admitted_native_spans',
        lambda *_args, **_kwargs: SimpleNamespace(matches=matches, complete=True))
    if mode == 'priority-leading':
        monkeypatch.setattr(native_source_candidate_scope, 'chronological_passage_handles',
            lambda *_: ({'short'}, True))

    def open_passages(_prepared, _access, _by_ref, order, *, reserve_transfer):
        opened = tuple(name for name in order if reserve_transfer(artifact, revision, pins[name], size))
        return opened, len(opened) == len(order)

    monkeypatch.setattr(core, '_open_recap_passages', open_passages)
    opened, incomplete = core._search_published_recaps(
        SimpleNamespace(source_presentation={}), object(),
        {('recap', 'revision'): (source, ('long', 'short'), True)},
        'What happened near the tower?', reserve_transfer=budget,
    )
    assert opened == expected
    assert incomplete == (len(expected) != len(pins))


@pytest.mark.parametrize('extent, digest, start', [
    (None, 'digest', 241),
    (('other-digest', 4481, 241), 'digest', 241),
    (('digest', 4481, 241), 'digest', 240),
])
def test_recap_budget_rejects_missing_or_conflicting_extent_and_frontmatter(extent, digest, start):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core

    budget = core.NativeRecapTransferBudget(lambda: None)
    budget._extents = {('recap', 'revision'): extent}
    pin = SimpleNamespace(source_artifact_id='recap', source_revision_id='revision',
        content_sha256=digest, start_byte=start, end_byte=300)
    assert not budget.allows_pin(pin)


def test_selected_body_excerpt_outside_original_evidence_interval_is_distinct(lane):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, select_native_body_excerpt,
    )
    body = "# Opening\n\nOriginal interval is only this heading.\n\n# Later\n\nThe party reunited.\n"
    admit(lane, body=body)
    captured = archived_capture(lane)
    member = captured.members[0]
    catalog = build_native_body_catalog(captured.authority, member, body)
    section = catalog.sections[-1]
    assert section.byte_start > member.access_end_byte
    excerpt = select_native_body_excerpt(catalog, body, section.section_id)
    assert "The party reunited" in excerpt.text
    assert excerpt.schema_version == "dmb_native_body_excerpt_v1"
    assert member.access_end_byte == catalog.source.access_end_byte


def test_forged_catalog_boundaries_cannot_select_different_body_text(lane):
    from application_state.agent_conversation.native_corpus import (
        NativeCorpusCatalogV1, build_native_body_catalog, select_native_body_excerpt,
    )
    from application_state.agent_conversation.native_statement_input import canonical
    body = "# One\n\nFirst.\n\n# Two\n\nSecond.\n"
    admit(lane, body=body)
    captured = archived_capture(lane)
    catalog = build_native_body_catalog(captured.authority, captured.members[0], body)
    changed = catalog.model_dump(mode="json", exclude={"catalog_sha256"})
    # Preserve continuity and recompute an apparently valid catalog digest while
    # moving a character across the actual Markdown boundary.
    changed["sections"][0]["char_end"] += 1
    changed["sections"][0]["byte_end"] += 1
    changed["sections"][1]["char_start"] += 1
    changed["sections"][1]["byte_start"] += 1
    forged = NativeCorpusCatalogV1.model_validate(changed | {
        "catalog_sha256": sha256(canonical(changed).encode()).hexdigest()})
    with pytest.raises(ValueError, match="catalog differs"):
        select_native_body_excerpt(forged, body, forged.sections[0].section_id)


def test_changed_body_and_unknown_section_refuse(lane):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, select_native_body_excerpt,
    )
    admit(lane)
    captured = archived_capture(lane)
    catalog = build_native_body_catalog(captured.authority, captured.members[0], BODY)
    with pytest.raises(ValueError, match="source revision"):
        select_native_body_excerpt(catalog, BODY + "changed", catalog.sections[0].section_id)
    with pytest.raises(ValueError, match="not in its catalog"):
        select_native_body_excerpt(catalog, BODY, "f" * 64)


def test_degenerate_whole_body_section_requires_explicit_full_document(lane):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, select_native_body_excerpt, select_native_full_document,
    )
    body = "x" * 63 + "\n"
    assert len(body.encode()) == 64
    admit(lane, body=body)
    captured = archived_capture(lane)
    catalog = build_native_body_catalog(captured.authority, captured.members[0], body)
    with pytest.raises(ValueError, match="explicit full-document decision"):
        select_native_body_excerpt(catalog, body, catalog.sections[0].section_id)
    full = select_native_full_document(catalog, body)
    assert full.text == body and full.selector_policy == "native_full_document_v1"


def test_selected_native_read_rechecks_core_at_original_revision_after_epoch_advance(lane):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import read_native_corpus_member
    admit(lane)
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    original = archived_capture(lane, prepared=prepared)
    admit(lane, "unrelated", body="""# Different

A later unrelated document.
""")
    current = archived_capture(lane)
    assert current.authority.acquisition_epoch > original.authority.acquisition_epoch
    head = lane.repo.get_head("world:test")
    assert read_native_corpus_member(authority=original.authority, member=original.members[0], principal=GM,
        prepared=prepared) == BODY
    assert lane.repo.get_head("world:test") == head


def test_selected_native_read_refuses_changed_world_binding_and_player_before_body_io(lane):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import read_native_corpus_member
    admit(lane)
    original = archived_capture(lane)
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    prepared = replace(prepared, resolve_identity=lambda _: SimpleNamespace(
        **(vars(lane.bound) | {"binding_version": 2})))
    kwargs = dict(authority=original.authority, member=original.members[0], prepared=prepared)
    with pytest.raises(ValueError, match="authority changed"):
        read_native_corpus_member(principal=GM, **kwargs)
    with pytest.raises(ValueError, match="GM authority"):
        read_native_corpus_member(principal=SimpleNamespace(role="player"), **kwargs)


def test_selected_read_batch_reuses_prepared_graph_and_refreshes_each_source_view(lane, monkeypatch):
    from contextlib import contextmanager

    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner
    admit(lane)
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    original = archived_capture(lane, prepared=prepared)
    open_view = lane.repo.open_native_source_view
    epochs = []
    closed = []
    source_scope = owner.refresh_native_text_source_access_scope

    @contextmanager
    def tracked_scope(**kwargs):
        with source_scope(**kwargs) as fresh:
            yield fresh
        closed.append(fresh.source_view.epoch)

    def fresh_view(space):
        view = open_view(space)
        epochs.append(view.epoch)
        return view

    def forbidden(*args, **kwargs):
        pytest.fail("Selected source read reconstructed immutable Graph membership")

    monkeypatch.setattr(lane.repo, "get_revision", forbidden)
    monkeypatch.setattr(owner.native, "descriptors", forbidden)
    monkeypatch.setattr(lane.repo, "open_native_source_view", fresh_view)
    monkeypatch.setattr(owner, "refresh_native_text_source_access_scope", tracked_scope)
    for _ in range(18):
        assert owner.read_native_corpus_member(authority=original.authority,
            member=original.members[0], principal=GM, prepared=prepared) == BODY
    assert len(epochs) == 18 and closed == epochs


def test_selected_read_keeps_unavailable_and_corrupt_source_failures(lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner
    admit(lane)
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    original = archived_capture(lane, prepared=prepared)
    monkeypatch.setattr(owner, "open_admitted_native_text", lambda *args: SimpleNamespace(status="unavailable"))
    assert owner.read_native_corpus_member(authority=original.authority,
        member=original.members[0], principal=GM, prepared=prepared) is None
    monkeypatch.setattr(owner, "open_admitted_native_text", lambda *args: SimpleNamespace(
        status="available", source_artifact_id="foreign"))
    with pytest.raises(ValueError, match="original access proof"):
        owner.read_native_corpus_member(authority=original.authority,
            member=original.members[0], principal=GM, prepared=prepared)


def test_recap_planning_ranges_use_full_body_before_clipping(lane):
    from application_state.agent_conversation.native_corpus import (
        NativeCorpusExcerptV1, build_native_body_catalog, select_native_body_excerpt,
        select_native_full_document,
    )
    body = "# Played\r\nÉphanna waited.\r\n## Looking Ahead\r\nA reward.\r\n### Next scene\r\nThe party returns.\r\n"
    captured = archived_recap_capture(lane, body)
    member = captured.members[0].model_copy(update={"session_scope": 9})
    catalog = build_native_body_catalog(captured.authority, member, body)
    selected = select_native_body_excerpt(catalog, body, catalog.sections[-1].section_id)
    full = select_native_full_document(catalog, body)
    assert selected.planning_ranges.lines == ((5, 6),)
    assert full.planning_ranges.lines == ((3, 6),)
    assert selected.text == "### Next scene\r\nThe party returns.\r\n"
    historical = selected.model_dump(mode="json", exclude={"planning_ranges"})
    assert NativeCorpusExcerptV1.model_validate(historical).model_dump(mode="json") == historical


def test_turn_source_preparation_reuses_only_immutable_revision(lane, monkeypatch):
    from dungeonmind.application.vnext.native_source_access import NativeParsedRevisionCache
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import open_native_corpus_member
    from apps.live_control_server.services import plan_source_turn

    receipt = admit(lane)
    monkeypatch.setattr(plan_source_turn, "turn_source_repository", lambda: lane.repo)
    monkeypatch.setattr(plan_source_turn, "turn_parsed_revision_cache", NativeParsedRevisionCache())
    revision_reads = []
    load = lane.repo.get_revision

    def read_revision(space, revision):
        revision_reads.append((space, revision))
        return load(space, revision)

    monkeypatch.setattr(lane.repo, "get_revision", read_revision)
    resolutions = []

    def resolve(world):
        resolutions.append(world)
        return lane.bound

    previous_principal = SimpleNamespace(role="gm", managed_world_id="managed")
    current_principal = SimpleNamespace(role="gm", managed_world_id="managed")
    first, _ = plan_source_turn.prepare("managed", previous_principal, resolve_identity=resolve)
    second, _ = plan_source_turn.prepare("managed", current_principal, resolve_identity=resolve)
    assert first.access.parsed is second.access.parsed
    assert first.access.source_view is not second.access.source_view
    assert first.principal is previous_principal
    assert second.principal is current_principal
    assert revision_reads == [(lane.bound.native_world_id, first.authority.revision_id)] * 2
    assert resolutions == ["managed"] * 4

    evidence_id = receipt.bindings[0].evidence_ref_id
    assert open_native_corpus_member(second, evidence_id) is not None
    lane.repo.withdraw_native_source(space_id=lane.bound.native_world_id,
        source_artifact_id=receipt.source_artifact_id, source_revision_id=receipt.source_revision_id)
    withdrawn, _ = plan_source_turn.prepare("managed", current_principal, resolve_identity=resolve)
    assert withdrawn.authority.revision_id == second.authority.revision_id
    assert withdrawn.access.parsed is second.access.parsed
    assert withdrawn.authority.acquisition_epoch > second.authority.acquisition_epoch
    assert open_native_corpus_member(withdrawn, evidence_id) is None

    admit(lane, "second")
    latest, _ = plan_source_turn.prepare("managed", current_principal, resolve_identity=resolve)
    assert latest.authority.revision_id != first.authority.revision_id
    assert latest.access.parsed is not first.access.parsed
    assert latest.authority.acquisition_epoch >= second.authority.acquisition_epoch

    with pytest.raises(ValueError, match="principal World"):
        plan_source_turn.prepare("managed", SimpleNamespace(role="gm", managed_world_id="foreign"),
                                 resolve_identity=resolve)


def test_turn_source_preparation_distinguishes_missing_head_from_binding_changes(lane, monkeypatch):
    from apps.live_control_server.services import plan_source_turn

    principal = SimpleNamespace(role="gm", managed_world_id="managed")
    admit(lane)
    with monkeypatch.context() as patch:
        patch.setattr(lane.repo, "get_head", lambda _: None)
        context, authority = plan_source_turn.prepare(
            "managed", principal, repository=lane.repo, resolve_identity=lambda _: lane.bound,
        )
    assert context is None
    assert authority.failure_code == "native_source_head_unavailable"

    changes = iter((lane.bound, None))
    with pytest.raises(ValueError, match="ownership changed during context preparation"):
        plan_source_turn.prepare(
            "managed", principal, repository=lane.repo, resolve_identity=lambda _: next(changes),
        )


def test_corpus_batches_bodies_and_provenance_for_verified_sources(lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner

    receipts = (admit(lane), admit(lane, "second", body=BODY + "\nA second account.\n"))
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    expected = [
        owner.open_native_corpus_member(prepared, receipt.bindings[0].evidence_ref_id)
        for receipt in receipts
    ]
    view_type = type(prepared.access.source_view)
    original = view_type.get_provenance_snapshot
    single = view_type.get_native_text_source
    requests = []
    batch_requests = []

    def observe(view, *, artifact_ids, revision_ids):
        requests.append((tuple(artifact_ids), tuple(revision_ids)))
        return original(view, artifact_ids=artifact_ids, revision_ids=revision_ids)

    def observe_batch(view, pins):
        batch_requests.append(pins)
        return tuple(single(view, source_artifact_id=artifact, source_revision_id=revision, span_id=span)
                     for artifact, revision, span in pins)

    monkeypatch.setattr(view_type, "get_provenance_snapshot", observe)
    monkeypatch.setattr(view_type, "get_native_text_sources", observe_batch, raising=False)
    monkeypatch.setattr(view_type, "get_native_text_source",
        lambda *_args, **_kwargs: pytest.fail("Discovery opened the first witness individually"))
    result = archived_capture(lane, prepared=prepared)
    assert batch_requests == [tuple(sorted(
        (r.source_artifact_id, r.source_revision_id, r.bindings[0].span_id) for r in receipts))]
    assert requests == [
        (tuple(sorted(r.source_artifact_id for r in receipts)),
         tuple(sorted(r.source_revision_id for r in receipts)))
    ]
    assert result.members == tuple(sorted((member for member, _ in expected),
        key=lambda member: (member.artifact.source_artifact_id, member.revision.source_revision_id)))
    assert result.bodies == {
        (member.artifact.source_artifact_id, member.revision.source_revision_id): text
        for member, text in expected
    }


def test_corpus_uses_next_verified_witness_when_first_is_unavailable(lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner

    receipt = admit(lane, multiple=True)
    first, second = sorted(binding.evidence_ref_id for binding in receipt.bindings)
    original = owner.open_admitted_native_text
    opened_ids = []

    def unavailable_batch(_access, evidence_ref_ids):
        assert evidence_ref_ids == [first]
        return (SimpleNamespace(status="unavailable"),)

    def open_witness(access, evidence_ref_id):
        opened_ids.append(evidence_ref_id)
        return original(access, evidence_ref_id)

    monkeypatch.setattr(owner, "open_admitted_native_text_batch", unavailable_batch)
    monkeypatch.setattr(owner, "open_admitted_native_text", open_witness)
    result = archived_capture(lane)
    assert opened_ids == [second]
    assert [member.evidence_ref_id for member in result.members] == [second]
    assert result.unavailable_source_count == 0


def test_corpus_rejects_missing_batched_provenance(lane, monkeypatch):
    admit(lane)
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    monkeypatch.setattr(type(prepared.access.source_view), "get_provenance_snapshot",
        lambda *args, **kwargs: SimpleNamespace(get_artifact=lambda _: None, get_revision=lambda _: None))
    with pytest.raises(ValueError, match="Authorized native corpus provenance is unavailable"):
        archived_capture(lane, prepared=prepared)


@pytest.mark.parametrize('session_cutoff', [None, 14])
def test_published_recap_search_keeps_literal_rank_with_explicit_session_cutoff(
    monkeypatch, session_cutoff,
):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core

    refs = [f'a{i:02d}' for i in range(33)]
    sources = {}
    matches = []
    for ref in refs:
        pair = (ref, 'revision')
        source = SimpleNamespace(source_revision=SimpleNamespace(content_sha256=ref))
        sources[pair] = source, (ref,), True
        matches.append(SimpleNamespace(
            pin=SimpleNamespace(evidence_ref_id=ref, source_artifact_id=ref, source_revision_id=pair[1]),
            matched_terms=('bridge',) if ref == refs[-1] else ('ruins', 'tracks'),
        ))
    monkeypatch.setattr(core, 'search_admitted_native_spans',
        lambda *_args, **_kwargs: SimpleNamespace(matches=matches, complete=True))
    monkeypatch.setattr(core, '_open_recap_passages',
        lambda _prepared, _access, _by_ref, order, **_kwargs: (order, True))

    opened, incomplete = core._search_published_recaps(
        SimpleNamespace(source_presentation={}), object(), sources,
        'what happened at the ruins and tracks near the bridge?',
        recap_session_cutoff=session_cutoff,
    )

    expected = tuple(refs[:32])
    assert opened == expected
    assert incomplete


@pytest.mark.parametrize('count', [31, 32, 33])
@pytest.mark.parametrize('core_complete', [True, False], ids=['complete-index', 'partial-index'])
def test_published_recap_search_keeps_core_order_across_cutoff(monkeypatch, count, core_complete):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core

    sources = {}
    common = []
    rare = []
    for index in range(count):
        revision = f'revision-{index % 4}'
        pair = ('artifact', revision)
        _, refs, _ = sources.setdefault(pair, (
            SimpleNamespace(source_revision=SimpleNamespace(content_sha256=revision)), [], True,
        ))
        ref = f'passage-{index}'
        refs.append(ref)
        has_rare_term = index in (20, 24, 28)
        match = SimpleNamespace(
            pin=SimpleNamespace(evidence_ref_id=ref, source_artifact_id=pair[0], source_revision_id=pair[1]),
            matched_terms=('signal',) if has_rare_term else ('watch', 'tower'),
        )
        (rare if has_rare_term else common).append(match)

    monkeypatch.setattr(core, 'search_admitted_native_spans', lambda *_args, **_kwargs:
        SimpleNamespace(matches=tuple(common + rare), complete=core_complete))
    monkeypatch.setattr(core, '_open_recap_passages', lambda _prepared, _access, _sources, order, **_kwargs:
        (order, True))
    opened, incomplete = core._search_published_recaps(
        SimpleNamespace(source_presentation={}), object(), sources, 'What signal reached the watch tower?',
    )

    # A single rare term cannot displace two matching terms just because
    # the index grew past the transfer cutoff. Core resolves equal scores.
    matches = common + rare
    assert opened == tuple(match.pin.evidence_ref_id for match in matches[:32])
    assert incomplete is (count > 32 or not core_complete)


def test_published_recap_search_keeps_both_early_names_under_pressure(monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core

    pair = ('artifact', 'revision')
    source = SimpleNamespace(source_revision=SimpleNamespace(content_sha256='digest'))
    terms = [('after',)] + [('aster', 'first')] * 32 + [('corin',)]
    hits = tuple(SimpleNamespace(pin=SimpleNamespace(evidence_ref_id=str(i), start_byte=i,
        source_artifact_id=pair[0], source_revision_id=pair[1]), matched_terms=words)
        for i, words in enumerate(terms))
    sources = {pair: (source, tuple(row.pin.evidence_ref_id for row in hits), True)}
    prepared = SimpleNamespace(source_presentation={(*pair, 'digest'): ('Harbor', 1, 'port-c1')})
    monkeypatch.setattr(core, 'search_admitted_native_spans', lambda *args, **kwargs:
        SimpleNamespace(matches=hits, complete=True))
    monkeypatch.setattr(core, '_open_recap_passages', lambda prepared, access, sources, order, **kwargs:
        (order, True))
    opened, incomplete = core._search_published_recaps(prepared, object(), sources,
        'Trace Aster and Corin through the first two sessions.\nAfter the heading.')
    assert incomplete and len(opened) == 32
    assert set(opened[:2]) == {'1', '33'}


@pytest.mark.parametrize(
    'route_priority, replacement_available, cutoff',
    [(False, True, None), (False, False, None), (True, True, None), (False, True, 10)],
    ids=['adjacent-refill', 'replacement-unavailable', 'priority-tier-preserved', 'less-covered-term-after-cutoff'],
)
def test_published_recap_search_refills_only_a_refused_slot(
    monkeypatch, route_priority, replacement_available, cutoff,
):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    from apps.live_control_server.services import native_source_candidate_scope

    candidates = [
        ('refused', 'recap', 3800, 5604),
        ('opened-1', 'recap', 250, 1113),
        ('opened-2', 'recap', 1113, 2014),
        ('opened-3', 'recap', 2014, 2965),
        *((f'other-{i}', f'source-{i}', 250, 350) for i in range(28)),
        ('overlaps', 'recap', 2850, 3000),
        ('disjoint', 'recap', 3650, 3800),
        ('other-revision', 'different-revision', 2965, 3065),
        ('longer-adjacent', 'recap', 2965, 3715),
        ('adjacent', 'recap', 2965, 3600),
    ]
    pins = {ref: SimpleNamespace(evidence_ref_id=ref, source_artifact_id='artifact',
        source_revision_id=revision, content_sha256=revision + '-digest', start_byte=lo, end_byte=hi)
        for ref, revision, lo, hi in candidates}
    sources = {}
    budget = core.NativeRecapTransferBudget(lambda: None)
    budget._extents = {}
    for pin in pins.values():
        key = (pin.source_artifact_id, pin.source_revision_id)
        member = SimpleNamespace(source_revision=SimpleNamespace(content_sha256=pin.content_sha256))
        sources.setdefault(key, (member, [], True))[1].append(pin.evidence_ref_id)
        budget._extents[key] = (pin.content_sha256, 6294, 250)
    matches = tuple(SimpleNamespace(pin=pin,
        matched_terms=('ferry',) if cutoff is not None and ref == 'longer-adjacent' else ('tower',))
        for ref, pin in pins.items())
    transfers = []
    original_opened = ('opened-1', 'opened-2', 'opened-3', *(f'other-{i}' for i in range(28)))

    def open_passages(_prepared, _access, _by_ref, order, *, reserve_transfer):
        assert not budget._charged
        transfers.append(order)
        opened = []
        for ref in order:
            if ref == 'adjacent' and not replacement_available:
                continue
            pin = pins[ref]
            artifact = SimpleNamespace(source_artifact_id=pin.source_artifact_id,
                source_classification='dungeonbuddy.source:session_recap')
            revision = SimpleNamespace(source_revision_id=pin.source_revision_id,
                content_sha256=pin.content_sha256)
            if reserve_transfer(artifact, revision, pin, 6294):
                opened.append(ref)
        return tuple(opened), len(opened) == len(order)

    monkeypatch.setattr(core, 'search_admitted_native_spans',
                        lambda *_args, **_kwargs: SimpleNamespace(matches=matches, complete=True))
    if route_priority:
        monkeypatch.setattr(native_source_candidate_scope, 'chronological_passage_handles',
            lambda *_: ({'refused', 'opened-1', 'opened-2', 'opened-3'}, True))
    monkeypatch.setattr(core, '_open_recap_passages', open_passages)
    opened, incomplete = core._search_published_recaps(
        SimpleNamespace(source_presentation={}), object(), sources, 'what happened at the tower and ferry?',
        reserve_transfer=budget, recap_session_cutoff=cutoff,
    )
    replacement = 'longer-adjacent' if cutoff is not None else 'adjacent'
    expected_order = ((*original_opened[:3], 'refused', *original_opened[3:]) if route_priority
                      else (*original_opened, replacement))
    assert transfers == [expected_order]
    with_refill = replacement_available and not route_priority
    assert opened == ((*original_opened, replacement) if with_refill else original_opened)
    expected_bytes = 2715 + (pins[replacement].end_byte - pins[replacement].start_byte if with_refill else 0)
    assert budget._charged[('artifact', 'recap', 'recap-digest')] == expected_bytes
    assert incomplete
    later_artifact = SimpleNamespace(source_artifact_id='artifact', source_classification='dungeonbuddy.source:session_recap')
    later_revision = SimpleNamespace(source_revision_id='recap', content_sha256='recap-digest')
    later_proof = SimpleNamespace(start_byte=4300, end_byte=5200)
    assert budget.reserve(later_artifact, later_revision, later_proof, 6294) is not with_refill


@pytest.mark.parametrize('mode', [
    'continue', 'gap', 'different-revision', 'no-shared-term', 'protected', 'unique-donor',
    'repeated', 'too-long', 'planned', 'budget', 'unknown',
])
def test_recap_continuation_preserves_limits_and_distinct_matches(monkeypatch, mode):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core

    def pin(ref, start, end, revision='revision'):
        return SimpleNamespace(evidence_ref_id=ref, source_artifact_id='recap', source_revision_id=revision,
            content_sha256='digest', start_byte=start, end_byte=end)

    budget = core.NativeRecapTransferBudget(lambda: None)
    budget._extents = {('recap', 'revision'): ('digest', 1000, 0)}
    if mode == 'budget':
        budget._covered = {('recap', 'revision', 'digest'): [(600, 1000)]}
    first = pin('first', 0, 200)
    second = pin('second', 201 if mode == 'gap' else 200, 400)
    candidate = pin('next', 400, 550 if mode == 'too-long' else 500,
                    'other' if mode == 'different-revision' else 'revision')
    last = pin('last', 600, 750, 'another')
    hits = {'first': {'harbor', 'storm'}, 'second': {'harbor', 'rescue'},
            'next': {'harbor'}, 'last': {'storm'}}
    if mode == 'repeated':
        hits['second'] = hits['first']
    if mode == 'unique-donor':
        hits['last'] = {'bell'}
    if mode == 'no-shared-term':
        hits['next'] = {'rescue'}
    monkeypatch.setattr(core, '_recap_passage_planning', lambda _, p:
        mode if mode in ('planned', 'unknown') and p == candidate else 'outside_planning_section')
    before = dict(budget._covered)
    result = budget.prefer_continuation((second, first, last), (candidate,), hits=hits,
        priority={'last'} if mode == 'protected' else set(), access=None)
    assert result == (second, first, candidate if mode == 'continue' else last)
    assert budget._covered == before and not budget._charged


@pytest.mark.parametrize(
    'mode, expected',
    [('rarity', 'rare'), ('tie', 'common'), ('tier', None),
     ('fits', None), ('replacement-too-large', None)],
)
def test_recap_window_balance_respects_real_budget_and_priority(mode, expected):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import NativeRecapTransferBudget

    def pin(ref, start, end):
        return SimpleNamespace(evidence_ref_id=ref, source_artifact_id='recap', source_revision_id='revision',
            content_sha256='digest', start_byte=start, end_byte=end)

    budget = NativeRecapTransferBudget(lambda: None)
    budget._extents = {('recap', 'revision'): ('digest', 1000, 0)}
    first, duplicate = pin('first', 0, 350), pin('duplicate', 350, 700)
    common = pin('common', 700, 710 if mode == 'fits' else 850)
    rare = pin('rare', 700, 710 if mode == 'fits' else 850)
    if mode == 'replacement-too-large':
        common, rare = pin('common', 0, 900), pin('rare', 0, 900)
    ordered = (first, duplicate)
    alternatives = (common, rare)
    terms = {'first': {'tower'}, 'duplicate': {'tower'}, 'common': {'bridge'}, 'rare': {'ferry'}}
    frequencies = {'tower': 3, 'bridge': 2, 'ferry': 2 if mode == 'tie' else 1}
    priority = ('first', 'duplicate') if mode == 'tier' else ()
    key = ('recap', 'revision', 'digest')
    assert budget._reservation(key, tuple((p.start_byte, p.end_byte) for p in ordered)) is not None
    for alternative in alternatives:
        assert (budget._reservation(key, tuple((p.start_byte, p.end_byte) for p in (*ordered, alternative)))
                is not None) == (mode == 'fits')

    result = budget.balance_window_shortlist(ordered, alternatives, matched_terms=terms,
        source_frequencies=frequencies, priority=priority)

    if expected is None:
        assert result == ordered
    else:
        assert len(result) == 2
        assert sum(p.evidence_ref_id in {'first', 'duplicate'} for p in result) == 1
        assert expected in {p.evidence_ref_id for p in result}
        assert budget._reservation(key, tuple((p.start_byte, p.end_byte) for p in result)) is not None
    assert not budget._charged
    assert not budget._covered


@pytest.mark.parametrize('unique_term, different_tier, keep_donor', [
    (False, False, False), (True, False, True), (False, True, True),
])
def test_recap_window_balance_replaces_only_represented_terms_in_the_same_tier(
    unique_term, different_tier, keep_donor,
):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import NativeRecapTransferBudget

    def pin(ref, start, end):
        return SimpleNamespace(evidence_ref_id=ref, source_artifact_id='recap', source_revision_id='revision',
            content_sha256='digest', start_byte=start, end_byte=end)

    lead, donor, other = pin('lead', 0, 400), pin('donor', 400, 550), pin('other', 550, 600)
    tail = pin('tail', 600, 850)
    terms = {'lead': {'tower', 'road', 'ford'}, 'donor': {'road', 'ford'},
        'other': {'market'}, 'tail': {'road', 'bridge'}}
    if unique_term:
        terms['donor'].add('gate')
    budget = NativeRecapTransferBudget(lambda: None)
    budget._extents = {('recap', 'revision'): ('digest', 1000, 0)}
    priority = ('lead',) if different_tier else ()

    result = budget.balance_window_shortlist((lead, donor, other), (tail,), matched_terms=terms,
        source_frequencies={'bridge': 1}, priority=priority)

    assert result == (lead, donor if keep_donor else tail, other)
    assert not budget._charged and not budget._covered


@pytest.mark.parametrize('mode', ['tail', 'fallback', 'no_window', 'unavailable', 'wrong_source'])
def test_section_tail_lookup_only_after_confirmed_window_balance_fails(monkeypatch, mode):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    from dungeonmind.domain.errors import PersistenceUnavailableError

    def pin(ref, artifact, start, end):
        return SimpleNamespace(evidence_ref_id=ref, source_artifact_id=artifact,
            source_revision_id=artifact + '-rev', content_sha256=artifact + '-digest',
            start_byte=start, end_byte=end)

    specs = [('lead', 'target', 0, 400, ('tower', 'road', 'ford')),
        ('donor', 'target', 400, 550, ('road', 'ford')),
        ('other', 'target', 550, 600, ('market',)),
        ('session8', 'session8', 0, 10, ('tower',)),
        ('session9', 'session9', 0, 10, ('tower',)),
        *((f'filler{i}', f'filler{i}', 0, 10, ('tower',)) for i in range(27))]
    if mode == 'fallback':
        specs.append(('alternative', 'target', 600, 850, ('tower', 'bridge')))
    else:
        specs.append(('alternative', 'unrelated', 0, 10, ('tower',)))
    pins = {name: pin(name, artifact, lo, hi) for name, artifact, lo, hi, _ in specs}
    bounds = (600, 850)
    pins['tail'] = pin('tail', 'wrong' if mode == 'wrong_source' else 'target', *bounds)
    primary = tuple(SimpleNamespace(pin=pins[name], matched_terms=matched)
                    for name, _, _, _, matched in specs)
    sources = {}
    budget = core.NativeRecapTransferBudget(lambda: None)
    for name, artifact, *_ in specs:
        revision = artifact + '-rev'
        member = SimpleNamespace(source_revision=SimpleNamespace(content_sha256=artifact + '-digest'))
        sources.setdefault((artifact, revision), (member, [], True))[1].append(name)
        budget._extents[(artifact, revision)] = (artifact + '-digest', 1000, 0)
    presentation = {('target', 'target-rev', 'target-digest'): ('target', 10, 'campaign'),
        ('session8', 'session8-rev', 'session8-digest'): ('session8', 8, 'campaign'),
        ('session9', 'session9-rev', 'session9-digest'): ('session9', 9, 'campaign')}
    if mode == 'no_window':
        presentation.pop(('session9', 'session9-rev', 'session9-digest'))
    calls, opened_orders = [], []
    from itertools import zip_longest
    def position(pair):
        source = sources[pair][0]
        info = presentation.get((*pair, source.source_revision.content_sha256))
        return (info[2], info[1]) if info and info[2] else ('', -1)
    expected_primary = tuple(ref for wave in zip_longest(*(sources[pair][1] for pair in
        sorted(sources, key=lambda pair: (position(pair), pair)))) for ref in wave if ref is not None)

    def search(_access, refs, tokens, **kwargs):
        calls.append((tuple(refs), tuple(tokens), kwargs))
        if len(calls) == 1:
            assert tuple(refs) == expected_primary
            assert 'tail' not in refs
            return SimpleNamespace(matches=primary, complete=True)
        assert tuple(refs) == ('tail',)
        assert tuple(tokens) == calls[0][1] and kwargs == {'max_matches': 1}
        if mode == 'unavailable':
            raise PersistenceUnavailableError('unavailable')
        matched_terms = ('tower', 'bridge')
        return SimpleNamespace(matches=(SimpleNamespace(pin=pins['tail'],
            matched_terms=matched_terms),), complete=True)

    def open_passages(_access, order, *, reserve_transfer):
        opened_orders.append(order)
        opened = []
        for ref in order:
            selected = pins[ref]
            artifact = SimpleNamespace(source_artifact_id=selected.source_artifact_id,
                source_classification='dungeonbuddy.source:session_recap')
            revision = SimpleNamespace(source_revision_id=selected.source_revision_id,
                content_sha256=selected.content_sha256)
            admitted = reserve_transfer(artifact, revision, selected, 1000)
            opened.append(SimpleNamespace(pin=selected, text='recap') if admitted else None)
        return SimpleNamespace(passages=tuple(opened), complete=None not in opened)

    monkeypatch.setattr(core, 'search_admitted_native_spans', search)
    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_passages)
    monkeypatch.setattr(core, '_registered_recap_passage', lambda _prepared, _source, passage: passage.pin.evidence_ref_id)
    kwargs = dict(reserve_transfer=budget, recap_session_cutoff=10, balance_recap_window=True,
        section_tails={('target', 'target-rev'): ('tail',),
                       ('unrelated', 'unrelated-rev'): ('never-offer',)})
    if mode == 'wrong_source':
        with pytest.raises(ValueError, match='differs from its published source'):
            core._search_published_recaps(SimpleNamespace(source_presentation=presentation), object(),
                sources, 'What happened at the tower as of session 10?', **kwargs)
        assert len(calls) == 2 and not opened_orders
        return
    opened, incomplete = core._search_published_recaps(
        SimpleNamespace(source_presentation=presentation), object(), sources,
        'What happened at the tower as of session 10?', **kwargs)
    assert len(calls) == (1 if mode in ('fallback', 'no_window') else 2)
    assert len(opened_orders) == 1
    assert incomplete
    if mode == 'tail':
        assert 'tail' in opened and 'donor' not in opened and 'lead' in opened
        assert budget._charged[('target', 'target-rev', 'target-digest')] == 700
    elif mode == 'fallback':
        assert 'alternative' in opened and 'tail' not in opened
    else:
        assert 'tail' not in opened and 'donor' in opened


@pytest.mark.parametrize('condition', ['fit', 'gap', 'overlap', 'missing-term', 'priority', 'digest', 'cap'])
def test_recap_section_tail_coalesces_only_equivalent_shortlisted_ranges(condition):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import NativeRecapTransferBudget

    def pin(ref, start, end, *, digest='digest'):
        return SimpleNamespace(evidence_ref_id=ref, source_artifact_id='recap', source_revision_id='revision',
            content_sha256=digest, start_byte=start, end_byte=end)

    head, sibling = pin('head', 0, 350), pin('sibling', 350, 700)
    if condition in ('gap', 'overlap'):
        sibling = pin('sibling', 351 if condition == 'gap' else 349, 700)
    tail = pin('tail', 0, 700, digest='changed' if condition == 'digest' else 'digest')
    other = pin('other', 700, 750)
    terms = {'head': {'tower'}, 'sibling': {'ford'}, 'tail': {'tower', 'ford'}, 'other': {'market'}}
    if condition == 'missing-term':
        terms['tail'].remove('ford')
    budget = NativeRecapTransferBudget(lambda: None)
    key = ('recap', 'revision', 'digest')
    budget._extents = {key[:2]: ('digest', 1000, 0)}
    if condition == 'cap':
        budget._covered[key] = [(750, 810)]
        budget._charged[key] = 60
    ordered = (sibling, other, head)
    priority = ('head',) if condition == 'priority' else ()

    result, replacements = budget.coalesce_section_tails(ordered, (tail,), matched_terms=terms, priority=priority)

    assert result == ((tail, other) if condition == 'fit' else ordered)
    assert replacements == ({'head': 'tail', 'sibling': 'tail'} if condition == 'fit' else {})
    assert budget._charged == ({key: 60} if condition == 'cap' else {})
    assert budget._covered == ({key: [(750, 810)]} if condition == 'cap' else {})


@pytest.mark.parametrize('mode', ['coalesce', 'coalesce-unavailable', 'coalesce-charged', 'coalesce-integrity'])
def test_coalesced_tail_open_and_donor_fallback_preserve_order(monkeypatch, mode):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    from dungeonmind.domain.errors import PersistenceIntegrityError, PersistenceUnavailableError

    def pin(ref, artifact, start, end):
        return SimpleNamespace(evidence_ref_id=ref, source_artifact_id=artifact,
            source_revision_id=artifact + '-rev', content_sha256=artifact + '-digest',
            start_byte=start, end_byte=end)

    specs = [('lead', 'target', 0, 400, ('tower', 'road', 'ford')),
        ('donor', 'target', 400, 550, ('road', 'ford')),
        ('other', 'target', 550, 600, ('market',)),
        ('session8', 'session8', 0, 10, ('tower',)),
        ('session9', 'session9', 0, 10, ('tower',)),
        *((f'filler{i}', f'filler{i}', 0, 10, ('tower',)) for i in range(27))]
    if mode == 'fallback':
        specs.append(('alternative', 'target', 600, 850, ('tower', 'bridge')))
    else:
        specs.append(('alternative', 'unrelated', 0, 10, ('tower',)))
    pins = {name: pin(name, artifact, lo, hi) for name, artifact, lo, hi, _ in specs}
    coalescing = mode.startswith('coalesce')
    bounds = (0, 550) if coalescing else (600, 850)
    pins['tail'] = pin('tail', 'wrong' if mode == 'wrong_source' else 'target', *bounds)
    primary = tuple(SimpleNamespace(pin=pins[name], matched_terms=matched)
                    for name, _, _, _, matched in specs)
    sources = {}
    budget = core.NativeRecapTransferBudget(lambda: None)
    for name, artifact, *_ in specs:
        revision = artifact + '-rev'
        member = SimpleNamespace(source_revision=SimpleNamespace(content_sha256=artifact + '-digest'))
        sources.setdefault((artifact, revision), (member, [], True))[1].append(name)
        budget._extents[(artifact, revision)] = (artifact + '-digest', 1000, 0)
    presentation = {('target', 'target-rev', 'target-digest'): ('target', 10, 'campaign'),
        ('session8', 'session8-rev', 'session8-digest'): ('session8', 8, 'campaign'),
        ('session9', 'session9-rev', 'session9-digest'): ('session9', 9, 'campaign')}
    if mode == 'no_window':
        presentation.pop(('session9', 'session9-rev', 'session9-digest'))
    calls, opened_orders = [], []
    from itertools import zip_longest
    def position(pair):
        source = sources[pair][0]
        info = presentation.get((*pair, source.source_revision.content_sha256))
        return (info[2], info[1]) if info and info[2] else ('', -1)
    expected_primary = tuple(ref for wave in zip_longest(*(sources[pair][1] for pair in
        sorted(sources, key=lambda pair: (position(pair), pair)))) for ref in wave if ref is not None)

    def search(_access, refs, tokens, **kwargs):
        calls.append((tuple(refs), tuple(tokens), kwargs))
        if len(calls) == 1:
            assert tuple(refs) == expected_primary
            assert 'tail' not in refs
            return SimpleNamespace(matches=primary, complete=True)
        assert tuple(refs) == ('tail',)
        assert tuple(tokens) == calls[0][1] and kwargs == {'max_matches': 1}
        if mode == 'unavailable':
            raise PersistenceUnavailableError('unavailable')
        matched_terms = ('tower', 'road', 'ford') if coalescing else ('tower', 'bridge')
        return SimpleNamespace(matches=(SimpleNamespace(pin=pins['tail'],
            matched_terms=matched_terms),), complete=True)

    def open_passages(_access, order, *, reserve_transfer):
        opened_orders.append(order)
        opened = []
        for ref in order:
            if ref == 'tail' and mode == 'coalesce-integrity':
                raise PersistenceIntegrityError('invalid tail bytes')
            if ref == 'tail' and mode == 'coalesce-unavailable':
                opened.append(None)
                continue
            selected = pins[ref]
            artifact = SimpleNamespace(source_artifact_id=selected.source_artifact_id,
                source_classification='dungeonbuddy.source:session_recap')
            revision = SimpleNamespace(source_revision_id=selected.source_revision_id,
                content_sha256=selected.content_sha256)
            admitted = reserve_transfer(artifact, revision, selected, 1000)
            failed_after_reservation = ref == 'tail' and mode == 'coalesce-charged'
            opened.append(SimpleNamespace(pin=selected, text='recap')
                          if admitted and not failed_after_reservation else None)
        return SimpleNamespace(passages=tuple(opened), complete=None not in opened)

    monkeypatch.setattr(core, 'search_admitted_native_spans', search)
    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_passages)
    monkeypatch.setattr(core, '_registered_recap_passage', lambda _prepared, _source, passage: passage.pin.evidence_ref_id)
    kwargs = dict(reserve_transfer=budget, recap_session_cutoff=10, balance_recap_window=True,
        section_tails={('target', 'target-rev'): ('tail',),
                       ('unrelated', 'unrelated-rev'): ('never-offer',)})
    if mode == 'wrong_source':
        with pytest.raises(ValueError, match='differs from its published source'):
            core._search_published_recaps(SimpleNamespace(source_presentation=presentation), object(),
                sources, 'What happened at the tower as of session 10?', **kwargs)
        assert len(calls) == 2 and not opened_orders
        return
    if mode == 'coalesce-integrity':
        with pytest.raises(PersistenceIntegrityError, match='invalid tail bytes'):
            core._search_published_recaps(SimpleNamespace(source_presentation=presentation), object(), sources,
                'What happened at the tower as of session 10?', **kwargs)
        assert len(calls) == 2 and len(opened_orders) == 1
        return
    opened, incomplete = core._search_published_recaps(
        SimpleNamespace(source_presentation=presentation), object(), sources,
        'What happened at the tower as of session 10?', **kwargs)
    assert len(calls) == (1 if mode in ('fallback', 'no_window') else 2)
    assert len(opened_orders) == (2 if mode in ('coalesce-unavailable', 'coalesce-charged') else 1)
    assert incomplete
    if mode == 'tail':
        assert 'tail' in opened and 'donor' not in opened and 'lead' in opened
        assert budget._charged[('target', 'target-rev', 'target-digest')] == 700
    elif mode == 'coalesce':
        assert len(opened) == 31 and opened[:2] == ('tail', 'other')
        assert not {'lead', 'donor'}.intersection(opened)
        assert budget._charged[('target', 'target-rev', 'target-digest')] == 600
    elif mode in ('coalesce-unavailable', 'coalesce-charged'):
        assert opened_orders[1] == ('lead', 'donor')
        expected = ('lead', 'donor', 'other') if mode == 'coalesce-unavailable' else ('donor', 'other')
        assert opened[:len(expected)] == expected and 'tail' not in opened
        assert budget._charged[('target', 'target-rev', 'target-digest')] == (
            600 if mode == 'coalesce-unavailable' else 750
        )
    elif mode == 'fallback':
        assert 'alternative' in opened and 'tail' not in opened
    else:
        assert 'tail' not in opened and 'donor' in opened


def test_native_cited_destination_keeps_second_utf8_occurrence(lane):
    from application_state.agent_conversation.native_corpus import (
        NativeDirectSourceObservedV1, NativeBodySupport, body_citation,
        build_native_body_catalog, select_native_full_document,
    )
    from application_state.agent_conversation.revision_destination import (
        NativePageBasis, _native_body_claim, paragraph_span,
    )

    prose = "The lilies bloom."
    prefix = f"# West\n\n{prose}\n\n# Île de l’Est\n\n"
    body = prefix + prose + "\n"
    admit(lane, body=body)
    captured = archived_capture(lane)
    catalog = build_native_body_catalog(captured.authority, captured.members[0], body)
    read = NativeDirectSourceObservedV1(event_id=uuid4(), sequence=1, authorization_event_id=uuid4(),
        excerpt=select_native_full_document(catalog, body), catalog=catalog, failure_code=None)
    citation = body_citation(NativeBodySupport("p0", read, catalog, selected_lines=(7, 7)),
        index=0, text="Lilies.", producer=uuid4(), envelope_sha256="a" * 64)
    prior = SimpleNamespace(world_id="managed", graph_context_execution=SimpleNamespace(events=(read,)),
        completion=SimpleNamespace(native_body_citations=[citation]))
    ref = SimpleNamespace(segment_index=0, artifact=citation.source_artifact_id,
                          revision=citation.native_source_revision_id)
    basis = NativePageBasis(str(uuid4()), 2, citation.content_sha256)
    _, spans = _native_body_claim(prior, ref, lambda world, source: basis, {})
    assert paragraph_span(body, spans) == (
        len(prefix.encode()), len((prefix + prose).encode()), sha256(prose.encode()).hexdigest())


@pytest.mark.parametrize("missing", ["first", "next", "second"])
def test_recap_continuation_recovers_lost_term_under_same_budget(monkeypatch, missing):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    calls = []
    budget = object()

    def open_batch(access, order, *, reserve_transfer):
        assert reserve_transfer is budget
        calls.append(order)
        passages = tuple(None if ref == missing else SimpleNamespace(text=ref, pin=SimpleNamespace(
            evidence_ref_id=ref, source_artifact_id=ref, source_revision_id='v', start_byte=0, end_byte=10)) for ref in order)
        return SimpleNamespace(passages=passages, complete=None not in passages)

    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_batch)
    monkeypatch.setattr(core, '_registered_recap_passage', lambda p, source, passage: passage.text)
    order = ('first', 'second', 'next')
    refs = {ref: ref for ref in (*order, 'donor')}
    passages, complete = core._open_recap_passages(None, None, refs, order, reserve_transfer=budget,
        continuation_fallback=('donor', {'first'}))
    assert not complete
    assert calls == ([order] if missing == 'second' else [order, ('donor',)])
    assert passages[-1] == ('next' if missing == 'second' else 'donor')


@pytest.mark.parametrize('priority, start, expected', [
    (set(), 5000, ['specific', 'early']),
    ({'early', 'middle'}, 5000, ['early', 'middle']),
    (set(), 3900, ['early', 'middle']),
])
def test_ranked_search_keeps_best_fitting_pair_under_shared_limit(priority, start, expected):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import NativeRecapTransferBudget

    budget = NativeRecapTransferBudget(lambda: None)
    budget._extents = {('page', 'revision'): ('digest', 7000, 200)}
    pins = tuple(SimpleNamespace(evidence_ref_id=name, source_artifact_id='page',
        source_revision_id='revision', content_sha256='digest', start_byte=lo, end_byte=hi)
        for name, lo, hi in [('specific', start, 6950), ('early', 200, 1600), ('middle', 1600, 3050)])
    hits = {'specific': {'harbor', 'merchant', 'order'}, 'early': {'harbor'}, 'middle': {'order'}}
    ordered = budget.prioritize_shortlist(pins, priority=priority, matched_terms=hits)
    artifact = SimpleNamespace(source_artifact_id='page', source_classification='dungeonbuddy.source:session_recap')
    revision = SimpleNamespace(source_revision_id='revision', content_sha256='digest')
    reserved = [p for p in ordered if budget.reserve(artifact, revision, p, 7000)]
    assert [p.evidence_ref_id for p in reserved] == expected


@pytest.mark.parametrize("last, drift, incomplete", [
    (False, None, "first"), (True, None, "first"), (True, None, "second"), (True, None, "over-limit"),
    (True, "graph_revision_id", None), (True, "source_authority_epoch", None),
])
def test_search_all_published_ranges_before_selecting_text(monkeypatch, last, drift, incomplete):
    from dungeonmind.contracts.vnext.native_source import MAX_NATIVE_SPAN_SEARCH_MATCHES
    from dungeonmind.application.vnext.native_source_access import NativeTextSpanSearch
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core

    limit = core.MAX_NATIVE_SPAN_SEARCH_CANDIDATES * core.MAX_NATIVE_TEXT_PASSAGE_WAVES
    count = MAX_NATIVE_SPAN_SEARCH_MATCHES if incomplete == "over-limit" else 2
    refs = tuple(str(i) for i in range(limit + int(last)))
    access = object()
    batches = []
    opened = []
    source = SimpleNamespace(source_revision=SimpleNamespace(content_sha256="digest"))

    def search(scoped, batch, tokens, *, transfer_waves, max_matches):
        assert scoped is access and set(tokens) == {"silver", "bell"}
        assert transfer_waves * core.MAX_NATIVE_SPAN_SEARCH_CANDIDATES == max_matches == limit
        batches.append(batch)
        second = batch[0] == str(limit)
        hits = [SimpleNamespace(pin=SimpleNamespace(evidence_ref_id=ref, source_artifact_id="a",
                                source_revision_id="r"), matched_terms=tokens if second else ("bell",))
                for ref in batch[:count]]
        complete = incomplete != ("second" if second else "first")
        return NativeTextSpanSearch("changed" if second and drift == "graph_revision_id" else "g",
            2 if second and drift == "source_authority_epoch" else 1, tuple(hits), complete, len(batch), len(batch))

    def acquire(_prepared, scoped, _sources, order, **kwargs):
        assert scoped is access
        opened.append(order)
        return (), True

    monkeypatch.setattr(core, "search_admitted_native_spans", search)
    monkeypatch.setattr(core, "_open_recap_passages", acquire)

    def run():
        return core._search_published_recaps(SimpleNamespace(source_presentation={}), access,
            {("a", "r"): (source, refs, True)}, "silver bell")

    if drift:
        with pytest.raises(ValueError, match="snapshot"):
            run()
        assert not opened
    else:
        assert run() == ((), True)
        ranked = ((str(limit),) if last else ()) + refs[:count]
        assert opened == [ranked[:MAX_NATIVE_SPAN_SEARCH_MATCHES]]
    assert batches == [refs[:limit]] + ([refs[limit:]] if last else [])


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("legacy", ["none", "all", "retained", "first"])
def test_published_recap_writer_groups_campaigns_without_disclosing_ids(lane, monkeypatch, reverse, legacy):
    from application_state.agent_conversation import native_corpus as records
    from application_state.agent_conversation.native_evidence_view import semantic_frame
    from dungeonmind.application.vnext.native_source_access import NativeTextPassage
    from dungeonmind.contracts.vnext.native_source import NativeTextSpanPin

    captured = archived_recap_capture(lane, BODY)
    source, = captured.members
    raw = BODY.encode()
    part = raw[:raw.index(b"\n")]
    revision = source.revision
    pin = NativeTextSpanPin(evidence_ref_id=source.evidence_ref_id, span_id=source.access_span_id,
        source_artifact_id=revision.source_artifact_id, source_revision_id=revision.source_revision_id,
        content_sha256=revision.content_sha256, start_byte=0, end_byte=len(part), slice_sha256=sha256(part).hexdigest())
    passage = NativeTextPassage(pin, part.decode(), source.proof_epoch, len(raw))

    def support(index, campaign, historical=False):
        member = source.model_copy(update=dict(access_end_byte=len(part), access_slice_sha256=pin.slice_sha256,
            session_scope=7, registered_campaign_id=campaign))
        catalog, excerpt = records.build_published_recap_passage(captured.authority, member, passage, planning='unknown')
        data = catalog.model_dump(mode="json")
        if campaign:
            assert data["campaign_projection"] == "equality_only_v2"
        old = legacy == "all" or (legacy == "retained" and index > 0) or (legacy == "first" and index == 0)
        if historical or (old and campaign):
            if historical:
                data.pop("campaign_projection", None)
            else:
                data["campaign_projection"] = "request_local_v1"
            data.pop("catalog_sha256")
            data["catalog_sha256"] = sha256(records.canonical(data).encode()).hexdigest()
        saved = type(catalog).model_validate(data)
        assert saved.model_dump(mode="json") == data
        return records.NativeBodySupport(str(index), SimpleNamespace(
            sequence=index, excerpt=records.published_recap_excerpt(saved, passage.text)), saved)

    first, other = ("private-east", "private-west") if not reverse else ("private-west", "private-east")
    supports = [support(0, first), support(1, other), support(2, first),
                support(3, None), support(4, "private-east", historical=True)]
    monkeypatch.setattr(records, "writer_passage_supports", lambda *_args, **_kw: tuple(supports[:1]))
    bodies, fresh = records.body_frame_and_supports(captured.authority, SimpleNamespace(events=()),
        None, catalogs={}, passages_only=True, retained=supports[1:])
    assert fresh == tuple(supports[:1])
    wire = semantic_frame(dict(schema="dmb_surface_native_writer_evidence_v2", native_body_evidence=bodies,
        native_statements=dict(status="available", statements=[]), native_assertions=None,
        user_question="What happened?", input_status="partial"))
    assert "private-" not in str(wire)
    rows = wire["native_body_evidence"]["excerpts"]
    scopes = [row["campaign_scope"] for row in rows]
    assert scopes[3:] == ["unestablished", "unestablished"]
    if legacy == "all":
        assert scopes[:3] == ["Campaign group 1", "Campaign group 2", "Campaign group 1"]
    else:
        assert scopes[0] == scopes[2] != scopes[1]
        assert all("no campaign name or number implied" in value and not any(map(str.isdigit, value))
                   for value in scopes[:3])

    from apps.live_control_server.services.pi_evidence_review import _ordered_pages, _published_passages
    with monkeypatch.context() as projection:
        projection.setattr(records, "writer_passage_supports", lambda *_: supports)
        reviewed = list(_ordered_pages(_published_passages(SimpleNamespace(events=()))))
    expected = [1, 2, 1] if legacy == "all" else scopes[:3]
    assert [row.get("campaign_group") for row in reviewed] == [*expected, None, None]
    assert "private-" not in str(reviewed)

    unknown = supports[3].catalog
    forged = unknown.model_dump(mode="json", exclude={"catalog_sha256"})
    forged["campaign_projection"] = "request_local_v1"
    forged["catalog_sha256"] = sha256(records.canonical(forged).encode()).hexdigest()
    with pytest.raises(ValueError, match="registered recap campaign"):
        type(unknown).model_validate(forged)


def test_core_ranks_recap_ties_across_batches_before_transfer(monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core

    monkeypatch.setattr(core, 'MAX_NATIVE_SPAN_SEARCH_CANDIDATES', 2)
    monkeypatch.setattr(core, 'MAX_NATIVE_TEXT_PASSAGE_WAVES', 1)
    terms = {'a': ('tower',), 'b': ('signal',), 'c': ('tower',), 'd': ('tower', 'gate')}

    def search(access, refs, tokens, **kwargs):
        matches = [SimpleNamespace(pin=SimpleNamespace(source_artifact_id=ref,
            source_revision_id='r', evidence_ref_id=ref), matched_terms=terms[ref]) for ref in refs]
        return SimpleNamespace(matches=matches, complete='d' not in refs,
                               graph_revision_id='graph', source_authority_epoch=1)

    monkeypatch.setattr(core, 'search_admitted_native_spans', search)
    sources = {(ref, 'r'): (SimpleNamespace(source_revision=SimpleNamespace(content_sha256=ref)),
                             (ref,), True) for ref in terms}
    monkeypatch.setattr(core, '_open_recap_passages', lambda _prepared, _access, _sources, order, **kw: (order, True))
    for cutoff, expected in [(None, ('d', 'b', 'a', 'c')), (10, ('d', 'a', 'b', 'c'))]:
        opened, incomplete = core._search_published_recaps(SimpleNamespace(source_presentation={}),
            object(), sources, 'tower signal gate', recap_session_cutoff=cutoff)
        assert opened == expected
        assert incomplete


def test_turn_write_reuses_only_exact_source_identity(lane, monkeypatch):
    from application_state.agent_conversation import native_corpus as corpus
    from dungeonmind.contracts.vnext.source import SourceArtifactV3

    admit(lane)
    member, = archived_capture(lane).members
    payload = member.model_dump()
    decode = SourceArtifactV3.model_validate_json
    decoded = []

    def count(raw):
        decoded.append(raw)
        return decode(raw)

    monkeypatch.setattr(SourceArtifactV3, "model_validate_json", count)
    with corpus.source_identity_scope():
        first = corpus.NativeCorpusMemberV1.model_validate(payload)
        second = corpus.NativeCorpusMemberV1.model_validate(payload)
        assert first._identity is second._identity
        assert decoded == [member.artifact_json]
        first.artifact.foreign_refs.append("injected")
        first.revision.content_sha256 = "0" * 64
        assert "injected" not in second.artifact.foreign_refs
        assert second._identity.content_sha256 == member.revision.content_sha256
        assert second.model_dump() == payload
        for key in ("artifact_json", "revision_json"):
            with pytest.raises(ValueError, match="canonical"):
                corpus.NativeCorpusMemberV1.model_validate(payload | {key: payload[key] + " "})
        with pytest.raises(ValueError, match="active source pair"):
            corpus.NativeCorpusMemberV1.model_validate(payload | {"access_start_byte": member.access_end_byte})
        withdrawn = member.artifact.model_copy(update={"status": "retracted"})
        with pytest.raises(ValueError, match="active source pair"):
            corpus.NativeCorpusMemberV1.model_validate(payload | {"artifact_json": corpus.canonical(withdrawn)})


def test_turn_identity_scope_isolated_across_nested_and_failed_writes(lane):
    from application_state.agent_conversation import service

    admit(lane)
    member, = archived_capture(lane).members
    with pytest.raises(RuntimeError, match="abort"):
        with service.reuse_turn_connection():
            member.exact_source_pair()
            outer = member._identity
            assert outer is not None
            with service.reuse_turn_connection():
                assert member._identity is None
                member.exact_source_pair()
                assert member._identity is not outer
            assert member._identity is outer
            raise RuntimeError("abort")
    assert member._identity is None
    with service.reuse_turn_connection():
        assert member._identity is None



@pytest.mark.parametrize(("fresh_epoch", "proof", "record_db", "expected"), [
    (5, False, True, True),
    (6, True, True, True),
    (6, False, True, False),
    (4, True, True, False),
    (6, True, False, False),
])
def test_record_release_uses_world_proof_only_after_epoch_advances(
    monkeypatch, fresh_epoch, proof, record_db, expected,
):
    database = object() if record_db else None
    context = SimpleNamespace(
        record_catalog=True,
        repository=SimpleNamespace(record_database=database),
        access=object(),
        authority=SimpleNamespace(acquisition_epoch=5, native_world_id="world:pinned"),
    )
    outcome = SimpleNamespace(source_view=SimpleNamespace(epoch=fresh_epoch))
    refreshes = []
    checks = []

    def refresh(*, repository, context):
        refreshes.append((repository, context))
        return outcome

    def prove_release(connection, *, space_id, acquired_epoch):
        checks.append((connection, space_id, acquired_epoch))
        return proof

    monkeypatch.setattr(source_owner, "refresh_native_text_source_access_context", refresh)
    monkeypatch.setattr(source_owner, "record_source_release_is_current", prove_release)
    if expected:
        source_owner.check_record_source_release(context)
    else:
        with pytest.raises(ValueError, match="Selected source authority changed"):
            source_owner.check_record_source_release(context)
    assert refreshes == [(context.repository, context.access)]
    assert checks == ([(database, "world:pinned", 5)] if fresh_epoch > 5 and record_db else [])


def test_record_release_refuses_before_proof_when_current_access_is_denied(monkeypatch):
    def deny(**_):
        raise PermissionError("Source access revoked")

    def unexpected(*_args, **_kwargs):
        pytest.fail("A release proof cannot replace current access")

    monkeypatch.setattr(source_owner, "refresh_native_text_source_access_context", deny)
    monkeypatch.setattr(source_owner, "record_source_release_is_current", unexpected)
    context = SimpleNamespace(record_catalog=True, repository=object(), access=object())
    with pytest.raises(ValueError, match="Selected source authority is unavailable"):
        source_owner.check_record_source_release(context)
