"""Direct source choices reuse Core admission and native body writer/citation owners."""
import asyncio
from contextlib import ExitStack
from types import SimpleNamespace
from uuid import uuid4

import pytest
from dungeonmind.application.vnext import list_admitted_native_text_sources
from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
from application_state.agent_conversation.native_corpus import (
    NativeDirectSourceAuthorizedV1, NativeDirectSourceObservedV1,
    NativeBodySearchAuthorizedV1, acquired_body_catalogs,
    validate_native_body_events, native_body_handle, native_direct_source_handle,
)
from tests.test_native_corpus_source_access import lane as lane, admit, GM, BODY


def install_recap_passage_reader(monkeypatch, view_type, requested):
    from tests.test_native_plan_assertions import install_passage_reader
    install_passage_reader(monkeypatch, view_type, requested)
    batch = view_type.read_native_evidence_spans
    def read_passages(view, keys, *, allow, transfer_waves, reserve_transfer=None):
        assert transfer_waves in (1, 4)
        # The memory fixture loads verified source records to simulate bounded reads.
        return batch(view, keys, allow=allow, transfer_waves=4, reserve_transfer=reserve_transfer)
    monkeypatch.setattr(view_type, 'read_native_evidence_spans', read_passages)
    def reopen(view, pin, *, allow):
        from dungeonmind.application.vnext.ports import StoredNativeTextSpan
        source = view.get_native_text_source(source_artifact_id=pin.source_artifact_id,
            source_revision_id=pin.source_revision_id, span_id=pin.span_id)
        if source is None or not allow(source.source_artifact, source.source_revision):
            return None
        return StoredNativeTextSpan(source.source_revision.content_sha256,
            source.body_bytes[pin.start_byte:pin.end_byte], source.span_proof,
            source.authority_epoch, len(source.body_bytes))
    monkeypatch.setattr(view_type, 'get_native_text_span', reopen, raising=False)


@pytest.mark.parametrize('condition,expected', [
    ('pending-exact-section', 'adjacent'),
    ('no-pending-section', 'cached'),
    ('different-pending-section', 'cached'),
    ('no-novel-term', 'cached'),
    ('overlap', 'cached'),
    ('gap', 'cached'),
    ('earlier-prefix', 'adjacent'),
    ('mostly-covered-prefix', 'cached'),
    ('unavailable-prefix', 'cached'),
    ('cap', 'cached'),
    ('unavailable-alternative', 'cached'),
    ('stale-cache', 'cached'),
    ('uncached-equal-terms', 'adjacent'),
    ('uncached-different-terms', 'cached'),
    ('uncached-stale-neighbor', 'cached'),
    ('uncached-no-selected-neighbor', 'cached'),
    ('uncached-overlap', 'cached'),
    ('uncached-cap', 'cached'),
    ('uncached-unavailable', 'cached'),
    ('uncached-failed-open-exhausts-budget', None),
])
def test_direct_recap_only_trades_a_winner_with_a_pending_exact_section(monkeypatch, condition, expected):
    from dungeonmind.contracts.vnext.native_source import NativeTextSpanPin

    artifact = SimpleNamespace(source_artifact_id='artifact', source_classification='dungeonbuddy.source:session_recap')
    revision = SimpleNamespace(source_revision_id='revision', content_sha256='a' * 64)
    authority = object()
    fresh = SimpleNamespace(access=object(), authority=authority, source_presentation={})
    budget = core.NativeRecapTransferBudget(lambda: None)
    budget._extents = {('artifact', 'revision'): (revision.content_sha256, 6500, 0)}

    def pin(ref, start, end):
        return NativeTextSpanPin(evidence_ref_id=ref, span_id='span-' + ref, source_artifact_id='artifact',
            source_revision_id='revision', content_sha256=revision.content_sha256,
            start_byte=start, end_byte=end, slice_sha256='b' * 64)

    cached, peer = pin('cached', 250, 1188), pin('peer', 1900, 2450)
    adjacent_start = {
        'overlap': 2449, 'uncached-overlap': 2449, 'gap': 2451, 'earlier-prefix': 1450,
        'mostly-covered-prefix': 1520, 'unavailable-prefix': 1450,
    }.get(condition, 2450)
    adjacent = pin('adjacent', adjacent_start, adjacent_start + 834)
    pins = {p.evidence_ref_id: p for p in (cached, peer, adjacent)}
    source = SimpleNamespace(source_artifact=artifact, source_revision=revision, evidence_ref_ids=tuple(pins))
    uncached = condition.startswith('uncached-')
    for p in ((peer,) if uncached and condition != 'uncached-cap' else (cached, peer)):
        assert budget.reserve(artifact, revision, p, 6500)
    if condition in ('cap', 'uncached-cap', 'uncached-failed-open-exhausts-budget'):
        assert budget.reserve(artifact, revision, pin('prior', 4500, 6350), 6500)
    captured = {p.evidence_ref_id: (SimpleNamespace(span_pin=p, source=SimpleNamespace(proof_epoch=1),
        catalog_sha256=p.evidence_ref_id, sections=(SimpleNamespace(section_id=p.span_id),),
        body_bytes=6500, authority=object() if condition in ('stale-cache', 'uncached-stale-neighbor') else authority), '')
        for p in ((peer,) if uncached else (cached, peer))}
    shared_term = condition in ('no-novel-term', 'earlier-prefix', 'mostly-covered-prefix', 'unavailable-prefix')
    hits = {'cached': ('gate', 'wall'), 'peer': ('river',),
            'adjacent': ('gate',) if shared_term else ('signal',)}
    if uncached:
        hits['adjacent'] = ('gate', 'signal') if condition == 'uncached-different-terms' else hits['cached']
    calls = []

    def search(_access, refs, tokens, *, max_matches):
        calls.append('terms')
        assert set(tokens) >= set(term for match in hits.values() for term in match)
        return SimpleNamespace(matches=tuple(SimpleNamespace(pin=pins[ref], matched_terms=hits[ref]) for ref in refs))

    def open_passage(_access, refs, *, reserve_transfer):
        ref, = refs
        calls.append(ref)
        p = pins[ref]
        if ref == 'adjacent' and condition in ('unavailable-alternative', 'unavailable-prefix', 'uncached-unavailable'):
            return SimpleNamespace(passages=(None,))
        assert reserve_transfer(artifact, revision, p, 6500)
        if ref == 'adjacent' and condition == 'uncached-failed-open-exhausts-budget':
            return SimpleNamespace(passages=(None,))
        return SimpleNamespace(passages=(SimpleNamespace(pin=p),))

    monkeypatch.setattr(core, '_recap_context_types', lambda *_: {'recap_passage'})
    monkeypatch.setattr(core, 'search_admitted_native_spans', search)
    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_passage)
    monkeypatch.setattr(core, '_registered_recap_passage', lambda _fresh, _source, passage: passage.pin.evidence_ref_id)

    selected = peer if uncached or condition == 'different-pending-section' else cached
    if condition == 'uncached-no-selected-neighbor':
        selected = cached
    pending = () if condition == 'no-pending-section' else (
        native_body_handle(selected.evidence_ref_id, selected.span_id),
    )
    assert core._read_recap_passage(fresh, source, 'what happened at the gate wall river signal?',
        reserve_transfer=budget, captured_passages=captured, pending_section_handles=pending) == expected
    if condition in ('pending-exact-section', 'unavailable-alternative', 'earlier-prefix', 'unavailable-prefix',
                     'uncached-equal-terms', 'uncached-failed-open-exhausts-budget'):
        assert calls == ['terms', 'adjacent']
    elif condition == 'uncached-unavailable':
        assert calls == ['terms', 'adjacent', 'cached']
    elif uncached or condition == 'stale-cache':
        assert calls == ['terms', 'cached']
    else:
        assert calls == ['terms']


@pytest.mark.parametrize('condition, expected_opens, expected', [
    ('disjoint', ['disjoint'], 'disjoint'),
    ('touching-only', ['incumbent'], 'incumbent'),
    ('overlapping-alternative', ['incumbent'], 'incumbent'),
    ('fewer-matches', ['incumbent'], 'incumbent'),
    ('unavailable', ['disjoint', 'incumbent'], 'incumbent'),
    ('unavailable-and-charged', ['disjoint'], None),
])
def test_direct_recap_prefers_disjoint_text_at_equal_literal_match_count(
    monkeypatch, condition, expected_opens, expected,
):
    key = ('artifact', 'revision', 'digest')
    artifact = SimpleNamespace(source_artifact_id=key[0], source_classification='dungeonbuddy.source:session_recap')
    revision = SimpleNamespace(source_revision_id=key[1], content_sha256=key[2])
    budget = core.NativeRecapTransferBudget(lambda: None)
    budget._extents[key[:2]] = (key[2], 6500, 0)

    def pin(ref, start, end):
        return SimpleNamespace(evidence_ref_id=ref, source_artifact_id=key[0], source_revision_id=key[1],
            content_sha256=key[2], start_byte=start, end_byte=end)

    prior_start = 900 if condition == 'touching-only' else 800
    assert budget.reserve(artifact, revision, pin('prior', prior_start, 1100), 6500)
    if condition == 'overlapping-alternative':
        assert budget.reserve(artifact, revision, pin('overlap', 1500, 1620), 6500)
    if condition == 'unavailable-and-charged':
        assert budget.reserve(artifact, revision, pin('spent', 2800, 5550), 6500)
    incumbent, alternative = pin('incumbent', 100, 900), pin('disjoint', 1600, 1960)
    pins = {p.evidence_ref_id: p for p in (incumbent, alternative)}
    source = SimpleNamespace(source_artifact=artifact, source_revision=revision, evidence_ref_ids=tuple(pins))
    fresh = SimpleNamespace(access=object(), source_presentation={})
    term_calls, opened = [], []

    def search(_access, refs, tokens, *, max_matches):
        term_calls.append(tuple(refs))
        alternative_terms = ('bell',) if condition == 'fewer-matches' else ('tower', 'bell')
        return SimpleNamespace(matches=(
            SimpleNamespace(pin=incumbent, matched_terms=('tower', 'river')),
            SimpleNamespace(pin=alternative, matched_terms=alternative_terms),
        ))

    def open_passage(_access, refs, *, reserve_transfer):
        ref, = refs
        opened.append(ref)
        if ref == 'disjoint' and condition == 'unavailable':
            return SimpleNamespace(passages=(None,))
        assert reserve_transfer(artifact, revision, pins[ref], 6500)
        if ref == 'disjoint' and condition == 'unavailable-and-charged':
            return SimpleNamespace(passages=(None,))
        return SimpleNamespace(passages=(SimpleNamespace(pin=pins[ref]),))

    monkeypatch.setattr(core, '_recap_context_types', lambda *_: {'recap_passage'})
    monkeypatch.setattr(core, 'search_admitted_native_spans', search)
    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_passage)
    monkeypatch.setattr(core, '_registered_recap_passage', lambda _fresh, _source, passage: passage.pin.evidence_ref_id)

    assert core._read_recap_passage(fresh, source, 'tower river bell', reserve_transfer=budget) == expected
    assert len(term_calls) == 1 and opened == expected_opens


@pytest.mark.parametrize('mode', ['fallback', 'no-pending', 'parent-fits', 'geometry-mismatch'])
def test_direct_adjacent_passage_uses_only_a_budget_refused_nomination(monkeypatch, mode):
    from dungeonmind.contracts.vnext.native_source import NativeTextSpanPin

    artifact = SimpleNamespace(source_artifact_id='artifact', source_classification='dungeonbuddy.source:session_recap')
    revision = SimpleNamespace(source_revision_id='revision', content_sha256='a' * 64)
    authority = object()
    fresh = SimpleNamespace(access=object(), authority=authority, source_presentation={})
    budget = core.NativeRecapTransferBudget(lambda: None)
    budget._extents = {('artifact', 'revision'): (revision.content_sha256, 6500, 0)}

    def pin(ref, start, end):
        return NativeTextSpanPin(evidence_ref_id=ref, span_id='span-' + ref, source_artifact_id='artifact',
            source_revision_id='revision', content_sha256=revision.content_sha256,
            start_byte=start, end_byte=end, slice_sha256='b' * 64)

    cached, allocated = pin('cached', 250, 650), pin('graph', 2584, 2800)
    parent, shorter = pin('parent', 2000, 2584), pin('shorter', 2097, 2635)
    tail = pin('tail', 3100, 5950 if mode == 'parent-fits' else 6067)
    for record in (cached, allocated, tail):
        assert budget.reserve(artifact, revision, record, 6500)
    source = SimpleNamespace(source_artifact=artifact, source_revision=revision,
                             evidence_ref_ids=('shorter', 'parent', 'cached'))
    catalog = SimpleNamespace(span_pin=cached, source=SimpleNamespace(proof_epoch=1),
        catalog_sha256='cached-catalog', sections=(SimpleNamespace(section_id=cached.span_id),),
        body_bytes=6500, authority=authority)
    captured = {'cached': (catalog, '')}
    pending = () if mode == 'no-pending' else (native_body_handle(catalog.catalog_sha256, cached.span_id),)
    records = {p.evidence_ref_id: p for p in (cached, parent, shorter)}
    calls = []

    def search(_access, refs, tokens, *, max_matches):
        calls.append(tuple(refs))
        return SimpleNamespace(matches=tuple(SimpleNamespace(
            pin=records[ref], matched_terms=('gate', 'wall') if ref == 'cached' else ('gate',),
        ) for ref in refs))

    def open_span(_access, refs, *, reserve_transfer):
        ref, = refs
        calls.append(ref)
        proof = records[ref]
        assert reserve_transfer(artifact, revision, proof, 6500)
        return SimpleNamespace(passages=(SimpleNamespace(pin=proof),))

    monkeypatch.setattr(core, '_recap_context_types', lambda _, ref: {
        core.ADJACENT_RECAP_PASSAGE if ref == 'shorter' else 'recap_passage'})
    monkeypatch.setattr(core, '_recap_annotations', lambda *_: ({
        'context_type': core.ADJACENT_RECAP_PASSAGE,
        'parent_start_byte': parent.start_byte, 'parent_end_byte': parent.end_byte,
        'start_byte': shorter.start_byte, 'end_byte': shorter.end_byte + (mode == 'geometry-mismatch'),
    },))
    monkeypatch.setattr(core, 'search_admitted_native_spans', search)
    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_span)
    monkeypatch.setattr(core, '_registered_recap_passage', lambda _fresh, _source, passage: passage.pin.evidence_ref_id)

    def read():
        return core._read_recap_passage(fresh, source, 'what happened at the gate wall?',
            reserve_transfer=budget, captured_passages=captured, pending_section_handles=pending)

    if mode == 'geometry-mismatch':
        with pytest.raises(ValueError, match='differs from its published geometry'):
            read()
        assert calls == [('cached', 'parent'), ('shorter',)]
    elif mode == 'fallback':
        assert read() == 'shorter'
        assert calls == [('cached', 'parent'), ('shorter',), 'shorter']
    else:
        assert read() == 'cached'
        assert calls == [('cached', 'parent')]


@pytest.mark.parametrize('scan', ['complete', 'incomplete', 'short', 'wrong-graph', 'wrong-epoch', 'unmarked'])
def test_direct_recap_no_literal_match_requires_complete_marked_primary_scan(lane, monkeypatch, scan):
    from dataclasses import replace
    from hashlib import sha256
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from graph_memory.vnext.domain_runtime import GM_LABEL
    from application_state.agent_conversation.native_corpus import NativeRecapNoLiteralMatchV1
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
    from tests.test_native_corpus_source_access import NOW

    body = '# Opening\n\nThe bridge was repaired.\n\n# Later\n\nThe patrol returned.\n'
    raw = body.encode()
    digest = sha256(raw).hexdigest()
    receipt = publish_native_text_source_evidence(
        repository=lane.repo, domain_contract=lane.domain, semantic_profile=lane.profile,
        request=NativeTextSourceAdmissionV1(
            space_id='world:test', admission_id='complete-primary-scan',
            expected_parent_revision_id=lane.repo.get_head('world:test').head_revision_id,
            created_at=NOW, body_text=body, expected_body_sha256=digest,
            source_classification='dungeonbuddy.source:session_recap', authority='primary',
            visibility={'kind': 'labels_any', 'labels': [GM_LABEL]},
            origin={'namespace': 'dungeonbuddy.app-recap-source.v1',
                    'object_id': 'fixture-recap', 'revision_id': 'fixture-revision'},
            spans=_recap_source_spans(body, raw, digest),
        ),
    )
    context = prepared(lane)
    requested = []
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), requested)
    real_search = core.search_admitted_native_spans
    calls = []

    def searched(access, refs, tokens, **kwargs):
        result = real_search(access, refs, tokens, **kwargs)
        assert not result.matches
        calls.append((tuple(refs), result))
        if scan == 'incomplete':
            return replace(result, complete=False)
        if scan == 'short':
            return replace(result, scanned_spans=result.scanned_spans - 1)
        if scan == 'wrong-graph':
            return replace(result, graph_revision_id='rev:foreign')
        if scan == 'wrong-epoch':
            return replace(result, source_authority_epoch=result.source_authority_epoch + 1)
        return result

    monkeypatch.setattr(core, 'search_admitted_native_spans', searched)
    if scan == 'unmarked':
        annotations = core._recap_annotations
        monkeypatch.setattr(core, '_recap_annotations', lambda access, ref: (
            entry for entry in annotations(access, ref) if entry.get('context_type') != 'recap_passage_coverage'
        ))
    query = 'Where is the observatory?'
    result = core.read_direct_native_source(context, authority=context.authority,
        source_artifact_id=receipt.source_artifact_id, source_revision_id=receipt.source_revision_id,
        content_sha256=digest, user_text=query)
    assert calls and all(len(refs) == row.scanned_spans and row.complete for refs, row in calls)
    if scan == 'complete':
        assert type(result) is NativeRecapNoLiteralMatchV1
        assert (result.authority, result.source_artifact_id, result.source_revision_id, result.content_sha256) == (
            context.authority, receipt.source_artifact_id, receipt.source_revision_id, digest)
        assert result.query_sha256 == sha256(query.encode()).hexdigest()
        assert result.scanned_passages == len(calls[0][0])
    else:
        assert result is None


@pytest.mark.parametrize('match', [True, False], ids=['published-support', 'no-match'])
@pytest.mark.parametrize('registered', [True, False])
def test_direct_recap_reads_only_matching_published_passage(lane, monkeypatch, match, registered):
    from hashlib import sha256
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from graph_memory.vnext.domain_runtime import GM_LABEL
    from tests.test_native_corpus_source_access import NOW

    body = 'Préface.\n\nÉphanna repaired the bridge.\n\nA later unrelated detail.\n'
    raw = body.encode('utf-8')
    fragment = 'Éphanna repaired the bridge.\n'.encode('utf-8')
    start = raw.index(fragment)
    receipt = publish_native_text_source_evidence(
        repository=lane.repo, domain_contract=lane.domain, semantic_profile=lane.profile,
        request=NativeTextSourceAdmissionV1(
            space_id='world:test', admission_id='registered-direct-recap',
            expected_parent_revision_id=lane.repo.get_head('world:test').head_revision_id,
            created_at=NOW, body_text=body, expected_body_sha256=sha256(raw).hexdigest(),
            source_classification='dungeonbuddy.source:session_recap', authority='primary',
            visibility={'kind': 'labels_any', 'labels': [GM_LABEL]},
            origin=({'namespace': 'dungeonbuddy.app-recap-source.v1',
                     'object_id': 'fixture-recap', 'revision_id': 'fixture-revision'} if registered else None),
            spans=[dict(client_ref='support', evidence_role='support', start_byte=start,
                        end_byte=start + len(fragment), expected_slice_sha256=sha256(fragment).hexdigest()),
                   dict(client_ref='extent', evidence_role='context', start_byte=0, end_byte=1,
                        expected_slice_sha256=sha256(raw[:1]).hexdigest(), domain_metadata=[dict(
                        schema_term='dungeonbuddy.domain_metadata:world_context_v1', payload=dict(
                            context_type='recap_substantive_extent_v1', body_sha256=sha256(raw).hexdigest(),
                            body_bytes=len(raw), substantive_start_byte=0))])],
        ),
    )
    context = prepared(lane)
    requested = []
    view_type = type(context.access.source_view)
    install_recap_passage_reader(monkeypatch, view_type, requested)
    monkeypatch.setattr(core, 'open_admitted_native_text',
                        lambda *_: pytest.fail('recap opened a whole body'))
    selection = dict(source_artifact_id=receipt.source_artifact_id,
                     source_revision_id=receipt.source_revision_id, content_sha256=sha256(raw).hexdigest())
    result = core.read_direct_native_source(context, authority=context.authority,
        user_text='Who repaired the bridge?' if match else 'Where is the observatory?', **selection)
    assert requested
    if not match:
        assert result is None
        return
    catalog, excerpt = result
    assert excerpt.text.encode('utf-8') == fragment
    assert (catalog.span_pin.start_byte, catalog.span_pin.end_byte, catalog.span_pin.slice_sha256) == (
        start, start + len(fragment), sha256(fragment).hexdigest())
    assert core.reopen_published_recap_passage(context, authority=context.authority,
        catalog=catalog, principal=GM) == fragment.decode('utf-8')

    # Graph support and a lexical offer reserve bytes before the direct
    # reader tries to acquire the same recap again.
    from contextlib import ExitStack, nullcontext
    from apps.live_control_server.services.native_graph_reads import _bounded_assertion_passages

    reservation = core.NativeRecapTransferBudget(lambda: context.access)
    proof = receipt.bindings[0].evidence_ref_id
    graph = _bounded_assertion_passages(
        context.access, (proof,), nullcontext, reserve_transfer=reservation,
    )
    assert graph[proof].text.encode('utf-8') == fragment
    source, = context.admitted_source_metadata
    _, complete = core._open_recap_passages(
        context, context.access, {proof: source}, (proof,), reserve_transfer=reservation,
    )
    assert complete
    assert 2 * len(fragment) < len(raw) <= 3 * len(fragment)
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(context, context.authority, scope, reserve_transfer=reservation)
        assert batch.read(user_text='Who repaired the bridge?', **selection) is None
    captured = {catalog.source.evidence_ref_id: (catalog, excerpt.text)}
    before = len(requested)
    reopen = dict(authority=context.authority, catalogs=(catalog,), principal=GM,
                  reserve_transfer=reservation, captured_passages=captured)
    assert core.reopen_published_recap_passages(context, **reopen) == (excerpt.text,)
    assert len(requested) == before

    # A refreshed source epoch cannot reuse the captured bytes.
    from dataclasses import replace
    refresh = core._refresh_native_context

    def advance_source_epoch(*args, **kwargs):
        fresh = refresh(*args, **kwargs)
        return replace(fresh, authority=fresh.authority.model_copy(
            update={'acquisition_epoch': fresh.authority.acquisition_epoch + 1}))

    with monkeypatch.context() as patch:
        patch.setattr(core, '_refresh_native_context', advance_source_epoch)
        assert core.reopen_published_recap_passages(context, **reopen) == (None,)
        assert len(requested) == before + 1
    # Citation reopening is a separate user action with its original proof.
    assert core.reopen_published_recap_passage(context, authority=context.authority,
        catalog=catalog, principal=GM) == fragment.decode('utf-8')


def prepared(lane):
    return core.prepare_native_source_context(managed_world_id=lane.bound.managed_world_id,
        principal=GM, repository=lane.repo, resolve_identity=lambda _: lane.bound)


@pytest.mark.parametrize('query', [
    'Which guard repaired the stone bridge in Session 6 recap?',
    'What happened at Northgate in Session 6 recap? ' + ' '.join(f'alpha{i:02}' for i in range(17)),
    'What happened at Northgate?',
], ids=['content-terms', 'past-first-term-batch', 'title-and-body-term'])
def test_direct_published_recap_opens_one_nominated_range_and_keeps_followup_budget(lane, monkeypatch, query):
    from hashlib import sha256

    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
    from apps.live_control_server.services import native_source_display

    answer = 'The guard repaired the stone bridge at Northgate.'
    body = ('---\ntitle: Fixture recap\n---\n\n# Session 6 recap: Northgate\n\n'
            f'{answer}\n\nThe party searched the tower.\n')
    raw = body.encode()
    digest = sha256(raw).hexdigest()
    spans = [span.model_dump() for span in _recap_source_spans(body, raw, digest)]
    legacy_start = raw.index(b'The guard')
    legacy_end = len(raw) - 1
    spans.append(dict(client_ref='legacy-context', evidence_role='context',
        start_byte=legacy_start, end_byte=legacy_end,
        expected_slice_sha256=sha256(raw[legacy_start:legacy_end]).hexdigest()))
    receipt = admit(lane, 'direct-published-terms', body=body, recap=True, spans=spans)
    monkeypatch.setattr(native_source_display, 'captured_source_presentation', lambda *_: {
        (receipt.source_artifact_id, receipt.source_revision_id, digest): ('Session 6 recap: Northgate', 6, 'fixture-c1'),
    })
    context = prepared(lane)
    requested = []
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), requested)
    transfers = core.NativeRecapTransferBudget(lambda: context.access)
    with ExitStack() as scope:
        direct = core.DirectNativeSourceBatch(context, context.authority, scope, reserve_transfer=transfers)
        pin = dict(source_artifact_id=receipt.source_artifact_id,
            source_revision_id=receipt.source_revision_id, content_sha256=digest)
        assert direct.read(user_text='Northgate ' + 'x' * 65, **pin) is None
        assert not requested
        catalog, excerpt = direct.read(user_text=query, **pin)
    assert excerpt.text.strip() == answer
    assert len(requested) == 1 and len(requested[0]) == 1
    assert requested[0][0][2] == catalog.span_pin.span_id

    source, = list_admitted_native_text_sources(context.access).sources
    followup, = (binding.evidence_ref_id for binding, span in zip(receipt.bindings, spans, strict=True)
                 if raw[span['start_byte']:span['end_byte']].strip() == b'The party searched the tower.')
    passages, complete = core._open_recap_passages(context, context.access, {followup: source},
        (followup,), reserve_transfer=transfers)
    assert complete
    next_catalog, next_excerpt = passages[0]
    assert next_excerpt.text.strip() == 'The party searched the tower.'
    assert core.reopen_published_recap_passage(context, authority=context.authority,
        catalog=next_catalog, principal=GM) == next_excerpt.text


def test_direct_published_recap_reuses_captured_bytes_only_at_matching_epoch(lane, monkeypatch):
    from hashlib import sha256
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans

    text = 'The watchkeeper raised the drawbridge.'
    body = f'{text}\n\nThe following day brought heavy rain and the festival was postponed.\n'
    raw = body.encode()
    digest = sha256(raw).hexdigest()
    receipt = admit(lane, 'recap-direct-reuse', body=body, recap=True,
        spans=_recap_source_spans(body, raw, digest))
    context = prepared(lane)
    source, = context.admitted_source_metadata
    requested = []
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), requested)
    query = dict(source_artifact_id=receipt.source_artifact_id,
                 source_revision_id=receipt.source_revision_id, content_sha256=digest,
                 user_text='Who raised the drawbridge?')

    def captured_attempt(use_captured_bytes):
        budget = core.NativeRecapTransferBudget(lambda: context.access)
        capture = core.capture_native_sources(managed_world_id='managed', principal=GM,
            prepared=context, user_text=query['user_text'], reserve_transfer=budget)
        (catalog, excerpt), = capture.published_recaps
        assert excerpt.text.strip() == text
        cached = {catalog.source.evidence_ref_id: (catalog, excerpt.text)} if use_captured_bytes else None
        with ExitStack() as scope:
            batch = core.DirectNativeSourceBatch(context, context.authority, scope, reserve_transfer=budget,
                                                captured_passages=cached)
            result = batch.read(**query)
        assert result == (catalog, excerpt)
        return budget, result

    previous, expected = captured_attempt(False)
    assert len(requested) == 2
    requested.clear()
    reused, actual = captured_attempt(True)
    assert len(requested) == 1 and actual == expected
    catalog, excerpt = actual
    pin = catalog.span_pin
    assert previous._covered == reused._covered and reused.covers_pin(pin)
    assert sum(previous._charged.values()) - sum(reused._charged.values()) == len(excerpt.text.encode())

    # Legal earlier transfers can exhaust the remaining physical allowance.
    # An already admitted exact range can still fulfill the direct grant.
    assert reused.reserve(source.source_artifact, source.source_revision, pin, catalog.body_bytes)
    assert not reused.allows_pin(pin)
    cached = {catalog.source.evidence_ref_id: (catalog, excerpt.text)}
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(context, context.authority, scope, reserve_transfer=reused,
                                            captured_passages=cached)
        assert batch.read(**query) == actual
        batch.captured_passages = None
        assert batch.read(**query) is None
    assert len(requested) == 1

    assert core.reopen_published_recap_passage(context, authority=context.authority,
        catalog=catalog, principal=GM) == excerpt.text

    requested.clear()
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(context, context.authority, scope,
            reserve_transfer=core.NativeRecapTransferBudget(lambda: context.access), captured_passages=cached)
        assert batch.read(**query) == actual
    assert len(requested) == 1  # The capture had no reservation in this attempt.

    admit(lane, 'advance-source-authority')
    requested.clear()
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(context, context.authority, scope,
            reserve_transfer=core.NativeRecapTransferBudget(lambda: context.access),
            captured_passages=cached)
        refreshed, reopened = batch.read(**query)
        assert reopened.text == excerpt.text and refreshed.span_pin == catalog.span_pin
        assert refreshed.authority.acquisition_epoch > catalog.authority.acquisition_epoch
        assert len(requested) == 1

        lane.repo.withdraw_native_source(space_id=lane.bound.native_world_id,
            source_artifact_id=source.source_artifact.source_artifact_id,
            source_revision_id=source.source_revision.source_revision_id)
        assert batch.read(**query) is None
        assert len(requested) == 1


@pytest.mark.parametrize('route', ['named-legacy', 'broad-published', 'broad-extension', 'event-enabled', 'event-only', 'contextual-published'])
def test_recap_capture_keeps_unrelated_body_and_marks_partial(lane, monkeypatch, route):
    from dataclasses import replace
    from datetime import timedelta
    from hashlib import sha256
    from dungeonmind.application.vnext import publish_native_source_evidence_extension, publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeSourceEvidenceExtensionV1, NativeTextSourceAdmissionV1
    from graph_memory.vnext.domain_runtime import GM_LABEL
    from tests.test_native_corpus_source_access import NOW
    from apps.live_control_server.services import native_source_display
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans

    published = route != 'named-legacy'
    event_offers = route.startswith('event-')
    body = (('---\ntitle: Fixture recap\n---\n\n' if published else '')
            + 'Préface.\n\nÉphanna repaired the bridge.\n\nThe guard saw the bridge.\n\nTail.\n')
    raw = body.encode()
    body_sha256 = sha256(raw).hexdigest()
    fragments = ('Éphanna repaired the bridge.\n', 'The guard saw the bridge.\n')
    spans = [dict(client_ref='whole', evidence_role='context', start_byte=0, end_byte=len(raw),
                  expected_slice_sha256=sha256(raw).hexdigest())]
    for i, text in enumerate(fragments):
        data = text.encode(); start = raw.index(data)
        spans.append(dict(client_ref=f'support-{i}', evidence_role='support', start_byte=start,
            end_byte=start + len(data), expected_slice_sha256=sha256(data).hexdigest()))
    if published:
        publication_spans = _recap_source_spans(body, raw, body_sha256)
        if route != 'broad-extension':
            spans = publication_spans
            search = core.search_admitted_native_spans
            monkeypatch.setattr(core, 'search_admitted_native_spans',
                lambda *args, **kwargs: replace(search(*args, **kwargs), complete=False))
        else:
            spans = spans[:1]
        fragments = tuple(fragment + '\n' for fragment in fragments)
    receipt = publish_native_text_source_evidence(repository=lane.repo, domain_contract=lane.domain,
        semantic_profile=lane.profile, request=NativeTextSourceAdmissionV1(
            space_id='world:test', admission_id='named-recap',
            expected_parent_revision_id=lane.repo.get_head('world:test').head_revision_id,
            created_at=NOW, body_text=body, expected_body_sha256=body_sha256,
            source_classification='dungeonbuddy.source:session_recap', authority='primary',
            visibility={'kind':'labels_any', 'labels':[GM_LABEL]},
            origin={'namespace':'dungeonbuddy.app-recap-source.v1','object_id':'recap','revision_id':'one'},
            spans=spans))
    if route == 'broad-extension':
        publish_native_source_evidence_extension(repository=lane.repo, domain_contract=lane.domain,
            semantic_profile=lane.profile, audience_labels=[GM_LABEL],
            request=NativeSourceEvidenceExtensionV1(space_id='world:test', extension_id='publish-proper-recap-ranges',
                original_admission_id=receipt.admission_id, source_artifact_id=receipt.source_artifact_id,
                source_revision_id=receipt.source_revision_id, expected_body_sha256=body_sha256,
                expected_parent_revision_id=receipt.published_revision_id,
                expected_source_authority_epoch=receipt.source_authority_epoch, created_at=NOW + timedelta(seconds=1),
                spans=publication_spans[1:]))
    unrelated = admit(lane, 'unrelated', body='# Other\n\nUnrelated source.\n')
    monkeypatch.setattr(native_source_display, 'captured_source_presentation', lambda *_: {
        (receipt.source_artifact_id, receipt.source_revision_id, sha256(raw).hexdigest()):
            ('Session 9 recap', 9, 'fixture-c1')})
    context = prepared(lane)
    requested = []
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), requested)
    full_open = core.open_admitted_native_text_batch
    def check_full(access, evidence_ids):
        assert all(access.parsed.get_evidence(ref).source_artifact_id != receipt.source_artifact_id
                   for ref in evidence_ids)
        return full_open(access, evidence_ids)
    monkeypatch.setattr(core, 'open_admitted_native_text_batch', check_full)
    if event_offers:
        event_scope = []
        monkeypatch.setenv('DMB_EVENT_PASSAGE_OFFERS_ENABLED', '1')
        def event_metadata(prepared, sources, source_order):
            event_scope.extend(artifact.source_artifact_id for artifact, _ in sources)
            if route != 'event-only':
                return None
            from dungeonmind.application.vnext.event_passage_reads import EventPassage, EventPassageResult

            start = raw.index(fragments[0].encode())
            end = start + len('Éphanna'.encode())
            hit = EventPassage(event_id='event', label='Bridge repair', placement_assertion_id='placement',
                timeline_entity_id='timeline', evidence_ref_id='event-evidence',
                source_artifact_id=receipt.source_artifact_id, source_revision_id=receipt.source_revision_id,
                content_sha256=body_sha256, span_id='event-span', start_byte=start, end_byte=end,
                slice_sha256=sha256(raw[start:end]).hexdigest())
            return EventPassageResult(prepared.authority.revision_id, prepared.authority.acquisition_epoch,
                True, (hit,))
        monkeypatch.setattr(core, '_capture_event_passages', event_metadata)
    question = ('Where did the caravan disappear?' if route == 'event-only'
                else 'What happened to the bridge?' if published
                else 'What happened to the bridge in Session 9 recap?')
    if route == 'contextual-published':
        capture = core.capture_native_sources(managed_world_id='managed', principal=GM, prepared=context,
            user_text='Éphanna repaired',
            source_scope_text='Verify the exact wording about what Éphanna repaired in the played records. Return one passage.')
    else:
        capture = core.capture_native_sources(managed_world_id='managed', principal=GM, prepared=context,
            user_text=question)
    assert requested and capture.published_recaps_incomplete
    expected = fragments[:1] if route in {'event-only', 'contextual-published'} else fragments
    assert {excerpt.text for _, excerpt in capture.published_recaps} == set(expected)
    assert all(catalog.span_pin.start_byte > 0 for catalog, _ in capture.published_recaps)
    assert (unrelated.source_artifact_id, unrelated.source_revision_id) in capture.bodies
    if event_offers:
        assert set(event_scope) == {receipt.source_artifact_id, unrelated.source_artifact_id}
    if route == 'event-only':
        from application_state.agent_conversation.native_reads import _event_passage_projection

        _, catalogs, matches = capture.lexical_search
        assert not matches
        projection = _event_passage_projection(capture, catalogs)
        assert projection is not None and projection.complete and len(projection.passages) == 1
    from uuid import uuid4
    from application_state.agent_conversation.native_corpus import NativeBodySearchObservedV1
    observed = NativeBodySearchObservedV1(event_id=uuid4(), sequence=0, authorization_event_id=uuid4(),
        catalogs=tuple(catalog for catalog, _ in capture.published_recaps), matches=(),
        unavailable_source_count=0, published_recaps_incomplete=True)
    restored = NativeBodySearchObservedV1.model_validate_json(observed.model_dump_json())
    assert len(restored.catalogs) == len(expected) and restored.source_count == 1


def target(context):
    item = list_admitted_native_text_sources(context.access).sources[0]
    return dict(source_artifact_id=item.source_artifact.source_artifact_id,
        source_revision_id=item.source_revision.source_revision_id,
        content_sha256=item.source_revision.content_sha256)


def test_metadata_does_not_open_bodies_and_direct_read_refreshes_exact_source(lane, monkeypatch):
    admit(lane)
    context = prepared(lane)
    selection = target(context)
    admit(lane, 'later', body='# Elsewhere\nNot the requested source.\n')
    opened = []
    actual = core.open_admitted_native_text
    def read(access, evidence):
        opened.append((access.source_view.epoch, evidence))
        return actual(access, evidence)
    monkeypatch.setattr(core, 'open_admitted_native_text', read)
    assert target(context) == selection and not opened
    catalog, excerpt = core.read_direct_native_source(context, authority=context.authority, **selection)
    assert excerpt.text == BODY and len(opened) == 1
    assert catalog.authority.acquisition_epoch > context.authority.acquisition_epoch
    assert catalog.authority.revision_id == context.authority.revision_id
    assert catalog.source.campaign_scope == catalog.source.session_scope == 'unestablished'


def test_direct_batch_reuses_selection_indexes_and_builds_each_verified_result_once(lane, monkeypatch):
    from application_state.agent_conversation import native_corpus

    admit(lane)
    admit(lane, 'second', body='# Second\n\nIndependent evidence.\n')
    context = prepared(lane)
    targets = [
        dict(source_artifact_id=item.source_artifact.source_artifact_id,
             source_revision_id=item.source_revision.source_revision_id,
             content_sha256=item.source_revision.content_sha256)
        for item in list_admitted_native_text_sources(context.access).sources
    ]
    original_build = native_corpus.build_native_body_catalog
    original_index = core._direct_source_index
    calls = []

    def count_index(access):
        calls.append('index')
        return original_index(access)

    def count_build(*args):
        calls.append('build')
        return original_build(*args)

    monkeypatch.setattr(core, '_direct_source_index', count_index)
    monkeypatch.setattr(native_corpus, 'build_native_body_catalog', count_build)
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(context, context.authority, scope)
        results = [batch.read(**selection) for selection in targets]
    assert calls == ['index', 'index', 'build', 'build']
    monkeypatch.setattr(native_corpus, 'build_native_body_catalog', original_build)
    for (catalog, excerpt), selection in zip(results, targets, strict=True):
        assert catalog.source.revision.content_sha256 == selection['content_sha256']
        assert excerpt == native_corpus.select_native_full_document(catalog, excerpt.text)


def test_direct_batch_refreshes_admission_after_source_epoch_changes(lane, monkeypatch):
    admit(lane)
    context = prepared(lane)
    selection = target(context)
    epochs = []

    original_index = core._direct_source_index

    def count_index(access):
        epochs.append(access.source_view.epoch)
        return original_index(access)

    monkeypatch.setattr(core, '_direct_source_index', count_index)
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(context, context.authority, scope)
        first, _ = batch.read(**selection)
        admit(lane, 'later', body='# Later source\n\nIndependent evidence.\n')
        second, _ = batch.read(**selection)
    assert second.authority.acquisition_epoch > first.authority.acquisition_epoch
    assert epochs == [first.authority.acquisition_epoch, first.authority.acquisition_epoch,
                      second.authority.acquisition_epoch]


@pytest.mark.parametrize('changed', [dict(source_artifact_id='foreign'),
    dict(source_revision_id='foreign'), dict(content_sha256='0'*64)])
def test_unadmitted_or_changed_source_refuses_before_body_read(lane, monkeypatch, changed):
    admit(lane)
    context = prepared(lane)
    selection = target(context) | changed
    monkeypatch.setattr(core, 'open_admitted_native_text', lambda *_: pytest.fail('unadmitted body read'))
    with pytest.raises(ValueError, match='original admitted catalogue'):
        core.read_direct_native_source(context, authority=context.authority, **selection)


def test_changed_world_binding_refuses_before_body_read(lane, monkeypatch):
    admit(lane)
    context = prepared(lane)
    selection = target(context)
    lane.bound = SimpleNamespace(**(vars(lane.bound) | {'binding_version':2}))
    monkeypatch.setattr(core, 'open_admitted_native_text', lambda *_: pytest.fail('foreign binding body read'))
    with pytest.raises(ValueError, match='authority changed'):
        core.read_direct_native_source(context, authority=context.authority, **selection)


def direct_case(surface, lane, *, advance=False):
    from tests.test_surface_native_writer import body_case
    from tests.test_surface_native_execution import execution
    context, record, read = body_case(surface, lane, full=True)
    search_index = next(i for i,e in enumerate(record.events) if isinstance(e, NativeBodySearchAuthorizedV1))
    catalog = acquired_body_catalogs(record)[read.excerpt.catalog_sha256]
    handle = native_direct_source_handle(context.source_authority, catalog.source.artifact.source_artifact_id,
        catalog.source.revision.source_revision_id, catalog.source.revision.content_sha256)
    events = list(record.events[:search_index])
    events[-1] = events[-1].model_copy(update={'selected_handles':(handle,)})
    grant = NativeDirectSourceAuthorizedV1(event_id=uuid4(), sequence=len(events),
        provider_attempt_id=events[-1].controller_attempt_id, authority=context.source_authority,
        source_artifact_id=catalog.source.artifact.source_artifact_id,
        source_revision_id=catalog.source.revision.source_revision_id, content_sha256=catalog.source.revision.content_sha256)
    events.append(grant)
    excerpt = read.excerpt
    if advance:
        source_context=prepared(lane)
        admit(lane,'later-epoch',body='# Later source\nUnrelated.\n')
        catalog,excerpt=core.read_direct_native_source(source_context,authority=context.source_authority,
            source_artifact_id=grant.source_artifact_id,source_revision_id=grant.source_revision_id,
            content_sha256=grant.content_sha256)
        assert catalog.authority.acquisition_epoch > grant.authority.acquisition_epoch
    observed = NativeDirectSourceObservedV1(event_id=uuid4(), sequence=len(events),
        authorization_event_id=grant.event_id, catalog=catalog, excerpt=excerpt, failure_code=None)
    events.append(observed)
    # Reuse the existing acknowledged finish and Build work-selection fixtures.
    tail = record.events[read.sequence+1:]
    offset = len(events)
    events.extend(e.model_copy(update={'sequence':offset+i}) for i,e in enumerate(tail))
    return context, execution(context.context_receipt_sha256, record.policy, events), grant, observed


@pytest.mark.parametrize('surface',['build','plan'])
@pytest.mark.parametrize('advance',[False,True])
def test_actual_sdk_shared_input_closes_direct_source_and_existing_citations(lane,surface,advance):
    from tests.test_surface_native_writer import work_submission, actual_sdk_request, authorize
    from application_state.agent_conversation.native_writer import model_frame, model_work_frame, verify_input_records
    context, record, grant, observed = direct_case(surface,lane,advance=advance)
    frame = model_frame(context,record)
    work = work_submission(context,record)
    raw = asyncio.run(actual_sdk_request(frame,work_frame=model_work_frame(context,record,**work)))
    stored, auth = authorize(context,record,raw,frame)
    supports = verify_input_records(context,stored,auth,raw,**work)
    assert len(supports.body_excerpts)==1
    assert supports.body_excerpts[0].read == observed
    assert auth.native_read_event_ids == (observed.event_id,)
    assert not any(isinstance(e,NativeBodySearchAuthorizedV1) for e in stored.events)
    assert type(stored).model_validate_json(stored.model_dump_json(by_alias=True)) == stored


@pytest.mark.parametrize('surface',['build','plan'])
def test_direct_grants_close_pending_reads_and_reject_changed_selection(lane,surface):
    _, execution, grant, observed = direct_case(surface,lane)
    validate_native_body_events(execution)
    with pytest.raises(ValueError, match='unresolved native body read'):
        validate_native_body_events(execution.model_copy(update={'events':[
            e for e in execution.events if e.event_id != observed.event_id]}))
    changed = grant.model_copy(update={'content_sha256':'0'*64})
    with pytest.raises(ValueError, match='controller selection'):
        validate_native_body_events(execution.model_copy(update={'events':[
            changed if e.event_id == grant.event_id else e for e in execution.events]}))
    wrong = observed.model_copy(update={'authorization_event_id':uuid4()})
    with pytest.raises(ValueError, match='current unique authorization'):
        validate_native_body_events(execution.model_copy(update={'events':[
            wrong if e.event_id == observed.event_id else e for e in execution.events]}))


@pytest.fixture
def publication_lane(application_state_dsn,tmp_path,monkeypatch):
    from tests.test_source_statements import make_lane
    return make_lane(tmp_path,monkeypatch,narrow=True)


@pytest.mark.parametrize('judgment',['direct_support','qualification_or_conflict','uncertain','irrelevant'])
def test_ordinary_build_direct_source_selection_delivers_and_reopens(publication_lane,tmp_path,monkeypatch,judgment):
    # This fixture uses the ordinary authenticated HTTP/default factory and real
    # APP persistence. It has its own published assertion/source fixture owner.
    from tests.test_surface_native_build_ordinary import _fresh_case
    monkeypatch.setattr(core,'capture_native_sources',lambda **_:pytest.fail('Direct lookup scanned the corpus'))
    case = _fresh_case(publication_lane,tmp_path,monkeypatch,None,False,False,False,
        native_body=judgment,direct_source=True)
    events = case.turn.graph_context_execution.events
    assert any(isinstance(e,NativeDirectSourceObservedV1) for e in events)
    assert not any(isinstance(e,NativeBodySearchAuthorizedV1) for e in events)
    citations=case.turn.completion.native_body_citations
    assert bool(citations) == (judgment != 'irrelevant')
    for index,citation in enumerate(citations):
        opened=case.client.get(f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/{index}')
        assert opened.status_code==200 and opened.json()['content']


@pytest.mark.parametrize(('route', 'with_draft'), [
    pytest.param('direct', False, id='direct'),
    pytest.param('direct-published', False, id='direct-published'),
    pytest.param('direct-examined', False, id='direct-examined'),
    pytest.param('named', False, id='named'),
    pytest.param('broad', False, id='broad'),
    pytest.param('broad-then-direct', False, id='broad-then-direct'),
    pytest.param('broad-prefix', False, id='broad-prefix'),
    pytest.param('broad-adjacent', False, id='broad-adjacent'),
    pytest.param('broad-prefix-resume', False, id='broad-prefix-resume'),
    pytest.param('broad-oversized', False, id='broad-oversized'),
    pytest.param('broad', True, id='broad-draft'),
    pytest.param('broad-oversized', True, id='broad-draft-oversized'),
])
def test_ordinary_build_registered_recap_reopens_exact_published_passage(
    publication_lane, tmp_path, monkeypatch, route, with_draft,
):
    from dataclasses import replace
    from hashlib import sha256
    import dungeonmind.application.vnext as vnext
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.build_source_free import validate_pending_writer_authorization
    from application_state.agent_conversation.native_execution import NativeBuildWriterAuthorizedV2
    from dungeonmind.contracts.vnext.native_source import NativeTextEvidenceSpanRequestV1
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import (
        ADJACENT_RECAP_PASSAGE, _recap_source_spans,
    )
    from apps.live_control_server.services import native_source_display, plan_jev_writer
    from tests.test_surface_native_build_ordinary import _fresh_case

    monkeypatch.setenv("DMB_SHARED_RETRIEVAL_SAVED_PAGES", "1")

    def send(client, _world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    lexical = not route.startswith('direct')
    resume_prefix = route == 'broad-prefix-resume'
    adjacent_case = route == 'broad-adjacent'
    prefix_case = route == 'broad-prefix' or resume_prefix or adjacent_case
    lexical_then_direct = route == 'broad-then-direct' or prefix_case
    examined = route == 'direct-examined'
    published_geometry = route in ('direct-published', 'direct-examined') or route.startswith('broad')
    oversized = route == 'broad-oversized'
    if oversized:
        estimate = plan_jev_writer._estimate_native_writer_input

        def exceed_forwarding_bound(adapter, *args):
            if any(isinstance(e, t.BuildWriterEvidenceSelectionV2) for e in adapter._broker_execution().events):
                return estimate(adapter, *args)
            return 128_000

        monkeypatch.setattr(plan_jev_writer, '_estimate_native_writer_input', exceed_forwarding_bound)
    lead = 'At sundown the patrol waited on the eastern ridge for its scout.\n\n' if prefix_case else ''
    body = (('---\ntitle: Fixture recap\n---\n\n' if published_geometry else '')
            + 'Préface.\n\nÉphanna repaired the bridge.\n\n'
            + lead + ('The guard inspected the bridge.\n\n' if lexical else '') + 'A later unrelated detail.\n')
    fragment = ('Éphanna repaired the bridge.\n' + ('\n' if published_geometry else '')).encode()
    second = ('The guard inspected the bridge.\n' + ('\n' if published_geometry else '')).encode()
    prefix = lead.encode() + second
    excluded = prefix
    if adjacent_case:
        def padded(head, width, delimiter='.\n\n'):
            return head + 'x' * (width - len(head.encode()) - len(delimiter)) + delimiter

        incumbent = padded('Éphanna repaired the bridge. ', 3000)
        opening = padded('An earlier lead in ', 97, '. ')
        centre = padded('The bridge scene continued ', 487)
        beginning = padded('The bridge guard watched ', 51, '. ')
        peer = beginning + padded('Some later detail ', 532)
        body = ('---\ntitle: Fixture recap\n---\n\n' + incumbent + opening
                + centre + peer + padded('An unrelated sequence ', 2800))
        fragment, second = incumbent.encode(), peer.encode()
        prefix = (centre + beginning.rstrip()).encode()
        excluded = (opening + centre).encode()
    start = body.encode().index(fragment)
    published = []
    unmatched = []
    unmatched_body = ('# Observatory\n\nA distant lighthouse glows at night.\n\n'
                      '# Weather\n\nThe northern winds carry rain across the coast.\n\n'
                      '# Supplies\n\nThe keepers store lantern oil for winter.\n')
    unmatched_digest = sha256(unmatched_body.encode()).hexdigest()
    original_publish = vnext.publish_native_text_source_evidence
    def publish(*args, **kwargs):
        request = kwargs['request']
        if examined and request.admission_id == unmatched_digest:
            raw = unmatched_body.encode()
            request = type(request).model_validate(request.model_dump() | {
                'origin': {'namespace': 'dungeonbuddy.app-recap-source.v1',
                           'object_id': 'unmatched-recap', 'revision_id': 'fixture-revision'},
                'spans': _recap_source_spans(unmatched_body, raw, unmatched_digest),
            })
            kwargs['request'] = request
        if request.admission_id == 'human-selected-source':
            spans = (_recap_source_spans(body, body.encode(), sha256(body.encode()).hexdigest()) if published_geometry else [
                dict(client_ref=f'support-{i}', evidence_role='support',
                     start_byte=body.encode().index(part), end_byte=body.encode().index(part) + len(part),
                     expected_slice_sha256=sha256(part).hexdigest())
                for i, part in enumerate((fragment, second) if lexical else (fragment,))
            ])
            if prefix_case and not adjacent_case:
                position = body.encode().index(prefix)
                spans = (*spans, NativeTextEvidenceSpanRequestV1(
                    client_ref='earlier-prefix', evidence_role='context', start_byte=position,
                    end_byte=position + len(prefix), expected_slice_sha256=sha256(prefix).hexdigest(),
                    domain_metadata=[dict(schema_term='dungeonbuddy.domain_metadata:world_context_v1',
                        payload={'context_type': 'recap_passage', 'planned': False})],
                ))
            request = type(request).model_validate(request.model_dump() | {
                'origin': {'namespace': 'dungeonbuddy.app-recap-source.v1',
                           'object_id': 'fixture-recap', 'revision_id': 'fixture-revision'},
                'spans': spans,
            })
            kwargs['request'] = request
        result = original_publish(*args, **kwargs)
        if request.admission_id == 'human-selected-source':
            published.append(result)
        elif examined and request.admission_id == unmatched_digest:
            unmatched.append(result)
        return result
    monkeypatch.setattr(vnext, 'publish_native_text_source_evidence', publish)
    original_display = native_source_display.source_display_metadata
    def display(items, world_id):
        rows = original_display(items, world_id)
        for item, row in zip(items, rows, strict=True):
            if item.origin and item.origin.object_id == 'fixture-recap':
                row.update(label='Session 9 recap', kind='recap', campaign_id='fixture-c1',
                    session_id='session-9', status='available', metadata_revision='fixture-revision',
                    origin_matches_current_metadata=True)
            elif item.origin and item.origin.object_id == 'unmatched-recap':
                row.update(label='Session 10 recap', kind='recap', campaign_id='fixture-c1',
                    session_id='session-10', status='available', metadata_revision='fixture-revision',
                    origin_matches_current_metadata=True)
        return rows
    monkeypatch.setattr(native_source_display, 'source_display_metadata', display)
    requested = []
    install_recap_passage_reader(monkeypatch,
        type(publication_lane.repo.open_native_source_view(publication_lane.world.world_id)), requested)
    selected_batches = []
    original_reopen = core.reopen_published_recap_passages
    def reopen(*args, **kwargs):
        before = len(requested)
        result = original_reopen(*args, **kwargs)
        selected_batches.append((tuple(kwargs['catalogs']), requested[before:]))
        return result
    monkeypatch.setattr(core, 'reopen_published_recap_passages', reopen)
    full_batch = core.open_admitted_native_text_batch
    def no_recap_body(access, evidence_ids):
        assert not published or not set(evidence_ids) & {b.evidence_ref_id for b in published[0].bindings}
        return full_batch(access, evidence_ids)
    monkeypatch.setattr(core, 'open_admitted_native_text_batch', no_recap_body)
    full_single = core.open_admitted_native_text
    def no_recap_single(access, evidence_id):
        assert not published or evidence_id not in {b.evidence_ref_id for b in published[0].bindings}
        return full_single(access, evidence_id)
    monkeypatch.setattr(core, 'open_admitted_native_text', no_recap_single)
    nominations = []
    original_search = core.search_admitted_native_spans
    def nominate(access, evidence_ids, tokens, **kwargs):
        result = original_search(access, evidence_ids, tokens, **kwargs)
        if prefix_case and 'transfer_waves' in kwargs:
            # Simulate the covering proof falling below the broad shortlist.
            result = replace(result, complete=False, matches=tuple(m for m in result.matches
                if m.pin.slice_sha256 != sha256(excluded).hexdigest()))
        nominations.append((tuple(evidence_ids), result))
        return result
    monkeypatch.setattr(core, 'search_admitted_native_spans', nominate)
    interrupted = []
    if resume_prefix:
        from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
        from apps.live_control_server.services.plan_jev_driver import PlanJevDriver

        class DirectObservationCommitted(Exception):
            pass

        commit = NativeBodyNavigation._commit
        advance = PlanJevDriver._settled_build_arguments

        def interrupt_after_direct(nav, method, **fields):
            result = commit(nav, method, **fields)
            if method == 'observe_native_direct_sources':
                read, = result
                assert read.excerpt.text.encode() == prefix
                interrupted.append(read.event_id)
                raise DirectObservationCommitted
            return result

        def resume_from_selection(driver, previous):
            try:
                return advance(driver, previous)
            except DirectObservationCommitted:
                assert previous is not None
                events = driver.adapter.fence.turn.graph_context_execution.events
                assert events[-1].event_id == interrupted[-1]
                assert not any(e.kind == 'native_body_read_authorized_v1' for e in events)
                return advance(driver, None)

        monkeypatch.setattr(NativeBodyNavigation, '_commit', interrupt_after_direct)
        monkeypatch.setattr(PlanJevDriver, '_settled_build_arguments', resume_from_selection)
    if not lexical:
        monkeypatch.setattr(core, 'capture_native_sources', lambda **_: pytest.fail('Direct lookup scanned the corpus'))
    case = _fresh_case(publication_lane, tmp_path, monkeypatch, None, with_draft, False, False,
        message=('What happened to the bridge in Session 9 recap?' if route == 'named' else 'Who repaired the bridge?'),
        native_body='direct_support', direct_source=('lexical-then-direct-with-body' if prefix_case
            else 'lexical-then-direct' if lexical_then_direct
            else 'lexical-sections' if lexical else True),
        native_source_text=body, finish_after_reads=True, capture_pending=True, dispatch=send,
        native_corpus_sources=((unmatched_digest, unmatched_body),) if examined else (),
        post_read_plan_override='finish_with_examined_recaps' if examined else None,
        direct_source_labels={'Read recap passage: Session 9 recap · campaign: fixture-c1 · session: session-9',
                              'Read recap passage: Session 10 recap · campaign: fixture-c1 · session: session-10'}
            if examined else None)
    assert case.response.status_code == 200, case.response.text
    assert requested and published
    execution = case.turn.graph_context_execution
    if examined:
        import json
        from collections import Counter

        requests = [json.loads(call.content) for call in case.decisions.calls]
        retrieval_summary = [{
            'candidate_kinds': dict(Counter(c['kind'] for c in request['state'].get('candidates', []))),
            'post_read_options': list(request['questions'].get('post_read_plan', {}).get('criteria', {})),
        } for request in requests if 'operation' in request.get('questions', {})]
        outcome_summary = [{
            'kind': e.kind,
            'operation': getattr(e, 'operation', None),
            'post_read_plan': getattr(e, 'post_read_plan', None),
            'selected_count': len(getattr(e, 'selected_handles', ())),
            'outcome': ('no_literal_match' if getattr(e, 'no_literal_match', None) is not None else
                        'excerpt' if getattr(e, 'excerpt', None) is not None else
                        'unavailable' if getattr(e, 'failure_code', None) else None),
        } for e in execution.events if e.kind in ('native_retrieval_selected_v2',
                                                   'native_direct_source_observed_v1',
                                                   'native_read_batch_concluded_v1')]
        print({'retrieval_summary': retrieval_summary, 'outcome_summary': outcome_summary})
    assert (execution.policy.action.intent.build_draft_context_sha256 is not None) == with_draft
    expects_vote = oversized or (not lexical and not examined)  # The other direct fixture also selects whole non-recap documents.
    if not lexical and not examined:
        assert any(getattr(e, 'excerpt', None) is not None and e.excerpt.selector_policy == 'native_full_document_v1'
                   for e in execution.events)
    assert sum(isinstance(e, t.BuildWriterEvidenceSelectionV2) for e in execution.events) == int(expects_vote)
    assert sum(type(e) is t.ProviderAttemptAuthorizedEventV5 and e.context_phase == 'writer_selection'
               for e in execution.events) == int(expects_vote)
    if not expects_vote:
        writer, = (e for e in execution.events if type(e) is NativeBuildWriterAuthorizedV2)
        with pytest.raises(ValueError, match='Pending writer'):
            validate_pending_writer_authorization(execution, writer.model_copy(update={'input_tokens': 128_000}))
    if published_geometry:
        matching_nominations = [(ids, result) for ids, result in nominations
                                if set(ids) & {binding.evidence_ref_id for binding in published[0].bindings}]
        evidence_ids, result = matching_nominations[0]
        ordinary_bindings = published[0].bindings[1:-1] if adjacent_case else published[0].bindings[1:]
        assert set(evidence_ids) == {binding.evidence_ref_id for binding in ordinary_bindings}
        if prefix_case:
            assert not result.complete
        else:
            assert result.complete and result.scanned_spans == (4 if lexical else 3)
        assert len(result.matches) == (2 if lexical else 1)
        assert len(nominations) == (3 if adjacent_case else 2 if lexical_then_direct or examined else 1)
        if adjacent_case:
            requested_adjacent, adjacent = nominations[2]
            assert requested_adjacent == (published[0].bindings[-1].evidence_ref_id,)
            match, = adjacent.matches
            assert match.pin.slice_sha256 == sha256(prefix).hexdigest()
    else:
        assert not nominations
    if lexical_then_direct:
        search, = (e for e in execution.events if e.kind == 'native_body_search_observed_v1')
        grant, = (e for e in execution.events if isinstance(e, NativeDirectSourceAuthorizedV1))
        read, = (e for e in execution.events if isinstance(e, NativeDirectSourceObservedV1))
        assert search.sequence < grant.sequence < read.sequence
        assert read.authorization_event_id == grant.event_id
        assert interrupted == ([read.event_id] if resume_prefix else [])
        if prefix_case:
            from application_state.agent_conversation.native_corpus import NativeBodyReadObservedV1

            assert read.catalog not in search.catalogs and read.excerpt.text.encode() == prefix
            if adjacent_case:
                assert any(entry.get('context_type') == ADJACENT_RECAP_PASSAGE
                           for entry in core._recap_annotations(case.writer.adapter.native_corpus_context.access,
                                                               read.catalog.source.evidence_ref_id))
            assert {e.excerpt.text.encode() for e in execution.events
                    if type(e) is NativeBodyReadObservedV1} == {fragment, second}
            assert [len(batch) for batch in requested] == [2, 1]
            assert all(not physical_batches for _, physical_batches in selected_batches)
        else:
            assert read.catalog in search.catalogs and read.excerpt.text.encode() == fragment
            assert len(requested) == 1 and len(requested[0]) == 2
    elif lexical:
        events = case.turn.graph_context_execution.events
        searches = [e for e in events if e.kind == 'native_body_search_observed_v1']
        grants = [e for e in events if e.kind == 'native_body_read_authorized_v1']
        reads = [e for e in events if e.kind == 'native_body_read_observed_v1']
        assert len(searches) == 1 and len(grants) == len(reads) == 2
        assert {r.authorization_event_id for r in reads} == {g.event_id for g in grants}
        assert {r.excerpt.text.encode() for r in reads} == {fragment, second}
        assert len(selected_batches) == 1
        catalogs, physical_batches = selected_batches[0]
        assert len(catalogs) == 2 and not physical_batches
        assert {c.span_pin.start_byte for c in catalogs} == {start, body.encode().index(second)}
    citations = case.turn.completion.native_body_citations
    if examined:
        assert len(unmatched) == 1
        unmatched_ids = {binding.evidence_ref_id for binding in unmatched[0].bindings}
        unmatched_nominations = [(ids, result) for ids, result in nominations if set(ids) & unmatched_ids]
        (unmatched_requested, unmatched_result), = unmatched_nominations
        assert unmatched_result.complete and unmatched_result.scanned_spans == len(unmatched_requested)
        assert not unmatched_result.matches
        negative, = (e for e in execution.events
                      if isinstance(e, NativeDirectSourceObservedV1) and e.no_literal_match is not None)
        negative_grant, = (e for e in execution.events
                            if isinstance(e, NativeDirectSourceAuthorizedV1)
                            and e.event_id == negative.authorization_event_id)
        assert negative.no_literal_match.source_artifact_id == unmatched[0].source_artifact_id
        assert negative.no_literal_match.source_revision_id == unmatched[0].source_revision_id
        assert negative.no_literal_match.content_sha256 == unmatched_digest
        assert negative.no_literal_match.query_sha256 == sha256(case.turn.user_text.encode()).hexdigest()
        assert negative.no_literal_match.scanned_passages > 0
        negative.no_literal_match.require_grant(negative_grant, case.turn.user_text)
        assert negative.excerpt is None and negative.failure_code is None
        selections = [e for e in execution.events if type(e) is t.NativeRetrievalSelectedV2]
        assert len(selections) == 1 and selections[0].post_read_plan == 'finish_with_examined_recaps', (
            retrieval_summary, outcome_summary)
        assert len(selections[0].selected_handles) == 2, (retrieval_summary, outcome_summary)
        closure, = (e for e in execution.events if e.kind == 'native_read_batch_concluded_v1')
        assert closure.selection_event_id == selections[0].event_id
        assert any(e.excerpt is not None for e in execution.events if isinstance(e, NativeDirectSourceObservedV1))
    matching = [(i, c) for i, c in enumerate(citations)
                if c.source_artifact_id == published[0].source_artifact_id]
    assert matching
    expected = {sha256(part).hexdigest(): part for part in ((fragment, second) if lexical else (fragment,))}
    if prefix_case:
        expected[sha256(prefix).hexdigest()] = prefix
        assert {c.excerpt_sha256 for _, c in matching} == expected.keys()
    for index, citation in matching if prefix_case else matching[:1]:
        opened = case.client.get(f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/{index}')
        assert opened.status_code == 200, opened.text
        assert opened.json()['content'].encode() == expected[citation.excerpt_sha256]
        assert citation.selector_policy == 'native_published_recap_passage_v1'
        assert opened.json()['citation']['excerpt_sha256'] == citation.excerpt_sha256

    if with_draft:
        calls = len(case.decisions.calls), len(case.writer.calls)
        replay = case.client.post('/api/live/agent/turn', json=case.request)
        assert replay.status_code == 200, replay.text
        assert replay.json()['knowledge_context']['delivery_replay'] is True
        assert (len(case.decisions.calls), len(case.writer.calls)) == calls


@pytest.mark.parametrize('outcome',['unavailable','integrity','binding'])
def test_direct_read_preserves_core_failures_and_rechecks_binding_after_io(lane,monkeypatch,outcome):
    from dungeonmind.application.vnext.errors import NativeTextSourceAccessIntegrityError
    admit(lane)
    context=prepared(lane)
    selection=target(context)
    actual=core.open_admitted_native_text
    def read(access, evidence):
        if outcome=='unavailable':
            return SimpleNamespace(status='unavailable')
        if outcome=='integrity':
            raise NativeTextSourceAccessIntegrityError('synthetic integrity failure')
        result=actual(access,evidence)
        lane.bound=SimpleNamespace(**(vars(lane.bound)|{'binding_version':2}))
        return result
    monkeypatch.setattr(core,'open_admitted_native_text',read)
    if outcome=='unavailable':
        assert core.read_direct_native_source(context,authority=context.authority,**selection) is None
    else:
        with pytest.raises(NativeTextSourceAccessIntegrityError if outcome=='integrity' else ValueError):
            core.read_direct_native_source(context,authority=context.authority,**selection)


def test_direct_source_catalogue_is_available_after_scan_without_duplicate_full_document_actions(lane):
    from tests.test_native_reference_navigation import navigation
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    nav,catalog,_=navigation(lane)
    # Exercise the shared owner gate using its real source authority and native
    # event inventory; only presentation is inspected, no fake body grant occurs.
    from tests.test_surface_native_execution import component
    context,_=component('plan',unavailable=True)
    nav.adapter.fence.turn.graph_context_receipt=context.model_copy(update={
        'source_authority':nav.adapter.native_corpus_context.authority})
    assert type(nav.adapter.fence.turn.graph_context_receipt) is SurfaceNativeContextReceiptV1
    offered=nav.offered()
    assert any(c.kind=='Explicit admitted full-source read; metadata choice, not evidence' for c in offered)
    assert not any(c.kind=='Explicit full-document read' for c in offered)
    assert any(c.kind=='Exact source section' for c in offered)


def test_ordinary_mixed_direct_and_search_selection_settles_without_duplicate_read(publication_lane,tmp_path,monkeypatch):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.native_corpus import acquired_body_reads

    view = publication_lane.repo.open_native_source_view(publication_lane.world.world_id)
    install_recap_passage_reader(monkeypatch, type(view), [])
    case=_fresh_case(publication_lane,tmp_path,monkeypatch,None,False,False,False,
        native_body='direct_support',direct_source='mixed')
    execution=case.turn.graph_context_execution
    reads=acquired_body_reads(execution)
    assert any(isinstance(e,NativeBodySearchAuthorizedV1) for e in execution.events)
    assert reads and all(isinstance(e,NativeDirectSourceObservedV1) for e in reads)
    pairs=[(r.catalog.source.artifact.source_artifact_id,r.catalog.source.revision.source_revision_id) for r in reads]
    assert len(pairs)==len(set(pairs))
    assert case.turn.status=='completed'


@pytest.mark.parametrize('boundary', ['fresh', 'retained-selection', 'retained-graph-observation',
    'retained-search-observation', 'before-search-grant', 'after-search-grant'])
def test_ordinary_mixed_graph_and_search_opens_search_before_graph_grant(
    publication_lane, tmp_path, monkeypatch, boundary,
):
    from application_state.agent_conversation.native_corpus import native_corpus_search_handle
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from apps.live_control_server.services.native_object_navigation import read_selected_objects
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from tests.test_surface_native_build_ordinary import _fresh_case

    view = publication_lane.repo.open_native_source_view(publication_lane.world.world_id)
    install_recap_passage_reader(monkeypatch, type(view), [])
    capture_search = NativeBodyNavigation._capture_search
    resumed = []

    if boundary.startswith('retained-'):
        advance = PlanJevDriver._settled_build_arguments

        def resume_without_volatile_dispatch(driver, previous):
            if previous is not None and not resumed:
                handles = previous.selection_event.selected_handles
                search = next((h for h in handles if h.startswith('native-corpus-search:')), None)
                if search is not None and any(h.startswith('native-object:') for h in handles):
                    resumed.append(previous.selection_event.event_id)
                    if boundary == 'retained-graph-observation':
                        read_selected_objects(driver.adapter, driver.adapter.native_query, handles)
                    elif boundary == 'retained-search-observation':
                        driver.native_sources.select((search,))
                    return advance(driver, None)
            return advance(driver, previous)

        monkeypatch.setattr(PlanJevDriver, '_settled_build_arguments', resume_without_volatile_dispatch)
    if boundary == 'before-search-grant':
        commit = NativeBodyNavigation._commit

        def fail_before_search_grant(nav, method, **fields):
            if method == 'authorize_native_body_search':
                raise ValueError('Synthetic failure before the mixed search grant')
            return commit(nav, method, **fields)

        monkeypatch.setattr(NativeBodyNavigation, '_commit', fail_before_search_grant)

    def capture_once(nav, grant, world_id, context):
        with pytest.raises(ValueError, match='search has an unresolved durable grant'):
            nav.offered()
        if boundary == 'after-search-grant':
            raise ValueError('Synthetic failure after the mixed search grant')
        capture_search(nav, grant, world_id, context)
        assert native_corpus_search_handle(grant.query_sha256) not in {row.handle for row in nav.offered()}

    monkeypatch.setattr(NativeBodyNavigation, '_capture_search', capture_once)

    def send(client, _world, body, _decisions):
        return client.post('/api/live/agent/turn', json=body)

    case = _fresh_case(publication_lane, tmp_path, monkeypatch, 'deferred_graph_citation', False, False, False,
        native_body='direct_support', direct_source='mixed', message='What connects A and B in the recaps?',
        dispatch=send, capture_pending=True)
    events = case.turn.graph_context_execution.events
    selection = next(e for e in events if e.kind.startswith('native_retrieval_selected_'))
    assert any(handle.startswith('native-object:') for handle in selection.selected_handles)
    assert any(handle.startswith('native-corpus-search:') for handle in selection.selected_handles)
    grants = [e for e in events if e.kind == 'native_body_search_authorized_v1']
    if boundary in ('before-search-grant', 'after-search-grant'):
        assert case.response.status_code == 503 and case.turn.status == 'interrupted'
        assert len(grants) == (boundary == 'after-search-grant')
        assert not any(e.kind in ('native_body_search_observed_v1', 'native_plan_assertion_read_authorized_v1',
                                  'native_direct_source_authorized_v1') for e in events)
        assert not case.writer.calls
        provider_calls = len(case.decisions.calls)
        response = case.client.post('/api/live/agent/turn', json=case.request)
        assert response.status_code in (409, 503) and len(case.decisions.calls) == provider_calls
        retained = case.writer.adapter.service.inspect_turn(world_id=case.world, turn_id=case.turn.turn_id)
        assert retained.graph_context_execution.events == events
        return
    assert case.response.status_code == 200, case.response.text
    if boundary.startswith('retained-'):
        assert resumed == [selection.event_id]
    search_grant, = grants
    search_observation, = [e for e in events if e.kind == 'native_body_search_observed_v1']
    graph_grant, = [e for e in events if e.kind == 'native_plan_assertion_read_authorized_v1']
    direct_grant = next(e for e in events if e.kind == 'native_direct_source_authorized_v1')
    assert selection.sequence < search_grant.sequence < search_observation.sequence
    if boundary == 'retained-graph-observation':
        assert graph_grant.sequence < search_grant.sequence
    else:
        assert search_observation.sequence < graph_grant.sequence
    assert graph_grant.sequence < direct_grant.sequence
    assert search_observation.authorization_event_id == search_grant.event_id
    assert all(g.provider_attempt_id == selection.controller_attempt_id for g in (search_grant, graph_grant))
    assert case.turn.status == 'completed' and case.turn.completion.native_assertion_citations


def test_expired_build_mixed_read_refuses_fresh_acquisition(
        publication_lane, tmp_path, monkeypatch, application_state_dsn):
    import psycopg
    from apps.live_control_server.services import native_object_navigation
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from tests.test_surface_native_build_ordinary import _fresh_case

    view = publication_lane.repo.open_native_source_view(publication_lane.world.world_id)
    passage_batches = []
    install_recap_passage_reader(monkeypatch, type(view), passage_batches)
    observe = native_object_navigation.observe_graph_read
    settled = []

    def stop_after_observation(adapter, *args):
        observe(adapter, *args)
        settled.append(adapter.fence.turn)
        raise SystemExit('Synthetic worker exit after committed Graph support')

    monkeypatch.setattr(native_object_navigation, 'observe_graph_read', stop_after_observation)

    def resubmit(client, _world, body, decisions):
        with pytest.raises(SystemExit, match='Synthetic worker exit'):
            client.post('/api/live/agent/turn', json=body)
        prior, = settled
        assert prior.status == 'running'
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute(
                "UPDATE agent.turn SET claim_expires_at = clock_timestamp() - interval '1 second' "
                "WHERE world_id = %s AND turn_id = %s",
                (prior.world_id, prior.turn_id),
            )
        before = (len(decisions.calls), len(passage_batches))
        with monkeypatch.context() as recovery:
            recovery.setattr(NativeBodyNavigation, '_capture_search',
                lambda *_args: pytest.fail('Expired mixed read repeated corpus search'))
            recovery.setattr(native_object_navigation, 'observe_graph_read',
                lambda *_args: pytest.fail('Expired mixed read reopened Graph support'))
            response = client.post('/api/live/agent/turn', json=body)
        assert response.status_code == 409, response.text
        assert response.json()['detail']['code'] == 'turn_receipt_unverifiable'
        assert (len(decisions.calls), len(passage_batches)) == before
        return response

    case = _fresh_case(publication_lane, tmp_path, monkeypatch, 'deferred_graph_citation', False, False, False,
        native_body='direct_support', direct_source='mixed', message='What connects A and B in the recaps?',
        dispatch=resubmit, capture_pending=True)
    prior, = settled
    kinds = [event.kind for event in prior.graph_context_execution.events]
    assert 'native_body_search_observed_v1' in kinds
    assert 'native_plan_assertion_read_observed_v2' in kinds
    assert 'native_direct_source_authorized_v1' not in kinds
    assert case.turn.attempt == prior.attempt
    assert case.turn.graph_context_execution.events == prior.graph_context_execution.events
    assert not case.writer.calls


def test_ordinary_batch_full_read_fulfills_selected_sections_without_false_failure(publication_lane,tmp_path,monkeypatch):
    from hashlib import sha256
    from threading import RLock

    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from graph_memory.vnext.domain_runtime import (
        GM_LABEL, dungeonbuddy_dnd5e_custom_predicate_profile, dungeonbuddy_world_domain_contract,
    )
    from tests.test_surface_native_build_ordinary import _fresh_case
    from tests.test_source_statements import NOW
    from application_state.agent_conversation.native_corpus import acquired_body_reads
    from application_state.agent_conversation.native_retrieval import native_selection_types
    from apps.live_control_server.services import native_source_display

    original_display = native_source_display.source_display_metadata
    world = publication_lane.world.world_id
    markdown = '# Opening\nA source-local episode begins.\n# Conclusion\nThe source-local episode ends.\n'
    raw = markdown.encode()
    digest = sha256(raw).hexdigest()
    source = publish_native_text_source_evidence(repository=publication_lane.repo,
        domain_contract=dungeonbuddy_world_domain_contract(),
        semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
        request=NativeTextSourceAdmissionV1(space_id=world, admission_id='covered-markdown-source',
            expected_parent_revision_id=publication_lane.repo.get_head(world).head_revision_id,
            created_at=NOW, body_text=markdown, expected_body_sha256=digest,
            source_classification='dungeonbuddy.source:worldbuilding', authority='primary',
            visibility={'kind':'labels_any', 'labels':[GM_LABEL]}, spans=[dict(client_ref='whole',
                evidence_role='context', start_byte=0, end_byte=len(raw), expected_slice_sha256=digest)]))

    def named_display(items, world_id):
        rows = original_display(items, world_id)
        for item, row in zip(items, rows, strict=True):
            if item.source_artifact.source_artifact_id == source.source_artifact_id:
                row.update(label='source-local episode', status='available')
        return rows

    monkeypatch.setattr(native_source_display, 'source_display_metadata', named_display)
    case = _fresh_case(publication_lane,tmp_path,monkeypatch,None,False,False,False,
        native_body='direct_support',direct_source='covered-batch')
    execution = case.turn.graph_context_execution
    selections = [e for e in execution.events if type(e) in native_selection_types()]
    assert any(any(h.startswith('native-direct-source:') for h in s.selected_handles)
        and any(h.startswith('native-body:') for h in s.selected_handles) for s in selections)
    reads = acquired_body_reads(execution)
    assert reads and all(isinstance(e,NativeDirectSourceObservedV1) for e in reads)
    trace, = case.service.list_context_trace_attempts(world_id=case.world,turn_id=case.turn.turn_id)
    assert not any(e.kind == 'failure' for e in trace.observations)
    assert case.turn.status == 'completed' and case.turn.completion.native_body_citations
    # Reconstruct the actual running prefix after this batch and before the next
    # controller, without changing stored test records or admitting new evidence.
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from application_state.agent_conversation import types as t
    batch = next(s for s in selections if any(h.startswith('native-body:') for h in s.selected_handles))
    stop = next(e.sequence for e in execution.events if e.sequence > batch.sequence
        and isinstance(e,t.ProviderAttemptAuthorizedEventV1))
    prefix = execution.model_copy(update={'events':execution.events[:stop]})
    turn = case.turn.model_copy(update={'status':'running','graph_context_execution':prefix})
    fence = SimpleNamespace(turn=turn, renewer=SimpleNamespace(_lock=RLock(), _session=None))
    nav = NativeBodyNavigation(SimpleNamespace(fence=fence,
        native_corpus_context=case.writer.adapter.native_corpus_context))
    handle = next(h for h in batch.selected_handles if h.startswith('native-body:'))
    assert nav._fulfilled_in_current_selection(handle)
    assert nav.select([handle])['body_text_exposed'] is False
    acquired = acquired_body_reads(prefix)
    read_ids = {read.event_id for read in acquired}

    def assert_unfulfilled(replacement):
        replacements = {read.event_id: read for read in replacement}
        events = tuple(
            replacements.get(event.event_id, event)
            for event in prefix.events
            if event.event_id not in read_ids or event.event_id in replacements
        )
        changed = prefix.model_copy(update={"events": events})
        with monkeypatch.context() as patch:
            patch.setattr(nav.adapter.fence, "turn", turn.model_copy(
                update={"graph_context_execution": changed},
            ))
            assert not nav._fulfilled_in_current_selection(handle)

    assert_unfulfilled(())
    assert_unfulfilled(
        read.model_copy(update={"sequence": batch.sequence - 1}) for read in acquired
    )
    assert_unfulfilled(
        read.model_copy(update={"excerpt": read.excerpt.model_copy(update={
            "section": read.excerpt.section.model_copy(update={"byte_end": 0}),
        })})
        for read in acquired
    )
    # Identical bytes in a distinct source, revision or digest are not fulfillment.
    import json

    for field in ("source_artifact_id", "source_revision_id", "content_sha256"):
        altered = []
        for read in acquired:
            catalog = read.catalog
            source = catalog.source
            key = "artifact_json" if field == "source_artifact_id" else "revision_json"
            value = json.loads(getattr(source, key))
            value[field] = "0" * 64 if field == "content_sha256" else "foreign"
            changed_source = source.model_copy(update={key: json.dumps(value)})
            altered.append(read.model_copy(update={
                "catalog": catalog.model_copy(update={"source": changed_source}),
            }))
        assert_unfulfilled(altered)
    with monkeypatch.context() as patch:
        unselected=batch.model_copy(update={'selected_handles':tuple(h for h in batch.selected_handles if h!=handle)})
        patch.setattr('application_state.agent_conversation.plan_jev_decision.current_selection',lambda _:unselected)
        assert not nav._fulfilled_in_current_selection(handle)


def direct_grant_case(dsn, *, second_selection=False, boundary=False, count=3):
    """Actual SDK selection; metadata grants do not claim that fake sources were read."""
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
    from tests.application_state.test_surface_native_decisions import sdk_case

    def candidates(case):
        authority = case.turn.graph_context_receipt.source_authority
        if not hasattr(case, 'grants'):
            case.grants = tuple(dict(event_id=uuid4(), source_artifact_id=f'artifact:{i}',
                source_revision_id=f'revision:{i}', content_sha256=f'{i:064x}') for i in range(count))
        rows = tuple(RetrievalCandidate(handle=native_direct_source_handle(authority,
            row['source_artifact_id'], row['source_revision_id'], row['content_sha256']),
            label=f'Source {i}', kind='Explicit admitted full-source read; metadata choice, not evidence')
            for i, row in enumerate(case.grants))
        if boundary:
            from hashlib import sha256
            from application_state.agent_conversation.native_corpus import native_corpus_search_handle
            search = RetrievalCandidate(handle=native_corpus_search_handle(sha256(case.turn.user_text.encode()).hexdigest()),
                label='Search source sections', kind='Source lexical navigation; not evidence or semantic completeness')
            return (rows[0], search, *rows[1:])
        return rows

    def settle(case):
        case.turn, _ = commit_grants(case)
        for row in case.grants:
            case.turn, _ = case.service.observe_native_direct_source(case.turn.world_id,
                case.turn.conversation_id, case.turn.turn_id,
                expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
                event_id=uuid4(), authorization_event_id=row['event_id'], read=lambda _: None)
    acquisitions = ((candidates, settle), (candidates, lambda _: None)) if second_selection else ((candidates, lambda _: None),)
    return sdk_case(dsn, native=True, acquisitions=acquisitions, include_final_decision=False)


def grant_snapshot(case):
    import psycopg
    with psycopg.connect(case.dsn) as conn:
        return conn.execute('SELECT revision,graph_context_execution FROM agent.turn WHERE turn_id=%s',
            (case.turn.turn_id,)).fetchone()


def commit_grants(case, grants=None, **overrides):
    return case.service.authorize_native_direct_sources(case.turn.world_id,
        case.turn.conversation_id, case.turn.turn_id,
        **(dict(expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
            grants=case.grants if grants is None else grants) | overrides))


def test_direct_grants_commit_together_and_complete_replay_does_not_advance(application_state_dsn):
    case = direct_grant_case(application_state_dsn)
    before = case.turn
    case.turn, fresh = commit_grants(case)
    assert fresh and case.turn.revision == before.revision + 1
    appended = case.turn.graph_context_execution.events[len(before.graph_context_execution.events):]
    assert len(appended) == 3 and all(type(e) is NativeDirectSourceAuthorizedV1 for e in appended)
    assert [e.event_id for e in appended] == [row['event_id'] for row in case.grants]
    assert [e.sequence for e in appended] == list(range(appended[0].sequence, appended[0].sequence + 3))
    checkpoint = grant_snapshot(case)
    replay, fresh = commit_grants(case)
    assert not fresh and replay == case.turn and grant_snapshot(case) == checkpoint


@pytest.mark.parametrize('count', [1, 2, 9, 10])
def test_group_sizes_keep_individual_unavailable_observations(application_state_dsn, count):
    case = direct_grant_case(application_state_dsn, count=count)
    before = case.turn
    case.turn, fresh = commit_grants(case)
    assert fresh and case.turn.revision == before.revision + 1
    for row in case.grants:
        case.turn, fresh = case.service.observe_native_direct_source(case.turn.world_id,
            case.turn.conversation_id, case.turn.turn_id,
            expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
            event_id=uuid4(), authorization_event_id=row['event_id'], read=lambda _: None)
        assert fresh
    # Grant batching removes only grant commits: every unavailable read still
    # has its own durable observation, without inventing text or recovery.
    assert case.turn.revision == before.revision + count + 1
    added = case.turn.graph_context_execution.events[len(before.graph_context_execution.events):]
    grants = [e for e in added if type(e) is NativeDirectSourceAuthorizedV1]
    observed = [e for e in added if type(e) is NativeDirectSourceObservedV1]
    assert len(grants) == len(observed) == count
    assert [e.authorization_event_id for e in observed] == [e.event_id for e in grants]
    assert all(e.catalog is None and e.failure_code for e in observed)


@pytest.mark.parametrize('mutation', ['duplicate_id', 'duplicate_source', 'foreign', 'reordered', 'partial_replay', 'stale'])
def test_direct_grant_batch_rejects_atomically(application_state_dsn, mutation):
    from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
    case = direct_grant_case(application_state_dsn)
    if mutation == 'partial_replay':
        case.turn, fresh = commit_grants(case, case.grants[:1])
        assert fresh
    grants = [dict(row) for row in case.grants]
    extra = {}
    if mutation == 'duplicate_id':
        grants[1]['event_id'] = grants[0]['event_id']
    elif mutation == 'duplicate_source':
        grants[1] = dict(grants[0], event_id=grants[1]['event_id'])
    elif mutation == 'foreign':
        grants[-1]['source_artifact_id'] = 'artifact:foreign'
    elif mutation == 'reordered':
        grants.reverse()
    elif mutation == 'stale':
        extra['expected_revision'] = case.turn.revision - 1
    before = grant_snapshot(case)
    with pytest.raises((ApplicationStateConflictError, ApplicationStateValidationError)):
        commit_grants(case, tuple(grants), **extra)
    assert grant_snapshot(case) == before


def test_direct_grant_batch_rolls_back_if_durable_return_fails(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import repository as repo
    from application_state.errors import ApplicationStateIntegrityError
    case = direct_grant_case(application_state_dsn)
    before = grant_snapshot(case)
    original = repo.update_graph_execution
    attempted = []

    def rejected_return(*args, **kwargs):
        result = original(*args, **kwargs)
        assert result is not None
        attempted.append(True)
        raise ApplicationStateIntegrityError('Injected durable return rejection')

    monkeypatch.setattr(repo, 'update_graph_execution', rejected_return)
    with pytest.raises(ApplicationStateIntegrityError, match='durable return rejection'):
        commit_grants(case)
    assert attempted and grant_snapshot(case) == before


@pytest.mark.parametrize('mutation', ['changed_content', 'another_controller', 'stale_attempt', 'expired'])
def test_direct_grant_replay_and_claim_fences(application_state_dsn, mutation):
    import psycopg
    from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
    case = direct_grant_case(application_state_dsn, second_selection=mutation == 'another_controller')
    if mutation == 'changed_content':
        case.turn, _ = commit_grants(case)
    grants = tuple(dict(row) for row in case.grants)
    extra = {}
    if mutation == 'changed_content':
        grants[-1]['content_sha256'] = 'f' * 64
    elif mutation == 'stale_attempt':
        extra['expected_attempt'] = case.turn.attempt + 1
    elif mutation == 'expired':
        with psycopg.connect(case.dsn) as conn:
            conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' WHERE turn_id=%s", (case.turn.turn_id,))
    before = grant_snapshot(case)
    with pytest.raises((ApplicationStateConflictError, ApplicationStateValidationError)):
        commit_grants(case, grants, **extra)
    assert grant_snapshot(case) == before


@pytest.mark.parametrize('mutation', ['empty', 'list', 'mixed', 'duplicate'])
def test_native_batch_materializer_has_closed_event_family(application_state_dsn, mutation, monkeypatch):
    from application_state.agent_conversation import native_reads
    from application_state.agent_conversation.native_reads import authorize_direct_sources_locked
    from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
    case = direct_grant_case(application_state_dsn)
    before = grant_snapshot(case)

    def produce(turn, *, grants):
        grants = authorize_direct_sources_locked(turn, grants=grants)
        if mutation == 'empty': return ()
        if mutation == 'list': return list(grants)
        if mutation == 'mixed': return (grants[0], turn.graph_context_execution.events[0])
        return (grants[0], grants[0].model_copy(update={'sequence': grants[0].sequence + 1}))

    monkeypatch.setattr(native_reads, 'authorize_direct_sources_locked', produce)
    with pytest.raises((ApplicationStateConflictError, ApplicationStateValidationError)):
        case.service.authorize_native_direct_sources(case.turn.world_id, case.turn.conversation_id,
            case.turn.turn_id, expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
            grants=case.grants)
    assert grant_snapshot(case) == before


def test_direct_outcomes_settle_once_and_reject_a_partial_replay(application_state_dsn):
    from application_state.errors import ApplicationStateValidationError

    case = direct_grant_case(application_state_dsn, count=7)
    granted, _ = commit_grants(case)
    reads = tuple(dict(event_id=uuid4(), authorization_event_id=row['event_id'], result=None)
                  for row in case.grants)

    def settle(predecessor, outcomes):
        return case.service.observe_native_direct_sources(
            predecessor.world_id, predecessor.conversation_id, predecessor.turn_id,
            expected_revision=predecessor.revision, expected_attempt=predecessor.attempt,
            reads=outcomes,
        )

    updated, fresh = settle(granted, reads[:2])
    assert fresh and updated.revision == granted.revision + 1
    assert [event.authorization_event_id for event in updated.graph_context_execution.events[-2:]] == [
        row['authorization_event_id'] for row in reads[:2]]
    assert all(event.failure_code == 'native_body_unavailable'
               for event in updated.graph_context_execution.events[-2:])
    assert settle(updated, reads[:2]) == (updated, False)
    for changed in (reads, reads[2:], tuple(reversed(reads[:2]))):
        with pytest.raises(ApplicationStateValidationError):
            settle(updated, changed)
    assert case.service.inspect_turn(world_id=updated.world_id, turn_id=updated.turn_id) == updated


def test_native_read_operation_rejects_generic_callback():
    from application_state.agent_conversation.native_reads import _NativeReadOperation
    with pytest.raises(ValueError, match='existing closed producer'):
        _NativeReadOperation(lambda turn: pytest.fail('Generic producer ran'), {})


def test_direct_source_callback_cannot_mutate_retained_grant(application_state_dsn):
    case = direct_grant_case(application_state_dsn, count=1)
    case.turn, _ = commit_grants(case)
    grant = case.grants[0]
    def unavailable(authority):
        # Check alias isolation independently of the model's frozen attribute
        # guard: a retained Python reference still has mutable model storage.
        authority.__dict__['source_revision_id'] = 'changed callback argument'
        return None
    updated, fresh = case.service.observe_native_direct_source(
        case.turn.world_id, case.turn.conversation_id, case.turn.turn_id,
        expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
        event_id=uuid4(), authorization_event_id=grant['event_id'], read=unavailable)
    assert fresh
    retained = next(e for e in updated.graph_context_execution.events if e.event_id == grant['event_id'])
    assert retained.source_revision_id == grant['source_revision_id']
    assert updated.graph_context_execution.events[-1].failure_code == 'native_body_unavailable'


def test_ordinary_multiple_direct_sources_are_granted_before_each_read(publication_lane, tmp_path, monkeypatch):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.plan_jev_decision import current_selection
    from application_state.agent_conversation import AgentConversationService
    adapters, calls, reads = [], [], []
    original_grant = AgentConversationService.authorize_native_direct_sources
    original_read = core.DirectNativeSourceBatch.read

    def grant(service, *args, **kwargs):
        result = original_grant(service, *args, **kwargs)
        calls.append(len(kwargs['grants']))
        return result

    def read(context, **kwargs):
        a = adapters[-1]
        turn = a.service.inspect_turn(world_id=a.world_id, turn_id=a.fence.renewer._turn.turn_id)
        selected = current_selection(turn)
        grants = [e for e in turn.graph_context_execution.events if type(e) is NativeDirectSourceAuthorizedV1
            and e.provider_attempt_id == selected.controller_attempt_id]
        assert len(grants) > 1
        observations = [e for e in turn.graph_context_execution.events if type(e) is NativeDirectSourceObservedV1
            and e.authorization_event_id in {g.event_id for g in grants}]
        assert not observations or max(g.sequence for g in grants) < min(e.sequence for e in observations)
        trace = a.service.list_context_trace_attempts(world_id=a.world_id, turn_id=turn.turn_id)[-1]
        activity = [e for e in trace.observations if e.kind == 'context_decision' and e.policy_version == 'native_source_document_read_progress_v3']
        assert [item.item_ids[0] for item in activity] == [native_direct_source_handle(
            grant.authority, grant.source_artifact_id, grant.source_revision_id, grant.content_sha256,
        ) for grant in grants]
        assert all(item.action == 'expanded' for item in activity)
        reads.append((kwargs['source_artifact_id'], kwargs['source_revision_id']))
        return original_read(context, **kwargs)

    monkeypatch.setattr(AgentConversationService, 'authorize_native_direct_sources', grant)
    monkeypatch.setattr(core.DirectNativeSourceBatch, 'read', read)
    case = _fresh_case(publication_lane, tmp_path, monkeypatch, None, False, False, False,
        native_body='direct_support', direct_source=True,
        native_source_text='# Additional source\nSeparate source evidence.\n',
        before_provider=lambda adapter, _: adapters.append(adapter))
    events = case.turn.graph_context_execution.events
    granted = [e for e in events if type(e) is NativeDirectSourceAuthorizedV1]
    observed = [e for e in events if type(e) is NativeDirectSourceObservedV1]
    assert len(calls) == 1 and calls[0] == len(granted) == len(observed) == len(reads) > 1
    assert reads == [(g.source_artifact_id, g.source_revision_id) for g in granted]
    assert case.turn.status == 'completed' and case.turn.completion.native_body_citations



def test_direct_grant_batch_cannot_cross_selected_search(application_state_dsn):
    from application_state.errors import ApplicationStateValidationError
    case = direct_grant_case(application_state_dsn, boundary=True)
    before = grant_snapshot(case)
    with pytest.raises(ApplicationStateValidationError, match='not consecutive'):
        commit_grants(case)
    assert grant_snapshot(case) == before


def test_mid_group_read_failure_retains_grants_and_prior_observation(publication_lane, tmp_path, monkeypatch):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.native_execution import NativeWriterAuthorizedV1
    original = core.DirectNativeSourceBatch.read
    adapters, reads = [], []

    def failing_read(*args, **kwargs):
        reads.append(kwargs['source_artifact_id'])
        if len(reads) == 2:
            raise RuntimeError('Injected second source read failure')
        return original(*args, **kwargs)

    monkeypatch.setattr(core.DirectNativeSourceBatch, 'read', failing_read)
    with pytest.raises(AssertionError):  # Existing ordinary fixture requires HTTP200.
        _fresh_case(publication_lane, tmp_path, monkeypatch, None, False, False, False,
            native_body='direct_support', direct_source=True,
            native_source_text='# Additional source\nSeparate source evidence.\n',
            before_provider=lambda adapter, _: adapters.append(adapter))
    a = adapters[-1]
    turn = a.service.inspect_turn(world_id=a.world_id, turn_id=a.turn.turn_id)
    events = turn.graph_context_execution.events
    grants = [e for e in events if type(e) is NativeDirectSourceAuthorizedV1]
    observed = [e for e in events if type(e) is NativeDirectSourceObservedV1]
    assert len(reads) == 2 and len(grants) > 1 and len(observed) == 1
    assert observed[0].authorization_event_id == grants[0].event_id
    assert not any(type(e) is NativeWriterAuthorizedV1 for e in events)
    assert turn.status == 'interrupted' and turn.completion is None
    trace = a.service.list_context_trace_attempts(world_id=a.world_id, turn_id=turn.turn_id)[-1]
    queued = [e.item_ids[0] for e in trace.observations if e.kind == 'context_decision'
        and e.policy_version == 'native_source_document_read_progress_v3']
    completed = [e.item_ids[0] for e in trace.observations if e.kind == 'context_decision'
        and e.policy_version == 'native_source_document_read_progress_v2' and e.action == 'retrieved']
    assert queued == [native_direct_source_handle(
        grant.authority, grant.source_artifact_id, grant.source_revision_id, grant.content_sha256,
    ) for grant in grants]
    assert completed == queued[:1]


@pytest.mark.parametrize('component', ['graph_context_receipt', 'graph_context_execution'])
def test_source_callback_mutated_locked_receipt_rejects_before_write(application_state_dsn, monkeypatch, component):
    from application_state.agent_conversation import repository as repo
    from application_state.errors import ApplicationStateValidationError

    case = direct_grant_case(application_state_dsn)
    case.turn, _ = commit_grants(case)
    before = grant_snapshot(case)
    locked = []
    writes = []
    original_lock = repo.lock_turn
    original_update = repo.update_graph_execution

    def lock(*args, **kwargs):
        turn = original_lock(*args, **kwargs)
        locked.append(turn)
        return turn

    def update(*args, **kwargs):
        writes.append(True)
        return original_update(*args, **kwargs)

    def read(_authorization):
        assert locked and locked[-1] is not None
        object.__setattr__(getattr(locked[-1], component),
            'context_receipt_sha256', '0' * 64)
        return None

    monkeypatch.setattr(repo, 'lock_turn', lock)
    monkeypatch.setattr(repo, 'update_graph_execution', update)
    with pytest.raises(ApplicationStateValidationError):
        case.service.observe_native_direct_source(case.turn.world_id,
            case.turn.conversation_id, case.turn.turn_id,
            expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
            event_id=uuid4(), authorization_event_id=case.grants[0]['event_id'], read=read)
    assert not writes
    assert grant_snapshot(case) == before


@pytest.mark.parametrize('component', ['graph_context_receipt', 'graph_context_execution'])
def test_persisted_native_corruption_is_rejected_before_source_io(application_state_dsn, component):
    import psycopg
    from psycopg import sql
    from application_state.errors import ApplicationStateIntegrityError

    case = direct_grant_case(application_state_dsn)
    case.turn, _ = commit_grants(case)
    path = (['provenance_sha256'] if component == 'graph_context_receipt'
            else ['policy', 'source_authority_sha256'])
    with psycopg.connect(case.dsn) as conn:
        conn.execute(sql.SQL("UPDATE agent.turn SET {}=jsonb_set({}, %s::text[], %s::jsonb) "
            "WHERE turn_id=%s").format(sql.Identifier(component), sql.Identifier(component)),
            (path, '"' + '0' * 64 + '"', case.turn.turn_id))
    corrupted = grant_snapshot(case)
    reads = []
    with pytest.raises(ApplicationStateIntegrityError):
        case.service.observe_native_direct_source(case.turn.world_id,
            case.turn.conversation_id, case.turn.turn_id,
            expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
            event_id=uuid4(), authorization_event_id=case.grants[0]['event_id'],
            read=lambda _: reads.append(True))
    assert not reads
    assert grant_snapshot(case) == corrupted


def _budget_fixture(lane, *, body_bytes, substantive_start, extent='valid'):
    from hashlib import sha256
    from types import SimpleNamespace
    raw = b'x' * body_bytes
    digest = sha256(raw).hexdigest()
    def tag(start):
        return dict(schema_term='dungeonbuddy.domain_metadata:world_context_v1', payload=dict(
            context_type='recap_substantive_extent_v1', body_sha256=digest,
            body_bytes=body_bytes, substantive_start_byte=start))
    spans = [dict(client_ref='extent', evidence_role='context', start_byte=0, end_byte=1,
        expected_slice_sha256=sha256(raw[:1]).hexdigest(),
        domain_metadata=[] if extent == 'absent' else [tag(substantive_start)])]
    if extent == 'conflict':
        spans.append(dict(client_ref='conflict', evidence_role='context', start_byte=1, end_byte=2,
            expected_slice_sha256=sha256(raw[1:2]).hexdigest(), domain_metadata=[tag(substantive_start + 1)]))
    admit(lane, body=raw.decode(), recap=True, spans=spans)
    context = prepared(lane)
    source, = list_admitted_native_text_sources(context.access).sources
    return context, source, SimpleNamespace(start_byte=0, end_byte=1)


def test_recap_budget_refuses_session_16_near_whole_range(lane):
    context, source, proof = _budget_fixture(lane, body_bytes=5954, substantive_start=280)
    budget = core.NativeRecapTransferBudget(lambda: context.access)
    proof.start_byte, proof.end_byte = 280, 5954
    assert not budget(source.source_artifact, source.source_revision, proof, 5954)
    proof.end_byte = 280 + 4096
    assert budget(source.source_artifact, source.source_revision, proof, 5954)
    proof.start_byte, proof.end_byte = 281, 4377
    assert not budget(source.source_artifact, source.source_revision, proof, 5954)


def test_recap_budget_refuses_session_14_reassembly_across_adjacent_ranges(lane):
    context, source, proof = _budget_fixture(lane, body_bytes=7471, substantive_start=399)
    budget = core.NativeRecapTransferBudget(lambda: context.access)
    proof.start_byte, proof.end_byte = 399, 666
    assert budget(source.source_artifact, source.source_revision, proof, 7471)
    proof.start_byte, proof.end_byte = 666, 7471
    assert not budget(source.source_artifact, source.source_revision, proof, 7471)
    proof.end_byte = 4096
    assert budget(source.source_artifact, source.source_revision, proof, 7471)
    proof.start_byte, proof.end_byte = 4096, 7471
    assert not budget(source.source_artifact, source.source_revision, proof, 7471)
    assert core.NativeRecapTransferBudget(lambda: context.access)(
        source.source_artifact, source.source_revision, proof, 7471,
    )


def test_recap_budget_overlap_and_cumulative_coverage(lane):
    context, source, proof = _budget_fixture(lane, body_bytes=10000, substantive_start=100)
    budget = core.NativeRecapTransferBudget(lambda: context.access)
    proof.start_byte, proof.end_byte = 100, 2600
    assert budget(source.source_artifact, source.source_revision, proof, 10000)
    proof.start_byte, proof.end_byte = 2100, 3600
    assert budget(source.source_artifact, source.source_revision, proof, 10000)
    proof.start_byte, proof.end_byte = 3600, 4300
    assert not budget(source.source_artifact, source.source_revision, proof, 10000)


@pytest.mark.parametrize('extent', ['absent', 'conflict'])
def test_recap_budget_refuses_unverified_extent(lane, extent):
    context, source, proof = _budget_fixture(lane, body_bytes=100, substantive_start=10, extent=extent)
    proof.start_byte, proof.end_byte = 10, 20
    assert not core.NativeRecapTransferBudget(lambda: context.access)(
        source.source_artifact, source.source_revision, proof, 100)


def test_direct_nomination_skips_oversized_best_before_opening(lane, monkeypatch):
    from hashlib import sha256
    from dungeonmind.contracts.vnext.native_source import NativeTextSpanPin

    raw = b'bridge ' + b'x' * 9993
    digest = sha256(raw).hexdigest()
    annotation = lambda kind: [dict(schema_term='dungeonbuddy.domain_metadata:world_context_v1',
        payload=kind)]
    def span(ref, start, end, metadata):
        return dict(client_ref=ref, evidence_role='context', start_byte=start, end_byte=end,
            expected_slice_sha256=sha256(raw[start:end]).hexdigest(), domain_metadata=annotation(metadata))
    receipt = admit(lane, body=raw.decode(), recap=True, spans=[
        span('extent', 0, 1, dict(context_type='recap_substantive_extent_v1', body_sha256=digest,
            body_bytes=len(raw), substantive_start_byte=0)),
        span('oversized', 0, 5000, dict(context_type='recap_passage', planned=False)),
        span('small', 0, 7, dict(context_type='recap_passage', planned=False)),
    ])
    context = prepared(lane)
    source, = list_admitted_native_text_sources(context.access).sources
    metadata = lane.repo.get_native_source_publication_source('world:test', receipt.admission_id)[1]
    pins = {proof.end_byte: NativeTextSpanPin(evidence_ref_id=proof.evidence_ref_id,
        source_artifact_id=receipt.source_artifact_id, source_revision_id=receipt.source_revision_id,
        content_sha256=digest, span_id=proof.span_id, start_byte=proof.start_byte,
        end_byte=proof.end_byte, slice_sha256=proof.slice_sha256) for proof in metadata}
    monkeypatch.setattr(core, 'search_admitted_native_spans', lambda *_a, **_k: SimpleNamespace(matches=(
        SimpleNamespace(pin=pins[5000], matched_terms=('bridge', 'guard')),
        SimpleNamespace(pin=pins[7], matched_terms=('bridge',)),)))
    requested = []
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), requested)
    result = core._read_recap_passage(context, source, 'bridge guard',
        reserve_transfer=core.NativeRecapTransferBudget(lambda: context.access))
    assert result[1].text == 'bridge '
    assert len(requested) == 1 and requested[0][0][2] == pins[7].span_id


@pytest.mark.parametrize('surface, preserve', [
    ('plan', None), ('build', None), ('play', None), ('plan', 'named'),
    ('plan', 'contextual'), ('plan', 'adopted'), ('plan', 'no-section'),
])
def test_ballot_defers_whole_source_only_while_its_smaller_section_is_offered(lane, monkeypatch, surface, preserve):
    from dataclasses import replace
    from application_state.agent_conversation import native_corpus
    from application_state.agent_conversation.native_corpus import native_body_handle
    from apps.live_control_server.services.corpus_source_navigation import _navigation_view
    from tests.test_native_reference_navigation import navigation
    from tests.test_surface_native_execution import component

    nav, catalog, _ = navigation(lane, human=preserve == 'adopted')
    context, _ = component(surface, unavailable=True)
    nav.adapter.fence.turn.graph_context_receipt = context.model_copy(update={
        'source_authority': nav.adapter.native_corpus_context.authority})
    view = replace(_navigation_view(nav.adapter.fence.turn), scope_sha256='a'*64)
    raw = nav.offered(view=view)
    whole = next(row.handle for row in raw if row.kind ==
        'Explicit admitted full-source read; metadata choice, not evidence')
    section = native_body_handle(catalog.catalog_sha256, catalog.sections[0].section_id)
    assert section in {row.handle for row in raw}
    if preserve in ('named', 'contextual'):
        pair, _, _ = nav._direct_sources[whole]
        nav._source_display[pair]['label'] = 'The Gazette'
        question = 'Read The Gazette in full.'
        if preserve == 'named':
            view.turn.user_text = question
        else:
            monkeypatch.setattr(native_corpus, 'contextual_source_request',
                                lambda *_: SimpleNamespace(query=question, lexical_query=question))
    if preserve == 'no-section':
        events = view.turn.graph_context_execution.events
        search_index, = (i for i, event in enumerate(events)
                         if isinstance(event, native_corpus.NativeBodySearchObservedV1))
        search = events[search_index]
        # Keep only the already-observed section in the real search catalogue.
        remaining = tuple(hit for hit in search.matches if hit.section_id == catalog.sections[1].section_id)
        events[search_index] = search.model_copy(update={'matches': remaining})
        view = replace(_navigation_view(view.turn), scope_sha256='a'*64)
        raw = nav.offered(view=view)
        assert whole in {row.handle for row in raw}
        assert all(row.kind != 'Exact source section' for row in raw)

    ballot = nav.ballot_offers(view=view)
    handles = [row.handle for row in ballot]
    assert len(handles) == len(set(handles))
    if preserve is not None:
        assert whole in handles
        return
    assert section in handles and whole not in handles
    assert nav.expansion_handle(view) in handles
    # The unfiltered inventory remains available to retained selections and recovery.
    assert whole in {row.handle for row in nav.offered(view=view)}

    # The same scope-bound metadata choice restores the original raw offer.
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
    view.turn.graph_context_execution.events.append(NativeRetrievalSelectedV1.model_construct(
        operation='select_candidates', selected_handles=(nav.expansion_handle(view),)))
    expanded_view = replace(_navigation_view(view.turn), scope_sha256='a'*64)
    expanded = [row.handle for row in nav.ballot_offers(view=expanded_view)]
    assert whole in expanded and section in expanded
    assert len(expanded) == len(set(expanded))


def test_ballot_preserves_whole_source_without_search(lane):
    from dataclasses import replace
    from apps.live_control_server.services.corpus_source_navigation import _navigation_view
    from tests.test_native_reference_navigation import navigation
    from tests.test_surface_native_execution import component

    nav, _, _ = navigation(lane, human=False, search=False)
    context, _ = component('plan', unavailable=True)
    nav.adapter.fence.turn.graph_context_receipt = context.model_copy(update={
        'source_authority': nav.adapter.native_corpus_context.authority})
    view = replace(_navigation_view(nav.adapter.fence.turn), scope_sha256='a'*64)
    assert nav.ballot_offers(view=view) == nav.offered(view=view)
