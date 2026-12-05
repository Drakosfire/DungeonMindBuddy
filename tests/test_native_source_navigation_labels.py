"""Agent and human navigation adopt one producer display join, not new authority."""
from types import SimpleNamespace

import pytest
from psycopg import OperationalError
from application_state.source import service as sources
from application_state.errors import ApplicationStateError
from apps.live_control_server.services import native_source_inspection as inspector
from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
from apps.live_control_server.models.native_graph_inspection import InspectionScope
from apps.live_control_server.integrations.dungeonmind.native_corpus_source import open_native_corpus_member
from application_state.agent_conversation.native_corpus import build_native_body_catalog
from tests.test_native_source_inspection import (
    inspection as inspection, source_lane as source_lane, registered, recap_metadata, SCOPE,  # noqa: F401
)
from tests.test_native_corpus_source_access import GM, lane as lane  # noqa: F401
from tests.test_agent_native_corpus_sources import source_adapter as source_adapter  # noqa: F401


def navigation(case):
    context, _ = inspector._pinned(InspectionScope(**SCOPE), GM)
    source, = context.admitted_source_metadata
    member, body = open_native_corpus_member(context, source.evidence_ref_ids[0])
    catalog = build_native_body_catalog(context.authority, member, body)
    turn = SimpleNamespace(user_text='What happened?', graph_context_receipt=SimpleNamespace(
        source_authority=context.authority), graph_context_execution=SimpleNamespace(events=[]))
    adapter = SimpleNamespace(native_corpus_context=context, fence=SimpleNamespace(turn=turn))
    return NativeBodyNavigation(adapter), catalog


def test_capture_and_navigation_share_only_pinned_core_metadata(inspection, monkeypatch):
    registered(inspection)
    view = inspection.lane.repo.open_native_source_view('world:test')
    load = type(view).get_native_metadata_snapshot
    catalog_reads = []

    def count_catalog_read(view, **pins):
        catalog_reads.append(pins)
        return load(view, **pins)

    monkeypatch.setattr(type(view), 'get_native_metadata_snapshot', count_catalog_read)
    nav, catalog = navigation(inspection)
    reads_after_capture = len(catalog_reads)
    calls = []
    def metadata(**kwargs):
        calls.append(kwargs)
        return [recap_metadata()]
    monkeypatch.setattr(sources, 'get_source_revision_metadata', metadata)
    assert nav.offered() and not calls  # Historical navigation remains search-first.
    before = catalog.model_dump_json()
    label = nav._source_name(catalog)
    assert label == 'Session 8 recap · campaign: c1 · session: session-8'
    assert nav._source_name(catalog) == label and len(calls) == 1
    assert len(catalog_reads) == reads_after_capture
    assert catalog.model_dump_json() == before
    assert catalog.source.campaign_scope == catalog.source.session_scope == 'unestablished'
    # A label cache cannot relabel a different source revision.
    changed = catalog.model_copy(update={'source':catalog.source.model_copy(update={
        'revision_json': catalog.source.revision_json.replace(catalog.source.revision.source_revision_id, 'other')})})
    assert nav._source_name(changed).endswith('(source name unavailable)')

    fresh, _ = inspector._pinned(InspectionScope(**SCOPE), GM)
    assert fresh is not nav.adapter.native_corpus_context
    assert fresh.source_presentation[
        (catalog.source.artifact.source_artifact_id, catalog.source.revision.source_revision_id,
         catalog.source.revision.content_sha256)
    ] == ('Session 8 recap', 8, 'c1')
    assert len(catalog_reads) == reads_after_capture + 1
    nav.adapter.native_corpus_context = fresh
    nav._source_name(catalog)
    assert len(calls) == 3
    assert len(catalog_reads) == reads_after_capture + 1


@pytest.mark.parametrize('question, rewritten, named_bound_owner, keep_later, balance', [
    ('By the end of Session 9, what happened?', False, None, False, True),
    ('What happened in Session 9?', False, None, True, False),
    ('By the end of Session 9, what happened in Campaign 1?', True, None, False, False),
    ('By the end of Session 9, discuss the first two sessions.', True, None, False, False),
    ('By the end of Session 9, what did The Harbor Ledger establish?', True, None, False, False),
    ('By the end of Session 9, what happened?', True, 'receipt', False, False),
    ('By the end of Session 9, what happened?', True, 'settlement', False, False),
])
def test_capture_applies_explicit_session_cutoff_before_nominating_passages(
    lane, monkeypatch, question, rewritten, named_bound_owner, keep_later, balance,
):
    from hashlib import sha256
    from uuid import UUID, uuid4

    from application_state.agent_conversation import native_corpus, types as t
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
    from tests.test_native_corpus_source_access import BODY, admit

    sources_by_name = {}
    app_metadata = []
    for index, (name, session, current) in enumerate((('earlier', 8, True), ('later', 10, True),
                                                      ('stale', 11, False)), 1):
        revision = str(UUID(int=index))
        body = BODY + '\n' + name
        digest = sha256(body.encode()).hexdigest()
        sources_by_name[name] = admit(lane, name, body=body, recap=True, origin={
            'namespace': 'dungeonbuddy.app-recap-source.v1', 'object_id': name, 'revision_id': revision,
        }, spans=_recap_source_spans(body, body.encode(), digest))
        app_metadata.append(recap_metadata(source_artifact_id=name, source_revision_id=revision,
            session_id=f'session-{session}', content_sha256=sha256(body.encode()).hexdigest() if current else '0'*64))
    monkeypatch.setattr(sources, 'get_source_revision_metadata', lambda **_: app_metadata)
    context = owner.prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    monkeypatch.setitem(vars(context), 'source_presentation', {
        **context.source_presentation, ('ledger', 'revision', 'digest'): ('The Harbor Ledger', 'unestablished', None),
    })
    scope_text = 'By the end of Session 9, what happened?' if rewritten else question
    lexical_query = 'what happened at the harbor?' if rewritten else question
    if rewritten:
        monkeypatch.setattr(native_corpus, 'contextual_source_request',
            lambda *_: SimpleNamespace(query=scope_text, lexical_query=lexical_query))
    bound_query = SimpleNamespace(named_recap_bound=object())
    receipt_query = bound_query if named_bound_owner == 'receipt' else None
    events = [SimpleNamespace(native_query=bound_query)] if named_bound_owner == 'settlement' else []
    turn = SimpleNamespace(user_text=question, graph_context_execution=SimpleNamespace(policy=None, events=events),
        graph_context_receipt=t.SurfaceNativeContextReceiptV1.model_construct(native_query=receipt_query))
    navigation = NativeBodyNavigation.__new__(NativeBodyNavigation)
    navigation.adapter = SimpleNamespace(fence=SimpleNamespace(turn=turn))
    opened = []
    observed = []
    def nominate(_context, _access, recap_sources, text, *, source_scope_text,
                 recap_session_cutoff, balance_recap_window, reserve_transfer=None, section_tails=None):
        assert text == lexical_query and source_scope_text == scope_text
        assert recap_session_cutoff == (None if keep_later else 9)
        assert balance_recap_window is balance
        opened.extend(recap_sources)
        return (), True

    def commit(method, **fields):
        assert method == 'observe_native_body_search' and fields['authorization_event_id'] == grant.event_id
        observed.append(fields['capture'])

    monkeypatch.setattr(owner, '_search_published_recaps', nominate)
    monkeypatch.setattr(owner, 'open_admitted_native_text_batch',
        lambda *_: pytest.fail('Recap cutoff used full source reads'))
    monkeypatch.setattr(navigation, '_commit', commit)
    grant = SimpleNamespace(event_id=uuid4(), query_sha256=sha256(lexical_query.encode()).hexdigest())
    navigation._capture_search(grant, 'managed', context)
    expected = {'earlier', 'stale'} | ({'later'} if keep_later else set())
    expected_pairs = {(sources_by_name[name].source_artifact_id, sources_by_name[name].source_revision_id)
                      for name in expected}
    assert len(opened) == len(expected_pairs) and set(opened) == expected_pairs
    settled, = observed
    assert not settled.members and settled.published_recaps_incomplete


def test_cutoff_search_refuses_revoked_guest_before_loading_source_presentation(monkeypatch):
    from hashlib import sha256

    from application_state.agent_conversation.types import SurfaceNativeContextReceiptV1
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as owner

    class ColdContext:
        principal = GM

        @property
        def source_presentation(self):
            pytest.fail('Revoked guest must not load source metadata')

    def refuse_guest(principal, world):
        assert principal is GM and world == 'managed'
        raise PermissionError('guest access revoked')

    question = 'By the end of Session 9, what happened?'
    turn = SimpleNamespace(user_text=question, graph_context_execution=SimpleNamespace(policy=None, events=[]),
        graph_context_receipt=SurfaceNativeContextReceiptV1.model_construct(native_query=None))
    nav = NativeBodyNavigation.__new__(NativeBodyNavigation)
    nav.adapter = SimpleNamespace(fence=SimpleNamespace(turn=turn))
    monkeypatch.setattr(owner, '_guest_access', refuse_guest)
    with pytest.raises(PermissionError, match='guest access revoked'):
        nav._capture_search(SimpleNamespace(query_sha256=sha256(question.encode()).hexdigest()),
            'managed', ColdContext())


@pytest.mark.parametrize('changes', [
    {'world_id':'foreign'}, {'source_artifact_id':'foreign'},
    {'source_revision_id':'22222222-2222-4222-8222-222222222222'},
    {'content_sha256':'0'*64},
])
def test_foreign_metadata_neither_names_nor_changes_native_source(inspection, monkeypatch, changes):
    registered(inspection)
    monkeypatch.setattr(sources, 'get_source_revision_metadata', lambda **_: [recap_metadata(**changes)])
    nav, catalog = navigation(inspection)
    before = catalog.model_dump_json()
    assert nav._source_name(catalog).endswith('(source name unavailable)')
    assert catalog.model_dump_json() == before


@pytest.mark.parametrize('error_type', [ApplicationStateError, OperationalError])
def test_display_database_failure_preserves_native_body_and_unavailable_label(inspection, monkeypatch, error_type):
    registered(inspection)
    def unavailable(**_):
        raise error_type('metadata unavailable')
    monkeypatch.setattr(sources, 'get_source_revision_metadata', unavailable)
    nav, catalog = navigation(inspection)
    assert nav._source_name(catalog).endswith('(source name unavailable)')
    assert catalog.body_bytes > 0


def test_newer_page_name_is_marked_as_navigation_not_selected_revision(inspection, monkeypatch):
    from application_state.content import pages
    from tests.test_native_source_inspection import APP_REVISION
    registered(inspection, page=True)
    page = SimpleNamespace(work_object_id=APP_REVISION, world_id='managed', title='Current page name',
                           object_revision=3, campaign_id=None)
    monkeypatch.setattr(pages, 'page_inventory', lambda **_: [SimpleNamespace(page=page)])
    nav, catalog = navigation(inspection)
    assert nav._source_name(catalog) == 'Current page name · current page label; selected source is an older revision'
    assert catalog.source.revision.source_revision_id


@pytest.fixture
def labelled_adapter(request, monkeypatch):
    from application_state.content import pages
    from tests import test_native_corpus_source_access as fixture_owner
    from tests.test_native_source_inspection import APP_REVISION
    original = fixture_owner.publish_native_text_source_evidence
    def publish(**kwargs):
        request = kwargs['request']
        raw = request.model_dump(mode='json')
        raw['origin'] = dict(namespace='dungeonbuddy.workspace-document-registry',
                             object_id=APP_REVISION, revision_id='registry-revision:1')
        return original(**(kwargs | {'request':type(request).model_validate(raw)}))
    monkeypatch.setattr(fixture_owner, 'publish_native_text_source_evidence', publish)
    page = SimpleNamespace(work_object_id=APP_REVISION, world_id='world:one', title='World notes',
                           object_revision=1, campaign_id=None)
    monkeypatch.setattr(pages, 'page_inventory', lambda **_: [SimpleNamespace(page=page)])
    return request.getfixturevalue('source_adapter')


def test_actual_retrieval_wire_uses_joined_names_without_changing_read_identity(labelled_adapter):
    import asyncio
    from tests.test_agent_native_corpus_sources import DecisionWire, SourceChoices
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from apps.live_control_server.services.agent_turn_service import _submitted_turn_intent
    from application_state.agent_conversation.native_corpus import selected_body_reads
    a = labelled_adapter
    a.request = a.request.model_copy(update={'message':'What did Éphanna hear?'})
    a.submitted_intent = _submitted_turn_intent(a.request, world_id=a.world_id)
    semantic = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    asyncio.run(semantic.run(transport=DecisionWire(a), api_key='synthetic-not-secret'))
    wire = SourceChoices()
    asyncio.run(PlanJevDriver(a).run(transport=wire, api_key='synthetic-not-secret'))
    documents = [c for call in wire.calls for c in call['state']['candidates']
                 if c['kind']=='Explicit full-document read']
    assert len(documents)==1
    assert documents[0]['label'].startswith('Read full document: World notes')
    reads = selected_body_reads(a.fence.turn.graph_context_execution)
    assert len(reads)==1 and reads[0].excerpt.selector_policy=='native_full_document_v1'
    from application_state.agent_conversation.native_corpus import NativeBodyReadAuthorizedV1
    grants = [e for e in a.fence.turn.graph_context_execution.events if isinstance(e, NativeBodyReadAuthorizedV1)]
    assert len(grants)==1 and grants[0].catalog_sha256==reads[0].excerpt.catalog_sha256


def test_raw_page_database_error_does_not_block_native_navigation_or_human_read(inspection, monkeypatch):
    from application_state.content import pages
    from tests.test_native_source_inspection import PATH, selection
    from tests.test_native_corpus_source_access import BODY
    registered(inspection, page=True)
    def unavailable(**_):
        raise OperationalError('synthetic display query unavailable')
    monkeypatch.setattr(pages, 'page_inventory', unavailable)
    nav, catalog = navigation(inspection)
    assert nav._source_name(catalog).endswith('(source name unavailable)')
    opened = inspection.client.post(PATH+'/read', json=selection(inspection))
    assert opened.status_code==200 and opened.json()['source']['body_text']==BODY


def test_activity_section_label_uses_existing_display_join_and_exact_catalog_extent(inspection,monkeypatch):
    registered(inspection)
    monkeypatch.setattr(sources,'get_source_revision_metadata',lambda **_: [recap_metadata()])
    nav,catalog=navigation(inspection)
    section=catalog.sections[-1]
    before=catalog.model_dump_json()
    assert nav._read_label(catalog,section.section_id)==(
        f'Session 8 recap · campaign: c1 · session: session-8 · {section.label} · lines {section.line_start}–{section.line_end}')
    assert nav._read_label(catalog)=='Session 8 recap · campaign: c1 · session: session-8'
    assert catalog.model_dump_json()==before
