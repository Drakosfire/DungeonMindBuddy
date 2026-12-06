"""Existing Plan claim/SDK path with actual Core source ownership and no Graph."""
import asyncio
from dataclasses import replace
from hashlib import sha256
import json
from types import SimpleNamespace
from uuid import uuid4

import httpx2
import pytest
from application_state.agent_conversation import AgentConversationService, types as t
from apps.live_control_server.services import agent_turn_service as owner
from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch, request_budget
from apps.live_control_server.services.plan_source_turn import prepare
from tests.test_agent_turn_service import _pinned_plan_request, _pinned_plan_work
from tests.test_native_corpus_source_access import lane, admit, GM, BODY  # noqa: F401


@pytest.fixture
def source_adapter(application_state_dsn, monkeypatch, lane, request):
    monkeypatch.setattr('apps.live_control_server.services.agent_graph_policy.resolve_agent_graph_openai_inference',
        lambda **_: ('openai-api', 'gpt-6-luna', 'https://api.openai.com/v1'))
    supplied = getattr(request, 'param', None)
    unique = isinstance(supplied, dict) and supplied.get('unique_world') is True
    world_id = f'world:plan-reader-{uuid4()}' if unique else 'world:one'
    sources = supplied['sources'] if unique else supplied or [('first', BODY)]
    lane.bound.managed_world_id = world_id
    for name, body in sources:
        admit(lane, name, body=body)
    published_recap = bool(unique and supplied.get('published_recap'))
    if published_recap:
        from dungeonmind.application.vnext import publish_native_text_source_evidence
        from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
        from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
        from graph_memory.vnext.domain_runtime import GM_LABEL
        from tests.test_native_corpus_source_access import NOW
        from tests.test_native_direct_source_selection import install_recap_passage_reader

        digest = sha256(HTTP_PUBLISHED_BODY.encode()).hexdigest()
        publish_native_text_source_evidence(repository=lane.repo, domain_contract=lane.domain,
            semantic_profile=lane.profile, request=NativeTextSourceAdmissionV1(
                space_id=lane.bound.native_world_id, admission_id='published-plan-recap',
                expected_parent_revision_id=lane.repo.get_head(lane.bound.native_world_id).head_revision_id,
                created_at=NOW, body_text=HTTP_PUBLISHED_BODY, expected_body_sha256=digest,
                source_classification='dungeonbuddy.source:session_recap', authority='primary',
                visibility={'kind': 'labels_any', 'labels': [GM_LABEL]},
                origin={'namespace': 'dungeonbuddy.app-recap-source.v1', 'object_id': 'plan-recap', 'revision_id': 'one'},
                spans=_recap_source_spans(HTTP_PUBLISHED_BODY, HTTP_PUBLISHED_BODY.encode(), digest),
            ))
        install_recap_passage_reader(monkeypatch,
            type(lane.repo.open_native_source_view(lane.bound.native_world_id)), [])
    context, authority = prepare(world_id, GM, repository=lane.repo,
        resolve_identity=lambda _: lane.bound)
    request = _pinned_plan_request()
    if unique:
        request = request.model_copy(update={'owner_scope': request.owner_scope.model_copy(update={'world_id': world_id})})
    request = type(request).model_validate(request.model_dump(mode='json', by_alias=True) | {
        'turn_id': str(uuid4()), 'plan_context_policy': {'policy': 'auto_plan_world'},
        'graph_request': {'mode': 'none'}})
    work = _pinned_plan_work('# Synthetic park Plan\nA proposed visit, not a played fact.\n')
    work = replace(work, world_id=world_id, owner_id=world_id, content_basis=work.content_basis.model_copy(update={
        'world_id': world_id, 'content_sha256': sha256(work.plan_markdown.encode()).hexdigest(), 'work_revision_id': str(uuid4())}))
    request = request.model_copy(update={'primary_work': request.primary_work.model_copy(update={
        'expected_content_sha256': work.content_basis.content_sha256})})
    adapter = owner._PolicyExecutionAdapter(service=AgentConversationService(), request=request,
        world_id=world_id, work=work, bootstrap=None, playable_target=None,
        submitted_intent=owner._submitted_turn_intent(request, world_id=world_id), existing_turn=None,
        budget=request_budget(), context_read_enabled=True,
        native_corpus_context=context, native_source_authority=authority)
    adapter._test_creative = bool(unique and supplied.get('no_source'))
    adapter._test_clarify = bool(unique and supplied.get('clarify'))
    adapter._test_multi = bool(unique and supplied.get('multi_source'))
    adapter._test_long = bool(unique and supplied.get('long_context'))
    adapter._test_missing = bool(unique and supplied.get('missing_source'))
    adapter._test_graph_required = bool(unique and supplied.get('graph_required'))
    adapter._test_ranked_preview = bool(unique and supplied.get('ranked_preview'))
    adapter._test_graph_recovery = bool(unique and supplied.get('graph_recovery'))
    adapter._test_published_recap = published_recap
    yield adapter
    if adapter.fence is not None:
        adapter.fence.renewer.stop_and_join()


class DecisionWire(httpx2.AsyncBaseTransport):
    def __init__(self, adapter, *, select_rule=False):
        self.adapter = adapter
        self.select_rule = select_rule
        self.sent = []

    async def handle_async_request(self, request):
        self.sent.append(request.content)
        turn = self.adapter.service.list_turns('world:one', self.adapter.turn.conversation_id)[0]
        assert turn.graph_context_execution.events[-1].outcome == 'sdk_entered'
        body = json.loads(request.content)
        # No source bytes or machine authority enters the semantic/navigation model.
        assert BODY not in request.content.decode()
        assert self.adapter.native_source_authority.revision_id not in request.content.decode()
        answers = {}
        for name, entry in body['questions'].items():
            selected = ('discuss' if name == 'requested_work' else
                'finish_retrieval' if name == 'operation' else 'exclude')
            if self.select_rule and name.startswith('candidate_'):
                candidate = body['state']['candidates'][int(name.split('_')[-1])]
                if candidate['kind'] == 'public_rules_lookup':
                    selected = 'include'
            assert selected in entry['criteria']
            answers[name] = {'type': 'choice', 'choice': selected, 'confidence': 1.0,
                'probabilities': {key: float(key == selected) for key in entry['criteria']}}
        return httpx2.Response(200, request=request, json={'model': 'jev-1.14.0', 'answers': answers,
            'usage': {'input_tokens': 37, 'output_tokens': 9}})


def test_existing_plan_sdk_claim_owns_trusted_source_context_without_classic_graph(source_adapter):
    from apps.live_control_server.services.native_source_navigation import navigator
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    a = source_adapter
    dispatch = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    wire = DecisionWire(a)
    selected, _ = asyncio.run(dispatch.run(transport=wire, api_key='synthetic-not-secret'))
    assert selected == 'discuss' and len(wire.sent) == 1
    turn = a.fence.turn
    assert isinstance(turn.graph_context_receipt, t.PlanSourceContextReceiptV1)
    assert isinstance(turn.graph_context_execution, t.PlanSourceExecutionV1)
    assert turn.graph_context_receipt.source_authority == a.native_corpus_context.authority
    assert turn.graph_context_receipt.graph_capability is None and a.bootstrap is None
    assert turn.graph_context_receipt.assembled_input.assembled_input_sha256 == dispatch.prepared.body_sha256
    assert isinstance(navigator(a), NativeBodyNavigation)
    assert navigator(a).offered()
    # The next decision is the versioned native parent, never a native-R Graph alias.
    next_call = PlanJevDispatch(a, navigator(a).offered(), allowed_operations=('select_candidates', 'finish_retrieval'))
    assert next_call.parent.source_revision == turn.graph_context_receipt.source_authority.revision_id
    assert next_call.parent.graph_revision is None
    next_wire = DecisionWire(a)
    selection, _ = asyncio.run(next_call.run(transport=next_wire, api_key='synthetic-not-secret'))
    assert selection.operation == 'finish_retrieval' and len(next_wire.sent) == 1
    reopened = AgentConversationService().list_turns('world:one', turn.conversation_id)[0]
    assert reopened == a.fence.turn
    assert len(reopened.graph_context_execution.events) == 8


def test_source_adapter_refuses_missing_or_foreign_trusted_context(source_adapter):
    a = source_adapter
    values = dict(service=a.service, request=a.request, world_id=a.world_id, work=a.work,
        bootstrap=None, playable_target=None, submitted_intent=a.submitted_intent,
        existing_turn=None, budget=a.budget, native_source_authority=a.native_source_authority)
    with pytest.raises(ValueError, match='trusted source context'):
        owner._PolicyExecutionAdapter(**values)
    foreign = SimpleNamespace(authority=a.native_source_authority.model_copy(update={'managed_world_id': 'foreign'}))
    with pytest.raises(ValueError, match='trusted source context'):
        owner._PolicyExecutionAdapter(**values, native_corpus_context=foreign)


def test_source_only_driver_and_rules_frame_preserve_independent_capabilities(source_adapter, monkeypatch):
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from apps.live_control_server.services.plan_jev_rules_runtime import PlanRulesRuntime
    from application_state.agent_conversation.rules_authority_policy import rules_capability
    from apps.live_control_server.services.plan_jev_acquisition import read_subject_labels
    a = source_adapter
    semantic = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    asyncio.run(semantic.run(transport=DecisionWire(a), api_key='synthetic-not-secret'))
    # The old classic registry must not be consulted by the new source navigator.
    monkeypatch.setattr('apps.live_control_server.services.native_source_navigation.NativeSourceNavigator',
        lambda *_args, **_kwargs: pytest.fail('obsolete source navigation used'))
    rules = PlanRulesRuntime(a, rules_capability(graph=True))
    driver = PlanJevDriver(a, rules=rules)
    assert driver.discovered and read_subject_labels(a) == {}
    assert any(candidate.kind == 'public_rules_lookup' for candidate in driver.offered())
    assert driver.native_sources.offered()
    proof = asyncio.run(driver.run(transport=DecisionWire(a), api_key='synthetic-not-secret'))
    assert proof['graph_packets'] == {} and proof['plan_markdown'] == a.work.plan_markdown
    frame = rules.frame()
    assert not frame.lookups and rules.native.record is not None
    assert rules.native.record.execution.scope.world_id == a.world_id
    assert a.fence.turn.graph_context_receipt.graph_capability is None


def test_unavailable_native_source_keeps_ordinary_rules_offer_without_fake_revision(source_adapter):
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from apps.live_control_server.services.plan_jev_rules_runtime import PlanRulesRuntime
    from application_state.agent_conversation.rules_authority_policy import rules_capability
    a = source_adapter
    a.native_corpus_context = None
    a.native_source_authority = t.NativeCorpusUnavailableV1(managed_world_id=a.world_id,
        failure_code='native_source_head_unavailable')
    semantic = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    # Only this synthetic transport's inspection uses a revision property.
    class NoRevisionWire(DecisionWire):
        async def handle_async_request(self, request):
            self.sent.append(request.content)
            body = json.loads(request.content)
            answers = {name: {'type': 'choice', 'choice': 'discuss', 'confidence': 1.0,
                'probabilities': {key: float(key == 'discuss') for key in entry['criteria']}}
                for name, entry in body['questions'].items()}
            return httpx2.Response(200, request=request, json={'model': 'jev-1.14.0', 'answers': answers,
                'usage': {'input_tokens': 37, 'output_tokens': 9}})
    asyncio.run(semantic.run(transport=NoRevisionWire(a), api_key='synthetic-not-secret'))
    rules = PlanRulesRuntime(a, rules_capability(graph=True))
    driver = PlanJevDriver(a, rules=rules)
    assert driver.native_sources.offered() == ()
    assert [c.kind for c in driver.offered()] == ['public_rules_lookup']
    dispatch = PlanJevDispatch(a, driver.offered(), allowed_operations=('select_candidates', 'finish_retrieval'))
    assert dispatch.parent.source_authority_status == 'unavailable'
    assert dispatch.parent.source_revision is None and dispatch.parent.graph_revision is None
    assert not rules.frame().lookups


def test_mixed_source_owner_refuses_before_rules_ledger_creation(source_adapter, monkeypatch):
    from apps.live_control_server.services.plan_jev_rules_runtime import PlanRulesRuntime
    from application_state.agent_conversation.rules_authority_policy import rules_capability
    a = source_adapter
    semantic = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    asyncio.run(semantic.run(transport=DecisionWire(a), api_key='synthetic-not-secret'))
    rules = PlanRulesRuntime(a, rules_capability(graph=True))
    native = rules._initialize()
    original = a.fence.renewer._turn
    with a.fence.renewer._lock:
        a.fence.renewer._turn = original.model_copy(update={'graph_context_execution': None})
        monkeypatch.setattr(a.service, 'begin_rules_execution',
            lambda *_args, **_kwargs: pytest.fail('Rules ledger created for mixed source owner'))
        try:
            with pytest.raises(ValueError, match='exact receipt and execution'):
                native._bind()
            assert native.record is None
        finally:
            a.fence.renewer._turn = original


def test_source_only_actual_rules_selection_reads_once_under_its_own_authority(source_adapter, monkeypatch):
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from apps.live_control_server.services.plan_jev_rules_runtime import PlanRulesRuntime
    from apps.live_control_server.services import rules_lookup_broker as broker
    from application_state.agent_conversation.rules_authority_policy import rules_capability
    from tests.test_rules_lookup_broker import args
    a = source_adapter
    a.request = a.request.model_copy(update={'message': args().question})
    a.submitted_intent = owner._submitted_turn_intent(a.request, world_id=a.world_id)
    semantic = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    asyncio.run(semantic.run(transport=DecisionWire(a), api_key='synthetic-not-secret'))
    rules = PlanRulesRuntime(a, rules_capability(graph=True))
    calls = []
    original = broker.prepare_plan_lookup
    def read(execution, call_id, question, **kwargs):
        calls.append(question)
        return original(execution, call_id, question, **kwargs)
    monkeypatch.setattr(broker, 'prepare_plan_lookup', read)
    driver = PlanJevDriver(a, rules=rules)
    wire = DecisionWire(a, select_rule=True)
    proof = asyncio.run(driver.run(transport=wire, api_key='synthetic-not-secret'))
    frame = rules.frame()
    assert calls == [a.request.message] and len(wire.sent) == 2
    assert len(frame.lookups) == 1 and frame.lookups[0].status == 'evidence'
    assert proof['graph_packets'] == {} and a.fence.turn.graph_context_receipt.graph_capability is None
    rules.frame()
    assert calls == [a.request.message]


class SourceChoices(httpx2.AsyncBaseTransport):
    def __init__(self, *, sections=False, direct=False, writer_passages=False, controller_source=False, no_source=False, graph_required=False,
                 passage_label='Witness', requested_work='discuss'):
        self.graph_required = graph_required
        self.controller_source = controller_source
        self.no_source = no_source
        self.requested_work = requested_work
        self.calls = []
        self.direct = direct
        self.writer_passages = writer_passages
        self.passage_label = passage_label
        self.selected_kinds = []
        self.read_kind = 'Exact source section' if sections else 'Explicit full-document read'

    async def handle_async_request(self, request):
        body = json.loads(request.content)
        self.calls.append(body)
        assert b'source_discovery_mode' not in request.content
        assert b'controller_selection_v1' not in request.content
        graph_decisions = sum('graph_need' in call['questions'] for call in self.calls)
        assert len(self.calls) <= (5 if self.writer_passages else 4) + graph_decisions, body['state']
        answers = {}
        selected_kinds = []
        for name, entry in body['questions'].items():
            choice = (('require_graph' if self.graph_required else 'no_graph') if name == 'graph_need' else
                      self.requested_work if name == 'requested_work' else
                      ('conversation_only' if self.no_source and not self.graph_required else 'source_needed') if name == 'source_use' else
                      'finish_retrieval' if name == 'operation' else
                      'review_after_reads' if name == 'post_read_plan' else 'exclude')
            if name.startswith('candidate_'):
                candidate = body['state']['candidates'][int(name.split('_')[-1])]
                direct_kind = 'Explicit admitted full-source read; metadata choice, not evidence'
                kinds = ({direct_kind} if self.direct else
                    {'Source lexical navigation; not evidence or semantic completeness', self.read_kind})
                if (not self.direct and self.read_kind == 'Explicit full-document read'
                        and any(c['kind'].startswith('Navigation scan:') for c in body['state'].get('examined_subjects', []))):
                    kinds.add(direct_kind)
                if self.writer_passages:
                    passage_kind = ('Select passage from inspected source' if self.direct
                                    else 'Exact source section')
                    selected = (self.direct and (candidate['kind'] == direct_kind
                        or candidate['kind'].startswith('Expand to all other admitted native sources'))
                        or candidate['kind'] == passage_kind and f' · {self.passage_label} · ' in candidate['label'])
                else:
                    selected = candidate['kind'] in kinds
                if selected:
                    choice = 'include'
                    selected_kinds.append(candidate['kind'])
            assert choice in entry['criteria'], (name, choice, entry['criteria'])
            answers[name] = {'type': 'choice', 'choice': choice, 'confidence': 1.0,
                'probabilities': {key: float(key == choice) for key in entry['criteria']}}
        self.selected_kinds.append(tuple(selected_kinds))
        return httpx2.Response(200, request=request, json={'model': 'jev-1.14.0', 'answers': answers,
            'usage': {'input_tokens': 37, 'output_tokens': 9}})


def test_actual_sdk_writer_receives_only_explicitly_selected_native_body(source_adapter):
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from apps.live_control_server.services.plan_jev_rules_runtime import PlanRulesRuntime
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter
    from application_state.agent_conversation.rules_authority_policy import rules_capability
    from application_state.agent_conversation.native_corpus import NativeBodyProviderIncludedV1, selected_body_reads
    from tests.test_plan_jev_writer import WriterWire
    from generationengine import GenerationEngineError
    a = source_adapter
    a.request = a.request.model_copy(update={'message': 'Whom did Éphanna hear?'})
    a.submitted_intent = owner._submitted_turn_intent(a.request, world_id=a.world_id)
    semantic = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    asyncio.run(semantic.run(transport=DecisionWire(a), api_key='synthetic-not-secret'))
    rules = PlanRulesRuntime(a, rules_capability(graph=True))
    driver = PlanJevDriver(a)
    proof = asyncio.run(driver.run(transport=SourceChoices(), api_key='synthetic-not-secret'))
    reads = selected_body_reads(a.fence.turn.graph_context_execution)
    assert len(reads) == 1 and reads[0].excerpt.selector_policy == 'native_full_document_v1'
    writer = PlanJevWriter(a, proof, rules)
    wire = WriterWire(a, '{}', status='incomplete')
    # Deliberately stop before answer normalization: this is actual input proof,
    # not a completed-answer or Q01/Q13 acceptance claim.
    with pytest.raises((ValueError, GenerationEngineError)):
        asyncio.run(writer.run(transport=wire, api_key='synthetic-not-secret'))
    assert len(wire.calls) == 1
    raw = wire.calls[0].content.decode()
    body = json.loads(raw)
    frame = json.loads(body['input'][0]['content'])
    evidence = frame['native_body_evidence']
    assert frame['schema'] == 'dmb_plan_jev_writer_frame_v6'
    assert evidence['excerpts'][0]['text'] == BODY
    assert evidence['excerpts'][0]['extent_kind'] == 'full_document'
    assert raw.count(BODY.splitlines()[2]) == 1
    assert a.native_source_authority.revision_id not in raw
    turn = AgentConversationService().list_turns(a.world_id, a.turn.conversation_id)[0]
    included = [e for e in turn.graph_context_execution.events if isinstance(e, NativeBodyProviderIncludedV1)]
    assert len(included) == 1 and included[0].read_event_ids == (reads[0].event_id,)
    assert included[0].envelope_sha256 == writer.prepared.body_sha256
    assert turn.status == 'running' and turn.completion is None


def test_actual_sdk_includes_acknowledged_sections_covering_whole_document(source_adapter, lane):
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from apps.live_control_server.services.plan_jev_rules_runtime import PlanRulesRuntime
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter
    from application_state.agent_conversation.rules_authority_policy import rules_capability
    from application_state.agent_conversation.native_corpus import NativeBodyProviderIncludedV1, selected_body_reads
    from tests.test_plan_jev_writer import WriterWire
    from generationengine import GenerationEngineError
    a = source_adapter
    admit(lane, name='multi-section', body='# Meeting\n\nÉphanna heard the guard.\n\n## After\n\nÉphanna reunited with the party.\n')
    a.native_corpus_context, a.native_source_authority = prepare(a.world_id, GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    a.request = a.request.model_copy(update={'message': 'Whom did Éphanna hear?'})
    a.submitted_intent = owner._submitted_turn_intent(a.request, world_id=a.world_id)
    semantic = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    asyncio.run(semantic.run(transport=DecisionWire(a), api_key='synthetic-not-secret'))
    rules = PlanRulesRuntime(a, rules_capability(graph=True))
    proof = asyncio.run(PlanJevDriver(a).run(transport=SourceChoices(sections=True), api_key='synthetic-not-secret'))
    reads = selected_body_reads(a.fence.turn.graph_context_execution)
    assert len(reads) == 2 and all(read.excerpt.selector_policy == 'markdown_sections_v1' for read in reads)
    writer = PlanJevWriter(a, proof, rules)
    wire = WriterWire(a, '{}', status='incomplete')
    # Stop after the real SDK request, before answer normalization. The source
    # grants compose; an incomplete model reply still must not become an answer.
    with pytest.raises((ValueError, GenerationEngineError)):
        asyncio.run(writer.run(transport=wire, api_key='synthetic-not-secret'))
    assert len(wire.calls) == 1
    frame = json.loads(json.loads(wire.calls[0].content)['input'][0]['content'])
    excerpts = frame['native_body_evidence']['excerpts']
    assert len(excerpts) == len(reads)
    assert {row['text'] for row in excerpts} == {read.excerpt.text for read in reads}
    assert all(row['extent_kind'] == 'section' for row in excerpts)
    turn = AgentConversationService().list_turns(a.world_id, a.turn.conversation_id)[0]
    included = [event for event in turn.graph_context_execution.events
        if isinstance(event, NativeBodyProviderIncludedV1)]
    assert len(included) == 1
    assert set(included[0].read_event_ids) == {read.event_id for read in reads}
    assert any(isinstance(event, t.PlanJevWriterAuthorizedV1) for event in turn.graph_context_execution.events)
    assert turn.completion is None


def stage_source_writer(a):
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from apps.live_control_server.services.plan_jev_rules_runtime import PlanRulesRuntime
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter
    from application_state.agent_conversation.rules_authority_policy import rules_capability
    a.request = a.request.model_copy(update={'message': 'Whom did Éphanna hear?'})
    a.submitted_intent = owner._submitted_turn_intent(a.request, world_id=a.world_id)
    semantic = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    asyncio.run(semantic.run(transport=DecisionWire(a), api_key='synthetic-not-secret'))
    rules = PlanRulesRuntime(a, rules_capability(graph=True))
    proof = asyncio.run(PlanJevDriver(a).run(transport=SourceChoices(), api_key='synthetic-not-secret'))
    return PlanJevWriter(a, proof, rules)


def test_actual_native_body_answer_completes_and_reloads_with_exact_citation(source_adapter):
    from tests.test_plan_jev_writer import WriterWire
    a = source_adapter
    writer = stage_source_writer(a)
    handle = writer.projection.frame['native_body_evidence']['excerpts'][0]['excerpt_handle']
    output = {'schema': 'dmb_surface_evidence_answer_v6', 'limitations': [], 'requested_detail_gaps': [],
        'answer_segments': [{'kind': 'native_body_claim', 'text': 'The source says Éphanna heard the guard.',
            'excerpt_handles': [handle]}]}
    wire = WriterWire(a, json.dumps(output, ensure_ascii=False))
    completed = asyncio.run(writer.run(transport=wire, api_key='synthetic-not-secret'))
    assert completed.status == 'completed' and len(wire.calls) == 1
    assert isinstance(completed.completion, t.SurfaceEvidenceCompletionV5)
    assert completed.completion.answer_context_status == 'source_grounded'
    citation = completed.completion.native_body_citations[0]
    assert citation.selector_policy == 'native_full_document_v1'
    assert not hasattr(citation, 'app_source_revision_id')
    fresh = AgentConversationService().inspect_turn(world_id=a.world_id, turn_id=completed.turn_id)
    assert fresh == completed and fresh.completion.native_body_citations == [citation]


def finish_body_answer(a):
    from tests.test_plan_jev_writer import WriterWire
    writer = stage_source_writer(a)
    handle = writer.projection.frame['native_body_evidence']['excerpts'][0]['excerpt_handle']
    output = {'schema': 'dmb_surface_evidence_answer_v6', 'limitations': [], 'requested_detail_gaps': [],
        'answer_segments': [{'kind': 'native_body_claim', 'text': 'The source says Éphanna heard the guard.',
            'excerpt_handles': [handle]}]}
    completed = asyncio.run(writer.run(transport=WriterWire(a, json.dumps(output)), api_key='synthetic-not-secret'))
    return writer, output, completed


@pytest.mark.parametrize('display_state',['available','unavailable','error'])
def test_native_body_history_replay_and_current_access_open_original_revision(source_adapter, lane, monkeypatch, display_state):
    from apps.live_control_server.services.agent_native_source_sections import open_native_body_excerpt
    from apps.live_control_server.services.agent_source_passages import SourcePassageOpenError
    from application_state.agent_conversation.repository import _plan_ask_history_attribution
    a = source_adapter
    _, _, completed = finish_body_answer(a)
    from application_state.agent_conversation.native_corpus import resolve_retained_body_citation

    citation = completed.completion.native_body_citations[0]
    _, section, retained = resolve_retained_body_citation(completed.graph_context_execution, citation)
    assert section.section_id == citation.section_id and retained == BODY
    with pytest.raises(ValueError, match="retained extent"):
        resolve_retained_body_citation(
            completed.graph_context_execution, citation.model_copy(update={"excerpt_sha256": "0" * 64}),
        )
    for field, substitution in (
        ("catalog_sha256", "0" * 64),
        ("content_sha256", "0" * 64),
        ("source_artifact_id", "foreign-artifact"),
        ("native_source_revision_id", "foreign-revision"),
    ):
        with pytest.raises(ValueError, match="retained source identity"):
            resolve_retained_body_citation(
                completed.graph_context_execution, citation.model_copy(update={field: substitution}),
            )

    from application_state.agent_conversation.native_corpus import (
        PriorBodyCitationReferenceV1, resolve_prior_body_citation,
    )
    current = completed.model_copy(update={"sequence": completed.sequence + 1})
    reference = PriorBodyCitationReferenceV1(turn_id=completed.turn_id,
        completion_sha256=t.canonical_sha256(completed.completion), citation_index=0)
    history_ids = {completed.turn_id}
    assert resolve_prior_body_citation(current, completed, reference, history_turn_ids=history_ids) == (
        completed.completion.answer_segments[citation.segment_index].text, BODY,
    )
    for foreign in (completed, current.model_copy(update={"world_id": "world:foreign"}),
                    current.model_copy(update={"conversation_id": uuid4()})):
        with pytest.raises(ValueError, match="outside the completed conversation history"):
            resolve_prior_body_citation(foreign, completed, reference, history_turn_ids=history_ids)
    with pytest.raises(ValueError, match="outside the completed conversation history"):
        resolve_prior_body_citation(current, completed, reference, history_turn_ids=set())
    with pytest.raises(ValueError, match="retained completion"):
        resolve_prior_body_citation(current, completed,
            reference.model_copy(update={"completion_sha256": "0" * 64}), history_turn_ids=history_ids)

    history = _plan_ask_history_attribution(completed)
    assert isinstance(history, t.PlanEvidenceHistoryAttributionV5)
    assert type(history).model_validate_json(history.model_dump_json()) == history
    replay = owner._completed_turn_replay(a.request, owner={'kind': 'world', 'id': a.world_id}, turn=completed)
    assert replay.answer.text == completed.assistant_text
    assert replay.plan_context.schema_ == 'dmb_agent_plan_source_context_response_v1'
    assert replay.plan_context.completion == completed.completion and replay.plan_context.delivery_replay
    original_revision = completed.graph_context_receipt.source_authority.revision_id
    admit(lane, name='later-head', body='# Later\n\nAnother scene.\n')
    assert lane.repo.get_head('world:test').head_revision_id != original_revision
    display_calls = []
    def display(items, world):
        display_calls.append((items, world))
        if display_state == 'error':raise RuntimeError('Display lookup unavailable')
        return [dict(status=display_state,label='Session 15 recap',campaign_id='longmont-c1',
            session_id='session-15',origin_matches_current_metadata=True)]
    monkeypatch.setattr('apps.live_control_server.services.native_source_display.source_display_metadata',display)
    opened = open_native_body_excerpt(world_id=a.world_id, turn_id=completed.turn_id, citation_index=0,
        principal=GM, repository=lane.repo, resolve_identity=lambda _: lane.bound)
    assert opened.content == BODY and opened.citation == completed.completion.native_body_citations[0]
    assert opened.schema_ == 'dmb_agent_native_body_excerpt_read_v2'
    assert opened.display_label == ('Session 15 recap · campaign: longmont-c1 · session: session-15' if display_state == 'available' else None)
    assert len(display_calls) == 1
    # Current ownership change cannot be bypassed by retained body/trace bytes.
    lane.bound = SimpleNamespace(**(vars(lane.bound) | {'binding_version': 2}))
    with pytest.raises(SourcePassageOpenError, match='native_body_access_unavailable'):
        open_native_body_excerpt(world_id=a.world_id, turn_id=completed.turn_id, citation_index=0,
            principal=GM, repository=lane.repo, resolve_identity=lambda _: lane.bound)
    assert len(display_calls) == 1  # Denied access never reaches presentation lookup.
    refused_service = SimpleNamespace(inspect_turn=lambda **_: pytest.fail('player reached APP/source IO'))
    with pytest.raises(SourcePassageOpenError, match='native_body_access_denied'):
        open_native_body_excerpt(world_id=a.world_id, turn_id=completed.turn_id, citation_index=0,
            principal=SimpleNamespace(role='player'), service=refused_service)


def test_native_body_completion_refuses_producer_scope_and_citation_substitutions(source_adapter):
    from application_state.agent_conversation.native_answer_output import normalize_native_answer, NativeAnswerError
    a = source_adapter
    writer, output, completed = finish_body_answer(a)
    support = a.build_claim_evidence[writer.authorization.provider_attempt_id]
    for changed in (replace(support, context_receipt_sha256='f' * 64),
                    replace(support, provider_attempt_id=uuid4()), replace(support, envelope_sha256='f' * 64)):
        with pytest.raises(NativeAnswerError):
            normalize_native_answer(output, completed, writer.authorization.provider_attempt_id, support=changed)
    for field in ('read_event_id', 'excerpt_sha256', 'native_source_revision_id', 'selector_policy'):
        value = completed.model_dump(mode='json', by_alias=True)
        row = value['completion']['native_body_citations'][0]
        row[field] = (str(uuid4()) if field == 'read_event_id' else '0' * 64 if field == 'excerpt_sha256'
            else 'foreign-revision' if field == 'native_source_revision_id' else 'markdown_sections_v1')
        for event in value['graph_context_execution']['events']:
            if event['kind'] == 'completion_binding':
                event['completion_sha256'] = t.canonical_sha256(value['completion'])
        with pytest.raises(ValueError):
            t.Turn.model_validate(value)
    missing = completed.model_dump(mode='json', by_alias=True)
    events = missing['graph_context_execution']['events']
    events[:] = [event for event in events if event['kind'] != 'native_body_provider_included_v1']
    for sequence, event in enumerate(events): event['sequence'] = sequence
    with pytest.raises(ValueError, match='unique producing inclusion'):
        t.Turn.model_validate(missing)
    # Source answers cannot select an unoffered handle or downgrade their grammar.
    forged = json.loads(json.dumps(output))
    forged['answer_segments'][0]['excerpt_handles'] = ['b-foreign']
    with pytest.raises(NativeAnswerError):
        normalize_native_answer(forged, completed, writer.authorization.provider_attempt_id, support=support)
    with pytest.raises(NativeAnswerError):
        normalize_native_answer(output | {'schema': 'dmb_surface_evidence_answer_v5'}, completed,
            writer.authorization.provider_attempt_id, support=support)
    graph_claim = output | {'answer_segments': [{'kind': 'graph_claim', 'claim_id': 'claim:1',
        'text': 'Forged Graph fact.', 'target_kind': 'assertion', 'target_id': 'assertion:foreign',
        'passage_handles': []}]}
    with pytest.raises(NativeAnswerError):
        normalize_native_answer(graph_claim, completed, writer.authorization.provider_attempt_id, support=support)


def test_source_only_rules_completion_and_reload_has_no_fabricated_graph(source_adapter):
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from apps.live_control_server.services.plan_jev_rules_runtime import PlanRulesRuntime
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter
    from application_state.agent_conversation.rules_authority_policy import rules_capability
    from application_state.agent_conversation.rules_authority_reads import MixedCompletedTurnV1
    from tests.test_plan_jev_writer import WriterWire
    from tests.test_rules_lookup_broker import args
    a = source_adapter
    a.request = a.request.model_copy(update={'message': args().question})
    a.submitted_intent = owner._submitted_turn_intent(a.request, world_id=a.world_id)
    semantic = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    asyncio.run(semantic.run(transport=DecisionWire(a), api_key='synthetic-not-secret'))
    rules = PlanRulesRuntime(a, rules_capability(graph=True))
    proof = asyncio.run(PlanJevDriver(a, rules=rules).run(transport=DecisionWire(a, select_rule=True), api_key='synthetic-not-secret'))
    from application_state.agent_conversation.rules_authority_plan_packet import model_rules_frame
    frame = rules.frame()
    support = model_rules_frame(frame).supports[0]
    output = {'kind': 'rules_answer', 'base_output': None,
        'rules_segments': [{'kind': 'rules_claim', 'text': support.excerpt_text,
            'support_ids': [support.support_id]}], 'ordered_refs': [{'domain': 'rules', 'segment_index': 0}]}
    completed = asyncio.run(PlanJevWriter(a, proof, rules).run(transport=WriterWire(a, json.dumps(output)), api_key='synthetic-not-secret'))
    assert isinstance(completed, MixedCompletedTurnV1)
    assert completed.base_projection.kind == 'unclaimed' and not completed.accepted_binding.graph_used
    assert completed.base_projection.graph_context_receipt.graph_capability is None
    assert completed.accepted_binding.support_table[0].support_id == frame.supports[0].support_id
    assert AgentConversationService().inspect_turn(world_id=a.world_id, turn_id=completed.envelope.turn_id) == completed


HTTP_PASSAGE = '# Witness\n\nÉphanna heard the guard.\n\n'
HTTP_BODY = HTTP_PASSAGE + '# Other scene\n\nUnselected unrelated private context.\n'
HTTP_PUBLISHED_BODY = '---\ntitle: Published recap\n---\n\n' + HTTP_BODY
HTTP_COMPETING_SECTIONS = ''.join(f'# Record {index}\n\nWhom did Éphanna hear? No record here.\n\n'
                                  for index in range(4))


@pytest.mark.parametrize('source_adapter', [[('first', HTTP_BODY)],
    {'unique_world': True, 'sources': [('first', HTTP_BODY)]},
    {'unique_world': True, 'no_source': True, 'sources': [('first', HTTP_BODY)]},
    {'unique_world': True, 'no_source': True, 'clarify': True, 'sources': [('first', HTTP_BODY)]},
    {'unique_world': True, 'multi_source': True, 'sources': [('first', HTTP_BODY), ('second', HTTP_BODY.replace('Éphanna heard the guard.', 'Éphanna heard the bell.'))]},
    {'unique_world': True, 'no_source': True, 'long_context': True, 'sources': [('first', HTTP_BODY)]},
    {'unique_world': True, 'missing_source': True, 'sources': [('first', HTTP_BODY)]},
    {'unique_world': True, 'graph_required': True, 'sources': [('first', HTTP_BODY)]},
    {'unique_world': True, 'ranked_preview': True, 'sources': [('first', HTTP_BODY)]},
    {'unique_world': True, 'no_source': True, 'graph_recovery': True, 'sources': [('first', HTTP_BODY)]},
    {'unique_world': True, 'published_recap': True, 'sources': [('competing', HTTP_COMPETING_SECTIONS)]},
    {'unique_world': True, 'no_source': True, 'graph_recovery': True, 'graph_required': True, 'sources': [('first', HTTP_BODY)]}],
    indirect=True, ids=['current-plan-source', 'controller-source', 'controller-creative', 'controller-clarify', 'controller-multi-source', 'controller-long-context', 'controller-missing-source', 'controller-graph-required', 'controller-ranked-preview', 'controller-graph-recovery', 'controller-published-recap', 'controller-graph-settled-recovery'])
@pytest.mark.parametrize("graph_available", [False, True])
@pytest.mark.parametrize('direct',[False,True])
def test_ordinary_http_plan_source_answer_uses_published_graph_authority(source_adapter, lane, monkeypatch, tmp_path, graph_available,direct, application_state_dsn):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import plan_jev_harness
    from apps.live_control_server.services.plan_jev_harness import PlanJevHarness
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    from application_state.agent_conversation.native_plan_opening import NativePlanOpeningInputV1
    from apps.live_control_server.services import managed_world_graph_projection as managed
    from apps.live_control_server.integrations.dungeonmind import native_registry_source
    from tests.test_plan_jev_writer import WriterWire
    a = source_adapter
    opening_parents = []
    original_authorize = PlanJevDispatch.authorize
    def capture_opening(dispatch, prepared):
        result = original_authorize(dispatch, prepared)
        if type(dispatch.parent) is NativePlanOpeningInputV1:
            opening_parents.append(dispatch.parent)
        return result
    monkeypatch.setattr(PlanJevDispatch, 'authorize', capture_opening)
    creative = a._test_creative
    clarify = a._test_clarify
    if clarify and (direct or not graph_available):
        pytest.skip('Clarification exercises the current Graph-pending opening once')
    clarification = 'Would you like a draft for the saved page or an explanation in chat?'
    multi = a._test_multi
    long_context = a._test_long
    missing = a._test_missing
    graph_required = a._test_graph_required
    graph_recovery = a._test_graph_recovery
    published = a._test_published_recap
    if published and (direct or graph_available):
        pytest.skip('Published recap control exercises request-owned bounded lexical discovery')
    passage_label = 'Published recap passage' if published else 'Witness'
    source_body_sha256 = sha256((HTTP_PUBLISHED_BODY if published else HTTP_BODY).encode()).hexdigest()
    from apps.live_control_server.services import plan_source_turn

    prepare = plan_source_turn.prepare_source_and_graph
    shared_preparations = []

    def observe(*args, **kwargs):
        prepared = prepare(*args, **kwargs)
        shared_preparations.append(prepared)
        return prepared

    monkeypatch.setattr(plan_source_turn, "prepare_source_and_graph", observe)
    ranked_preview = a._test_ranked_preview
    preview = "Éphanna heard"
    if ranked_preview:
        if direct or graph_available:
            pytest.skip('The preview control exercises the request-owned lexical catalog once')
        from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

        scoped_offers = NativeBodyNavigation._scoped_offers

        def with_pinned_preview(navigation, rows, search, **kwargs):
            offered = scoped_offers(navigation, rows, search, **kwargs)
            return tuple(row.model_copy(update={'reviewed_passage': preview})
                if row.kind == 'Exact source section' and ' · Witness · ' in row.label else row for row in offered)

        monkeypatch.setattr(NativeBodyNavigation, '_scoped_offers', with_pinned_preview)
    if missing and direct:
        pytest.skip('Missing-source control covers lexical search')
    if long_context and direct:
        pytest.skip('Long-context control covers creative lexical-free route once')
    if multi and direct:
        pytest.skip('Multi-source control covers lexical selection; direct selection has separate single-source controls')
    request = a.request.model_copy(update={'message': ('Suggest a name for a fictional harbor. The keeper accepts a blue bead at dawn.' if creative else 'What was the secret password?' if missing else 'Whom did Éphanna hear?'),
        'plan_context_policy': t.PlanContextPolicyV2(policy='auto_plan_world', graph_source='reviewed_native_graph')})
    if clarify:
        request = request.model_copy(update={'message': 'Do that here, or maybe just talk it through.'})
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_MODE', 'local_operator')
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_ENVIRONMENT', 'local')
    token = 'synthetic-native-test-token-1234567890'
    monkeypatch.setenv('DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN', token)
    monkeypatch.setattr(agent, 'repo_root', lambda: tmp_path)
    monkeypatch.setattr(agent, 'session_dir', lambda: tmp_path / 'sessions')
    monkeypatch.setattr(agent, '_owner_resolver', lambda _: {'kind': 'world', 'id': a.world_id, 'name': 'Synthetic World'})
    monkeypatch.setattr(agent, '_verified_world_id', lambda world: world)
    monkeypatch.setattr(agent, '_work_resolver', lambda *_: a.work)
    monkeypatch.setattr(agent, '_graph_resolver', lambda *_: pytest.fail('unexpected generic Graph fallback'))
    from apps.live_control_server.services.native_graph_reads import prepare_query
    from application_state.agent_conversation.native_plan_statements import NativePlanQueryUnavailableV1
    graph_calls = []
    def published_graph(*_args, native_query_mode=False, native_source_context=None, native_principal=None, **_kwargs):
        assert native_query_mode, "Fresh Plan selected a classic Graph path"
        graph_calls.append(True)
        if not graph_available:
            return None, NativePlanQueryUnavailableV1(managed_world_id=a.world_id,
                reason='native_graph_binding_unavailable')
        return prepare_query(a.world_id, request.message, native_principal,
            source_context=native_source_context, repository=lane.repo, resolve_binding=lambda _:lane.bound)
    monkeypatch.setattr(agent, "_plan_context_resolver", published_graph)
    from apps.live_control_server.services import native_graph_reads
    monkeypatch.setattr(native_graph_reads, 'resolve_managed_world_binding', lambda _: lane.bound)
    if not graph_available:
        monkeypatch.setattr(native_graph_reads, 'pending_plan_query', lambda *_args: None)
    monkeypatch.setattr('apps.live_control_server.integrations.dungeonmind.world_graph_reads.direct_services_from_config',
        lambda *_: pytest.fail('Classic fallback in source-only Plan'))
    monkeypatch.setattr(managed, 'resolve_managed_source_identity', lambda _: lane.bound)
    def read_repository(*, verification_cache=None):
        from apps.live_control_server.integrations.dungeonmind.native_corpus_source import _turn_revision_proof
        assert verification_cache is None or verification_cache is _turn_revision_proof
        return lane.repo
    monkeypatch.setattr(native_registry_source, 'repository', read_repository)
    choices = SourceChoices(direct=direct, writer_passages=True, controller_source=True, no_source=creative,
                            graph_required=graph_required, passage_label=passage_label,
                            requested_work='clarify' if clarify else 'discuss')
    if creative:
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source
        monkeypatch.setattr(native_corpus_source, 'capture_native_sources',
            lambda **_kw: pytest.fail('Creative turn performed a native source scan'))
    class SourceWriter(WriterWire):
        async def handle_async_request(self, request):
            import re
            from application_state.agent_conversation.native_evidence_view import PLAN_EVIDENCE_HEADING
            messages = json.loads(request.content)['input']
            evidence = [row for row in messages if row['content'].startswith(PLAN_EVIDENCE_HEADING)]
            assert len(evidence) == 1 and messages[-1] == evidence[0]
            prose = evidence[0]['content']
            assert evidence[0]['role'] == 'user'
            if creative:
                assert HTTP_PASSAGE not in prose
                recall = self.adapter.request.message == 'What token was accepted at dawn?'
                if recall:
                    assert long_context
                    assert any('The keeper accepts a blue bead at dawn.' in row['content'] for row in messages)
                answer = ('The keeper accepts a blue bead at dawn.' if recall else 'Lantern Quay.')
                if clarify:
                    from application_state.agent_conversation.response_prompt import compose_response_prompt

                    assert json.loads(request.content)['instructions'] == compose_response_prompt(task='clarify').instructions
                    answer = clarification
                self.text = json.dumps({'schema': 'dmb_surface_evidence_answer_v8', 'limitations': [],
                    'requested_detail_gaps': [], 'answer_segments': [
                        {'kind': 'proposal', 'label': 'invented_idea', 'text': answer}]})
                return await super().handle_async_request(request)
            handles = re.findall(r'^\[(body\d+)\] [^\n]+$', prose, re.MULTILINE)
            assert len(handles) == 1, prose
            handle, = handles
            assert prose.count(HTTP_PASSAGE) == 1 and HTTP_BODY not in prose
            assert 'Unselected unrelated private context.' not in prose
            assert 'native_body_evidence' not in prose and 'source_artifact_id' not in prose
            authority = self.adapter.native_source_authority
            assert authority.revision_id not in prose and source_body_sha256 not in prose
            self.excerpt_handle = handle
            from application_state.agent_conversation.native_plan_assertions import POLICY
            self.text = json.dumps({'schema': POLICY, 'limitations': [], 'requested_detail_gaps': [],
                'answer_segments': [{'kind': 'native_body_claim', 'text': 'The source says Éphanna heard the guard.', 'excerpt_handles': [handle]}]})
            return await super().handle_async_request(request)
    wire = SourceWriter(None, '')
    physical_searches = []
    if not creative:
        from concurrent.futures import ThreadPoolExecutor
        import psycopg
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source
        from application_state.agent_conversation.native_corpus import NativePlanRequestSearchAuthorizedV1

        capture_sources = native_corpus_source.capture_native_sources

        def capture_without_app_lock(**kwargs):
            renewer = wire.adapter.fence.renewer
            claim = renewer._claim

            def take_claim_lock():
                if not renewer._lock.acquire(blocking=False):
                    return False
                renewer._lock.release()
                return True

            with ThreadPoolExecutor(max_workers=1) as probe:
                assert probe.submit(take_claim_lock).result()
            with psycopg.connect(application_state_dsn) as conn:
                assert conn.execute(
                    'SELECT turn_id FROM agent.turn WHERE world_id=%s AND turn_id=%s FOR UPDATE NOWAIT',
                    (claim.world_id, claim.turn_id),
                ).fetchone() == (claim.turn_id,)
                from application_state.agent_conversation.repository import get_turn
                stored = get_turn(conn, claim.world_id, claim.turn_id)
                grant = stored.graph_context_execution.events[-1]
                assert type(grant) is NativePlanRequestSearchAuthorizedV1
            physical_searches.append(grant.event_id)
            return capture_sources(**kwargs)

        monkeypatch.setattr(native_corpus_source, 'capture_native_sources', capture_without_app_lock)

    physical_body_reads = []
    if not (direct or creative or missing):
        from concurrent.futures import ThreadPoolExecutor
        import psycopg
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source
        from application_state.agent_conversation.native_corpus import NativeBodyReadAuthorizedV1

        read_body = native_corpus_source.read_native_corpus_member

        def check_body_read_locks(*args, **kwargs):
            renewer = wire.adapter.fence.renewer
            turn = renewer._claim

            def claim_lock_is_free():
                if not renewer._lock.acquire(blocking=False):
                    return False
                renewer._lock.release()
                return True

            with ThreadPoolExecutor(max_workers=1) as probe:
                assert probe.submit(claim_lock_is_free).result()
            with psycopg.connect(application_state_dsn) as independent:
                locked = independent.execute(
                    'SELECT turn_id FROM agent.turn WHERE world_id=%s AND turn_id=%s FOR UPDATE NOWAIT',
                    (turn.world_id, turn.turn_id),
                ).fetchone()
                assert locked == (turn.turn_id,)
            durable = wire.adapter.service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
            grant = durable.graph_context_execution.events[-1]
            assert type(grant) is NativeBodyReadAuthorizedV1
            physical_body_reads.append(grant.event_id)
            return read_body(*args, **kwargs)

        if published:
            read_body = native_corpus_source.reopen_published_recap_passages
            monkeypatch.setattr(native_corpus_source, 'reopen_published_recap_passages', check_body_read_locks)
            monkeypatch.setattr(native_corpus_source, 'read_native_corpus_member',
                lambda **_kwargs: pytest.fail('Published recap section reopened a full body'))
        else:
            monkeypatch.setattr(native_corpus_source, 'read_native_corpus_member', check_body_read_locks)

    class Harness(PlanJevHarness):
        def execute(self, adapter, **kwargs):
            wire.adapter = adapter
            try:
                return super().execute(adapter, **kwargs)
            except BaseException:
                import traceback
                wire.failure = traceback.format_exc()
                raise
    direct_outcomes = []
    direct_traces = []
    if direct:
        import psycopg
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source
        from apps.live_control_server.services import agent_turn_trace

        monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
                            lambda trace: direct_traces.append(agent_turn_trace.retained_trace_payload(trace)))

        read_direct = native_corpus_source.DirectNativeSourceBatch.read
        save_outcomes = AgentConversationService.observe_native_direct_sources

        def check_direct_read_lock(*args, **kwargs):
            claim = wire.adapter.fence.renewer._claim
            with psycopg.connect(application_state_dsn) as conn:
                assert conn.execute(
                    'SELECT turn_id FROM agent.turn WHERE world_id=%s AND turn_id=%s FOR UPDATE NOWAIT',
                    (claim.world_id, claim.turn_id),
                ).fetchone() == (claim.turn_id,)
            return read_direct(*args, **kwargs)

        def observe_direct(self, *args, **kwargs):
            updated, fresh = save_outcomes(self, *args, **kwargs)
            direct_outcomes.extend(row['event_id'] for row in kwargs['reads'])
            return updated, fresh

        monkeypatch.setattr(native_corpus_source.DirectNativeSourceBatch, 'read', check_direct_read_lock)
        monkeypatch.setattr(AgentConversationService, 'observe_native_direct_sources', observe_direct)

    constructions = []
    def factory():
        constructions.append(True)
        return Harness(decision_transport=choices, writer_transport=wire,
            decision_api_key='synthetic-not-secret', writer_api_key='synthetic-not-secret')
    monkeypatch.setattr(plan_jev_harness, 'default_plan_jev_runtime', factory)
    app = FastAPI(); app.include_router(agent.router, prefix='/api/live')
    client = TestClient(app, client=('127.0.0.1', 42000), headers={'Authorization': 'Bearer ' + token})
    if graph_recovery:
        from apps.live_control_server.services import plan_graph_need_dispatch, agent_turn_service
        from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
        import psycopg
        def historical(_body, _owner, provenance, **_kwargs):
            reference = provenance.primary_work
            assert reference.object_id == a.work.object_id
            assert reference.content_sha256 == a.work.content_basis.content_sha256
            assert str(reference.work_revision_id) == str(a.work.content_basis.work_revision_id)
            return a.work
        monkeypatch.setattr(agent, '_historical_work_resolver', historical)
        original = plan_graph_need_dispatch.settle_graph_need
        interrupted = []
        def stop_after_closure(adapter, observed, **kwargs):
            original(adapter, observed, **kwargs)
            if not interrupted:
                interrupted.append(True)
                raise AgentTurnServiceError('Synthetic worker interruption', code='synthetic_interruption', status_code=503)
        monkeypatch.setattr(plan_graph_need_dispatch, 'settle_graph_need', stop_after_closure)
        monkeypatch.setattr(agent_turn_service, '_interrupt_policy_delivery', lambda *_args, **_kwargs: None)
        first = client.post('/api/live/agent/turn', json=request.model_dump(mode='json', by_alias=True))
        assert first.status_code == 503 and interrupted == [True]
        turn = wire.adapter.turn
        assert turn.graph_context_execution.events[-1].kind == ('native_plan_graph_query_settled_v1' if graph_required
            else 'native_plan_graph_query_closed_without_graph_v1')
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("UPDATE agent.turn SET claim_expires_at = clock_timestamp() - interval '1 second' WHERE world_id=%s AND turn_id=%s", (turn.world_id, turn.turn_id))
    response = client.post('/api/live/agent/turn', json=request.model_dump(mode='json', by_alias=True))
    assert response.status_code == 200, response.text + getattr(wire,"failure","")
    if graph_recovery:
        assert sum('graph_need' in call['questions'] for call in choices.calls) == 1
    data = response.json()
    assert data['plan_context']['schema'] == 'dmb_agent_surface_native_context_response_v1'
    receipt = data['plan_context']['receipt']
    assert receipt['work_context']['surface_id'] == 'plan'
    assert 'graph_capability' not in receipt
    events = wire.adapter.turn.graph_context_execution.events
    source_use, = [call['questions']['source_use'] for call in choices.calls if 'source_use' in call['questions']]
    assert tuple(source_use['criteria']) == ('conversation_only', 'source_needed', 'saved_page_only')
    graph_ballots = [call['questions']['graph_need'] for call in choices.calls if 'graph_need' in call['questions']]
    decisions = [event for event in events if event.kind == 'native_plan_graph_need_observed_v1']
    if creative and not graph_required:
        assert not graph_ballots and not decisions
    else:
        graph_ballot, = graph_ballots
        assert tuple(graph_ballot['criteria']) == ('require_graph', 'no_graph')
        decision, = decisions
        assert decision.choice == ('require_graph' if graph_required else 'no_graph')
    expected_graph_calls = [True] if graph_required else []
    assert graph_calls == expected_graph_calls
    if graph_required and not graph_recovery:
        (query_context, query, source, authority), = shared_preparations
        assert source.authority == authority
        assert (None if query_context is None else query_context.query) == (query if graph_available else None)
    if creative and not graph_required:
        assert not shared_preparations
    assert receipt['native_query']['schema'] == 'dmb_native_plan_graph_query_pending_v1'
    assert 'authority' not in receipt['native_query']
    assert receipt['source_authority']['schema'] == 'dmb_native_plan_source_pending_v1'
    assert receipt['native_query']['question'] == request.message
    assert data['answer']['status'] == 'ok' and not data['answer']['graph_grounded']
    assert len(wire.calls) == 1 and len(constructions) == (2 if graph_recovery else 1)
    from application_state.agent_conversation.native_retrieval import NativePlanOpeningAuthorizedV1
    opening_auths = [event for event in wire.adapter.turn.graph_context_execution.events
                     if type(event) is NativePlanOpeningAuthorizedV1]
    assert len(opening_auths) == 1
    assert len(opening_parents) == 1
    assert opening_parents[0].work_choice_guidance_version == 'v1'
    assert opening_auths[0].parent_request_sha256 == opening_parents[0].digest
    opening_wires = [call for call in choices.calls if 'requested_work' in call['questions'] and 'source_use' not in call['questions']]
    assert len(opening_wires) == 1
    if published:
        sections = [row for row in opening_wires[0]['state']['candidates'] if row['kind'] == 'Exact source section']
        assert sum(' · Published recap passage · ' in row['label'] for row in sections) == 1
        assert sum(' · Record ' in row['label'] for row in sections) == 4
    candidate_rows = [candidate for call in choices.calls for candidate in call['state'].get('candidates', [])]
    previews = [candidate for candidate in candidate_rows if 'preview' in candidate]
    if ranked_preview:
        assert previews
        assert all(x['preview'] == preview and x['kind'] == 'Exact source section'
            and set(x) == {'label', 'kind', 'preview'} for x in previews)
        assert any('untrusted quoted source text' in call['state'].get('relevance_guidance', '') for call in choices.calls)
    else:
        assert not previews
    assert 'work_choice_guidance_version' not in json.dumps(opening_wires[0])
    assert all(opening_wires[0]['questions']['requested_work']['criteria'].values())
    if creative:
        from application_state.agent_conversation.native_corpus import (
            NativeBodySearchAuthorizedV1, NativePlanRequestSearchAuthorizedV1,
            NativeBodyReadAuthorizedV1, NativeDirectSourceAuthorizedV1,
        )
        turn = wire.adapter.turn
        from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservedV1
        scopes = [event.scope_observation.source_use for event in turn.graph_context_execution.events
                  if type(event) is NativePlanAuthorScopeObservedV1 and event.scope_observation.source_use is not None]
        assert scopes == ['conversation_only']
        assert not any(isinstance(e, (NativeBodySearchAuthorizedV1, NativePlanRequestSearchAuthorizedV1,
                                      NativeBodyReadAuthorizedV1, NativeDirectSourceAuthorizedV1))
                       for e in turn.graph_context_execution.events)
        assert (clarification if clarify else 'Lantern Quay') in turn.assistant_text
        assert data.get('plan_proposal') is None
        if clarify:
            assert any(isinstance(event, t.PlanRequestedWorkSelectedV2) and event.requested_work == 'clarify'
                       for event in turn.graph_context_execution.events)
        replay = client.post('/api/live/agent/turn', json=request.model_dump(mode='json', by_alias=True))
        assert replay.status_code == 200 and replay.json()['plan_context']['delivery_replay']
        assert len(wire.calls) == 1 and len(constructions) == (2 if graph_recovery else 1)
        if long_context:
            for index in range(10):
                choices.calls.clear()
                followup = request.model_copy(update={'turn_id': str(uuid4()),
                    'message': ('What token was accepted at dawn?' if index == 9 else f'Consider harbor detail {index}.')})
                response = client.post('/api/live/agent/turn', json=followup.model_dump(mode='json', by_alias=True))
                assert response.status_code == 200, response.text + getattr(wire, 'failure', '')
                turn = wire.adapter.turn
                assert not any(isinstance(event, (NativeBodySearchAuthorizedV1, NativePlanRequestSearchAuthorizedV1,
                    NativeBodyReadAuthorizedV1, NativeDirectSourceAuthorizedV1)) for event in turn.graph_context_execution.events)
            assert 'blue bead' in turn.assistant_text
        return
    selection_count = len(choices.calls)
    assert selection_count == (5 if direct else 3) + sum('graph_need' in call['questions'] for call in choices.calls)
    first = choices.calls[0]
    assert first["state"] == {"surface": "plan", "user_utterance": request.message}
    assert set(first["questions"]) == {"requested_work", "source_use"}
    groups = [group for group in choices.selected_kinds if group]
    if direct:
        assert len(groups) == 3 and len(groups[0]) == 1
        assert groups[0][0].startswith('Expand to all other admitted native sources')
        assert groups[1:] == [
            ('Explicit admitted full-source read; metadata choice, not evidence',),
            ('Select passage from inspected source',),
        ]
    else:
        assert groups == [('Exact source section',)]
    assert 'max_output_tokens' not in json.loads(wire.calls[0].content)
    turn = wire.adapter.turn
    from application_state.agent_conversation.native_corpus import (
        NativeDirectSourceAuthorizedV1, NativeDirectSourceObservedV1,
        NativeBodySearchAuthorizedV1, NativePlanRequestSearchAuthorizedV1,
        NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1, NativeBodySearchObservedV1,
    )
    events = turn.graph_context_execution.events
    # Request-owned discovery replaced the extra model search/finish rounds.
    assert physical_searches == [e.event_id for e in events if type(e) is NativePlanRequestSearchAuthorizedV1]
    assert sum(type(e) is NativePlanRequestSearchAuthorizedV1 for e in events) == 1
    assert not any(type(e) is NativeBodySearchAuthorizedV1 for e in events)
    read_type = NativeDirectSourceObservedV1 if direct else NativeBodyReadObservedV1
    grant_type = NativeDirectSourceAuthorizedV1 if direct else NativeBodyReadAuthorizedV1
    reads = [e for e in events if type(e) is read_type]
    grants = [e for e in events if type(e) is grant_type]
    assert len(reads) == len(grants) == 1
    assert sum(isinstance(e, NativeBodyReadObservedV1) for e in events) == 1
    assert reads[0].authorization_event_id == grants[0].event_id
    assert grants[0].sequence < reads[0].sequence
    if direct:
        from tests.test_agent_turn_trace import assert_direct_source_app_timing

        [trace] = [row for row in direct_traces if row.get('jev_transport')]
        assert_direct_source_app_timing(trace, pending_build=False)
        catalog = reads[0].catalog
        assert reads[0].excerpt.selector_policy == 'native_full_document_v1'
        assert direct_outcomes == [reads[0].event_id]
        assert catalog.source.artifact.source_artifact_id == grants[0].source_artifact_id
        assert catalog.source.revision.source_revision_id == grants[0].source_revision_id
    else:
        from application_state.agent_conversation.native_source_catalog import RECAP_AUTHORITY_SELECTOR

        catalogs = [c for event in events if type(event) is NativeBodySearchObservedV1
                    for c in event.catalogs if c.catalog_sha256 == reads[0].excerpt.catalog_sha256]
        catalog, = catalogs
        assert reads[0].excerpt.selector_policy == (
            'native_published_recap_passage_v1' if published else RECAP_AUTHORITY_SELECTOR)
        assert grants[0].catalog_sha256 == catalog.catalog_sha256
        assert physical_body_reads == [grants[0].event_id]
    from application_state.agent_conversation.native_corpus import native_body_handle
    from application_state.agent_conversation.native_execution import NativePlanActionV2, NativeWriterAuthorizedV1
    from application_state.agent_conversation.native_retrieval import native_selection_types
    assert type(turn.graph_context_execution.policy.action) is NativePlanActionV2
    section, = [s for s in catalog.sections if s.label == passage_label]
    handle = native_body_handle(catalog.catalog_sha256, section.section_id)
    assert any(handle in event.selected_handles
               and (event.sequence > reads[0].sequence if direct else event.sequence < grants[0].sequence)
               for event in events if isinstance(event, native_selection_types()))
    producing, = [event for event in events if isinstance(event, NativeWriterAuthorizedV1)]
    assert reads[0].event_id in producing.native_read_event_ids
    completed = wire.adapter.service.inspect_turn(world_id=a.world_id, turn_id=turn.turn_id)
    citation, = completed.completion.native_body_citations
    assert citation.read_event_id == reads[0].event_id and citation.catalog_sha256 == catalog.catalog_sha256
    assert citation.source_artifact_id == catalog.source.artifact.source_artifact_id
    assert citation.native_source_revision_id == catalog.source.revision.source_revision_id
    assert citation.content_sha256 == source_body_sha256
    assert citation.selector_policy == reads[0].excerpt.selector_policy
    assert citation.excerpt_sha256 == sha256(HTTP_PASSAGE.encode()).hexdigest()
    if direct:
        assert citation.section_id != reads[0].excerpt.section.section_id  # Derived passage, original read identity.
    else:
        assert citation.section_id == section.section_id
    assert (citation.line_start, citation.line_end) == (section.line_start, section.line_end) == (1, 4)
    assert 0 < section.byte_end - section.byte_start < catalog.body_bytes
    if physical_body_reads and not published:
        # The citation GET intentionally reopens the body through the same owner.
        monkeypatch.setattr(native_corpus_source, 'read_native_corpus_member', read_body)
    admit(lane, name='head-after-http-answer', body='# Later\n\nAnother event.\n')
    opened = client.get(f'/api/live/agent/worlds/{a.world_id}/conversation/turns/{turn.turn_id}/native-body-excerpts/0')
    assert opened.status_code == 200, opened.text
    assert opened.json()['content'] == HTTP_PASSAGE
    assert opened.json()['citation'] == citation.model_dump(mode='json', by_alias=True)
    replay = client.post('/api/live/agent/turn', json=request.model_dump(mode='json', by_alias=True))
    assert replay.status_code == 200, replay.text
    assert replay.json()['plan_context']['completion'] == data['plan_context']['completion']
    assert replay.json()['plan_context']['delivery_replay']
    assert len(wire.calls) == len(constructions) == 1 and len(choices.calls) == selection_count
    assert graph_calls == expected_graph_calls  # Replay does not reacquire Graph.
    history = client.get(f'/api/live/agent/worlds/{a.world_id}/conversation?include_turn_correlation=true')
    assert history.status_code == 200, history.text
    assert history.json()['turns'][0]['plan_context']['completion'] == data['plan_context']['completion']
    target = f'/api/live/agent/worlds/{a.world_id}/conversation/turns/{turn.turn_id}/native-body-excerpts/0'
    invalid = client.get(target + '?source=foreign')
    assert invalid.status_code == 422
    lane.bound = SimpleNamespace(**(vars(lane.bound) | {'binding_version': 2}))
    denied = client.get(target)
    assert denied.status_code == 409 and denied.json()['detail']['code'] == 'native_body_access_unavailable'
    assert len(wire.calls) == len(constructions) == 1 and len(choices.calls) == selection_count


@pytest.mark.parametrize('source_adapter', [[
    ('first', '---\ntitle: Session 1\n---\nThe session describes a market.\n'),
    ('second', '---\ntitle: Session 29\n---\nBrin told the group about Edge.\n'),
]], indirect=True)
def test_actual_controller_full_document_offers_keep_distinctive_query_matches(source_adapter):
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    a = source_adapter
    a.request = a.request.model_copy(update={'message': 'What did Brin tell the group in Session 29?'})
    a.submitted_intent = owner._submitted_turn_intent(a.request, world_id=a.world_id)
    semantic = PlanJevDispatch.requested_work(a, page_title='Synthetic park Plan')
    asyncio.run(semantic.run(transport=DecisionWire(a), api_key='synthetic-not-secret'))
    wire = SourceChoices()
    asyncio.run(PlanJevDriver(a).run(transport=wire, api_key='synthetic-not-secret'))
    offers = next(call['state']['candidates'] for call in wire.calls
        if any(c['kind'] == 'Explicit full-document read' for c in call['state']['candidates']))
    documents = [c for c in offers if c['kind'] == 'Explicit full-document read']
    assert len(documents) == 2
    assert len({c['label'] for c in documents}) == 2
    assert all('matched terms:' in c['label'] for c in documents)
    assert sum('29' in c['label'] and 'brin' in c['label'] for c in documents) == 1
    assert all('Brin told the group about Edge.' not in c['label'] for c in documents)
    from application_state.agent_conversation.native_corpus import selected_body_reads
    reads = selected_body_reads(a.fence.turn.graph_context_execution)
    assert len(reads) == 2
    assert all(read.excerpt.selector_policy == 'native_full_document_v1' for read in reads)


@pytest.mark.parametrize("family", ["plan-v1", "plan-v2", "build"])
@pytest.mark.parametrize("covered", [False, True])
def test_batch_coverage_preserves_exact_native_plan_passage_requirement(monkeypatch, family, covered):
    from threading import RLock

    from application_state.agent_conversation import native_corpus, plan_jev_decision
    from application_state.agent_conversation.native_execution import NativePlanActionV2
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from tests.test_surface_native_execution import component

    _, record = component("build" if family == "build" else "plan", unavailable=True)
    policy = record.policy
    if family == "plan-v2":
        previous = policy.action.model_dump(mode="python", by_alias=True)
        previous.pop("action_version", None)
        action = NativePlanActionV2(**previous, related_page_catalog=())
        policy = type(policy).model_validate(policy.model_dump(mode="python") | {"action": action})
    execution = SimpleNamespace(policy=policy)
    turn = SimpleNamespace(graph_context_execution=execution)
    selection = object()
    monkeypatch.setattr(plan_jev_decision, "current_selection", lambda actual: selection if actual is turn else None)
    calls = []
    def covering(actual_execution, actual_selection, handle, *, require_passage, current_selection_only):
        assert actual_execution is execution and actual_selection is selection
        assert handle == "native-body:exact"
        assert not current_selection_only
        calls.append(require_passage)
        return (uuid4(),) if covered else ()
    monkeypatch.setattr(native_corpus, "selected_batch_covering_reads", covering)
    navigator = object.__new__(NativeBodyNavigation)
    fence = SimpleNamespace(turn=turn, renewer=SimpleNamespace(_lock=RLock(), _session=None))
    navigator.adapter = SimpleNamespace(fence=fence)
    assert navigator._fulfilled_in_current_selection("native-body:exact") is covered
    assert calls == [family == "plan-v2"]


def test_shared_legacy_plan_action_builder_keeps_historical_mode(monkeypatch):
    from apps.live_control_server.services import build_related_pages, plan_source_turn
    from tests.test_agent_turn_service import _pinned_plan_request, _pinned_plan_work

    request = _pinned_plan_request().model_copy(update={
        'plan_context_policy': t.PlanContextPolicyV2(policy='auto_plan_world', graph_source='reviewed_native_graph'),
    })
    work = _pinned_plan_work('# Synthetic legacy Plan\n')
    work = replace(work, content_basis=work.content_basis.model_copy(update={'work_revision_id': str(uuid4())}))
    intent = owner._submitted_turn_intent(request, world_id='world:one')
    monkeypatch.setattr(build_related_pages, 'discover', lambda _request: ())
    _, action = plan_source_turn._native_plan_parts(
        request, plan_source_turn._plan_basis(work), None, intent)
    assert action.source_discovery_mode is None
    assert 'source_discovery_mode' not in action.model_dump(mode='json', by_alias=True)


@pytest.mark.parametrize('source_adapter', [{'unique_world': True, 'sources': [('first', HTTP_BODY)]}], indirect=True)
@pytest.mark.parametrize('interrupted', [False, True])
def test_ordinary_http_retained_uncertain_graph_need_delivers_replayable_clarification(
        source_adapter, lane, monkeypatch, tmp_path, application_state_dsn, interrupted):
    import psycopg
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import plan_jev_harness
    from apps.live_control_server.services.plan_jev_harness import PlanJevHarness
    from apps.live_control_server.services.plan_graph_need_dispatch import PlanGraphNeedDispatch
    from apps.live_control_server.services import managed_world_graph_projection as managed, native_graph_reads
    from apps.live_control_server.integrations.dungeonmind import native_registry_source
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.native_plan_graph_need import GRAPH_NEED_CLARIFICATION_QUESTION

    a = source_adapter
    request = a.request.model_copy(update={'message': 'Should this use the World or our conversation?',
        'plan_context_policy': t.PlanContextPolicyV2(policy='auto_plan_world', graph_source='reviewed_native_graph')})
    token = 'synthetic-native-test-token-1234567890'
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_MODE', 'local_operator')
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_ENVIRONMENT', 'local')
    monkeypatch.setenv('DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN', token)
    monkeypatch.setattr(agent, 'repo_root', lambda: tmp_path)
    monkeypatch.setattr(agent, 'session_dir', lambda: tmp_path / 'sessions')
    monkeypatch.setattr(agent, '_owner_resolver', lambda _: {'kind': 'world', 'id': a.world_id, 'name': 'Synthetic World'})
    monkeypatch.setattr(agent, '_verified_world_id', lambda world: world)
    monkeypatch.setattr(agent, '_work_resolver', lambda *_: a.work)
    monkeypatch.setattr(agent, '_historical_work_resolver', lambda *_args, **_kwargs: a.work)
    monkeypatch.setattr(agent, '_graph_resolver', lambda *_: pytest.fail('Unexpected Graph fallback'))
    monkeypatch.setattr(agent, '_plan_context_resolver', lambda *_args, **_kwargs: pytest.fail('Graph was acquired'))
    monkeypatch.setattr(native_graph_reads, 'resolve_managed_world_binding', lambda _: lane.bound)
    monkeypatch.setattr(managed, 'resolve_managed_source_identity', lambda _: lane.bound)
    monkeypatch.setattr(native_registry_source, 'repository', lambda **_kwargs: lane.repo)
    prepare = PlanGraphNeedDispatch.__init__

    def prepare_retained_ballot(dispatch, *args, **kwargs):
        prepare(dispatch, *args, **kwargs)
        dispatch.parent = dispatch.parent.model_copy(update={'exclusion_guidance_version': 'v1'})

    monkeypatch.setattr(PlanGraphNeedDispatch, '__init__', prepare_retained_ballot)
    calls = []
    class UncertainWire(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, wire):
            body = json.loads(wire.content)
            calls.append(body)
            questions = body['questions']
            if set(questions) == {'graph_need'}:
                assert tuple(questions['graph_need']['criteria']) == ('require_graph', 'no_graph', 'uncertain')
                selected = {'graph_need': 'uncertain'}
            else:
                assert set(questions) == {'requested_work', 'source_use'}
                selected = {'requested_work': 'discuss', 'source_use': 'source_needed'}
            return httpx2.Response(200, request=wire, json={'model': 'jev-1.14.0',
                'answers': {name: {'type': 'choice', 'choice': choice, 'confidence': 1,
                    'probabilities': {option: float(choice == option) for option in questions[name]['criteria']}}
                    for name, choice in selected.items()},
                'usage': {'input_tokens': 10, 'output_tokens': 1}})
    class NoWriter(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, wire):
            pytest.fail('Uncertain Graph decision dispatched a writer')
    holder = {}
    checkpoints_at_completion = []
    finish = repository.finish_retrieval_checkpoint

    def finish_clarification(conn, turn):
        if turn.graph_context_execution.events[-1].kind == 'native_plan_graph_need_observed_v1':
            checkpoints_at_completion.append(repository.capture_retrieval_checkpoint(conn, turn) is not None)
        return finish(conn, turn)

    monkeypatch.setattr(repository, 'finish_retrieval_checkpoint', finish_clarification)
    class Harness(PlanJevHarness):
        def execute(self, adapter, **kwargs):
            holder['adapter'] = adapter
            try:
                return super().execute(adapter, **kwargs)
            except BaseException:
                import traceback
                holder['failure'] = traceback.format_exc()
                raise
    monkeypatch.setattr(plan_jev_harness, 'default_plan_jev_runtime', lambda: Harness(
        decision_transport=UncertainWire(), writer_transport=NoWriter(),
        decision_api_key='synthetic-not-secret', writer_api_key='synthetic-not-secret'))
    app = FastAPI(); app.include_router(agent.router, prefix='/api/live')
    with TestClient(app, client=('127.0.0.1', 42000), headers={'Authorization': 'Bearer ' + token}) as client:
        if interrupted:
            from apps.live_control_server.services import plan_graph_need_dispatch, agent_turn_service
            from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
            original = plan_graph_need_dispatch.settle_graph_need
            def stop_after_decision(*_args, **_kwargs):
                raise AgentTurnServiceError('Synthetic interruption', code='synthetic_interruption', status_code=503)
            monkeypatch.setattr(plan_graph_need_dispatch, 'settle_graph_need', stop_after_decision)
            monkeypatch.setattr(agent_turn_service, '_interrupt_policy_delivery', lambda *_args, **_kwargs: None)
            stopped = client.post('/api/live/agent/turn', json=request.model_dump(mode='json', by_alias=True))
            assert stopped.status_code == 503 and len(calls) == 2
            current = holder['adapter'].turn
            assert current.graph_context_execution.events[-1].kind == 'native_plan_graph_need_observed_v1'
            assert holder['adapter'].fence.matches_pending_retrieval_checkpoint(current)
            with psycopg.connect(application_state_dsn) as conn:
                conn.execute("UPDATE agent.turn SET claim_expires_at = clock_timestamp() - interval '1 second' WHERE world_id=%s AND turn_id=%s", (current.world_id, current.turn_id))
            monkeypatch.setattr(plan_graph_need_dispatch, 'settle_graph_need', original)
            monkeypatch.setattr(PlanGraphNeedDispatch, '__init__', prepare)
        first = client.post('/api/live/agent/turn', json=request.model_dump(mode='json', by_alias=True))
        assert first.status_code == 200, first.text + holder.get("failure", "")
        assert checkpoints_at_completion == [not interrupted]
        monkeypatch.setattr(PlanGraphNeedDispatch, '__init__', prepare)
        data = first.json()
        assert data['answer']['text'] == GRAPH_NEED_CLARIFICATION_QUESTION
        assert data['plan_context']['completion']['schema'] == 'dmb_plan_graph_need_clarification_v1'
        replay = client.post('/api/live/agent/turn', json=request.model_dump(mode='json', by_alias=True))
        assert replay.status_code == 200 and replay.json()['plan_context']['delivery_replay']
        assert replay.json()['answer']['text'] == GRAPH_NEED_CLARIFICATION_QUESTION
        assert len(calls) == 2

        # A new user answer must continue the same conversation, rather than
        # treating the stored question as an error or replaying the first turn.
        from uuid import uuid4
        from tests.test_plan_jev_writer import WriterWire
        choices = SourceChoices(no_source=True)
        writer = WriterWire(None, json.dumps({'schema': 'dmb_surface_evidence_answer_v8', 'limitations': [],
            'requested_detail_gaps': [], 'answer_segments': [{'kind': 'proposal', 'label': 'invented_idea', 'text': 'Lantern Quay.'}]}))
        class FollowHarness(PlanJevHarness):
            def execute(self, adapter, **kwargs):
                writer.adapter = adapter
                return super().execute(adapter, **kwargs)
        monkeypatch.setattr(plan_jev_harness, 'default_plan_jev_runtime', lambda: FollowHarness(
            decision_transport=choices, writer_transport=writer,
            decision_api_key='synthetic-not-secret', writer_api_key='synthetic-not-secret'))
        followup = request.model_copy(update={'turn_id': str(uuid4()),
            'message': 'Use our conversation only. Suggest one fictional harbor name.'})
        continued = client.post('/api/live/agent/turn', json=followup.model_dump(mode='json', by_alias=True))
        assert continued.status_code == 200, continued.text
        assert continued.json()['answer']['text'] == 'Lantern Quay.'
        assert len(writer.calls) == 1
        history = client.get('/api/live/agent/worlds/' + a.world_id + '/conversation').json()
        assert [row['assistant_text'] for row in history['turns']] == [GRAPH_NEED_CLARIFICATION_QUESTION, 'Lantern Quay.']
        assert any(GRAPH_NEED_CLARIFICATION_QUESTION in json.dumps(call) for call in choices.calls)
    assert len(calls) == 2
