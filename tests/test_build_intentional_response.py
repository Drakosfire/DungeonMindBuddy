"""Actual APP contract boundaries; no network or retained user data."""

import json
from uuid import uuid4
import pytest
from jsonschema import Draft202012Validator
from application_state.agent_conversation import build_intentional_response as c
from application_state.agent_conversation import types as t
from application_state.agent_conversation.source_writer_output import (
    POLICY,
    GAP_POLICY,
    validate_writer_format,
)


def packet(work="discuss"):
    return {
        "source_writer_output_policy": POLICY,
        "requested_detail_gap_policy": GAP_POLICY,
        "user_question": "Hello; shall we begin?",
        "opened_passages": [],
        "exposure": {"saved_sections": []},
        "retrieval_disposition": {
            "status": "insufficient_evidence",
            "coverage_status": "catalog_exhausted",
        },
        "response_contract": json.loads(
            c.canonical(
                c.resolve(
                    work,
                    c.Capabilities(("answer_from_sources",), ("questions",), False),
                )
            )
        ),
    }


def neutral():
    return {
        "answer_context_status": "discussion",
        "answer_segments": [{"kind": "discussion", "text": "Ready when you are."}],
        "limitations": [],
        "requested_detail_gaps": [],
        "collaboration": None,
    }


def test_actual_new_writer_schema_and_normalizer_support_neutral_without_any_draft():
    p, raw = packet(), neutral()
    assert "working_draft_context" not in p
    schema = c.output_schema(p)
    Draft202012Validator(schema).validate(raw)
    validate_writer_format(
        {"type": "json_schema", "name": c.FORMAT, "schema": schema, "strict": True}, p
    )
    result = c.normalize(json.dumps(raw), p)
    assert result["answer_context_status"] == "discussion"
    assert result["answer_segments"] == [
        {"kind": "connective", "text": "Ready when you are."}
    ]
    assert "DraftReferenceClaimV1" not in schema["$defs"]


def test_valid_questions_are_the_whole_response_and_empty_total_response_is_rejected():
    p, raw = packet("clarify_request"), neutral()
    raw["answer_segments"] = []
    raw["collaboration"] = {
        "kind": "questions",
        "questions": [{"text": "Which person should we develop?"}],
    }
    Draft202012Validator(c.output_schema(p)).validate(raw)
    result = c.normalize(json.dumps(raw), p)
    assert (
        result["answer_segments"] == []
        and result["collaboration"] == raw["collaboration"]
    )
    completion = t.BuildIntentionalResponseCompletionV1(
        context_receipt_sha256="a" * 64,
        answer_basis="conversation",
        source_citations=[],
        **result,
    )
    command = t.TurnResult(
        world_id="world",
        conversation_id=uuid4(),
        turn_id=uuid4(),
        expected_revision=1,
        assistant_text="",
        completion=completion,
        producing_provider_attempt_id=uuid4(),
        claim_graph_event_ids={},
    )
    assert command.assistant_text == ""
    raw["collaboration"] = None
    with pytest.raises(ValueError):
        c.normalize(json.dumps(raw), p)


def test_duplicate_inline_questions_and_foreign_review_objects_fail():
    p, raw = packet("clarify_request"), neutral()
    raw["collaboration"] = {
        "kind": "questions",
        "questions": [{"text": raw["answer_segments"][0]["text"]}],
    }
    with pytest.raises(ValueError, match="duplicated"):
        c.normalize(json.dumps(raw), p)
    raw["answer_segments"] = []
    raw["collaboration"] = {
        "kind": "plan",
        "steps": [{"text": "Write.", "kind": "prepare_insertion"}],
    }
    with pytest.raises(ValueError, match="differs"):
        c.normalize(json.dumps(raw), p)


def test_old_format_cannot_gain_new_marker_or_neutral_status():
    p = packet()
    with pytest.raises(ValueError, match="format differs"):
        validate_writer_format({"name": "build_working_draft_answer_v5"}, p)
    with pytest.raises(ValueError):
        t.BuildDraftContextCompletionV1(
            context_receipt_sha256="a" * 64,
            answer_context_status="discussion",
            answer_segments=[{"kind": "connective", "text": "Ready."}],
            source_citations=[],
        )


@pytest.mark.parametrize("work", sorted(c.UNAVAILABLE))
def test_unsupported_actions_remain_creation_without_a_substitute_page_operation(work):
    result = c.resolve(work, c.Capabilities(c.OPERATIONS, c.REVIEWS, True, True))
    assert (
        result["intent_family"] == "create"
        and result["operation"] == "answer_from_sources"
    )
    assert result["purpose"] == "explain_capability"
    assert "prepare_current_page_writing" not in {
        f["id"] for f in result["available_followups"]
    }


def test_changed_resolution_and_uncaptured_draft_claim_fail():
    p = packet()
    p["response_contract"]["operation"] = "propose_build_insertion"
    with pytest.raises(ValueError, match="changed"):
        c.normalize(json.dumps(neutral()), p)
    p, raw = packet(), neutral()
    raw["answer_segments"] = [
        {
            "kind": "draft_reference_claim",
            "text": "A fact.",
            "draft_record_id": str(uuid4()),
        }
    ]
    with pytest.raises(ValueError, match="uncaptured"):
        c.normalize(json.dumps(raw), p)


def run_no_editor(tmp_path, monkeypatch, application_state_dsn, work):
    """Actual packet has no draft; generated text is neither a suggestion nor a gap."""
    from dataclasses import replace
    import httpx
    from tests.test_build_related_pages import build_case, PagesDecision
    from tests.test_build_world_context import world_case
    from tests.test_agent_build_governed_graph import execute
    from tests.test_build_jev_estimated_continuations import counter
    from apps.live_control_server.models.agent_turn import AgentTurnRequest
    from apps.live_control_server.services.build_jev_harness import BuildJevHarness
    from application_state.agent_conversation import AgentConversationService
    from tests.application_state.test_agent_conversation_postgres import _new

    case = build_case.__wrapped__(tmp_path, monkeypatch, application_state_dsn)
    (source, request, bootstrap), _ = world_case(case, monkeypatch)
    service = AgentConversationService()
    conversation = _new(service, "elderwyld")
    question = (
        "Hello; shall we begin?"
        if work == "discuss"
        else "Ask which shop I want to develop."
    )
    request = AgentTurnRequest.model_validate(
        {
            **request.model_dump(mode="json", by_alias=True),
            "turn_id": str(uuid4()),
            "message": question,
            "build_write_capability": None,
            "build_draft_context": None,
        }
    )
    bootstrap = replace(bootstrap, completed_discovery_query=question)

    class NeutralWire(httpx.AsyncBaseTransport):
        def __init__(self):
            self.calls = []

        async def handle_async_request(self, request):
            self.calls.append(request)
            body = json.loads(request.content)
            p = json.loads(body["input"])
            assert "working_draft_context" not in p
            assert body["text"]["format"]["name"] == c.FORMAT
            content = neutral()
            if work == "clarify_request":
                content.update(
                    answer_segments=[],
                    collaboration={
                        "kind": "questions",
                        "questions": [{"text": "Which shop should we develop?"}],
                    },
                )
            raw = json.dumps(content)
            return httpx.Response(
                200,
                request=request,
                json={
                    "id": "resp_neutral",
                    "object": "response",
                    "created_at": 1,
                    "status": "completed",
                    "model": body["model"],
                    "output": [
                        {
                            "type": "message",
                            "id": "msg",
                            "role": "assistant",
                            "status": "completed",
                            "content": [
                                {"type": "output_text", "text": raw, "annotations": []}
                            ],
                        }
                    ],
                    "usage": {
                        "input_tokens": 100,
                        "output_tokens": 40,
                        "total_tokens": 140,
                    },
                },
            )

    wire, decisions = NeutralWire(), PagesDecision()
    decisions.requested_work = work
    harness = BuildJevHarness(
        world_context=True,
        named_citations=True,
        related_pages=True,
        decision_transport=decisions,
        writer_transport=wire,
        accounting=counter(),
    )
    response = execute(
        (source, request, bootstrap),
        tmp_path,
        harness,
        operator_subject="local_operator",
    )
    assert response.knowledge_context.completion.schema_ == c.COMPLETION
    (turn,) = service.list_turns("elderwyld", conversation.conversation_id)
    assert (
        turn.status == "completed"
        and turn.completion.answer_context_status == "discussion"
    )
    assert turn.assistant_text == ("Ready when you are." if work == "discuss" else "")
    assert turn.completion.answer_basis == "conversation"
    choices = [
        e
        for e in turn.graph_context_execution.events
        if isinstance(e, t.BuildRequestedWorkResolutionV1)
    ]
    assert len(choices) == 1 and choices[0].requested_work == work
    first = json.loads(decisions.calls[0].content)
    interaction=first["state"]["decision"]["state"]["interaction"]
    assert interaction["current_page"]=={"document_id":source.record.document_id,"title":source.record.title}
    assert interaction["current_page_role"]=="descriptive_untrusted_navigation_metadata_not_evidence_or_write_authority"
    assert interaction["working_draft"] is None and interaction["capability_sha256"] is None
    assert len(first["questions"]["requested_work"]["criteria"]) == 14
    assert (
        "operation" not in first["questions"]
        and "cannot_select" not in first["questions"]["requested_work"]["criteria"]
    )
    assert len(wire.calls) == 1

    return turn, service, decisions, wire


@pytest.mark.parametrize("work", ["discuss", "clarify_request"])
def test_no_editor_neutral_reply_survives_real_sdk_app_and_database(
    tmp_path, monkeypatch, application_state_dsn, work
):
    run_no_editor(tmp_path, monkeypatch, application_state_dsn, work)


@pytest.mark.parametrize('base', [False, True])
def test_real_semantic_call_preserves_independent_rules_choice_and_mixed_completion(tmp_path, monkeypatch, application_state_dsn, base):
    import httpx
    import httpx2
    from tests.test_rules_build_parent import build_case, RulesDecisionWire, RulesWriterWire, run_parent
    from apps.live_control_server.services.rules_build_runtime import QUERY_CHOICE
    case = build_case.__wrapped__(tmp_path, monkeypatch, application_state_dsn)
    class SemanticRulesDecision(RulesDecisionWire):
        async def handle_async_request(self, request):
            response = await super().handle_async_request(request)
            body, data = json.loads(request.content), response.json()
            if 'requested_work' in body['questions']:
                data['answers']['requested_work'].update(choice='discuss', probabilities={key: float(key=='discuss') for key in body['questions']['requested_work']['criteria']})
            return httpx2.Response(200, request=request, json=data)
    class SemanticRulesWriter(RulesWriterWire):
        async def handle_async_request(self, request):
            response = await super().handle_async_request(request)
            body = response.json()
            raw = json.loads(body['output'][0]['content'][0]['text'])
            if raw['base_output'] is not None:
                raw['base_output']['collaboration'] = None
            body['output'][0]['content'][0]['text'] = json.dumps(raw)
            return httpx.Response(200, request=request, json=body)
    completed, adapter, decisions, wire, _ = run_parent(case, tmp_path, monkeypatch,
        decision=SemanticRulesDecision(dsn=application_state_dsn), writer=SemanticRulesWriter(base=base, dsn=application_state_dsn), api_response=True)
    first = json.loads(decisions.calls[0].content)
    assert 'requested_work' in first['questions'] and QUERY_CHOICE in first['questions']
    assert completed.rules_context.accepted_binding.support_table
    assert len(wire.calls) == 1
    if base:
        assert completed.rules_context.base_context.completion.schema_ == c.COMPLETION


def test_current_page_navigation_metadata_is_frozen_without_editor_and_not_provider_mutable(tmp_path,monkeypatch,application_state_dsn):
    from copy import deepcopy
    from apps.live_control_server.services.build_jev_dispatch import validate_body
    turn,service,decisions,_=run_no_editor(tmp_path,monkeypatch,application_state_dsn,"discuss")
    first=json.loads(decisions.calls[0].content)
    changed=deepcopy(first)
    changed["state"]["decision"]["state"]["interaction"]["current_page"]["title"]="Another destination"
    with pytest.raises(ValueError,match="differs"):
        validate_body(json.dumps(changed),first["state"])
    assert service.inspect_turn(world_id=turn.world_id,turn_id=turn.turn_id)==turn


def test_current_page_navigation_refresh_preserves_identity_without_capability():
    from types import SimpleNamespace as S
    from apps.live_control_server.services.build_jev_driver import freeze_interaction
    pointer=S(active_conversation_id=None,revision=0)
    adapter=S(world_id="synthetic",turn=None,budget={},
        request=S(build_write_capability=None,build_draft_context=None,build_authored_references=None),
        service=S(get_world_pointer=lambda _:pointer),work=S(build_source=S(document_id="first",title="Workshop")))
    first=freeze_interaction(adapter)
    adapter.work=S(build_source=S(document_id="second",title="Workshop"))
    second=freeze_interaction(adapter)
    assert first["current_page"]=={"document_id":"first","title":"Workshop"}
    assert second["current_page"]=={"document_id":"second","title":"Workshop"}
    assert first["allowed_operations"]==second["allowed_operations"]==["answer_from_sources"]
    assert first["capability_sha256"] is second["capability_sha256"] is None
    adapter.work=S(build_source=S(document_id="third",title="Newly created workshop"))
    assert freeze_interaction(adapter)["current_page"]=={"document_id":"third","title":"Newly created workshop"}


def test_retained_selection_keeps_exact_probability_inventory():
    retained_menu = c.digest(c.question(guidance=c._RETAINED_GUIDANCE, work_options=c._RETAINED_WORK))
    probabilities = {name: float(name == "discuss") for name in c._RETAINED_WORK}
    response = {"answers": {"requested_work": {"selected": "discuss", "probabilities": probabilities}}}
    assert c.known_semantics(retained_menu, c._resolver_digest(c._RETAINED_WORK))
    assert c.selected(response, menu=retained_menu) == "discuss"
    with pytest.raises(ValueError, match="Invalid actual semantic selection"):
        c.selected(response, menu=c.MENU_DIGEST)
    probabilities["draft_in_conversation"] = 0.0
    with pytest.raises(ValueError, match="Invalid actual semantic selection"):
        c.selected(response, menu=retained_menu)


def test_variant_approval_requires_the_explicit_choice_in_the_new_menu():
    previous = c.digest(c.question(guidance=c._PRE_APPROVAL_GUIDANCE, work_options=c._PRE_APPROVAL_WORK))
    assert c.known_semantics(previous, c._resolver_digest(c._PRE_APPROVAL_WORK))
    assert "review_variant_approval" not in c.decision_instructions(previous)
    assert "review_variant_approval" in c.decision_instructions()

    label = "review_variant_approval"
    response = {"answers": {"requested_work": {
        "selected": label,
        "probabilities": {key: float(key == label) for key in c.WORK},
    }}}
    assert c.selected(response, menu=c.MENU_DIGEST) == label
    with pytest.raises(ValueError):
        c.selected(response, menu=previous)


def test_retained_resolution_uses_the_frozen_work_inventory():
    from dataclasses import asdict
    from types import SimpleNamespace

    operations = ("answer_from_sources",)
    caps = c.Capabilities(operations, ("questions",), False)
    retained_menu = c.digest(c.question(
        guidance=c._RETAINED_GUIDANCE, work_options=c._RETAINED_WORK
    ))
    policy = SimpleNamespace(
        intentional_response_policy=c.POLICY,
        allowed_surface_operations=operations,
        plan_surface_available=False,
        action_capability_sha256=None,
        response_capabilities_sha256=c.digest(asdict(caps)),
        requested_work_menu_sha256=retained_menu,
        response_resolver_sha256=c._resolver_digest(c._RETAINED_WORK),
    )
    digest = c.digest({
        "policy": c.POLICY,
        "work": {label: asdict(work) for label, work in c._RETAINED_WORK.items()},
        "capabilities": asdict(caps),
    })
    saved_resolution = json.loads(c.canonical(c.resolve("discuss", caps)))
    saved_resolution["contract_sha256"] = digest
    event = SimpleNamespace(
        requested_work="discuss",
        intent_family=saved_resolution["intent_family"],
        operation="answer_from_sources",
        capability_sha256=None,
        response_capabilities_sha256=policy.response_capabilities_sha256,
        menu_sha256=retained_menu,
        resolver_sha256=c._resolver_digest(c._RETAINED_WORK),
        resolution=saved_resolution,
    )

    c.validate_resolution_metadata(event, policy)
    assert c.resolve("discuss", caps)["contract_sha256"] != digest
    event.resolution = {**saved_resolution, "contract_sha256": "0" * 64}
    with pytest.raises(ValueError, match="differs from its frozen response contract"):
        c.validate_resolution_metadata(event, policy)


@pytest.mark.parametrize("work", ["review_lore_page", "review_lore_page_from_conversation"])
def test_lore_page_request_cannot_fall_through_to_connected_location_review(work):
    caps = c.Capabilities(("answer_from_sources",), ("connected_page",), False)
    route = c.resolve(work, caps)
    assert route["requested_work"] == work
    assert c.resolve(work, c.Capabilities(("answer_from_sources",), ("lore_page",), False))["barrier"] is None
    assert route["purpose"] == "explain_capability"
    assert route["barrier"] == "requested_review_not_offered"
    assert all(item["id"] != "review_connected_page" for item in route["available_followups"])
    assert c.resolve("review_connected_page", caps)["barrier"] is None

    previous_lore_menu = c.digest(c.question(guidance=c._PRE_CONVERSATION_LORE_GUIDANCE,
                                             work_options=c._PRE_CONVERSATION_LORE_WORK))
    assert c.known_semantics(previous_lore_menu, c._resolver_digest(c._PRE_CONVERSATION_LORE_WORK))

    prior = c.digest(c.question(guidance=c._PRE_LORE_PAGE_GUIDANCE,
                                work_options=c._PRE_LORE_PAGE_WORK))
    assert c.known_semantics(prior, c._resolver_digest(c._PRE_LORE_PAGE_WORK))
    response = {"answers": {"requested_work": {
        "selected": "review_connected_page",
        "probabilities": {key: float(key == "review_connected_page") for key in c._PRE_LORE_PAGE_WORK},
    }}}
    assert c.selected(response, menu=prior) == "review_connected_page"
    with pytest.raises(ValueError, match="Invalid actual semantic selection"):
        c.selected(response, menu=c.MENU_DIGEST)


@pytest.mark.parametrize('guidance', [c.SOURCE_NEED_GUIDANCE, c._REUSE_SOURCE_NEED_GUIDANCE,
    c._PAGE_SOURCE_NEED_GUIDANCE, c._RETAINED_SOURCE_NEED_GUIDANCE])
@pytest.mark.parametrize('scope', c.SOURCE_NEED_OPTIONS)
def test_source_scope_recognizes_actual_current_and_original_question_contracts(guidance, scope):
    request = {'questions': {'source_need': {'type': 'choice', 'instructions': guidance,
        'criteria': dict.fromkeys(c.SOURCE_NEED_OPTIONS)}}}
    response = {'answers': {'source_need': {'selected': scope,
        'probabilities': {value: float(value == scope) for value in c.SOURCE_NEED_OPTIONS}}}}
    assert c.source_need(request, response) == scope
    request['questions']['source_need']['instructions'] = guidance + ' Unadmitted guidance.'
    with pytest.raises(ValueError, match='differs from its offered decision'):
        c.source_need(request, response)


def test_current_source_scope_keeps_prior_reuse_guidance_and_adds_background_meaning():
    assert c.SOURCE_NEED_GUIDANCE.startswith(c._REUSE_SOURCE_NEED_GUIDANCE)
    assert 'get familiar with an existing named subject' in c.SOURCE_NEED_GUIDANCE
    assert 'current-page draft is not evidence for the whole World' in c.SOURCE_NEED_GUIDANCE
    assert 'do not reacquire carried evidence' in c.SOURCE_NEED_GUIDANCE


def test_creative_chat_guidance_preserves_the_previous_frozen_menu():
    old = c.digest(c.question(guidance=c._PRE_CREATIVE_CHAT_GUIDANCE, work_options=c.WORK))
    assert old != c.MENU_DIGEST
    assert c.known_semantics(old, c.RESOLVER_DIGEST)
    assert c.menu_offers_lore_outcomes(old)
    assert c.decision_instructions(old).startswith(c._PRE_CREATIVE_CHAT_GUIDANCE)
    assert c.decision_instructions().startswith(c.GUIDANCE)
    assert 'Do not choose other_creation just because the text is creative' in c.decision_instructions()
    assert 'request for fresh source evidence' in c.decision_instructions()
    for label in ('discuss', 'draft_in_conversation', 'other_creation', 'write_current_page'):
        response = {'answers': {'requested_work': {'selected': label,
            'probabilities': {name: float(name == label) for name in c.WORK}}}}
        assert c.selected(response, menu=old) == label
        assert c.selected(response, menu=c.MENU_DIGEST) == label


def test_mixed_action_menu_is_emitted_and_previous_menu_remains_readable():
    old = c.digest(c.question(guidance=c.PRE_MIXED_ACTION_GUIDANCE, work_options=c.WORK))
    future = c.FUTURE_MIXED_ACTION_MENU_DIGEST
    assert old != future and c.digest(c.question()) == c.MENU_DIGEST == future
    assert c.known_semantics(old, c.RESOLVER_DIGEST)
    assert c.known_semantics(future, c.RESOLVER_DIGEST)
    assert c.menu_offers_lore_outcomes(future)
    assert 'separately choose whether the' in c.decision_instructions()
    assert 'separately choose whether the' not in c.decision_instructions(old)
    for label in ('discuss', 'other_creation', 'write_current_page'):
        response = {'answers': {'requested_work': {'selected': label,
            'probabilities': {name: float(name == label) for name in c.WORK}}}}
        assert c.selected(response, menu=old) == c.selected(response, menu=future) == label
    with pytest.raises(ValueError):
        c.decision_instructions('f' * 64)


def test_future_mixed_action_menu_roundtrips_frozen_action_and_barrier():
    from tests.test_build_source_free_routing import pending_execution_pair
    from application_state.agent_conversation.native_execution import NativeBuildActionV1
    _, policy = pending_execution_pair()
    action = policy.action.model_dump(mode='json', by_alias=True)
    action['requested_work_menu_sha256'] = c.FUTURE_MIXED_ACTION_MENU_DIGEST
    future_action = NativeBuildActionV1.model_validate_json(json.dumps(action))
    future_policy = policy.model_copy(update={'action': future_action})
    resolution = c.resolution_for(future_policy, 'other_creation', source_scope='source_lookup')
    assert resolution['barrier'] == 'requested_executor_not_offered'
    assert resolution['source_scope'] == 'source_lookup'
    assert resolution['operation'] == 'answer_from_sources'
    action['requested_work_menu_sha256'] = 'f' * 64
    with pytest.raises(ValueError, match='Unknown frozen Build semantic menu'):
        NativeBuildActionV1.model_validate_json(json.dumps(action))


def test_question_retry_routes_stafl_write_vote_to_chat_with_the_same_sources(monkeypatch):
    from types import SimpleNamespace

    from application_state.agent_conversation.types import RetryTurnReference
    from uuid import uuid4

    monkeypatch.setattr(c, "_captured_semantics", lambda _: (None, None, c.IMAGE_DIRECTION_MENU_DIGEST, None))
    choices = c._menu_work(c.IMAGE_DIRECTION_MENU_DIGEST)
    request = {"questions": {"source_need": {
        "type": "choice", "instructions": c.FUTURE_CURRENT_PAGE_SOURCE_NEED_GUIDANCE,
        "criteria": dict.fromkeys(c.FUTURE_CURRENT_PAGE_SOURCE_NEED_OPTIONS),
    }}}
    ballot = {"answers": {
        "requested_work": {
            "selected": "write_current_page",
            "probabilities": {label: float(label == "write_current_page") for label in choices},
        },
        "source_need": {
            "selected": "source_lookup",
            "probabilities": {"anchored": .23, "current_saved_page": .31, "source_lookup": .36, "uncertain": .10},
        },
    }}

    def opening(**mode):
        retry = RetryTurnReference(turn_id=uuid4(), revision=1, **mode)
        policy = SimpleNamespace(action=SimpleNamespace(intent=SimpleNamespace(retry_of=retry)))
        split_label = c.resolve_question_retry_work(policy, "write_current_page")
        combined = c.opening_work(policy, request, ballot, None)
        assert (split_label, "source_lookup") == combined
        return combined

    assert opening(question_only=True) == ("write_current_page", "source_lookup")
    assert opening(question_only=True, answer_in_conversation=True) == ("discuss", "source_lookup")
    assert "answer_in_conversation" not in RetryTurnReference(
        turn_id=uuid4(), revision=1, question_only=True,
    ).model_dump()
    with pytest.raises(ValueError, match="requires a question-only retry"):
        RetryTurnReference(turn_id=uuid4(), revision=1, answer_in_conversation=True)


@pytest.mark.parametrize("scope", ["anchored", "source_lookup", "uncertain"])
def test_future_missing_target_reader_preserves_old_contract_and_projects_question(scope):
    from dataclasses import replace
    from types import SimpleNamespace
    from tests.test_build_source_free_routing import pending_execution_pair
    from tests.test_surface_native_execution import build_resolution, controller

    _, old_policy = pending_execution_pair()
    original_action = old_policy.action.model_copy(update={"capabilities": replace(
        old_policy.action.capabilities, reviews=("questions",))})
    old_policy = old_policy.model_copy(update={"action": original_action})
    action = old_policy.action.model_copy(update={"requested_work_menu_sha256": c.RECOVERY_MENU_DIGEST})
    action = type(action).model_validate_json(action.model_dump_json(by_alias=True))
    policy = old_policy.model_copy(update={"action": action})
    assert c.known_semantics(c.RECOVERY_MENU_DIGEST, c.RESOLVER_DIGEST)
    assert c.RECOVERY_MENU_DIGEST != c.MENU_DIGEST
    assert c.menu_offers_lore_outcomes(c.RECOVERY_MENU_DIGEST)

    def selection(current_policy, menu):
        decision = build_resolution(current_policy, controller("build", current_policy), 3,
                                    requested="write_current_page")
        contract = c.resolution_for(current_policy, "write_current_page", source_scope=scope)
        return decision.model_copy(update={"menu_sha256": menu, "resolution": contract})

    old = selection(old_policy, old_policy.action.requested_work_menu_sha256)
    new = selection(policy, c.RECOVERY_MENU_DIGEST)
    old_execution = SimpleNamespace(policy=old_policy, events=[old])
    execution = SimpleNamespace(policy=policy, events=[new])
    assert c.placement_question(old_execution, old) is None
    assert c.selected_contract(old_execution)["barrier"] == "current_page_target_absent"
    assert c.placement_question(execution, new) == (
        "Would you like me to answer in conversation, or choose a destination on this page?")
    assert c.selected_contract(execution)["requested_work"] == "clarify_request"
    assert new.resolution["source_scope"] == scope

    forged = new.model_copy(update={"operation": "propose_build_insertion"})
    with pytest.raises(ValueError, match="frozen response contract"):
        c.placement_question(SimpleNamespace(policy=policy, events=[forged]), forged)
    without_questions = policy.model_copy(update={"action": action.model_copy(update={
        "capabilities": replace(action.capabilities, reviews=())})})
    assert c.placement_question(SimpleNamespace(policy=without_questions), new) is None
    no_barrier = new.model_copy(update={"resolution": new.resolution | {"barrier": None}})
    assert c.placement_question(execution, no_barrier) is None


def test_future_missing_target_reader_only_closes_acknowledged_source_free_question():
    from dataclasses import replace
    from application_state.agent_conversation.build_source_free import pending_source_free_terminal
    from tests.test_build_source_free_routing import pending_execution, pending_execution_pair
    from tests.test_surface_native_execution import build_resolution, controller, outcomes

    receipt, original_policy = pending_execution_pair()
    action = original_policy.action.model_copy(update={"capabilities": replace(
        original_policy.action.capabilities, reviews=("questions",))})
    old_policy = original_policy.model_copy(update={"action": action})
    policy = old_policy.model_copy(update={"action": action.model_copy(update={
        "requested_work_menu_sha256": c.RECOVERY_MENU_DIGEST})})

    def execution_for(current_policy):
        first = controller("build", current_policy)
        event = build_resolution(current_policy, first, 3, requested="write_current_page")
        event = event.model_copy(update={"menu_sha256": current_policy.action.requested_work_menu_sha256,
            "resolution": c.resolution_for(current_policy, "write_current_page", source_scope="source_lookup")})
        return pending_execution(receipt, current_policy, [first, *outcomes(first, 1), event])

    assert pending_source_free_terminal(execution_for(old_policy)) is None
    execution = execution_for(policy)
    assert pending_source_free_terminal(execution) == {
        "status": "ready", "reason": "pending_source_free_write_current_page"}
    restored = type(execution).model_validate_json(execution.model_dump_json(by_alias=True))
    assert pending_source_free_terminal(restored) == pending_source_free_terminal(execution)
    assert c.selected_contract(restored)["requested_work"] == "clarify_request"
    events = [event.model_copy(update={"outcome": "outcome_unknown"})
              if type(event) is t.ProviderOutcomeEventV1 and event.outcome == "response_received" else event
              for event in execution.events]
    assert pending_source_free_terminal(execution.model_copy(update={"events": events})) is None


def test_future_missing_target_menu_is_not_selected_by_current_producer():
    fields = c.budget_fields({"allowed_surface_operations": ["answer_from_sources"]})
    assert fields["requested_work_menu_sha256"] == c.IMAGE_DIRECTION_MENU_DIGEST
    assert fields["requested_work_menu_sha256"] != c.RECOVERY_MENU_DIGEST


@pytest.mark.parametrize("work", ["discuss", "write_current_page"])
def test_future_missing_target_split_decisions_verify_exact_offers(work):
    from copy import deepcopy
    from generationengine.types import ChoiceDecisionAnswer, DecisionResult, InferenceObservation
    from application_state.agent_conversation.jev_retrieval_contract import MODEL

    state = {"user_question": "Summarize the sources for this page.", "interaction": {
        "current_page_title": "A page", "page_target": None, "allowed_operations": ["answer_from_sources"]}}
    opening = {"model": MODEL, "state": state,
               "questions": {"requested_work": c.opening_work_question(c.RECOVERY_MENU_DIGEST)}}
    observation = InferenceObservation(provider="typesafe", resolved_model=MODEL, response_model=MODEL,
        latency_ms=1, retry_count=0, state="completed", provider_attempt_count=1)
    def answer(name, selected, choices):
        return DecisionResult(answers={name: ChoiceDecisionAnswer(selected=selected,
            probabilities={value: float(value == selected) for value in choices})},
            observation=observation).model_dump(mode="json")

    opening_response = answer("requested_work", work, opening["questions"]["requested_work"]["criteria"])
    assert c.verify_build_intent_opening(opening, opening_response, menu_digest=c.RECOVERY_MENU_DIGEST) == work
    followup = c.build_source_followup_wire(state, work, menu_digest=c.RECOVERY_MENU_DIGEST)
    source_response = answer("source_need", "source_lookup", followup["questions"]["source_need"]["criteria"])
    assert c.verify_build_source_followup(opening, opening_response, menu_digest=c.RECOVERY_MENU_DIGEST,
                                           wire=followup, response=source_response) == "source_lookup"
    altered = deepcopy(opening)
    altered["questions"]["requested_work"]["instructions"] += " changed"
    with pytest.raises(ValueError, match="intent-only ballot"):
        c.verify_build_intent_opening(altered, opening_response, menu_digest=c.RECOVERY_MENU_DIGEST)
    altered = deepcopy(followup)
    altered["state"]["selected_work"] = "plan"
    with pytest.raises(ValueError, match="differs from the verified intent context"):
        c.verify_build_source_followup(opening, opening_response, menu_digest=c.RECOVERY_MENU_DIGEST,
                                       wire=altered, response=source_response)


def test_future_missing_target_shared_record_reconstructs_clarification():
    from dataclasses import asdict
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.build_source_free import pending_source_free_terminal
    from application_state.agent_conversation.native_execution import SurfaceNativeExecutionPolicyV1
    from application_state.agent_conversation.native_writer import model_work_frame
    from application_state.agent_conversation.native_build_work_view import semantic_frame
    from tests.test_build_source_free_protocol import shared_build_storage_row

    _, row, references = shared_build_storage_row("opening")
    execution = row["graph_context_execution"]
    action = execution["policy"]["action"]
    action["requested_work_menu_sha256"] = c.RECOVERY_MENU_DIGEST
    action["capabilities"]["reviews"] = ["questions"]
    policy = SurfaceNativeExecutionPolicyV1.model_validate_json(json.dumps(execution["policy"]))
    contract = c.resolution_for(policy, "write_current_page", source_scope="source_lookup")
    execution["execution_policy_sha256"] = t.canonical_sha256({
        key: execution[key] for key in ("schema", "context_receipt_sha256", "policy")})
    for event in execution["events"]:
        if "execution_policy_sha256" in event:
            event["execution_policy_sha256"] = execution["execution_policy_sha256"]
        if event["kind"] == "build_opening_intent_selected_v1":
            event["requested_work"] = "write_current_page"
        if event["kind"] == "build_requested_work_resolved_v1":
            event.update(requested_work="write_current_page", intent_family=contract["intent_family"],
                operation=contract["operation"], resolution=contract, menu_sha256=c.RECOVERY_MENU_DIGEST,
                response_capabilities_sha256=c.digest(asdict(policy.action.capabilities)),
                broker_operation_id=c.operation_id_for(row["turn_id"], row["attempt"],
                                                        event["machine_request_id"], "write_current_page"),
                arguments_sha256=c.digest({}))
    work_event = next(event for event in execution["events"]
                      if event["kind"] == "build_requested_work_resolved_v1")
    # Storage-shaped fixture only: this does not claim APP accepted the selection
    # proof or that a provider/HTTP request produced these synthetic events.
    writer_selection = t.BuildWriterEvidenceSelectionV2(
        kind="build_writer_evidence_selection_v2", event_id=uuid4(), sequence=len(execution["events"]),
        policy="source_unit_selection_event_closure_v2", mode="empty_catalog",
        controller_attempt_id=work_event["controller_attempt_id"],
        controller_envelope_sha256=work_event["controller_envelope_sha256"],
        controller_response_sha256=None, catalog_sha256=c.digest({}), basis_sha256="a" * 64,
        terminal_disposition={"status": "ready", "reason": "pending_source_free_write_current_page"},
        judgments={}, requested_unit_ids=[], expanded_unit_ids=[], omitted_unit_ids=[],
        source_event_ids=[], section_read_ids=[])
    execution["events"].append(writer_selection.model_dump(mode="json", by_alias=True))
    restored = repository._turn_from_row(None, row, references=references)
    work = restored.graph_context_execution
    assert pending_source_free_terminal(work) == {
        "status": "ready", "reason": "pending_source_free_write_current_page"}
    assert c.selected_contract(work)["requested_work"] == "clarify_request"
    frame = model_work_frame(restored.graph_context_receipt, work, provenance=restored.provenance,
        idempotency_key=restored.idempotency_key, work_proof={}, world_id=restored.world_id,
        conversation_id=restored.conversation_id, turn_id=restored.turn_id, attempt=restored.attempt)
    assert frame["response_contract"]["requested_work"] == "clarify_request"
    assert "captured_editor" not in frame
    rendered = json.dumps(semantic_frame(frame, work))
    assert str(restored.turn_id) not in rendered
    assert str(restored.conversation_id) not in rendered


def enable_future_missing_target_fixture(monkeypatch):
    from dataclasses import replace
    from tests import test_build_source_free_protocol as owner
    from tests import test_surface_native_execution as fixture

    original_pair = owner.pending_execution_pair
    original_resolution = fixture.build_resolution

    def future_pair(**kwargs):
        receipt, policy = original_pair(**kwargs)
        action = policy.action.model_copy(update={"requested_work_menu_sha256": c.RECOVERY_MENU_DIGEST,
            "capabilities": replace(policy.action.capabilities, reviews=("questions",))})
        return receipt, policy.model_copy(update={"action": action})

    def future_resolution(policy, *args, **kwargs):
        event = original_resolution(policy, *args, **kwargs)
        return event.model_copy(update={"menu_sha256": policy.action.requested_work_menu_sha256})

    monkeypatch.setattr(owner, "pending_execution_pair", future_pair)
    monkeypatch.setattr(fixture, "build_resolution", future_resolution)
    return owner


@pytest.mark.parametrize("outcome", ["question", "unbound_source", "empty", "no_question"])
def test_future_missing_target_writer_projects_question_without_source_reads(monkeypatch, outcome):
    import asyncio
    import httpx
    from apps.live_control_server.services import build_jev_dispatch
    from generationengine import GenerationEngineError

    monkeypatch.setattr(build_jev_dispatch, "MODEL", "jev-1.14.0")
    owner = enable_future_missing_target_fixture(monkeypatch)
    with owner.pending_writer_completion_case(monkeypatch, source_free_work="write_current_page",
            source_scope="source_lookup", native_json=True) as (state, adapter, rules, writer, prepared):
        assert writer.provider_work["build_work"]["requested_work"]["requested_work"] == "clarify_request"
        def respond(request):
            body = json.loads(request.content)
            schema = body["text"]["format"]["schema"]
            candidate = {"answer_segments": [], "limitations": [], "collaboration": {"kind": "questions",
                "questions": [{"text": "Answer here, or choose a destination on the page?"}]}}
            if outcome == "unbound_source":
                candidate["answer_segments"] = [{"kind": "source_passage_claim", "text": "Unsupported.",
                                                 "passage_handles": ["invented"]}]
            elif outcome == "empty":
                candidate["collaboration"] = None
            elif outcome == "no_question":
                candidate["collaboration"] = None
                candidate["answer_segments"] = [{"kind": "discussion", "text": "I cannot proceed."}]
            if "schema" in schema["properties"]:
                candidate["schema"] = schema["properties"]["schema"]["const"]
            if "requested_detail_gaps" in schema["properties"]:
                candidate["requested_detail_gaps"] = []
            return httpx.Response(200, request=request, json={"id": "synthetic", "object": "response",
                "created_at": 1, "model": body["model"], "status": "completed", "output": [{
                    "type": "message", "id": "synthetic_message", "role": "assistant", "status": "completed",
                    "content": [{"type": "output_text", "text": json.dumps(candidate), "annotations": []}]}]})
        if outcome == "question":
            completed = asyncio.run(writer.run(transport=httpx.MockTransport(respond), api_key="synthetic"))
            assert completed.status == "completed" and completed.completion.collaboration.kind == "questions"
            assert state.completions == 1
        else:
            with pytest.raises(GenerationEngineError):
                asyncio.run(writer.run(transport=httpx.MockTransport(respond), api_key="synthetic"))
            assert state.completions == 0
        assert state.retained_reads == 0 and state.materialized == 0


def test_future_missing_target_completion_harness_asks_without_retrieval(monkeypatch):
    from types import SimpleNamespace
    from apps.live_control_server.services import (build_jev_dispatch, build_jev_writer_selection,
        plan_jev_driver, plan_jev_rules_runtime, plan_jev_writer)
    from apps.live_control_server.services.build_jev_harness import BuildJevHarness

    monkeypatch.setattr(build_jev_dispatch, "MODEL", "jev-1.14.0")
    owner = enable_future_missing_target_fixture(monkeypatch)
    with owner.pending_writer_runtime_case(monkeypatch, source_free_work="write_current_page",
                                           source_scope="source_lookup") as (state, adapter, _, _):
        work = next(event for event in state.turn.graph_context_execution.events
                    if type(event) is t.BuildRequestedWorkResolutionV1)
        def forbidden(*args, **kwargs):
            pytest.fail("Clarification attempted a source read")
        monkeypatch.setattr(plan_jev_driver, "PlanJevDriver", forbidden)
        class Rules:
            def __init__(self, *args): pass
            def restore_pending(self): pass
        monkeypatch.setattr(plan_jev_rules_runtime, "PlanRulesRuntime", Rules)
        class Selection:
            catalog = ()
            def __init__(self, actual_adapter, driver, terminal):
                assert terminal == {"status": "ready", "reason": "pending_source_free_write_current_page"}
            def settle_empty(self): pass
        monkeypatch.setattr(build_jev_writer_selection, "WriterSelectionDriver", Selection)
        result = object()
        class Writer:
            call = None
            output_limit_exceeded = False
            failure_stage = "capture"
            def __init__(self, *args, **kwargs): self.instructions = ""
            async def run(self, **kwargs):
                assert "answer in conversation, or choose a destination" in self.instructions
                return result
        monkeypatch.setattr(plan_jev_writer, "PlanJevWriter", Writer)
        adapter.build_frozen_history = ()
        adapter.stop = lambda: None
        harness = BuildJevHarness()
        harness.calls, harness.rules_capability, harness.writer_transport = [], None, None
        assert harness._native_completion(adapter, SimpleNamespace(operation=work.operation, selection=work)) is result
        assert state.retained_reads == 0 and state.materialized == 0
