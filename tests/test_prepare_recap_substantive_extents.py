"""Backfill exercises real Core memory publication without a database or provider."""
from datetime import UTC, datetime
from hashlib import sha256
from types import SimpleNamespace

import pytest
from dungeonmind.application.vnext import (
    initialize_empty_knowledge_space, open_admitted_native_text,
    publish_native_source_evidence_extension, publish_native_text_source_evidence,
)
from dungeonmind.contracts.vnext.native_source import NativeSourceEvidenceExtensionV1, NativeTextSourceAdmissionV1
from dungeonmind.infrastructure.memory.vnext_sources import InMemoryNativeSourceEvidenceRepository
from graph_memory.vnext.domain_runtime import GM_LABEL, dungeonbuddy_world_domain_contract, dungeonbuddy_dnd5e_custom_predicate_profile
from scripts import prepare_recap_substantive_extents as backfill

NOW = datetime(2026, 11, 20, tzinfo=UTC)
SPACE = 'world:extent-test'
BODY = '---\ntitle: Épisode\n---\n\nThe party met a dragon.\n'
RAW = BODY.encode()


@pytest.fixture
def lane(monkeypatch, request):
    mode = getattr(request, 'param', None)
    bounded = mode in ('bounded', 'multi', 'adjacent', 'section-tail', 'section-tail-normal', 'section-tail-conflict')
    legacy = mode in ('legacy-crlf', 'legacy-no-final-break', 'legacy-tag-conflict')
    body = ('---\ntitle: Épisode\n---\n\n' + 'The party ' + 'journeyed ' * 600 + '\n') if bounded else BODY
    if mode == 'multi':
        paragraph = 'x' * 600 + '\n\n'
        body = '---\ntitle: Épisode\n---\n\n# First\n' + paragraph * 35 + '# Second\n' + paragraph * 35
    if mode == 'adjacent':
        paragraph = 'A' * 300 + '. ' + 'B' * 300 + '.\n\n'
        body = '---\ntitle: Épisode\n---\n\nThe party began.\n\n' + paragraph * 8
    if mode in ('section-tail', 'section-tail-normal', 'section-tail-conflict'):
        body = '---\ntitle: Épisode\n---\n\n# First\n' + ('The party ' + 'x' * 820 + '\n\n') * 6 + '# Second\nEnd.\n'
    if legacy:
        body = '---\r\ntitle: Épisode\r\n---\r\n\r\n# First\r\nThe party met a dragon.\r\n# Second\r\nThey followed Élise.'
        if mode != 'legacy-no-final-break':
            body += '\r\n'
    raw = body.encode()
    repo = InMemoryNativeSourceEvidenceRepository()
    domain, profile = dungeonbuddy_world_domain_contract(), dungeonbuddy_dnd5e_custom_predicate_profile()
    genesis = initialize_empty_knowledge_space(repository=repo, space_id=SPACE, initialization_id='genesis',
        created_at=NOW, domain_contract=domain, semantic_profile=profile)
    def span(ref, start, end):
        return dict(client_ref=ref, evidence_role='context', start_byte=start, end_byte=end,
                    expected_slice_sha256=sha256(raw[start:end]).hexdigest())
    content_start = raw.index(b'# First') if mode in ('multi', 'section-tail', 'section-tail-normal', 'section-tail-conflict') or legacy else raw.index(b'The party')
    root = publish_native_text_source_evidence(repository=repo, domain_contract=domain, semantic_profile=profile,
        request=NativeTextSourceAdmissionV1(space_id=SPACE, admission_id='recap-root',
            expected_parent_revision_id=genesis.published_revision_id, created_at=NOW, body_text=body,
            expected_body_sha256=sha256(raw).hexdigest(), source_classification='dungeonbuddy.source:session_recap',
            authority='primary', visibility={'kind':'labels_any','labels':[GM_LABEL]},
            origin={'namespace':'dungeonbuddy.app-recap-source.v1','object_id':'recap','revision_id':'1'},
            spans=[span('original-section', 0, content_start)]))
    tags = {'domain_metadata': [dict(schema_term='dungeonbuddy.domain_metadata:world_context_v1',
        payload={'context_type': 'recap_passage', 'planned': False})]} if bounded else {}
    content_spans = ([span('first', content_start, raw.index(b'# Second')) | tags,
                      span('second', raw.index(b'# Second'), len(raw)) | tags] if mode == 'multi' or legacy
                     else [span('content', content_start, len(raw)) | tags])
    if mode in ('section-tail-normal', 'section-tail-conflict'):
        start, sections = backfill.recap_publication_sections(body, len(raw))
        content_spans = [candidate.model_dump(mode='json') for candidate in
            backfill._recap_passage_spans(body, raw, sections, start)]
        if mode == 'section-tail-conflict':
            content_spans[-2]['domain_metadata'][0]['payload']['planned'] = True
    if mode == 'legacy-tag-conflict':
        content_spans[0]['domain_metadata'] = [dict(schema_term='dungeonbuddy.domain_metadata:world_context_v1',
            payload={'context_type': 'recap_passage', 'planned': True})]
    prior = publish_native_source_evidence_extension(repository=repo, domain_contract=domain, semantic_profile=profile,
        audience_labels=(GM_LABEL,), request=NativeSourceEvidenceExtensionV1(space_id=SPACE, extension_id='prior',
            original_admission_id=root.admission_id, source_artifact_id=root.source_artifact_id,
            source_revision_id=root.source_revision_id, expected_body_sha256=sha256(raw).hexdigest(),
            expected_parent_revision_id=repo.get_head(SPACE).head_revision_id,
            expected_source_authority_epoch=repo.open_native_source_view(SPACE).epoch, created_at=NOW,
            spans=[span('occupied', 0, 1), *content_spans]))
    view_type = type(repo.open_native_source_view(SPACE))
    def metadata(view, keys):
        result = []
        for artifact, revision, span_id in keys:
            stored = view.get_native_text_source(source_artifact_id=artifact, source_revision_id=revision, span_id=span_id)
            result.append(None if stored is None else SimpleNamespace(artifact=stored.source_artifact,
                revision=stored.source_revision, proof=stored.span_proof, body_size=len(stored.body_bytes),
                admission_id=root.admission_id))
        return result
    monkeypatch.setattr(view_type, 'get_native_span_metadata', metadata, raising=False)
    binding = {'native_world_id': SPACE, 'binding_version': 1}
    monkeypatch.setattr(backfill.native, 'binding', lambda _: binding)
    monkeypatch.setattr(backfill.native, 'descriptors', lambda *_: (domain, profile))
    return SimpleNamespace(repo=repo, root=root, prior=prior, binding=binding, raw=raw, mode=mode)


def test_backfill_preserves_proofs_and_is_idempotent(lane):
    repo = lane.repo
    old_basis, old_access = backfill.native.access_context(repo, SPACE)
    old_source, = backfill.inspect_recaps(old_access)
    old_refs = set(old_source[0].evidence_ref_ids)
    old_open = open_admitted_native_text(old_access, lane.root.bindings[0].evidence_ref_id)
    proof = next(p for p in lane.prior.proofs if p.start_byte == RAW.index(b'The party'))
    old_passage = open_admitted_native_text(old_access, proof.evidence_ref_id)
    assert old_passage.status == 'available'
    selected = old_passage.body_text.encode()[proof.start_byte:proof.end_byte]
    assert selected == b'The party met a dragon.\n'
    assert sha256(selected).hexdigest() == proof.slice_sha256
    plan = backfill.prepare(repo, 'managed', lane.binding)
    assert plan['recaps'] == 1 and len(plan['items']) == 1
    item = plan['items'][0]
    assert item['admission_id'] == lane.root.admission_id
    assert item['span']['start_byte'] == 0 and item['span']['end_byte'] == 2
    assert item['span']['expected_slice_sha256'] == sha256(RAW[:2]).hexdigest()
    annotation = item['span']['domain_metadata'][0]['payload']
    assert annotation['substantive_start_byte'] == RAW.index(b'The party')
    assert annotation['body_bytes'] == len(RAW) and annotation['body_sha256'] == sha256(RAW).hexdigest()
    backfill.apply(plan, repo, repo)
    _, access = backfill.native.access_context(repo, SPACE)
    source, extent = next(backfill.inspect_recaps(access))
    assert extent == (len(RAW), RAW.index(b'The party'))
    assert set(source.evidence_ref_ids) - old_refs and old_refs <= set(source.evidence_ref_ids)
    assert source.source_artifact.source_artifact_id == lane.root.source_artifact_id
    assert source.source_revision.source_revision_id == lane.root.source_revision_id
    assert open_admitted_native_text(access, lane.root.bindings[0].evidence_ref_id) == old_open
    assert open_admitted_native_text(access, proof.evidence_ref_id) == old_passage
    assert backfill.prepare(repo, 'managed', lane.binding)['items'] == []


def test_stale_plan_fails_before_write(lane, monkeypatch):
    plan = backfill.prepare(lane.repo, 'managed', lane.binding)
    plan['basis']['source_epoch'] -= 1
    monkeypatch.setattr(backfill, 'publish_native_source_evidence_extension', lambda **_: pytest.fail('stale plan wrote'))
    with pytest.raises(ValueError, match='authority changed'):
        backfill.apply(plan, lane.repo, lane.repo)


def test_legacy_helpers_exclude_extent_evidence(lane, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as corpus

    seen = []
    def capture(_access, refs, **_kwargs):
        seen.append(tuple(refs))
        return SimpleNamespace(passages=(None,) * len(refs), complete=False)
    monkeypatch.setattr(corpus, 'open_admitted_native_evidence_spans', capture)
    # The memory repository has no bounded term search. Inspect nominations
    # at the Core boundary and return a miss so no direct text can open.
    searched = []
    def search(_access, refs, tokens, **_kwargs):
        assert 'dragon' in tokens
        searched.append(tuple(refs))
        return SimpleNamespace(matches=(), complete=True)
    monkeypatch.setattr(corpus, 'search_admitted_native_spans', search)
    def exercise():
        seen.clear()
        _, access = backfill.native.access_context(lane.repo, SPACE)
        source, _ = next(backfill.inspect_recaps(access))
        fresh = SimpleNamespace(access=access, source_presentation={})
        corpus._capture_named_recap_passages(fresh, access, {('a', 'r'): source}, 'dragon')
        corpus._read_selected_passage(fresh, source, 'dragon')
        assert not seen
        return source, list(searched)
    source_before, before = exercise()
    # Direct lookup cannot charge a passage before backfill establishes bounds.
    assert before == [tuple(sorted(source_before.evidence_ref_ids))]
    searched.clear()
    backfill.apply(backfill.prepare(lane.repo, 'managed', lane.binding), lane.repo, lane.repo)
    source_after, after = exercise()
    metadata_ids = set(source_after.evidence_ref_ids) - set(source_before.evidence_ref_ids)
    assert len(metadata_ids) == 1
    assert after == before * 2
    assert not metadata_ids.intersection(searched[0])


def test_prepare_rejects_wrong_preexisting_extent(lane):
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import recap_extent_annotation

    repo = lane.repo
    domain, profile = backfill.native.descriptors(repo, SPACE, repo.get_head(SPACE).head_revision_id)
    publish_native_source_evidence_extension(repository=repo, domain_contract=domain, semantic_profile=profile,
        audience_labels=(GM_LABEL,), request=NativeSourceEvidenceExtensionV1(space_id=SPACE,
            extension_id='incorrect-extent', original_admission_id=lane.root.admission_id,
            source_artifact_id=lane.root.source_artifact_id, source_revision_id=lane.root.source_revision_id,
            expected_body_sha256=sha256(RAW).hexdigest(),
            expected_parent_revision_id=repo.get_head(SPACE).head_revision_id,
            expected_source_authority_epoch=repo.open_native_source_view(SPACE).epoch, created_at=NOW,
            spans=[dict(client_ref='wrong', evidence_role='context', start_byte=0, end_byte=2,
                expected_slice_sha256=sha256(RAW[:2]).hexdigest(),
                domain_metadata=[recap_extent_annotation(sha256(RAW).hexdigest(), len(RAW),
                    RAW.index(b'The party') + 1)])]))
    with pytest.raises(ValueError, match='extent'):
        backfill.prepare(repo, 'managed', lane.binding)


@pytest.mark.parametrize('lane', ['bounded', 'section-tail'], indirect=True)
def test_bounded_backfill_requires_extent_and_preserves_original(lane):
    repo, raw = lane.repo, lane.raw
    with pytest.raises(ValueError, match='requires verified recap extents'):
        backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    backfill.apply(backfill.prepare(repo, 'managed', lane.binding), repo, repo)
    _, before_access = backfill.native.access_context(repo, SPACE)
    before_source, _ = next(backfill.inspect_recaps(before_access))
    original = next(p for p in lane.prior.proofs if p.end_byte == len(raw))
    opened = open_admitted_native_text(before_access, original.evidence_ref_id)
    plan = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    item, = plan['items']
    assert item['digest'] == sha256(raw).hexdigest()
    assert len(item['spans']) >= 2
    for span in item['spans']:
        assert original.start_byte <= span['start_byte'] < span['end_byte'] <= original.end_byte
        assert span['end_byte'] - span['start_byte'] < original.end_byte - original.start_byte
        assert span['expected_slice_sha256'] == sha256(raw[span['start_byte']:span['end_byte']]).hexdigest()
    if lane.mode == 'section-tail':
        tail = item['spans'][-1]
        left, right = [span for span in item['spans'][:-1] if span['end_byte'] <= tail['end_byte']][-2:]
        assert (tail['start_byte'], tail['end_byte']) == (left['start_byte'], right['end_byte'])
        assert tail['end_byte'] == raw.index(b'# Second')
    backfill.apply(plan, repo, repo)
    _, after_access = backfill.native.access_context(repo, SPACE)
    after_source, _ = next(backfill.inspect_recaps(after_access))
    assert set(before_source.evidence_ref_ids) < set(after_source.evidence_ref_ids)
    assert open_admitted_native_text(after_access, original.evidence_ref_id) == opened
    assert original in repo.get_native_source_evidence_extension_receipt(SPACE, 'prior').proofs
    assert backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)['items'] == []


@pytest.mark.parametrize('lane', ['multi'], indirect=True)
def test_bounded_backfill_paginates_missing_proofs(lane):
    repo = lane.repo
    backfill.apply(backfill.prepare(repo, 'managed', lane.binding), repo, repo)
    originals = tuple(lane.prior.proofs)
    first = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    first_spans = first['items'][0]['spans']
    assert len(first_spans) == 64
    backfill.apply(first, repo, repo)
    second = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    second_spans = second['items'][0]['spans']
    assert second_spans and second_spans[0]['start_byte'] >= first_spans[-1]['end_byte']
    for span in first_spans + second_spans:
        assert span['expected_slice_sha256'] == sha256(lane.raw[span['start_byte']:span['end_byte']]).hexdigest()
    backfill.apply(second, repo, repo)
    assert backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)['items'] == []
    assert tuple(repo.get_native_source_evidence_extension_receipt(SPACE, 'prior').proofs) == originals


@pytest.mark.parametrize('lane', ['adjacent'], indirect=True)
def test_adjacent_backfill_requires_exact_published_parent_and_is_idempotent(lane):
    from scripts.prepare_published_recap_terms import published_pins

    repo = lane.repo
    backfill.apply(backfill.prepare(repo, 'managed', lane.binding), repo, repo)
    assert backfill.prepare(repo, 'managed', lane.binding, adjacent_passages=True)['items'] == []
    backfill.apply(backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True), repo, repo)
    _, access = backfill.native.access_context(repo, SPACE)
    primary_pins, = published_pins(access)
    parents = {(pin.start_byte, pin.end_byte) for pin in primary_pins}
    plan = backfill.prepare(repo, 'managed', lane.binding, adjacent_passages=True)
    spans = plan['items'][0]['spans']
    assert spans
    for span in spans:
        tag = span['domain_metadata'][0]['payload']
        assert (tag['parent_start_byte'], tag['parent_end_byte']) in parents
        assert span['expected_slice_sha256'] == sha256(lane.raw[span['start_byte']:span['end_byte']]).hexdigest()
    backfill.apply(plan, repo, repo)
    _, access = backfill.native.access_context(repo, SPACE)
    pins, = published_pins(access)
    assert len(pins) == len(primary_pins) + len(spans)
    assert backfill.prepare(repo, 'managed', lane.binding, adjacent_passages=True)['items'] == []


@pytest.mark.parametrize(('lane', 'published', 'unresolved'), [
    ('legacy-crlf', 2, 0), ('legacy-no-final-break', 1, 1),
], indirect=['lane'])
def test_publish_searchable_passages_for_equal_untagged_intervals(lane, published, unresolved):
    from scripts.prepare_published_recap_terms import published_pins

    repo = lane.repo
    backfill.apply(backfill.prepare(repo, 'managed', lane.binding), repo, repo)
    _, before = backfill.native.access_context(repo, SPACE)
    assert list(published_pins(before)) == []
    originals = tuple(repo.get_native_source_evidence_extension_receipt(SPACE, 'prior').proofs)
    plan = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    assert plan['unresolved_registered_passages'] == unresolved
    spans = plan['items'][0]['spans']
    assert len(spans) == published
    for span, original in zip(spans, originals[1:1 + published], strict=True):
        assert span['start_byte'] == original.start_byte
        assert span['end_byte'] == original.end_byte - 2
        assert span['expected_slice_sha256'] == sha256(
            lane.raw[span['start_byte']:span['end_byte']],
        ).hexdigest()
        assert span['domain_metadata'][0]['payload'] == {'context_type': 'recap_passage', 'planned': False}
    backfill.apply(plan, repo, repo)
    _, after = backfill.native.access_context(repo, SPACE)
    assert tuple(repo.get_native_source_evidence_extension_receipt(SPACE, 'prior').proofs) == originals
    pins, = published_pins(after)
    assert len(pins) == published
    for pin in pins:
        reopened = open_admitted_native_text(after, pin.evidence_ref_id)
        assert reopened.status == 'available'
        assert (reopened.span_start_byte, reopened.span_end_byte, reopened.span_sha256) == (
            pin.start_byte, pin.end_byte, pin.slice_sha256,
        )
    remaining = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    assert remaining['items'] == [] and remaining['unresolved_registered_passages'] == unresolved


@pytest.mark.parametrize('lane', ['legacy-tag-conflict', 'legacy-crlf'], indirect=True)
def test_bounded_backfill_reports_non_equivalent_searchable_passage(lane, monkeypatch):
    repo, raw = lane.repo, lane.raw
    if lane.mode == 'legacy-crlf':
        # An already registered shorter passage without a boolean planning
        # value does not replace the original's classified geometry.
        domain, profile = backfill.native.descriptors(repo, SPACE, repo.get_head(SPACE).head_revision_id)
        start, end = raw.index(b'# First'), raw.index(b'# Second') - 2
        publish_native_source_evidence_extension(repository=repo, domain_contract=domain, semantic_profile=profile,
            audience_labels=(GM_LABEL,), request=NativeSourceEvidenceExtensionV1(space_id=SPACE,
                extension_id='shortened-unknown-planning', original_admission_id=lane.root.admission_id,
                source_artifact_id=lane.root.source_artifact_id, source_revision_id=lane.root.source_revision_id,
                expected_body_sha256=sha256(raw).hexdigest(),
                expected_parent_revision_id=repo.get_head(SPACE).head_revision_id,
                expected_source_authority_epoch=repo.open_native_source_view(SPACE).epoch, created_at=NOW,
                spans=[dict(client_ref='unknown', evidence_role='context', start_byte=start, end_byte=end,
                    expected_slice_sha256=sha256(raw[start:end]).hexdigest(), domain_metadata=[dict(
                        schema_term='dungeonbuddy.domain_metadata:world_context_v1',
                        payload={'context_type': 'recap_passage'},
                    )])]))
    backfill.apply(backfill.prepare(repo, 'managed', lane.binding), repo, repo)
    plan = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    assert plan['unresolved_registered_passages'] == 1
    with monkeypatch.context() as capped:
        capped.setattr(backfill, 'MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS', plan['published_passages'])
        deferred = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
        assert deferred['items'] == [] and deferred['unresolved_registered_passages'] == 1
    replacement, = plan['items'][0]['spans']
    assert replacement['start_byte'] == raw.index(b'# Second')
    backfill.apply(plan, repo, repo)
    remaining = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    assert remaining['items'] == [] and remaining['unresolved_registered_passages'] == 1


def _normal_publisher_add_adjacent(lane):
    """Add one indexed adjacent proof so capacity counts more than primary pins."""
    repo, raw = lane.repo, lane.raw
    domain, profile = backfill.native.descriptors(repo, SPACE, repo.get_head(SPACE).head_revision_id)
    start = raw.index(b'# Second')
    end = start + len(b'# Second')
    publish_native_source_evidence_extension(repository=repo, domain_contract=domain, semantic_profile=profile,
        audience_labels=(GM_LABEL,), request=NativeSourceEvidenceExtensionV1(space_id=SPACE,
            extension_id='existing-adjacent', original_admission_id=lane.root.admission_id,
            source_artifact_id=lane.root.source_artifact_id, source_revision_id=lane.root.source_revision_id,
            expected_body_sha256=sha256(raw).hexdigest(),
            expected_parent_revision_id=repo.get_head(SPACE).head_revision_id,
            expected_source_authority_epoch=repo.open_native_source_view(SPACE).epoch, created_at=NOW,
            spans=[dict(client_ref='existing-adjacent', evidence_role='context', start_byte=start,
                end_byte=end, expected_slice_sha256=sha256(raw[start:end]).hexdigest(),
                domain_metadata=[dict(schema_term='dungeonbuddy.domain_metadata:world_context_v1',
                    payload={'context_type': backfill.ADJACENT_RECAP_PASSAGE, 'planned': False})])]))


@pytest.mark.parametrize('lane', ['section-tail-normal'], indirect=True)
def test_bounded_repair_publishes_tail_for_existing_bounded_children(lane):
    repo, raw = lane.repo, lane.raw
    backfill.apply(backfill.prepare(repo, 'managed', lane.binding), repo, repo)
    plan = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    item, = plan['items']
    tail, = item['spans']
    assert tail['domain_metadata'][0]['payload']['context_type'] == backfill.SECTION_TAIL_RECAP_PASSAGE
    assert tail['end_byte'] == raw.index(b'# Second')
    backfill.apply(plan, repo, repo)
    _, access = backfill.native.access_context(repo, SPACE)
    from scripts.prepare_published_recap_terms import published_pins
    pins, = published_pins(access)
    matching = [pin for pin in pins if pin.start_byte == tail['start_byte'] and pin.end_byte == tail['end_byte']]
    proof, = matching
    reopened = open_admitted_native_text(access, proof.evidence_ref_id)
    assert reopened.status == 'available' and reopened.span_sha256 == tail['expected_slice_sha256']
    assert backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)['items'] == []


@pytest.mark.parametrize('lane', ['section-tail-normal'], indirect=True)
def test_bounded_repair_counts_adjacent_pin_at_index_capacity(lane, monkeypatch):
    repo = lane.repo
    backfill.apply(backfill.prepare(repo, 'managed', lane.binding), repo, repo)
    _normal_publisher_add_adjacent(lane)
    _, access = backfill.native.access_context(repo, SPACE)
    from scripts.prepare_published_recap_terms import published_pins
    pins, = published_pins(access)
    assert len(backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)['items']) == 1
    monkeypatch.setattr(backfill, 'MAX_NATIVE_TEXT_PASSAGE_BATCH_SPANS', len(pins))
    plan = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    assert plan['items'] == []


@pytest.mark.parametrize('lane', ['section-tail-conflict'], indirect=True)
def test_bounded_repair_rejects_children_with_mismatched_planning(lane):
    repo = lane.repo
    backfill.apply(backfill.prepare(repo, 'managed', lane.binding), repo, repo)
    plan = backfill.prepare(repo, 'managed', lane.binding, bounded_passages=True)
    assert all(span['domain_metadata'][0]['payload']['context_type'] != backfill.SECTION_TAIL_RECAP_PASSAGE
        for item in plan['items'] for span in item['spans'])
