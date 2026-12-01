"""Actual Core source-only reads; no APP/retained World/provider operations."""
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from types import SimpleNamespace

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


def admit(lane, name="first", *, body=BODY, multiple=False):
    raw = body.encode()
    first = len(body.splitlines(keepends=True)[0].encode())
    spans = [dict(client_ref="opening", evidence_role="support", start_byte=0,
        end_byte=first, expected_slice_sha256=sha256(raw[:first]).hexdigest())]
    if multiple:
        spans.append(dict(client_ref="later", evidence_role="context", start_byte=first,
            end_byte=len(raw), expected_slice_sha256=sha256(raw[first:]).hexdigest()))
    return publish_native_text_source_evidence(repository=lane.repo,
        domain_contract=lane.domain, semantic_profile=lane.profile,
        request=NativeTextSourceAdmissionV1(space_id="world:test", admission_id=name,
            expected_parent_revision_id=lane.repo.get_head("world:test").head_revision_id,
            created_at=NOW, body_text=body, expected_body_sha256=sha256(raw).hexdigest(),
            source_classification="dungeonbuddy.source:session_recap", authority="primary",
            visibility={"kind": "labels_any", "labels": [GM_LABEL]},
            origin={"namespace": "test.source", "object_id": name, "revision_id": "1"},
            spans=spans))


def capture(lane, **options):
    return capture_native_sources(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound, **options)


def test_current_acquisition_freezes_one_exact_source_name_snapshot(lane, monkeypatch):
    from apps.live_control_server.services import native_source_display as display
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import open_native_corpus_member
    receipt = admit(lane)
    calls = []
    def names(rows):
        calls.append(rows)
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
    assert calls == [prepared.source_display_rows] and text == BODY


def test_historical_catalog_bytes_remain_omitted_and_name_tampering_breaks_commitment(lane):
    import json
    from application_state.agent_conversation import native_corpus as corpus
    from application_state.agent_conversation.native_statement_input import canonical
    admit(lane)
    result = capture(lane)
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
    result = capture(lane)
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
    old = capture(lane, revision_id=first.published_revision_id)
    current = capture(lane, revision_id=second.published_revision_id)
    assert len(old.members) == 1
    assert len(current.members) == 2
    assert old.authority.acquisition_epoch == current.authority.acquisition_epoch
    assert old.members[0].proof_epoch < old.authority.acquisition_epoch
    assert {m.artifact.source_artifact_id for m in old.members} == {first.source_artifact_id}


def test_multiple_evidence_intervals_deduplicate_source_pair(lane):
    admit(lane, multiple=True)
    result = capture(lane)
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
        capture(lane)


def test_wrong_revision_refuses_instead_of_using_current_head(lane):
    admit(lane)
    with pytest.raises(ValueError, match="missing"):
        capture(lane, revision_id="rev:not-this-world")


def test_binding_change_during_capture_refuses(lane):
    from application_state.world_catalog import service as world_catalog

    admit(lane)
    scopes = []
    armed = False

    def changing(_):
        if not armed:
            return lane.bound
        scopes.append(world_catalog._world_read_connection.get())
        if len(scopes) == 1:
            return lane.bound
        return SimpleNamespace(**(vars(lane.bound) | {"binding_version": 2}))

    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=changing)
    armed = True
    with pytest.raises(ValueError, match="ownership changed during capture"):
        capture_native_sources(managed_world_id="managed", principal=GM, prepared=prepared)
    assert len(scopes) == 2 and scopes[0] is not None and scopes[0] is scopes[1]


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
        capture(lane)


def test_preparation_does_not_open_body_before_search_authorization(lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner
    admit(lane)
    original = owner.open_admitted_native_text
    original_batch = owner.open_admitted_native_text_batch
    def forbidden(*_):
        pytest.fail("Body acquisition preceded the selected source search")
    monkeypatch.setattr(owner, "open_admitted_native_text", forbidden)
    monkeypatch.setattr(owner, "open_admitted_native_text_batch", forbidden)
    prepared = owner.prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    monkeypatch.setattr(owner, "open_admitted_native_text", original)
    monkeypatch.setattr(owner, "open_admitted_native_text_batch", original_batch)
    result = capture(lane, prepared=prepared)
    assert result.authority == prepared.authority
    assert len(result.members) == 1


def test_captured_provenance_cannot_be_mutated_through_core_models(lane):
    admit(lane)
    member = capture(lane).members[0]
    before = member.model_dump_json()
    exposed = member.artifact
    exposed.source_classification = "dungeonbuddy.source:worldbuilding"
    exposed.foreign_refs.append("injected:reference")
    exposed.visibility.labels.append("injected:audience")
    member.revision.content_sha256 = "0" * 64
    assert member.model_dump_json() == before
    assert member.artifact.source_classification == "dungeonbuddy.source:session_recap"
    assert "injected:reference" not in member.artifact.foreign_refs
    member.verify_body(BODY)


@pytest.mark.parametrize("body", [
    "# One\r\n\r\nÉphanna waited.\r\n\r\n## Two\r\nThe party reunited.\r\n",
    "Introduction\n\nHeading\n=======\n\n```md\n# Not a heading\n```\n\n## End\nLast line",
    "A source without headings.\nIts second line.\n",
])
def test_native_catalog_exact_utf8_crlf_and_existing_markdown_selectors(lane, body):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, select_native_body_excerpt, select_native_full_document,
    )
    admit(lane, body=body)
    captured = capture(lane)
    catalog = build_native_body_catalog(captured.authority, captured.members[0], body)
    excerpts = ([select_native_full_document(catalog, body)] if len(catalog.sections) == 1 else
        [select_native_body_excerpt(catalog, body, row.section_id) for row in catalog.sections])
    assert "".join(row.text for row in excerpts) == body
    for excerpt in excerpts:
        section = excerpt.section
        assert body.encode()[section.byte_start:section.byte_end].decode() == excerpt.text
        assert "".join(body.splitlines(keepends=True)[section.line_start-1:section.line_end]) == excerpt.text
    assert "app_source_revision_id" not in catalog.model_dump()
    assert "assertion_id" not in catalog.model_dump()


@pytest.mark.parametrize("headings, labels", [
    (("# Arrival", "## Departure"), ["Source metadata", "Arrival", "Arrival › Departure"]),
    (("", ""), ["Source metadata", "Passage 1", "Passage 2"]),
])
def test_frontmatter_catalog_preserves_exact_coordinates_and_legacy_selector(lane, headings, labels):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, select_native_body_excerpt, select_native_full_document,
    )

    first, second = (heading + "\r\n" if heading else "" for heading in headings)
    body = (
        "---\r\nsource_class: observed_session_recap\r\n---\r\n\r\n"
        f"{first}Éphanna waited.\r\n\r\n{second}The party reunited.\r\n"
    )
    admit(lane, body=body)
    captured = capture(lane)
    legacy = build_native_body_catalog(captured.authority, captured.members[0], body)
    current = build_native_body_catalog(captured.authority, captured.members[0], body,
                                        selector_policy="markdown_sections_v2")
    assert any("source_class:" in section.label for section in legacy.sections)
    assert [section.label for section in current.sections] == labels
    assert legacy.catalog_sha256 != current.catalog_sha256
    for catalog in (legacy, current):
        assert select_native_full_document(catalog, body).text == body
        for section in catalog.sections:
            if catalog is current and section is current.sections[0]:
                with pytest.raises(ValueError, match="outside the selectable prose"):
                    select_native_body_excerpt(catalog, body, section.section_id)
                continue
            excerpt = select_native_body_excerpt(catalog, body, section.section_id)
            assert excerpt.selector_policy == catalog.selector_policy
            assert excerpt.text.encode() == body.encode()[section.byte_start:section.byte_end]


def test_recap_authority_selector_separates_planning_from_exact_played_prose(lane):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, is_corpus_metadata_section, select_native_body_excerpt,
    )

    body = (
        "---\r\nsource_class: observed_session_recap\r\n---\r\n\r\n"
        "# Arrival\r\nThe party arrives.\r\n\r\n"
        "# Looking Ahead: Plan the next scene\r\n\r\n"
        "**Recap:** Éphanna negotiated the agreement.\r\n\r\n"
        "The party recorded its terms.\r\n"
    )
    admit(lane, body=body)
    captured = capture(lane)
    member = captured.members[0].model_copy(update={"session_scope": 9})
    legacy, current = (build_native_body_catalog(captured.authority, member, body, selector_policy=policy)
                       for policy in ("markdown_sections_v2", "markdown_sections_v3"))
    assert legacy.sections[-1].label == "Looking Ahead: Plan the next scene"
    assert legacy.sections[-1].line_end == 12
    assert [row.label for row in current.sections] == [
        "Source metadata", "Arrival", "Looking Ahead: Plan the next scene", "Recap",
    ]
    assert is_corpus_metadata_section(current, current.sections[0])
    planned = select_native_body_excerpt(current, body, current.sections[-2].section_id)
    recap = select_native_body_excerpt(current, body, current.sections[-1].section_id)
    legacy_excerpt = select_native_body_excerpt(legacy, body, legacy.sections[-1].section_id)
    assert planned.planning_ranges.lines == ((8, 9),)
    assert not recap.planning_ranges.lines
    assert planned.text + recap.text == legacy_excerpt.text
    assert recap.text == "".join(body.splitlines(keepends=True)[9:])
    assert recap.text.encode() == body.encode()[recap.section.byte_start:recap.section.byte_end]


@pytest.mark.parametrize("body", [
    "---\nTorbin opened the door.\n---\nThe party reunited.\n",
    "Torbin opened the door.\nThe party reunited.\n",
])
def test_frontmatter_selector_keeps_prose_without_recap_metadata(lane, body):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, is_corpus_metadata_section, select_native_body_excerpt,
    )

    admit(lane, body=body)
    captured = capture(lane)
    catalog = build_native_body_catalog(captured.authority, captured.members[0], body,
                                        selector_policy="markdown_sections_v2")
    assert len(catalog.sections) > 1
    assert not any(is_corpus_metadata_section(catalog, row) for row in catalog.sections)
    assert "".join(select_native_body_excerpt(catalog, body, row.section_id).text
                   for row in catalog.sections) == body


def test_selected_body_excerpt_outside_original_evidence_interval_is_distinct(lane):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, select_native_body_excerpt,
    )
    body = "# Opening\n\nOriginal interval is only this heading.\n\n# Later\n\nThe party reunited.\n"
    admit(lane, body=body)
    captured = capture(lane)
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
    captured = capture(lane)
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

    # An unchecked typed copy can compare equal in Python despite different
    # canonical bytes (False == 0).
    altered = catalog.sections[0].model_copy(update={"char_start": False})
    forged = catalog.model_copy(update={"sections": (altered, *catalog.sections[1:])})
    changed = forged.model_dump(mode="json", exclude={"catalog_sha256"}, warnings=False)
    forged = forged.model_copy(update={"catalog_sha256": sha256(canonical(changed).encode()).hexdigest()})
    with pytest.raises(ValueError, match="catalog differs"):
        select_native_body_excerpt(forged, body, altered.section_id)


def test_changed_body_and_unknown_section_refuse(lane):
    from application_state.agent_conversation.native_corpus import (
        build_native_body_catalog, select_native_body_excerpt,
    )
    admit(lane)
    captured = capture(lane)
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
    captured = capture(lane)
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
    original = capture(lane, prepared=prepared)
    admit(lane, "unrelated", body="""# Different

A later unrelated document.
""")
    current = capture(lane)
    assert current.authority.acquisition_epoch > original.authority.acquisition_epoch
    head = lane.repo.get_head("world:test")
    assert read_native_corpus_member(authority=original.authority, member=original.members[0], principal=GM,
        prepared=prepared) == BODY
    assert lane.repo.get_head("world:test") == head


def test_selected_native_read_refuses_changed_world_binding_and_player_before_body_io(lane):
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import read_native_corpus_member
    admit(lane)
    original = capture(lane)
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
    original = capture(lane, prepared=prepared)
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
    bindings = []
    def resolve_identity(world):
        bindings.append(world)
        return lane.bound

    prepared = replace(prepared, resolve_identity=resolve_identity)
    for _ in range(18):
        assert owner.read_native_corpus_member(authority=original.authority,
            member=original.members[0], principal=GM, prepared=prepared) == BODY
    assert len(epochs) == 18 and closed == epochs
    assert bindings == ["managed"] * 36


def test_selected_read_keeps_unavailable_and_corrupt_source_failures(lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner
    admit(lane)
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    original = capture(lane, prepared=prepared)
    monkeypatch.setattr(owner, "open_admitted_native_text", lambda *args: SimpleNamespace(status="unavailable"))
    assert owner.read_native_corpus_member(authority=original.authority,
        member=original.members[0], principal=GM, prepared=prepared) is None
    monkeypatch.setattr(owner, "open_admitted_native_text", lambda *args: SimpleNamespace(
        status="available", source_artifact_id="foreign"))
    with pytest.raises(ValueError, match="original access proof"):
        owner.read_native_corpus_member(authority=original.authority,
            member=original.members[0], principal=GM, prepared=prepared)


@pytest.mark.parametrize("available", [True, False])
def test_selected_read_rejects_binding_drift_during_body_open(lane, monkeypatch, available):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner

    admit(lane)
    original = capture(lane)
    binding = lane.bound
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: binding)
    open_source = owner.open_admitted_native_text

    def open_and_rebind(*args):
        nonlocal binding
        result = open_source(*args) if available else SimpleNamespace(status="unavailable")
        binding = SimpleNamespace(**(vars(lane.bound) | {"binding_version": 2}))
        return result

    monkeypatch.setattr(owner, "open_admitted_native_text", open_and_rebind)
    with pytest.raises(ValueError, match="ownership changed during the selected read"):
        owner.read_native_corpus_member(authority=original.authority,
            member=original.members[0], principal=GM, prepared=prepared)


def test_recap_planning_ranges_use_full_body_before_clipping(lane):
    from application_state.agent_conversation.native_corpus import (
        NativeCorpusExcerptV1, build_native_body_catalog, select_native_body_excerpt,
        select_native_full_document,
    )
    body = "# Played\r\nÉphanna waited.\r\n## Looking Ahead\r\nA reward.\r\n### Next scene\r\nThe party returns.\r\n"
    admit(lane, body=body)
    captured = capture(lane)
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


def test_corpus_batches_provenance_for_verified_sources(lane, monkeypatch):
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
    requests = []

    def observe(view, *, artifact_ids, revision_ids):
        requests.append((tuple(artifact_ids), tuple(revision_ids)))
        return original(view, artifact_ids=artifact_ids, revision_ids=revision_ids)

    monkeypatch.setattr(view_type, "get_provenance_snapshot", observe)
    original_batch = owner.open_admitted_native_text_batch
    batches = []
    order = []

    def resolve(world_id):
        order.append(("binding", world_id))
        return lane.bound

    def observe_batch(access, ids):
        order.append(("Core open", len(ids)))
        batches.append(tuple(ids))
        return original_batch(access, ids)

    monkeypatch.setattr(owner, "open_admitted_native_text_batch", observe_batch)
    result = capture(lane, prepared=replace(prepared, resolve_identity=resolve))
    assert order == [("binding", "managed"), ("Core open", 2), ("binding", "managed")]
    assert batches == [tuple(r.bindings[0].evidence_ref_id for r in sorted(
        receipts, key=lambda receipt: (receipt.source_artifact_id, receipt.source_revision_id)))]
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

    def open_witness(access, evidence_ref_id):
        opened_ids.append(evidence_ref_id)
        if evidence_ref_id == first:
            return SimpleNamespace(status="unavailable")
        return original(access, evidence_ref_id)

    monkeypatch.setattr(owner, "open_admitted_native_text_batch",
        lambda access, ids: tuple(open_witness(access, identity) for identity in ids))
    monkeypatch.setattr(owner, "open_admitted_native_text", open_witness)
    result = capture(lane)
    assert opened_ids == [first, second]
    assert [member.evidence_ref_id for member in result.members] == [second]
    assert result.unavailable_source_count == 0


def test_corpus_rejects_missing_batched_provenance(lane, monkeypatch):
    admit(lane)
    prepared = prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    monkeypatch.setattr(type(prepared.access.source_view), "get_provenance_snapshot",
        lambda *args, **kwargs: SimpleNamespace(get_artifact=lambda _: None, get_revision=lambda _: None))
    with pytest.raises(ValueError, match="Authorized native corpus provenance is unavailable"):
        capture(lane, prepared=prepared)


def test_default_source_context_caches_only_immutable_revision_and_refreshes_access(lane, monkeypatch):
    from dungeonmind.application.vnext.native_source_access import NativeParsedRevisionCache
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner
    receipt = admit(lane)
    factories, resolutions = [], []
    def repository(*, read_only=False):
        factories.append(read_only)
        assert not read_only
        return lane.repo
    monkeypatch.setattr(owner, 'turn_source_repository', repository)
    monkeypatch.setattr(owner, 'turn_parsed_revision_cache', NativeParsedRevisionCache())
    def resolve(world):
        resolutions.append(world)
        return lane.bound
    first_principal = SimpleNamespace(role='gm', managed_world_id='managed')
    next_principal = SimpleNamespace(role='gm', managed_world_id='managed')
    first = owner.prepare_native_source_context(managed_world_id='managed',
        principal=first_principal, resolve_identity=resolve)
    second = owner.prepare_native_source_context(managed_world_id='managed',
        principal=next_principal, resolve_identity=resolve)
    assert first.access.parsed is second.access.parsed
    assert first.access.source_view is not second.access.source_view
    assert first.access is not second.access
    assert first.principal is first_principal and second.principal is next_principal
    assert factories == [False, False] and resolutions == ['managed'] * 4
    evidence = receipt.bindings[0].evidence_ref_id
    assert owner.open_native_corpus_member(second, evidence) is not None
    lane.repo.withdraw_native_source(space_id=lane.bound.native_world_id,
        source_artifact_id=receipt.source_artifact_id, source_revision_id=receipt.source_revision_id)
    withdrawn = owner.prepare_native_source_context(managed_world_id='managed',
        principal=next_principal, resolve_identity=resolve)
    assert withdrawn.access.parsed is second.access.parsed
    assert withdrawn.authority.acquisition_epoch > second.authority.acquisition_epoch
    assert owner.open_native_corpus_member(withdrawn, evidence) is None
    admit(lane, 'later')
    latest = owner.prepare_native_source_context(managed_world_id='managed',
        principal=next_principal, resolve_identity=resolve)
    assert latest.authority.revision_id != first.authority.revision_id
    assert latest.access.parsed is not first.access.parsed
    before = (len(factories), len(resolutions))
    for principal in (SimpleNamespace(role='player', managed_world_id='managed'),
                      SimpleNamespace(role='gm', managed_world_id='foreign')):
        with pytest.raises(ValueError):
            owner.prepare_native_source_context(managed_world_id='managed',
                principal=principal, resolve_identity=resolve)
    assert before == (len(factories), len(resolutions))
    with pytest.raises(ValueError, match='ownership differs'):
        owner.prepare_native_source_context(managed_world_id='managed', principal=next_principal,
            resolve_identity=lambda _: SimpleNamespace(managed_world_id='foreign'))
    assert len(factories) == before[0]


def test_verified_geometry_is_reused_without_reusing_source_authority(lane, monkeypatch):
    from application_state.agent_conversation import native_corpus, native_source_catalog

    body = "# Cached geometry fixture\r\n\r\nÉphanna waited here.\r\n"
    admit(lane, body=body)
    captured = capture(lane)
    authority, member = captured.authority, captured.members[0]
    original = native_source_catalog.section_catalog
    selections = []

    def select(*args, **kwargs):
        selections.append(kwargs["selector_policy"])
        return original(*args, **kwargs)

    monkeypatch.setattr(native_source_catalog, "section_catalog", select)
    build = native_corpus.build_native_body_catalog
    cold = build(authority, member, body)
    assert build(authority, member, body).model_dump_json() == cold.model_dump_json()

    fresh = build(authority.model_copy(update={"acquisition_epoch": authority.acquisition_epoch + 1}),
        member, body)
    assert fresh.sections == cold.sections
    assert fresh.catalog_sha256 != cold.catalog_sha256
    build(authority, member, body, selector_policy="markdown_sections_v2")
    assert selections == ["markdown_sections_v1", "markdown_sections_v2"]

    with pytest.raises(ValueError, match="differs from its source revision"):
        build(authority, member, body + "tampered")


def test_discovery_term_counts_reuse_exact_section_statistics(lane):
    from application_state.agent_conversation import native_corpus

    body = "# Évidence\r\n\r\nÉphanna waited. ÉPHANNA stayed.\r\n"
    admit(lane, body=body)
    captured = capture(lane)
    authority, member = captured.authority, captured.members[0]
    catalog = native_corpus.build_native_body_catalog(authority, member, body)
    cold = native_corpus._verified_catalog_term_counts(catalog, body)
    section, counts, total = cold[0]
    assert section == catalog.sections[0]
    assert counts == {"évidence": 1, "éphanna": 2, "waited": 1, "stayed": 1}
    assert total == 5
    current = native_corpus.build_native_body_catalog(
        authority.model_copy(update={"acquisition_epoch": authority.acquisition_epoch + 1}),
        member, body,
    )
    assert native_corpus._verified_catalog_term_counts(current, body) is cold
    with pytest.raises(TypeError):
        counts["éphanna"] = 99
