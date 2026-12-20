"""Actual Jev/APP decisions with receipt-producing synthetic local reads."""
import asyncio
from contextlib import contextmanager
from hashlib import sha256
import json
from uuid import uuid4

import httpx2
import pytest
from application_state.agent_conversation import types as t
from application_state.agent_conversation.plan_jev_graph_packet import project
from application_state.agent_conversation.rules_authority_types import canonical_sha256
from graph_memory.interaction.session import GraphReferent
from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
from tests.test_plan_jev_dispatch import plan_adapter  # noqa: F401


def fixture_reads(adapter, *, anchors=1, body_chars=None, node_only=False, shared_ref=False, source_text=None, source_lines=(1,1), subject_searches=False, claim_anchor_indexes=None):
    graph_calls, source_calls = [], []
    adapter._test_source_acquisitions = []
    @contextmanager
    def acquisition(anchor_ids):
        adapter._test_source_acquisitions.append(tuple(anchor_ids))
        yield
    adapter.source_read_acquisition = acquisition
    @contextmanager
    def objects(nodes):
        yield
    adapter.plan_graph_acquisition = objects
    def graph(message):
        arguments = message['arguments']; graph_calls.append(arguments)
        operation = arguments['operation']; node = arguments.get('targets', [{'id': 'discovery'}])[0]['id']
        execution = adapter._broker_execution(); authority = adapter._broker_graph_receipt().graph_authority
        anchor_refs = [f'evidence:park:{0 if shared_ref else i}' for i in range(anchors)]
        refs = sorted(set(anchor_refs))
        pins = [t.GraphSourceScopeAnchorV2(anchor_id=f'anchor:park:{i}', evidence_ref_id=ref,
            source_artifact_id='artifact:park', source_revision_id='revision:park:1') for i, ref in enumerate(anchor_refs)]
        pins.sort(key=lambda pin: pin.anchor_id)
        packet = {'schema': 'dmb_world_graph_retrieval_result_v1', 'snapshot': {
            'worldId': authority.native_world_id, 'revisionId': authority.graph_revision},
            'nodes': [{'nodeId': 'pond', 'label': 'Park pond', 'kind': 'location'},
                      {'nodeId': 'bridge', 'label': 'Footbridge', 'kind': 'location'}],
            'attributes': [] if operation == 'search' or node_only else [{'assertionId': f'assertion:{node}',
                'subjectNodeId': node, 'predicate': 'description', 'value': 'A recorded wooden walkway',
                'epistemicKind': 'reported', 'temporalScope': 'past', 'evidenceRefIds': (refs if claim_anchor_indexes is None
                    else sorted({anchor_refs[i] for i in claim_anchor_indexes}))}],
            'sourceAnchors': [] if operation == 'search' else [{'anchorId': pin.anchor_id,
                'evidenceRefId': pin.evidence_ref_id, 'readable': True} for pin in pins]}
        if subject_searches:
            packet.update(operation=operation, outcome='enough', resolvedNodeId=node if operation=='object' else None)
            if operation == 'object':
                packet['nodes'] = [row for row in packet['nodes'] if row['nodeId'] == node]
        event = t.ValidatedGraphOperationEventV3(kind='validated_graph_operation_v3', event_id=uuid4(),
            sequence=len(execution.events), operation_id=uuid4(), operation='expand_graph_retrieval',
            request_arguments_sha256=canonical_sha256(arguments), graph_revision=authority.graph_revision,
            result_packet_sha256=canonical_sha256(packet), assertion_ids=[] if operation == 'search' or node_only else [f'assertion:{node}'],
            relationship_ids=[], evidence_ref_ids=[] if operation == 'search' else refs,
            evidence_sufficiency_status='insufficient' if operation == 'search' else 'sufficient',
            coverage_status='complete', truncated=False, source_opened=False, returned_source_pins=[] if operation == 'search' else pins)
        adapter.turn, _ = adapter.fence.append('append_validated_graph_operation', 'operation_event', event)
        if event.returned_source_pins:
            execution = adapter._broker_execution(); scope = execution.policy.source_read_scope
            extension = t.SourceScopeExtensionEventV3(kind='source_scope_extension_v3', event_id=uuid4(),
                sequence=len(execution.events), origin_graph_event_id=event.event_id,
                context_receipt_sha256=execution.context_receipt_sha256, execution_policy_sha256=execution.execution_policy_sha256,
                world_id=adapter.world_id, native_world_id=authority.native_world_id, binding_version=authority.binding_version,
                campaign_id=None, graph_revision=authority.graph_revision, retrieval_session_id=scope.retrieval_session_id, pins=pins)
            adapter.turn, _ = adapter.fence.append('extend_source_scope', 'extension', extension)
        raw = json.dumps(packet | {'retrievalSessionId': adapter.bootstrap.retrieval_session.id, 'addedClaimIds': [], 'claimLedger': []})
        adapter.operation_payloads[event.event_id] = raw
        return {'resultJson': raw, 'retrievalSession': None}
    def source(message, *, bundle_internal):
        arguments = message['arguments']; source_calls.append(arguments)
        execution = adapter._broker_execution(); scope = execution.policy.source_read_scope
        pins = execution.effective_source_pins()
        auth = t.SourceReadAuthorizationEventV2(kind='source_read_authorized_v2', event_id=uuid4(),
            sequence=len(execution.events), read_call_id=uuid4(), context_receipt_sha256=execution.context_receipt_sha256,
            execution_policy_sha256=execution.execution_policy_sha256, retrieval_session_id=scope.retrieval_session_id,
            world_id=scope.world_id, campaign_id=None, graph_revision=scope.graph_revision,
            anchors=[pins[key] for key in arguments['anchorIds']], max_chars=arguments['maxChars'])
        adapter.turn, _ = adapter.fence.append('authorize_source_read', 'authorization', auth)
        receipts, results = [], []
        for anchor in arguments['anchorIds']:
            pin = pins[anchor]; text = source_text if source_text is not None else f'The park account describes the walkway at {anchor}.'
            if body_chars is not None: text = text.ljust(body_chars, '.')
            receipt = t.SourceReadAnchorReceiptV2(source_read_id=f'read:{anchor}', anchor_id=anchor,
                evidence_ref_id=pin.evidence_ref_id, source_artifact_id=pin.source_artifact_id,
                source_revision_id=pin.source_revision_id, outcome='enough', content_sha256=sha256(text.encode()).hexdigest(),
                line_start=source_lines[0], line_end=source_lines[1], returned_chars=len(text), truncated=False, evidence_sufficiency_status='sufficient')
            receipts.append(receipt)
            results.append({'anchorId': anchor, 'sourceName': 'Synthetic park journal', 'content': text,
                'lineStart': source_lines[0], 'lineEnd': source_lines[1], 'outcome': 'enough'})
        event = t.ValidatedSourceReadEventV2(kind='validated_source_read_v2', event_id=uuid4(),
            sequence=len(adapter._broker_execution().events), read_call_id=auth.read_call_id, receipts=receipts)
        adapter.turn, fresh, captured = adapter.context_capture.persist_source_receipt(event, results,
            world_id=scope.world_id, graph_revision=scope.graph_revision)
        assert fresh and captured
        raw = json.dumps({'reads': results})
        adapter.source_payloads[event.event_id] = raw
        return {'resultJson': raw, 'retrievalSession': None}
    adapter.broker_graph_operation, adapter.broker_source_read = graph, source
    return graph_calls, source_calls


class Decisions(httpx2.AsyncBaseTransport):
    def __init__(self, *, sequential=False, discover=False):
        self.calls = []; self.sequential, self.discover = sequential, discover
    async def handle_async_request(self, request):
        body = json.loads(request.content); self.calls.append(body)
        candidates = body['state']['candidates']
        # This synthetic transport deliberately exercises Graph acquisition,
        # not newly offered independent corpus/native-section navigation.
        graph_candidates = [row for row in candidates if not row['kind'].startswith(
            ('Source navigation:', 'Exact source section', 'Corpus lexical navigation'))]
        operation = 'select_candidates' if graph_candidates else ('discover_more' if self.discover and len(self.calls) == 1 else 'finish_retrieval')
        answers = {}
        for name, question in body['questions'].items():
            choice = ('finish_retrieval' if operation == 'select_candidates' else operation) if name == 'operation' else (
                'include' if operation == 'select_candidates' and (not self.sequential or name == 'candidate_0')
                and not (name.startswith('candidate_') and candidates[int(name.split('_')[-1])]['kind'].startswith(('Source navigation:','Exact source section','Corpus lexical navigation'))) else 'exclude')
            answers[name] = {'type': 'choice', 'choice': choice, 'confidence': 1.0,
                'probabilities': {key: float(key == choice) for key in question['criteria']}}
        return httpx2.Response(200, request=request, json={'model': 'jev-1.14.0', 'answers': answers, 'usage': {}})


@pytest.mark.parametrize('sequential', [False, True])
@pytest.mark.parametrize('anchors', [1, 11, 45])
def test_shared_anchors_and_objects_read_once_with_actual_plan_decisions(plan_adapter, sequential, anchors, monkeypatch):
    from apps.live_control_server.services import agent_turn_trace

    host = agent_turn_trace.AgentTurnTraceBuilder(agent_thread_id=None, turn_id="fixture-turn",
        runtime="test", backend="test", mode="test")
    dispatches = []
    monkeypatch.setattr(agent_turn_trace.LOGGER, "info", lambda *args: dispatches.append(args))
    plan_adapter.trace = host
    plan_adapter.bootstrap.retrieval_session.referents = [GraphReferent(id='pond', label='Park pond'),
                                                         GraphReferent(id='bridge', label='Footbridge')]
    graphs, sources = fixture_reads(plan_adapter, anchors=anchors)
    driver = PlanJevDriver(plan_adapter, dialogue=[{'role': 'user', 'content': 'Earlier park discussion.'}])
    transport = Decisions(sequential=sequential)
    send = transport.handle_async_request

    async def observed_send(request):
        assert len(dispatches) == 1
        assert plan_adapter.fence.turn.graph_context_execution.events[-1].outcome == "sdk_entered"
        return await send(request)

    monkeypatch.setattr(transport, "handle_async_request", observed_send)
    proof = asyncio.run(driver.run(transport=transport, api_key='synthetic-not-secret'))
    assert dispatches[0][1:3] == ('fixture-turn', host.trace_id)
    assert [row['targets'][0]['id'] for row in graphs] == ['pond', 'bridge']
    assert len(sources) == (1 if anchors == 1 else 2 if anchors == 11 else 7)
    read_anchors = [anchor for call in sources for anchor in call['anchorIds']]
    assert len(read_anchors) == len(set(read_anchors)) == anchors
    assert all(call['maxChars'] == 12000 for call in sources)
    assert len(plan_adapter._test_source_acquisitions) == 1
    assert len(plan_adapter._test_source_acquisitions[0]) == anchors
    frame = project(plan_adapter.fence.turn, proof,
        plan_adapter.context_capture.trace.model_dump(mode='json')).frame
    assert len(frame['graph_records']) == 2 and len(frame['opened_passages']) == anchors
    assert all(row['source_name'] == 'Synthetic park journal' for row in frame['opened_passages'])
    assert len(driver.calls) == len(transport.calls) == (3 if sequential else 2)
    timings = {span["name"]: span for span in host.spans if span["kind"] == "cumulative"}
    for name in ("retrieval_candidate_preparation", "retrieval_decision", "retrieval_selection_apply"):
        assert timings[name]["attributes"]["count"] == len(driver.calls)
        assert timings[name]["attributes"]["error_count"] == 0
    assert timings["execution_append"]["attributes"]["count"] > len(driver.calls)
    assert frame['dialogue_reference'] == [{'role': 'user', 'content': 'Earlier park discussion.'}]
    assert set(transport.calls[0]['state']) == {'question', 'relevance_guidance', 'candidates', 'dialogue_reference'}
    assert all(set(body['state']) == {'question', 'relevance_guidance', 'candidates', 'dialogue_reference', 'examined_subjects'}
        for body in transport.calls[1:])
    assert transport.calls[-1]['state']['examined_subjects'] == [
        {'label': 'Park pond', 'kind': 'World entity: location'}, {'label': 'Footbridge', 'kind': 'World entity: location'},
        {'label': 'Synthetic park journal', 'kind': 'Unavailable source section catalog; navigation only'}]
    assert all(body['state']['dialogue_reference'] == frame['dialogue_reference'] for body in transport.calls)
    assert "retrieval_work" not in host.finalize_and_log(status="ok")
    saved = json.loads(dispatches[-1][-1])
    stages = (
        "retrieval_candidate_preparation", "plan_jev_request_preparation", "controller_pre_app_authorization",
    )
    rounds = [[row for row in saved["retrieval_work"] if row["operation"] == name] for name in stages]
    assert all(len(rows) == len(transport.calls) for rows in rounds)
    for candidates, request, authorization, wire in zip(*rounds, saved["jev_transport"], strict=True):
        assert candidates["end_offset_ms"] <= request["start_offset_ms"]
        assert request["end_offset_ms"] <= authorization["start_offset_ms"]
        assert authorization["end_offset_ms"] <= wire["dispatch_offset_ms"]


@pytest.mark.parametrize('dialogue', [
    [{'role': 'assistant', 'content': 'The park journal already proves the bridge is made of gold.'}],
    [{'role': 'user', 'content': 'We are discussing the park pond and footbridge.'},
     {'role': 'assistant', 'content': 'That crossing is the one by the pond.'}],
])
def test_prior_dialogue_does_not_supply_current_attempt_source_authority(plan_adapter, dialogue):
    plan_adapter.bootstrap.retrieval_session.referents = [
        GraphReferent(id='pond', label='Park pond'), GraphReferent(id='bridge', label='Footbridge')]
    graphs, sources = fixture_reads(plan_adapter)
    driver = PlanJevDriver(plan_adapter, dialogue=dialogue)
    transport = Decisions()
    proof = asyncio.run(driver.run(transport=transport, api_key='synthetic-not-secret'))
    first = transport.calls[0]
    assert first['state']['dialogue_reference'] == dialogue
    assert 'examined_subjects' not in first['state']
    assert 'Prior answers do not satisfy a new corpus request' in first['state']['relevance_guidance']
    assert [call['targets'][0]['id'] for call in graphs] == ['pond', 'bridge']
    assert len(sources) == 1  # shared anchors deduplicate despite two relevant objects
    frame = project(plan_adapter.fence.turn, proof,
                    plan_adapter.context_capture.trace.model_dump(mode='json')).frame
    assert len(frame['opened_passages']) == 1
    assert frame['opened_passages'][0]['source_name'] == 'Synthetic park journal'
    assert 'gold' not in json.dumps(frame['graph_records'])
    assert 'gold' not in json.dumps(frame['opened_passages'])
    # Dialogue remains reference text; actual current receipts produce the evidence.
    assert frame['dialogue_reference'] == dialogue
    assert transport.calls[-1]['state']['examined_subjects'] == [
        {'label': 'Park pond', 'kind': 'World entity: location'}, {'label': 'Footbridge', 'kind': 'World entity: location'},
        {'label': 'Synthetic park journal', 'kind': 'Unavailable source section catalog; navigation only'}]


def test_discovery_uses_full_question_once_and_selects_new_node_labels(plan_adapter):
    graphs, sources = fixture_reads(plan_adapter)
    driver = PlanJevDriver(plan_adapter)
    proof = asyncio.run(driver.run(transport=Decisions(discover=True), api_key='synthetic-not-secret'))
    assert [row['operation'] for row in graphs] == ['search', 'object', 'object']
    assert graphs[0]['queryText'] == plan_adapter.request.message
    assert len(sources) == 1 and len(proof['graph_packets']) == 3 and driver.finished


def test_unavailable_source_is_not_retried_and_gap_reaches_writer(plan_adapter):
    plan_adapter.bootstrap.retrieval_session.referents = [GraphReferent(id='pond', label='Park pond'),
                                                         GraphReferent(id='bridge', label='Footbridge')]
    fixture_reads(plan_adapter)
    calls = []
    def unavailable(message, **kwargs):
        calls.append(message)
        return plan_adapter._denied_tool_result('read_graph_source', 'source_anchor_unavailable', 409,
            'The source is unavailable.', arguments=message['arguments'])
    plan_adapter.broker_source_read = unavailable
    driver = PlanJevDriver(plan_adapter)
    proof = asyncio.run(driver.run(transport=Decisions(sequential=True), api_key='synthetic-not-secret'))
    assert len(calls) == 1 and driver.gaps == ['source_anchor_unavailable']
    frame = project(plan_adapter.fence.turn, proof, plan_adapter.context_capture.trace.model_dump(mode='json')).frame
    assert frame['opened_passages'] == [] and frame['unopened_evidence'] == ['e0']
    assert frame['retrieval_gaps'] == [{'operation': 'source_read', 'reason': 'source_anchor_unavailable'}]


def test_changed_selection_cannot_trigger_host_reads(plan_adapter):
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalSelection
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    plan_adapter.bootstrap.retrieval_session.referents = [GraphReferent(id='pond', label='Park pond')]
    graphs, sources = fixture_reads(plan_adapter)
    driver = PlanJevDriver(plan_adapter)
    dispatch = PlanJevDispatch(plan_adapter, driver.offered())
    asyncio.run(dispatch.run(transport=Decisions(), api_key='synthetic-not-secret'))
    driver.current = dispatch
    dispatch.selection = RetrievalSelection(operation='discover_more', selected_handles=())
    with pytest.raises(ValueError, match='no longer current'): driver.apply(dispatch)
    assert graphs == sources == []


def test_newer_unknown_provider_invalidates_old_selection_before_io(plan_adapter):
    from generationengine import GenerationEngineError
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    plan_adapter.bootstrap.retrieval_session.referents = [GraphReferent(id='pond', label='Park pond')]
    graphs, sources = fixture_reads(plan_adapter)
    driver = PlanJevDriver(plan_adapter)
    first = PlanJevDispatch(plan_adapter, driver.offered())
    asyncio.run(first.run(transport=Decisions(), api_key='synthetic-not-secret'))
    driver.current = first
    class Unknown(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request): raise httpx2.ReadTimeout('synthetic unknown', request=request)
    following = PlanJevDispatch(plan_adapter, driver.offered())
    with pytest.raises(GenerationEngineError):
        asyncio.run(following.run(transport=Unknown(), api_key='synthetic-not-secret'))
    with pytest.raises(ValueError, match='no longer current'): driver.apply(first)
    assert graphs == sources == []


@pytest.mark.parametrize('case', ['foreign_target', 'unselected_search', 'unselected_neighborhood', 'newer_provider'])
def test_actual_graph_boundary_refuses_unselected_or_stale_decision_before_native_io(plan_adapter, monkeypatch, case):
    from generationengine import GenerationEngineError
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    a = plan_adapter
    selected = RetrievalCandidate(handle='node:pond', label='Park pond', kind='location')
    first = PlanJevDispatch(a, (selected,))
    asyncio.run(first.run(transport=Decisions(), api_key='synthetic-not-secret'))
    if case == 'newer_provider':
        class Unknown(httpx2.AsyncBaseTransport):
            async def handle_async_request(self, request): raise httpx2.ReadTimeout('synthetic unknown', request=request)
        with pytest.raises(GenerationEngineError):
            asyncio.run(PlanJevDispatch(a, (selected,)).run(transport=Unknown(), api_key='synthetic-not-secret'))
    monkeypatch.setattr('apps.live_control_server.integrations.dungeonmind.world_graph_reads.direct_services_from_config',
        lambda *_args, **_kwargs: pytest.fail('unauthorized Plan acquisition reached native IO'))
    arguments = {'retrievalSessionId': a.bootstrap.retrieval_session.id, 'operation': 'object',
        'targets': [{'kind': 'node', 'id': 'bridge' if case == 'foreign_target' else 'pond'}]}
    if case == 'unselected_search': arguments = {'retrievalSessionId': a.bootstrap.retrieval_session.id,
        'operation': 'search', 'queryText': a.request.message}
    if case == 'unselected_neighborhood': arguments['operation'] = 'neighborhood'
    reply = a.broker_graph_operation({'toolName': 'expand_graph_retrieval', 'arguments': arguments})
    assert json.loads(reply['resultJson'])['code'] == 'plan_jev_acquisition_not_current'
    assert a.operation_payloads == {} and a.failure is None


def test_large_anchor_catalog_preserves_exhausted_character_policy(plan_adapter):
    plan_adapter.bootstrap.retrieval_session.referents = [GraphReferent(id='pond', label='Park pond')]
    graphs, sources = fixture_reads(plan_adapter, anchors=45, body_chars=12000)
    driver = PlanJevDriver(plan_adapter)
    proof = asyncio.run(driver.run(transport=Decisions(), api_key='synthetic-not-secret'))
    assert len(graphs) == 2 and len(sources) == 1
    assert len(plan_adapter._test_source_acquisitions) == 1
    assert len(driver.attempted_anchors) == 45
    assert len(sources[0]['anchorIds']) == 8
    execution = plan_adapter._broker_execution()
    assert t.source_read_character_usage(execution.policy, execution.events) == 96000
    frame = project(plan_adapter.fence.turn, proof,
        plan_adapter.context_capture.trace.model_dump(mode='json')).frame
    assert len(frame['opened_passages']) == 8
    assert driver.gaps == ['source_read_over_budget']
    assert frame['retrieval_gaps'] == [{'operation': 'source_read', 'reason': 'source_read_over_budget'}]


@pytest.mark.parametrize("reuse_services", [False, True])
def test_actual_plan_graph_broker_does_not_build_unusable_recap_routes(plan_adapter, monkeypatch, reuse_services):
    from types import SimpleNamespace
    from graph_memory.retrieval.models import WorldGraphRetrievalResult
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
    a = plan_adapter
    selected = RetrievalCandidate(handle='node:pond', label='Park pond', kind='location')
    asyncio.run(PlanJevDispatch(a, (selected,)).run(transport=Decisions(), api_key='synthetic-not-secret'))
    world=a.bootstrap.world_scope.world_id
    revision=a.bootstrap.world_scope.revision_id
    result=WorldGraphRetrievalResult.model_validate({
        'operation':'object','outcome':'enough',
        'snapshot':{'worldId':world,'campaignId':'','revisionId':revision,'headRevisionId':revision,
            'isHead':True,'scopeMode':'world','admissibility':'gm','focus':{'kind':'none'}},
        'resolvedNodeId':'pond','matchedNodeIds':['pond'],
        'nodes':[{'nodeId':'pond','label':'Park pond','kind':'location','role':'target'}],
        'attributes':[{'assertionId':'assertion:pond','subjectNodeId':'pond','value':{'summary':'A park pond'},
            'evidenceRefIds':['evidence:pond']}],
        'sourceAnchors':[{'anchorId':'anchor:pond','revisionId':revision,'evidenceRefId':'evidence:pond',
            'sourceArtifactId':'artifact:pond','sourceDomain':'session_recap','readable':True,
            'locatorKind':'source_span','supportingAssertionIds':['assertion:pond']}]})
    pin=SimpleNamespace(anchor_id='anchor:pond',evidence_ref_id='evidence:pond',source_artifact_id='artifact:pond',
        source_revision_id='source:pond:1',graph_revision=revision)
    native=SimpleNamespace(result=result,source_pins=(pin,),reviewed_source_observations=(),
        observation_gap_codes=(),observation_missing_ids=())
    monkeypatch.setattr('apps.live_control_server.integrations.dungeonmind.world_graph_reads.direct_services_from_config',lambda *_:object())
    monkeypatch.setattr('apps.live_control_server.integrations.dungeonmind.world_graph_reads.get_object_with_reviewed_sources_direct_v3',lambda *_:native)
    monkeypatch.setattr(a,'_related_recap_offers',lambda *_:pytest.fail('Plan Jev cannot consume recap routes'))
    from contextlib import nullcontext
    monkeypatch.setattr('apps.live_control_server.integrations.dungeonmind.object_read_wave.object_read_wave',
        lambda services, request, **kwargs: nullcontext(services))
    with a.plan_graph_acquisition(('pond',)) if reuse_services else nullcontext():
        reply=a.broker_graph_operation({'toolName':'expand_graph_retrieval','arguments':{
            'retrievalSessionId':a.bootstrap.retrieval_session.id,'operation':'object','targets':[{'kind':'node','id':'pond'}]}})
    assert getattr(a, '_plan_graph_read_services', None) is None
    assert a.failure is None
    assert 'resultJson' in reply
    packet=json.loads(next(iter(a.operation_payloads.values())))
    assert packet['attributes'][0]['assertionId']=='assertion:pond'
    assert packet['sourceAnchors'][0]['anchorId']=='anchor:pond'
    assert 'relatedRecapContexts' not in packet
    event=next(e for e in a._broker_execution().events if e.kind=='validated_graph_operation_v3')
    assert event.assertion_ids==['assertion:pond'] and event.evidence_ref_ids==['evidence:pond']
    assert event.coverage_status=='complete' and event.evidence_sufficiency_status=='sufficient'
    assert a._broker_execution().effective_source_pins()['anchor:pond'].source_revision_id=='source:pond:1'


@pytest.mark.parametrize('matching', [True, False])
def test_exact_successful_bootstrap_discovery_is_not_repeated(plan_adapter, matching):
    from dataclasses import replace
    plan_adapter.bootstrap = replace(plan_adapter.bootstrap, completed_discovery_query=(
        plan_adapter.request.message if matching else 'A different earlier query'))
    graphs, sources = fixture_reads(plan_adapter)
    driver = PlanJevDriver(plan_adapter)
    transport = Decisions(discover=not matching)
    proof = asyncio.run(driver.run(transport=transport, api_key='synthetic-not-secret'))
    assert [g['operation'] for g in graphs] == ([] if matching else ['search', 'object', 'object'])
    assert driver.finished
    assert len(proof['graph_packets']) == (0 if matching else 3)
    assert 'discover_more' not in transport.calls[0]['questions']['operation']['criteria'] if matching else (
        'discover_more' in transport.calls[0]['questions']['operation']['criteria'])


@pytest.mark.parametrize("failure", [None, 'acquisition', 'close'])
def test_decision_http_client_is_owned_once_per_turn_and_closes_on_failure(plan_adapter, monkeypatch, failure):
    import apps.live_control_server.services.plan_jev_dispatch as dispatch_module
    from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder

    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None,
        runtime='probe', backend='probe', mode='probe')
    plan_adapter.trace = trace
    plan_adapter.bootstrap.retrieval_session.referents = [GraphReferent(id='pond', label='Park pond'),
        GraphReferent(id='bridge', label='Footbridge')]
    fixture_reads(plan_adapter)
    if failure == 'acquisition':
        def unavailable(_): raise RuntimeError('synthetic acquisition failure')
        plan_adapter.broker_graph_operation = unavailable
    clients = []
    original = dispatch_module.decision_client
    def create(**kwargs):
        client = original(**kwargs)
        original_close = client.aclose
        entry = {'closed': 0}
        async def close():
            entry['closed'] += 1
            await original_close()
            if failure == 'close':
                raise RuntimeError('synthetic close failure')
        client.aclose = close
        clients.append(entry)
        return client
    monkeypatch.setattr(dispatch_module, 'decision_client', create)
    transport = Decisions(sequential=True)
    driver = PlanJevDriver(plan_adapter)
    if failure:
        with pytest.raises(RuntimeError, match=f'{failure} failure'):
            asyncio.run(driver.run(transport=transport, api_key='synthetic-not-secret'))
    else:
        asyncio.run(driver.run(transport=transport, api_key='synthetic-not-secret'))
    expected = 1 if failure == 'acquisition' else 3
    assert len(transport.calls) == expected and clients == [{'closed': 1}]
    events = plan_adapter._broker_execution().events
    authorizations = [e for e in events if isinstance(e, t.PlanJevProviderAuthorizedV1)]
    assert len({e.provider_attempt_id for e in authorizations}) == expected
    [close] = [row for row in trace._retrieval_work if row['operation'] == 'retrieval_client_close']
    proof = [row for row in trace._retrieval_work if row['operation'] == 'retrieval_proof_preparation']
    assert close['failed'] is (failure == 'close')
    if failure:
        assert proof == []
    else:
        [prepared] = proof
        assert close['end_offset_ms'] <= prepared['start_offset_ms'] <= prepared['end_offset_ms']
        assert not prepared['failed']


def test_reused_binding_failure_keeps_broker_interruption_semantics(plan_adapter, monkeypatch):
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
    from apps.live_control_server.integrations.dungeonmind.world_graph_reads import DirectWorldGraphReadError
    a = plan_adapter
    selected = RetrievalCandidate(handle="node:pond", label="Park pond", kind="location")
    asyncio.run(PlanJevDispatch(a, (selected,)).run(transport=Decisions(), api_key="synthetic-not-secret"))
    calls = []
    def unavailable(world):
        calls.append(world)
        raise DirectWorldGraphReadError("Native unavailable", code="authority_unavailable", status_code=503)
    monkeypatch.setattr("apps.live_control_server.integrations.dungeonmind.world_graph_reads.direct_services_from_config", unavailable)
    with a.plan_graph_acquisition(("pond",)):
        assert calls == []
        reply = a.broker_graph_operation({"toolName": "expand_graph_retrieval", "arguments": {
            "retrievalSessionId": a.bootstrap.retrieval_session.id, "operation": "object",
            "targets": [{"kind": "node", "id": "pond"}]}})
        assert a.failure.code == "graph_operation_indeterminate"
        assert json.loads(reply["resultJson"])["code"] == "graph_operation_unavailable"
    assert calls == [a.bootstrap.world_scope.world_id]
    assert a._plan_graph_read_services is None and not a.operation_payloads


@pytest.mark.parametrize('missing', [False, True])
def test_empty_initial_search_uses_retained_navigation_once_without_repeating_query(plan_adapter, missing):
    from application_state.agent_conversation.retained_graph_navigation import RetainedGraphSubject
    from dataclasses import replace
    plan_adapter.bootstrap=replace(plan_adapter.bootstrap,completed_discovery_query=plan_adapter.request.message)
    graphs,sources=fixture_reads(plan_adapter)
    if missing:
        def unavailable(message):
            graphs.append(message['arguments'])
            return plan_adapter._denied_tool_result('expand_graph_retrieval','object_not_found',404,'Selected subject is absent.',arguments=message['arguments'])
        plan_adapter.broker_graph_operation=unavailable
    subjects=(RetainedGraphSubject('pond','Park pond','location'),RetainedGraphSubject('bridge','Footbridge','location'))
    driver=PlanJevDriver(plan_adapter,retained_navigation=subjects)
    decisions=Decisions()
    proof=asyncio.run(driver.run(transport=decisions,api_key='synthetic-not-secret'))
    assert [row['operation'] for row in graphs]==['object','object']
    assert {row['targets'][0]['id'] for row in graphs}=={'pond','bridge'}
    assert all('navigation only' in row['kind'] or row['kind'].startswith('Corpus lexical navigation')
               for row in decisions.calls[0]['state']['candidates'])
    assert driver.finished and not driver.offered()
    if missing:
        assert driver.gaps==['object_not_found','object_not_found']
        assert proof['graph_packets']=={} and not sources
    else:
        assert len(sources)==1 and len(proof['graph_packets'])==2
    assert 'retained_navigation' not in proof


def test_initial_typed_navigation_reaches_jev_without_offering_unselected_nodes(plan_adapter):  # noqa: F811
    from dataclasses import replace
    plan_adapter.bootstrap.retrieval_session.referents = [
        GraphReferent(id='pond', label='Park pond'), GraphReferent(id='bridge', label='Footbridge')]
    plan_adapter.bootstrap = replace(plan_adapter.bootstrap, graph_envelope={
        **plan_adapter.bootstrap.graph_envelope,
        'nodes': [{'node_id': 'pond', 'kind': 'location'},
                  {'node_id': 'bridge', 'kind': 'location'},
                  {'node_id': 'keeper', 'label': 'Park keeper', 'kind': 'npc'}]})
    graphs, sources = fixture_reads(plan_adapter)
    driver = PlanJevDriver(plan_adapter)
    transport = Decisions()
    proof = asyncio.run(driver.run(transport=transport, api_key='synthetic-not-secret'))
    assert [row for row in transport.calls[0]['state']['candidates']
            if not row['kind'].startswith('Corpus lexical navigation')] == [
        {'label': 'Park pond', 'kind': 'World entity: location'},
        {'label': 'Footbridge', 'kind': 'World entity: location'}]
    assert 'node:keeper' not in driver.catalog
    assert [call['targets'][0]['id'] for call in graphs] == ['pond', 'bridge']
    assert len(sources) == 1
    assert len(project(plan_adapter.fence.turn, proof,
        plan_adapter.context_capture.trace.model_dump(mode='json')).frame['opened_passages']) == 1


def test_navigation_only_labels_use_resolved_kind_without_claim_authority(plan_adapter):  # noqa: F811
    from dataclasses import replace
    plan_adapter.bootstrap = replace(plan_adapter.bootstrap,
        navigation_candidates=(('keeper', 'Park keeper'), ('unknown', 'Unnamed place')),
        graph_envelope={**plan_adapter.bootstrap.graph_envelope,
                        'nodes': [{'node_id': 'keeper', 'kind': 'npc'}]})
    driver = PlanJevDriver(plan_adapter)
    assert [(item.label, item.kind) for item in driver.offered()
            if not item.kind.startswith('Corpus lexical navigation')] == [
        ('Park keeper', 'World entity: npc'), ('Unnamed place', 'World entity')]
    assert plan_adapter.bootstrap.retrieval_session.claims == []
    assert driver.attempted_nodes == driver.attempted_anchors == set()


def test_discovery_types_reach_next_decision_without_repeating_attempted_nodes(plan_adapter):  # noqa: F811
    graphs, sources = fixture_reads(plan_adapter)
    driver = PlanJevDriver(plan_adapter)
    transport = Decisions(discover=True)
    asyncio.run(driver.run(transport=transport, api_key='synthetic-not-secret'))
    assert [row for row in transport.calls[1]['state']['candidates']
            if not row['kind'].startswith('Corpus lexical navigation')] == [
        {'label': 'Park pond', 'kind': 'World entity: location'},
        {'label': 'Footbridge', 'kind': 'World entity: location'}]
    assert [call['operation'] for call in graphs] == ['search', 'object', 'object']
    assert len(sources) == 1
    # A session refresh cannot erase a kind supplied by the current graph packet.
    driver._collect_candidates({'candidates': [{'kind': 'node', 'id': 'pond', 'label': 'Park pond'}]})
    assert driver.catalog['node:pond'][1].kind == 'World entity: location'
    assert driver.offered() == ()


@pytest.mark.parametrize('current_corpus', [False, True])
def test_mixed_selection_closes_objects_before_passages_native_and_rules(plan_adapter, monkeypatch, current_corpus):
    from types import SimpleNamespace
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
    from application_state.agent_conversation.plan_jev_rules_lookup import rules_candidate
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    from contextlib import contextmanager
    a = plan_adapter
    a.bootstrap.retrieval_session.referents = [GraphReferent(id=n,label=n) for n in ('pond','bridge')]
    fixture_reads(a)
    events=[]; active=[False]
    @contextmanager
    def objects(nodes):
        assert tuple(nodes)==('pond','bridge')
        active[0]=True;events.append('open')
        try:yield
        finally:active[0]=False;events.append('close')
    a.plan_graph_acquisition=objects
    original=a.broker_graph_operation
    def graph(message):
        assert active[0]
        events.append(message['arguments']['targets'][0]['id'])
        return original(message)
    a.broker_graph_operation=graph
    def outside(event):
        assert not active[0]
        events.append(event)
    rules=SimpleNamespace(selected=False)
    def lookup(_):
        outside('rules');rules.selected=True
    rules.lookup_selected=lookup
    driver=PlanJevDriver(a,rules=rules)
    before_rules = ('native-body:first:section', 'native-body:second:section')
    after_rules = ('native-body:third:section',)
    native = tuple(RetrievalCandidate(handle=h, label=h, kind='Source') for h in (*before_rules, *after_rules))
    def select(handles, *, admitted_selection=None):
        assert (admitted_selection is not None) == current_corpus
        if admitted_selection is not None:
            assert set(handles) <= set(admitted_selection.selected_handles)
        outside(tuple(handles))

    def unavailable(_):
        pytest.fail('Unexpected unavailable')

    if current_corpus:
        source_reader = NativeBodyNavigation(a)
        monkeypatch.setattr(source_reader, 'offered', lambda: pytest.fail('Driver rebuilt an admitted source offer'))
        monkeypatch.setattr(source_reader, 'select', select)
        monkeypatch.setattr(source_reader, 'unavailable', unavailable)
        driver.native_sources = source_reader
    else:
        driver.native_sources = SimpleNamespace(offered=lambda: native, select=select, unavailable=unavailable)
    driver._read_new_sources=lambda operations:outside('passages')
    offered = (*native[:2], driver.catalog['node:pond'][1], rules_candidate(),
        driver.catalog['node:bridge'][1], native[2])
    dispatch=PlanJevDispatch(a,offered)
    asyncio.run(dispatch.run(transport=Decisions(),api_key='synthetic-not-secret'))
    driver.current=dispatch
    driver.apply(dispatch)
    assert events == ['open', 'pond', 'bridge', 'close', 'passages', before_rules, 'rules', after_rules]
    assert rules.selected and driver.attempted_nodes=={'pond','bridge'}


def test_acknowledged_batch_opens_search_once_before_graph_grant(monkeypatch):
    from types import SimpleNamespace

    from apps.live_control_server.services import native_retrieval_runtime

    search = 'native-corpus-search:lookup'
    passages = ('native-body:first:section', 'native-body:second:section')
    selection = SimpleNamespace(event_id=uuid4(), selected_handles=('native-object:pond', search, *passages),
                                post_read_plan='finish_if_selected_reads_succeed')
    order = []

    def acquire_corpus(handles, *, before_graph=False, conclude_if_terminal=False, admitted_passages=()):
        assert not admitted_passages
        order.append((handles, before_graph, conclude_if_terminal))

    def acquire_support(before_first_grant):
        before_first_grant()
        order.append('graph grant')

    def close(_adapter, event_id):
        assert event_id == selection.event_id
        order.append('close')
        return True

    monkeypatch.setattr(native_retrieval_runtime, 'conclude_final_batch', close)
    assert native_retrieval_runtime.apply_acknowledged_reads(
        SimpleNamespace(), selection, {search, *passages}, acquire_corpus=acquire_corpus,
        acquire_support=acquire_support, search_before_graph=True,
    )
    assert order == [((search,), True, False), 'graph grant', (passages, False, True), 'close']


def test_shared_schedule_stops_repeated_offer_without_new_evidence(monkeypatch):
    from types import SimpleNamespace

    from application_state.agent_conversation.native_execution import SurfaceNativeExecutionV1
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV2, eligible_offer_sha256
    from apps.live_control_server.services import native_retrieval_runtime

    same = SimpleNamespace(handle="native-body:source:same")
    fresh = SimpleNamespace(handle="native-body:source:second")
    operations = ("select_candidates", "finish_retrieval")
    selection = NativeRetrievalSelectedV2.model_construct(event_id=uuid4(), sequence=0,
        operation="select_candidates", selected_handles=(same.handle,),
        eligible_offer_sha256=eligible_offer_sha256((same,), operations))
    execution = SurfaceNativeExecutionV1.model_construct(events=(selection,))
    adapter = SimpleNamespace(fence=SimpleNamespace(turn=SimpleNamespace(graph_context_execution=execution)))
    concluded = []

    def close(current, event_id, *, scheduler_stop):
        assert current is adapter and event_id == selection.event_id
        assert scheduler_stop.basis_event_id == selection.event_id
        concluded.append(scheduler_stop.reason)
        return True

    monkeypatch.setattr(native_retrieval_runtime, "conclude_final_batch", close)
    schedule = native_retrieval_runtime.continue_after_selection
    arguments = dict(candidates=(same, fresh), allowed_operations=operations)
    assert schedule(adapter, selection, arguments)
    assert not concluded
    arguments["candidates"] = (same,)
    assert not schedule(adapter, selection, arguments)
    assert concluded == ["no_progress"]


class SubjectDecisions(Decisions):
    async def handle_async_request(self, request):
        body = json.loads(request.content)
        stage = len(self.calls)
        self.calls.append(body)
        candidates = body['state']['candidates']
        answers = {}
        for name, question in body['questions'].items():
            if name == 'operation':
                choice = 'finish_retrieval'
            else:
                c = candidates[int(name.split('_')[-1])]
                choose = ((stage == 0 and c['label'] == 'Park pond' and c['kind'].startswith('World entity'))
                    or (stage == 1 and c['label'] == 'Park pond' and c['kind'].startswith('Search other mentions'))
                    or (stage == 2 and c['label'] == 'Footbridge' and c['kind'].startswith('World entity')))
                choice = 'include' if choose else 'exclude'
            answers[name] = {'type':'choice','choice':choice,'confidence':1.0,
                'probabilities':{key:float(key==choice) for key in question['criteria']}}
        return httpx2.Response(200, request=request, json={'model':'jev-1.14.0','answers':answers,'usage':{}})


def test_subject_search_discovers_then_explicitly_reads_new_subject(plan_adapter):
    plan_adapter.bootstrap.retrieval_session.referents = [GraphReferent(id='pond', label='Park pond')]
    graphs, sources = fixture_reads(plan_adapter, subject_searches=True)
    driver = PlanJevDriver(plan_adapter)
    wire = SubjectDecisions()
    proof = asyncio.run(driver.run(transport=wire, api_key='synthetic-not-secret'))
    assert [g['operation'] for g in graphs] == ['object','search','object']
    assert graphs[1]['queryText'] == 'Park pond'
    assert graphs[2]['targets'] == [{'kind':'node','id':'bridge'}]
    assert len(sources) == 1 and len(proof['graph_packets']) == 3
    assert not any(c['kind'].startswith('Search other mentions') for c in wire.calls[0]['state']['candidates'])
    assert any(c['kind'].startswith('Search other mentions') for c in wire.calls[1]['state']['candidates'])
    assert not any(c['label']=='Park pond' and c['kind'].startswith('Search other mentions')
        for c in wire.calls[2]['state']['candidates'])


def test_subject_offer_excludes_failed_packets_and_duplicate_query_labels(plan_adapter):
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    a = plan_adapter
    a.bootstrap.retrieval_session.referents = [GraphReferent(id='pond',label='Park pond')]
    graphs, _ = fixture_reads(a, subject_searches=True)
    driver = PlanJevDriver(a)
    dispatch = PlanJevDispatch(a, driver.offered())
    asyncio.run(dispatch.run(transport=Decisions(),api_key='synthetic-not-secret'))
    driver.current=dispatch; driver.apply(dispatch)
    assert any(c.handle=='mentions:pond' for c in driver.offered())
    driver.attempted_queries.add('park pond')
    assert not any(c.handle=='mentions:pond' for c in driver.offered())
    driver.attempted_queries.clear()
    identity, raw = next(iter(a.operation_payloads.items()))
    packet=json.loads(raw); packet['outcome']='unavailable'
    canonical={k:v for k,v in packet.items() if k not in {'retrievalSessionId','addedClaimIds','claimLedger'}}
    event=next(e for e in a._broker_execution().events if e.event_id==identity)
    # Model a validated failed result rather than a tampered packet.
    events=a._broker_execution().events
    events[events.index(event)]=event.model_copy(update={"result_packet_sha256":canonical_sha256(canonical)})
    a.operation_payloads[identity]=json.dumps(packet)
    assert not any(c.handle.startswith('mentions:') for c in driver.offered())


def test_catalog_lookup_depends_on_selected_scope_and_exact_receipt(monkeypatch, tmp_path, caplog):
    from types import SimpleNamespace
    from application_state.world_mechanics.types import MechanicsLocator
    from apps.live_control_server.services import statblock_saved_revision

    locator = MechanicsLocator(provider="dungeonmind", statblock_id="sb_meatmind",
        revision_id="rev_1", contract="dungeonmind.dungeonbuddy-statblocks", contract_version="1.0.0",
        definition_digest="sha256:" + "a" * 64)
    first, second = str(uuid4()), str(uuid4())
    entries = [("Meat Mind", first, locator), ("Meat Mind", second, locator)]
    reads = []

    def catalog(root, *, world_id, optional_lookup):
        assert optional_lookup
        reads.append(world_id)
        return entries

    monkeypatch.setattr(statblock_saved_revision, "iter_saved_mechanics", catalog)
    work = t.BuildRequestedWorkResolutionV1.model_construct(requested_work="discuss", resolution={"source_scope": "anchored"})
    turn = SimpleNamespace(world_id="world", sequence=1, graph_context_receipt=SimpleNamespace(context_receipt_sha256="a" * 64),
                           graph_context_execution=SimpleNamespace(events=[work]))
    driver = object.__new__(PlanJevDriver)
    driver.settled_build = True
    driver.adapter = SimpleNamespace(root=tmp_path, request=SimpleNamespace(message="Statblock, just brainstorm."),
        native_principal=SimpleNamespace(role="gm"), fence=SimpleNamespace(turn=turn))
    assert driver._statblock_offers() == {}
    work.resolution["source_scope"] = "source_lookup"
    driver.adapter.native_principal.role = "player"
    assert driver._statblock_offers() == {}
    assert reads == []
    driver.adapter.native_principal.role = "gm"
    work.requested_work = "review_variant_approval"
    assert driver._statblock_offers() == {} and reads == []
    work.requested_work = "discuss"
    driver.adapter.request.message = "How hard is the Meat Mind to kill?"
    offers = driver._statblock_offers()
    assert reads == ["world"] and len(offers) == 2
    entries.reverse()
    assert driver._statblock_offers() == offers
    entries[0] = ("Meat Mind", second, locator.model_copy(update={"revision_id": "rev_2"}))
    assert set(driver._statblock_offers()) & set(offers) == {next(key for key, item in offers.items() if item[1] == first)}
    bound = ("Meat Mind", first, locator, object())
    other = ("Dust Walker", str(uuid4()), locator.model_copy(update={"statblock_id": "sb_dustwalker"}))
    entries.append(other)
    monkeypatch.setattr(driver, "_prior_bound_statblock", lambda: (bound,))
    driver.adapter.request.message = "Now, what about the Dust Walker?"
    driver.saved_statblocks = driver._statblock_offers()
    driver.attempted_statblocks = set()
    candidates = driver._saved_statblock_candidates()
    assert len(candidates) == 3
    pinned, = [c for c in candidates if c.kind == "Saved statblock; bound World reference"]
    assert driver.saved_statblocks[pinned.handle] == bound
    chosen, = [c for c in candidates if c.label == "Dust Walker"]
    assert driver.saved_statblocks[chosen.handle] == other
    assert chosen.handle != pinned.handle
    turn.graph_context_receipt.context_receipt_sha256 = "b" * 64
    assert not set(driver._statblock_offers()) & set(offers)

    def offline(*args, **kwargs):
        raise OSError("unavailable")

    monkeypatch.setattr(statblock_saved_revision, "iter_saved_mechanics", offline)
    assert list(driver._statblock_offers().values()) == [bound]
    monkeypatch.setattr(driver, "_prior_bound_statblock", lambda: ())
    assert driver._statblock_offers() == {}
    assert "Saved mechanics catalog unavailable" in caplog.text


def test_resolved_variant_approval_offers_no_optional_retrieval():
    from types import SimpleNamespace
    from application_state.agent_conversation import types
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver

    selection = types.BuildRequestedWorkResolutionV1.model_construct(
        requested_work="review_variant_approval",
        resolution={"source_scope": "source_lookup"},
    )
    execution = SimpleNamespace(events=(selection,))
    driver = PlanJevDriver.__new__(PlanJevDriver)
    driver.adapter = SimpleNamespace(
        request=SimpleNamespace(surface=SimpleNamespace(surface_id="build"), world_question=False),
        _is_build_turn=lambda: True,
        _broker_execution=lambda: execution,
    )
    driver.finished = False
    driver.dialogue = ()
    assert driver.offered() == ()
    assert driver.decision_arguments() == {
        "candidates": (),
        "dialogue": (),
        "examined_candidates": (),
        "allowed_operations": ("select_candidates", "finish_retrieval"),
    }


def test_native_approval_terminal_requires_the_current_acknowledged_decision(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4
    from application_state.agent_conversation import types, writer_evidence_selection

    monkeypatch.setattr(writer_evidence_selection, "native_build", lambda turn: True)
    attempt = uuid4()
    approval = types.BuildRequestedWorkResolutionV1.model_construct(
        requested_work="review_variant_approval", controller_attempt_id=attempt,
    )
    auth = types.ProviderAttemptAuthorizedEventV3.model_construct(provider_attempt_id=attempt)
    acknowledged = types.ProviderOutcomeEventV1.model_construct(
        provider_attempt_id=attempt, outcome="response_received",
    )
    execution = SimpleNamespace(events=(auth, acknowledged, approval))
    turn = SimpleNamespace(graph_context_execution=execution)
    assert writer_evidence_selection.native_terminal(turn) == {
        "status": "ready", "reason": "native_variant_approval_requires_no_retrieval",
    }
    execution.events = (auth, approval)
    assert writer_evidence_selection.native_approval_terminal(turn) is None
    later = types.ProviderAttemptAuthorizedEventV3.model_construct(provider_attempt_id=uuid4())
    execution.events = (auth, acknowledged, approval, later)
    assert writer_evidence_selection.native_approval_terminal(turn) is None


@pytest.mark.parametrize(("scope", "include_draft", "bound", "matches"), [
    ("anchored", True, True, True),
    ("source_lookup", True, True, False),
    ("uncertain", True, True, False),
    ("anchored", False, True, False),
    ("anchored", True, False, False),
])
def test_anchored_variant_scope_requires_current_draft_and_bound_base(scope, include_draft, bound, matches):
    from types import SimpleNamespace
    from application_state.agent_conversation import types
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver

    selection = types.BuildRequestedWorkResolutionV1.model_construct(
        requested_work="draft_in_conversation", resolution={"source_scope": scope},
    )
    events = [selection]
    if include_draft:
        events.append(types.BuildDraftContextCapturedV1.model_construct())
    driver = PlanJevDriver.__new__(PlanJevDriver)
    driver.adapter = SimpleNamespace(
        request=SimpleNamespace(surface=SimpleNamespace(surface_id="build")),
        _is_build_turn=lambda: True,
        _broker_execution=lambda: SimpleNamespace(events=events),
    )
    driver.finished = False
    driver.attempted_statblocks = set()
    base = ("Saved base", object(), object())
    driver.saved_statblocks = {"saved-statblock:0": base + ((object(),) if bound else ())}
    assert driver._anchored_variant_draft() is matches
    if matches:
        assert [offer.handle for offer in driver.offered()] == ["saved-statblock:0"]


@pytest.mark.parametrize("drift", [None, "epoch", "conversation", "status", "support", "legacy", "association", "node"])
def test_saved_statblock_continuity_requires_verified_prior_read(drift):
    from types import SimpleNamespace
    from uuid import uuid4

    from application_state.agent_conversation.build_saved_statblock import (
        BuildSavedStatblockReadV1, SavedStatblockAssociationAnchor, validate_prior_read,
    )
    from application_state.agent_conversation.native_corpus import NativeCorpusAuthorityV1

    authority = NativeCorpusAuthorityV1.model_construct(acquisition_epoch=194)
    receipt = SimpleNamespace(source_authority=authority, work_context=SimpleNamespace(source_basis="page"))
    current = SimpleNamespace(world_id="world", conversation_id=uuid4(), sequence=2, graph_context_receipt=receipt)
    old = BuildSavedStatblockReadV1.model_construct(world_id=current.world_id, draft_id=uuid4(),
        locator="exact", definition={"identity": {"name": "Creature"}}, pdf_support=None,
        association_anchor=SavedStatblockAssociationAnchor(association_id=uuid4(), node_id="ent:fixture"),
        continuity_verified=drift != "legacy")
    previous = SimpleNamespace(turn_id=uuid4(), world_id=current.world_id, conversation_id=current.conversation_id,
        sequence=1, status="completed", graph_context_receipt=receipt,
        graph_context_execution=SimpleNamespace(events=(old,)))
    event = old.model_copy(update={"continuity_verified": True, "reused_from_turn_id": previous.turn_id})
    if drift == "epoch":
        previous.graph_context_receipt = SimpleNamespace(
            source_authority=authority.model_copy(update={"acquisition_epoch": 193}), work_context=receipt.work_context,
        )
    elif drift == "conversation":
        previous.conversation_id = uuid4()
    elif drift == "status":
        previous.status = "failed"
    elif drift == "support":
        event = event.model_copy(update={"pdf_support": "different"})
    elif drift in {"association", "node"}:
        changed = {"association_id": uuid4()} if drift == "association" else {"node_id": "ent:other"}
        event = event.model_copy(update={
            "association_anchor": event.association_anchor.model_copy(update=changed),
        })
    if drift is None:
        validate_prior_read(event, current, previous)
    else:
        with pytest.raises(ValueError, match="Saved statblock reuse"):
            validate_prior_read(event, current, previous)
