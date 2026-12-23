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
        "questions": [{"text": "Which person should we develop?", "options": None}],
    }
    Draft202012Validator(c.output_schema(p)).validate(raw)
    result = c.normalize(json.dumps(raw), p)
    assert (
        result["answer_segments"] == []
        and result["collaboration"] == {
            "kind": "questions", "questions": [{"text": "Which person should we develop?"}],
        }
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


def test_grounded_options_are_preserved_by_clarification_writer_contract():
    p, raw = packet("clarify_request"), neutral()
    raw["answer_segments"] = []
    raw["collaboration"] = {
        "kind": "questions",
        "questions": [{"text": "Which should I verify?", "options": ["The name", "The location"]}],
    }
    Draft202012Validator(c.output_schema(p)).validate(raw)
    assert c.normalize(json.dumps(raw), p)["collaboration"] == raw["collaboration"]
    raw["collaboration"]["questions"][0]["options"] = ["The name", " the  name "]
    with pytest.raises(ValueError, match="distinct and readable"):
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
        request=S(_admission=S(pointer=pointer),build_image_move_capture=None,build_write_capability=None,build_draft_context=None,build_authored_references=None),
        service=S(),work=S(build_source=S(document_id="first",title="Workshop")))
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



def test_tied_source_need_does_not_override_build_clarification(monkeypatch):
    monkeypatch.setattr(c, "_captured_semantics", lambda _: (None, None, c.SCOPED_BUILD_MENU_DIGEST, None))
    menu = c.opening_work_question(c.SCOPED_BUILD_MENU_DIGEST)["criteria"]
    request = {"questions": {"source_need": c.source_need_question()}}
    source_vote = {"selected": "source_lookup", "probabilities": {
        "anchored": .5, "source_lookup": .5,
    }}

    def response(label):
        return {"answers": {
            "requested_work": {"selected": label, "probabilities": {k: float(k == label) for k in menu}},
            "source_need": source_vote,
        }}

    assert c.opening_work(None, request, response("clarify_request"), None) == (
        "clarify_request", "anchored",
    )
    with pytest.raises(c.UnresolvedDiscussionSource):
        c.opening_work(None, request, response("discuss"), None)
    del source_vote["probabilities"]["anchored"]
    with pytest.raises(ValueError, match="Invalid actual semantic selection"):
        c.opening_work(None, request, response("clarify_request"), None)


def test_opening_intent_requires_the_acknowledged_response(monkeypatch):
    from types import SimpleNamespace

    identity = ("typesafe", "jev-1.14.0", "typesafe_decision")
    policy = SimpleNamespace(provider_roles=SimpleNamespace(
        controller=SimpleNamespace(identity=lambda: identity),
        writer=SimpleNamespace(identity=lambda: ("openai", "writer", "responses")),
    ))
    monkeypatch.setattr(c, "_captured_semantics", lambda _: (None, None, c.SCOPED_BUILD_MENU_DIGEST, None))
    attempt = t.ProviderAttemptAuthorizedEventV5.model_construct(
        context_phase="select", provider_attempt_id=uuid4(), envelope_sha256="a" * 64,
        provider=identity[0], model=identity[1], api_mode=identity[2],
    )
    response = t.ProviderOutcomeEventV1(
        kind="provider_outcome", event_id=uuid4(), sequence=1, provider_attempt_id=attempt.provider_attempt_id,
        outcome="response_received", response_sha256="b" * 64,
    )
    intent = t.BuildOpeningIntentSelectedV1(
        kind="build_opening_intent_selected_v1", event_id=uuid4(), sequence=2,
        controller_attempt_id=attempt.provider_attempt_id, controller_envelope_sha256=attempt.envelope_sha256,
        controller_response_sha256=response.response_sha256, requested_work="discuss",
    )
    c.validate_native_action_events(SimpleNamespace(policy=policy, events=[attempt, response, intent]))

    for events in (
        [attempt, intent],
        [attempt, response, intent.model_copy(update={"controller_envelope_sha256": "c" * 64})],
        [attempt, response, intent, intent],
        [attempt, response, intent.model_copy(update={"requested_work": "not_offered"})],
    ):
        with pytest.raises(ValueError, match="acknowledged controller"):
            c.validate_native_action_events(SimpleNamespace(policy=policy, events=events))


def test_build_followup_offers_paragraph_placement_for_prose_and_generated_image(monkeypatch):
    from types import SimpleNamespace

    from application_state.build_proposal import prose_catalog, prose_decision

    capability = SimpleNamespace(basis=SimpleNamespace(caret=4))
    catalog = object()
    monkeypatch.setattr(prose_catalog, "catalog_for_build_capability", lambda cap: catalog if cap is capability else None)

    def opening(question, title, captured, *, caret, generated_image):
        assert (question, title, captured, caret) == ("Add a line.", "Edge", catalog, 4)
        return {}, (SimpleNamespace(name="paragraph_work", question="Place image?" if generated_image else "Place text?", options=("place", "skip")),)

    monkeypatch.setattr(prose_decision, "build_boundary_opening", opening)
    state = {"user_question": "Add a line.", "interaction": {"current_page_title": "Edge"}}
    kwargs = {"menu_digest": c.SCOPED_BUILD_MENU_DIGEST, "write_capability": capability}
    discussion = c.build_source_followup_wire(state, "discuss", **kwargs)
    edit = c.build_source_followup_wire(state, "write_current_page", **kwargs)
    assert set(discussion["questions"]) == {"source_need"}
    assert edit["questions"]["paragraph_work"]["criteria"] == {"place": None, "skip": None}
    image = c.build_source_followup_wire(state, "place_generated_image", related_pages=(object(),), **kwargs)
    assert image["questions"]["paragraph_work"]["instructions"] == "Place image?"
    assert image["questions"]["paragraph_work"]["criteria"] == edit["questions"]["paragraph_work"]["criteria"]
    assert "related_page_labels" not in image["state"]["interaction"]


def test_build_image_followup_projects_only_the_captured_offer():
    from types import SimpleNamespace

    state = {"user_question": "Move this map right.", "interaction": {"surface": "build"}}
    image_move = SimpleNamespace(
        question=state["user_question"],
        semantic_state=lambda: {"author_selected_occurrence": "image1"},
        wire_questions=lambda: {"image_move_occurrence": {
            "type": "choice", "instructions": "Which occurrence?", "criteria": {"image1": None},
        }},
    )
    wire = c.build_source_followup_wire(state, "write_current_page",
        menu_digest=c.SCOPED_BUILD_MENU_DIGEST, image_move=image_move)
    assert wire["state"]["interaction"]["image_move"] == image_move.semantic_state()
    assert wire["questions"]["image_move_occurrence"] == image_move.wire_questions()["image_move_occurrence"]
    assert "image_move" not in state["interaction"]
    image_move.question = "Change the prose."
    with pytest.raises(ValueError, match="opening utterance"):
        c.build_source_followup_wire(state, "write_current_page",
            menu_digest=c.SCOPED_BUILD_MENU_DIGEST, image_move=image_move)


def test_scoped_opening_distinguishes_image_direction_from_generation_and_retains_prior_menu():
    from application_state.agent_conversation import build_intentional_response as contract

    prior_menu = "96ac5b43037a5f8d723aaa5cf200c4c2f99415e9d76c446c1da9a3e3cda6a05d"
    retained_resolver = contract._resolver_digest(contract._RETAINED_SCOPED_BUILD_WORK)
    assert contract.known_semantics(prior_menu, retained_resolver)
    direction_menu = contract.digest(contract.question(
        guidance=contract._IMAGE_DIRECTION_SCOPED_BUILD_GUIDANCE,
        work_options=contract._RETAINED_SCOPED_BUILD_WORK,
    ))
    assert contract.known_semantics(direction_menu, retained_resolver)
    prior = contract.opening_work_question(prior_menu)
    current = contract.opening_work_question(contract.SCOPED_BUILD_MENU_DIGEST)
    assert current["criteria"].keys() - prior["criteria"].keys() == {"place_generated_image"}
    assert contract.opening_work_question(direction_menu)["criteria"] == prior["criteria"]
    assert "choose prepare_image even when the author says not to generate yet" in current["instructions"]
    assert "Generate is a separate explicit approval" in current["instructions"]
    assert "Generate is a separate explicit approval" not in prior["instructions"]


def test_question_retry_routes_stafl_write_vote_to_chat_with_the_same_sources(monkeypatch):
    from types import SimpleNamespace

    from application_state.agent_conversation.types import RetryTurnReference
    from uuid import uuid4

    monkeypatch.setattr(c, "_captured_semantics", lambda _: (None, None, c.SCOPED_BUILD_MENU_DIGEST, None))
    choices = c.opening_work_question(c.SCOPED_BUILD_MENU_DIGEST)["criteria"]
    request = {"questions": {"source_need": c.source_need_question()}}
    ballot = {"answers": {
        "requested_work": {
            "selected": "write_current_page",
            "probabilities": {label: float(label == "write_current_page") for label in choices},
        },
        "source_need": {
            "selected": "source_lookup",
            "probabilities": {"anchored": .39, "source_lookup": .61},
        },
    }}

    def opening(**mode):
        retry = RetryTurnReference(turn_id=uuid4(), revision=1, **mode)
        policy = SimpleNamespace(action=SimpleNamespace(intent=SimpleNamespace(retry_of=retry)))
        split_label = c.resolve_question_retry_work(policy, "write_current_page")
        combined = c.opening_work(policy, request, ballot, None)
        assert (split_label, ballot["answers"]["source_need"]["selected"]) == combined
        return combined

    assert opening(question_only=True) == ("write_current_page", "source_lookup")
    assert opening(question_only=True, answer_in_conversation=True) == ("discuss", "source_lookup")
    assert "answer_in_conversation" not in RetryTurnReference(
        turn_id=uuid4(), revision=1, question_only=True,
    ).model_dump()
    with pytest.raises(ValueError, match="requires a question-only retry"):
        RetryTurnReference(turn_id=uuid4(), revision=1, answer_in_conversation=True)

    ballot["answers"]["source_need"] = {"selected": "source_lookup", "probabilities": {
        "anchored": .5, "source_lookup": .5,
    }}
    with pytest.raises(c.UnresolvedDiscussionSource):
        opening(question_only=True, answer_in_conversation=True)


def test_build_scope_requires_binary_choice_for_new_ballot_and_keeps_retained_proof():
    from copy import deepcopy
    from types import SimpleNamespace
    from uuid import uuid4

    from application_state.agent_conversation.jev_retrieval_contract import MODEL
    from application_state.agent_conversation.types import RetryTurnReference
    from generationengine.types import ChoiceDecisionAnswer, DecisionResult, InferenceObservation

    menu = c.SCOPED_BUILD_MENU_DIGEST
    retry = RetryTurnReference(turn_id=uuid4(), revision=1, question_only=True, answer_in_conversation=True)
    policy = SimpleNamespace(action=SimpleNamespace(intent=SimpleNamespace(retry_of=retry)))
    opening = {"model": MODEL, "state": {"user_question": "What happened at the bridge?", "interaction": {}},
               "questions": {"requested_work": c.opening_work_question(menu)}}
    observation = InferenceObservation(provider="typesafe", resolved_model=MODEL, response_model=MODEL,
        latency_ms=1, retry_count=0, state="completed", provider_attempt_count=1)
    opening_response = DecisionResult(answers={"requested_work": ChoiceDecisionAnswer(
        selected="write_current_page", probabilities={key: float(key == "write_current_page")
            for key in opening["questions"]["requested_work"]["criteria"]})},
        observation=observation).model_dump(mode="json")
    scope = c.build_source_followup_wire(opening["state"], "write_current_page", menu_digest=menu)
    assert tuple(scope["questions"]["source_need"]["criteria"]) == ("anchored", "source_lookup")
    historical = DecisionResult(answers={"source_need": ChoiceDecisionAnswer(
        selected="uncertain", probabilities={"anchored": .20, "source_lookup": .30, "uncertain": .50})},
        observation=observation).model_dump(mode="json")
    tied = DecisionResult(answers={"source_need": ChoiceDecisionAnswer(
        selected="source_lookup", probabilities={"anchored": .5, "source_lookup": .5})},
        observation=observation).model_dump(mode="json")

    def verify(wire, response):
        return c.verify_build_source_followup(opening, opening_response,
            menu_digest=menu, wire=wire, response=response, policy=policy)

    with pytest.raises(ValueError, match="Invalid actual semantic selection"):
        verify(scope, historical)
    with pytest.raises(c.UnresolvedDiscussionSource):
        verify(scope, tied)

    retained = deepcopy(scope)
    retained["questions"]["source_need"] = c._retained_source_need_question(c._DISCUSSION_SOURCE_NEED_GUIDANCE)
    assert verify(retained, historical) == "uncertain"
    retained["state"]["user_question"] = "Use a different request."
    with pytest.raises(ValueError, match="differs from the verified intent context"):
        verify(retained, historical)


@pytest.mark.parametrize("retry_mode,opening,resolved,allowed", [
    ({}, "discuss", "discuss", True),
    ({"question_only": True, "answer_in_conversation": True}, "write_current_page", "write_current_page", True),
    ({"question_only": True, "answer_in_conversation": True}, "write_current_page", "discuss", True),
    ({"question_only": True}, "write_current_page", "discuss", False),
    ({"question_only": True, "answer_in_conversation": True}, "prepare_image", "discuss", False),
])
def test_split_retry_reader_preserves_opening_and_rejects_unadmitted_mapping(retry_mode, opening, resolved, allowed):
    from application_state.agent_conversation import repository
    from tests.test_build_source_free_protocol import shared_build_storage_row

    _, row, references = shared_build_storage_row("settled")
    turn = repository._turn_from_row(None, row, references=references)
    execution = turn.graph_context_execution
    action = execution.policy.action
    retry = t.RetryTurnReference(turn_id=uuid4(), revision=1, **retry_mode)
    action = action.model_copy(update={"intent": action.intent.model_copy(update={"retry_of": retry})})
    policy = execution.policy.model_copy(update={"action": action})
    events = []
    for event in execution.events:
        if type(event) is t.BuildOpeningIntentSelectedV1:
            event = event.model_copy(update={"requested_work": opening})
        elif type(event) is t.BuildRequestedWorkResolutionV1:
            resolution = c.resolution_for(policy, resolved, source_scope="source_lookup")
            event = event.model_copy(update={"requested_work": resolved,
                "intent_family": resolution["intent_family"], "operation": resolution["operation"],
                "resolution": resolution})
        events.append(event)
    candidate = execution.model_copy(update={"policy": policy, "events": events})
    if allowed:
        c.validate_native_action_events(candidate)
    else:
        with pytest.raises(ValueError, match="cannot replace the retained opening intent"):
            c.validate_native_action_events(candidate)


@pytest.mark.parametrize("marked", [True, False])
def test_split_retry_reader_reconstructs_captured_draft_record(marked):
    from hashlib import sha256
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.build_draft_context import (
        BuildDraftContextRecordV1, BuildDraftContextRequestV1, BuildDraftSnapshotV1, digest,
    )
    from application_state.errors import ApplicationStateIntegrityError
    from tests.test_build_source_free_protocol import shared_build_storage_row

    _, row, references = shared_build_storage_row("settled")
    execution = row["graph_context_execution"]
    intent = execution["policy"]["action"]["intent"]
    basis = row["graph_context_receipt"]["work_context"]["source_basis"]
    pointer_revision = row["graph_context_receipt"]["native_query"]["conversation_observation"]["pointer_revision"]
    snapshot = BuildDraftSnapshotV1(**basis, draft_markdown="draft",
        draft_sha256=sha256(b"draft").hexdigest(), editor_sha256="c" * 64, draft_generation=1)
    request = BuildDraftContextRequestV1(snapshot=snapshot, conversation_id=row["conversation_id"],
                                         expected_pointer_revision=pointer_revision)
    intent["build_draft_context_sha256"] = digest(request.model_dump(mode="json", by_alias=True))
    intent["retry_of"] = {"turn_id": str(uuid4()), "revision": 1, "question_only": True,
                          **({"answer_in_conversation": True} if marked else {})}
    fingerprint = t.submitted_turn_intent_fingerprint_v2(t.BuildGraphIntentV1.model_validate(intent))
    row["submitted_intent_fingerprint_v2"] = fingerprint
    record = BuildDraftContextRecordV1(record_id=uuid4(), turn_id=row["turn_id"],
        conversation_id=row["conversation_id"], attempt=1, submitted_intent_fingerprint=fingerprint,
        expected_pointer_revision=pointer_revision, snapshot=snapshot)
    capture = t.BuildDraftContextCapturedV1(kind="build_draft_context_captured_v1", event_id=uuid4(),
                                            sequence=0, record=record)
    execution["execution_policy_sha256"] = t.canonical_sha256({
        key: execution[key] for key in ("schema", "context_receipt_sha256", "policy")})
    for event in execution["events"]:
        event["sequence"] += 1
        if "execution_policy_sha256" in event:
            event["execution_policy_sha256"] = execution["execution_policy_sha256"]
        if event["kind"] == "build_opening_intent_selected_v1":
            event["requested_work"] = "write_current_page"
    execution["events"].insert(0, capture.model_dump(mode="json", by_alias=True))
    if marked:
        restored = repository._turn_from_row(None, row, references=references)
        opening = next(e for e in restored.graph_context_execution.events if type(e) is t.BuildOpeningIntentSelectedV1)
        resolved = next(e for e in restored.graph_context_execution.events if type(e) is t.BuildRequestedWorkResolutionV1)
        assert (opening.requested_work, resolved.requested_work) == ("write_current_page", "discuss")
    else:
        with pytest.raises(ApplicationStateIntegrityError, match="Stored native context failed typed validation"):
            repository._turn_from_row(None, row, references=references)


@pytest.mark.parametrize('case', ['marked', 'unmarked', 'changed_controller', 'changed_receipt'])
def test_split_retry_reader_loads_exact_row_from_postgres(case, monkeypatch, application_state_dsn):
    """The actual turn reader accepts only the marked historical mismatch."""
    from copy import deepcopy
    import psycopg
    from psycopg.types.json import Jsonb
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.service import AgentConversationService
    from application_state.errors import ApplicationStateIntegrityError

    marked = case != 'unmarked'
    captured = []
    original = repository._turn_from_row
    def capture(conn, row, **kwargs):
        captured.append((deepcopy(row), deepcopy(kwargs['references'])))
        return original(conn, row, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(repository, '_turn_from_row', capture)
        test_split_retry_reader_reconstructs_captured_draft_record(marked)
    (row, references), = captured
    if case == 'changed_controller':
        resolution = next(event for event in row['graph_context_execution']['events']
                          if event['kind'] == 'build_requested_work_resolved_v1')
        resolution['controller_envelope_sha256'] = '0' * 64
    elif case == 'changed_receipt':
        resolution = next(event for event in row['graph_context_execution']['events']
                          if event['kind'] == 'native_build_source_settled_v1')
        resolution['pending_context_receipt_sha256'] = '0' * 64
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute('''INSERT INTO agent.conversation
            (conversation_id,world_id,status,revision,next_turn_sequence,created_at,updated_at,archived_at)
            VALUES (%s,%s,'archived',1,2,%s,%s,%s)''',
            (row['conversation_id'],row['world_id'],row['accepted_at'],row['updated_at'],row['updated_at']))
        conn.execute('''INSERT INTO agent.turn
            (turn_id,conversation_id,world_id,idempotency_key,sequence,revision,status,request_fingerprint,
             idempotency_fingerprint,user_text,assistant_text,failure_code,surface_resolution,surface_id,
             surface_instance_id,submitted_intent_fingerprint_v1,submitted_intent_fingerprint_v2,
             graph_context_receipt,graph_context_execution,completion,attempt,claim_expires_at,
             accepted_at,completed_at,updated_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
            (row['turn_id'],row['conversation_id'],row['world_id'],row['idempotency_key'],row['sequence'],
             row['revision'],row['status'],'0'*64,'1'*64,row['user_text'],row['assistant_text'],
             row['failure_code'],row['surface_resolution'],row['surface_id'],row['surface_instance_id'],
             row['submitted_intent_fingerprint_v1'],row['submitted_intent_fingerprint_v2'],
             Jsonb(row['graph_context_receipt']),Jsonb(row['graph_context_execution']),None,row['attempt'],
             row['claim_expires_at'],row['accepted_at'],row['completed_at'],row['updated_at']))
        primary, supporting, selected = references
        for role, values in (('primary', [primary]), ('supporting', supporting), ('selected', [selected])):
            for ordinal, item in enumerate(values):
                ref = item.model_dump(mode='python')
                conn.execute('''INSERT INTO agent.turn_reference
                    (turn_id,reference_role,ordinal,resolution,kind,object_id,revision,content_sha256,
                     object_revision,work_revision_id,revision_n)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
                    (row['turn_id'],role,ordinal,ref['resolution'],ref['kind'],ref['object_id'],ref['revision'],
                     ref['content_sha256'],ref['object_revision'],ref['work_revision_id'],ref['revision_n']))
        conn.commit()
    service = AgentConversationService()
    if case == 'marked':
        loaded = service.inspect_turn(world_id=row['world_id'], turn_id=row['turn_id'])
        assert loaded.graph_context_execution.model_dump(mode='json', by_alias=True) == row['graph_context_execution']
        assert loaded.graph_context_receipt.model_dump(mode='json', by_alias=True) == row['graph_context_receipt']
    else:
        with pytest.raises(ApplicationStateIntegrityError, match='Stored native context failed typed validation'):
            service.inspect_turn(world_id=row['world_id'], turn_id=row['turn_id'])


def test_fresh_build_source_ballot_distinguishes_corpus_research_from_anchored_context():
    state = {
        "user_question": "Check the recps: the page is named Copper House, what is it called in the recaps?",
        "interaction": {},
    }
    old_menu = c.digest(c.question(guidance=c._IMAGE_PLACEMENT_SCOPED_BUILD_GUIDANCE,
                                  work_options=c._SCOPED_BUILD_WORK))
    current = c.build_source_followup_wire(state, "discuss", menu_digest=c.SCOPED_BUILD_MENU_DIGEST)
    previous = c.build_source_followup_wire(state, "discuss", menu_digest=old_menu)
    guidance = current["questions"]["source_need"]["instructions"]
    assert "research the World corpus" in guidance
    assert "resolve competing names or accounts" in guidance
    assert "without specifying where to look" in guidance
    assert "minor misspellings" in guidance
    assert "no new search" in guidance
    assert previous["questions"]["source_need"] == c.source_need_question()
    assert c.known_semantics(old_menu, c.SCOPED_BUILD_RESOLVER_DIGEST)


@pytest.mark.parametrize("contextual", [False, True])
@pytest.mark.parametrize("change", [None, "mixed", "later_turn", "stale_pointer", "other_page", "altered_answer", "altered_request"])
def test_saved_clarification_choice_is_bound_to_the_latest_build_reply(monkeypatch, change, contextual):
    from types import SimpleNamespace as Record
    from uuid import uuid4
    from application_state.agent_conversation import build_clarification_choice as choices
    from application_state.agent_conversation.types import BuildClarificationChoiceV1

    saved = Record(turn_id=uuid4(), user_text="Develop the site.")
    action = Record()
    choice = BuildClarificationChoiceV1(turn_id=saved.turn_id, pointer_revision=3, option_index=1)
    submission = Record(
        world_id="world", conversation_id=uuid4(),
        provenance=Record(primary_work=Record(object_id="current-page")),
        user_text="Outline its history from the recap." if contextual else "Outline its history",
        graph_context_execution=Record(policy=Record(action=action)),
    )
    action.clarification_inputs = ("Different request" if change == "altered_request" else saved.user_text, submission.user_text)
    latest = Record(turn_id=uuid4()) if change == "later_turn" else saved
    if change == "mixed":
        latest = Record(envelope=saved)
    monkeypatch.setattr(choices.repository, "list_turn_page", lambda *args, **kwargs: ([latest], False))
    reply = {"kind": "questions", "source": {"surface_id": "build", "document_id": "current-page"},
             "questions": [{"text": "Which direction?", "options": ["Name the site", "Outline its history"]}]}
    if contextual:
        reply["continuations"] = ["Suggest a name from the recap.", "Outline its history from the recap."]
    monkeypatch.setattr(choices, "_reply_object", lambda *args: reply)
    if change == "other_page":
        reply["source"]["document_id"] = "unrelated-page"
    if change == "altered_answer":
        submission.user_text += " and update every related page"
    pointer = Record(revision=4 if change == "stale_pointer" else 3)
    intent = Record(clarification_choice=choice)
    if change in (None, "mixed"):
        choices.validate_choice(None, submission, pointer, intent)
    else:
        with pytest.raises(choices.BuildClarificationChoiceUnavailable):
            choices.validate_choice(None, submission, pointer, intent)


def test_saved_page_discussion_proof_binds_scope_to_its_original_menu():
    from generationengine.types import ChoiceDecisionAnswer, DecisionResult, InferenceObservation

    prior = "1f07f0f68bfcd083005cdc93eb110ccb4f31d3aca431055dfa31549e0a8d1e3c"
    current = c.SCOPED_BUILD_MENU_DIGEST
    assert prior != current
    assert c.opening_work_question(prior, contextual=True)["criteria"] == (
        c.opening_work_question(current, contextual=True)["criteria"])
    assert c.opening_discussion_source_question(menu_digest=current) == c.opening_discussion_source_question()
    for menu, other in ((prior, current), (current, prior), (c.WORLD_MENU, c._PRIOR_WORLD_MENU),
                        (c._PRIOR_WORLD_MENU, c.WORLD_MENU), (c._PRIOR_SCOPED_MENU, current)):
        questions = dict(requested_work=c.opening_work_question(menu),
                         source_need=c.opening_discussion_source_question(menu_digest=menu))
        wire = dict(model="jev-1.14.0", state=dict(user_question="Cite the saved page.", interaction={}),
                    questions=questions)
        response = DecisionResult(
            answers={key: ChoiceDecisionAnswer(selected=choice, probabilities={
                label: float(label == choice) for label in questions[key]["criteria"]})
                for key, choice in (("requested_work", "discuss"), ("source_need", "source_lookup"))},
            observation=InferenceObservation(provider="typesafe", resolved_model="jev-1.14.0",
                response_model="jev-1.14.0", latency_ms=1, retry_count=0, state="completed",
                provider_attempt_count=1),
        ).model_dump(mode="json")
        assert c.verify_build_intent_opening(wire, response, menu_digest=menu) == "discuss"
        assert c.source_need(wire, response) == "source_lookup"
        questions["source_need"] = c.opening_discussion_source_question(menu_digest=other)
        with pytest.raises(ValueError, match="admitted ballot"):
            c.verify_build_intent_opening(wire, response, menu_digest=menu)


@pytest.mark.parametrize("answers,message,valid", [
    (["Quiet", "A theft"], "1. Quiet\n2. A theft", True),
    (["Quiet\n2. A theft", None], "1. Quiet\n2. A theft", False),
    (["Quiet\n2. A theft", None], "1. Quiet\n   2. A theft", True),
    ([None, "A theft"], "2. A theft", True),
    ([None, "A theft"], "1. A theft", False),
    (["Quiet"], "Quiet", False),
    (["Quiet", "A theft"], "1. Quiet\n2. An ambush", False),
])
def test_bound_written_answers(monkeypatch, answers, message, valid):
    from types import SimpleNamespace as Record
    from application_state.agent_conversation import build_clarification_choice as choices

    saved = Record(turn_id=uuid4(), user_text="Draft a scene.")
    monkeypatch.setattr(choices.repository, "list_turn_page", lambda *a, **kw: ([saved], False))
    monkeypatch.setattr(choices, "_reply_object", lambda *a: {
        "kind": "questions", "source": {"surface_id": "build", "document_id": "page"},
        "questions": [{"text": "Tone?"}, {"text": "Conflict?"}]})
    submission = Record(world_id="world", conversation_id=uuid4(), user_text=message,
                        graph_context_execution=Record(policy=Record(action=Record(clarification_inputs=(saved.user_text, *filter(None, answers))))),
                        provenance=Record(primary_work=Record(object_id="page")))
    choice = t.BuildClarificationChoiceV1(turn_id=saved.turn_id, pointer_revision=3, answers=answers)
    args = (None, submission, Record(revision=3), Record(clarification_choice=choice))
    if valid:
        choices.validate_choice(*args)
    else:
        with pytest.raises(choices.BuildClarificationChoiceUnavailable):
            choices.validate_choice(*args)


@pytest.mark.parametrize("answers, expected", [
    ((None, "As of session 4, at the harbor."), 4),
    (("As of session 3, on the bridge.", "By the end of session 4, at the harbor."), 3),
    (("First light", "As of session 9, at the harbor."), 7),
])
def test_search_keeps_each_clarification_bound_without_position_tokens(answers, expected):
    from types import SimpleNamespace as Record
    from application_state.agent_conversation.native_corpus import lexical_query_text, lexical_session_cutoff
    from application_state.agent_conversation.native_source_keywords import keyword_catalog_for_turn

    choice = t.BuildClarificationChoiceV1(turn_id=uuid4(), pointer_revision=3, answers=answers)
    message = "\n".join(f"{i}. {a}" for i, a in enumerate(answers, 1) if a is not None)
    original = "As of session 7, who watched the tidekeepers?"
    intent = Record(clarification_choice=choice, message=message)
    from application_state.agent_conversation.build_clarification_choice import answer_inputs
    action = Record(clarification_inputs=answer_inputs(Record(user_text=original), choice, message), intent=intent)
    execution = Record(policy=Record(action=action), events=())
    turn = Record(user_text=message, graph_context_execution=execution)
    assert lexical_session_cutoff(execution, message) == expected
    assert lexical_query_text(execution, message) == original + "\n" + "\n".join(filter(None, answers))
    keywords = set(keyword_catalog_for_turn(turn, "scope").values())
    assert {"harbor", "tidekeepers"} <= keywords and keywords.isdisjoint({"1", "2"})


@pytest.mark.parametrize("reply", [{}, {"answers": []}, {"answers": [None]}, {"answers": ["  "]},
                                   {"answers": ["both"], "option_index": 0}])
def test_bound_written_answers_require_one_kind(reply):
    with pytest.raises(ValueError):
        t.BuildClarificationChoiceV1(turn_id=uuid4(), pointer_revision=1, **reply)


def test_world_opening_keeps_factual_source_scope_and_verifies_earlier_discussion():
    prior = "90b277b8ea0f0883a321eeee48a6f86fec21cf995a00d7412bf7b0d7401eac85"
    assert prior != c.WORLD_MENU
    before_preview = "687925164c6f726018e7134677d5bb77b441f48ab5e9a5ddaf132e066766dd8f"
    old_resolver = "3a2f298ca463636b17107c3b8222db1266410e292542b7768c870269f5253c26"
    for menu in (prior, before_preview):
        assert c.known_semantics(menu, old_resolver)
        assert not c.known_semantics(menu, c.WORLD_RESOLVER)
    assert c.digest(c.opening_discussion_source_question(menu_digest=prior)) == (
        "35a67da089fe1ad1396bb54a62fe0b9cc278e279b88b73be81fd4fec167e4655")
    for contextual in (True, False):
        assert c.opening_work_question(prior, contextual=contextual)["criteria"] == (
            c.opening_work_question(before_preview, contextual=contextual)["criteria"])
        pre_creation = "5a39e6487a25e582df6012af1302b02f196dfcc370f2b3a97c277e58f3605c4d"
        assert c.known_semantics(pre_creation, "0947d6bd9e564290c487bc116c89020af11113d657ca3c1505ee642d8da2dddc")
        previous = c.opening_work_question(pre_creation, contextual=contextual)["criteria"]
        assert previous == {
            **c.opening_work_question(before_preview, contextual=contextual)["criteria"],
            "preview_graph_connect": None, "prepare_combat": None, "preview_prepare_combat": None,
            "revise_passage": None, "preview_revise_passage": None,
        }
        old = "eb2fbfdf94e8b7ed7f3154f79bb56cd65507606ec6dad9069da7a4460194b8b9"
        assert c.known_semantics(old, "1023207cc491e1e234db11b74a707f9bee73660d011bba9fdb83f5b9bead594e")
        prior_actions = {**previous, "graph_add": None, "graph_create_and_connect": None}
        assert c.opening_work_question(old, contextual=contextual)["criteria"] == prior_actions
        create = "9b0725c82e156a58053f0f31d9f83cd72d6895d25f62f659a52a69e8bf7a8b4b"
        assert c.known_semantics(create, "993fbd843758eccacca8408730f7c2ab68bbc095b5a1c0e088a7e809fd14b6f1")
        assert c.opening_work_question(create, contextual=contextual)["criteria"] == {**prior_actions, "write_document": None}
        assert c.opening_work_question(c.WORLD_MENU, contextual=contextual)["criteria"] == {
            **prior_actions, "write_document": None, "edit_document": None, "undo_document": None,
        }
    current = c.opening_discussion_source_question(menu_digest=c.WORLD_MENU)
    assert c._PRIOR_SCOPED_MENU == "7d7ae328158fef4e7483da3c64f34c0440fab377dd44119ab6478ba5dc2cfa59"
    assert current == c.opening_discussion_source_question(menu_digest=c.SCOPED_BUILD_MENU_DIGEST)
    assert "factual questions about what happened" in current["instructions"]
    assert "hypothetical" in current["instructions"]
    assert "correction supplies information" in current["instructions"]
    assert "cite or verify a saved page" in current["instructions"]
    assert current["criteria"] == c.source_need_question()["criteria"]
    assert c.opening_discussion_source_question(saved_page_scope=True, menu_digest=prior) == (
        c.opening_discussion_source_question(saved_page_scope=True, menu_digest=c.WORLD_MENU))


def test_full_world_menu_before_conversational_undo():
    from application_state.agent_conversation import build_intentional_response as contract

    menu = "deccc551c113e815c521b3b7abc09eb87cfc5a1445b1307eb54c86c886d3f5dc"
    resolver = "d0bba1bb678cabfa75b5d9a03fd078b7e34a64d14dba82e334e6661a09cff97d"
    assert contract.known_semantics(menu, resolver)
    assert contract.menu_offered(menu, "edit_document")
    assert not contract.menu_offered(menu, "undo_document")
