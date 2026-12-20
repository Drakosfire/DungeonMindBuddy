"""Closed opening semantics and real request-manifest ownership, without IO."""
import json
from hashlib import sha256
from uuid import uuid4

import pytest
from generationengine.types import ChoiceDecisionAnswer

from application_state.agent_conversation import types as t
from application_state.agent_conversation.native_context import NativePlanRequestAdmissionV1, SurfaceNativeContextReceiptV1
from application_state.agent_conversation.native_execution import NativePlanActionV2, validate_context_binding
from application_state.agent_conversation.native_plan_opening import (
    NativePlanOpeningInputV1, NativePlanOpeningInputV2, prepare_opening_decision, decode_opening_decision,
    request_manifest,
)
from application_state.agent_conversation.native_retrieval import NativePlanOpeningAuthorizedV1
from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate
from tests.test_jev_retrieval_contract import request, result
from tests.test_surface_native_context import seal
from tests.test_surface_native_execution import component, execution, controller


def opening_input():
    values = request().model_dump(exclude={'schema_', 'revision'})
    return NativePlanOpeningInputV1(**(values | dict(page_title='Current Plan',
        target_available=False, target_capture_sha256=None, original_capture=None,
        placement_catalog=None, authored_references=None, source_authority_status='available',
        source_revision='HOST-SOURCE-PIN', graph_revision='HOST-GRAPH-PIN',
        candidates=(RetrievalCandidate(handle='saved-authored-page:host-id',
            label='Saved notes', kind='Saved authored Worldbuilding page'),
            RetrievalCandidate(handle='native-body:host-id', label='Matching source section', kind='Exact source section')))))


def answers(work, *, page='include', source='exclude', fallback='discover_more', plan='finish_if_selected_reads_succeed'):
    return result(answers={k: ChoiceDecisionAnswer(selected=v) for k, v in dict(
        requested_work=work, operation=fallback, post_read_plan=plan,
        candidate_0=page, candidate_1=source).items()})


def test_combined_wire_has_one_request_and_conditional_choices_without_host_pins():
    parent = opening_input()
    decision = prepare_opening_decision(parent)
    assert [q.name for q in decision.questions] == [
        'requested_work', 'operation', 'post_read_plan', 'candidate_0', 'candidate_1']
    assert decision.state['user_request'] == parent.question
    assert 'question' not in decision.state
    assert 'all applicable candidate relevance votes exclude' in decision.questions[1].question
    raw = json.dumps(decision.state)
    for private in (str(parent.request_id), str(parent.parent_attempt_id), parent.scope_sha256,
            parent.source_revision, parent.graph_revision, *(c.handle for c in parent.candidates)):
        assert private not in raw
    assert NativePlanOpeningInputV1.model_validate_json(parent.model_dump_json(by_alias=True)) == parent


def test_v2_evidence_relevance_changes_only_its_opening_guidance_and_preserves_historical_codec():
    from tests.application_state.test_plan_contextual_targets import family_catalog, heading, prose

    capture, catalog = family_catalog([heading('Workshop'), prose('Clay is fired.')])
    fields = opening_input().model_dump(exclude={'schema_'})
    fields.update(original_capture=capture, placement_catalog=catalog,
                  target_available=True, target_capture_sha256=capture.sha256)
    fields['candidates'][0]['kind'] += '; saved authored text'
    historical = NativePlanOpeningInputV2.model_validate(fields)
    encoded = historical.model_dump_json(by_alias=True)
    assert 'evidence_relevance_version' not in encoded
    assert NativePlanOpeningInputV2.model_validate_json(encoded).digest == historical.digest

    marked = historical.model_copy(update={'evidence_relevance_version': 'v1'})
    assert marked.digest != historical.digest
    before = prepare_opening_decision(historical)
    after = prepare_opening_decision(marked)
    assert 'evidence_relevance_version' not in after.model_dump_json()
    assert after.questions[0].question.startswith(before.questions[0].question)
    assert 'belongs in discussion' in after.questions[0].question
    assert after.questions[0].options == before.questions[0].options
    assert after.questions[1:] == before.questions[1:]
    assert after.state['candidates'][0]['kind'].startswith(before.state['candidates'][0]['kind'])
    assert 'A topic match alone' in after.state['candidates'][0]['kind']
    assert after.state['candidates'][1:] == before.state['candidates'][1:]
    assert {k: v for k, v in after.state.items() if k != 'candidates'} == {
        k: v for k, v in before.state.items() if k != 'candidates'
    }


@pytest.mark.parametrize('work,expected_operation,expected_handles', [
    ('discuss', 'select_candidates', ('saved-authored-page:host-id',)),
    ('clarify', 'discover_more', ()),
    ('different_destination', None, ()),
    ('write_unavailable', None, ()),
    ('review_connected_page', None, ()),
])
def test_work_controls_actual_vote_applicability_without_fabricated_finish(work, expected_operation, expected_handles):
    parent = opening_input()
    selected, batch = decode_opening_decision(parent, answers(work))
    assert selected == work
    if expected_operation is None:
        assert batch is None
    else:
        assert batch.operation == expected_operation
        assert batch.selected_handles == expected_handles


def test_clarify_preserves_applicable_source_and_ignores_only_declared_inactive_page_vote():
    _, batch = decode_opening_decision(opening_input(), answers('clarify', source='include'))
    assert batch.selected_handles == ('native-body:host-id',)
    assert batch.post_read_plan == 'finish_if_selected_reads_succeed'


@pytest.mark.parametrize('change', ['missing', 'extra', 'unknown_plan', 'unknown_candidate', 'wrong_provider'])
def test_combined_result_is_one_closed_real_result_even_when_work_is_inactive(change):
    actual = answers('different_destination')
    if change == 'missing':
        actual.answers.pop('post_read_plan')
    elif change == 'extra':
        actual.answers['other'] = ChoiceDecisionAnswer(selected='include')
    elif change == 'unknown_plan':
        actual.answers['post_read_plan'] = ChoiceDecisionAnswer(selected='invented')
    elif change == 'unknown_candidate':
        actual.answers['candidate_0'] = ChoiceDecisionAnswer(selected='invented')
    else:
        actual = actual.model_copy(update={'observation': actual.observation.model_copy(update={'provider': 'other'})})
    with pytest.raises(ValueError):
        decode_opening_decision(opening_input(), actual)


def request_context(*, related=False):
    context, record = component('plan')
    from application_state.agent_conversation.build_related_pages import PagePointer
    pages = (PagePointer(world_id=record.policy.action.intent.world_id, document_id=uuid4(),
        registry_revision=1, title='Saved notes', visibility='internal'),) if related else ()
    action = NativePlanActionV2.model_validate(record.policy.action.model_dump(by_alias=True) | dict(
        action_version='plan_saved_authored_pages_v2', related_page_catalog=pages))
    policy = record.policy.model_copy(update={'action': action})
    admission = NativePlanRequestAdmissionV1(manifest_sha256='0' * 64,
        submitted_intent_sha256=t.canonical_sha256(action.intent), dialogue_sha256=t.canonical_sha256([]),
        tokenizer_name='synthetic', tokenizer_version='v1',
        context_window_limit=128000, output_token_reserve=200)
    manifest = request_manifest(action=action, work_context=context.work_context,
        source_authority_sha256=policy.source_authority_sha256, native_query_sha256=policy.native_query_sha256,
        provenance_sha256=context.provenance_sha256, provider_roles=policy.provider_roles,
        provider_input_accounting=policy.provider_input_accounting, admission=admission)
    admission = admission.model_copy(update={'manifest_sha256': t.canonical_sha256(manifest)})
    wire = context.model_dump(mode='json', by_alias=True)
    wire['assembled_input'] = admission.model_dump(mode='json')
    context = SurfaceNativeContextReceiptV1.model_validate(seal(wire))
    return context, execution(context.context_receipt_sha256, policy)


def test_request_manifest_admits_empty_execution_without_inventing_provider_measurements():
    context, record = request_context()
    assert validate_context_binding(context, record) == record
    fields = context.assembled_input.model_dump()
    assert not {'assembled_input_sha256', 'provider_envelope_input_tokens', 'provider_model_name'} & fields.keys()
    assert record.events == []


def test_request_manifest_binds_typed_saved_page_capabilities_without_raw_model_exposure():
    context, record = request_context(related=True)
    assert validate_context_binding(context, record) == record
    page = record.policy.action.related_page_catalog[0]
    changed_action = record.policy.action.model_copy(update={'related_page_catalog': (
        page.model_copy(update={'title': 'Changed metadata'}),)})
    changed = execution(context.context_receipt_sha256, record.policy.model_copy(update={'action': changed_action}))
    with pytest.raises(ValueError, match='manifest'):
        validate_context_binding(context, changed)


@pytest.mark.parametrize('field,value', [('dialogue_sha256', 'f' * 64),
    ('submitted_intent_sha256', 'f' * 64), ('output_token_reserve', 201), ('tokenizer_name', 'other')])
def test_resealed_root_cannot_replace_request_manifest_owners(field, value):
    context, record = request_context()
    wire = context.model_dump(mode='json', by_alias=True)
    wire['assembled_input'][field] = value
    changed = SurfaceNativeContextReceiptV1.model_validate(seal(wire))
    changed_record = execution(changed.context_receipt_sha256, record.policy)
    with pytest.raises(ValueError, match='request admission'):
        validate_context_binding(changed, changed_record)


def test_first_provider_budget_owner_requires_real_opening_kind_not_manifest_envelope_equality():
    context, record = request_context()
    old = controller('plan', record.policy)
    actual = NativePlanOpeningAuthorizedV1.model_validate(old.model_dump(by_alias=True) | dict(
        kind='native_plan_opening_authorized_v1', event_id=uuid4()))
    # This is the budget owner alone, not SDK authorization or a stored attempt.
    t.validate_provider_envelope_accounting(context.assembled_input, record, actual)
    for bad in (old, actual.model_copy(update={'input_tokens': 128001}),
            actual.model_copy(update={'input_estimator': 'other'})):
        with pytest.raises(ValueError):
            t.validate_provider_envelope_accounting(context.assembled_input, record, bad)


def request_grant(context, record, **changes):
    return t.NativePlanRequestSearchAuthorizedV1(**(dict(event_id=uuid4(), sequence=0,
        request_manifest_sha256=context.assembled_input.manifest_sha256,
        context_receipt_sha256=context.context_receipt_sha256,
        execution_policy_sha256=record.execution_policy_sha256, authority=context.source_authority,
        query_sha256=sha256(record.policy.action.intent.message.encode()).hexdigest()) | changes))


def test_actual_request_grant_can_precede_first_provider_but_cannot_substitute_for_observation():
    context, record = request_context()
    grant = request_grant(context, record)
    granted = execution(context.context_receipt_sha256, record.policy, [grant])
    assert validate_context_binding(context, granted) == granted
    old = controller('plan', record.policy, sequence=1)
    opening = NativePlanOpeningAuthorizedV1.model_validate(old.model_dump(by_alias=True) | dict(
        kind='native_plan_opening_authorized_v1'))
    with pytest.raises(ValueError, match='unresolved|settle'):
        execution(context.context_receipt_sha256, record.policy, [grant, opening])


@pytest.mark.parametrize('change', ['manifest', 'question', 'duplicate'])
def test_request_grant_cannot_change_manifest_query_or_repeat(change):
    context, record = request_context()
    grant = request_grant(context, record)
    changes = {'request_manifest_sha256': 'f' * 64} if change == 'manifest' else {'query_sha256': 'f' * 64}
    with pytest.raises(ValueError):
        events = [grant, request_grant(context, record, sequence=1)] if change == 'duplicate' else [grant.model_copy(update=changes)]
        validate_context_binding(context, execution(context.context_receipt_sha256, record.policy, events))


def test_captured_plan_opening_ui_wire_uses_the_current_backend_response_model():
    from pathlib import Path
    from apps.live_control_server.models.agent_turn import AgentSurfaceNativeContextResponseV1
    wire = json.loads((Path(__file__).parents[1] / 'apps/live-control-ui/src/test/surface-native-plan-opening-http.json').read_text())
    context = AgentSurfaceNativeContextResponseV1.model_validate_json(json.dumps(wire['context']))
    assert type(context.receipt.assembled_input) is NativePlanRequestAdmissionV1
    assert context.receipt.work_context.surface_id == 'plan'
    assert context.completion.native_assertion_citations
    assert wire['source']['citation'] == context.completion.native_assertion_citations[0].model_dump(mode='json',by_alias=True)
    assert wire['source']['world_id'] == context.receipt.work_context.plan_basis.world_id


def test_versioned_plan_intent_keeps_historical_ballot_and_records_source_use():
    from types import SimpleNamespace
    from application_state.agent_conversation.native_plan_opening import NativePlanIntentInputV1, decode_author_scope_decision

    legacy = NativePlanIntentInputV1(question="Using this conversation only, what did we plan?")
    versioned = legacy.model_copy(update={"source_use_version": "v1"})
    assert 'source_use_version' not in legacy.model_dump()
    old_wire, new_wire = legacy.prepare(), versioned.prepare()
    assert new_wire.state == old_wire.state
    assert [question.name for question in old_wire.questions] == ["requested_work"]
    assert [question.name for question in new_wire.questions] == ["requested_work", "source_use"]

    answers = {"requested_work": ChoiceDecisionAnswer(selected="discuss")}
    old = decode_author_scope_decision(SimpleNamespace(revision_objective=None, intent_opening=legacy), result(answers=answers))
    assert "source_use" not in old.model_dump()
    with pytest.raises(ValueError, match="Missing or unexpected"):
        decode_author_scope_decision(SimpleNamespace(revision_objective=None, intent_opening=versioned), result(answers=answers))
    for source_use in ("conversation_only", "source_needed", "uncertain"):
        decision = result(answers=answers | {"source_use": ChoiceDecisionAnswer(selected=source_use)})
        observed = decode_author_scope_decision(SimpleNamespace(revision_objective=None, intent_opening=versioned), decision)
        assert observed.requested_work == "discuss"
        assert observed.source_use == source_use


def test_fresh_plan_intent_offers_only_actionable_source_scopes():
    from types import SimpleNamespace
    from application_state.agent_conversation.native_plan_opening import NativePlanIntentInputV1, decode_author_scope_decision

    older = NativePlanIntentInputV1(question="Which context should we use?", source_use_version="v2")
    previous = NativePlanIntentInputV1(question=older.question, source_use_version="v4")
    current = NativePlanIntentInputV1(question=older.question, source_use_version="v5")
    assert older.prepare().questions[-1].options == ("conversation_only", "source_needed", "uncertain", "saved_page_only")
    assert current.prepare().questions[-1].options == ("conversation_only", "source_needed", "saved_page_only")
    selected = current.model_copy(update=dict(source_use_version="v6", selected_text="A bell rings."))
    assert selected.prepare().questions[-1].options == (*current.prepare().questions[-1].options, "selection_only")
    restricted = result(answers={"requested_work": ChoiceDecisionAnswer(selected="write_current_page"),
                                 "source_use": ChoiceDecisionAnswer(selected="selection_only")})
    resolved = decode_author_scope_decision(SimpleNamespace(revision_objective=None, intent_opening=selected), restricted)
    assert resolved.selection_only and resolved.source_use == "conversation_only"
    with pytest.raises(ValueError, match="did not offer"):
        decode_author_scope_decision(SimpleNamespace(revision_objective=None, intent_opening=current), restricted)
    scopes = current.prepare().questions[-1].option_descriptions
    previous_work, previous_scope = previous.prepare().questions
    work, source = current.prepare().questions
    assert "including questions about its saved page" in previous_scope.option_descriptions["conversation_only"]
    assert "avoid lookup" in scopes["conversation_only"]
    assert "continuity" in scopes["source_needed"]
    assert "Never assume" in source.question
    assert "summarizing another page" in work.option_descriptions["discuss"]
    assert "Draft, revise" in previous_work.option_descriptions["write_current_page"]
    assert work.options == previous_work.options
    assert source.options == previous_scope.options
    assert current.prepare().state == previous.prepare().state
    assert "different saved authored page" in scopes["saved_page_only"]
    for work, scope in (("discuss", "source_needed"), ("discuss", "saved_page_only"), ("clarify", "conversation_only")):
        answer = result(answers={"requested_work": ChoiceDecisionAnswer(selected=work),
                                 "source_use": ChoiceDecisionAnswer(selected=scope)})
        resolved = decode_author_scope_decision(SimpleNamespace(revision_objective=None, intent_opening=current), answer)
        assert (resolved.requested_work, resolved.source_use) == (work, scope)
    uncertain = result(answers={"requested_work": ChoiceDecisionAnswer(selected="discuss"),
                                "source_use": ChoiceDecisionAnswer(selected="uncertain")})
    assert decode_author_scope_decision(SimpleNamespace(revision_objective=None, intent_opening=older), uncertain).source_use == "uncertain"
    with pytest.raises(ValueError, match="did not offer this source scope"):
        decode_author_scope_decision(SimpleNamespace(revision_objective=None, intent_opening=current), uncertain)


@pytest.mark.parametrize("operation", ["write_current_page", "discuss"])
@pytest.mark.parametrize("version", ["v5", "v8"])
def test_plan_evidence_decision_preserves_explicit_operation(operation, version):
    from application_state.agent_conversation.native_plan_opening import NativePlanIntentInputV1
    from application_state.agent_conversation.surface_action_catalog import opening_action_menu

    request = NativePlanIntentInputV1(question="What do we know about the harbor?",
                                     requested_operation=operation, source_use_version=version).prepare()
    action, evidence = request.questions
    assert action.option_descriptions == opening_action_menu("plan", plan_operation=operation)
    assert request.state["explicit_editor_operation"] == operation
    assert "check with them" not in action.question
    assert evidence.name == "source_use"


def test_conversation_only_intent_refuses_request_source_grant():
    from types import SimpleNamespace
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    from application_state.agent_conversation.native_corpus import validate_request_source_search
    from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservedV1

    context, record = request_context()
    observation = NativePlanAuthorScopeObservedV1.model_construct(
        scope_observation=type("Scope", (), {"source_use": "conversation_only"})(),
    )
    prefix = record.model_copy(update={"events": [observation]})
    with pytest.raises(ValueError, match="Conversation-only Plan intent"):
        validate_request_source_search(prefix, request_grant(context, record, sequence=1))
    navigation = object.__new__(NativeBodyNavigation)
    navigation.adapter = SimpleNamespace(fence=SimpleNamespace(turn=SimpleNamespace(
        graph_context_receipt=context, graph_context_execution=prefix,
    )))
    navigation.discover_initial()


def test_plan_exact_replacement_survives_unresolved_later_relation():
    from tests.application_state.test_plan_placement import original_capture
    from application_state.agent_conversation.plan_authoring import PlanAuthoringCaptureV1, text_digest
    from application_state.agent_conversation.plan_placement import PlanPlacementCatalogV2, PlanPlacementOptionV2
    from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservationV1
    from application_state.agent_conversation.plan_author_location import UnscopedLocation
    from application_state.agent_conversation.plan_contextual_targets import (
        component_inventory, resolve_author_scope_targets,
    )

    payload = original_capture().model_dump(mode="json", by_alias=True)
    selection = '{"type":"text","anchor":1,"head":8}'
    payload.update(selection_json=selection, selection_sha256=text_digest(selection),
        target_kind="replace_selection", selected_text="Objecti", **{"from": 1, "to": 8})
    capture = PlanAuthoringCaptureV1.model_validate(payload)
    option = PlanPlacementOptionV2(selector="captured", kind="captured_target",
        label="Replace only the captured selection", source_root_index=None,
        root_boundary=None, position=None, target_capture_sha256=capture.sha256)
    catalog = PlanPlacementCatalogV2(original_capture_sha256=capture.sha256,
        editor_sha256=capture.editor_sha256, entries=(option,))
    direct, = component_inventory(capture, catalog)["direct"]
    anchor = direct["view"]["selector"]
    observation = NativePlanAuthorScopeObservationV1(relation="replace_explicit_selection",
        selected_alias="none", scope=UnscopedLocation(), page_edit_intent="page_edit")
    arguments = {"document_title": None, "page_edit_intent": "page_edit"}
    resolve = resolve_author_scope_targets
    legacy = resolve(capture, catalog, "write_current_page", "unresolved",
        observation, [anchor], [], **arguments)
    assert legacy["requested_work"] == "clarify"
    result = resolve(capture, catalog, "write_current_page", "unresolved",
        observation, [anchor], [], captured_selection_version="v1", **arguments)
    assert result["requested_work"] == "write_current_page"
    assert result["target_capture_sha256"] == capture.sha256
    missing_anchor = resolve(capture, catalog, "write_current_page", "unresolved",
        observation, [], [], captured_selection_version="v1", **arguments)
    assert missing_anchor["requested_work"] == "clarify"

    from uuid import uuid4
    linked = PlanAuthoringCaptureV1.model_validate(payload | {"saved_reply": {
        "action_id": uuid4(), "clarification_id": uuid4(),
        "selection_anchor": dict(schema_version="dmb_plan_selection_anchor_v1",
            editor_format="world-plan-tiptap-json-v1", editor_json_sha256=capture.editor_sha256,
            anchor=1, head=8, section=None, **{"from": 1, "to": 8})}})
    linked_catalog = catalog.model_copy(update={"original_capture_sha256": linked.sha256,
        "entries": (option.model_copy(update={"target_capture_sha256": linked.sha256}),)})
    def decide(*, version="v2", relation="unresolved", anchors=(anchor,), refused=False, intent="page_edit"):
        return resolve(linked, linked_catalog, "write_current_page", "captured",
            observation.model_copy(update={"relation":relation}), list(anchors), [], document_title=None,
            captured_selection_version=version, page_edit_intent=intent, scope_refused=refused)["requested_work"]
    assert decide() == "write_current_page"
    assert decide(version="v1") == decide(anchors=()) == decide(refused=True) == "clarify"
    assert decide(relation="after_paragraph") == decide(intent="unresolved") == "clarify"
    assert decide(intent="discussion") == "discuss"
    assert resolve(capture, catalog, "write_current_page", "captured",
        observation.model_copy(update={"relation":"unresolved"}), [anchor], [],
        captured_selection_version="v2", **arguments)["requested_work"] == "clarify"


def test_named_source_guidance_is_versioned_without_changing_the_offers():
    historical = opening_input()
    current = historical.model_copy(update={"source_requirement_guidance_version": "v1"})
    old = prepare_opening_decision(historical)
    new = prepare_opening_decision(current)
    assert new.questions == old.questions
    state = dict(new.state)
    assert "does not replace the requested source" in state.pop("required_source_policy")
    assert state == old.state
    restored = NativePlanOpeningInputV1.model_validate_json(current.model_dump_json(by_alias=True))
    assert prepare_opening_decision(restored) == new


def test_scene_source_scope_binds_to_focus_without_exposing_target_identity():
    from types import SimpleNamespace
    from application_state.agent_conversation.native_plan_opening import (
        NativePlanIntentInputV1, decode_author_scope_decision, plan_intent_input,
    )

    focus = SimpleNamespace(kind="scene", id="private-scene-key")
    action = SimpleNamespace(authoring_capture=None, intent=SimpleNamespace(
        message="What is visible here?", playable_target=focus))
    original = plan_intent_input(action, (), source_use_version="v5").prepare()
    submitted = plan_intent_input(action, (), source_use_version="v7")
    replay = NativePlanIntentInputV1.model_validate_json(submitted.model_dump_json(by_alias=True))
    assert replay == plan_intent_input(action, replay.dialogue, source_use_version=replay.source_use_version,
                                       capabilities=replay.capabilities)
    current = replay.prepare()
    parent = SimpleNamespace(revision_objective=None, intent_opening=replay)
    for scope_name in current.questions[-1].options:
        reply = result(answers={"requested_work": ChoiceDecisionAnswer(selected="discuss"),
                                "source_use": ChoiceDecisionAnswer(selected=scope_name)})
        assert decode_author_scope_decision(parent, reply).source_use == scope_name
    with pytest.raises(ValueError, match="did not offer"):
        decode_author_scope_decision(parent, result(answers={
            "requested_work": ChoiceDecisionAnswer(selected="write_current_page"),
            "source_use": ChoiceDecisionAnswer(selected="selection_only"),
        }))
    assert current.state == original.state
    assert current.questions[:-1] == original.questions[:-1]
    scope = current.questions[-1]
    assert scope.options == original.questions[-1].options
    assert "current Adventure scene" in scope.question
    assert "factual details" in scope.option_descriptions["conversation_only"]
    assert "published adventure" in scope.option_descriptions["source_needed"]
    assert "private-scene-key" not in str(current)
    conditional = plan_intent_input(action, (), source_use_version="v8")
    restored = NativePlanIntentInputV1.model_validate_json(conditional.model_dump_json(by_alias=True))
    updated = restored.prepare()
    assert updated.state == current.state
    assert updated.questions[1:] == current.questions[1:]
    assert updated.questions[0].options == current.questions[0].options
    assert "check with them" in updated.questions[0].question
    assert "advice alone" in updated.questions[0].question
    assert "check with them" not in current.questions[0].question
    for kind in ("beat", "choice", "option", None):
        focus.kind = kind
        with pytest.raises(ValueError, match="submitted scene"):
            plan_intent_input(action, (), source_use_version="v7")
        with pytest.raises(ValueError, match="submitted scene"):
            plan_intent_input(action, (), source_use_version="v8")
