"""Focused reader checks for the unactivated Plan Graph-need codec."""
import json
from hashlib import sha256

import pytest
from generationengine.types import ChoiceDecisionAnswer
from application_state.agent_conversation.jev_retrieval_contract import RetrievalDialogue
from application_state.agent_conversation.native_plan_graph_need import (
    NativePlanGraphNeedInputV1, decode_decision, prepare_decision, validate_input_binding, validate_wire,
)
from application_state.agent_conversation.native_plan_opening import opening_dialogue_sha256
from tests.test_jev_retrieval_contract import result
from tests.test_native_assertion_source_locators import core_read


def parent():
    return NativePlanGraphNeedInputV1(pending_query_sha256='a'*64, admission_sha256='b'*64,
        question='What did we decide?', dialogue=(RetrievalDialogue(role='user', content='Élan\nblue bead'),),
        current_work='# Crépuscule\n\nA quiet scene.\n')


def pins(value):
    return dict(pending_sha256='a'*64, admission_sha256='b'*64, question=value.question,
        dialogue_sha256=opening_dialogue_sha256(value.dialogue),
        work_sha256=sha256(value.current_work.encode('utf-8')).hexdigest())


def wire(value):
    request = prepare_decision(value)
    body = {'state': request.state, 'model': request.model, 'questions': {
        item.name: {'type': 'choice', 'instructions': item.question,
            'criteria': {option: item.option_descriptions[option] for option in item.options}}
        for item in request.questions}}
    return json.dumps(body, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def test_exact_wire_excludes_host_pins_and_preserves_unicode():
    value = parent()
    raw = wire(value)
    validate_input_binding(value, **pins(value))
    validate_wire(value, raw)
    assert b'a'*64 not in raw and b'b'*64 not in raw
    assert 'Crépuscule'.encode() in raw and 'Élan'.encode() in raw
    with pytest.raises(ValueError):
        validate_wire(value, raw + b' ')
    with pytest.raises(ValueError):
        validate_wire(value, raw.replace(b'blue bead', b'red bead'))


@pytest.mark.parametrize('field,bad', [
    ('pending_sha256', 'c'*64), ('admission_sha256', 'c'*64),
    ('question', 'Changed question'), ('dialogue_sha256', 'c'*64), ('work_sha256', 'c'*64),
])
def test_context_binding_rejects_substitution(field, bad):
    value = parent(); fields = pins(value); fields[field] = bad
    with pytest.raises(ValueError, match='committed request'):
        validate_input_binding(value, **fields)


@pytest.mark.parametrize('choice', ['require_graph', 'no_graph', 'uncertain'])
def test_valid_choice_without_optional_distribution(choice):
    answer = ChoiceDecisionAnswer(selected=choice)
    assert decode_decision(parent(), result(answers={'graph_need': answer})) == choice


@pytest.mark.parametrize('distribution', [
    {'no_graph': .5, 'require_graph': .5}, {'no_graph': .1, 'require_graph': .9},
    {'require_graph': .9}, {'no_graph': float('nan')}, {'no_graph': 1.1}, {'no_graph': .9, 'other': .1},
])
def test_tied_or_invalid_probabilities_cannot_produce_decision(distribution):
    answer = ChoiceDecisionAnswer(selected='no_graph', probabilities=distribution)
    with pytest.raises(ValueError):
        decode_decision(parent(), result(answers={'graph_need': answer}))



def ranked_parent(value):
    from application_state.agent_conversation.native_corpus import NativeRankedPassageV1

    passages = tuple(
        NativeRankedPassageV1(
            source_artifact_id=f'host-artifact-{number}', source_revision_id=f'host-revision-{number}',
            content_sha256='d' * 64, byte_start=12, byte_end=12 + len(text.encode()), text=text,
        )
        for number, text in enumerate(('Éphanna entered the orchard.', 'The party returned.'), start=1)
    )
    return value.model_copy(update={'ranked_passages': passages})


@pytest.mark.parametrize('with_passages', [False, True])
def test_actual_sdk_prepared_wire_matches_reader_without_network(with_passages):
    import asyncio
    import httpx2
    from apps.live_control_server.services.plan_jev_dispatch import decision_client
    value = ranked_parent(parent()) if with_passages else parent()
    value = NativePlanGraphNeedInputV1.model_validate_json(value.model_dump_json(by_alias=True))
    seen = []
    async def authorize(prepared):
        validate_wire(value, prepared.body)
        seen.append(prepared.body)
        return True
    async def record(_event):
        return True
    class Wire(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            assert request.content == seen[0]
            payload = json.loads(request.content)
            if with_passages:
                assert payload['state']['ranked_source_passages'] == [
                    {'handle': 'p1', 'text': 'Éphanna entered the orchard.'},
                    {'handle': 'p2', 'text': 'The party returned.'},
                ]
                assert 'ranked source passages' in payload['questions']['graph_need']['instructions']
                assert b'host-artifact' not in request.content and b'host-revision' not in request.content
                assert b'd' * 64 not in request.content
            else:
                assert 'ranked_source_passages' not in payload['state']
            answers = {'graph_need': {'type': 'choice', 'choice': 'no_graph', 'confidence': 1,
                'probabilities': {'require_graph': 0, 'no_graph': 1, 'uncertain': 0}}}
            if with_passages:
                assert list(payload['questions']) == ['graph_need', 'p1', 'p2']
                for handle, option in (('p1', 'keep'), ('p2', 'skip')):
                    answers[handle] = {'type': 'choice', 'choice': option, 'confidence': 1,
                        'probabilities': {'keep': int(option == 'keep'), 'skip': int(option == 'skip')}}
            return httpx2.Response(200, request=request, json={'model': 'typesafe-ai/jev-1.14.0',
                'answers': answers, 'usage': {'input_tokens': 10, 'output_tokens': 1}})
    async def run():
        client = decision_client(authorize=authorize, record=record, transport=Wire(), api_key='synthetic-not-secret')
        try:
            return await client.decide(prepare_decision(value))
        finally:
            await client.aclose()
    from application_state.agent_conversation.native_plan_graph_need import decode_graph_and_sources
    expected = ('p1',) if with_passages else ()
    assert decode_graph_and_sources(value, asyncio.run(run())) == ('no_graph', expected)
    assert len(seen) == 1


def test_retained_result_reconstructs_choice_and_rejects_tampering():
    from application_state.agent_conversation.native_plan_graph_need import decode_retained_result
    source = result(answers={'graph_need': ChoiceDecisionAnswer(selected='no_graph')})
    raw = source.model_dump_json(); digest = sha256(raw.encode('utf-8')).hexdigest()
    assert decode_retained_result(parent(), raw, digest) == 'no_graph'
    with pytest.raises(ValueError):
        decode_retained_result(parent(), raw.replace('no_graph', 'require_graph'), digest)
    changed = raw.replace('"answers":{', '"answers":{"unexpected":{},')
    with pytest.raises(ValueError):
        decode_retained_result(parent(), changed, sha256(changed.encode()).hexdigest())
    with pytest.raises(ValueError):
        decode_retained_result(parent(), raw + ' ', sha256((raw + ' ').encode()).hexdigest())


def pending_receipt():
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    from tests.test_surface_native_context import seal, wire
    data = wire('plan')
    data['native_query'] = {'schema': 'dmb_native_plan_graph_query_pending_v1',
        'authority': data['native_query']['authority'] | {'scope_mode': 'world', 'campaign_id': None},
        'question': 'What did the check reveal?'}
    data['assembled_input'] = {'assembler_version': 'native_plan_request_admission_v1',
        'manifest_sha256': '1'*64, 'submitted_intent_sha256': '2'*64,
        'dialogue_sha256': '3'*64, 'tokenizer_name': 'test', 'tokenizer_version': '1',
        'context_window_limit': 1000, 'output_token_reserve': 100}
    return SurfaceNativeContextReceiptV1.model_validate(seal(data))


def test_pending_receipt_roundtrips_and_requires_plan_admission_and_same_authority():
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    from tests.test_surface_native_context import seal, wire
    value = pending_receipt()
    assert SurfaceNativeContextReceiptV1.model_validate_json(value.model_dump_json(by_alias=True)) == value
    data = value.model_dump(mode='json', by_alias=True)
    data['native_query']['authority']['revision_id'] = 'other-revision'
    with pytest.raises(ValueError, match='commitments differ'):
        SurfaceNativeContextReceiptV1.model_validate(seal(data))
    data = value.model_dump(mode='json', by_alias=True)
    data['assembled_input'] = wire('plan')['assembled_input']
    with pytest.raises(ValueError, match='request-owned Plan'):
        SurfaceNativeContextReceiptV1.model_validate(seal(data))


def pending_execution(choice):
    from types import SimpleNamespace
    from uuid import uuid4
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.native_execution import NativePlanActionV2
    from application_state.agent_conversation.native_plan_graph_need import (
        NativePlanGraphNeedInputV1, NativePlanGraphNeedObservedV1, canonical_wire,
    )
    from application_state.agent_conversation.native_retrieval import NativePlanGraphNeedAuthorizedV1
    from application_state.agent_conversation.rules_authority_types import canonical_sha256
    from tests.test_surface_native_context import WORK_MARKDOWN
    context = pending_receipt()
    dialogue = (RetrievalDialogue(role='user', content='Earlier synthetic context.'),)
    admission = context.assembled_input.model_copy(update={'dialogue_sha256': opening_dialogue_sha256(dialogue)})
    context = context.model_copy(update={'assembled_input': admission})
    query = context.native_query
    semantic = NativePlanGraphNeedInputV1(pending_query_sha256=canonical_sha256(query),
        admission_sha256=canonical_sha256(admission), question=query.question, dialogue=dialogue,
        current_work=WORK_MARKDOWN)
    action = NativePlanActionV2.model_construct(intent=SimpleNamespace(message=query.question,
        graph_request=SimpleNamespace(revision_pin=None)))
    role = SimpleNamespace(identity=lambda: ('typesafe', 'typesafe-ai/jev-1.14.0', 'decision'))
    execution = SimpleNamespace(policy=SimpleNamespace(action=action, provider_roles=SimpleNamespace(controller=role)),
        context_receipt_sha256='4'*64, execution_policy_sha256='5'*64, events=[])
    attempt, request_id = uuid4(), uuid4()
    auth = NativePlanGraphNeedAuthorizedV1.model_construct(event_id=uuid4(), sequence=0,
        provider_attempt_id=attempt, decision_request_id=request_id, provider='typesafe',
        model='typesafe-ai/jev-1.14.0', api_mode='decision', parent_request_sha256=semantic.digest,
        parent_json=semantic.model_dump_json(by_alias=True),
        envelope_sha256=sha256(canonical_wire(semantic)).hexdigest())
    lifecycle = [t.ProviderOutcomeEventV1(kind='provider_outcome', event_id=uuid4(), sequence=n,
        provider_attempt_id=attempt, outcome=outcome) for n, outcome in ((1, 'sdk_entered'), (2, 'response_received'))]
    raw = result(answers={'graph_need': ChoiceDecisionAnswer(selected=choice)}).model_dump_json()
    observed = NativePlanGraphNeedObservedV1(event_id=uuid4(), sequence=3, controller_attempt_id=attempt,
        decision_request_id=request_id, context_receipt_sha256=execution.context_receipt_sha256,
        execution_policy_sha256=execution.execution_policy_sha256, parent=semantic,
        envelope_sha256=auth.envelope_sha256, result_json=raw, result_sha256=sha256(raw.encode()).hexdigest(),
        choice=choice)
    execution.events = [auth, *lifecycle, observed]
    return context, execution, observed


def test_no_graph_closure_requires_acknowledged_decision_and_blocks_late_start():
    from uuid import uuid4
    from application_state.agent_conversation.native_plan_graph_need import (
        NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryClosedV1, validate_pending_graph,
    )
    context, execution, observed = pending_execution('no_graph')
    closed = NativePlanGraphQueryClosedV1(event_id=uuid4(), sequence=4, need_event_id=observed.event_id,
        pending_query_sha256=observed.parent.pending_query_sha256)
    execution.events.append(closed)
    assert validate_pending_graph(context, execution) is None
    execution.events.pop(2)
    with pytest.raises(ValueError, match='acknowledged SDK lifecycle'):
        validate_pending_graph(context, execution)
    context, execution, observed = pending_execution('no_graph')
    execution.events.append(NativePlanGraphQueryAuthorizedV1(event_id=uuid4(), sequence=4,
        need_event_id=observed.event_id, pending_query_sha256=observed.parent.pending_query_sha256))
    with pytest.raises(ValueError, match='Graph-need decision'):
        validate_pending_graph(context, execution)


def test_pending_or_uncertain_graph_cannot_authorize_writer():
    from application_state.agent_conversation.native_execution import NativeWriterAuthorizedV1
    from application_state.agent_conversation.native_plan_graph_need import validate_pending_graph
    context, execution, _ = pending_execution('uncertain')
    execution.events.append(NativeWriterAuthorizedV1.model_construct(sequence=4))
    with pytest.raises(ValueError, match='writer requires'):
        validate_pending_graph(context, execution)


def current_pending_context(*, intent_first=False, sdk_model=None):
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.native_context import NativePlanGraphQueryPendingV1, SurfaceNativeContextReceiptV1
    from application_state.agent_conversation.native_plan_opening import request_manifest
    from tests.test_native_plan_opening import request_context
    from tests.test_surface_native_context import seal
    from tests.test_surface_native_execution import execution
    context, record = request_context(source_discovery_mode='controller_selection_v1')
    from application_state.agent_conversation.native_context import NativePlanSourcePendingV1

    source = (NativePlanSourcePendingV1(managed_world_id=context.source_authority.managed_world_id)
        if intent_first else context.source_authority)
    pending = NativePlanGraphQueryPendingV1(authority=None if intent_first else context.native_query.authority,
        question=record.policy.action.intent.message)
    policy = record.policy.model_copy(update={'native_query_sha256': t.canonical_sha256(pending),
        'source_authority_sha256': t.canonical_sha256(source)})
    if sdk_model is not None:
        roles = policy.provider_roles
        policy = policy.model_copy(update={'provider_roles': roles.model_copy(
            update={'controller': roles.controller.model_copy(update={'model': sdk_model})})})
    admission = context.assembled_input
    manifest = request_manifest(action=policy.action, work_context=context.work_context,
        source_authority_sha256=policy.source_authority_sha256, native_query_sha256=policy.native_query_sha256,
        provenance_sha256=context.provenance_sha256, provider_roles=policy.provider_roles,
        provider_input_accounting=policy.provider_input_accounting, admission=admission)
    admission = admission.model_copy(update={'manifest_sha256': t.canonical_sha256(manifest)})
    data = context.model_dump(mode='json', by_alias=True)
    data['native_query'] = pending.model_dump(mode='json', by_alias=True)
    data['source_authority'] = source.model_dump(mode='json', by_alias=True)
    data['assembled_input'] = admission.model_dump(mode='json', by_alias=True)
    context = SurfaceNativeContextReceiptV1.model_validate(seal(data))
    return context, execution(context.context_receipt_sha256, policy)


def test_pending_receipt_and_empty_execution_bind_at_actual_native_boundary():
    from application_state.agent_conversation.native_execution import validate_context_binding
    context, record = current_pending_context()
    assert validate_context_binding(context, record) == record
    assert type(context).model_validate_json(context.model_dump_json(by_alias=True)) == context
    assert type(record).model_validate_json(record.model_dump_json(by_alias=True)) == record


"""Versioned Graph-need wire reconstruction without provider or database IO."""
import json
from hashlib import sha256

import pytest
from pydantic import ValidationError

from application_state.agent_conversation.native_plan_graph_need import (
    NativePlanGraphNeedInputV1, canonical_wire, prepare_decision, validate_wire,
)


def _exclusion_guidance_parent():
    return NativePlanGraphNeedInputV1(pending_query_sha256='a' * 64,
        admission_sha256='b' * 64,
        question='Use only this conversation; do not search the World.',
        dialogue=(), current_work='Synthetic Plan')


def test_unmarked_parent_and_wire_preserve_historical_identity():
    old = _exclusion_guidance_parent()
    assert 'exclusion_guidance_version' not in old.model_dump(mode='json', by_alias=True)
    assert old.digest == '66dc21f6b47a8fb1d2d035f836876a64a8c69e596a3a024491aa8d6f4fb3843e'
    wire = canonical_wire(old)
    assert sha256(wire).hexdigest() == '91f3a8aeeb039a5298c457bf53e439c087f77dc996aa816ab553e52c3c459892'
    validate_wire(old, wire)


def test_marked_wire_changes_only_descriptions_and_is_bound_to_its_parent():
    old = _exclusion_guidance_parent()
    marked = NativePlanGraphNeedInputV1.model_validate(
        old.model_dump(mode='json', by_alias=True) | {'exclusion_guidance_version': 'v1'})
    assert marked.digest != old.digest
    assert NativePlanGraphNeedInputV1.model_validate_json(marked.model_dump_json(by_alias=True)) == marked
    old_wire, new_wire = canonical_wire(old), canonical_wire(marked)
    a, b = json.loads(old_wire), json.loads(new_wire)
    assert a['state'] == b['state'] and a['model'] == b['model']
    assert 'exclusion_guidance_version' not in new_wire.decode()
    assert a['questions']['graph_need']['instructions'] == b['questions']['graph_need']['instructions']
    assert a['questions']['graph_need']['criteria'].keys() == b['questions']['graph_need']['criteria'].keys()
    assert a['questions']['graph_need']['criteria'] != b['questions']['graph_need']['criteria']
    validate_wire(old, old_wire)
    validate_wire(marked, new_wire)
    for owner, wire in ((old, new_wire), (marked, old_wire)):
        with pytest.raises(ValueError, match='wire differs'):
            validate_wire(owner, wire)


def test_unknown_guidance_version_is_rejected_even_after_model_copy():
    old = _exclusion_guidance_parent()
    with pytest.raises(ValidationError):
        NativePlanGraphNeedInputV1.model_validate(
            old.model_dump(mode='json', by_alias=True) | {'exclusion_guidance_version': 'v2'})
    with pytest.raises(ValueError, match='Unsupported Plan Graph-need guidance version'):
        prepare_decision(old.model_copy(update={'exclusion_guidance_version': 'v2'}))


def test_marked_decision_reopens_through_actual_execution_binding():
    from uuid import uuid4
    from application_state.agent_conversation.native_execution import validate_context_binding
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQueryClosedV1
    from tests.test_native_plan_graph_need import actual_need_execution
    from tests.test_surface_native_execution import execution, outcomes

    context, record, old_auth, _, old_observed = actual_need_execution()
    marked = old_observed.parent.model_copy(update={'exclusion_guidance_version': 'v1'})
    envelope = sha256(canonical_wire(marked, expected_model=old_auth.model)).hexdigest()
    auth = old_auth.model_copy(update={'parent_json': marked.model_dump_json(by_alias=True),
        'parent_request_sha256': marked.digest, 'envelope_sha256': envelope})
    observed = old_observed.model_copy(update={'parent': marked, 'envelope_sha256': envelope})
    closed = NativePlanGraphQueryClosedV1(event_id=uuid4(), sequence=4,
        need_event_id=observed.event_id, pending_query_sha256=marked.pending_query_sha256)
    retained = execution(context.context_receipt_sha256, record.policy,
        [auth, *outcomes(auth, 1), observed, closed])
    assert validate_context_binding(context, retained) == retained
    reopened = type(retained).model_validate_json(retained.model_dump_json(by_alias=True))
    assert validate_context_binding(context, reopened) == retained
    forged = retained.model_copy(update={'events': [auth.model_copy(update={
        'envelope_sha256': old_auth.envelope_sha256}), *outcomes(auth, 1), observed, closed]})
    with pytest.raises(ValueError):
        validate_context_binding(context, forged)


def _plan_intent_prefix(context, record, *, source_use="source_needed"):
    from uuid import uuid4
    from tests.test_surface_native_execution import controller, outcomes

    policy = record.policy
    from application_state.agent_conversation.native_plan_opening import (
        NativePlanAuthorScopeObservedV1, NativePlanAuthorScopeParentV1,
        plan_intent_input, prepare_author_scope_decision, decode_author_scope_decision,
        validate_author_scope_parent, validate_author_scope_wire,
    )
    from application_state.agent_conversation.native_retrieval import NativePlanAuthorScopeAuthorizedV1

    base = controller('plan', policy)
    intent_parent = NativePlanAuthorScopeParentV1(
        question=policy.action.intent.message, request_id=base.decision_request_id,
        parent_attempt_id=base.provider_attempt_id, scope_sha256='a'*64,
        request_manifest_sha256=context.assembled_input.manifest_sha256,
        max_span_attempts=1, dialogue=(), quote_context=False,
        intent_opening=plan_intent_input(policy.action, (), source_use_version="v2"),
    )
    decision = prepare_author_scope_decision(intent_parent)
    wire_body = json.dumps({"model": base.model, "state": decision.state, "questions": {
        item.name: {"type": "choice", "instructions": item.question, "criteria": item.option_descriptions}
        for item in decision.questions
    }}, ensure_ascii=False, separators=(',', ':')).encode()
    validate_author_scope_wire(intent_parent, wire_body, expected_model=base.model)
    assert set(decision.state) <= {'surface', 'user_utterance', 'page_title', 'selected_text',
        'prior_dialogue', 'explicit_editor_operation'}
    intent = NativePlanAuthorScopeAuthorizedV1.model_validate(base.model_dump(mode='json') | {
        'kind': 'native_plan_author_scope_authorized_v1', 'intent_opening': True,
        'parent_request_sha256': intent_parent.digest, 'envelope_sha256': sha256(wire_body).hexdigest(),
        'input_estimator': context.assembled_input.tokenizer_name,
        'output_token_reserve': context.assembled_input.output_token_reserve,
    })
    validate_author_scope_parent(context, record, intent_parent, intent)
    intent_result = result(answers={
        'requested_work': ChoiceDecisionAnswer(selected='discuss'),
        'source_use': ChoiceDecisionAnswer(selected=source_use),
    })
    scope = decode_author_scope_decision(intent_parent, intent_result)
    intent_observed = NativePlanAuthorScopeObservedV1(event_id=uuid4(), sequence=3,
        decision_request_id=intent.decision_request_id, controller_attempt_id=intent.provider_attempt_id,
        controller_envelope_sha256=intent.envelope_sha256, controller_response_sha256='b'*64,
        context_receipt_sha256=context.context_receipt_sha256,
        execution_policy_sha256=record.execution_policy_sha256,
        parent_request_sha256=intent.parent_request_sha256, scope_observation=scope)
    return [intent, *outcomes(intent, 1), intent_observed]


def actual_need_execution(choice='no_graph', *, intent_first=False):
    from tests.test_surface_native_context import WORK_MARKDOWN
    from tests.test_surface_native_execution import execution
    context, record = current_pending_context(intent_first=intent_first)
    if intent_first:
        record = execution(context.context_receipt_sha256, record.policy, _plan_intent_prefix(context, record))
    auth, lifecycle, observed = _graph_need_records(context, record, WORK_MARKDOWN, choice)
    return context, record, auth, lifecycle, observed


def _graph_need_records(context, record, current_work, choice):
    from uuid import uuid4
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphNeedObservedV1
    from application_state.agent_conversation.native_retrieval import NativePlanGraphNeedAuthorizedV1
    from application_state.agent_conversation.rules_authority_types import canonical_sha256
    from tests.test_surface_native_execution import controller, outcomes

    offset = len(record.events)
    value = NativePlanGraphNeedInputV1(pending_query_sha256=canonical_sha256(context.native_query),
        admission_sha256=canonical_sha256(context.assembled_input), question=record.policy.action.intent.message,
        dialogue=(), current_work=current_work)
    base = controller('plan', record.policy, sequence=offset, semantic=True)
    auth = NativePlanGraphNeedAuthorizedV1.model_validate(base.model_dump(mode='json') | {
        'kind': 'native_plan_graph_need_authorized_v1', 'parent_request_sha256': value.digest,
        'parent_json': value.model_dump_json(by_alias=True),
        'input_estimator': context.assembled_input.tokenizer_name,
        'output_token_reserve': context.assembled_input.output_token_reserve,
        'envelope_sha256': sha256(canonical_wire(value, expected_model=base.model)).hexdigest()})
    typed = result(answers={'graph_need': ChoiceDecisionAnswer(selected=choice)})
    typed = typed.model_copy(update={'observation': typed.observation.model_copy(update={
        'resolved_model': auth.model, 'response_model': auth.model})})
    raw = typed.model_dump_json()
    observed = NativePlanGraphNeedObservedV1(event_id=uuid4(), sequence=offset+3,
        controller_attempt_id=auth.provider_attempt_id, decision_request_id=auth.decision_request_id,
        context_receipt_sha256=context.context_receipt_sha256, execution_policy_sha256=record.execution_policy_sha256,
        parent=value, envelope_sha256=auth.envelope_sha256, result_json=raw,
        result_sha256=sha256(raw.encode()).hexdigest(), choice=choice)
    return auth, outcomes(auth, offset+1), observed


def test_ranked_wire_cannot_authorize_or_replay_without_settled_source_grant():
    from application_state.agent_conversation.native_plan_graph_need import validate_pending_graph
    from application_state.agent_conversation.native_plan_graph_producer import validate_prepared_authorization
    from application_state.agent_conversation.native_writer import json_container_count

    context, record, auth, _, observed = actual_need_execution(intent_first=True)
    seeded = ranked_parent(observed.parent)
    raw = canonical_wire(seeded, expected_model=auth.model)
    unbound = auth.model_copy(update={
        'parent_json': seeded.model_dump_json(by_alias=True),
        'parent_request_sha256': seeded.digest,
        'envelope_sha256': sha256(raw).hexdigest(),
        'input_accounting_kind': 'conservative_upper_bound',
        'input_tokens': len(raw) + 64 * (1 + json_container_count(json.loads(raw))),
    })
    with pytest.raises(ValueError, match='settled pre-Graph source grant'):
        validate_prepared_authorization(context, record, unbound, raw)
    retained = record.model_copy(update={'events': [*record.events, unbound]})
    with pytest.raises(ValueError, match='settled pre-Graph source grant'):
        validate_pending_graph(context, retained)


def test_plan_seed_settlement_binds_exact_source_and_graph_request(lane):
    from types import SimpleNamespace
    from uuid import uuid4

    from application_state.agent_conversation.native_corpus import NativeRankedPassageV1, body_citation, writer_passage_supports
    from application_state.agent_conversation.native_execution import validate_context_binding
    from application_state.agent_conversation.native_plan_graph_need import validate_pending_graph
    from application_state.agent_conversation.native_plan_graph_producer import (
        observed_from_sdk_result, query_transition, safe_reclaimable_graph_need_prefix, validate_prepared_authorization,
    )
    from application_state.agent_conversation.native_writer import body_handle, json_container_count, model_frame, read_evidence_records
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import capture_native_sources
    from tests.test_native_corpus_source_access import GM, admit
    from tests.test_surface_native_execution import outcomes

    context, record, _, _, _ = actual_need_execution(intent_first=True)
    lead, kept, skipped = 'Élan watched as ', 'Éphanna entered the orchard.', 'Then the bell rang.\n'
    body = lead + kept + '\n' + skipped
    admit(lane, body=body)
    world = context.source_authority.managed_world_id
    lane.bound.managed_world_id = world
    captured = capture_native_sources(managed_world_id=world, principal=GM, repository=lane.repo,
        resolve_identity=lambda _: lane.bound)
    authority = captured.authority
    revision = captured.members[0].revision

    def window(text, start):
        return NativeRankedPassageV1(
            source_artifact_id=revision.source_artifact_id, source_revision_id=revision.source_revision_id,
            content_sha256=revision.content_sha256, byte_start=start, byte_end=start + len(text.encode()), text=text,
        )

    passage = window(kept, len(lead.encode()))
    ranked_passages = (passage, window(skipped, len((lead + kept + '\n').encode())), window(body, 0))
    grant, granted = query_transition(context, record, action='authorize_seed_read',
        event_id=uuid4(), source_authority=authority)
    assert not safe_reclaimable_graph_need_prefix(SimpleNamespace(
        status='running', graph_context_receipt=context, graph_context_execution=granted))
    for changed_passage in (
        passage.model_copy(update={'text': 'É' + kept[1:-1] + '!'}),
        passage.model_copy(update={'byte_end': passage.byte_end + 1}),
    ):
        with pytest.raises(ValueError, match='exact admitted source bytes'):
            query_transition(context, granted, action='settle_seed_read', event_id=uuid4(),
                seed_capture=captured, ranked_passages=(changed_passage,))

    settlement, ranked = query_transition(context, granted, action='settle_seed_read',
        event_id=uuid4(), seed_capture=captured, ranked_passages=ranked_passages)
    assert settlement.authorization_event_id == grant.event_id
    assert tuple(catalog.source for catalog in settlement.catalogs) == captured.members
    from pydantic import ValidationError
    wrong_revision = settlement.model_dump(mode='json')
    wrong_revision['passages'][0]['content_sha256'] = 'c' * 64
    with pytest.raises(ValidationError, match='exact ordered passage revisions'):
        type(settlement).model_validate(wrong_revision)
    reopened = type(ranked).model_validate_json(ranked.model_dump_json(by_alias=True))
    assert validate_context_binding(context, reopened) == ranked
    assert safe_reclaimable_graph_need_prefix(SimpleNamespace(
        status='running', graph_context_receipt=context, graph_context_execution=ranked))

    from tests.test_surface_native_context import WORK_MARKDOWN
    auth, _, _ = _graph_need_records(context, ranked, WORK_MARKDOWN, 'no_graph')
    from apps.live_control_server.services.plan_graph_need_dispatch import PlanGraphNeedDispatch
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError

    def adapter(execution):
        return SimpleNamespace(
            fence=SimpleNamespace(turn=SimpleNamespace(graph_context_receipt=context, graph_context_execution=execution)),
            work=SimpleNamespace(plan_markdown=WORK_MARKDOWN),
        )

    with pytest.raises(AgentTurnServiceError, match='ranked source read has an uncertain outcome'):
        PlanGraphNeedDispatch(adapter(granted), dialogue=())
    value = PlanGraphNeedDispatch(adapter(reopened), dialogue=()).parent
    assert value.ranked_passages == ranked_passages
    raw = canonical_wire(value, expected_model=auth.model)
    authorization = auth.model_copy(update={
        'parent_json': value.model_dump_json(by_alias=True),
        'parent_request_sha256': value.digest,
        'envelope_sha256': sha256(raw).hexdigest(),
        'input_accounting_kind': 'conservative_upper_bound',
        'input_tokens': len(raw) + 64 * (1 + json_container_count(json.loads(raw))),
    })
    authorized = validate_prepared_authorization(context, ranked, authorization, raw)
    assert authorized.events[-1] == authorization

    changed = settlement.model_copy(update={'passages': (passage.model_copy(update={'byte_start': 2}),)})
    swapped = authorized.model_copy(update={'events': [*granted.events, changed, authorization]})
    with pytest.raises(ValueError, match='match the settled pre-Graph source grant'):
        validate_pending_graph(context, swapped)


    controller_result = result(answers={name: ChoiceDecisionAnswer(selected=selected)
        for name, selected in {'graph_need': 'no_graph', 'p1': 'keep', 'p2': 'skip', 'p3': 'keep'}.items()})
    controller_result = controller_result.model_copy(update={
        'observation': controller_result.observation.model_copy(update={
            'resolved_model': authorization.model, 'response_model': authorization.model,
        }),
    })
    accepted = authorized.model_copy(update={
        'events': [*authorized.events, *outcomes(authorization, authorization.sequence + 1)],
    })
    selection = observed_from_sdk_result(context, accepted, event_id=uuid4(), result=controller_result)
    observed = accepted.model_copy(update={'events': [*accepted.events, selection]})
    _, closed = query_transition(context, observed, action='close', event_id=uuid4(), source_authority=authority)
    prefix = type(closed).model_validate_json(closed.model_dump_json(by_alias=True))
    frame = model_frame(context, prefix, passages_only=True)
    assert [row['text'] for row in frame['native_body_evidence']['excerpts']] == [kept]
    assert model_frame(context, prefix)['native_body_evidence']['excerpts'] == frame['native_body_evidence']['excerpts']
    support, = read_evidence_records(prefix, frame, passages_only=True)['body_excerpts']
    original, = writer_passage_supports(prefix, body_handle)
    assert support.passage() == original.passage()
    assert support.passage()[0].byte_start == len(lead.encode())

    from application_state.agent_conversation.native_completion import SurfaceNativeCompletionV1
    from apps.live_control_server.services.agent_native_source_sections import open_native_body_excerpt, SourcePassageOpenError

    producer, turn_id = uuid4(), uuid4()
    citation = body_citation(support, index=0, text=kept, producer=producer, envelope_sha256='a' * 64)
    completion = SurfaceNativeCompletionV1.model_construct(native_body_citations=[citation])
    turn = SimpleNamespace(world_id=world, turn_id=turn_id, status='completed', completion=completion,
        graph_context_receipt=context, graph_context_execution=prefix)
    repository_options = dict(repository=lane.repo, resolve_identity=lambda _: lane.bound)
    reader_options = dict(world_id=world, turn_id=turn_id, principal=GM, service=SimpleNamespace(inspect_turn=lambda **_: turn),
        **repository_options)
    opened = open_native_body_excerpt(citation_index=0, **reader_options)
    assert opened.content.encode() == body.encode()[passage.byte_start:passage.byte_end]
    turn.completion = completion.model_copy(update={'native_body_citations': [
        citation.model_copy(update={'section_id': 'c' * 64})
    ]})
    with pytest.raises(SourcePassageOpenError):
        open_native_body_excerpt(citation_index=0, **reader_options)


@pytest.mark.parametrize('source_use', ['source_needed', 'conversation_only'])
def test_plan_harness_ranks_before_graph_wire_and_skips_conversation_only(lane, monkeypatch, source_use):
    from dataclasses import replace
    from types import SimpleNamespace
    import httpx2

    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.native_plan_graph_producer import (
        observed_from_sdk_result, query_transition, validate_prepared_authorization,
    )
    from apps.live_control_server.services.native_hybrid_seeds import NativeHybridRuntime
    from apps.live_control_server.services.plan_jev_harness import PlanJevHarness
    from src.corpus.hybrid_retrieval import HybridRetriever
    from tests.test_native_corpus_source_access import admit, capture
    from tests.test_surface_native_context import WORK_MARKDOWN
    from tests.test_surface_native_execution import execution, outcomes

    class ReachedBoundary(Exception):
        pass

    from application_state.agent_conversation.jev_retrieval_contract import MODEL
    context, record = current_pending_context(intent_first=True, sdk_model=MODEL)
    record = execution(context.context_receipt_sha256, record.policy,
        _plan_intent_prefix(context, record, source_use=source_use))
    body = 'Éphanna entered the orchard.\n'
    admit(lane, body=body)
    captured = capture(lane)
    authority = captured.authority.model_copy(update={'managed_world_id': context.source_authority.managed_world_id})
    captured = replace(captured, authority=authority)
    order = []

    class Fence:
        turn = SimpleNamespace(graph_context_receipt=context, graph_context_execution=record)

        def keep(self, updated):
            self.turn = SimpleNamespace(graph_context_receipt=context, graph_context_execution=updated)
            return self.turn, True

        def commit(self, method, *, action, **kwargs):
            assert method == '_transition_plan_graph_need'
            order.append(action)
            _, updated = query_transition(context, self.turn.graph_context_execution, action=action, **kwargs)
            return self.keep(updated)

        def append(self, method, key, value, **kwargs):
            current = self.turn.graph_context_execution
            if method == '_authorize_plan_graph_need':
                assert key == 'authorization'
                order.append('authorize_jev')
                return self.keep(validate_prepared_authorization(context, current, value, kwargs['prepared_request']))
            assert method == '_record_plan_graph_need_result' and key == 'sdk_result'
            event = observed_from_sdk_result(context, current, result=value, **kwargs)
            return self.keep(current.model_copy(update={'events': [*current.events, event]}))

        def lifecycle(self, event, **_kwargs):
            current = self.turn.graph_context_execution
            auth = next(e for e in current.events if e.kind == 'native_plan_graph_need_authorized_v1')
            entries = outcomes(auth, auth.sequence + 1)
            addition = next(e for e in entries if e.outcome == event['transition'])
            self.keep(current.model_copy(update={'events': [*current.events, addition]}))
            return True

    def prepare_graph(pin=None, *, source_only=False, resolve_graph=False):
        if source_only:
            order.append('prepare_source')
            return SimpleNamespace(principal=object()), authority
        assert pin == authority and resolve_graph
        order.append('open_graph')
        raise ReachedBoundary

    def recapture(**kwargs):
        assert kwargs['revision_id'] == authority.revision_id
        order.append('capture_source')
        return captured

    def build_ranker(passages, links, **_kwargs):
        order.append('index')

        def dense(_query, _limit):
            order.append('mpnet')
            return [passage.id for passage in passages]

        def rerank(_query, texts):
            order.append('ettin')
            return [1.0] * len(texts)

        return HybridRetriever(passages, links, dense, rerank)

    class Wire(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            order.append('jev_http')
            payload = json.loads(request.content)
            assert payload['state']['ranked_source_passages'] == [{'handle': 'p1', 'text': body}]
            assert list(payload['questions']) == ['graph_need', 'p1']
            return httpx2.Response(200, request=request, json={
                'model': payload['model'],
                'answers': {
                    'graph_need': {'type': 'choice', 'choice': 'require_graph', 'confidence': 1,
                        'probabilities': {'require_graph': 1, 'no_graph': 0, 'uncertain': 0}},
                    'p1': {'type': 'choice', 'choice': 'keep', 'confidence': 1,
                        'probabilities': {'keep': 1, 'skip': 0}},
                },
                'usage': {'input_tokens': 20, 'output_tokens': 1},
            })

    def after_source_free(_adapter):
        order.append('conversation_only')
        raise ReachedBoundary

    monkeypatch.setenv('DMB_HYBRID_MPNET_PATH', '/synthetic/mpnet')
    monkeypatch.setenv('DMB_HYBRID_ETTIN_PATH', '/synthetic/ettin')
    monkeypatch.setattr('src.corpus.hybrid_models.local_hybrid_retriever', build_ranker)
    monkeypatch.setattr('apps.live_control_server.services.native_hybrid_seeds.native_hybrid_runtime', NativeHybridRuntime())
    monkeypatch.setattr('apps.live_control_server.integrations.dungeonmind.native_corpus_source.capture_native_sources', recapture)
    monkeypatch.setattr('apps.live_control_server.services.agent_turn_service._require_fresh_execution_append',
        lambda result: result[0] if result[1] is True else pytest.fail('checkpoint was not appended'))
    monkeypatch.setattr('apps.live_control_server.services.native_authored_references.acquire', after_source_free)

    from apps.live_control_server.services.agent_turn_trace import AgentTurnTraceBuilder
    trace = AgentTurnTraceBuilder(agent_thread_id=None, turn_id=None, runtime='test', backend='test', mode='test')
    fence = Fence()
    adapter = SimpleNamespace(turn=fence.turn, fence=fence, trace=trace, work=SimpleNamespace(plan_markdown=WORK_MARKDOWN),
        request=SimpleNamespace(surface=SimpleNamespace(surface_id='plan'),
            plan_context_policy=t.PlanContextPolicyV2(policy='auto_plan_world', graph_source='reviewed_native_graph')),
        claim_native_plan_request=lambda **_kwargs: None, rules_runtime=None, failure=None, context_capture=None,
        prepare_deferred_plan_query=prepare_graph, plan_graph_resolver_available=True,
        native_source_authority=context.source_authority, stop=lambda: None,
        record_lifecycle=fence.lifecycle, _capture_prepared_prompt=lambda *_args: None)
    harness = PlanJevHarness(decision_transport=Wire(), decision_api_key='synthetic-not-secret')
    with pytest.raises(ReachedBoundary):
        harness.execute(adapter)
    ranking_spans = [span for span in trace.spans if span['name'] == 'native_hybrid_rank']
    if source_use == 'conversation_only':
        assert order == ['conversation_only']
        assert ranking_spans == []
    else:
        rank_span, = ranking_spans
        attributes = rank_span['attributes']
        assert all(attributes[name] >= 0 for name in ('mpnet_ms', 'bm25_ms', 'fusion_ms', 'ettin_ms'))
        assert attributes['mpnet_order'] == attributes['fusion_order'] == attributes['ettin_order'] == attributes['seed_order']
        assert order == ['prepare_source', 'authorize_seed_read', 'capture_source', 'index', 'mpnet', 'ettin',
            'settle_seed_read', 'authorize_jev', 'jev_http', 'authorize', 'start', 'open_graph', 'fail']
        from application_state.agent_conversation.native_plan_graph_need import (
            NativePlanGraphNeedObservedV1, validate_pending_graph,
        )
        execution_record = fence.turn.graph_context_execution
        selected, = [event for event in execution_record.events if type(event) is NativePlanGraphNeedObservedV1]
        assert selected.kept_seed_aliases == ('p1',)
        forged = execution_record.model_copy(update={'events': [
            event.model_copy(update={'kept_seed_aliases': ('p2',)}) if event is selected else event
            for event in execution_record.events
        ]})
        with pytest.raises(ValueError, match='differs from its authorized SDK result'):
            validate_pending_graph(context, forged)


def actual_closed_execution():
    from uuid import uuid4
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQueryClosedV1
    from tests.test_surface_native_execution import execution
    context, record, auth, lifecycle, observed = actual_need_execution()
    closed = NativePlanGraphQueryClosedV1(event_id=uuid4(), sequence=4, need_event_id=observed.event_id,
        pending_query_sha256=observed.parent.pending_query_sha256)
    retained = execution(context.context_receipt_sha256, record.policy, [auth, *lifecycle, observed, closed])
    return context, retained


def test_no_graph_closure_roundtrips_through_actual_execution_and_context_validation():
    from application_state.agent_conversation.native_execution import validate_context_binding
    context, retained = actual_closed_execution()
    assert validate_context_binding(context, retained) == retained
    reopened = type(retained).model_validate_json(retained.model_dump_json(by_alias=True))
    assert validate_context_binding(context, reopened) == retained


def test_no_graph_writer_projection_does_not_claim_complete_graph():
    from application_state.agent_conversation.native_writer import model_frame
    context, retained = actual_closed_execution()
    frame = model_frame(context, retained)
    assert frame['native_statements']['status'] == 'not_requested'
    assert frame['native_statements']['statements'] == []
    assert frame['native_assertions'] is None
    assert frame['native_body_evidence']['coverage']['global_completeness'] == 'not_established'


def test_graph_settlement_requires_exact_started_query_and_pinned_authority():
    from uuid import uuid4
    from application_state.agent_conversation.native_plan_assertions import NativePlanQueryV2
    from application_state.agent_conversation.native_plan_graph_need import (
        NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryStartedV1, NativePlanGraphQuerySettledV1,
        NativePlanGraphQueryFailedV1, validate_pending_graph,
    )
    from tests.test_surface_native_context import wire
    context, execution, observed = pending_execution('require_graph')
    grant = NativePlanGraphQueryAuthorizedV1(event_id=uuid4(), sequence=4, need_event_id=observed.event_id,
        pending_query_sha256=observed.parent.pending_query_sha256)
    start = NativePlanGraphQueryStartedV1(event_id=uuid4(), sequence=5, authorization_event_id=grant.event_id)
    data = wire('plan')['native_query']; data['authority']['scope_mode'] = 'world'; data['authority']['campaign_id'] = None
    query = NativePlanQueryV2.model_validate(data)
    settled = NativePlanGraphQuerySettledV1(event_id=uuid4(), sequence=6, started_event_id=start.event_id, query=query)
    execution.events.extend([grant, start, settled])
    assert validate_pending_graph(context, execution) == query
    bad = query.model_copy(update={'question': 'Different question'})
    execution.events[-1] = settled.model_copy(update={'query': bad})
    with pytest.raises(ValueError, match='pinned authority or question'):
        validate_pending_graph(context, execution)
    execution.events[-1] = NativePlanGraphQueryFailedV1(event_id=uuid4(), sequence=6,
        started_event_id=start.event_id, reason='uncertain_owner_result')
    assert validate_pending_graph(context, execution) == context.native_query
    execution.events.append(settled.model_copy(update={'sequence': 7}))
    with pytest.raises(ValueError):
        validate_pending_graph(context, execution)


@pytest.mark.parametrize('event_name', [
    'BuildAuthoredReferenceAuthorizedV2', 'BuildAuthoredReferenceReadV2', 'BuildAuthoredReferenceReadV3',
])
def test_authored_graph_access_before_settlement_is_rejected(event_name):
    from application_state.agent_conversation import authored_graph_references as refs
    from application_state.agent_conversation.native_plan_graph_need import validate_pending_graph
    context, execution, _ = pending_execution('require_graph')
    execution.events.append(getattr(refs, event_name).model_construct(sequence=4))
    with pytest.raises(ValueError, match='prior exact query settlement'):
        validate_pending_graph(context, execution)


def test_graph_reads_before_settlement_are_rejected():
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.native_plan_graph_need import validate_pending_graph
    context, execution, _ = pending_execution('require_graph')
    execution.events.append(t.NativePlanStatementReadAuthorizedV1.model_construct(sequence=4))
    with pytest.raises(ValueError, match='prior exact query settlement'):
        validate_pending_graph(context, execution)


def test_unobserved_authorization_must_already_match_original_work_and_wire():
    from application_state.agent_conversation.native_plan_graph_need import validate_pending_graph
    context, execution, _ = pending_execution('no_graph')
    auth = execution.events[0]
    execution.events = [auth]
    assert validate_pending_graph(context, execution) == context.native_query
    execution.events = [auth.model_copy(update={'envelope_sha256': 'f'*64})]
    with pytest.raises(ValueError, match='exact prepared parent'):
        validate_pending_graph(context, execution)
    execution.events = [auth.model_copy(update={'parent_json': auth.parent_json.replace('unplayed possibility', 'changed possibility')})]
    with pytest.raises(ValueError, match='committed request'):
        validate_pending_graph(context, execution)


# The fixture supplies a unique synthetic World; the retained-clone runner owns
# the App database and does not reset or enumerate its contents.
from tests.test_agent_native_corpus_sources import source_adapter, lane  # noqa: E402,F401


def _admitted_pending_turn(source_adapter, monkeypatch, *, intent_first=False):
    from uuid import uuid4
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.native_context import NativePlanGraphQueryPendingV1, PlanWorkContextV1
    from application_state.agent_conversation.native_plan_statements import NativePlanQueryAuthorityV1
    from apps.live_control_server.services import agent_turn_service as owner, plan_source_turn
    from tests.test_surface_native_context import provenance_for
    a = source_adapter
    monkeypatch.setattr('apps.live_control_server.services.build_related_pages.discover', lambda *_a, **_k: [])
    request = a.request.model_copy(update={'plan_context_policy': t.PlanContextPolicyV2(
        policy='auto_plan_world', graph_source='reviewed_native_graph')})
    intent = owner._submitted_turn_intent(request, world_id=a.world_id)
    work_context = PlanWorkContextV1(plan_basis=plan_source_turn._plan_basis(a.work),
        plan_context_policy=request.plan_context_policy, playable_target=None)
    provenance = provenance_for(work_context).model_copy(update={'surface_instance_id': request.surface.instance_id})
    authority = a.native_source_authority
    graph_authority = NativePlanQueryAuthorityV1(**{k: getattr(authority, k) for k in (
        'managed_world_id', 'native_world_id', 'binding_version', 'revision_id', 'domain_ref', 'profile_ref',
        'acquisition_epoch')}, scope_mode='world', campaign_id=None)
    if intent_first:
        from application_state.agent_conversation.native_context import NativePlanSourcePendingV1

        authority = NativePlanSourcePendingV1(managed_world_id=a.world_id)
        graph_authority = None
    pending = NativePlanGraphQueryPendingV1(authority=graph_authority, question=request.message)
    receipt, execution, _ = plan_source_turn.freeze_plan_request(request, a.work, None, a.budget,
        authority=authority, native_query=pending, provenance=provenance, submitted_intent=intent, dialogue=())
    service = a.service
    pointer = service.get_world_pointer(a.world_id)
    conversation = service.new_conversation(t.ConversationCommand(world_id=a.world_id, command_id=uuid4(),
        expected_pointer_revision=pointer.revision, expected_active_conversation_id=pointer.active_conversation_id))
    submission = t.TurnSubmission(world_id=a.world_id, conversation_id=conversation.conversation_id,
        idempotency_key=owner._turn_idempotency_key(a.world_id, request.turn_id), expected_conversation_revision=1,
        user_text=request.message, provenance=provenance, submitted_intent_v2=intent,
        graph_context_receipt=receipt, graph_context_execution=execution)
    created = service.accept_turn(submission)
    reopened = service.inspect_turn(world_id=a.world_id, turn_id=created.turn_id)
    assert reopened.graph_context_receipt == receipt
    assert reopened.graph_context_execution == execution
    return service, created


@pytest.mark.parametrize('source_adapter', [{'unique_world': True, 'sources': [('first', '# Synthetic\n')]}], indirect=True)
def test_pending_receipt_is_admitted_and_reopened_from_app_database(source_adapter, monkeypatch):
    _admitted_pending_turn(source_adapter, monkeypatch)


@pytest.mark.parametrize('source_adapter', [{'unique_world': True, 'sources': [('first', '# Synthetic\n')]}], indirect=True)
@pytest.mark.parametrize('event_class', [
    'NativePlanGraphNeedAuthorizedV1', 'NativePlanGraphNeedObservedV1', 'NativePlanGraphQueryAuthorizedV1',
    'NativePlanGraphQueryStartedV1', 'NativePlanGraphQueryClosedV1', 'NativePlanGraphQueryFailedV1',
    'NativePlanGraphQuerySettledV1',
])
def test_materialized_plan_graph_events_are_refused_without_persistence(source_adapter, monkeypatch, event_class):
    from uuid import uuid4
    from application_state.agent_conversation import native_plan_graph_need, native_retrieval
    from application_state.errors import ApplicationStateValidationError
    service, created = _admitted_pending_turn(source_adapter, monkeypatch)
    turn = service.claim_turn(created.world_id, created.conversation_id, created.turn_id,
        expected_revision=created.revision).turn
    event_type = getattr(native_plan_graph_need, event_class, None) or getattr(native_retrieval, event_class)
    event = event_type.model_construct(event_id=uuid4(), sequence=0)
    with pytest.raises(ApplicationStateValidationError, match='producer is not active'):
        service._append_graph_execution_event(turn.world_id, turn.conversation_id, turn.turn_id,
            expected_revision=turn.revision, expected_attempt=turn.attempt, event=None,
            duplicate_key='event_id', native_source_materializer=lambda _conn, _turn: event)
    reopened = service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
    assert reopened.revision == turn.revision
    assert reopened.graph_context_execution == turn.graph_context_execution
    # Model an already-known event to prove the refusal happens before the
    # duplicate-return shortcut. The actual database remains unchanged.
    duplicate_execution = turn.graph_context_execution.model_copy(update={'events': [event]})
    duplicate_turn = turn.model_copy(update={'graph_context_execution': duplicate_execution})
    with monkeypatch.context() as patch:
        patch.setattr(service, '_lock_execution_append_turn', lambda *_args: duplicate_turn)
        with pytest.raises(ApplicationStateValidationError, match='producer is not active'):
            service._append_graph_execution_event(turn.world_id, turn.conversation_id, turn.turn_id,
                expected_revision=turn.revision, expected_attempt=turn.attempt, event=None,
                duplicate_key='event_id', native_source_materializer=lambda _conn, _turn: event)
    reopened = service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
    assert reopened.revision == turn.revision
    assert reopened.graph_context_execution == turn.graph_context_execution


def test_typed_execution_settles_exact_graph_query_and_rejects_late_failure():
    from uuid import uuid4
    from application_state.agent_conversation.native_execution import effective_native_query, validate_context_binding
    from application_state.agent_conversation.native_plan_assertions import NativePlanQueryV2
    from application_state.agent_conversation.native_plan_graph_need import (
        NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryStartedV1,
        NativePlanGraphQuerySettledV1, NativePlanGraphQueryFailedV1,
    )
    from tests.test_surface_native_context import wire
    from tests.test_surface_native_execution import execution
    context, record, auth, lifecycle, observed = actual_need_execution('require_graph')
    grant = NativePlanGraphQueryAuthorizedV1(event_id=uuid4(), sequence=4, need_event_id=observed.event_id,
        pending_query_sha256=observed.parent.pending_query_sha256)
    start = NativePlanGraphQueryStartedV1(event_id=uuid4(), sequence=5, authorization_event_id=grant.event_id)
    data = wire('plan')['native_query']; data['authority']['scope_mode'] = 'world'; data['authority']['campaign_id'] = None
    query = NativePlanQueryV2.model_validate(data)
    settlement = NativePlanGraphQuerySettledV1(event_id=uuid4(), sequence=6, started_event_id=start.event_id, query=query)
    events = [auth, *lifecycle, observed, grant, start, settlement]
    retained = execution(context.context_receipt_sha256, record.policy, events)
    assert validate_context_binding(context, retained) == retained
    assert effective_native_query(context, retained) == query
    failure = NativePlanGraphQueryFailedV1(event_id=uuid4(), sequence=7,
        started_event_id=start.event_id, reason='uncertain_owner_result')
    with pytest.raises(ValueError):
        invalid = execution(context.context_receipt_sha256, record.policy, [*events, failure])
        validate_context_binding(context, invalid)


def test_no_graph_closure_cannot_discard_explicit_authored_graph_reference(monkeypatch):
    from types import SimpleNamespace
    from uuid import uuid4
    from application_state.agent_conversation import authored_graph_references as refs
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQueryClosedV1, validate_pending_graph
    context, execution, observed = pending_execution('no_graph')
    authored = refs.AuthoredGraphReferenceV1.model_construct()
    monkeypatch.setattr(refs, 'native_references', lambda _execution: SimpleNamespace(references=(authored,)))
    execution.events.append(NativePlanGraphQueryClosedV1(event_id=uuid4(), sequence=4,
        need_event_id=observed.event_id, pending_query_sha256=observed.parent.pending_query_sha256))
    with pytest.raises(ValueError, match='authored Graph references'):
        validate_pending_graph(context, execution)


def test_graph_need_first_provider_is_still_bounded_by_frozen_allowance():
    from application_state.agent_conversation import types as t
    context, record, auth, _, _ = actual_need_execution()
    t.validate_provider_envelope_accounting(context.assembled_input, record, auth)
    with pytest.raises(ValueError, match='context window'):
        t.validate_provider_envelope_accounting(context.assembled_input, record,
            auth.model_copy(update={'input_tokens': context.assembled_input.context_window_limit + 1}))


def no_graph_writer_prefix():
    from uuid import uuid4
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.native_execution import NativePlanOpeningSelectedV1, validate_context_binding
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQueryStartedV1
    from application_state.agent_conversation.native_retrieval import NativePlanOpeningAuthorizedV1
    from application_state.agent_conversation.native_writer import model_frame
    from tests.test_surface_native_execution import controller, execution, native_writer, outcomes
    context, closed = actual_closed_execution()
    policy = closed.policy
    base = controller('plan', policy, sequence=5, semantic=True)
    opening = NativePlanOpeningAuthorizedV1.model_validate(base.model_dump(mode='json') | {
        'kind': 'native_plan_opening_authorized_v1'})
    selected = NativePlanOpeningSelectedV1(event_id=uuid4(), sequence=8,
        context_receipt_sha256=context.context_receipt_sha256, execution_policy_sha256=closed.execution_policy_sha256,
        decision_request_id=opening.decision_request_id, controller_attempt_id=opening.provider_attempt_id,
        controller_envelope_sha256=opening.envelope_sha256, controller_response_sha256='a'*64,
        parent_request_sha256=opening.parent_request_sha256, requested_work='discuss',
        target_capture_sha256=None, original_capture_sha256=None, placement_catalog_sha256=None,
        placement_selector=None, original_capture=None, placement_catalog=None,
        operation='finish_retrieval', selected_handles=[], post_read_plan='finish_if_selected_reads_succeed')
    before_writer = execution(context.context_receipt_sha256, policy,
        [*closed.events, opening, *outcomes(opening, 6), selected])
    return context, before_writer


def test_no_graph_writer_authorization_roundtrips_and_rejects_late_graph_events():
    from uuid import uuid4
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.native_execution import validate_context_binding
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQueryStartedV1
    from application_state.agent_conversation.native_writer import model_frame
    from tests.test_surface_native_execution import execution, native_writer
    context, before_writer = no_graph_writer_prefix()
    policy = before_writer.policy
    frame = model_frame(context, before_writer)
    writer = native_writer('plan', policy, sequence=9).model_copy(update={'frame_sha256': t.canonical_sha256(frame)})
    retained = execution(context.context_receipt_sha256, policy, [*before_writer.events, writer])
    assert validate_context_binding(context, retained) == retained
    reopened = type(retained).model_validate_json(retained.model_dump_json(by_alias=True))
    assert validate_context_binding(context, reopened) == retained
    late = NativePlanGraphQueryStartedV1(event_id=uuid4(), sequence=10, authorization_event_id=uuid4())
    with pytest.raises(ValueError):
        bad = execution(context.context_receipt_sha256, policy, [*retained.events, late])
        validate_context_binding(context, bad)


def _pending_graph_allows_exact_authored_reference_after_query_settlement(monkeypatch, support=None):
    from uuid import uuid4
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.authored_graph_references import AuthoredGraphReferenceV1, AuthoredReferencesV2
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    from application_state.agent_conversation.native_execution import validate_context_binding
    from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV3
    from application_state.agent_conversation.native_plan_graph_need import (
        NativePlanGraphNeedInputV1, NativePlanGraphNeedObservedV1, NativePlanGraphQueryAuthorizedV1,
        NativePlanGraphQueryStartedV1, NativePlanGraphQuerySettledV1, canonical_wire,
    )
    from application_state.agent_conversation.native_plan_opening import request_manifest
    from application_state.agent_conversation.native_retrieval import NativePlanGraphNeedAuthorizedV1
    from tests.test_surface_native_context import WORK_MARKDOWN, seal, wire
    from tests.test_surface_native_execution import controller, execution, outcomes
    context, record = current_pending_context()
    authority = context.native_query.authority
    ref = AuthoredGraphReferenceV1(managed_world_id=authority.managed_world_id,
        native_world_id=authority.native_world_id, binding_version=authority.binding_version,
        graph_revision=authority.revision_id, node_id=support.assertion.subject_entity_id if support else 'ent:synthetic', label='Synthetic selected object')
    refs = AuthoredReferencesV2(references=(ref,))
    data = record.policy.action.intent.model_dump(mode='json', by_alias=True)
    data.update(schema='dmb_agent_submitted_turn_intent_v3', authored_references=refs.model_dump(mode='json', by_alias=True))
    intent = t.SubmittedTurnIntentV3.model_validate(data)
    action = record.policy.action.model_copy(update={'intent': intent})
    policy = record.policy.model_copy(update={'action': action})
    admission = context.assembled_input.model_copy(update={'submitted_intent_sha256': t.canonical_sha256(intent)})
    manifest = request_manifest(action=action, work_context=context.work_context,
        source_authority_sha256=policy.source_authority_sha256, native_query_sha256=policy.native_query_sha256,
        provenance_sha256=context.provenance_sha256, provider_roles=policy.provider_roles,
        provider_input_accounting=policy.provider_input_accounting, admission=admission)
    admission = admission.model_copy(update={'manifest_sha256': t.canonical_sha256(manifest)})
    raw_context = context.model_dump(mode='json', by_alias=True)
    raw_context['assembled_input'] = admission.model_dump(mode='json', by_alias=True)
    context = SurfaceNativeContextReceiptV1.model_validate(seal(raw_context))
    record = execution(context.context_receipt_sha256, policy)
    capture = t.BuildAuthoredReferencesCapturedV1(kind='build_authored_references_captured_v1', event_id=uuid4(),
        sequence=0, references=refs, read_graph_revision=authority.revision_id, turn_id=uuid4(),
        conversation_id=uuid4(), attempt=1, submitted_intent_fingerprint=t.submitted_turn_intent_fingerprint_v2(intent))
    value = NativePlanGraphNeedInputV1(pending_query_sha256=t.canonical_sha256(context.native_query),
        admission_sha256=t.canonical_sha256(admission), question=intent.message, dialogue=(), current_work=WORK_MARKDOWN)
    base = controller('plan', policy, sequence=1, semantic=True)
    auth = NativePlanGraphNeedAuthorizedV1.model_validate(base.model_dump(mode='json') | {
        'kind': 'native_plan_graph_need_authorized_v1', 'parent_request_sha256': value.digest,
        'parent_json': value.model_dump_json(by_alias=True),
        'envelope_sha256': sha256(canonical_wire(value, expected_model=base.model)).hexdigest()})
    typed = result(answers={'graph_need': ChoiceDecisionAnswer(selected='require_graph')})
    typed = typed.model_copy(update={'observation': typed.observation.model_copy(update={
        'resolved_model': auth.model, 'response_model': auth.model})})
    raw = typed.model_dump_json()
    observed = NativePlanGraphNeedObservedV1(event_id=uuid4(), sequence=4,
        controller_attempt_id=auth.provider_attempt_id, decision_request_id=auth.decision_request_id,
        context_receipt_sha256=context.context_receipt_sha256, execution_policy_sha256=record.execution_policy_sha256,
        parent=value, envelope_sha256=auth.envelope_sha256, result_json=raw,
        result_sha256=sha256(raw.encode()).hexdigest(), choice='require_graph')
    grant = NativePlanGraphQueryAuthorizedV1(event_id=uuid4(), sequence=5, need_event_id=observed.event_id,
        pending_query_sha256=value.pending_query_sha256)
    start = NativePlanGraphQueryStartedV1(event_id=uuid4(), sequence=6, authorization_event_id=grant.event_id)
    query_data = wire('plan')['native_query']; query_data['schema'] = 'dmb_native_graph_query_v3'
    query_data['authority']['scope_mode'] = 'world'; query_data['authority']['campaign_id'] = None
    matches = [] if support is None else [{'assertion_id': support.assertion.assertion_id,
        'subject_entity_id': ref.node_id, 'discovered_entity_ids': [ref.node_id],
        'assertion_sha256': t.canonical_sha256(support.assertion), 'label': 'Synthetic supported assertion'}]
    query_data['authored_targets'] = [{'node_id': ref.node_id, 'selection_revision_id': ref.graph_revision,
        'matches': [], 'assertion_matches': matches, 'status': 'complete', 'gap_codes': []}]
    query = NativeGraphQueryV3.model_validate(query_data)
    settlement = NativePlanGraphQuerySettledV1(event_id=uuid4(), sequence=7, started_event_id=start.event_id, query=query)
    retained = execution(context.context_receipt_sha256, policy, [capture, auth, *outcomes(auth, 2), observed, grant, start, settlement])
    assert validate_context_binding(context, retained) == retained
    assert validate_context_binding(context, type(retained).model_validate_json(retained.model_dump_json(by_alias=True))) == retained
    from application_state.agent_conversation.authored_graph_references import BuildAuthoredReferenceAuthorizedV2, BuildAuthoredReferenceReadV2
    authored_grant = BuildAuthoredReferenceAuthorizedV2(event_id=uuid4(), sequence=8, capture_event_id=capture.event_id,
        node_id=ref.node_id, context_receipt_sha256=context.context_receipt_sha256,
        execution_policy_sha256=retained.execution_policy_sha256, query_sha256=query.sha256)
    authored_read = BuildAuthoredReferenceReadV2(event_id=uuid4(), sequence=9, capture_event_id=capture.event_id,
        authorization_event_id=authored_grant.event_id, node_id=ref.node_id,
        statement_reads=(), assertion_reads=(support,) if support else (), unavailable_statement_ids=(), unavailable_assertion_ids=(), status='complete')
    with_read = execution(context.context_receipt_sha256, policy, [*retained.events, authored_grant, authored_read])
    assert validate_context_binding(context, with_read) == with_read
    assert validate_context_binding(context, type(with_read).model_validate_json(with_read.model_dump_json(by_alias=True))) == with_read
    if support is not None:
        altered = authored_read.model_copy(update={'assertion_reads': ()})
        bad_support = execution(context.context_receipt_sha256, policy, [*retained.events, authored_grant, altered])
        with pytest.raises(ValueError, match='support inventory'):
            validate_context_binding(context, bad_support)
        return
    from types import SimpleNamespace
    from apps.live_control_server.services import native_graph_reads
    from tests.test_native_corpus_source_access import GM
    binding = object()
    core = SimpleNamespace(query=query, repository=object(), pinned=(object(), SimpleNamespace(source_view=object()), None, None),
        binding=binding, resolve_binding=lambda _world: binding)
    monkeypatch.setattr(native_graph_reads, 'EvidenceReadService',
        lambda: SimpleNamespace(get_assertions_evidence=lambda _ctx, ids: () if not ids else pytest.fail('Unexpected evidence read')))
    captured = native_graph_reads.read_authored_reference(core, authored_grant, GM)
    assert captured.query_sha256 == query.sha256 and captured.node_id == ref.node_id
    assert not captured.statement_reads and not captured.assertion_reads
    bad_grant = authored_grant.model_copy(update={'query_sha256': policy.native_query_sha256})
    bad = execution(context.context_receipt_sha256, policy, [*retained.events, bad_grant, authored_read])
    with pytest.raises(ValueError, match='exact settled query digest'):
        validate_context_binding(context, bad)


def test_pending_graph_allows_exact_authored_reference_after_query_settlement(monkeypatch):
    _pending_graph_allows_exact_authored_reference_after_query_settlement(monkeypatch)


def test_pending_graph_roundtrip_preserves_nonempty_core_support(monkeypatch, core_read):
    # The Core fixture supplies real supported assertion bytes. The synthetic
    # target catalog then exercises the complete pending receipt and event join.
    _pending_graph_allows_exact_authored_reference_after_query_settlement(monkeypatch, core_read)


def test_no_graph_writer_reconstructs_actual_sdk_request_without_false_graph_evidence():
    import asyncio
    from application_state.agent_conversation.native_writer import model_frame, model_work_frame, verify_input_records
    from tests.test_surface_native_writer import actual_sdk_request, authorize, work_submission
    context, prefix = no_graph_writer_prefix()
    from application_state.agent_conversation.native_evidence_view import semantic_frame as evidence_view
    from application_state.agent_conversation.native_plan_work_view import semantic_frame as work_view
    frame = model_frame(context, prefix)
    work = work_submission(context, prefix)
    rendered_work = work_view(model_work_frame(context, prefix, **work), prefix)
    rendered_frame = evidence_view(frame)
    raw = asyncio.run(actual_sdk_request(rendered_frame, work_frame=rendered_work))
    retained, authorization = authorize(context, prefix, raw, rendered_frame)
    supports = verify_input_records(context, retained, authorization, raw, **work)
    assert supports.frame['native_statements']['status'] == 'not_requested'
    assert not supports.native_statements and not supports.native_assertions
    reopened = type(retained).model_validate_json(retained.model_dump_json(by_alias=True))
    assert verify_input_records(context, reopened, authorization, raw, **work) == supports


def test_no_graph_current_plan_prose_reconstructs_from_actual_sdk_request():
    import asyncio
    import httpx
    from openai import AsyncOpenAI
    from application_state.agent_conversation.native_evidence_view import render_plan_evidence, semantic_frame as evidence_view
    from application_state.agent_conversation.native_plan_work_view import semantic_frame as work_view
    from application_state.agent_conversation.native_writer import model_frame, model_work_frame, verify_input_records
    from tests.test_surface_native_writer import authorize, work_submission
    context, prefix = no_graph_writer_prefix()
    work = work_submission(context, prefix)
    rendered_frame = evidence_view(model_frame(context, prefix, passages_only=True))
    rendered_work = work_view(model_work_frame(context, prefix, **work), prefix)
    prose = render_plan_evidence(rendered_frame, rendered_work)
    assert 'Graph knowledge' not in prose
    sent = []
    def capture(request):
        sent.append(request.content.decode())
        return httpx.Response(200, request=request, json={'id': 'resp_synthetic', 'object': 'response',
            'created_at': 1, 'model': 'gpt-6-luna', 'status': 'completed', 'output': []})
    async def request():
        async with AsyncOpenAI(api_key='synthetic-not-secret', http_client=httpx.AsyncClient(
                transport=httpx.MockTransport(capture))) as client:
            await client.responses.create(model='gpt-6-luna', input=[{'role': 'user', 'content': prose}],
                tools=[], stream=False, max_output_tokens=4096)
    asyncio.run(request())
    assert len(sent) == 1
    retained, authorization = authorize(context, prefix, sent[0], rendered_frame)
    supports = verify_input_records(context, retained, authorization, sent[0], **work)
    assert supports.frame['native_statements']['status'] == 'not_requested'
    assert not supports.native_statements and not supports.native_assertions
    from application_state.agent_conversation.native_completion import normalize_candidate
    candidate = {'schema': supports.frame['answer_policy'], 'answer_segments': [
        {'kind': 'proposal', 'label': 'invented_idea', 'text': 'A quiet harbor.'}],
        'limitations': [], 'requested_detail_gaps': []}
    completion = normalize_candidate(candidate, context, retained, authorization, supports)
    assert not completion.native_body_citations and not completion.native_clause_citations
    assert not completion.native_assertion_citations
    assert all(getattr(segment, 'kind', None) != 'limitation' for segment in completion.answer_segments)
    from uuid import uuid4
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.native_completion import validate_retained_completion
    from tests.test_surface_native_execution import execution
    start = t.ProviderOutcomeEventV1(kind='provider_outcome', event_id=uuid4(), sequence=len(retained.events),
        provider_attempt_id=authorization.provider_attempt_id, outcome='sdk_entered')
    received = t.ProviderOutcomeEventV1(kind='provider_outcome', event_id=uuid4(), sequence=start.sequence + 1,
        provider_attempt_id=authorization.provider_attempt_id, outcome='response_received',
        request_id='synthetic-response', response_sha256='c'*64)
    binding = t.CompletionBindingEventV1(kind='completion_binding', event_id=uuid4(), sequence=received.sequence + 1,
        provider_attempt_id=authorization.provider_attempt_id, completion_sha256=t.canonical_sha256(completion),
        claim_graph_event_ids={})
    finished = execution(context.context_receipt_sha256, retained.policy, [*retained.events, start, received, binding])
    reopened = type(finished).model_validate_json(finished.model_dump_json(by_alias=True))
    validate_retained_completion(completion, context, reopened, authorization.provider_attempt_id, {})


@pytest.mark.parametrize('event_class', [
    'NativePlanGraphNeedAuthorizedV1', 'NativePlanGraphNeedObservedV1', 'NativePlanGraphQueryAuthorizedV1',
    'NativePlanGraphQueryStartedV1', 'NativePlanGraphQueryClosedV1', 'NativePlanGraphQueryFailedV1',
    'NativePlanGraphQuerySettledV1', 'NativePlanGraphClarificationEventV1',
    'NativePlanSeedReadAuthorizedV1', 'NativePlanSeedReadSettledV1',
])
def test_reader_only_generic_append_refuses_new_graph_events_before_database(event_class):
    from uuid import uuid4
    from application_state.agent_conversation import AgentConversationService, native_plan_graph_need, native_retrieval
    from application_state.errors import ApplicationStateValidationError
    event_type = getattr(native_plan_graph_need, event_class, None) or getattr(native_retrieval, event_class)
    event = event_type.model_construct()
    service = AgentConversationService()
    with pytest.raises(ApplicationStateValidationError, match='producer is not active'):
        service._append_graph_execution_event('synthetic-world', uuid4(), uuid4(), expected_revision=1,
            expected_attempt=1, event=event, duplicate_key='event_id')


def test_forged_settlement_cannot_extend_legacy_receipt_authority():
    from uuid import uuid4
    from application_state.agent_conversation.native_execution import validate_context_binding
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQuerySettledV1
    from tests.test_surface_native_execution import component, execution
    context, record = component('plan')
    forged = NativePlanGraphQuerySettledV1(event_id=uuid4(), sequence=0,
        started_event_id=uuid4(), query=context.native_query)
    candidate = execution(context.context_receipt_sha256, record.policy, [forged])
    with pytest.raises(ValueError, match='require a pending Plan query'):
        validate_context_binding(context, candidate)


def test_forged_legacy_turn_is_rejected_before_authored_materialization():
    from types import SimpleNamespace
    from uuid import uuid4
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQuerySettledV1
    from tests.application_state.test_native_corpus_sources import source_turn
    from tests.test_surface_native_context import provenance_for
    from tests.test_surface_native_execution import component, execution
    context, record = component('plan')
    forged = NativePlanGraphQuerySettledV1(event_id=uuid4(), sequence=0,
        started_event_id=uuid4(), query=context.native_query)
    candidate = execution(context.context_receipt_sha256, record.policy, [forged])
    intent = record.policy.action.intent
    provenance = provenance_for(context.work_context).model_copy(update={'surface_instance_id': intent.surface_instance_id})
    submission = SimpleNamespace(conversation_id=uuid4(), world_id=intent.world_id, idempotency_key=uuid4(),
        user_text=intent.message, provenance=provenance, submitted_intent_v2=intent,
        graph_context_receipt=context, graph_context_execution=candidate)
    materializations = []
    def materialize(_grant):
        materializations.append(True)
    with pytest.raises(ValueError, match='require a pending Plan query'):
        turn = source_turn(submission)  # Same typed Turn reconstruction used by the locked APP read owner.
        from application_state.agent_conversation.authored_graph_references import observe_native_reference
        observe_native_reference(turn, event_id=uuid4(), authorization_event_id=uuid4(), materialize=materialize)
    assert not materializations


def test_settled_authored_core_read_keeps_nonempty_support_and_rejects_substitution(application_state_dsn, tmp_path, monkeypatch):
    from uuid import uuid4
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.authored_graph_references import (
        AuthoredGraphReferenceV1, AuthoredReferencesV2, BuildAuthoredReferenceAuthorizedV2,
        BuildAuthoredReferenceReadV2, validate_native_context, validate_native_execution,
    )
    from application_state.agent_conversation.native_execution import NativePlanActionV2
    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQuerySettledV1
    from apps.live_control_server.services.native_graph_reads import prepare_query, read_authored_reference
    from tests.test_native_plan_assertions import publish
    from tests.test_native_plan_statements import bound
    from tests.test_source_statements import make_lane, GM
    from tests.test_surface_native_execution import component, execution
    lane = make_lane(tmp_path, monkeypatch, narrow=True)
    publish(lane)
    world = lane.world.world_id
    ref = AuthoredGraphReferenceV1(managed_world_id=world, native_world_id=world, binding_version=1,
        graph_revision=lane.repo.get_head(world).head_revision_id, node_id=lane.ids['B'], label='Synthetic object')
    refs = AuthoredReferencesV2(references=(ref,))
    core, query = prepare_query(world, 'What did B do?', GM, repository=lane.repo,
        resolve_binding=lambda _: bound(lane), authored_references=refs)
    target, = query.authored_targets
    assert target.assertion_matches
    _, old = component('plan')
    raw_intent = old.policy.action.intent.model_dump(mode='json', by_alias=True)
    raw_intent.update(schema='dmb_agent_submitted_turn_intent_v3', world_id=world,
        message=query.question, authored_references=refs.model_dump(mode='json', by_alias=True))
    intent = t.SubmittedTurnIntentV3.model_validate(raw_intent)
    action = NativePlanActionV2.model_validate(old.policy.action.model_dump(mode='json', by_alias=True) | {'action_version': 'plan_saved_authored_pages_v2', 'intent': intent.model_dump(mode='json', by_alias=True), 'related_page_catalog': []})
    policy = old.policy.model_copy(update={'action': action, 'native_query_sha256': 'a'*64})
    root = execution('b'*64, policy)
    capture = t.BuildAuthoredReferencesCapturedV1(kind='build_authored_references_captured_v1', event_id=uuid4(),
        sequence=0, references=refs, read_graph_revision=query.authority.revision_id, turn_id=uuid4(),
        conversation_id=uuid4(), attempt=1, submitted_intent_fingerprint=t.submitted_turn_intent_fingerprint_v2(intent))
    settlement = NativePlanGraphQuerySettledV1(event_id=uuid4(), sequence=1, started_event_id=uuid4(), query=query)
    grant = BuildAuthoredReferenceAuthorizedV2(event_id=uuid4(), sequence=2, capture_event_id=capture.event_id,
        node_id=ref.node_id, context_receipt_sha256=root.context_receipt_sha256,
        execution_policy_sha256=root.execution_policy_sha256, query_sha256=query.sha256)
    support = read_authored_reference(core, grant, GM)
    assert support.assertion_reads and not support.unavailable_assertion_ids
    read = BuildAuthoredReferenceReadV2(event_id=uuid4(), sequence=3, capture_event_id=capture.event_id,
        authorization_event_id=grant.event_id, node_id=ref.node_id, statement_reads=support.statement_reads,
        assertion_reads=support.assertion_reads, unavailable_statement_ids=support.unavailable_statement_ids,
        unavailable_assertion_ids=support.unavailable_assertion_ids, status=support.status)
    # This provisional execution is not read authority: the full pending-receipt
    # join is tested separately. Here Core and the record owner compare real supports.
    from types import SimpleNamespace
    provisional = SimpleNamespace(policy=policy, context_receipt_sha256=root.context_receipt_sha256,
        execution_policy_sha256=root.execution_policy_sha256, events=[capture, settlement, grant, read])
    validate_native_execution(provisional)
    validate_native_context(query, provisional)
    altered = read.model_copy(update={'assertion_reads': ()})
    provisional.events[-1] = altered
    with pytest.raises(ValueError, match='support inventory'):
        validate_native_context(query, provisional)


@pytest.mark.parametrize("intent_first", [False, True], ids=["historical", "intent-first"])
def test_pending_plan_citation_projection_uses_only_exact_settled_query(intent_first):
    from types import SimpleNamespace
    from uuid import uuid4
    from application_state.agent_conversation.native_completion import SurfaceNativeCompletionV1
    from application_state.agent_conversation.native_plan_assertions import NativePlanQueryV2
    from application_state.agent_conversation.native_plan_graph_need import (
        NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryStartedV1, NativePlanGraphQuerySettledV1,
    )
    from apps.live_control_server.services.agent_turn_service import _pending_plan_citation_membership
    from tests.test_surface_native_context import wire
    from tests.test_surface_native_execution import execution
    context, record, auth, lifecycle, observed = actual_need_execution('require_graph', intent_first=intent_first)
    offset = len(record.events)
    grant = NativePlanGraphQueryAuthorizedV1(event_id=uuid4(), sequence=offset+4, need_event_id=observed.event_id,
        pending_query_sha256=observed.parent.pending_query_sha256)
    started = NativePlanGraphQueryStartedV1(event_id=uuid4(), sequence=offset+5, authorization_event_id=grant.event_id)
    data = wire('plan')['native_query']; data['authority']['scope_mode'] = 'world'; data['authority']['campaign_id'] = None
    data['discovered_entity_ids'] = ['subject']
    data['assertion_matches'] = [dict(assertion_id='synthetic-assertion', subject_entity_id='subject',
        discovered_entity_ids=['subject'], assertion_sha256='a'*64, label='Synthetic supported assertion')]
    from application_state.agent_conversation.native_corpus import NativeCorpusAuthorityV1

    authority = NativeCorpusAuthorityV1.model_validate(wire('plan')['source_authority']) if intent_first else None
    data['question'] = context.native_query.question
    query = NativePlanQueryV2.model_validate(data)
    settled = NativePlanGraphQuerySettledV1(event_id=uuid4(), sequence=offset+6, started_event_id=started.event_id, query=query, source_authority=authority)
    prefix = execution(context.context_receipt_sha256, record.policy, [*record.events, auth, *lifecycle, observed, grant, started])
    completed = SurfaceNativeCompletionV1.model_construct(producing_provider_attempt_id=uuid4(),
        native_clause_citations=[], native_assertion_citations=[SimpleNamespace(assertion_id='synthetic-assertion', assertion_sha256='a'*64)])
    with pytest.raises(ValueError, match='durable Graph settlement'):
        _pending_plan_citation_membership(context, prefix, completed)
    retained = execution(context.context_receipt_sha256, record.policy, [*prefix.events, settled])
    projection = _pending_plan_citation_membership(context, retained, completed)
    assert projection.context_receipt_sha256 == context.context_receipt_sha256
    assert projection.assertions == [('synthetic-assertion', 'a'*64)]
    if intent_first:
        from application_state.agent_conversation.native_completion import _pending_graph_identity

        assert projection.settled_graph.revision_id == query.authority.revision_id
        assert projection.settled_graph.native_world_id == query.authority.native_world_id
        assert _pending_graph_identity(context, retained) == (
            query.authority.managed_world_id, query.authority.native_world_id, query.authority.revision_id)
        wrong_source = authority.model_copy(update={'revision_id': 'different'})
        changed = settled.model_copy(update={'source_authority': wrong_source})
        wrong_settlement = retained.model_copy(update={'events': [*prefix.events, changed]})
        with pytest.raises(ValueError, match='differs from the acquired source'):
            _pending_plan_citation_membership(context, wrong_settlement, completed)
        with pytest.raises(ValueError, match='no admitted Graph settlement'):
            _pending_graph_identity(context, prefix)
    else:
        assert projection.settled_graph is None
    forged = completed.model_copy(update={'native_assertion_citations': [SimpleNamespace(assertion_id='foreign', assertion_sha256='a'*64)]})
    with pytest.raises(ValueError, match='differ from their durable Graph settlement'):
        _pending_plan_citation_membership(context, retained, forged)


def test_uncertain_graph_clarification_is_exact_bound_terminal():
    from uuid import uuid4
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.native_execution import _join_turn_fields, validate_context_binding
    from application_state.agent_conversation.native_plan_graph_need import (
        GRAPH_NEED_CLARIFICATION_QUESTION, NativePlanGraphClarificationCompletionV1,
        NativePlanGraphClarificationEventV1, NativePlanGraphQueryAuthorizedV1,
    )
    from tests.test_surface_native_execution import execution
    context, record, auth, lifecycle, observed = actual_need_execution('uncertain')
    completion = NativePlanGraphClarificationCompletionV1(context_receipt_sha256=context.context_receipt_sha256,
        observation_event_id=observed.event_id)
    terminal = NativePlanGraphClarificationEventV1(event_id=uuid4(), sequence=4,
        observation_event_id=observed.event_id, completion_sha256=t.canonical_sha256(completion))
    retained = execution(context.context_receipt_sha256, record.policy, [auth, *lifecycle, observed, terminal])
    assert validate_context_binding(context, retained) == retained
    reopened = type(retained).model_validate_json(retained.model_dump_json(by_alias=True))
    _join_turn_fields(context, reopened, completion, GRAPH_NEED_CLARIFICATION_QUESTION)
    with pytest.raises(ValueError, match='exact terminal binding'):
        _join_turn_fields(context, reopened, completion.model_copy(update={'observation_event_id': uuid4()}), GRAPH_NEED_CLARIFICATION_QUESTION)
    with pytest.raises(ValueError, match='exact terminal binding'):
        _join_turn_fields(context, reopened, completion, 'A different question?')
    with pytest.raises(ValueError, match='typed completion'):
        _join_turn_fields(context, reopened, None, None)
    with pytest.raises(ValueError):
        NativePlanGraphClarificationCompletionV1.model_validate_json(completion.model_dump_json().replace(
            GRAPH_NEED_CLARIFICATION_QUESTION, 'Please search my World?'))
    for segments in ([], [completion.answer_segments[0].model_dump()] * 2):
        malformed = completion.model_dump(mode='json', by_alias=True) | {'answer_segments': segments}
        with pytest.raises(ValueError):
            NativePlanGraphClarificationCompletionV1.model_validate(malformed)
    grant = NativePlanGraphQueryAuthorizedV1(event_id=uuid4(), sequence=5,
        need_event_id=observed.event_id, pending_query_sha256=observed.parent.pending_query_sha256)
    with pytest.raises(ValueError):
        invalid = execution(context.context_receipt_sha256, record.policy, [*retained.events, grant])
        validate_context_binding(context, invalid)


@pytest.mark.parametrize('source_adapter', [{'unique_world': True, 'sources': [('first', '# Synthetic\n')]}], indirect=True)
@pytest.mark.parametrize("intent_first", [False, True], ids=["historical", "intent-first"])
def test_reader_reopens_fixture_only_host_clarification_from_app(
        source_adapter, monkeypatch, application_state_dsn, intent_first):
    import psycopg
    from uuid import uuid4
    from application_state.agent_conversation import repository as repo, types as t
    from application_state.agent_conversation.native_plan_graph_need import (
        GRAPH_NEED_CLARIFICATION_QUESTION, NativePlanGraphNeedInputV1, NativePlanGraphNeedObservedV1,
        NativePlanGraphClarificationCompletionV1, NativePlanGraphClarificationEventV1, canonical_wire,
    )
    from application_state.agent_conversation.native_retrieval import NativePlanGraphNeedAuthorizedV1
    from apps.live_control_server.services.agent_turn_service import project_plan_turn_context
    from apps.live_control_server.models.agent_turn import AgentSurfaceNativeContextResponseV1
    from tests.test_surface_native_execution import controller, execution, outcomes
    service, created = _admitted_pending_turn(source_adapter, monkeypatch, intent_first=intent_first)
    turn = service.claim_turn(created.world_id, created.conversation_id, created.turn_id,
        expected_revision=created.revision).turn
    context, policy = turn.graph_context_receipt, turn.graph_context_execution.policy
    parent = NativePlanGraphNeedInputV1(pending_query_sha256=t.canonical_sha256(context.native_query),
        admission_sha256=t.canonical_sha256(context.assembled_input), question=policy.action.intent.message,
        dialogue=(), current_work=source_adapter.work.plan_markdown)
    events = _plan_intent_prefix(context, turn.graph_context_execution) if intent_first else []
    offset = len(events)
    base = controller('plan', policy, sequence=offset, semantic=True)
    auth = NativePlanGraphNeedAuthorizedV1.model_validate(base.model_dump(mode='json') | {
        'kind': 'native_plan_graph_need_authorized_v1', 'parent_request_sha256': parent.digest,
        'parent_json': parent.model_dump_json(by_alias=True),
        'envelope_sha256': sha256(canonical_wire(parent, expected_model=base.model)).hexdigest(),
        'input_estimator': context.assembled_input.tokenizer_name,
        'output_token_reserve': context.assembled_input.output_token_reserve})
    typed = result(answers={'graph_need': ChoiceDecisionAnswer(selected='uncertain')})
    typed = typed.model_copy(update={'observation': typed.observation.model_copy(update={
        'resolved_model': auth.model, 'response_model': auth.model})})
    raw = typed.model_dump_json()
    prefix = execution(context.context_receipt_sha256, policy, [*events, auth, *outcomes(auth, offset + 1)])
    observed = NativePlanGraphNeedObservedV1(event_id=uuid4(), sequence=offset + 3,
        controller_attempt_id=auth.provider_attempt_id, decision_request_id=auth.decision_request_id,
        context_receipt_sha256=context.context_receipt_sha256, execution_policy_sha256=prefix.execution_policy_sha256,
        parent=parent, envelope_sha256=auth.envelope_sha256, result_json=raw,
        result_sha256=sha256(raw.encode()).hexdigest(), choice='uncertain')
    completion = NativePlanGraphClarificationCompletionV1(context_receipt_sha256=context.context_receipt_sha256,
        observation_event_id=observed.event_id)
    terminal = NativePlanGraphClarificationEventV1(event_id=uuid4(), sequence=offset + 4,
        observation_event_id=observed.event_id, completion_sha256=t.canonical_sha256(completion))
    retained = execution(context.context_receipt_sha256, policy, [*prefix.events, observed, terminal])
    # Fixture-only persistence proves the reader; it does not enable a producer.
    with psycopg.connect(application_state_dsn) as conn:
        completed = repo.complete_claimed_turn(conn, world_id=turn.world_id, turn_id=turn.turn_id,
            expected_revision=turn.revision, expected_attempt=turn.attempt, assistant_text=GRAPH_NEED_CLARIFICATION_QUESTION,
            completion=completion, graph_context_execution=retained)
        assert completed is not None
    reopened = service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
    assert reopened.completion == completion and reopened.assistant_text == GRAPH_NEED_CLARIFICATION_QUESTION
    projected = project_plan_turn_context(reopened, delivery_replay=True)
    assert AgentSurfaceNativeContextResponseV1.model_validate_json(projected.model_dump_json(by_alias=True)) == projected
    assert projected.completion == completion and projected.delivery_replay

    with psycopg.connect(application_state_dsn) as conn:
        for field, value in (
            ('observation_event_id', str(uuid4())),
            ('answer_segments', []),
            ('answer_segments', [completion.answer_segments[0].model_dump()] * 2),
        ):
            with pytest.raises(psycopg.errors.CheckViolation) as failed, conn.transaction():
                conn.execute(
                    "UPDATE agent.turn SET completion=jsonb_set(completion, %s, %s::jsonb) "
                    "WHERE turn_id=%s",
                    ([field], json.dumps(value), turn.turn_id),
                )
            assert failed.value.diag.constraint_name == 'agent_turn_lifecycle_check'
    tampered = reopened.model_dump(mode='json', by_alias=True)
    tampered['completion']['observation_event_id'] = str(uuid4())
    with pytest.raises(ValueError):
        t.Turn.model_validate(tampered)


@pytest.mark.parametrize('source_adapter', [
    {'unique_world': True, 'sources': [('first', '# Synthetic\n')]},
], indirect=True)
def test_intent_first_plan_history_reopens_exact_settled_assertion(
        source_adapter, monkeypatch, application_state_dsn, tmp_path):
    from dataclasses import replace
    from uuid import uuid4

    import psycopg

    from application_state.agent_conversation import repository, types as t
    from application_state.agent_conversation.native_completion import SurfaceNativeCompletionV1, _pending_graph_identity
    from application_state.agent_conversation.native_execution import NativePlanOpeningSelectedV1
    from application_state.agent_conversation.native_plan_assertions import citation, object_record_catalog
    from application_state.agent_conversation.native_plan_graph_need import (
        NativePlanGraphQueryAuthorizedV1, NativePlanGraphQuerySettledV1, NativePlanGraphQueryStartedV1,
    )
    from application_state.agent_conversation.native_retrieval import NativePlanOpeningAuthorizedV1
    from application_state.agent_conversation.native_writer import model_frame
    from apps.live_control_server.services import native_graph_reads, plan_source_turn
    from apps.live_control_server.services.agent_source_passages import SourcePassageOpenError
    from apps.live_control_server.services.agent_turn_service import project_plan_turn_context
    from apps.live_control_server.services.native_statement_clause_reads import open_assertion_source
    from tests.test_native_plan_assertions import publish
    from tests.test_native_plan_statements import bound
    from tests.test_source_statements import GM, make_lane
    from tests.test_surface_native_execution import choice, controller, execution, native_writer, outcomes

    adapter = source_adapter
    lane = make_lane(tmp_path, monkeypatch, narrow=True)
    publish(lane)
    binding = bound(lane)
    binding.managed_world_id = adapter.world_id
    binding.provisioning_id = None
    resolve = lambda _: binding
    monkeypatch.setattr(native_graph_reads, 'resolve_managed_world_binding', resolve)
    monkeypatch.setattr(native_graph_reads.statements.native, 'repository', lambda: lane.repo)
    source, authority = plan_source_turn.prepare(adapter.world_id, GM, repository=lane.repo, resolve_identity=resolve)
    adapter.native_source_authority = authority
    adapter.request = adapter.request.model_copy(update={'message': 'What did B do?'})
    service, accepted = _admitted_pending_turn(adapter, monkeypatch, intent_first=True)
    turn = service.claim_turn(accepted.world_id, accepted.conversation_id, accepted.turn_id,
        expected_revision=accepted.revision).turn
    context, record = turn.graph_context_receipt, turn.graph_context_execution
    assert context.native_query.authority is None
    policy = record.policy
    events = _plan_intent_prefix(context, record)
    record = execution(context.context_receipt_sha256, policy, events)
    auth, lifecycle, observed = _graph_need_records(context, record, adapter.work.plan_markdown, 'require_graph')
    events.extend((auth, *lifecycle, observed))
    grant = NativePlanGraphQueryAuthorizedV1(event_id=uuid4(), sequence=len(events),
        need_event_id=observed.event_id, pending_query_sha256=observed.parent.pending_query_sha256)
    started = NativePlanGraphQueryStartedV1(event_id=uuid4(), sequence=len(events)+1, authorization_event_id=grant.event_id)
    core, query = native_graph_reads.prepare_query(adapter.world_id, turn.user_text, GM,
        source_context=source, resolve_binding=resolve)
    settled = NativePlanGraphQuerySettledV1(event_id=uuid4(), sequence=len(events)+2,
        started_event_id=started.event_id, query=query, source_authority=authority)
    events.extend((grant, started, settled))

    accounting = dict(input_estimator=context.assembled_input.tokenizer_name,
        output_token_reserve=context.assembled_input.output_token_reserve)
    base = controller('plan', policy, sequence=len(events))
    opening = NativePlanOpeningAuthorizedV1.model_validate(base.model_dump(mode='json') | accounting | {
        'kind': 'native_plan_opening_authorized_v1'})
    events.extend((opening, *outcomes(opening, len(events)+1)))
    unit = next(unit for unit in object_record_catalog(query).units if unit.assertion_ids)
    selection = NativePlanOpeningSelectedV1(event_id=uuid4(), sequence=len(events),
        context_receipt_sha256=context.context_receipt_sha256, execution_policy_sha256=record.execution_policy_sha256,
        decision_request_id=opening.decision_request_id, controller_attempt_id=opening.provider_attempt_id,
        controller_envelope_sha256=opening.envelope_sha256, controller_response_sha256='a'*64,
        parent_request_sha256=opening.parent_request_sha256, requested_work='discuss',
        target_capture_sha256=None, original_capture_sha256=None, placement_catalog_sha256=None,
        placement_selector=None, original_capture=None, placement_catalog=None,
        operation='select_candidates', selected_handles=[unit.handle], post_read_plan='review_after_reads')
    events.append(selection)
    read_ids = []
    for ids, grant_type, read_type, id_field, unavailable_field in (
        (unit.statement_ids, t.NativePlanStatementReadAuthorizedV1, t.NativePlanStatementReadObservedV1,
            'statement_ids', 'unavailable_statement_ids'),
        (unit.assertion_ids, t.NativePlanAssertionReadAuthorizedV1, t.NativePlanAssertionReadObservedV1,
            'assertion_ids', 'unavailable_assertion_ids'),
    ):
        if not ids:
            continue
        read_grant = grant_type(event_id=uuid4(), sequence=len(events), provider_attempt_id=opening.provider_attempt_id,
            query_sha256=query.sha256, **{id_field: ids})
        reads, unavailable = native_graph_reads.read_selected(core, read_grant, GM)
        assert not unavailable and len(reads) == len(ids)
        observed_read = read_type(event_id=uuid4(), sequence=len(events)+1, authorization_event_id=read_grant.event_id,
            reads=reads, status='complete', **{unavailable_field: ()})
        events.extend((read_grant, observed_read))
        read_ids.append(observed_read.event_id)
    read = observed_read.reads[0]
    continuation = controller('plan', policy, sequence=len(events), semantic=False).model_copy(update=accounting)
    events.extend((continuation, *outcomes(continuation, len(events)+1)))
    events.append(choice(context, record, continuation, len(events), 'finish_retrieval'))

    before_writer = execution(context.context_receipt_sha256, policy, events)
    frame = model_frame(context, before_writer)
    writer = native_writer('plan', policy, sequence=len(events), read_ids=tuple(read_ids)).model_copy(
        update=accounting | {'frame_sha256': t.canonical_sha256(frame)})
    answer = t.NativeAssertionClaimV1(text='A reports that B fled.', assertion_ids=[read.assertion.assertion_id],
        qualifications=[read.assertion.metadata])
    completion = SurfaceNativeCompletionV1(surface_id='plan', context_receipt_sha256=context.context_receipt_sha256,
        producing_provider_attempt_id=writer.provider_attempt_id, answer_context_status='graph_grounded',
        answer_segments=[answer], collaboration=None, saved_source_citations=[], native_body_citations=[],
        native_clause_citations=[], native_assertion_citations=[
            citation(context, writer, observed_read, read, span, index=0,
                pending_identity=_pending_graph_identity(context, before_writer)) for span in read.spans])
    entered, received = outcomes(writer, len(events)+1)
    received = received.model_copy(update={
        'request_id': 'resp_replayed_intent_first_citation',
        'response_sha256': sha256(answer.text.encode()).hexdigest(),
    })
    events.extend((writer, entered, received))
    events.append(t.CompletionBindingEventV1(kind='completion_binding', event_id=uuid4(), sequence=len(events),
        provider_attempt_id=writer.provider_attempt_id, completion_sha256=t.canonical_sha256(completion),
        claim_graph_event_ids={}))
    retained = execution(context.context_receipt_sha256, policy, events)
    with psycopg.connect(application_state_dsn) as conn:
        stored = repository.complete_claimed_turn(conn, world_id=turn.world_id, turn_id=turn.turn_id,
            expected_revision=turn.revision, expected_attempt=turn.attempt, assistant_text=answer.text,
            completion=completion, graph_context_execution=retained)
        assert stored is not None

    reopened = service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
    history = project_plan_turn_context(reopened, delivery_replay=True)
    assert history.deferred_plan_citations.settled_graph.revision_id == authority.revision_id
    assert history.completion.native_assertion_citations == completion.native_assertion_citations

    from application_state.agent_conversation.native_replay import native_assertion_steps

    encoded_execution = retained.model_dump(mode='json', by_alias=True)
    encoded_context = context.model_dump(mode='json', by_alias=True)
    assert not native_assertion_steps(encoded_execution, encoded_context, start=0, stop=settled.sequence)
    steps = native_assertion_steps(encoded_execution, encoded_context, start=0, stop=None)
    assert any(step.sequence == observed_read.sequence and read.assertion.assertion_id in step.assertion_ids
        and step.writer_evidence for step in steps)

    args = dict(world_id=turn.world_id, turn_id=turn.turn_id, citation_index=0, service=service)
    passage = open_assertion_source(**args, principal=GM)
    expected = read.spans[0]
    assert passage.content.encode() == expected.text.encode()
    assert sha256(passage.content.encode()).hexdigest() == expected.span_sha256
    with pytest.raises(SourcePassageOpenError):
        open_assertion_source(**args, principal=replace(GM, role='player'))


@pytest.mark.parametrize('source_adapter', [
    {'unique_world': True, 'sources': [('first', '# Synthetic\n')]},
], indirect=True)
def test_reader_refuses_unfinished_intent_first_plan_before_source_preparation(source_adapter, monkeypatch, tmp_path):
    from application_state.agent_conversation import types as t
    from apps.live_control_server.services import agent_turn_service as owner
    from tests.test_agent_native_corpus_sources import GM

    adapter = source_adapter
    adapter.request = adapter.request.model_copy(update={'plan_context_policy': t.PlanContextPolicyV2(
        policy='auto_plan_world', graph_source='reviewed_native_graph')})
    service, accepted = _admitted_pending_turn(adapter, monkeypatch, intent_first=True)
    turn = service.claim_turn(accepted.world_id, accepted.conversation_id, accepted.turn_id,
        expected_revision=accepted.revision).turn

    def forbidden(*_args, **_kwargs):
        pytest.fail('The compatibility reader attempted new work on an unfinished Plan turn')

    monkeypatch.setattr('apps.live_control_server.services.plan_source_turn.prepare', forbidden)
    with pytest.raises(owner.AgentTurnServiceError) as blocked:
        owner.execute_agent_turn(adapter.request, root=tmp_path, pointer_store=None,
            owner_resolver=lambda _: {'kind': 'world', 'id': turn.world_id}, work_resolver=forbidden,
            graph_resolver=forbidden, native_graph_query_resolver=forbidden, runtime_factory=forbidden,
            native_principal=GM, conversation_service=service)
    assert blocked.value.code == 'turn_receipt_unverifiable'
    assert blocked.value.status_code == 409 and blocked.value.provider_dispatched is False
    assert service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id) == turn



@pytest.mark.parametrize("started,available,code", [
    (False, False, "native_graph_query_unavailable"),
    (True, False, "plan_graph_query_outcome_uncertain"),
    (True, True, "plan_graph_query_outcome_uncertain"),
])
def test_graph_resolver_refusal_preserves_the_durable_acquisition_boundary(started, available, code):
    from types import SimpleNamespace

    from application_state.agent_conversation.native_plan_graph_need import NativePlanGraphQueryStartedV1
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
    from apps.live_control_server.services.plan_graph_need_dispatch import settle_graph_need

    def forbidden(*args, **kwargs):
        pytest.fail("Graph refusal must not start acquisition or append a transition")

    events = [NativePlanGraphQueryStartedV1.model_construct()] if started else []
    adapter = SimpleNamespace(fence=SimpleNamespace(commit=forbidden,
        turn=SimpleNamespace(graph_context_execution=SimpleNamespace(events=events))))
    with pytest.raises(AgentTurnServiceError) as failure:
        settle_graph_need(adapter, SimpleNamespace(choice="require_graph"),
            prepare_graph=forbidden, graph_resolver_available=available)
    assert failure.value.code == code
    assert failure.value.provider_dispatched is False
