"""Direct source choices reuse Core admission and native body writer/citation owners."""
import asyncio
import json
from contextlib import ExitStack
from types import SimpleNamespace
from uuid import uuid4

import pytest
from dungeonmind.application.vnext import list_admitted_native_text_sources
from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
from application_state.agent_conversation.native_corpus import (
    NativeDirectSourceAuthorizedV1, NativeDirectSourceObservedV1,
    NativeBodySearchAuthorizedV1, acquired_body_catalogs,
    validate_native_body_events, native_direct_source_handle,
)
from tests.test_native_corpus_source_access import lane as lane, admit, GM, BODY


def install_recap_passage_reader(monkeypatch, view_type, requested):
    from tests.test_native_plan_assertions import install_passage_reader
    install_passage_reader(monkeypatch, view_type, requested)
    batch = view_type.read_native_evidence_spans
    def read_passages(view, keys, *, allow, transfer_waves, reserve_transfer=None, reuse_transfer=None):
        assert transfer_waves in (1, 4)
        # The memory fixture loads verified source records to simulate bounded reads.
        return batch(view, keys, allow=allow, transfer_waves=4, reserve_transfer=reserve_transfer,
                     reuse_transfer=reuse_transfer)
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


def test_captured_recap_reuse_stays_with_the_charged_source_and_byte_extent():
    from dungeonmind.contracts.vnext.native_source import NativeTextSpanPin

    artifact = SimpleNamespace(source_artifact_id='artifact', source_classification='dungeonbuddy.source:session_recap')
    revision = SimpleNamespace(source_revision_id='revision', content_sha256='a' * 64)
    budget = core.NativeRecapTransferBudget(lambda: None)
    budget._extents = {('artifact', 'revision'): (revision.content_sha256, 100, 0)}
    text = 'a🌿z'
    captured = NativeTextSpanPin(evidence_ref_id='lexical', span_id='lexical', source_artifact_id='artifact',
        source_revision_id='revision', content_sha256=revision.content_sha256,
        start_byte=10, end_byte=16, slice_sha256='b' * 64)
    passages = ((SimpleNamespace(span_pin=captured, body_bytes=100), SimpleNamespace(text=text)),)
    budget.remember_captured_passages(passages)
    assert budget.reuse_transfer is None

    assert budget.reserve(artifact, revision, captured, 100)
    budget.remember_captured_passages(passages)
    reuse = budget.reuse_transfer
    support = captured.model_copy(update={'evidence_ref_id': 'graph', 'span_id': 'graph', 'start_byte': 11, 'end_byte': 15})
    assert reuse(artifact, revision, support, 100) == '🌿'.encode('utf-8')
    assert reuse(artifact, revision, support.model_copy(update={'start_byte': 9}), 100) is None
    assert reuse(artifact, revision, support, 101) is None
    wrong_revision = SimpleNamespace(source_revision_id='revision', content_sha256='c' * 64)
    assert reuse(artifact, wrong_revision, support, 100) is None
    assert budget._charged == {('artifact', 'revision', revision.content_sha256): 6}


@pytest.mark.parametrize('mode', ['fallback', 'no-pending', 'parent-fits', 'geometry-mismatch', 'unavailable'])
def test_direct_adjacent_passage_uses_only_a_budget_refused_nomination(monkeypatch, mode):
    from dungeonmind.contracts.vnext.native_source import NativeTextSpanPin
    from application_state.agent_conversation.native_corpus import native_body_handle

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
        return SimpleNamespace(passages=(None if mode == 'unavailable' else SimpleNamespace(pin=proof),))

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
        return core._read_selected_passage(fresh, source, 'what happened at the gate wall?',
            reserve_transfer=budget, captured_passages=captured, pending_section_handles=pending)

    if mode == 'geometry-mismatch':
        with pytest.raises(ValueError, match='differs from its published geometry'):
            read()
        assert calls == [('cached', 'parent'), ('shorter',)]
    elif mode in {'fallback', 'unavailable'}:
        assert read() == ('cached' if mode == 'unavailable' else 'shorter')
        assert calls == [('cached', 'parent'), ('shorter',), 'shorter']
    else:
        assert read() == 'cached'
        assert calls == [('cached', 'parent')]


@pytest.mark.parametrize('match', [True, False], ids=['published-support', 'no-match'])
@pytest.mark.parametrize('registered', [True, False])
def test_direct_recap_reads_only_matching_published_passage(lane, monkeypatch, match, registered):
    from hashlib import sha256
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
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
                   _recap_source_spans(body, raw, sha256(raw).hexdigest())[0]],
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
    from types import SimpleNamespace

    from apps.live_control_server.services.corpus_source_navigation import (
        NativeBodyNavigation,
    )

    nav = NativeBodyNavigation(SimpleNamespace(
        fence=None, native_corpus_context=context, native_source_authority=context.authority,
        request=SimpleNamespace(message="Who repaired the bridge?"),
    ))
    legacy = native_direct_source_handle(context.authority, **selection)
    marked = native_direct_source_handle(context.authority, passage_only=True, **selection)
    offered = {row.handle for row in nav.offered()}
    assert marked in offered and legacy not in offered
    selection_event = SimpleNamespace(selected_handles=(legacy,))
    assert not nav.legacy_passage_sources(selection_event, eligible=set())
    recovered = nav.legacy_passage_sources(selection_event, eligible=offered)
    assert recovered[legacy] == nav._source_choices()[marked]
    assert legacy not in nav._source_choices()
    assert not requested
    result = core.read_direct_native_source(context, authority=context.authority,
        user_text='Who repaired the bridge?' if match else 'Where is the observatory?', **selection)
    if not match:
        assert result is None
        assert not requested
        return
    assert len(requested) == 1 and len(requested[0]) == 1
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

    reservation = core.NativeRecapTransferBudget(lambda: context.access).reserve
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

    if registered:
        _check_recap_record_scope(monkeypatch, context, reopen, excerpt.text)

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


def _check_recap_record_scope(monkeypatch, context, reopen, expected):
    from contextlib import contextmanager
    from dataclasses import replace

    context = replace(context, record_catalog=True)
    events = []

    @contextmanager
    def connection():
        events.append('open')
        try:
            yield
        finally:
            events.append('close')

    refresh = core.refresh_native_text_source_access_context

    def release(**kwargs):
        events.append('release')
        return refresh(**kwargs)

    with monkeypatch.context() as patch:
        db = SimpleNamespace(reuse_record_read_connection=connection)
        patch.setattr(type(context.repository), 'record_database', db, raising=False)
        patch.setattr(core, 'refresh_native_text_source_access_context', release)
        assert core.reopen_published_recap_passages(context, **reopen) == (expected,)
        assert events == ['open', 'release', 'close']

        def withdrawn(**kwargs):
            events.append('withdrawn')
            raise PermissionError('source withdrawn')

        patch.setattr(core, 'refresh_native_text_source_access_context', withdrawn)
        with pytest.raises(ValueError, match='Selected source authority is unavailable'):
            core.reopen_published_recap_passages(context, **reopen)
        assert events[-3:] == ['open', 'withdrawn', 'close']

        def unavailable():
            raise core.PersistenceUnavailableError('connection setup failed')

        db.reuse_record_read_connection = unavailable
        patch.setattr(core, 'refresh_native_text_source_access_context', release)
        assert core.reopen_published_recap_passages(context, **reopen) == (expected,)
        assert events[-1] == 'release'


def test_adjacent_prefix_late_match(monkeypatch):
    refs = list(range(core.MAX_NATIVE_SPAN_SEARCH_CANDIDATES + 1))
    waves = []
    pin = SimpleNamespace(evidence_ref_id=refs[-1], start_byte=refs[-1], end_byte=refs[-1]+2,
                          source_artifact_id='a', source_revision_id='r', content_sha256='s')

    def search(access, batch, tokens, *, max_matches):
        waves.extend(batch)
        match = SimpleNamespace(pin=pin, matched_terms=tokens)
        return SimpleNamespace(matches=[match] if refs[-1] in batch else [])

    monkeypatch.setattr(core, 'search_admitted_native_spans', search)
    monkeypatch.setattr(core, '_recap_annotations', lambda access, ref: [
        dict(context_type=core.ADJACENT_RECAP_PASSAGE, parent_start_byte=0, parent_end_byte=5000,
             start_byte=ref, end_byte=ref+2)])
    budget = SimpleNamespace(allows_adjacent_prefix=lambda *args: True)
    assert core._nominate_adjacent_recap_prefix(None, refs, ('a','r','s'), {(0,5000)}, [('gate',)], budget) == pin
    assert waves == refs


@pytest.mark.parametrize('grouped', [False, True])
def test_direct_legacy_recap_searches_past_first_wave_before_opening_text(lane, monkeypatch, grouped):
    from datetime import timedelta
    from hashlib import sha256
    from itertools import batched

    from dungeonmind.application.vnext import publish_native_source_evidence_extension
    from dungeonmind.contracts.vnext.native_source import MAX_NATIVE_TEXT_SPANS, NativeSourceEvidenceExtensionV1
    from graph_memory.vnext.domain_runtime import GM_LABEL
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
    from tests.test_native_corpus_source_access import NOW

    lines = [f"Landmark{i:03d} lies here.\n" for i in range(core.MAX_NATIVE_SPAN_SEARCH_CANDIDATES + 1)]
    body = "".join(lines) + "Unrelated closing notes."
    raw = body.encode()
    digest = sha256(raw).hexdigest()
    spans = [_recap_source_spans(body, raw, digest)[0]]
    offset = 0
    tags = [dict(schema_term='dungeonbuddy.domain_metadata:world_context_v1',
                 payload={'context_type': 'recap_passage', 'planned': False})] if grouped else []
    for i, line in enumerate(lines):
        data = line.encode()
        spans.append(dict(client_ref=f"entry-{i}", domain_metadata=tags, evidence_role="support",
                          start_byte=offset, end_byte=offset + len(data),
                          expected_slice_sha256=sha256(data).hexdigest()))
        offset += len(data)

    options = {}
    if grouped:
        options['origin'] = dict(namespace='dungeonbuddy.app-recap-source.v1', object_id='large', revision_id='1')
        spans.append(dict(client_ref="legacy", evidence_role="support", start_byte=offset, end_byte=len(raw),
                          expected_slice_sha256=sha256(raw[offset:]).hexdigest()))
    batches = batched(spans, MAX_NATIVE_TEXT_SPANS)
    receipt = admit(lane, "legacy-recap", body=body, recap=True, spans=list(next(batches)), **options)
    bindings = list(receipt.bindings[1:])
    previous = receipt
    for i, chunk in enumerate(batches, 1):
        previous = publish_native_source_evidence_extension(repository=lane.repo, domain_contract=lane.domain,
            semantic_profile=lane.profile, audience_labels=[GM_LABEL],
            request=NativeSourceEvidenceExtensionV1(space_id='world:test', extension_id=f'additional-{i}',
                original_admission_id=receipt.admission_id, source_artifact_id=receipt.source_artifact_id,
                source_revision_id=receipt.source_revision_id, expected_body_sha256=digest,
                expected_parent_revision_id=lane.repo.get_head("world:test").head_revision_id,
                expected_source_authority_epoch=previous.source_authority_epoch, created_at=NOW + timedelta(seconds=i),
                spans=list(chunk)))
        bindings.extend(previous.bindings)
    by_entry = {f"entry-{i}": line for i, line in enumerate(lines)}
    by_ref = {b.evidence_ref_id: by_entry[b.client_ref] for b in bindings if b.client_ref in by_entry}
    last = max(by_ref)
    assert len(by_ref) == len(lines)
    expected = by_ref[last]
    if grouped:
        other_body = 'North gate.\n\nThe bells are silent.\n'
        other_raw = other_body.encode()
        other_digest = sha256(other_raw).hexdigest()
        other = admit(lane, 'smaller', body=other_body, recap=True,
            origin=dict(namespace='dungeonbuddy.app-recap-source.v1', object_id='small', revision_id='1'),
            spans=_recap_source_spans(other_body, other_raw, other_digest))
        keys = ((receipt.source_artifact_id, receipt.source_revision_id, digest),
                (other.source_artifact_id, other.source_revision_id, other_digest))
    context = prepared(lane)
    requested = []
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), requested)
    if grouped:
        budget = core.NativeRecapTransferBudget(lambda: context.access)
        with ExitStack() as scope:
            batch = core.DirectNativeSourceBatch(context, context.authority, scope,
                reserve_transfer=budget.reserve, transfer_budget=budget)
            assert batch.read_published_group(keys, user_text='closing').results == (None, None)
            assert not requested
            result, absent = batch.read_published_group(keys, user_text=expected.split()[0]).results
            assert absent is None
    else:
        result = core.read_direct_native_source(context, authority=context.authority,
            source_artifact_id=receipt.source_artifact_id, source_revision_id=receipt.source_revision_id,
            content_sha256=digest, user_text=expected.split()[0])
    assert result is not None
    catalog, excerpt = result
    assert catalog.span_pin.evidence_ref_id == last and excerpt.text == expected
    assert len(requested) == 1 and len(requested[0]) == 1
    assert requested[0][0][2] == catalog.span_pin.span_id


def prepared(lane):
    return core.prepare_native_source_context(managed_world_id=lane.bound.managed_world_id,
        principal=GM, repository=lane.repo, resolve_identity=lambda _: lane.bound)


def test_direct_recap_group_reuses_only_current_admitted_exact_passages(lane, monkeypatch):
    from hashlib import sha256
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans

    bodies = [f'Drawbridge {name} was raised.\n\nThe following day brought heavy rain and the festival was postponed.\n'
              for name in ('north', 'south')]
    from apps.live_control_server.integrations.dungeonmind import build_recap_origin as origins
    calls = []
    links = {}

    def selected_links(world, sources):
        calls.append([origin.object_id for origin, _ in sources])
        return links

    monkeypatch.setattr(origins, "accessible_links", selected_links)
    keys = []
    for index, body in enumerate(bodies):
        raw = body.encode()
        digest = sha256(raw).hexdigest()
        artifact = f'artifact:recap:build:bridge-{index}'
        links[artifact, '1', digest] = dict(object_revision=1, page_revision=1, current_sha256=digest,
                                           recap_session=None)
        receipt = admit(lane, f'bridge-{index}', body=body, recap=True,
            origin={'namespace': 'dungeonbuddy.app-recap-source.v1', 'object_id': artifact, 'revision_id': '1'},
            spans=_recap_source_spans(body, raw, digest))
        keys.append((receipt.source_artifact_id, receipt.source_revision_id, digest))
    context = prepared(lane)
    requested = []
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), requested)
    budget = core.NativeRecapTransferBudget(lambda: context.access)
    north = context.direct_source_index[keys[0]]
    published, _, _ = core._direct_recap_refs(context, north)
    nominated = core._nominate_direct_recap(context, north, {'drawbridge', 'raised'}, published).pin
    reference = nominated.evidence_ref_id
    ((catalog, excerpt),), complete = core._open_recap_passages(
        context, context.access, {reference: north}, (reference,), reserve_transfer=budget.reserve,
    )
    assert complete
    width = nominated.end_byte - nominated.start_byte
    prior = SimpleNamespace(start_byte=0, end_byte=catalog.body_bytes - 2 * width)
    assert prior.end_byte > 0
    assert budget.reserve(north.source_artifact, north.source_revision, prior, catalog.body_bytes)
    captured = {reference: (catalog, excerpt.text)}

    calls.clear()
    requested.clear()
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(context, context.authority, scope,
            reserve_transfer=budget.reserve, transfer_budget=budget, captured_passages=captured)
        group = batch.read_published_group(tuple(keys), user_text='Drawbridge raised?')
        assert calls == [["artifact:recap:build:bridge-0", "artifact:recap:build:bridge-1"]]
        assert group.deferred_slots == frozenset()
        assert group.results[0] == (catalog, excerpt)
        assert group.results[1][1].text.startswith('Drawbridge south')
        assert len(requested) == 1 and [key[0] for key in requested[0]] == [keys[1][0]]

    admit(lane, 'advance-source-authority')
    requested.clear()
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(context, context.authority, scope, captured_passages=captured)
        group = batch.read_published_group(tuple(keys), user_text='Drawbridge raised?')
        assert group.epoch > catalog.authority.acquisition_epoch
        assert group.results[0][0].span_pin == catalog.span_pin
        assert group.results[0][1].text == excerpt.text
        assert len(requested) == 1 and [key[0] for key in requested[0]] == [key[0] for key in keys]

        lane.repo.withdraw_native_source(space_id=lane.bound.native_world_id,
            source_artifact_id=keys[0][0], source_revision_id=keys[0][1])
        requested.clear()
        group = batch.read_published_group(tuple(keys), user_text='Drawbridge raised?')
        assert group.results[0] is None and group.results[1] is not None
        assert len(requested) == 1 and [key[0] for key in requested[0]] == [keys[1][0]]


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
        direct = core.DirectNativeSourceBatch(context, context.authority, scope, reserve_transfer=transfers.reserve)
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
        (followup,), reserve_transfer=transfers.reserve)
    assert complete
    next_catalog, next_excerpt = passages[0]
    assert next_excerpt.text.strip() == 'The party searched the tower.'
    assert core.reopen_published_recap_passage(context, authority=context.authority,
        catalog=next_catalog, principal=GM) == next_excerpt.text


@pytest.mark.parametrize('route', ['named-legacy', 'named-miss', 'named-scope-only', 'named-specific', 'clarified-name', 'clarified-placement',
    'broad-published', 'broad-extension', 'event-enabled', 'event-only', 'contextual-published'])
def test_recap_capture_excludes_unrelated_body_and_marks_partial(lane, monkeypatch, route):
    from dataclasses import replace
    from datetime import timedelta
    from hashlib import sha256
    from dungeonmind.application.vnext import publish_native_source_evidence_extension, publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeSourceEvidenceExtensionV1, NativeTextSourceAdmissionV1
    from graph_memory.vnext.domain_runtime import GM_LABEL
    from tests.test_native_corpus_source_access import NOW
    from apps.live_control_server.services import native_source_display
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans

    published = not route.startswith('named-') and not route.startswith('clarified-')
    event_offers = route.startswith('event-')
    body = (('---\ntitle: Fixture recap\n---\n\n' if published else '')
            + 'Préface.\n\nÉphanna repaired the bridge.\n\nThe guard saw the bridge.\n\nTail.\n')
    raw = body.encode()
    body_sha256 = sha256(raw).hexdigest()
    fragments = ('Éphanna repaired the bridge.\n', 'The guard saw the bridge.\n')
    root = _recap_source_spans(body, raw, body_sha256)[0]
    spans = [root.model_copy(update={"domain_metadata": [
        tag for tag in root.domain_metadata if tag.payload["context_type"] == core.SUBSTANTIVE_EXTENT]})]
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
    def check_full(*args, **kwargs):
        pytest.fail('Factual search opened a whole source')
    monkeypatch.setattr(core, 'open_admitted_native_text', check_full)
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
    question = ('Where was the missing caravan in Session 9 recap?' if route == 'named-miss'
                else 'Who saw the guard in Session 9 recap?' if route == 'named-specific'
                else 'Where did the caravan disappear?' if route == 'event-only'
                else 'What happened to the bridge?' if published
                else 'What happened to the bridge in Session 9 recap?')
    if route.startswith('clarified-'):
        from types import SimpleNamespace as Record
        from application_state.agent_conversation.native_corpus import contextual_source_request

        inputs = ('What happened to the bridge?', 'Session 9 recap')
        if route == 'clarified-placement':
            inputs += ('After the first paragraph.',)
        action = Record(clarification_inputs=inputs, intent=Record(message=inputs[-1]))
        request = contextual_source_request(Record(policy=Record(action=action), events=()), inputs[-1])
        capture = core.capture_native_sources(managed_world_id='managed', principal=GM, prepared=context,
            user_text=request.lexical_query, source_scope_text=request.query)
    elif route == 'named-scope-only':
        capture = core.capture_native_sources(managed_world_id='managed', principal=GM, prepared=context,
            user_text=None, source_scope_text='Session 9 recap')
    elif route == 'contextual-published':
        capture = core.capture_native_sources(managed_world_id='managed', principal=GM, prepared=context,
            user_text='Éphanna repaired',
            source_scope_text='Verify the exact wording about what Éphanna repaired in the played records. Return one passage.')
    else:
        capture = core.capture_native_sources(managed_world_id='managed', principal=GM, prepared=context,
            user_text=question)
    if route in {'named-miss', 'named-scope-only'}:
        assert not requested and not capture.published_recaps and capture.published_recaps_incomplete
        return
    assert requested and capture.published_recaps_incomplete
    expected = fragments[:1] if route in {'event-only', 'contextual-published'} else fragments
    if route == 'named-specific':
        expected = fragments[1:]
    assert {excerpt.text for _, excerpt in capture.published_recaps} == set(expected)
    assert all(catalog.span_pin.start_byte > 0 for catalog, _ in capture.published_recaps)
    assert not capture.bodies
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
    admit(lane, body='A guard reported it.\nAnother unrelated report with a sufficiently long second line to remain separate.\n')
    context = prepared(lane)
    selection = target(context)
    admit(lane, 'later', body='# Elsewhere\nNot the requested source.\n')
    opened = []
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), opened)
    monkeypatch.setattr(core, 'open_admitted_native_text', lambda *_: pytest.fail('Whole source read'))
    assert target(context) == selection and not opened
    catalog, excerpt = core.read_direct_native_source(context, authority=context.authority,
        user_text="guard", **selection)
    assert excerpt.text == "A guard reported it.\n" and len(opened) == 1
    assert catalog.authority.acquisition_epoch > context.authority.acquisition_epoch
    assert catalog.authority.revision_id == context.authority.revision_id
    assert catalog.source.campaign_scope == catalog.source.session_scope == 'unestablished'


def test_direct_batch_reuses_selection_indexes_and_builds_each_verified_result_once(lane, monkeypatch):
    from application_state.agent_conversation import native_corpus
    from apps.live_control_server.services import native_source_display

    admit(lane, body='A guard reported it.\nAnother unrelated report with a sufficiently long second line to remain separate.\n')
    admit(lane, 'second', body='Independent evidence.\nSomething unrelated with another sentence.\n')
    context = prepared(lane)
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), [])
    original_build = native_corpus.build_published_page_passage
    original_list = core.list_admitted_native_text_sources
    original_refresh = core.refresh_native_text_source_access_scope
    original_presentation = native_source_display.captured_source_presentation
    calls = []
    displayed = []

    def count_list(access):
        calls.append('catalog')
        return original_list(access)

    def count_refresh(**fields):
        calls.append('refresh')
        return original_refresh(**fields)

    def count_build(*args, **kwargs):
        calls.append('build')
        return original_build(*args, **kwargs)

    def presentation(items, world_id):
        displayed.append(tuple((item.source_artifact.source_artifact_id, item.source_revision.source_revision_id)
                               for item in items))
        return original_presentation(items, world_id)

    monkeypatch.setattr(core, 'list_admitted_native_text_sources', count_list)
    monkeypatch.setattr(core, 'refresh_native_text_source_access_scope', count_refresh)
    monkeypatch.setattr(native_corpus, 'build_published_page_passage', count_build)
    monkeypatch.setattr(native_source_display, 'captured_source_presentation', presentation)
    targets = [
        dict(source_artifact_id=item.source_artifact.source_artifact_id,
             source_revision_id=item.source_revision.source_revision_id,
             content_sha256=item.source_revision.content_sha256)
        for item in context.admitted_source_metadata
    ]
    results = []
    for selection in targets:
        with ExitStack() as scope:
            batch = core.DirectNativeSourceBatch(context, context.authority, scope)
            results.append(batch.read(**selection, user_text="guard independent"))
    assert calls == ['catalog', 'refresh', 'build', 'refresh', 'build']
    assert displayed == [((target['source_artifact_id'], target['source_revision_id']),) for target in targets]
    monkeypatch.setattr(native_corpus, 'build_published_page_passage', original_build)
    for (catalog, excerpt), selection in zip(results, targets, strict=True):
        assert catalog.source.revision.content_sha256 == selection['content_sha256']
        assert excerpt.text in {"A guard reported it.\n", "Independent evidence.\n"}


def test_direct_batch_refreshes_admission_after_source_epoch_changes(lane, monkeypatch):
    admit(lane, body='A guard reported it.\nAnother unrelated report with a sufficiently long second line to remain separate.\n')
    context = prepared(lane)
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), [])
    selection = target(context)
    epochs = []

    original_list = core.list_admitted_native_text_sources

    def count_list(access):
        epochs.append(access.source_view.epoch)
        return original_list(access)

    monkeypatch.setattr(core, 'list_admitted_native_text_sources', count_list)
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(context, context.authority, scope)
        first, _ = batch.read(**selection, user_text="guard independent")
        admit(lane, 'later', body='# Later source\n\nIndependent evidence.\n')
        second, _ = batch.read(**selection, user_text="guard independent")
        repeat, _ = batch.read(**selection, user_text="guard independent")
    assert second.authority.acquisition_epoch > first.authority.acquisition_epoch
    assert repeat.authority == second.authority
    assert epochs == [first.authority.acquisition_epoch, second.authority.acquisition_epoch]


@pytest.mark.parametrize('outcome', ['match', 'authority-changed', 'revoked', 'wrong-revision'])
def test_worldbuilding_batch_matches_singles_or_refuses_changed_source(lane, monkeypatch, outcome):
    admit(lane, body='The session concluded.\nAnother unrelated report with a sufficiently long second line to remain separate.\n')
    admit(lane, 'second', body='The recap appeared.\nSomething unrelated with another sentence.\n')
    context = prepared(lane)
    choices = tuple(reversed(tuple(context.direct_source_index)))
    a, b = choices
    waves = []
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), waves)
    original = core.open_admitted_native_evidence_spans

    def physical_wave(*args, **kwargs):
        rows = original(*args, **kwargs)
        if outcome == 'wrong-revision':
            return SimpleNamespace(passages=tuple(reversed(rows.passages)))
        if outcome == 'authority-changed':
            admit(lane, 'later', body='# Later\n\nNew authority epoch.\n')
        if outcome == 'revoked':
            lane.repo.withdraw_native_source(space_id=context.access.space_id,
                source_artifact_id=b[0], source_revision_id=b[1])
        return rows

    query = "session recap unrelatedterm"
    with ExitStack() as scope:
        batch = core.DirectNativeSourceBatch(context, context.authority, scope)
        def read_exact(key):
            return batch.read(source_artifact_id=key[0], source_revision_id=key[1], content_sha256=key[2],
                              user_text=query)

        expected = tuple(read_exact(key) for key in choices)
        assert all(expected)
        waves.clear()
        with monkeypatch.context() as probe:
            probe.setattr(core, 'open_admitted_native_evidence_spans', physical_wave)
            batch = core.DirectNativeSourceBatch(context, context.authority, scope)
            opened = batch.read_worldbuilding_group(choices, user_text=query)
        batch = core.DirectNativeSourceBatch(context, context.authority, scope)
        assert len(waves) == 1 and len(waves[0]) == 2
        if outcome == 'match':
            assert opened.results == expected and not opened.deferred_slots
        elif outcome == 'revoked':
            assert opened is None and read_exact(b) is None
            assert read_exact(a)[1].text == expected[0][1].text
        else:
            assert opened is None
            assert all(read_exact(key)[1].text == prior[1].text for key, prior in zip(choices, expected, strict=True))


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
        # Reconstitute the original full-source observation at the later epoch.
        from tests.archived_native_sources import archived_sources
        from application_state.agent_conversation.native_corpus import build_native_full_document
        fresh = core._refresh_native_context(source_context, authority=context.source_authority, principal=GM)
        snapshot = archived_sources(fresh)
        member = next(m for m in snapshot.members if m.artifact.source_artifact_id == grant.source_artifact_id)
        catalog, excerpt = build_native_full_document(snapshot.authority, member,
            snapshot.bodies[grant.source_artifact_id, grant.source_revision_id])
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
def test_passage_choice_rejects_original_full_body_even_at_same_revision(lane, surface):
    _, execution, grant, _ = direct_case(surface, lane)
    validate_native_body_events(execution)
    assert 'passage_only' not in grant.model_dump(mode="json")
    bounded = grant.model_copy(update={'passage_only': True})
    assert bounded.selected_handle() != grant.selected_handle()
    events = list(execution.events)
    selector = events[grant.sequence - 1]
    events[grant.sequence - 1] = selector.model_copy(update={
        "selected_handles": (bounded.selected_handle(), grant.selected_handle()),
    })
    with pytest.raises(ValueError, match="controller selection"):
        validate_native_body_events(execution.model_copy(update={"events": events}))
    events[grant.sequence - 1] = selector.model_copy(update={"selected_handles": (bounded.selected_handle(),)})
    with pytest.raises(ValueError, match="controller selection"):
        validate_native_body_events(execution.model_copy(update={'events': events}))
    events[grant.sequence] = bounded
    with pytest.raises(ValueError, match="Passage-only"):
        validate_native_body_events(execution.model_copy(update={'events': events}))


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
    return make_lane(tmp_path, monkeypatch, narrow=True, historical_page_writer=False)


@pytest.mark.parametrize('judgment',['direct_support','qualification_or_conflict','uncertain','irrelevant'])
def test_ordinary_build_direct_source_selection_delivers_and_reopens(publication_lane,tmp_path,monkeypatch,judgment):
    install_recap_passage_reader(monkeypatch,
        type(publication_lane.repo.open_native_source_view(publication_lane.world.world_id)), [])
    # This fixture uses the ordinary authenticated HTTP/default factory and real
    # APP persistence. It has its own published assertion/source fixture owner.
    from tests.test_surface_native_build_ordinary import _fresh_case
    monkeypatch.setattr(core,'capture_native_sources',lambda **_:pytest.fail('Direct lookup scanned the corpus'))
    case = _fresh_case(publication_lane,tmp_path,monkeypatch,None,False,False,False,
        native_body=judgment,direct_source='ordinary-passages', native_source_text='# Opening\nA proposed note.\n# Episode\nThe source describes a source-local episode. 🌿\n')
    events = case.turn.graph_context_execution.events
    grants = [e for e in events if isinstance(e, NativeDirectSourceAuthorizedV1)]
    assert grants and all(e.passage_only for e in grants)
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
    pytest.param('direct-legacy-recovery', False, id='direct-legacy-recovery'),
    pytest.param('direct-published-hint', False, id='direct-published-hint'),
    pytest.param('named', False, id='named'),
    pytest.param('broad', False, id='broad'),
    pytest.param('broad-after-direct', False, id='broad-after-direct'),
    pytest.param('broad-after-direct-oversized', False, id='broad-after-direct-oversized'),
    pytest.param('broad-with-attachment', False, id='broad-with-attachment'),
    pytest.param('lexical-then-direct', False, id='lexical-then-direct'),
    pytest.param('lexical-then-direct-with-body', False, id='lexical-then-direct-with-body'),
    pytest.param('broad-oversized', False, id='broad-oversized'),
    pytest.param('broad', True, id='broad-draft'),
    pytest.param('broad-oversized', True, id='broad-draft-oversized'),
])
def test_ordinary_build_registered_recap_reopens_exact_published_passage(
    publication_lane, tmp_path, monkeypatch, route, with_draft, *, interrupt_body=False, interrupt_direct=False,
):
    from hashlib import sha256
    import dungeonmind.application.vnext as vnext
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.build_source_free import validate_pending_writer_authorization
    from application_state.agent_conversation.native_execution import NativeBuildWriterAuthorizedV2
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
    from apps.live_control_server.services import native_source_display, plan_jev_writer
    from tests.test_surface_native_build_ordinary import _fresh_case

    legacy_recovery = route == "direct-legacy-recovery"
    if legacy_recovery:
        from apps.live_control_server.services.corpus_source_navigation import (
            NativeBodyNavigation,
        )
        from apps.live_control_server.services.plan_jev_driver import PlanJevDriver

        route = "direct-published"
        prior = set()
        recovered = []
        original_choices = NativeBodyNavigation._source_choices
        advance = PlanJevDriver._advance_settled_build

        def old_menu(nav):
            choices = original_choices(nav)
            for handle in tuple(nav._recap_handles):
                pair, digest, _ = choices[handle]
                old = native_direct_source_handle(nav.adapter.native_corpus_context.authority, *pair, digest)
                prior.add(old)
                nav._recap_handles.remove(handle)
                nav._recap_handles.add(old)
                choices[old] = choices.pop(handle)
            return choices

        def resume(driver, previous, *, source_view=None):
            if previous is not None and prior.intersection(previous.selection_event.selected_handles):
                active = driver.adapter.fence.turn
                saved = driver.adapter.service.inspect_turn(world_id=active.world_id, turn_id=active.turn_id)
                assert previous.selection_event in saved.graph_context_execution.events
                assert not any(type(e) is NativeDirectSourceAuthorizedV1 for e in saved.graph_context_execution.events)
                recovered.append(saved.turn_id)
                monkeypatch.setattr(NativeBodyNavigation, "_source_choices", original_choices)
                driver.native_sources = None
                driver.adapter._native_source_navigator = None
                return advance(driver, None)
            return advance(driver, previous, source_view=source_view)

        monkeypatch.setattr(NativeBodyNavigation, "_source_choices", old_menu)
        monkeypatch.setattr(PlanJevDriver, "_advance_settled_build", resume)
    bounded = route == "direct-published"
    authored_full = route == 'broad-with-attachment'

    def send(client, _world, body, _decisions):
        if not authored_full:
            body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    lexical = not route.startswith('direct')
    lexical_then_direct = route.startswith('lexical-then-direct')
    prefix_case = route == 'lexical-then-direct-with-body'
    after_direct = route.startswith('broad-after-direct')
    mixed_hint = route == 'direct-published-hint'
    published_geometry = lexical_then_direct or route == 'named' or route.startswith(('direct-published', 'broad'))
    oversized = route.endswith('-oversized')
    if oversized:
        monkeypatch.setattr(plan_jev_writer, '_estimate_native_writer_input', lambda *_: 128_000)
    lead = 'The ferryman lowered the bridge before sunrise.\n\n' if prefix_case else ''
    body = (('---\ntitle: Fixture recap\n---\n\n' if published_geometry else '')
            + 'Préface.\n\nÉphanna repaired the bridge.\n\n'
            + lead + ('The guard inspected the bridge.\n\n' if lexical else '') + 'A later unrelated detail.\n')
    additional = '# Travel notes\n\nThe ferryman sold a brass bell.\n'
    additional_digest = sha256(additional.encode()).hexdigest()
    recap_digest = sha256(body.encode()).hexdigest()
    recap_admission = recap_digest if authored_full else 'human-selected-source'
    fragment = ('Éphanna repaired the bridge.\n' + ('\n' if published_geometry else '')).encode()
    second = ('The guard inspected the bridge.\n' + ('\n' if published_geometry else '')).encode()
    prefix = lead.encode() + second
    start = body.encode().index(fragment)
    published = []
    original_publish = vnext.publish_native_text_source_evidence
    def publish(*args, **kwargs):
        request = kwargs['request']
        if after_direct and request.admission_id == additional_digest:
            request = request.model_copy(update={'source_classification': 'dungeonbuddy.source:worldbuilding'})
            kwargs['request'] = request
        if request.admission_id == recap_admission:
            spans = (_recap_source_spans(body, body.encode(), sha256(body.encode()).hexdigest()) if published_geometry else [
                dict(client_ref=f'support-{i}', evidence_role='support',
                     start_byte=body.encode().index(part), end_byte=body.encode().index(part) + len(part),
                     expected_slice_sha256=sha256(part).hexdigest())
                for i, part in enumerate((fragment, second) if lexical else (fragment,))
            ])
            if not published_geometry:
                # Even a legacy support span needs the substantive byte limit.
                spans.append(_recap_source_spans(body, body.encode(), recap_digest)[0])
            if prefix_case:
                from dungeonmind.contracts.vnext.native_source import NativeTextEvidenceSpanRequestV1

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
        if request.admission_id == recap_admission:
            published.append(result)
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
        return rows
    monkeypatch.setattr(native_source_display, 'source_display_metadata', display)
    requested = []
    install_recap_passage_reader(monkeypatch,
        type(publication_lane.repo.open_native_source_view(publication_lane.world.world_id)), requested)
    selected_batches = []
    adapters = []
    original_reopen = core.reopen_published_recap_passages
    def reopen(*args, **kwargs):
        if after_direct:
            from application_state.agent_conversation.native_reads import following_passage_grants
            from application_state.errors import ApplicationStateValidationError

            adapter = adapters[-1]
            active = adapter.fence.turn
            saved = adapter.service.inspect_turn(world_id=active.world_id, turn_id=active.turn_id)
            events = saved.graph_context_execution.events
            direct = [event for event in events if type(event) is NativeDirectSourceObservedV1]
            grants = following_passage_grants(events, direct[-1])
            assert len(direct) == len(grants) == len(kwargs['catalogs']) == 2
            assert tuple(g.catalog_sha256 for g in grants) == tuple(c.catalog_sha256 for c in kwargs['catalogs'])
            owner = (saved.world_id, saved.conversation_id, saved.turn_id)
            reads = tuple(dict(event_id=e.event_id, authorization_event_id=e.authorization_event_id,
                result=(e.catalog, e.excerpt) if e.excerpt is not None else None) for e in direct)
            fields = dict(expected_revision=saved.revision, expected_attempt=saved.attempt, reads=reads,
                authorize_current_access=adapter.pending_build_access)
            from application_state.agent_conversation.native_corpus import native_body_handle

            selected = tuple(native_body_handle(g.catalog_sha256, g.section_id) for g in grants)
            with pytest.raises(ApplicationStateValidationError, match='requires its passage grants'):
                adapter.service.observe_native_direct_sources(*owner, **fields)
            with pytest.raises(ApplicationStateValidationError, match='differs from its original grants'):
                adapter.service.observe_native_direct_sources(*owner, **fields, following_passage_handles=selected[:1])
            assert adapter.service.observe_native_direct_sources(
                *owner, **fields, following_passage_handles=selected) == (saved, False)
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
            from dataclasses import replace

            covered_digests = {sha256(lead.encode()).hexdigest(), sha256(prefix).hexdigest()}
            result = replace(result, complete=False, matches=tuple(
                match for match in result.matches if match.pin.slice_sha256 not in covered_digests))
        nominations.append((tuple(evidence_ids), result))
        return result
    monkeypatch.setattr(core, 'search_admitted_native_spans', nominate)
    if not lexical:
        monkeypatch.setattr(core, 'capture_native_sources', lambda **_: pytest.fail('Direct lookup scanned the corpus'))
    if interrupt_body or interrupt_direct:
        from apps.live_control_server.services import native_retrieval_activity

        announce = native_retrieval_activity.observed_native_source_reads

        interruptions = []
        if interrupt_direct == 'after-first-read':
            # A grouped transport consumes all announcements before its first I/O.
            monkeypatch.setattr(core.DirectNativeSourceBatch, 'published_group_limit', 1)
            monkeypatch.setattr(core.DirectNativeSourceBatch, 'worldbuilding_group_limit', 1)

        def interrupt_after_first(group):
            if (type(group[0][1]) is NativeDirectSourceAuthorizedV1) != bool(interrupt_direct):
                yield from announce(group)
                return
            reads = iter(announce(group))
            yield next(reads)
            interruptions.append(len(group))
            raise ValueError('Synthetic interruption after the first announcement')

        monkeypatch.setattr(native_retrieval_activity, 'observed_native_source_reads', interrupt_after_first)
    selection = ('direct-then-passages' if after_direct else route if lexical_then_direct
                 else 'lexical-sections' if lexical
                 else 'session-9-recap' if mixed_hint else True)
    case = _fresh_case(publication_lane, tmp_path, monkeypatch, 'writer_capacity' if oversized else None,
        with_draft, False, False,
        message=('What happened to the bridge in Session 9 recap?' if route == 'named' or not lexical else 'Who repaired the bridge?'),
        native_body='direct_support', direct_source=selection,
        authored_source='full_document' if authored_full else None,
        native_source_text=additional if authored_full else body,
        finish_after_reads=True, capture_pending=True, dispatch=send,
        native_corpus_sources=(((recap_digest, body),) if authored_full else
            ((additional_digest, additional),) if after_direct else ()),
        include_keyword_hint=mixed_hint,
        before_provider=(lambda adapter, _: adapters.append(adapter)) if after_direct else None)
    if oversized:
        assert case.turn.status == 'interrupted' and published and requested
        assert not any(type(e) is NativeBuildWriterAuthorizedV2 for e in case.turn.graph_context_execution.events)
        assert not any(type(e) is t.ProviderAttemptAuthorizedEventV5 and e.context_phase == 'writer_selection'
                       for e in case.turn.graph_context_execution.events)
        return
    if interrupt_direct:
        assert case.response.status_code == 503 and not case.writer.calls
        assert case.turn.status == 'interrupted'
        events = case.turn.graph_context_execution.events
        grants = [e for e in events if type(e) is NativeDirectSourceAuthorizedV1]
        observed = [e for e in events if type(e) is NativeDirectSourceObservedV1]
        assert len(grants) == 2
        if interrupt_direct == 'after-first-read':
            assert interruptions == [1]
            assert [e.authorization_event_id for e in observed] == [grants[0].event_id]
        else:
            assert interruptions == [2]
            assert not observed
        assert not any(type(e) is t.NativeBodyReadAuthorizedV1 for e in events)
        assert not selected_batches
        return
    if interrupt_body:
        assert case.response.status_code == 503 and not case.writer.calls
        assert case.turn.status == 'interrupted'
        grants = [e for e in case.turn.graph_context_execution.events if type(e) is t.NativeBodyReadAuthorizedV1]
        observed, = [e for e in case.turn.graph_context_execution.events if type(e) is t.NativeBodyReadObservedV1]
        assert len(grants) == 2 and observed.authorization_event_id == grants[0].event_id
        assert observed.excerpt.text.encode() in {fragment, second}
        return
    assert case.response.status_code == 200, case.response.text
    assert requested and published
    execution = case.turn.graph_context_execution
    if mixed_hint:
        from application_state.agent_conversation.native_batch_completion import selected_read_closure
        from application_state.agent_conversation.native_retrieval import NativeReadBatchConcludedV1, NativeRetrievalSelectedV2
        from application_state.agent_conversation.native_source_keywords import KEYWORD_PREFIX

        selection, = [e for e in execution.events if type(e) is NativeRetrievalSelectedV2]
        assert selection.operation == 'select_candidates'
        assert selection.post_read_plan == 'finish_if_selected_reads_succeed'
        hints = tuple(handle for handle in selection.selected_handles if handle.startswith(KEYWORD_PREFIX))
        assert hints
        conclusion, = [e for e in execution.events if type(e) is NativeReadBatchConcludedV1]
        assert conclusion.selection_event_id == selection.event_id
        assert set(conclusion.read_event_ids) == {
            e.event_id for e in execution.events if type(e) is NativeDirectSourceObservedV1
        }
        for handles in (hints, (*selection.selected_handles, 'native-corpus-expand:fixture')):
            prefix = list(execution.events[:conclusion.sequence])
            prefix[selection.sequence] = selection.model_copy(update={'selected_handles': handles})
            assert selected_read_closure(case.turn.graph_context_receipt,
                execution.model_copy(update={'events': prefix}), selection.event_id) is None
    if after_direct:
        from application_state.agent_conversation.native_execution import BuildSourceScopeAuthorizedV1

        opening = json.loads(case.decisions.calls[0].content)
        assert set(opening["questions"]) == {"requested_work", "source_need"}
        assert not any(type(e) is BuildSourceScopeAuthorizedV1 for e in execution.events)
        direct = [e for e in execution.events if isinstance(e, NativeDirectSourceObservedV1)]
        body_grants = [e for e in execution.events if e.kind == 'native_body_read_authorized_v1']
        assert direct and body_grants and direct[-1].sequence + 1 == body_grants[0].sequence
        direct_ids = {e.authorization_event_id for e in direct}
        controllers = {e.provider_attempt_id for e in execution.events if e.event_id in direct_ids}
        assert controllers == {e.provider_attempt_id for e in body_grants}
        # Neither the whole-only travel notes nor the unrelated statement support a bridge answer.
        assert all(e.excerpt is None and e.failure_code == 'native_body_unavailable' for e in direct)
        if not oversized:
            request = json.loads(case.writer.calls[0].content)
            evidence = json.loads(request['input'][-1]['content'])['native_body_evidence']['excerpts']
            assert {row['text'].encode() for row in evidence} == {fragment, second}
            assert all(row['extent_kind'] == 'section' for row in evidence)
    assert (execution.policy.action.intent.build_draft_context_sha256 is not None) == with_draft
    if not lexical and not mixed_hint:
        exploratory = [e.excerpt for e in execution.events if getattr(e, 'excerpt', None) is not None
                       and e.excerpt.selector_policy == 'native_full_document_v1']
        assert not exploratory
        request = json.loads(case.writer.calls[0].content)
        evidence = json.loads(request['input'][-1]['content'])['native_body_evidence']['excerpts']
        assert [row['text'].encode() for row in evidence] == [fragment]
        assert evidence[0]['extent_kind'] == 'section'
    assert not any(isinstance(e, t.BuildWriterEvidenceSelectionV2) for e in execution.events)
    assert not any(type(e) is t.ProviderAttemptAuthorizedEventV5 and e.context_phase == 'writer_selection'
                   for e in execution.events)
    writer, = (e for e in execution.events if type(e) is NativeBuildWriterAuthorizedV2)
    with pytest.raises(ValueError, match='Pending writer'):
        validate_pending_writer_authorization(execution, writer.model_copy(update={'input_tokens': 128_000}))
    if after_direct or (not lexical and not mixed_hint):
        ordinary = [row for row in nominations if row[0] == (publication_lane.selection.evidence_ref_id,)]
        assert len(ordinary) == 1 and not ordinary[0][1].matches
        nominations.remove(ordinary[0])
    if published_geometry:
        assert len(nominations) == (2 if lexical_then_direct else 1)
        evidence_ids, result = nominations[0]
        expected_refs = {binding.evidence_ref_id for binding in published[0].bindings[1:]}
        if lexical:
            expected_refs.add(publication_lane.selection.evidence_ref_id)
        assert set(evidence_ids) == expected_refs
        if prefix_case:
            assert not result.complete
        else:
            assert result.complete and result.scanned_spans == len(expected_refs)
        assert len(result.matches) == (2 if lexical else 1)
    else:
        (evidence_ids, result), = nominations
        assert evidence_ids == (published[0].bindings[0].evidence_ref_id,)
        assert result.complete and result.scanned_spans == len(result.matches) == 1
    if lexical_then_direct:
        search, = (e for e in execution.events if e.kind == 'native_body_search_observed_v1')
        grant, = (e for e in execution.events if isinstance(e, NativeDirectSourceAuthorizedV1))
        read, = (e for e in execution.events if isinstance(e, NativeDirectSourceObservedV1))
        assert search.sequence < grant.sequence < read.sequence
        assert read.authorization_event_id == grant.event_id
        if prefix_case:
            assert read.catalog not in search.catalogs and read.excerpt.text.encode() == prefix
            assert {e.excerpt.text.encode() for e in execution.events
                    if type(e) is t.NativeBodyReadObservedV1} == {fragment, second}
            assert [len(batch) for batch in requested] == [2, 1]
            assert all(not physical_batches for _, physical_batches in selected_batches)
        else:
            assert read.catalog in search.catalogs and read.excerpt.text.encode() in {fragment, second}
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
    expected_parts = (fragment, second, prefix) if prefix_case else (fragment, second) if lexical else (fragment,)
    expected = {sha256(part).hexdigest(): part for part in expected_parts}
    recap_citations = [(i, c) for i, c in enumerate(citations)
                       if c.source_artifact_id == published[0].source_artifact_id]
    assert recap_citations
    if prefix_case:
        assert {c.excerpt_sha256 for _, c in recap_citations} == set(expected)
    for index, citation in recap_citations if prefix_case else recap_citations[:1]:
        opened = case.client.get(f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/{index}')
        assert opened.status_code == 200, opened.text
        assert opened.json()['content'].encode() == expected[citation.excerpt_sha256]
        assert citation.selector_policy == 'native_published_recap_passage_v1'
        assert opened.json()['citation']['excerpt_sha256'] == citation.excerpt_sha256

    if authored_full:
        request = json.loads(case.writer.calls[0].content)
        evidence = json.loads(request['input'][-1]['content'])['native_body_evidence']['excerpts']
        assert [row['text'] for row in evidence if row['extent_kind'] == 'full_document'] == [additional]
        assert {row['text'].encode() for row in evidence if row['extent_kind'] == 'section'} == {fragment, second}
        attached, = [e for e in execution.events if e.kind == 'native_authored_source_read_v1']
        index, = [i for i, c in enumerate(citations) if c.read_event_id == attached.event_id]
        opened = case.client.get(f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/{index}')
        assert opened.status_code == 200 and opened.json()['content'] == additional

    if legacy_recovery:
        assert recovered == [case.turn.turn_id]
        grants = [e for e in case.turn.graph_context_execution.events if type(e) is NativeDirectSourceAuthorizedV1]
        assert any(g.selected_handle() in prior for g in grants)
        assert all((g.passage_only is None) == (g.selected_handle() in prior) for g in grants)
    elif bounded:
        grants = [e for e in case.turn.graph_context_execution.events if type(e) is NativeDirectSourceAuthorizedV1]
        marked = {g.event_id for g in grants if g.passage_only}
        assert marked and len(marked) == len(grants)
        reads = [e for e in case.turn.graph_context_execution.events
                 if type(e) is NativeDirectSourceObservedV1 and e.authorization_event_id in marked]
        assert {r.authorization_event_id for r in reads} == marked
        assert any(r.excerpt and r.excerpt.text.encode() == fragment for r in reads)
        assert all(r.catalog is None or r.catalog.span_pin for r in reads)
    if with_draft or bounded:
        calls = len(case.decisions.calls), len(case.writer.calls)
        replay = case.client.post('/api/live/agent/turn', json=case.request)
        assert replay.status_code == 200, replay.text
        assert replay.json()['knowledge_context']['delivery_replay'] is True
        assert (len(case.decisions.calls), len(case.writer.calls)) == calls


@pytest.mark.parametrize('stage', ['before-batch', 'after-first-read'])
def test_interrupted_direct_group_never_grants_following_passages(publication_lane, tmp_path, monkeypatch, stage):
    test_ordinary_build_registered_recap_reopens_exact_published_passage(
        publication_lane, tmp_path, monkeypatch, 'broad-after-direct', False, interrupt_direct=stage,
    )


def test_interrupted_following_passages_keep_direct_outcomes(publication_lane, tmp_path, monkeypatch):
    test_ordinary_build_registered_recap_reopens_exact_published_passage(
        publication_lane, tmp_path, monkeypatch, 'broad-after-direct', False, interrupt_body=True,
    )


@pytest.mark.parametrize('path', ['guarded', 'renewed', 'changed_view', 'partial'])
def test_ordinary_published_body_observation_uses_committed_grant_checkpoint(
    publication_lane, tmp_path, monkeypatch, path,
):
    from application_state.agent_conversation import AgentConversationService, repository
    from application_state.agent_conversation.native_corpus import NativeBodyReadAuthorizedV1
    from application_state.errors import ApplicationStateIntegrityError
    from apps.live_control_server.services import agent_turn_trace
    from apps.live_control_server.services.agent_turn_service import _ClaimFence

    authorize = AgentConversationService.authorize_native_body_reads
    guard = repository.guard_retrieval_checkpoint
    commit = _ClaimFence.commit
    guards, retained, traces = [], [], []

    def grant(service, *args, **kwargs):
        if path == 'changed_view':
            kwargs['runtime_view'] = kwargs['runtime_view'].model_copy(update={'user_text': 'Changed runtime view'})
        exposed, fresh = authorize(service, *args, **kwargs)
        checkpoint = kwargs['checkpoint_handoff'].committed
        retained.append(checkpoint is not None)
        if checkpoint is not None:
            private, _ = checkpoint
            assert fresh and exposed == private and exposed is not private
            old_view = kwargs['runtime_view'].graph_context_execution.events
            exposed_events = exposed.graph_context_execution.events
            assert all(a is b for a, b in zip(old_view, exposed_events))
            assert exposed_events[-1] is not private.graph_context_execution.events[-1]
        return exposed, fresh

    def check_guard(conn, turn, checkpoint):
        if turn.graph_context_execution.events and type(turn.graph_context_execution.events[-1]) is NativeBodyReadAuthorizedV1:
            guards.append(turn.revision)
            if path == 'guarded':
                with conn.transaction(force_rollback=True):
                    conn.execute('UPDATE agent.plan_execution_checkpoint SET event_count=event_count+1 WHERE turn_id=%s',
                                 (turn.turn_id,))
                    with pytest.raises(ApplicationStateIntegrityError, match='current event checkpoint'):
                        guard(conn, turn, checkpoint)
        return guard(conn, turn, checkpoint)

    def commit_after_renewal(fence, method, **fields):
        if path == 'renewed' and method == 'observe_native_body_reads':
            with fence.renewer._lock:
                active = fence.renewer._turn
                renewed = fence.service.renew_turn_claim(active.world_id, active.conversation_id, active.turn_id,
                    expected_revision=active.revision)
                assert renewed.revision == active.revision + 1
                fence.renewer._turn = renewed
        return commit(fence, method, **fields)

    monkeypatch.setattr(AgentConversationService, 'authorize_native_body_reads', grant)
    monkeypatch.setattr(repository, 'guard_retrieval_checkpoint', check_guard)
    monkeypatch.setattr(_ClaimFence, 'commit', commit_after_renewal)
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
                        lambda trace: traces.append(agent_turn_trace.retained_trace_payload(trace)))
    test_ordinary_build_registered_recap_reopens_exact_published_passage(
        publication_lane, tmp_path, monkeypatch, 'broad', False, interrupt_body=path == 'partial',
    )
    guarded = path in {'guarded', 'partial'}
    assert retained == [path != 'changed_view']
    assert len(guards) == int(guarded)
    grant_scope, = (row for trace in traces for row in trace.get('app_storage', ())
                    if row['operation'] == 'authorize_native_body_reads')
    observation, = (row for trace in traces for row in trace.get('app_storage', ())
                    if row['operation'] == 'observe_native_body_reads')
    assert ('turn_decode_validation' in observation['metrics']) is not guarded
    assert grant_scope['metrics']['commit']['count'] == observation['metrics']['commit']['count'] == 1


@pytest.mark.parametrize('renew_during_capture', [False, True])
def test_ordinary_published_search_settles_against_committed_lexical_grant(
    publication_lane, tmp_path, monkeypatch, renew_during_capture,
):
    from hashlib import sha256
    from application_state.agent_conversation.native_corpus import NativeInitialSourceSearchAuthorizedV1, NativeBodySearchObservedV1
    from apps.live_control_server.services import agent_turn_trace
    from apps.live_control_server.services.agent_turn_service import _ClaimFence

    commit = _ClaimFence.commit
    capture_sources = core.capture_native_sources
    fences, grant_ids, traces = [], [], []

    def record_grant(fence, method, **fields):
        result = commit(fence, method, **fields)
        if method == 'authorize_initial_native_source_search':
            exposed, fresh = result
            private, _ = fence._checkpoint_handoff.committed
            assert fresh and exposed == private and exposed is not private
            assert exposed.graph_context_execution.events[-1] is not private.graph_context_execution.events[-1]
            fences.append(fence)
        return result

    def capture(**fields):
        fence, = fences
        with fence.renewer._lock:
            active = fence.turn
            durable = fence.service.inspect_turn(world_id=active.world_id, turn_id=active.turn_id)
            grant = durable.graph_context_execution.events[-1]
            assert type(grant) is NativeInitialSourceSearchAuthorizedV1
            assert grant.query_sha256 == sha256(fields['user_text'].encode()).hexdigest()
            assert not any(type(e) is NativeBodySearchObservedV1 for e in durable.graph_context_execution.events)
            grant_ids.append(grant.event_id)
        result = capture_sources(**fields)
        if renew_during_capture:
            with fence.renewer._lock:
                active = fence.turn
                renewed = fence.service.renew_turn_claim(active.world_id, active.conversation_id, active.turn_id,
                    expected_revision=active.revision)
                assert renewed.revision == active.revision + 1
                fence.renewer._turn = renewed
        return result

    monkeypatch.setattr(_ClaimFence, 'commit', record_grant)
    monkeypatch.setattr(core, 'capture_native_sources', capture)
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
                        lambda trace: traces.append(agent_turn_trace.retained_trace_payload(trace)))
    test_ordinary_build_registered_recap_reopens_exact_published_passage(
        publication_lane, tmp_path, monkeypatch, 'broad', False,
    )
    assert len(grant_ids) == 1
    grant, = (row for trace in traces for row in trace.get('app_storage', ())
              if row['operation'] == 'authorize_initial_native_source_search')
    observation, = (row for trace in traces for row in trace.get('app_storage', ())
                    if row['operation'] == 'observe_native_body_search')
    assert ('turn_decode_validation' in observation['metrics']) is renew_during_capture
    assert grant['metrics']['native_source_handoff_view_check']['count'] == 1
    assert grant['metrics']['commit']['count'] == observation['metrics']['commit']['count'] == 1


@pytest.mark.parametrize('outcome',['unavailable','integrity','binding'])
def test_direct_read_preserves_core_failures_and_rechecks_binding_after_io(lane,monkeypatch,outcome):
    from dungeonmind.application.vnext.errors import NativeTextSourceAccessIntegrityError
    admit(lane)
    context=prepared(lane)
    install_recap_passage_reader(monkeypatch, type(context.access.source_view), [])
    selection=dict(target(context), user_text="source")
    actual=core.open_admitted_native_evidence_spans
    def read(access, evidence, **kwargs):
        if outcome=='unavailable':
            return SimpleNamespace(passages=(None,))
        if outcome=='integrity':
            raise NativeTextSourceAccessIntegrityError('synthetic integrity failure')
        result=actual(access,evidence,**kwargs)
        lane.bound=SimpleNamespace(**(vars(lane.bound)|{'binding_version':2}))
        return result
    monkeypatch.setattr(core,'open_admitted_native_evidence_spans',read)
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
    assert any(c.kind=='Bounded Core source passage; metadata choice, not evidence' for c in offered)
    assert not any(c.kind=='Explicit full-document read' for c in offered)
    assert any(c.kind=='Exact source section' for c in offered)


@pytest.mark.parametrize('drop_handoff', [False, True])
def test_ordinary_mixed_direct_and_search_selection_settles_without_duplicate_read(
        publication_lane, tmp_path, monkeypatch, drop_handoff):
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.native_reads import observe_direct_sources_locked
    from application_state.errors import ApplicationStateValidationError
    from apps.live_control_server.services import agent_turn_trace
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.native_corpus import acquired_body_reads

    view_type = type(publication_lane.repo.open_native_source_view(publication_lane.world.world_id))
    install_recap_passage_reader(monkeypatch, view_type, [])
    co_grants, traces = [], []
    read_operation = AgentConversationService._pending_native_read_operation
    capture_search = NativeBodyNavigation._capture_search

    def inspect_observation(service, *args, **kwargs):
        handoff = kwargs.get('checkpoint_handoff')
        if (drop_handoff and kwargs['producer'] is observe_direct_sources_locked
                and kwargs.get('authorize_following_search') is True and handoff is not None):
            handoff.committed = None
        return read_operation(service, *args, **kwargs)

    def search_after_commit(navigation, grant, *args):
        adapter = navigation.adapter
        with adapter.fence.renewer._lock:
            turn = adapter.fence.turn
            stored = adapter.service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
            events = stored.graph_context_execution.events
            observed = [event for event in events if type(event) is NativeDirectSourceObservedV1]
            assert observed and events[-1] == grant and grant.sequence == observed[-1].sequence + 1
            co_grants.append(grant.event_id)
            if not drop_handoff:
                reads = tuple(dict(event_id=row.event_id, authorization_event_id=row.authorization_event_id,
                                   result=(row.catalog, row.excerpt) if row.excerpt is not None else None)
                              for row in observed)
                fields = dict(expected_revision=turn.revision, expected_attempt=turn.attempt,
                              reads=reads, authorize_current_access=adapter.pending_build_access)
                owner = (turn.world_id, turn.conversation_id, turn.turn_id)
                with pytest.raises(ApplicationStateValidationError, match='replay requires its lexical grant'):
                    adapter.service.observe_native_direct_sources(*owner, **fields)
                replay, fresh = adapter.service.observe_native_direct_sources(
                    *owner, **fields, authorize_following_search=True)
                assert not fresh and replay == stored
        return capture_search(navigation, grant, *args)

    def send(client, _world, body, _decisions):
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)

    monkeypatch.setattr(AgentConversationService, '_pending_native_read_operation', inspect_observation)
    monkeypatch.setattr(NativeBodyNavigation, '_capture_search', search_after_commit)
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
        lambda trace: traces.append(agent_turn_trace.retained_trace_payload(trace)))
    case = _fresh_case(publication_lane, tmp_path, monkeypatch, None, False, False, False,
        # Graph matches keep lexical search on the ballot instead of running it before selection.
        native_body='direct_support', direct_source='mixed', message='What connects A and B in the recaps?',
        capture_pending=True, dispatch=send)
    execution=case.turn.graph_context_execution
    reads=acquired_body_reads(execution)
    assert len(co_grants) == 1
    assert [e.event_id for e in execution.events if isinstance(e, NativeBodySearchAuthorizedV1)] == co_grants
    assert reads and all(isinstance(e,NativeDirectSourceObservedV1) for e in reads)
    pairs=[(r.catalog.source.artifact.source_artifact_id,r.catalog.source.revision.source_revision_id) for r in reads]
    assert len(pairs)==len(set(pairs))
    assert case.turn.status=='completed'
    trace = next(row for row in traces if (row.get('writer_timing') or {}).get('ready_offset_ms') is not None)
    assert not any(row['operation'] == 'authorize_native_body_search' for row in trace['app_storage'])
    direct, = [row for row in trace['app_storage'] if row['operation'] == 'observe_native_direct_sources']
    lexical, = [row for row in trace['app_storage'] if row['operation'] == 'observe_native_body_search']
    assert direct['metrics'].get('turn_decode_validation', {}).get('count', 0) == int(drop_handoff)
    assert 'turn_decode_validation' not in lexical['metrics']
    assert direct['metrics']['commit']['count'] == lexical['metrics']['commit']['count'] == 1


@pytest.mark.parametrize('interrupt', [False, True], ids=['committed', 'interrupted'])
def test_ordinary_mixed_graph_and_search_opens_search_before_graph_grant(
        publication_lane, tmp_path, monkeypatch, interrupt):
    from application_state.agent_conversation.native_corpus import native_corpus_search_handle
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from tests.test_surface_native_build_ordinary import _fresh_case

    view = publication_lane.repo.open_native_source_view(publication_lane.world.world_id)
    install_recap_passage_reader(monkeypatch, type(view), [])
    capture_search = NativeBodyNavigation._capture_search
    commit = NativeBodyNavigation._commit
    remember = core.NativeRecapTransferBudget.remember_captured_passages
    attempts, retained = [], []

    def settle_capture(nav, method, **fields):
        if method == 'observe_native_body_search':
            attempts.append(nav.adapter)
            assert nav.adapter.reserve_recap_transfer.reuse_transfer is None
            if interrupt:
                raise PersistenceUnavailableError('interrupted before saving the lexical observation')
        return commit(nav, method, **fields)

    def remember_committed(budget, passages):
        adapter = attempts[-1]
        turn = adapter.fence.turn
        stored = adapter.service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
        assert budget is adapter.reserve_recap_transfer
        observation = stored.graph_context_execution.events[-1]
        assert observation.kind == 'native_body_search_observed_v1'
        retained.append(observation.event_id)
        remember(budget, passages)

    def capture_once(nav, grant, world_id, context):
        with pytest.raises(ValueError, match='search has an unresolved durable grant'):
            nav.offered()
        capture_search(nav, grant, world_id, context)
        assert native_corpus_search_handle(grant.query_sha256) not in {row.handle for row in nav.offered()}

    monkeypatch.setattr(NativeBodyNavigation, '_capture_search', capture_once)
    monkeypatch.setattr(NativeBodyNavigation, '_commit', settle_capture)
    monkeypatch.setattr(core.NativeRecapTransferBudget, 'remember_captured_passages', remember_committed)

    def send(client, _world, body, _decisions):
        return client.post('/api/live/agent/turn', json=body)

    case = _fresh_case(publication_lane, tmp_path, monkeypatch, 'deferred_graph_citation', False, False, False,
        native_body='direct_support', direct_source='mixed', message='What connects A and B in the recaps?',
        dispatch=send, capture_pending=True)
    events = case.turn.graph_context_execution.events
    assert len(attempts) == 1
    if interrupt:
        assert case.response.status_code == 503 and case.turn.status == 'interrupted'
        assert not retained and not case.writer.calls
        assert attempts[0].reserve_recap_transfer.reuse_transfer is None
        assert any(e.kind == 'native_body_search_authorized_v1' for e in events)
        assert not any(e.kind in ('native_body_search_observed_v1', 'native_plan_assertion_read_authorized_v1')
                       for e in events)
        return
    assert case.response.status_code == 200, case.response.text
    selection = next(e for e in events if e.kind.startswith('native_retrieval_selected_'))
    assert any(handle.startswith('native-object:') for handle in selection.selected_handles)
    assert any(handle.startswith('native-corpus-search:') for handle in selection.selected_handles)
    search_grant, = [e for e in events if e.kind == 'native_body_search_authorized_v1']
    search_observation, = [e for e in events if e.kind == 'native_body_search_observed_v1']
    assert retained == [search_observation.event_id]
    graph_grant = next(e for e in events if e.kind == 'native_plan_assertion_read_authorized_v1')
    direct_grant = next(e for e in events if e.kind == 'native_direct_source_authorized_v1')
    assert selection.sequence < search_grant.sequence < search_observation.sequence < graph_grant.sequence
    assert graph_grant.sequence < direct_grant.sequence
    assert search_observation.authorization_event_id == search_grant.event_id
    assert all(g.provider_attempt_id == selection.controller_attempt_id for g in (search_grant, graph_grant))
    assert case.turn.status == 'completed' and case.turn.completion.native_assertion_citations


def test_ordinary_batch_full_read_fulfills_selected_sections_without_false_failure(publication_lane,tmp_path,monkeypatch):
    from threading import RLock

    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.native_corpus import acquired_body_reads
    install_recap_passage_reader(monkeypatch,
        type(publication_lane.repo.open_native_source_view(publication_lane.world.world_id)), [])
    case = _fresh_case(publication_lane,tmp_path,monkeypatch,None,False,False,False,
        native_body='direct_support',direct_source='covered-batch')
    execution = case.turn.graph_context_execution
    from application_state.agent_conversation.native_retrieval import native_selection_types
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


def direct_grant_case(dsn, *, passage_only=False, second_selection=False, boundary=False, count=3):
    """Actual SDK selection; metadata grants do not claim that fake sources were read."""
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
    from tests.application_state.test_surface_native_decisions import sdk_case

    def candidates(case):
        authority = case.turn.graph_context_receipt.source_authority
        if not hasattr(case, 'grants'):
            case.grants = tuple(dict(event_id=uuid4(), source_artifact_id=f'artifact:{i}',
                source_revision_id=f'revision:{i}', content_sha256=f'{i:064x}') for i in range(count))
        rows = tuple(RetrievalCandidate(handle=native_direct_source_handle(authority,
            row['source_artifact_id'], row['source_revision_id'], row['content_sha256'], passage_only=passage_only),
            label=f'Source {i}', kind=('Bounded recap read; metadata choice, not evidence'
                if passage_only else 'Explicit admitted full-source read; metadata choice, not evidence'))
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


@pytest.mark.parametrize("grouped", [False, True])
def test_passage_grant_rejects_body_before_commit(application_state_dsn, lane, grouped):
    from application_state.agent_conversation import native_reads

    _, _, _, body = direct_case("build", lane)
    case = direct_grant_case(application_state_dsn, count=1, passage_only=True)
    turn, _ = commit_grants(case)
    auth_id = case.grants[0]["event_id"]
    result = body.catalog, body.excerpt
    with pytest.raises(ValueError, match="Passage-only"):
        if grouped:
            native_reads.observe_direct_sources_locked(turn, reads=(
                {"event_id": uuid4(), "authorization_event_id": auth_id, "result": result},
            ))
        else:
            native_reads.observe_direct_source_locked(
                turn, event_id=uuid4(), authorization_event_id=auth_id, read=lambda _: result,
            )


@pytest.mark.parametrize("passage_only", [False, True])
def test_direct_grants_commit_together_and_complete_replay_does_not_advance(application_state_dsn, passage_only):
    case = direct_grant_case(application_state_dsn, passage_only=passage_only)
    before = case.turn
    case.turn, fresh = commit_grants(case)
    assert fresh and case.turn.revision == before.revision + 1
    appended = case.turn.graph_context_execution.events[len(before.graph_context_execution.events):]
    assert len(appended) == 3 and all(type(e) is NativeDirectSourceAuthorizedV1 for e in appended)
    assert all((e.passage_only is True) == passage_only for e in appended)
    assert [e.event_id for e in appended] == [row['event_id'] for row in case.grants]
    assert [e.sequence for e in appended] == list(range(appended[0].sequence, appended[0].sequence + 3))
    checkpoint = grant_snapshot(case)
    replay, fresh = commit_grants(case)
    assert not fresh and replay == case.turn and grant_snapshot(case) == checkpoint


@pytest.mark.parametrize(("count", "bounded"), [(1, False), (2, False), (9, False), (10, False), (1, True)])
def test_group_sizes_keep_individual_unavailable_observations(application_state_dsn, count, bounded):
    case = direct_grant_case(application_state_dsn, count=count, passage_only=bounded)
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
    assert case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id) == case.turn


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


def test_observation_rejects_unselected_lexical_grant_atomically(application_state_dsn):
    from application_state.errors import ApplicationStateValidationError

    case = direct_grant_case(application_state_dsn)
    case.turn, _ = commit_grants(case)
    before = grant_snapshot(case)
    reads = tuple(dict(event_id=uuid4(), authorization_event_id=grant['event_id'], result=None)
                  for grant in case.grants)
    with pytest.raises(ApplicationStateValidationError):
        case.service.observe_native_direct_sources(case.turn.world_id, case.turn.conversation_id,
            case.turn.turn_id, expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
            reads=reads, authorize_following_search=True)
    assert grant_snapshot(case) == before


@pytest.mark.parametrize("bounded", [False, True])
def test_direct_outcomes_settle_once_and_reject_a_partial_replay(application_state_dsn, bounded):
    from application_state.errors import ApplicationStateValidationError

    case = direct_grant_case(application_state_dsn, count=7, passage_only=bounded)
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
    assert all(event.passage_policy == "short_prose_v1" for event in updated.graph_context_execution.events[-2:])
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
    stored = case.service.inspect_turn(world_id=updated.world_id, turn_id=updated.turn_id)
    assert stored.graph_context_execution.events[-1].passage_policy == "short_prose_v1"
    replay, fresh = case.service.observe_native_direct_source(
        updated.world_id, updated.conversation_id, updated.turn_id, expected_revision=updated.revision,
        expected_attempt=updated.attempt, event_id=stored.graph_context_execution.events[-1].event_id,
        authorization_event_id=grant["event_id"], read=lambda _: pytest.fail("Replayed source read"))
    assert not fresh and replay == stored
    assert updated.graph_context_execution.events[-1].failure_code == 'native_body_unavailable'


@pytest.mark.parametrize('divergent_view', [False, True])
def test_ordinary_multiple_direct_sources_are_granted_before_each_read(
    publication_lane, tmp_path, monkeypatch, divergent_view,
):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.plan_jev_decision import current_selection
    from application_state.agent_conversation import AgentConversationService
    from apps.live_control_server.services import agent_turn_trace

    adapters, calls, reads, traces = [], [], [], []
    original_grant = AgentConversationService.authorize_native_direct_sources
    original_read = core.DirectNativeSourceBatch.read
    view_type = type(publication_lane.repo.open_native_source_view(publication_lane.world.world_id))
    install_recap_passage_reader(monkeypatch, view_type, [])

    def grant(service, *args, **kwargs):
        runtime_view = kwargs['runtime_view']
        if divergent_view:
            kwargs['runtime_view'] = runtime_view.model_copy(update={'user_text': 'Diverged orchestration view'})
        updated, fresh = original_grant(service, *args, **kwargs)
        handoff = kwargs['checkpoint_handoff'].committed
        assert fresh and updated.user_text == runtime_view.user_text
        if divergent_view:
            assert handoff is None
        else:
            owned, _ = handoff
            before = runtime_view.graph_context_execution.events
            after = updated.graph_context_execution.events
            assert updated == owned and updated is not owned
            assert all(a is b for a, b in zip(before, after[:len(before)], strict=True))
            private_grants = owned.graph_context_execution.events[len(before):]
            assert all(a is not b for a, b in zip(after[len(before):], private_grants, strict=True))
        calls.append(len(kwargs['grants']))
        return updated, fresh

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
        activity = trace.native_source_read_progress
        assert [item.sequence for item in activity] == [grant.sequence for grant in grants]
        assert [item.label for item in activity] == [grant.presentation_name for grant in grants]
        assert all(item.status == 'granted' and item.label for item in activity)
        reads.append((kwargs['source_artifact_id'], kwargs['source_revision_id']))
        return original_read(context, **kwargs)

    def send(client, _world, body, _decisions):
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)

    monkeypatch.setattr(AgentConversationService, 'authorize_native_direct_sources', grant)
    monkeypatch.setattr(core.DirectNativeSourceBatch, 'read', read)
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
                        lambda trace: traces.append(agent_turn_trace.retained_trace_payload(trace)))
    case = _fresh_case(publication_lane, tmp_path, monkeypatch, None, False, False, False,
        native_body='direct_support', direct_source=True, message='Who fled?',
        native_source_text='# Additional source\nSeparate source evidence.\n',
        before_provider=lambda adapter, _: adapters.append(adapter), capture_pending=True, dispatch=send)
    events = case.turn.graph_context_execution.events
    granted = [e for e in events if type(e) is NativeDirectSourceAuthorizedV1]
    observed = [e for e in events if type(e) is NativeDirectSourceObservedV1]
    assert len(calls) == 1 and calls[0] == len(granted) == len(observed) == len(reads) > 1
    assert reads == [(g.source_artifact_id, g.source_revision_id) for g in granted]
    assert case.turn.status == 'completed' and case.turn.completion.native_body_citations
    grant_scope, = (row for trace in traces for row in trace.get('app_storage', ())
                    if row['operation'] == 'authorize_native_direct_sources')
    observation_scope, = (row for trace in traces for row in trace.get('app_storage', ())
                          if row['operation'] == 'observe_native_direct_sources')
    assert grant_scope['metrics']['native_source_handoff_view_check']['count'] == 1
    assert ('turn_decode_validation' in observation_scope['metrics']) is divergent_view



def test_direct_grant_batch_cannot_cross_selected_search(application_state_dsn):
    from application_state.errors import ApplicationStateValidationError
    case = direct_grant_case(application_state_dsn, boundary=True)
    before = grant_snapshot(case)
    with pytest.raises(ApplicationStateValidationError, match='not consecutive'):
        commit_grants(case)
    assert grant_snapshot(case) == before


@pytest.mark.parametrize('mode', ['reuse', 'serial', 'bulk', 'after-grant', 'missing-slot', 'resume-slot', 'interrupted-slot'])
def test_ordinary_worldbuilding_acquisition_batch(publication_lane, application_state_dsn, tmp_path, monkeypatch, mode):
    from contextlib import contextmanager
    from hashlib import sha256
    from time import perf_counter

    import dungeonmind.application.vnext as vnext
    from dungeonmind.domain.errors import PersistenceUnavailableError
    from evals.buddy_benchmark import workflow
    from apps.live_control_server.services import agent_turn_trace
    from tests.test_surface_native_build_ordinary import _fresh_case

    bodies = tuple(f'Bridge {i}.\n\nA longer, unrelated note for the archive.\n' for i in range(3))
    additions = tuple((sha256(body.encode()).hexdigest(), body) for body in bodies[1:])
    source_ids = {'human-selected-source', *(digest for digest, _ in additions)}
    publish = vnext.publish_native_text_source_evidence
    view_type = type(publication_lane.repo.open_native_source_view(publication_lane.world.world_id))
    install_recap_passage_reader(monkeypatch, view_type, [])
    open_spans = view_type.read_native_evidence_spans
    original_reserve = core.NativeRecapTransferBudget.reserve_with_replay
    open_batch = getattr(core.DirectNativeSourceBatch, 'read_worldbuilding_group', None)
    open_article = core.DirectNativeSourceBatch.read
    adapters, singles, waves, receipts = [], [], [], []
    unavailable_at = None
    transport_generation = 0
    active = False
    started = ended = None

    # Exercise physical direct reads without reusing the initial keyword search hits.
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    if mode != 'reuse':
        monkeypatch.setattr(NativeBodyNavigation, "discover_initial", lambda self: None)

    def publish_articles(**kwargs):
        request = kwargs['request']
        if request.admission_id in source_ids:
            from apps.live_control_server.services.saved_page_passages import support_spans
            kwargs['request'] = request.model_copy(update={
                'source_classification': 'dungeonbuddy.source:worldbuilding',
                'spans': list(support_spans(request.body_text.encode())),
            })
        return publish(**kwargs)

    def during_direct_read(read):
        def wrapped(*args, **kwargs):
            nonlocal active, started, ended
            started = perf_counter() if started is None else started
            active = True
            try:
                return read(*args, **kwargs)
            finally:
                active = False
                ended = perf_counter()
        return wrapped

    def assert_grants():
        import psycopg

        adapter = adapters[-1]
        turn_id = adapter.fence.turn.turn_id
        replay = adapter.service.inspect_turn(world_id=adapter.world_id, turn_id=turn_id)
        grants = [row for row in replay.graph_context_execution.events if type(row) is NativeDirectSourceAuthorizedV1]
        assert len(grants) == 4
        assert not any(type(row) is NativeDirectSourceObservedV1 for row in replay.graph_context_execution.events)
        with psycopg.connect(application_state_dsn, autocommit=True) as conn:
            assert conn.execute('SELECT turn_id FROM agent.turn WHERE turn_id = %s FOR UPDATE NOWAIT',
                (turn_id,)).fetchone() == (turn_id,)

    @contextmanager
    def reuse_transport():
        nonlocal transport_generation
        transport_generation += 1
        yield

    def forbid_body(*args, **kwargs):
        pytest.fail("Factual group selection opened an entire article")

    monkeypatch.setattr(core, 'open_admitted_native_text', forbid_body)
    monkeypatch.setattr(core, 'open_admitted_native_text_batch', forbid_body)

    def defer_slot(budget, artifact, revision, proof, size):
        if mode in {'missing-slot', 'resume-slot', 'interrupted-slot'} and (
            artifact.source_artifact_id, revision.source_revision_id
        ) == waves[0][1]:
            return None  # Single-only reservation, without charging the failed group.
        return original_reserve(budget, artifact, revision, proof, size)

    def wave(view, keys, **fields):
        nonlocal unavailable_at
        if active:
            if len(keys) == 1:
                singles.append(keys[0][:2])
                if mode == 'interrupted-slot':
                    raise RuntimeError('Stopped after the verified batch prefix')
                if mode == 'resume-slot' and len(singles) == 1:
                    unavailable_at = transport_generation
                    raise PersistenceUnavailableError('Interrupted while opening the outstanding passage')
                if unavailable_at is not None:
                    assert transport_generation > unavailable_at
            else:
                assert_grants()
                waves.append(tuple(key[:2] for key in keys))
                if mode == 'after-grant':
                    unavailable_at = transport_generation
                    raise PersistenceUnavailableError('Bulk open interrupted after the grants committed')
        return open_spans(view, keys, **fields)

    def send(client, world, body, _decisions):
        body['build_authored_references'] = None
        if mode == 'interrupted-slot':
            return client.post('/api/live/agent/turn', json=body)
        template = {key: body[key] for key in ('schema', 'surface', 'owner_scope', 'primary_work',
            'client_work_state', 'graph_request', 'graph_selection', 'build_authored_references')}
        return workflow.capture_case(client, world, template,
            {'id': 'direct-articles', 'question': body['message']}, tmp_path / 'article-context',
            context_only=True, writer_transport=True, build_thread_id=body['client_thread_id'])

    monkeypatch.setattr(vnext, 'publish_native_text_source_evidence', publish_articles)
    if mode in {'after-grant', 'resume-slot'}:
        monkeypatch.setattr(publication_lane.repo, 'reuse_native_source_read_connection', reuse_transport, raising=False)
    monkeypatch.setattr(view_type, 'read_native_evidence_spans', wave)
    monkeypatch.setattr(core.NativeRecapTransferBudget, 'reserve_with_replay', defer_slot)
    if mode == 'serial':
        monkeypatch.setattr(core.DirectNativeSourceBatch, 'worldbuilding_group_limit', 1)
    monkeypatch.setattr(core.DirectNativeSourceBatch, 'read', during_direct_read(open_article))
    if open_batch is not None:
        monkeypatch.setattr(core.DirectNativeSourceBatch, 'read_worldbuilding_group', during_direct_read(open_batch))
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
        lambda trace: receipts.append(agent_turn_trace.retained_trace_payload(trace)))
    case = _fresh_case(publication_lane, tmp_path, monkeypatch, None, False, False, False,
        native_body='direct_support', direct_source='full-document', message='Which bridge?', native_source_text=bodies[0],
        native_corpus_sources=additions, before_provider=lambda adapter, _: adapters.append(adapter),
        capture_pending=True, real_world_binding=True, dispatch=send)
    events = case.turn.graph_context_execution.events
    grants = [row for row in events if type(row) is NativeDirectSourceAuthorizedV1]
    outcomes = [row for row in events if type(row) is NativeDirectSourceObservedV1]
    order = [(row.source_artifact_id, row.source_revision_id) for row in grants]
    assert len(order) == 4
    access = adapters[0].native_corpus_context.access
    unrelated = access.parsed.get_evidence(publication_lane.selection.evidence_ref_id)
    eligible = [key for key in order if key[0] != unrelated.source_artifact_id]
    assert len(eligible) == 3
    assert waves == ([] if mode in {'serial', 'reuse'} else [tuple(eligible)])
    assert singles == {'reuse': [], 'serial': eligible, 'bulk': [], 'after-grant': eligible,
        'missing-slot': eligible[1:2], 'resume-slot': eligible[1:2] * 2, 'interrupted-slot': eligible[1:2]}[mode]
    assert [row.authorization_event_id for row in outcomes] == [row.event_id for row in grants[:len(outcomes)]]
    assert len(outcomes) == (order.index(eligible[1]) if mode == 'interrupted-slot' else 4)
    assert not case.writer.calls
    context = adapters[0].native_corpus_context
    reopened = []
    for key, outcome in zip(order, outcomes):
        if key not in eligible:
            assert outcome.failure_code == "native_body_unavailable" and outcome.excerpt is None
            continue
        catalog, excerpt = outcome.catalog, outcome.excerpt
        assert core.reopen_published_recap_passage(context, authority=catalog.authority, catalog=catalog,
            principal=context.principal) == excerpt.text
        assert excerpt.excerpt_sha256 == sha256(excerpt.text.encode()).hexdigest()
        reopened.append(excerpt.text)
    if mode != 'interrupted-slot':
        assert set(reopened) == {f'Bridge {i}.\n\n' for i in range(3)}
    trace, = [item for item in receipts if item.get('jev_transport')]
    app = [row for row in trace['app_storage'] if row['operation'] in {
        'authorize_native_direct_sources', 'observe_native_direct_sources'}]
    assert len(app) == 2 and sum(row['metrics']['commit']['count'] for row in app) == 2
    batches = [span for span in trace['spans'] if span['name'] == 'native_direct_worldbuilding_passage_group'
               and span['status'] == 'ok']
    if mode == 'bulk':
        batch, = batches
        assert batch['attributes']['source_count'] == batch['attributes']['result_count'] == 4
    if mode in {'serial', 'bulk'}:
        print('ARTICLE_COMPARISON', json.dumps({
            'arm': mode, 'core_waves': len(waves), 'core_singles': len(singles),
            'jev_calls': len(trace['jev_transport']), 'app_commits': 2,
            'core_ms': round((ended - started) * 1000, 2),
            'acquisition_ms': round(app[-1]['end_offset_ms'] - app[0]['start_offset_ms'], 2),
            'evidence': [dict(pin=pin, proof=row.catalog.source.model_dump(mode='json', include={
                'evidence_ref_id', 'access_span_id', 'access_start_byte', 'access_end_byte', 'access_slice_sha256'}),
                excerpt=row.excerpt.model_dump(mode='json', exclude={'text'}))
                for pin, row in zip(order, outcomes, strict=True) if row.catalog is not None],
        }))


@pytest.mark.parametrize('mixed', [False, True])
def test_mid_group_read_failure_retains_grants_and_prior_observation(publication_lane, tmp_path, monkeypatch, mixed):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.native_execution import NativeWriterAuthorizedV1
    from apps.live_control_server.services import build_construction_stream
    original = core.DirectNativeSourceBatch.read
    adapters, reads, announced = [], [], []
    view_type = type(publication_lane.repo.open_native_source_view(publication_lane.world.world_id))
    install_recap_passage_reader(monkeypatch, view_type, [])

    def failing_read(*args, **kwargs):
        reads.append(kwargs['source_artifact_id'])
        if len(reads) == 2:
            raise RuntimeError('Injected second source read failure')
        return original(*args, **kwargs)

    def send(client, _world, body, _decisions):
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)

    monkeypatch.setattr(core.DirectNativeSourceBatch, 'read', failing_read)
    monkeypatch.setattr(build_construction_stream, 'observe_retrieval',
        lambda event: announced.append(event['label']) if event['stage'] == 'source' else None)
    fields = dict(native_body='direct_support', native_source_text='# Additional source\nSeparate source evidence.\n',
                  before_provider=lambda adapter, _: adapters.append(adapter))
    if mixed:
        case = _fresh_case(publication_lane, tmp_path, monkeypatch, None, False, False, False,
            direct_source='mixed', capture_pending=True, dispatch=send, **fields)
        assert case.response.status_code >= 400
    else:
        with pytest.raises(AssertionError):  # The older fixture requires HTTP 200.
            _fresh_case(publication_lane, tmp_path, monkeypatch, None, False, False, False,
                direct_source=True, **fields)
    a = adapters[-1]
    turn = a.service.inspect_turn(world_id=a.world_id, turn_id=a.turn.turn_id)
    events = turn.graph_context_execution.events
    grants = [e for e in events if type(e) is NativeDirectSourceAuthorizedV1]
    observed = [e for e in events if type(e) is NativeDirectSourceObservedV1]
    assert len(reads) == 2 and len(grants) > 1 and len(observed) == 1
    assert observed[0].authorization_event_id == grants[0].event_id
    if mixed:
        assert not any(type(e) is NativeBodySearchAuthorizedV1 for e in events)
    assert not any(type(e) is NativeWriterAuthorizedV1 for e in events)
    assert turn.status == 'interrupted' and turn.completion is None
    trace = a.service.list_context_trace_attempts(world_id=a.world_id, turn_id=turn.turn_id)[-1]
    progress = trace.native_source_read_progress
    assert [row.sequence for row in progress] == [grant.sequence for grant in grants]
    assert [row.label for row in progress] == [grant.presentation_name for grant in grants]
    settled = 'complete' if observed[0].excerpt is not None else 'unavailable'
    assert [row.status for row in progress] == [settled, *('granted' for _ in grants[1:])]
    assert announced == [grant.presentation_name[:128] for grant in grants[:2]]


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


@pytest.mark.parametrize('outcome', [
    'complete', 'incomplete-terms', 'changed-term-revision', 'term-transport-failure', 'unavailable',
    'byte-limit-refusal', 'epoch-changed', 'wide-passage', 'revoked-after-defer', 'middle-deferred',
    'deferred-transport-failure', 'deferred-integrity-error', 'integrity-error', 'nomination-error', 'app-settlement-error',
])
def test_ordinary_direct_recaps_share_passage_read_and_reopen_citations(
    publication_lane, application_state_dsn, tmp_path, monkeypatch, outcome,
):
    """A single ballot acquires registered recap passages after their grants."""
    from contextlib import contextmanager
    from dataclasses import replace
    from hashlib import sha256
    import dungeonmind.application.vnext as vnext
    import psycopg
    from dungeonmind.domain.errors import PersistenceIntegrityError, PersistenceUnavailableError
    from application_state.agent_conversation.plan_jev_decision import current_selection
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
    from apps.live_control_server.services import build_related_pages, native_source_display
    from tests.test_surface_native_build_ordinary import _fresh_case

    # This fixture selects a direct recap batch from a World without related saved pages.
    monkeypatch.setattr(build_related_pages, 'discover', lambda _request: ())
    detail = (' The repairs were careful and durable, and the group examined the work afterward.'
              if outcome == 'wide-passage' else '')
    bodies = (
        f'---\ntitle: First recap\n---\n\nÉphanna repaired the bridge.{detail}\n\nUnrelated first detail.\n',
        f'---\ntitle: Second recap\n---\n\nThe guard repaired the bridge.{detail}\n\nUnrelated second detail.\n',
    )
    deferred_middle = outcome in {'middle-deferred', 'deferred-integrity-error', 'deferred-transport-failure'}
    if deferred_middle:
        bodies += ('---\ntitle: Third recap\n---\n\nThe patrol repaired the bridge.\n\nUnrelated third detail.\n',)
    extra_sources = tuple((sha256(body.encode()).hexdigest(), body) for body in bodies[1:])
    admission_positions = {'human-selected-source': 0} | {
        digest: index for index, (digest, _) in enumerate(extra_sources, 1)
    }
    published = {}
    publish_original = vnext.publish_native_text_source_evidence

    def publish(*args, **kwargs):
        request = kwargs['request']
        if request.admission_id in admission_positions:
            index = admission_positions[request.admission_id]
            raw = bodies[index].encode()
            request = type(request).model_validate(request.model_dump() | {
                'origin': {'namespace': 'dungeonbuddy.app-recap-source.v1',
                           'object_id': f'fixture-recap-{index}', 'revision_id': 'fixture-revision'},
                'spans': _recap_source_spans(bodies[index], raw, sha256(raw).hexdigest()),
            })
            kwargs['request'] = request
            result = publish_original(*args, **kwargs)
            published[result.source_artifact_id] = result
            return result
        return publish_original(*args, **kwargs)

    monkeypatch.setattr(vnext, 'publish_native_text_source_evidence', publish)
    display_original = native_source_display.source_display_metadata

    def display(items, world_id):
        rows = display_original(items, world_id)
        for item, row in zip(items, rows, strict=True):
            if item.origin and item.origin.object_id.startswith('fixture-recap-'):
                index = int(item.origin.object_id[-1])
                row.update(label=f'Session {index + 9} recap', kind='recap', campaign_id='fixture-c1',
                           session_id=f'session-{index + 9}', status='available',
                           metadata_revision='fixture-revision', origin_matches_current_metadata=True)
        return rows

    monkeypatch.setattr(native_source_display, 'source_display_metadata', display)
    requested, adapters, passage_batches, retries = [], [], [], []
    selected_grants = []
    advance_epoch = False
    repo_type = type(publication_lane.repo)
    original_view = repo_type.open_native_source_view

    def open_view(repository, *args, **kwargs):
        nonlocal advance_epoch
        view = original_view(repository, *args, **kwargs)
        if advance_epoch:
            advance_epoch = False
            return SimpleNamespace(epoch=view.epoch + 1)
        return view

    monkeypatch.setattr(repo_type, 'open_native_source_view', open_view)
    view_type = type(publication_lane.repo.open_native_source_view(publication_lane.world.world_id))
    install_recap_passage_reader(monkeypatch, view_type, requested)
    term_searches = []
    search_terms = core.search_admitted_native_spans
    transport_generation = 0
    interrupted_at = None

    @contextmanager
    def reuse_transport():
        nonlocal transport_generation
        transport_generation += 1
        yield

    if outcome in {'term-transport-failure', 'deferred-transport-failure'}:
        monkeypatch.setattr(publication_lane.repo, 'reuse_native_source_read_connection', reuse_transport, raising=False)

    if outcome == 'changed-term-revision':
        read_terms = view_type.read_native_evidence_terms

        def changed_term_revision(view, keys, **kwargs):
            rows, complete = read_terms(view, keys, **kwargs)
            if len({key[0] for key in keys}) > 1:
                wrong = rows[0].span_proof.model_copy(update={'source_revision_id': 'srev:wrong'})
                return (replace(rows[0], span_proof=wrong), *rows[1:]), complete
            return rows, complete

        monkeypatch.setattr(view_type, 'read_native_evidence_terms', changed_term_revision)

    def terms_for_group(access, evidence_ids, terms, **kwargs):
        nonlocal interrupted_at
        owners = {artifact for artifact, receipt in published.items()
                  if any(binding.evidence_ref_id in evidence_ids for binding in receipt.bindings)}
        term_searches.append(len(owners))
        if outcome == 'term-transport-failure':
            if len(owners) > 1:
                adapter = adapters[-1]
                turn_id = adapter.turn.turn_id
                turn = adapter.service.inspect_turn(world_id=adapter.world_id, turn_id=turn_id)
                grants = {row.source_artifact_id for row in turn.graph_context_execution.events
                          if type(row) is NativeDirectSourceAuthorizedV1}
                assert grants == owners
                with psycopg.connect(application_state_dsn, autocommit=True) as conn:
                    assert conn.execute('SELECT turn_id FROM agent.turn WHERE turn_id = %s FOR UPDATE NOWAIT',
                        (turn_id,)).fetchone() == (turn_id,)
                interrupted_at = transport_generation
                raise PersistenceUnavailableError('Stopped after the recap grants committed')
            if interrupted_at is not None:
                assert transport_generation > interrupted_at
        result = search_terms(access, evidence_ids, terms, **kwargs)
        if outcome == 'incomplete-terms' and len(owners) > 1:
            return replace(result, matches=(), complete=False)
        return result

    monkeypatch.setattr(core, 'search_admitted_native_spans', terms_for_group)
    original_spans = core.open_admitted_native_evidence_spans
    nominations = []
    original_nominate = core._nominate_direct_recap

    def nominate(fresh, source, query, refs, **options):
        artifact_id = source.source_artifact.source_artifact_id
        nominations.append(artifact_id)
        if outcome == 'nomination-error' and len(nominations) >= 2 and artifact_id == nominations[1]:
            raise PersistenceIntegrityError('Fixture second source nomination error')
        return original_nominate(fresh, source, query, refs, **options)

    monkeypatch.setattr(core, '_nominate_direct_recap', nominate)

    def charge_prior_transfers(artifact, revision, proof, body_size, *, final_room):
        # Prior exact bounded reads can overlap, but they still charge
        # physical bytes. Keep the verified source size intact.
        for offset in range(0, body_size - final_room, proof.end_byte - proof.start_byte):
            prior = SimpleNamespace(start_byte=proof.start_byte,
                end_byte=min(proof.end_byte, proof.start_byte + body_size - final_room - offset))
            assert adapters[-1].recap_transfer_budget.reserve(artifact, revision, prior, body_size)

    def open_spans(access, evidence_ids, **kwargs):
        nonlocal advance_epoch, interrupted_at
        if len(evidence_ids) == len(bodies):
            adapter = adapters[-1]
            turn = adapter.service.inspect_turn(world_id=adapter.world_id, turn_id=adapter.turn.turn_id)
            selected = current_selection(turn)
            grants = [e for e in turn.graph_context_execution.events
                      if type(e) is NativeDirectSourceAuthorizedV1
                      and e.provider_attempt_id == selected.controller_attempt_id
                      and e.source_artifact_id in published]
            assert len(grants) == len(bodies)
            assert {g.source_artifact_id for g in grants} == set(published)
            assert not any(type(e) is NativeDirectSourceObservedV1
                           and e.authorization_event_id in {g.event_id for g in grants}
                           for e in turn.graph_context_execution.events)
            passage_batches.append(tuple(evidence_ids))
            if outcome == 'byte-limit-refusal':
                reserve_actual = kwargs['reserve_transfer']

                def charge_before_first(artifact, revision, proof, body_size):
                    if proof.evidence_ref_id == evidence_ids[0]:
                        charge_prior_transfers(artifact, revision, proof, body_size,
                            final_room=proof.end_byte - proof.start_byte)
                    return reserve_actual(artifact, revision, proof, body_size)

                kwargs['reserve_transfer'] = charge_before_first
            if outcome == 'revoked-after-defer' or deferred_middle:
                selected_grants.extend(grants)
                reserve_actual = kwargs['reserve_transfer']
                deferred_ref = evidence_ids[1 if deferred_middle else 0]

                def defer_one(artifact, revision, proof, body_size):
                    if proof.evidence_ref_id == deferred_ref:
                        charge_prior_transfers(artifact, revision, proof, body_size,
                            final_room=2 * (proof.end_byte - proof.start_byte))
                    return reserve_actual(artifact, revision, proof, body_size)

                kwargs['reserve_transfer'] = defer_one
        elif passage_batches and evidence_ids[0] in passage_batches[0]:
            retries.append(evidence_ids[0])
            if outcome == 'deferred-transport-failure':
                if interrupted_at is None:
                    interrupted_at = transport_generation
                    raise PersistenceUnavailableError('Stopped on the outstanding recap passage')
                assert transport_generation > interrupted_at
            if outcome in {'integrity-error', 'deferred-integrity-error'} and evidence_ids[0] == passage_batches[0][1]:
                raise PersistenceIntegrityError('Fixture second source integrity error')
        opened = original_spans(access, evidence_ids, **kwargs)
        if outcome == 'revoked-after-defer' and passage_batches and evidence_ids == (passage_batches[0][0],):
            revoked = selected_grants[1]
            publication_lane.repo.withdraw_native_source(
                space_id=access.space_id, source_artifact_id=revoked.source_artifact_id,
                source_revision_id=revoked.source_revision_id,
            )
        if len(evidence_ids) == len(bodies):
            if outcome == 'integrity-error':
                raise PersistenceIntegrityError('Fixture group integrity error after transfer')
            if outcome == 'epoch-changed':
                advance_epoch = True
            if outcome == 'wide-passage':
                assert opened.passages == (None, None)
            if outcome in {'byte-limit-refusal', 'revoked-after-defer'}:
                assert opened.passages[0] is None and opened.passages[1] is not None
            if deferred_middle:
                assert tuple(p is not None for p in opened.passages) == (True, False, True)
            if outcome == 'unavailable':
                return replace(opened, passages=(opened.passages[0], None), complete=False)
        return opened

    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_spans)
    original_one, original_batch = core.open_admitted_native_text, core.open_admitted_native_text_batch

    def no_recap_one(access, evidence_id):
        assert not any(evidence_id in {b.evidence_ref_id for b in receipt.bindings}
                       for receipt in published.values())
        return original_one(access, evidence_id)

    def no_recap_batch(access, evidence_ids):
        assert not set(evidence_ids) & {b.evidence_ref_id for receipt in published.values()
                                        for b in receipt.bindings}
        return original_batch(access, evidence_ids)

    monkeypatch.setattr(core, 'open_admitted_native_text', no_recap_one)
    monkeypatch.setattr(core, 'open_admitted_native_text_batch', no_recap_batch)

    append_connections = []
    if outcome == 'app-settlement-error':
        from application_state.agent_conversation.service import AgentConversationService
        from application_state.errors import ApplicationStateIntegrityError

        original_append = AgentConversationService._append_pending_retrieval_suffix

        def fail_before_settlement_commit(service, conn, turn, events, **kwargs):
            appended = original_append(service, conn, turn, events, **kwargs)
            if type(events[0]) is NativeDirectSourceAuthorizedV1:
                append_connections.append(conn)
            if type(events[0]) is NativeDirectSourceObservedV1:
                append_connections.append(conn)
                raise ApplicationStateIntegrityError('Fixture failure after writing direct recap outcomes')
            return appended

        monkeypatch.setattr(AgentConversationService, '_append_pending_retrieval_suffix', fail_before_settlement_commit)

    def send(client, _world, body, _decisions):
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)

    case = _fresh_case(publication_lane, tmp_path, monkeypatch, None, False, False, False,
        message='Who repaired the bridge?', native_body='direct_support',
        direct_source='session-9-through-11-recaps' if deferred_middle else 'session-9-and-10-recaps',
        native_source_text=bodies[0], native_corpus_sources=extra_sources,
        before_provider=lambda adapter, _: adapters.append(adapter), capture_pending=True, dispatch=send)
    events = case.turn.graph_context_execution.events
    grants = [e for e in events if type(e) is NativeDirectSourceAuthorizedV1
              and e.source_artifact_id in published]
    observed = [e for e in events if type(e) is NativeDirectSourceObservedV1
                and e.authorization_event_id in {g.event_id for g in grants}]
    assert len(published) == len(grants) == len(bodies)
    if outcome == 'complete':
        assert term_searches == [2]
    elif outcome in {'incomplete-terms', 'changed-term-revision', 'term-transport-failure'}:
        assert term_searches == [2, 1, 1]
    if outcome == 'app-settlement-error':
        grant_connection, outcome_connection = append_connections
        assert grant_connection is outcome_connection and grant_connection.closed
        assert len(passage_batches) == 1 and not retries and not observed
        assert case.turn.status == 'interrupted' and case.turn.completion is None
        assert not case.writer.calls
        return
    if outcome == 'nomination-error':
        assert not passage_batches
        assert nominations == [g.source_artifact_id for g in grants] * 2
        first, = observed
        assert first.authorization_event_id == grants[0].event_id and first.excerpt is not None
        assert case.turn.status == 'interrupted' and case.turn.completion is None
        return
    if outcome == 'term-transport-failure':
        assert not passage_batches
    else:
        assert len(passage_batches) == 1
    if outcome == 'revoked-after-defer':
        assert retries == [passage_batches[0][0]]
    elif deferred_middle:
        assert retries == [passage_batches[0][1]] * (2 if outcome == 'deferred-transport-failure' else 1)
    else:
        assert retries == (list(passage_batches[0])
                           if outcome in {'epoch-changed', 'wide-passage', 'integrity-error'} else [])
    if outcome in {'integrity-error', 'deferred-integrity-error'}:
        first, = observed
        assert first.authorization_event_id == grants[0].event_id
        assert first.catalog.span_pin.evidence_ref_id == passage_batches[0][0]
        assert case.turn.status == 'interrupted' and case.turn.completion is None
        return
    assert [e.authorization_event_id for e in observed] == [g.event_id for g in grants]
    expected_availability = (True,) * len(bodies) if deferred_middle else (
        outcome != 'byte-limit-refusal', outcome not in {'unavailable', 'revoked-after-defer'},
    )
    assert tuple(e.excerpt is not None for e in observed) == expected_availability
    available = [e for e in observed if e.excerpt is not None]
    if outcome == 'wide-passage':
        assert all(2 * len(e.excerpt.text.encode()) >= e.catalog.body_bytes for e in available)
    if passage_batches:
        assert tuple(ref for ref, ok in zip(passage_batches[0], expected_availability, strict=True) if ok) == tuple(
            e.catalog.span_pin.evidence_ref_id for e in available)
    assert case.turn.status == 'completed'
    citations = case.turn.completion.native_body_citations
    for observed_read in available:
        index, citation = next((i, c) for i, c in enumerate(citations)
                               if c.read_event_id == observed_read.event_id)
        response = case.client.get(f'/api/live/agent/worlds/{case.world}/conversation/turns/'
                                   f'{case.turn.turn_id}/native-body-excerpts/{index}')
        assert response.status_code == 200, response.text
        assert response.json()['content'] == observed_read.excerpt.text
        assert response.json()['citation']['excerpt_sha256'] == citation.excerpt_sha256


@pytest.mark.parametrize('condition,expected', [
    ('pending-exact-section', 'adjacent'),
    ('no-novel-term', 'cached'),
    ('no-pending-section', 'cached'),
    ('different-pending-section', 'cached'),
    ('overlap', 'cached'),
    ('gap', 'cached'),
    ('unavailable-alternative', 'cached'),
])
def test_direct_recap_cached_ballot_prefers_adjacent_novel_term(monkeypatch, condition, expected):
    from dungeonmind.contracts.vnext.native_source import NativeTextSpanPin
    from application_state.agent_conversation.native_corpus import native_body_handle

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
    adjacent_start = {'overlap': 2449, 'gap': 2451}.get(condition, 2450)
    adjacent = pin('adjacent', adjacent_start, adjacent_start + 834)
    pins = {p.evidence_ref_id: p for p in (cached, peer, adjacent)}
    source = SimpleNamespace(source_artifact=artifact, source_revision=revision, evidence_ref_ids=tuple(pins))
    for p in (cached, peer):
        assert budget.reserve(artifact, revision, p, 6500)
    captured = {p.evidence_ref_id: (SimpleNamespace(span_pin=p, source=SimpleNamespace(proof_epoch=1),
        catalog_sha256=p.evidence_ref_id, sections=(SimpleNamespace(section_id=p.span_id),),
        body_bytes=6500, authority=authority), '') for p in (cached, peer)}
    hits = {'cached': ('gate', 'wall'), 'peer': ('river',),
            'adjacent': ('gate',) if condition == 'no-novel-term' else ('signal',)}
    calls = []

    def search(_access, refs, tokens, *, max_matches):
        calls.append('terms')
        assert set(tokens) >= set(term for match in hits.values() for term in match)
        return SimpleNamespace(matches=tuple(SimpleNamespace(pin=pins[ref], matched_terms=hits[ref]) for ref in refs))

    def open_passage(_access, refs, *, reserve_transfer):
        ref, = refs
        calls.append(ref)
        p = pins[ref]
        if ref == 'adjacent' and condition == 'unavailable-alternative':
            return SimpleNamespace(passages=(None,))
        assert reserve_transfer(artifact, revision, p, 6500)
        return SimpleNamespace(passages=(SimpleNamespace(pin=p),))

    monkeypatch.setattr(core, '_recap_context_types', lambda *_: {'recap_passage'})
    monkeypatch.setattr(core, 'search_admitted_native_spans', search)
    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_passage)
    monkeypatch.setattr(core, '_registered_recap_passage', lambda _fresh, _source, passage: passage.pin.evidence_ref_id)

    selected = peer if condition == 'different-pending-section' else cached
    pending = () if condition == 'no-pending-section' else (
        native_body_handle(selected.evidence_ref_id, selected.span_id),
    )
    assert core._read_selected_passage(fresh, source, 'what happened at the gate wall river signal?',
        reserve_transfer=budget, captured_passages=captured, pending_section_handles=pending) == expected
    assert calls == (['terms', 'adjacent'] if condition in {'pending-exact-section', 'unavailable-alternative'}
                     else ['terms'])


@pytest.mark.parametrize('condition, expected_opens, expected', [
    ('disjoint', ['disjoint'], 'disjoint'),
    ('touching-only', ['incumbent'], 'incumbent'),
    ('overlapping-alternative', ['incumbent'], 'incumbent'),
    ('fewer-matches', ['incumbent'], 'incumbent'),
    ('unavailable', ['disjoint', 'incumbent'], 'incumbent'),
    ('unavailable-and-charged', ['disjoint'], None),
])
def test_direct_recap_uncached_ballot_prefers_equal_count_disjoint_text(
    monkeypatch, condition, expected_opens, expected,
):
    key = ('artifact', 'revision', 'a' * 64)
    artifact = SimpleNamespace(source_artifact_id=key[0], source_classification='dungeonbuddy.source:session_recap')
    revision = SimpleNamespace(source_revision_id=key[1], content_sha256=key[2])
    budget = core.NativeRecapTransferBudget(lambda: None)
    budget._extents[key[:2]] = (key[2], 6500, 0)

    def pin(ref, start, end):
        return SimpleNamespace(evidence_ref_id=ref, source_artifact_id=key[0], source_revision_id=key[1],
            content_sha256=key[2], start_byte=start, end_byte=end, slice_sha256='b' * 64)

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

    assert core._read_selected_passage(fresh, source, 'tower river bell', reserve_transfer=budget) == expected
    assert len(term_calls) == 1 and opened == expected_opens


@pytest.mark.parametrize('deferred', [False, True])
def test_direct_recap_group_only_falls_back_for_unavailable_slots(monkeypatch, deferred):
    pin_a, pin_b, incumbent = (
        SimpleNamespace(evidence_ref_id=ref) for ref in ('replacement', 'unchanged', 'incumbent')
    )
    scope = object()
    deferred_refs = set()
    opened = []

    def open_spans(access, refs, *, reserve_transfer):
        assert access is scope
        opened.append(refs)
        if refs == ('replacement', 'unchanged'):
            if deferred:
                deferred_refs.add('replacement')
            return SimpleNamespace(passages=(None, SimpleNamespace(pin=pin_b)))
        assert refs == ('incumbent',)
        return SimpleNamespace(passages=(SimpleNamespace(pin=incumbent),))

    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_spans)
    nominations = (core._DirectRecapNomination(pin_a, None, fallback=incumbent),
                   core._DirectRecapNomination(pin_b, None))
    result = core._open_direct_recap_nominations(scope, nominations,
        reserve_transfer=None, budget=SimpleNamespace(allows_pin=lambda pin: pin is incumbent),
        deferred_refs=deferred_refs)
    assert result[1].pin is pin_b
    if deferred:
        assert result[0] is None
        assert opened == [('replacement', 'unchanged')]
    else:
        assert result[0].pin is incumbent
        assert opened == [('replacement', 'unchanged'), ('incumbent',)]


def test_grouped_recap_terms_preserve_individual_nomination_across_waves(monkeypatch):
    fresh = SimpleNamespace(access=object(), source_presentation={})
    recaps, matches = [], {}
    for index, session in enumerate((10, 10, 11)):
        key = (f'artifact-{index}', 'revision', 'a' * 64)
        fresh.source_presentation[key] = ('campaign', session, None)
        source = SimpleNamespace(
            source_artifact=SimpleNamespace(source_artifact_id=key[0]),
            source_revision=SimpleNamespace(source_revision_id=key[1], content_sha256=key[2]),
        )
        refs = (f'{index}-late', f'{index}-early')
        for ref, term in zip(refs, ('zulu', 'alpha00'), strict=True):
            pin = SimpleNamespace(evidence_ref_id=ref, start_byte=100, end_byte=200)
            matches[ref] = SimpleNamespace(pin=pin, matched_terms=(term,))
        recaps.append((index, key, source, refs, ()))

    calls = []

    def search(access, refs, terms, *, max_matches):
        assert access is fresh.access and max_matches == len(refs)
        calls.append((tuple(refs), terms))
        return SimpleNamespace(complete=True, scanned_spans=len(refs), matches=tuple(
            matches[ref] for ref in refs if matches[ref].matched_terms[0] in terms
        ))

    monkeypatch.setattr(core, 'search_admitted_native_spans', search)
    query = {'session', 'recap', '10', '11', 'zulu'} | {f'alpha{i:02d}' for i in range(16)}
    prefetched = core._prefetch_direct_recap_matches(fresh, query, recaps)
    assert set(prefetched) == {0, 1}
    assert [len(refs) for refs, _ in calls] == [4, 4]
    assert calls[0][1][0] == '11' and calls[1][1][-1] == 'zulu'

    calls.clear()
    for index, _, source, refs, _ in recaps:
        grouped = core._nominate_direct_recap(fresh, source, query, refs,
                                              prefetched_matches=prefetched.get(index))
        individual = core._nominate_direct_recap(fresh, source, query, refs)
        assert grouped.pin == individual.pin == matches[refs[1]].pin
    assert [terms[0] for _, terms in calls[::2]] == ['11', '11', '10', '10']


@pytest.mark.parametrize('mode, expected', [
    ('exact', ('companion',)),
    ('other-section', ('incumbent',)),
    ('stale', ('incumbent',)),
    ('different-terms', ('incumbent',)),
    ('unavailable', ('companion', 'incumbent')),
])
def test_direct_recap_prefers_shorter_neighbor_on_same_ballot(monkeypatch, mode, expected):
    from application_state.agent_conversation.native_corpus import native_body_handle
    from dungeonmind.contracts.vnext.native_source import NativeTextSpanPin

    authority = object()
    fresh = SimpleNamespace(access=object(), authority=authority, source_presentation={})
    artifact = SimpleNamespace(source_artifact_id='artifact', source_classification='dungeonbuddy.source:session_recap')
    revision = SimpleNamespace(source_revision_id='revision', content_sha256='a' * 64)
    budget = core.NativeRecapTransferBudget(lambda: None)
    budget._extents = {('artifact', 'revision'): (revision.content_sha256, 6500, 0)}

    def pin(ref, start, end):
        return NativeTextSpanPin(evidence_ref_id=ref, span_id='span-' + ref, source_artifact_id='artifact',
            source_revision_id='revision', content_sha256=revision.content_sha256,
            start_byte=start, end_byte=end, slice_sha256='b' * 64)

    incumbent = pin('incumbent', 250, 1188)
    cached = pin('cached', 1900, 2450)
    companion = pin('companion', 2450, 3284)
    assert budget.reserve(artifact, revision, cached, 6500)
    section = SimpleNamespace(section_id='section')
    catalog = SimpleNamespace(span_pin=cached, source=SimpleNamespace(proof_epoch=1),
        catalog_sha256='catalog', sections=(section,), body_bytes=6500,
        authority=object() if mode == 'stale' else authority)
    pending = native_body_handle(catalog.catalog_sha256, 'other' if mode == 'other-section' else section.section_id)
    hits = (
        SimpleNamespace(pin=incumbent, matched_terms=('gate', 'wall')),
        SimpleNamespace(pin=cached, matched_terms=('river',)),
        SimpleNamespace(pin=companion, matched_terms=('gate', 'signal') if mode == 'different-terms' else ('gate', 'wall')),
    )
    by_ref = {hit.pin.evidence_ref_id: hit.pin for hit in hits}
    source = SimpleNamespace(source_artifact=artifact, source_revision=revision, evidence_ref_ids=tuple(by_ref))
    opened = []

    def open_passage(_access, refs, *, reserve_transfer):
        ref, = refs
        opened.append(ref)
        proof = by_ref[ref]
        assert reserve_transfer(artifact, revision, proof, 6500)
        return SimpleNamespace(passages=(None if mode == 'unavailable' and ref == 'companion'
                                         else SimpleNamespace(pin=proof),))

    monkeypatch.setattr(core, '_recap_context_types', lambda *_: {'recap_passage'})
    monkeypatch.setattr(core, 'search_admitted_native_spans', lambda *_args, **_kwargs: SimpleNamespace(matches=hits))
    monkeypatch.setattr(core, 'open_admitted_native_evidence_spans', open_passage)
    monkeypatch.setattr(core, '_registered_recap_passage', lambda _fresh, _source, passage: passage.pin.evidence_ref_id)

    assert core._read_selected_passage(fresh, source, 'gate wall river signal', reserve_transfer=budget,
        captured_passages={'cached': (catalog, '')}, pending_section_handles={pending}) == expected[-1]
    assert tuple(opened) == expected


@pytest.mark.parametrize("text, eligible", [
    ("À l’aube, Néra portait un manteau.\r\n", True),
    ("One line.\nAlready has two selectable lines.", False),
    ("A" * 500, True), ("A" * 501, False),
    ("One account.\n\nAnother account.", False),
    ("# Account\nA story.", False),
    ("- An item.", False),
    ("A story.\n\n[Map](dmb-node:map)", False),
])
def test_direct_indivisible_note_keeps_exact_full_source_label(lane, text, eligible):
    from tests.test_native_corpus_source_access import archived_capture
    from application_state.agent_conversation import native_corpus as bodies
    from application_state.agent_conversation.native_writer import body_handle

    admit(lane, body=text)
    snapshot = archived_capture(lane)
    catalog, excerpt = bodies.build_native_full_document(snapshot.authority, snapshot.members[0], text)
    read = NativeDirectSourceObservedV1(event_id=uuid4(), sequence=1, authorization_event_id=uuid4(),
        catalog=catalog, excerpt=excerpt, failure_code=None, passage_policy="short_prose_v1")

    def project(*events):
        return bodies.body_frame_and_supports(snapshot.authority, SimpleNamespace(events=events),
            body_handle, passages_only=True, catalogs={catalog.catalog_sha256: catalog})

    assert not project()[1]
    assert not project(read.model_copy(update={"passage_policy": None}))[1]
    frame, supports = project(read)
    assert bool(supports) == eligible
    if eligible:
        row, = frame["excerpts"]
        assert row["text"] == text and row["extent_kind"] == "full_document"
        citation = bodies.body_citation(supports[0], index=0, text="Answer", producer=uuid4(), envelope_sha256="a"*64)
        assert citation.selector_policy == "native_full_document_v1"
        assert citation.excerpt_sha256 == catalog.source.revision.content_sha256
        session = catalog.model_copy(update={"source": catalog.source.model_copy(update={"session_scope": 1})})
        assert not bodies._is_writer_passage(read, session)


@pytest.mark.parametrize("condition", ["overview", "topic", "other", "partial", "filtered", "unnamed", "no_campaign"])
def test_only_explicit_overview_can_nominate_after_verified_miss(monkeypatch, condition):
    source = SimpleNamespace(source_artifact=SimpleNamespace(source_artifact_id="id"),
                             source_revision=SimpleNamespace(source_revision_id="v", content_sha256="a"*64))
    key = ("id", "v", "a"*64)
    fresh = SimpleNamespace(access=object(), source_presentation={
        key: ("Recap", 4 if condition != "unnamed" else "unestablished", None if condition=="no_campaign" else "c")
    })
    monkeypatch.setattr(core, "is_registered_recap", lambda s: s is source)
    monkeypatch.setattr(core, "_direct_term_searches", lambda *args: iter([SimpleNamespace(
        matches=(), complete=condition != "partial", scanned_spans=int(condition != "filtered")
    )]))
    picked = object()
    monkeypatch.setattr(core, "_overview_nomination", lambda *args: picked)
    result = core._nominate_direct_recap(fresh, source, {"refresh"}, ["ref"],
        budget=core.NativeRecapTransferBudget(lambda: None),
        overview_sessions={"topic": (), "other": (5,)}.get(condition, (4,)))
    assert result is (picked if condition == "overview" else None)


def test_overview_excludes_whole_planned_unverified_and_over_budget(monkeypatch):
    key = ("id", "r", "h")
    lengths = {"whole": 100, "planned": 95, "unknown": 90, "refused": 85, "story": 70, "title": 5}
    def records(keys):
        for _, _, ref in keys:
            yield SimpleNamespace(artifact=SimpleNamespace(source_artifact_id="id"),
                revision=SimpleNamespace(source_revision_id="r", content_sha256="h"), body_size=100,
                proof=SimpleNamespace(evidence_ref_id=ref, span_id=ref, start_byte=0, end_byte=lengths[ref]))
    access = SimpleNamespace(parsed=SimpleNamespace(evidence_by_id={
        ref: SimpleNamespace(source_span_ref_id=ref) for ref in lengths
    }), source_view=SimpleNamespace(get_native_span_metadata=records))
    monkeypatch.setattr(core, "_recap_span_pin", lambda a, r, proof: proof)
    monkeypatch.setattr(core, "_recap_passage_planning", lambda a, p: p.span_id if p.span_id in
                        ("planned", "unknown") else "outside_planning_section")
    budget = SimpleNamespace(allows_pin=lambda p: p.span_id != "refused")
    assert core._overview_nomination(access, key, lengths, budget).pin.span_id == "story"
    with pytest.raises(ValueError, match="differs"):
        core._overview_nomination(access, ("id", "r", "other"), lengths, budget)


@pytest.mark.parametrize("filtered", ["none", "batch", "batch_and_individual"])
def test_grouped_overview_preserves_topical_hit_and_rechecks_filtered_miss(monkeypatch, filtered):
    fresh = SimpleNamespace(access=object(), source_presentation={})
    slots = []
    for index, ref in enumerate(("miss", "hit")):
        key = (ref, "rev", "a" * 64)
        fresh.source_presentation[key] = ("Recap", index + 1, "campaign")
        source = SimpleNamespace(
            source_artifact=SimpleNamespace(source_artifact_id=ref),
            source_revision=SimpleNamespace(source_revision_id="rev", content_sha256=key[2]),
        )
        slots.append((index, key, source, (ref,), ()))
    pin = SimpleNamespace(evidence_ref_id="hit", start_byte=0, end_byte=20,
                          source_artifact_id="hit", source_revision_id="rev", content_sha256="a" * 64)
    match = SimpleNamespace(pin=pin, matched_terms=("refresh",))
    calls = []

    def search(access, refs, terms, *, max_matches):
        calls.append(tuple(refs))
        skipped = "miss" in refs and (filtered == "batch_and_individual"
                                      or filtered == "batch" and len(refs) > 1)
        return SimpleNamespace(complete=True, scanned_spans=len(refs) - int(skipped),
                               matches=(match,) if "hit" in refs else ())

    monkeypatch.setattr(core, "search_admitted_native_spans", search)
    monkeypatch.setattr(core, "is_registered_recap", lambda source: True)
    budget = core.NativeRecapTransferBudget(lambda: None)
    monkeypatch.setattr(budget, "allows_pin", lambda p: True)
    monkeypatch.setattr(budget, "covers_pin", lambda p: False)
    fallback = object()
    monkeypatch.setattr(core, "_overview_nomination", lambda *args: fallback)
    query = {"refresh"}
    prefetched = core._prefetch_direct_recap_matches(fresh, query, slots)
    assert set(prefetched) == ({0, 1} if filtered == "none" else set())

    def choose(slot, cached):
        i, _, source, refs, _ = slot
        return core._nominate_direct_recap(fresh, source, query, refs, budget=budget,
            prefetched_matches=cached.get(i), overview_sessions=(1, 2))

    grouped = [choose(slot, prefetched) for slot in slots]
    assert calls == [("miss", "hit")] + ([] if filtered == "none" else [("miss",), ("hit",)])
    assert grouped == [choose(slot, {}) for slot in slots]
    assert grouped[0] is (None if filtered == "batch_and_individual" else fallback)
    assert grouped[1].pin == pin
