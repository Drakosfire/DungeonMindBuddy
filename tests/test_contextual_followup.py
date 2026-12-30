import json
from hashlib import sha256
from types import SimpleNamespace
from uuid import UUID

import pytest

from application_state.agent_conversation.contextual_followup import (
    BoundContextualFollowupV1,
    ContextualHandoffV1,
    ContextualBuildSearchV1,
    ContextualQuestionV1,
    ContextualReplyV1,
    build_followup_input,
    decode_contextual_followup,
)


def test_accepts_each_route_without_rewriting_proposed_work():
    reply = decode_contextual_followup(
        '{"route":"reply_user","reply":"Understood."}', message_count=3
    )
    assert isinstance(reply, ContextualReplyV1)

    question = decode_contextual_followup(
        json.dumps({
            "route": "ask_user",
            "question": "Which should I verify?",
            "options": [
                {"label": "Name", "request": "Verify the name in played records."},
                {"label": "Owner", "request": "Verify the owner in played records."},
            ],
        }),
        message_count=3,
    )
    assert isinstance(question, ContextualQuestionV1)
    assert question.options[1].request == "Verify the owner in played records."

    handoff = decode_contextual_followup(
        '{"route":"return_to_jev","request":"Check the played records.","basis":[1,3]}',
        message_count=3,
    )
    assert isinstance(handoff, ContextualHandoffV1)
    assert handoff.basis == (1, 3)


@pytest.mark.parametrize("payload", [
    '{"route":"reply_user","reply":" \\n "}',
    '{"route":"reply_user","route":"return_to_jev","reply":"Done."}',
    '{"route":"reply_user","reply":"Done.","world_id":"injected"}',
    r'{"route":"reply_user","reply":"x\u0000y"}',
    r'{"route":"reply_user","reply":"x\ud800y"}',
    '{"route":"return_to_jev","request":"Check the name.","basis":[true]}',
    '{"route":"return_to_jev","request":"Check the name.","basis":["1"]}',
    '{"route":"return_to_jev","request":"Check the name.","basis":[0]}',
    '{"route":"return_to_jev","request":"Check the name.","basis":[1,1]}',
    '{"route":"return_to_jev","request":"Check the name.","basis":[4]}',
    '{"route":"return_to_jev","request":"Check the name.","basis":[]}',
    '{"route":"write_page","request":"Change the page."}',
])
def test_rejects_invalid_authority_or_dialogue_references(payload):
    with pytest.raises(ValueError):
        decode_contextual_followup(payload, message_count=3)


@pytest.mark.parametrize("options", [
    [{"label": "Name", "request": "Research it."}],
    [
        {"label": "The name", "request": "Check the played records."},
        {"label": "  the  name  ", "request": "Check the current draft."},
    ],
    [
        {"label": "Name", "request": "Check the played records."},
        {"label": "Records", "request": "Check the played  records."},
    ],
    [
        {"label": "Café", "request": "Check the played records."},
        {"label": "Cafe\u0301", "request": "Check the current draft."},
    ],
])
def test_rejects_missing_or_indistinguishable_choices(options):
    payload = json.dumps({"route": "ask_user", "question": "Which?", "options": options})
    with pytest.raises(ValueError):
        decode_contextual_followup(payload, message_count=3)


def _build_capture(**changes):
    captured = {
        "world_id": "world-one",
        "conversation_id": UUID(int=1),
        "pointer_revision": 2,
        "turn_id": UUID(int=3),
        "original_message": "Check again",
        "history": [
            {
                "turn_id": str(UUID(int=4)),
                "user": "Which name did the played records use?",
                "assistant": "The draft has a title, but I didn't find it in the played record.",
            },
            {"turn_id": str(UUID(int=5)), "same_text_as": 0},
        ],
    }
    return build_followup_input(**(captured | changes))


def test_projects_complete_dialogue_without_host_identifiers():
    captured = _build_capture()
    projected = captured.provider_messages()
    assert projected == (
        {"role": "user", "text": "Which name did the played records use?"},
        {"role": "assistant", "text": "The draft has a title, but I didn't find it in the played record."},
        {"role": "user", "text": "Which name did the played records use?"},
        {"role": "assistant", "text": "The draft has a title, but I didn't find it in the played record."},
        {"role": "user", "text": "Check again"},
    )
    assert captured.dialogue[0].turn_id != captured.dialogue[2].turn_id


@pytest.mark.parametrize("changes", [
    {"world_id": "other-world"},
    {"conversation_id": UUID(int=2)},
    {"pointer_revision": 3},
    {"turn_id": UUID(int=6)},
    {"original_message": "Check again."},
    {"history": [
        {"turn_id": str(UUID(int=5)), "user": "A new question", "assistant": "A different answer"},
    ]},
])
def test_handoff_stays_bound_to_exact_original_capture(changes):
    captured = _build_capture()
    bound = captured.bind_result(
        '{"route":"return_to_jev","request":"Verify the name in played records.","basis":[1,5]}'
    )
    bound.require_input(captured)
    assert bound.result.request == "Verify the name in played records."
    assert captured.dialogue[-1].text == "Check again"
    with pytest.raises(ValueError):
        bound.require_input(_build_capture(**changes))


def test_last_message_alone_cannot_ground_a_contextual_handoff():
    captured = _build_capture()
    with pytest.raises(ValueError):
        captured.bind_result(
            '{"route":"return_to_jev","request":"Verify the name in played records.","basis":[5]}'
        )


@pytest.mark.parametrize("result", [
    {"route": "return_to_jev", "request": "Check the name.", "basis": [99]},
    {"route": "return_to_jev", "request": "Check the name.", "basis": [5]},
    {"route": "ask_user", "question": "Which?", "options": [
        {"label": "Name", "request": "Check the played records."},
        {"label": "Name", "request": "Check the current draft."},
    ]},
])
def test_replay_rechecks_result_even_with_correct_input_hash(result):
    captured = _build_capture()
    valid = captured.bind_result('{"route":"reply_user","reply":"Understood."}')
    replayed = BoundContextualFollowupV1.model_validate_json(json.dumps(
        {"input_sha256": valid.input_sha256, "result": result}
    ))
    with pytest.raises(ValueError):
        replayed.require_input(captured)



@pytest.mark.parametrize("search_text", ["unrelated name", "and the", "x" * 241])
def test_contextual_search_text_must_be_bounded_and_grounded_in_the_handoff(search_text):
    with pytest.raises(ValueError):
        decode_contextual_followup(json.dumps({
            "route": "return_to_jev", "request": "Find the Exchange name in the played record.",
            "basis": [1], "search_text": search_text,
        }), message_count=3)


def test_contextual_search_capture_uses_granted_query_and_keeps_original(monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

    captured = _build_capture()
    query = "Verify the company name Tower Salvage Exchange in the played records."
    search_text = "Tower Salvage Exchange"
    proposal = captured.bind_result(json.dumps({
        "route": "return_to_jev", "request": query, "basis": [1, 5], "search_text": search_text,
    }))
    search = ContextualBuildSearchV1.from_proposal(captured, proposal, submission_id=UUID(int=6))
    with pytest.raises(ValueError, match="differs from the admitted Build request"):
        search.require_request(world_id=captured.world_id, original_message="Check again",
            conversation_id=UUID(int=10), submission_id=UUID(int=6))

    execution = SimpleNamespace(events=(), policy=SimpleNamespace(action=SimpleNamespace(
        contextual_source_search=search, intent=SimpleNamespace(world_id=captured.world_id),
    )))
    turn = SimpleNamespace(user_text="Check again", graph_context_execution=execution, graph_context_receipt=None)
    navigation = NativeBodyNavigation.__new__(NativeBodyNavigation)
    navigation.adapter = SimpleNamespace(fence=SimpleNamespace(turn=turn))
    searches = []
    observations = []

    def capture(**fields):
        searches.append((fields["user_text"], fields["source_scope_text"]))
        return SimpleNamespace(published_recaps=())

    monkeypatch.setattr(native_corpus_source, "capture_native_sources", capture)
    monkeypatch.setattr(navigation, "_commit", lambda method, **kw: observations.append((method, kw)))
    grant = SimpleNamespace(event_id=UUID(int=7), query_sha256=sha256(search_text.encode()).hexdigest())
    navigation._capture_search(grant, captured.world_id, SimpleNamespace(principal=None))
    assert searches == [(search_text, query)]
    assert turn.user_text == "Check again"
    assert observations[0][1]["authorization_event_id"] == grant.event_id

    for wrong_query in (turn.user_text, query):
        wrong_grant = SimpleNamespace(event_id=grant.event_id, query_sha256=sha256(wrong_query.encode()).hexdigest())
        with pytest.raises(ValueError, match="differs from its grant"):
            navigation._capture_search(wrong_grant, captured.world_id, SimpleNamespace(principal=None))
    assert searches == [(search_text, query)]


def test_contextual_keyword_selection_uses_the_same_compact_search_text():
    from application_state.agent_conversation.native_retrieval import native_selection_types
    from application_state.agent_conversation.native_source_keywords import (
        acknowledged_keyword_catalog, keyword_catalog, retained_keyword_candidates,
    )
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

    captured = _build_capture()
    proposal = captured.bind_result(json.dumps({
        "route": "return_to_jev", "request": "Verify Tower Salvage Exchange in played records.",
        "basis": [1], "search_text": "Tower Salvage Exchange",
    }))
    search = ContextualBuildSearchV1.from_proposal(captured, proposal, submission_id=UUID(int=6))
    execution = SimpleNamespace(events=(), policy=SimpleNamespace(action=SimpleNamespace(
        contextual_source_search=search, intent=SimpleNamespace(world_id=captured.world_id),
    )))
    turn = SimpleNamespace(user_text="Check again", graph_context_execution=execution)
    navigation = NativeBodyNavigation.__new__(NativeBodyNavigation)
    scope = "a" * 64
    view = SimpleNamespace(turn=turn, scope_sha256=scope)
    offered = navigation._keyword_catalog(view)
    assert set(offered.values()) == {"tower", "salvage", "exchange"}

    generic = next(iter(keyword_catalog(turn.user_text, scope)))
    relevant = next(key for key, word in offered.items() if word == "salvage")
    execution.events = (native_selection_types()[0].model_construct(
        operation="select_candidates", selected_handles=[generic, relevant],
    ),)
    assert acknowledged_keyword_catalog(turn, scope_sha256=scope) == {relevant: "salvage"}
    assert [row.label for row in retained_keyword_candidates(turn, scope_sha256=scope)] == ["salvage"]


def test_contextual_cutoff_excludes_later_direct_recaps_even_in_expanded_offers(monkeypatch):
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

    captured = _build_capture()
    proposal = captured.bind_result(
        '{"route":"return_to_jev","request":"By the end of Session 9, what name was used?","basis":[1],"search_text":"name"}'
    )
    search = ContextualBuildSearchV1.from_proposal(captured, proposal, submission_id=UUID(int=6))
    execution = SimpleNamespace(events=(), policy=SimpleNamespace(action=SimpleNamespace(
        contextual_source_search=search, intent=SimpleNamespace(world_id=captured.world_id),
    )))
    turn = SimpleNamespace(user_text="Check again", graph_context_execution=execution,
        graph_context_receipt=SurfaceNativeContextReceiptV1.model_construct())
    view = SimpleNamespace(turn=turn, query=SimpleNamespace())
    navigation = NativeBodyNavigation.__new__(NativeBodyNavigation)
    navigation.adapter = SimpleNamespace(fence=SimpleNamespace(turn=turn))
    navigation._source_display = {
        (str(n), "r"): {"label": f"Session {n}", "session_id": f"session-{n}", "kind": "recap",
            "status": "available", "origin_matches_current_metadata": True, "campaign_id": "c1"}
        for n in (8, 10)
    }
    navigation._direct_sources = {str(n): ((str(n), "r"), "digest", {}) for n in (8, 10)}
    monkeypatch.setattr(navigation, "_source_choices", lambda: [])
    monkeypatch.setattr(navigation, "_expanded", lambda _: True)
    found = navigation._scoped_offers([SimpleNamespace(handle=str(n)) for n in (8, 10)], None, view=view)
    assert [row.handle for row in found] == ["8"]


@pytest.mark.parametrize(("original", "included"), [
    ("Check again", 2),
    ("As of Session 8, check again.", 1),
])
def test_contextual_cutoff_keeps_later_assertions_out_of_the_writer(monkeypatch, original, included):
    from application_state.agent_conversation import native_writer

    captured = _build_capture(original_message=original)
    proposal = captured.bind_result(
        '{"route":"return_to_jev","request":"By the end of Session 9, which name was used?","basis":[1],"search_text":"name"}'
    )
    search = ContextualBuildSearchV1.from_proposal(captured, proposal, submission_id=UUID(int=6))
    execution = SimpleNamespace(policy=SimpleNamespace(action=SimpleNamespace(
        contextual_source_search=search, intent=SimpleNamespace(world_id=captured.world_id, message=original),
    )))
    scope = SimpleNamespace(axis="dungeonbuddy.scope:campaign", value="c1")
    records = tuple((None, SimpleNamespace(assertion=SimpleNamespace(metadata=SimpleNamespace(
        scope=(scope,), temporal_scope=SimpleNamespace(kind="domain_ref",
            schema_term="dungeonbuddy.time:fictional_anchor_v1", payload={"episode": f"session-{n}"}),
    )))) for n in (8, 9, 10))
    support = SimpleNamespace(catalog=SimpleNamespace(source=SimpleNamespace(registered_campaign_id="c1")))
    monkeypatch.setattr(native_writer.assertions, "selected_read_records", lambda _: records)
    monkeypatch.setattr(native_writer.bodies, "writer_passage_supports", lambda *_: (support,))
    assert native_writer._writer_assertion_reads(execution, passages_only=True) == records[:included]


@pytest.mark.parametrize("authorized", [True, False])
def test_contextual_sdk_requires_admission_and_preserves_exact_followup(authorized):
    import asyncio
    import httpx
    from generationengine import GenerationEngineError
    from apps.live_control_server.services.build_contextual_reasoning import reason_about_followup

    captured = _build_capture()
    transcript = []

    async def authorize(prepared):
        wire = json.loads(prepared.body)
        encoded = prepared.body.decode()
        for host_value in (captured.world_id, str(captured.conversation_id), str(captured.turn_id)):
            assert host_value not in encoded
        assert [part["role"] for part in json.loads(wire["input"].split("\n", 1)[1])] == [
            "user", "assistant", "user", "assistant", "user",
        ]
        assert "Check again" in encoded
        from application_state.agent_conversation.build_contextual_execution import reasoning_body
        assert wire == reasoning_body(captured)
        assert prepared.model == "gpt-6-luna"
        transcript.append("authorized")
        return authorized

    async def record(event):
        transcript.append(event.outcome)
        return True

    async def respond(request):
        transcript.append("network")
        return httpx.Response(200, request=request, json={
            "id": "resp_contextual", "object": "response", "created_at": 1,
            "model": "gpt-6-luna", "status": "completed", "output": [{
                "type": "message", "id": "msg_contextual", "role": "assistant", "status": "completed",
                "content": [{
                    "type": "output_text", "annotations": [],
                    "text": '{"route":"return_to_jev","request":"Verify the name in the played records.","basis":[1,5]}',
                }],
            }],
        })

    coroutine = reason_about_followup(captured, authorize=authorize, record=record,
                                       transport=httpx.MockTransport(respond), api_key="synthetic")
    if not authorized:
        with pytest.raises(GenerationEngineError):
            asyncio.run(coroutine)
        assert transcript == ["authorized", "known_not_sent"]
    else:
        proposal, _ = asyncio.run(coroutine)
        proposal.require_input(captured)
        assert proposal.result.request == "Verify the name in the played records."
        assert transcript == ["authorized", "sending", "network", "response_received"]


def test_contextual_search_consumes_only_the_acknowledged_turn_handoff():
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.build_contextual_execution import (
        BuildReasoningAuthorizedV1, BuildReasoningOutcomeV1, BuildReasoningSettledV1,
        require_search_receipt, validate_reasoning_history,
    )
    from application_state.agent_conversation.native_corpus import lexical_query_text

    captured = _build_capture()
    query = "Find the Exchange name in the played record."
    proposal = captured.bind_result(json.dumps({
        "route": "return_to_jev", "request": query, "basis": [1], "search_text": "Exchange name",
    }))
    search = ContextualBuildSearchV1.from_proposal(captured, proposal, submission_id=UUID(int=6))
    work = t.BuildRequestedWorkResolutionV1.model_construct(
        event_id=UUID(int=7), requested_work="discuss", resolution={"source_scope": "source_lookup"},
    )
    admission = BuildReasoningAuthorizedV1(
        event_id=UUID(int=8), sequence=1, work_event_id=work.event_id,
        sdk_attempt_id=UUID(int=9), input_sha256=proposal.input_sha256, body_sha256="a" * 64,
    )
    sending = BuildReasoningOutcomeV1(
        event_id=UUID(int=10), sequence=2, authorization_id=admission.event_id, outcome="sending",
    )
    received = sending.model_copy(update={"event_id": UUID(int=11), "sequence": 3, "outcome": "response_received"})
    settled = BuildReasoningSettledV1(
        event_id=UUID(int=12), sequence=4, authorization_id=admission.event_id, proposal=proposal, search=search,
    )
    execution = SimpleNamespace(policy=SimpleNamespace(action=SimpleNamespace(
        contextual_source_search=None, intent=SimpleNamespace(world_id=captured.world_id),
    )), events=[work, admission, sending, received, settled])
    validate_reasoning_history(execution)
    require_search_receipt(execution, captured)
    assert lexical_query_text(execution, "Check again") == "Exchange name"

    with pytest.raises(ValueError, match="changed its acknowledged handoff"):
        validate_reasoning_history(SimpleNamespace(policy=execution.policy, events=[
            work, admission, sending, received,
            settled.model_copy(update={"search": search.model_copy(update={"search_text": "played record"})}),
        ]))
    with pytest.raises(ValueError, match="captured Build conversation"):
        require_search_receipt(execution, _build_capture(pointer_revision=3))
    with pytest.raises(ValueError, match="admitted Build request"):
        lexical_query_text(execution, "Unrelated request")
    with pytest.raises(ValueError, match="cannot proceed"):
        validate_reasoning_history(SimpleNamespace(policy=execution.policy, events=[
            work, admission, sending, work,
        ]))
    with pytest.raises(ValueError, match="acknowledged response"):
        validate_reasoning_history(SimpleNamespace(policy=execution.policy, events=[
            work, admission, sending, settled.model_copy(update={"sequence": 3}),
        ]))



@pytest.mark.parametrize("route", ["reply_user", "ask_user"])
def test_conversation_reasoning_is_terminal_and_retains_choice_requests(route):
    from application_state.agent_conversation import types as t
    from application_state.agent_conversation.build_contextual_execution import (
        BuildReasoningAuthorizedV1, BuildReasoningOutcomeV1, BuildReasoningSettledV1,
        conversation_completion, validate_reasoning_history,
    )
    from application_state.agent_conversation.build_source_free import _join_build_turn_completion

    captured = _build_capture()
    payload = ({"route": "reply_user", "reply": "Yes, the draft uses the name."} if route == "reply_user" else
               {"route": "ask_user", "question": "Which source should I check?", "options": [
                   {"label": "The recap", "request": "Check the played recap and cite the exact name."},
                   {"label": "The draft", "request": "Read the saved draft without editing it."},
               ]})
    proposal = captured.bind_result(json.dumps(payload))
    work = t.BuildRequestedWorkResolutionV1.model_construct(
        event_id=UUID(int=7), requested_work="discuss", resolution={"source_scope": "source_lookup"},
    )
    authorization = BuildReasoningAuthorizedV1(
        event_id=UUID(int=8), sequence=1, work_event_id=work.event_id,
        sdk_attempt_id=UUID(int=9), input_sha256=proposal.input_sha256, body_sha256="a" * 64,
    )
    sending = BuildReasoningOutcomeV1(
        event_id=UUID(int=10), sequence=2, authorization_id=authorization.event_id, outcome="sending",
    )
    received = sending.model_copy(update={"event_id": UUID(int=11), "sequence": 3, "outcome": "response_received"})
    settled = BuildReasoningSettledV1(
        event_id=UUID(int=12), sequence=4, authorization_id=authorization.event_id, proposal=proposal,
    )
    execution = SimpleNamespace(policy=SimpleNamespace(action=SimpleNamespace(
        contextual_source_search=None, intent=SimpleNamespace(world_id=captured.world_id),
    )), events=[work, authorization, sending, received, settled])
    receipt = SimpleNamespace(context_receipt_sha256="a" * 64)
    validate_reasoning_history(execution)
    completion = conversation_completion(receipt, execution)
    text = payload.get("reply", payload.get("question"))
    _join_build_turn_completion(receipt, execution, completion, text)
    if route == "ask_user":
        assert completion.contextual_choice_requests == tuple(option["request"] for option in payload["options"])
    with pytest.raises(ValueError, match="acknowledged proposal"):
        _join_build_turn_completion(receipt, execution, completion, "A different reply")
    execution.events.append(work)
    with pytest.raises(ValueError, match="cannot proceed"):
        validate_reasoning_history(execution)


@pytest.mark.parametrize(("choice", "expected"), [
    ("resolve_from_dialogue", "discuss"),
    ("write_current_page", "write_current_page"),
    ("clarify_request", "clarify_request"),
])
def test_contextual_opening_authenticates_the_vote_before_selecting_read_only_work(choice, expected):
    from copy import deepcopy
    from generationengine.types import ChoiceDecisionAnswer, DecisionResult, InferenceObservation
    from application_state.agent_conversation.build_intentional_response import (
        SCOPED_BUILD_MENU_DIGEST, opening_work_question, verify_build_intent_opening,
    )

    menu = SCOPED_BUILD_MENU_DIGEST
    question = opening_work_question(menu, contextual=True)
    state = {"user_question": "Which one?", "interaction": {"surface": "build", "history": [
        {"user": "Compare the two expedition routes.", "assistant": "The north and west routes are both open."},
    ]}}
    wire = {"model": "jev-1.14.0", "state": state, "questions": {"requested_work": question}}
    response = DecisionResult(
        answers={"requested_work": ChoiceDecisionAnswer(selected=choice,
            probabilities={label: float(label == choice) for label in question["criteria"]})},
        observation=InferenceObservation(provider="typesafe", resolved_model="jev-1.14.0",
            response_model="jev-1.14.0", latency_ms=1, retry_count=0, state="completed",
            provider_attempt_count=1),
    ).model_dump(mode="json")
    assert verify_build_intent_opening(wire, response, menu_digest=menu) == expected

    for context_change in ({"history": []}, {"image_editor": {}}, {"author_selected_references": []}):
        tampered = deepcopy(wire)
        tampered["state"]["interaction"].update(context_change)
        with pytest.raises(ValueError, match="eligible transcript-only"):
            verify_build_intent_opening(tampered, response, menu_digest=menu)


@pytest.mark.parametrize(("selected", "weights", "expected"), [
    ("prepare_image", {"prepare_image": 0.5, "discuss": 0.5}, "clarify_request"),
    ("write_current_page", {"prepare_image": 0.5, "discuss": 0.5}, None),
    ("prepare_image", {"prepare_image": 0.6, "discuss": 0.6}, None),
])
def test_build_opening_clarifies_a_valid_tied_work_vote(selected, weights, expected):
    from generationengine.types import ChoiceDecisionAnswer, DecisionResult, InferenceObservation
    from application_state.agent_conversation.build_intentional_response import (
        SCOPED_BUILD_MENU_DIGEST, opening_work_question, verify_build_intent_opening,
    )

    menu = SCOPED_BUILD_MENU_DIGEST
    question = opening_work_question(menu)
    wire = {
        "model": "jev-1.14.0",
        "state": {"user_question": "Let's design an interior map.", "interaction": {"surface": "build"}},
        "questions": {"requested_work": question},
    }
    response = DecisionResult(
        answers={"requested_work": ChoiceDecisionAnswer(selected=selected,
            probabilities={label: weights.get(label, 0) for label in question["criteria"]})},
        observation=InferenceObservation(provider="typesafe", resolved_model="jev-1.14.0",
            response_model="jev-1.14.0", latency_ms=1, retry_count=0, state="completed",
            provider_attempt_count=1),
    ).model_dump(mode="json")
    if expected is None:
        with pytest.raises(ValueError, match="Invalid actual semantic selection"):
            verify_build_intent_opening(wire, response, menu_digest=menu)
    else:
        assert verify_build_intent_opening(wire, response, menu_digest=menu) == expected


def test_short_reference_can_bind_an_empty_answer_only_with_its_actual_question():
    def capture(options):
        return _build_capture(original_message="The second", history=[{
            "turn_id": str(UUID(int=4)), "user": "Check the source", "assistant": "",
            "collaboration": {"kind": "questions", "questions": [{"text": "Which one?", "options": options}]},
        }])
    original = capture(["Notes", "Played"])
    result = original.bind_result(json.dumps({
        "route": "return_to_jev", "request": "Check the played record.", "basis": [2],
    }))
    assert original.dialogue[1].text == ""
    assert original.provider_messages()[1]["proposed_work"]["questions"][0]["options"] == ["Notes", "Played"]
    result.require_input(original)
    with pytest.raises(ValueError, match="changed"):
        result.require_input(capture(["Played", "Notes"]))


@pytest.mark.parametrize("failure", [None, "source", "record", "capture"])
def test_search_transport_is_bounded_by_grant_and_observation(monkeypatch, failure):
    from contextlib import contextmanager

    from dungeonmind.domain.errors import PersistenceUnavailableError
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

    events = []

    @contextmanager
    def transport(name):
        events.append(name)
        if failure == name:
            raise PersistenceUnavailableError("setup")
        try:
            yield
        finally:
            events.append("close " + name)

    repository = SimpleNamespace(
        reuse_native_source_read_connection=lambda: transport("source"),
        record_database=SimpleNamespace(reuse_record_read_connection=lambda: transport("record")),
    )
    context = SimpleNamespace(principal=None, repository=repository, record_catalog=True)
    turn = SimpleNamespace(user_text="Lantern", graph_context_execution=None, graph_context_receipt=None)
    navigation = NativeBodyNavigation.__new__(NativeBodyNavigation)
    navigation.adapter = SimpleNamespace(fence=SimpleNamespace(turn=turn))
    grant = SimpleNamespace(event_id=UUID(int=7), query_sha256=sha256(b"Lantern").hexdigest())

    def capture(**fields):
        assert fields["prepared"] is context
        events.append("capture")
        if failure == "capture":
            raise PersistenceUnavailableError("capture")
        return SimpleNamespace(published_recaps=())

    monkeypatch.setattr(native_corpus_source, "capture_native_sources", capture)
    monkeypatch.setattr(navigation, "_commit", lambda method, **kw: events.append(method))
    with pytest.raises(ValueError, match="differs from its grant"):
        navigation._capture_search(SimpleNamespace(query_sha256="wrong"), "world", context)
    assert events == []
    if failure == "capture":
        with pytest.raises(PersistenceUnavailableError, match="capture"):
            navigation._capture_search(grant, "world", context)
    else:
        navigation._capture_search(grant, "world", context)
    expected = ["source", "record", "capture"]
    if failure != "record":
        expected.append("close record")
    if failure != "source":
        expected.append("close source")
    if failure != "capture":
        expected.append("observe_native_body_search")
    assert events == expected


@pytest.mark.parametrize("outcome", ["search", "direct-only", "read-error", "grant-error"])
def test_direct_transport_lifetime(outcome):
    from contextlib import ExitStack
    from apps.live_control_server.services.corpus_source_navigation import _direct_transport

    events = []
    def run():
        with ExitStack() as selection:
            with _direct_transport(selection, retain_for_search=outcome != "direct-only") as direct:
                direct.callback(events.append, "close")
                if outcome == "read-error":
                    raise RuntimeError("read")
            events.append("grant")
            if outcome == "grant-error":
                raise RuntimeError("grant")
            if outcome == "search":
                events.append("search")

    if outcome.endswith("-error"):
        with pytest.raises(RuntimeError, match=outcome.split("-")[0]):
            run()
    else:
        run()
    assert events == {
        "search": ["grant", "search", "close"],
        "direct-only": ["close", "grant"],
        "read-error": ["close"],
        "grant-error": ["grant", "close"],
    }[outcome]
