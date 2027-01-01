"""One pending objective across all opening producers."""
import asyncio
from types import SimpleNamespace
from uuid import uuid4

import pytest

from application_state.agent_conversation.connect_objective import Continuation
from apps.live_control_server.services import conversation_opening as opening


def _connect_binding():
    from application_state.agent_conversation.surface_action_catalog import CONNECT
    binding, = (b for b in opening.bindings() if b.capability is CONNECT)
    return binding


@pytest.mark.parametrize("condition", ["owner", "guest", "hosted_guest", "foreign", "wrong_owner",
                                        "retry", "unadmitted", "dirty", "no_card", "lost_access", "away"])
def test_roster_offer_is_optional_and_an_answer_can_return_without_a_new_offer(condition):
    from application_state.agent_conversation.surface_action_catalog import PREPARE, conversation_work

    adapter = _adapter("workspace" if condition == "away" else "plan", condition)
    req = adapter.request
    req.world_question, req.working_text, req.client_work_state = True, None, "none"
    req.origin_work = None if condition in ("no_card", "away") else SimpleNamespace(scene_saved=condition != "dirty")
    if condition == "hosted_guest":
        adapter.native_principal.auth_method = "hosted_guest"
    if condition == "wrong_owner":
        adapter.native_principal.managed_world_id = "foreign"
    if condition != "lost_access":
        adapter.authorize_saved_context = lambda _: None
    assert (PREPARE.key in opening.available(adapter)) == (condition == "owner")
    assert conversation_work(PREPARE.key, {PREPARE.key: .5}) == "discuss"
    assert conversation_work(PREPARE.preview_key, {PREPARE.preview_key: 1.}) == "discuss"
    if condition == "away":
        req._admission = SimpleNamespace(question_turn=uuid4(), question_capability=PREPARE.key)
        assert opening.Opening(adapter, []).pending()
        assert PREPARE.key not in opening.available(adapter)


def test_production_registration_has_one_owner_per_choice_and_answer():
    from application_state.agent_conversation.surface_action_catalog import CAPABILITIES

    bindings = opening.bindings()
    assert tuple(b.capability.key for b in bindings) == tuple(CAPABILITIES)
    for binding in bindings:
        assert binding.capability is CAPABILITIES[binding.capability.key]
    choices = [key for capability in CAPABILITIES.values() for key in capability.choices()]
    assert len(choices) == len(set(choices))
    # Distinct actions may share one owner. No two owners may claim a history field.
    fields = {}
    for spec in CAPABILITIES.values():
        if spec.atomic:
            assert fields.setdefault(spec.atomic.history_field, spec.atomic) is spec.atomic
    for attr in ("reply_type", "pending_type", "proposal_type"):
        types = [getattr(c, attr) for c in CAPABILITIES.values() if getattr(c, attr)]
        assert len(types) == len(set(types))


@pytest.mark.parametrize("claimed", (True, False))
@pytest.mark.parametrize("outcome", ("resolve", "new", "error", "cancel"))
def test_preparation_never_sends_a_redundant_opening(monkeypatch, claimed, outcome):
    steps = []
    adapter = SimpleNamespace(fence=claimed or None)
    answer = Continuation(question_turn=uuid4(), turn_id=uuid4(), change="select", participant="mira")
    wire = object()

    def claim(prepared):
        assert prepared is wire and adapter.fence is None
        steps.append("claim")
        adapter.fence = True

    async def authorize(prepared):
        assert prepared is wire and adapter.fence
        steps.append("authorize")
        return True

    async def record(event):
        steps.append(event.outcome)
        return True

    async def decide(request):
        try:
            assert await client.authorize_wire(wire)
        except asyncio.CancelledError:
            assert await client.record_wire(SimpleNamespace(request=wire, outcome="known_not_sent"))
            raise
        await client.record_wire(SimpleNamespace(request=wire, outcome="sending"))
        return request

    async def resolve(owner, calls, transport):
        assert owner is adapter and adapter.fence
        steps.append("classify")
        if outcome == "cancel":
            raise asyncio.CancelledError
        if outcome == "error":
            raise ValueError("invalid scoped decision")
        return answer if outcome == "resolve" else None

    monkeypatch.setattr(opening, "resolve_question", resolve)
    client = opening.PendingOpening(opening.Opening(adapter, [], claim), None, authorize, record)
    client.client = SimpleNamespace(decide=decide)

    async def run():
        if outcome in {"error", "cancel"}:
            with pytest.raises(ValueError if outcome == "error" else asyncio.CancelledError):
                await client.decide("new opening")
        elif outcome == "new":
            assert await client.decide("new opening") == "new opening"
            assert await client.decide("source") == "source"
        else:
            assert await client.decide("unused opening") is answer
        assert not asyncio.all_tasks() - {asyncio.current_task()}

    asyncio.run(run())
    assert steps == ([] if claimed else ["claim"]) + ["classify"] + (
        ["authorize", "sending"] * 2 if outcome == "new" else []
    )


@pytest.mark.parametrize("bound", [True, False])
@pytest.mark.parametrize("loss", ["removed", "check_failed"])
def test_lost_owner_keeps_only_unbound_conversation(monkeypatch, bound, loss):
    from dataclasses import replace
    from application_state.agent_conversation.conversation_objective import actor_key
    from application_state.errors import ApplicationStateConflictError

    adapter = _adapter("plan", "owner")
    adapter.native_principal.subject = "owner"
    question = uuid4()
    turn = SimpleNamespace(world_id="mill", conversation_id=uuid4())
    adapter.request._admission = SimpleNamespace(question_turn=question, actor=actor_key("owner"),
        world_id="mill", conversation=turn, question_capability=_connect_binding().capability.key)
    adapter.request.conversation_baseline = SimpleNamespace(
        question_answer=SimpleNamespace(action="apply", question_turn=question) if bound else None)
    adapter.fence = SimpleNamespace(turn=turn)
    checks = []

    def eligible(*args):
        if checks:
            raise RuntimeError("private owner failure")
        checks.append(True)
        return True

    binding = replace(_connect_binding(), eligible=eligible)
    monkeypatch.setattr(opening, "bindings", lambda: (binding,))
    if bound:
        assert binding.allows(adapter.request, adapter.native_principal)  # Explicit admission.
    opening_turn = opening.Opening(adapter, [])
    assert opening_turn.pending()
    if loss == "removed":
        monkeypatch.setattr(opening, "bindings", lambda: ())

    async def discuss(request):
        assert not bound
        return "ordinary answer"

    client = opening.PendingOpening(opening_turn, None, None, None)
    client.client = SimpleNamespace(decide=discuss)
    if bound:
        assert opening_turn.pending()
        with pytest.raises(ApplicationStateConflictError, match="owner of this question"):
            asyncio.run(client.decide("apply"))
    else:
        assert asyncio.run(client.decide("new topic")) == "ordinary answer"
        turn.world_id = "other"
        with pytest.raises(ApplicationStateConflictError, match="claimed turn"):
            asyncio.run(opening.resolve_question(adapter, [], None))


def test_preparation_error_propagates_without_a_continuation():
    async def failed(request):
        raise RuntimeError("SDK preparation failed")

    client = opening.PendingOpening(opening.Opening(SimpleNamespace(fence=None), []), None, None, None)
    client.client = SimpleNamespace(decide=failed)
    with pytest.raises(RuntimeError, match="SDK preparation failed"):
        asyncio.run(client.decide("unused"))


def _adapter(surface, access):
    principal = SimpleNamespace(role="gm" if access != "guest" else "guest", auth_method="hosted_owner")
    request = SimpleNamespace(
        _admission=SimpleNamespace() if access != "unadmitted" else None,
        surface=SimpleNamespace(surface_id=surface),
        owner_scope=SimpleNamespace(kind="world", world_id="mill"),
        graph_request=SimpleNamespace(world_id="elsewhere" if access == "foreign" else "mill"),
        retry_of=SimpleNamespace(question_only=True) if access == "retry" else None,
        plan_requested_operation=None, clarification_choice=None, reviewed_step=None,
        native_statement_selection=None,
    )
    return SimpleNamespace(native_principal=principal, request=request)


@pytest.mark.parametrize("surface,origin", [("build", "build"), ("plan", "plan"), ("index", "world"), ("workspace", "world")])
@pytest.mark.parametrize("access", ["owner", "guest", "foreign", "retry", "discussion_retry", "withheld", "unadmitted"])
def test_authorized_catalog_is_the_only_route_to_effects(monkeypatch, surface, origin, access):
    from dataclasses import replace
    from application_state.agent_conversation.surface_action_catalog import CONNECT, opening_action_menu
    from application_state.agent_conversation.types import BuildOpeningIntentSelectedV1
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
    from apps.live_control_server.services.pi_graph_connect import GraphConnect

    adapter = _adapter(surface, access)
    if access == "discussion_retry":
        adapter.request.conversation_baseline = SimpleNamespace(retry_discussion=object())
    binding = _connect_binding()
    executed = []
    monkeypatch.setattr(opening, "_claim_and_dispatch", lambda *args: executed.append(args))
    monkeypatch.setattr(opening, "bindings", lambda: () if access == "withheld" else (binding,))
    menu = opening_action_menu(origin, capabilities=opening.available(adapter))
    assert "discuss" in menu
    assert (CONNECT.key in menu) == (CONNECT.preview_key in menu) == (access == "owner")
    assert binding.capability is CONNECT
    assert GraphConnect.name == CONNECT.key
    if origin == "world":
        from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
        observation = NativeRetrievalSelectedV1.model_construct(world_action=CONNECT.key)
    elif origin == "plan":
        from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservedV1
        observation = NativePlanAuthorScopeObservedV1.model_construct(
            scope_observation=SimpleNamespace(requested_work=CONNECT.key))
    else:
        observation = BuildOpeningIntentSelectedV1.model_construct(requested_work=CONNECT.key)
    if access == "owner":
        opening.dispatch(adapter, observation, [], [], None)
        assert len(executed) == 1
    else:
        with pytest.raises(AgentTurnServiceError):
            opening.dispatch(adapter, observation, [], [], None)
        assert not executed


@pytest.mark.parametrize("failure", ["eligible", "can_start"])
def test_failed_offer_is_local_and_cannot_be_claimed(monkeypatch, failure, caplog):
    from dataclasses import replace
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
    from application_state.agent_conversation.surface_action_catalog import CONNECT, PREPARE
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError

    adapter = _adapter("plan", "owner")
    checks = []

    def broken(*args):
        checks.append(failure)
        raise RuntimeError("private registration detail")

    changes = dict(eligible=lambda *_: True, can_start=lambda _: True)
    changes[failure] = broken
    bindings = tuple(replace(b, **changes) if b.capability is PREPARE else b for b in opening.bindings())
    monkeypatch.setattr(opening, "bindings", lambda: bindings)
    claimed = []
    monkeypatch.setattr(opening, "_claim_and_dispatch", lambda b, *_: claimed.append(b.capability.key))
    from application_state.agent_conversation.surface_action_catalog import ADD, CREATE_CONNECTED
    assert opening.available(adapter) == (CONNECT.key, ADD.key, CREATE_CONNECTED.key)
    assert PREPARE.key in caplog.text and "private registration detail" not in caplog.text
    opening.dispatch(adapter, NativeRetrievalSelectedV1.model_construct(world_action=CONNECT.key), [], [], None)
    with pytest.raises(AgentTurnServiceError):
        opening.dispatch(adapter, NativeRetrievalSelectedV1.model_construct(world_action=PREPARE.key), [], [], None)
    assert claimed == [CONNECT.key]
    assert checks == [failure, failure]  # Offer and its own claim only.


@pytest.mark.parametrize("withheld", ["graph_add", "graph_create_and_connect", "graph_connect"])
def test_saved_build_preserves_other_offers_if_one_is_withheld(monkeypatch, withheld):
    from application_state.agent_conversation.surface_action_catalog import SAVED_BUILD_OFFER, opening_action_menu

    enabled = tuple(b for b in opening.bindings() if b.capability.key != withheld)
    monkeypatch.setattr(opening, "bindings", lambda: enabled)
    menu = opening_action_menu("build", capabilities=opening.available(_adapter("build", "owner")))
    assert set(menu).intersection(SAVED_BUILD_OFFER) == set(SAVED_BUILD_OFFER) - {withheld}


def test_preview_never_grants_an_effect_and_run_has_no_connect():
    from application_state.agent_conversation.surface_action_catalog import CONNECT, conversation_work
    assert CONNECT.key not in opening.available(_adapter("play", "owner"))
    assert conversation_work(CONNECT.preview_key, {CONNECT.preview_key: 1.0}) == "discuss"


def test_recorded_menu_is_history_only():
    from application_state.agent_conversation.native_plan_opening import NativePlanIntentInputV1
    from application_state.agent_conversation.surface_action_catalog import CONNECT
    old = NativePlanIntentInputV1(question="What happened?", offer_connect="scoped", source_use_version="v5")
    assert old.model_dump(by_alias=True)["offer_connect"] == "scoped"
    assert not old.capabilities
    assert CONNECT.preview_key not in old.prepare().questions[0].options
    fresh = NativePlanIntentInputV1(question=old.question, capabilities=(CONNECT.key,), source_use_version="v5")
    assert "offer_connect" not in fresh.model_dump(by_alias=True)
    assert CONNECT.preview_key in fresh.prepare().questions[0].options


def test_two_owners_keep_independent_menus_and_question_authority(monkeypatch):
    from dataclasses import replace
    from application_state.agent_conversation import build_intentional_response as build
    from application_state.agent_conversation import surface_action_catalog as catalog
    from application_state.errors import ApplicationStateConflictError

    first = _connect_binding()
    spec = replace(first.capability, key="sample", alternatives=(), reply_type=object, pending_type=SimpleNamespace)
    registry = {first.capability.key: first.capability, spec.key: spec}
    monkeypatch.setattr(catalog, "CAPABILITIES", registry)
    monkeypatch.setattr(build, "CAPABILITIES", registry)
    contracts = build._world_contracts(registry)
    monkeypatch.setattr(build, "_WORLD_CONTRACTS", contracts)
    monkeypatch.setattr(build, "_MENU_CONTRACTS", {
        **build._MENU_CONTRACTS,
        **{key: (build._WORLD_GUIDANCE, work, resolver) for key, work, resolver in contracts.values()},
    })
    adapter = _adapter("build", "owner")
    from application_state.agent_conversation.conversation_objective import actor_key
    adapter.native_principal.subject = "owner"
    adapter.request.conversation_baseline = SimpleNamespace(question_answer=None)
    turn = SimpleNamespace(world_id="mill", conversation_id=uuid4(), user_text="another answer")
    adapter.fence = SimpleNamespace(turn=turn)
    admission = SimpleNamespace(question_turn=uuid4(), question_capability=spec.key, world_id="mill",
                                actor=actor_key("owner"), conversation=turn)
    adapter.request._admission = admission
    adapter.service = SimpleNamespace(pending_objective=lambda *_: (admission, "instruction"))

    async def resolve(*args):
        return "sample answer"

    second = replace(first, capability=spec, resolve=resolve)
    for enabled in ((first, second), (first,), (second,)):
        monkeypatch.setattr(opening, "bindings", lambda: enabled)
        keys = opening.available(adapter)
        for origin in ("build", "plan", "world"):
            menu = catalog.opening_action_menu(origin, capabilities=keys)
            assert set(menu).intersection(registry) == set(keys)
            for item in registry.values():
                assert (item.preview_key in menu) == (item.key in keys)
                assert catalog.preview_capability(item.preview_key, None) == item.key
                assert catalog.preview_capability(item.preview_key, SimpleNamespace(relation="accept")) is None
        from application_state.agent_conversation.types import BuildOpeningIntentSelectedV1
        from application_state.errors import ApplicationStateValidationError
        event = BuildOpeningIntentSelectedV1.model_construct(event_id=uuid4(), requested_work=first.capability.key)
        action = SimpleNamespace(requested_work_menu_sha256=build.build_menu(keys)[0])
        execution = SimpleNamespace(events=[event], policy=SimpleNamespace(action=action))
        turn.graph_context_execution = execution
        turn.graph_context_receipt = None
        turn.provenance = SimpleNamespace(direct_graph_write=False)
        if first in enabled:
            assert catalog.require_selection(turn, event.event_id, first.capability) == first.capability.key
        else:
            with pytest.raises(ApplicationStateValidationError):
                catalog.require_selection(turn, event.event_id, first.capability)
        assert opening.Opening(adapter, []).pending() == (second in enabled)
        if second in enabled:
            assert asyncio.run(opening.resolve_question(adapter, [], None)) == "sample answer"
        else:
            assert asyncio.run(opening.resolve_question(adapter, [], None)) is None
            adapter.request.conversation_baseline.question_answer = SimpleNamespace(question_turn=admission.question_turn)
            with pytest.raises(ApplicationStateConflictError):
                asyncio.run(opening.resolve_question(adapter, [], None))
            adapter.request.conversation_baseline.question_answer = None


def test_ask_user_projects_one_gap_without_exposing_host_keys():
    from application_state.agent_conversation.objective_evidence import ObjectiveGap
    from application_state.agent_conversation.types import QuestionAnswer
    from apps.live_control_server.services.pi_world_loop import AskUser

    key = uuid4()

    class ExampleGap(ObjectiveGap):
        gap: str = "destination"

        def card(self):
            return dict(question_turn=str(self.question_turn), mode="choose", prompt="Which one?",
                        preview="Update the opening.", consequence="This will save the change.",
                        choices=[dict(key=str(key), name="Annals", kind="page", detail="Winter",
                                      view=dict(path="/build", parameter="documentId", id="private"))])

    gap = ExampleGap(origin_turn=uuid4(), question_turn=uuid4(), revision_id="owner revision")
    question = AskUser("Which one?", gap)
    observation = question.observation()
    assert observation.offers == (question.offer,)
    assert question.offer["choices"] == dict(gap=["destination"], choices=["candidate_0"])
    assert observation.evidence == dict(preview="Update the opening.", candidates=["Annals · page · Winter"])
    assert "private" not in repr(observation) and str(key) not in repr(observation)
    answer = QuestionAnswer(question_turn=gap.question_turn, action="select", key=key)
    assert gap.accepts(answer, "Annals · page · Winter")
    assert not gap.accepts(answer, "Annals · page · Summer")
    for field in ("key", "question_turn"):
        assert not gap.accepts(answer.model_copy(update={field: uuid4()}), "Annals · page · Winter")
    for mode in ("reject", "cancel", "search"):
        assert not gap.accepts(QuestionAnswer(question_turn=gap.question_turn, action=mode), "Annals")


def test_unbound_acceptance_of_newer_offer_does_not_apply_older_preview(monkeypatch):
    from dataclasses import replace
    from application_state.agent_conversation.conversation_objective import actor_key
    from application_state.agent_conversation.surface_action_catalog import CONNECT

    adapter = _adapter("build", "owner")
    adapter.native_principal.subject = "owner"
    turn = SimpleNamespace(world_id="mill", conversation_id=uuid4(), turn_id=uuid4(), user_text="Do it")
    adapter.fence = SimpleNamespace(turn=turn)
    proposal = CONNECT.proposal_type.model_construct(question_turn=uuid4())
    admission = SimpleNamespace(question_turn=proposal.question_turn, observed_reply_id=uuid4(),
                                question_capability=CONNECT.key, world_id="mill", actor=actor_key("owner"),
                                conversation=turn)
    adapter.request._admission = admission
    adapter.request.conversation_baseline = SimpleNamespace(question_answer=None)
    adapter.service = SimpleNamespace(pending_objective=lambda *_: (proposal, "Preview this connection"))

    async def interpret(*args):
        return "classified"

    owner = replace(_connect_binding(), resolve=interpret)
    monkeypatch.setattr(opening, "bindings", lambda: (owner,))
    assert asyncio.run(opening.resolve_question(adapter, [], None)) is None
    latest = admission.observed_reply_id
    admission.observed_reply_id = proposal.question_turn
    assert asyncio.run(opening.resolve_question(adapter, [], None)) == "classified"
    admission.observed_reply_id = latest
    adapter.request.conversation_baseline.question_answer = SimpleNamespace(
        question_turn=proposal.question_turn, action="apply")
    assert asyncio.run(opening.resolve_question(adapter, [], None)).change == "apply"


@pytest.mark.parametrize("access", ["owner", "guest", "foreign", "retry", "withheld", "actor", "preview", "historical", "wrong_root", "wrong_tool"])
def test_recovery_uses_only_the_claimed_registration(monkeypatch, access):
    from dataclasses import replace
    from application_state.agent_conversation.conversation_objective import actor_key, EffectOwner
    from application_state.errors import ApplicationStateConflictError

    adapter = _adapter("build", access)
    adapter.native_principal.subject = "other" if access == "actor" else "owner"
    original = _connect_binding()
    invoked = []

    def recover(root):
        invoked.append(root)
        return opening.Recovery("different" if access == "wrong_tool" else "sample",
                                uuid4() if access == "wrong_root" else root, lambda: 1, lambda: 2)

    sample = replace(original, capability=replace(original.capability, key="sample"), recover=recover)
    monkeypatch.setattr(opening, "bindings", lambda: (original,) if access == "withheld" else (original, sample))
    owner = EffectOwner(root=uuid4(), capability="sample", actor=actor_key("owner"),
                        grant=access if access in {"preview", "historical"} else "instruction")
    if access == "owner":
        step = opening.recovery(owner, adapter.request, adapter.native_principal)
        assert (step.inspect(), step.resume()) == (1, 2)
    else:
        with pytest.raises(ApplicationStateConflictError):
            opening.recovery(owner, adapter.request, adapter.native_principal)
    assert invoked == ([owner.root] if access in {"owner", "wrong_root", "wrong_tool"} else [])


def test_verified_change_comes_only_from_registered_history(monkeypatch):
    from dataclasses import replace
    from application_state.agent_conversation import surface_action_catalog as catalog
    from application_state.agent_conversation.types import Turn, VerifiedChange

    change = VerifiedChange(before="previous", after="current")
    turn = Turn.model_construct(graph_write_receipt=None)
    second = replace(catalog.CONNECT, key="sample", verified_change=lambda saved: change if saved is turn else None)
    assert turn.verified_change is None
    monkeypatch.setattr(catalog, "CAPABILITIES", {catalog.CONNECT.key: catalog.CONNECT, second.key: second})
    assert turn.verified_change is change
    turn.graph_write_receipt = SimpleNamespace(change=change)
    with pytest.raises(ValueError, match="Multiple verified effects"):
        _ = turn.verified_change


def test_effect_root_uses_only_the_persisted_journal_reference():
    from application_state.agent_conversation.types import Turn, TurnProvenance

    turn_id, root = uuid4(), uuid4()
    for journal, expected in ((None, turn_id), (root, root)):
        provenance = TurnProvenance.model_construct(graph_write_root_turn_id=journal)
        assert Turn.model_construct(turn_id=turn_id, provenance=provenance).effect_root == expected


def test_registered_world_decision_and_trace_require_their_own_result_shape(monkeypatch):
    from dataclasses import replace
    from application_state.agent_conversation import surface_action_catalog as catalog
    from application_state.agent_conversation.context_trace import TracePiAction
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1

    sample = replace(catalog.CONNECT, key="sample_action2", trace_links=frozenset())
    event = dict(kind="native_retrieval_selected_v1", sequence=0, event_id=uuid4(),
                 decision_request_id=uuid4(), controller_attempt_id=uuid4(), operation="finish_retrieval",
                 world_action=sample.key, selected_handles=[],
                 **{key: "a" * 64 for key in ("context_receipt_sha256", "execution_policy_sha256",
                    "controller_envelope_sha256", "controller_response_sha256", "parent_request_sha256")})
    trace = dict(sequence=0, elapsed_ms=1, operation_id=uuid4(), stage="recovered", tool=sample.key)
    with pytest.raises(ValueError, match="Unknown World action"):
        NativeRetrievalSelectedV1(**event)
    with pytest.raises(ValueError, match="Unknown Pi action"):
        TracePiAction(**trace)
    monkeypatch.setattr(catalog, "CAPABILITIES", {**catalog.CAPABILITIES, sample.key: sample})
    assert catalog.opening_choice(NativeRetrievalSelectedV1(**event)) == sample.key
    from application_state.agent_conversation.trace_decision_projection import trace_decision_actions
    rows = trace_decision_actions({"events": [event]}, start=0, stop=None)
    assert rows[0].choice == sample.key
    assert TracePiAction(**trace).tool == sample.key
    with pytest.raises(ValueError, match="links"):
        TracePiAction(**trace, assertion_id="wrong")
    trace.update(tool=catalog.CONNECT.key)
    with pytest.raises(ValueError, match="links"):
        TracePiAction(**trace)
    assert TracePiAction(**trace, assertion_id="edge").assertion_id == "edge"


def test_run_opening_honors_the_captured_offer_and_shared_claim(monkeypatch):
    from dataclasses import replace
    from application_state.agent_conversation import native_play_opening as play
    from application_state.agent_conversation import surface_action_catalog as catalog
    from application_state.agent_conversation.native_context import NativePlayWorldPendingV1
    from application_state.agent_conversation.native_execution import NativePlayActionV1, NativeWorldActionV1
    from application_state.agent_conversation.native_retrieval import NativePlayIntentSelectedV1
    from application_state.errors import ApplicationStateValidationError

    first = _connect_binding()
    spec = replace(first.capability, key="sample", alternatives=(), surfaces=("play",))
    second = replace(first, capability=spec, eligible=lambda req, principal: principal.role == "gm")
    monkeypatch.setattr(catalog, "CAPABILITIES", {**catalog.CAPABILITIES, spec.key: spec})
    monkeypatch.setattr(opening, "bindings", lambda: (first, second))
    adapter = _adapter("play", "owner")
    assert not opening.available(_adapter("play", "unadmitted"))
    assert not opening.available(_adapter("play", "guest"))
    adapter.native_query = object()  # Already acquired, e.g. an attached reference or retry.
    assert not opening.pending_offer(adapter, (), ())
    adapter.native_query = NativePlayWorldPendingV1.model_construct()
    assert not opening.pending_offer(adapter, ("candidate",), ())
    assert not opening.pending_offer(adapter, (), ("examined",))
    offer = opening.pending_offer(adapter, (), ())
    assert offer == (spec.key,)
    request = play.NativePlayOpeningInputV1(question="Use this fact.")
    wire = play.prepare_play_opening(request, capabilities=offer)
    assert spec.key in wire.questions[0].options and first.capability.key not in wire.questions[0].options
    answer = SimpleNamespace(selected=spec.key, probabilities={spec.key: .5})
    result = SimpleNamespace(answers={"requested_work": answer})
    monkeypatch.setattr(play, "validated_choice_answers", lambda *_: {"requested_work": answer.selected})
    assert play.decode_play_opening(result, capabilities=offer) == "discuss"
    answer.probabilities[spec.key] = .9
    with pytest.raises(ValueError, match="outside"):
        play.decode_play_opening(result)
    chosen = play.decode_play_opening(result, capabilities=offer)
    event = NativePlayIntentSelectedV1.model_construct(
        requested_work=chosen, operation="finish_retrieval", event_id=uuid4())
    policy = SimpleNamespace(action=NativePlayActionV1.model_construct())
    turn = SimpleNamespace(graph_context_execution=SimpleNamespace(events=[event], policy=policy),
                           graph_context_receipt=SimpleNamespace(native_query=NativePlayWorldPendingV1.model_construct()),
                           provenance=SimpleNamespace(direct_graph_write=False))
    assert catalog.require_selection(turn, event.event_id, spec) == spec.key
    assert opening.selected(event) is spec
    policy.action = NativeWorldActionV1.model_construct()
    with pytest.raises(ApplicationStateValidationError):
        catalog.require_selection(turn, event.event_id, spec)
    monkeypatch.setattr(opening, "bindings", lambda: (first,))
    assert not opening.available(adapter) and opening.selected(event) is spec


def _check_registered_dispatch(source, *, registry=False):
    """Exercise the actual production registrations, including newly added owners."""
    import ast
    from application_state.agent_conversation import surface_action_catalog as catalog

    keys = {choice for spec in catalog.CAPABILITIES.values() for choice in spec.choices()}
    registrations = {name for name, obj in vars(catalog).items() if isinstance(obj, catalog.Capability)}
    owners = {"pi_graph_connect", "revision_commit", "direct_passage", "passage_wording",
              "conversation_roster", "roster_selection"}
    for binding in opening.bindings():
        spec = binding.capability
        entries = (binding.execute, binding.resolve, binding.recover, binding.undo,
                   spec.pending_type, spec.reply_type, spec.proposal_type, spec.verified_change)
        if spec.atomic:
            entries += (spec.atomic.commit, spec.atomic.read_receipts)
        owners.update(item.__module__.split(".")[-1] for item in entries if item is not None)

    tree = ast.parse(source)
    imports = [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)]
    if registry:
        tree.body = [node for node in tree.body if not isinstance(node, ast.FunctionDef) or node.name != "bindings"]
    else:
        dispatch = [name.asname or name.name for node in imports
                    if (node.module or "").split(".")[-1] == "conversation_opening"
                    for name in node.names if name.name == "dispatch"]
        assert len(dispatch) == 1, "Expected one shared dispatcher import"
        references = [node for node in ast.walk(tree) if isinstance(node, ast.Name) and node.id == dispatch[0]]
        calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and node.func in references]
        assert len(references) == len(calls) == 1, "Expected one shared dispatch call"
    modules = {"conversation_opening"}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            modules.update(name.asname or name.name for name in node.names
                           if name.name.split(".")[-1] == "conversation_opening")
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            assert node.value not in keys, "Capability-specific routing key"
        if isinstance(node, ast.ImportFrom):
            module = (node.module or "").split(".")
            assert not owners.intersection(module), "Direct owner import"
            if module[-1] == "surface_action_catalog":
                assert not registrations.intersection(name.name for name in node.names), "Direct capability import"
        if isinstance(node, (ast.ImportFrom, ast.Import)):
            assert not any(owners.intersection(name.name.split(".")) for name in node.names), "Direct owner import"
        if isinstance(node, ast.Attribute):
            assert node.attr not in registrations, "Direct capability reference"
            if node.attr == "dispatch":
                parent = node.value
                module = parent.id if isinstance(parent, ast.Name) else getattr(parent, "attr", None)
                assert module not in modules, "Additional direct dispatch"


@pytest.mark.parametrize("surface", ["build", "plan", "play"])
def test_surface_harness_delegates_to_one_registered_dispatch(surface):
    from pathlib import Path

    path = Path(opening.__file__).with_name(f"{surface}_jev_harness.py")
    _check_registered_dispatch(path.read_text())


def test_dispatcher_keeps_owners_inside_registration():
    from pathlib import Path

    source = Path(opening.__file__).read_text()
    _check_registered_dispatch(source, registry=True)
    with pytest.raises(AssertionError, match="Capability-specific routing key"):
        _check_registered_dispatch(source + "\nif key == 'prepare_combat': return_to_owner()", registry=True)


@pytest.mark.parametrize("bypass,reason", [
    ("from .conversation_passage import _execute as save", "Direct owner import"),
    ("from . import conversation_roster_action as sheets", "Direct owner import"),
    ("import apps.live_control_server.services.conversation_graph_write as graph", "Direct owner import"),
    ("from application_state.agent_conversation.surface_action_catalog import PASSAGE as edit",
     "Direct capability import"),
    ("if selected is catalog.CONNECT: execute()", "Direct capability reference"),
    ("if answer == 'preview_revise_passage': preview()", "Capability-specific routing key"),
    ("dispatch_capability(adapter, event, dialogue, calls, transport)", "Expected one shared dispatch call"),
    ("extra = dispatch_capability\nextra()", "Expected one shared dispatch call"),
    ("from apps.live_control_server.services.conversation_opening import dispatch as extra\nextra()",
     "Expected one shared dispatcher import"),
    ("from . import conversation_opening as extra\nextra.dispatch(adapter, event, dialogue, calls, transport)",
     "Additional direct dispatch"),
])
def test_shared_dispatch_guard_detects_bypass(bypass, reason):
    from pathlib import Path

    source = Path(opening.__file__).with_name("play_jev_harness.py").read_text()
    with pytest.raises(AssertionError, match=reason):
        _check_registered_dispatch(source + "\n" + bypass)


def test_shared_loop_and_evaluator_have_no_domain_imports_or_dispatch_keys():
    import ast
    import sys
    from pathlib import Path
    from application_state.agent_conversation.surface_action_catalog import CAPABILITIES
    from evals.buddy_benchmark import action_invariants

    keys = {choice for contract in CAPABILITIES.values() for choice in contract.choices()}
    for path in (Path(opening.__file__).with_name("pi_world_loop.py"), Path(action_invariants.__file__)):
        module = ast.parse(path.read_text())
        for node in module.body:
            # Account for the existing wrapper imports until S6 removes the cited-offer path.
            wrapper = isinstance(node, ast.AsyncFunctionDef) and node.name == "run_conversation"
            for item in ast.walk(node):
                if isinstance(item, ast.ImportFrom):
                    # The worker reports frames to the shared observer. Keep
                    # operation-specific imports out of both audited modules.
                    if (path.name == "pi_world_loop.py" and isinstance(node, ast.ClassDef)
                            and node.name == "_Worker" and item.level == 1
                            and item.module == "world_observation"
                            and [n.name for n in item.names] == ["current"]):
                        continue
                    # FirstRead carries the shared research transition, not
                    # a domain-specific executor or an action label.
                    if (path.name == "pi_world_loop.py" and isinstance(node, ast.AsyncFunctionDef)
                            and node.name == "_world_opening" and item.level == 0
                            and item.module == "application_state.agent_conversation.first_read"
                            and [n.name for n in item.names] == ["FirstRead"]):
                        continue
                    if wrapper and (item.module, tuple(n.name for n in item.names)) in {
                        ("conversation_opening", ("selected",)),
                        ("revision_selection", ("compare", "pending")),
                        ("revision_selection", ("complete_replay",)),
                        ("application_state.agent_conversation.revision_replay", ("recalled",)),
                    }:
                        continue
                    assert item.level == 0 and item.module.split(".")[0] in sys.stdlib_module_names
                if isinstance(item, ast.Import):
                    assert all(alias.name.split(".")[0] in sys.stdlib_module_names for alias in item.names)
                if isinstance(item, ast.Constant) and isinstance(item.value, str):
                    assert item.value not in keys


@pytest.mark.parametrize("menu,followup,expected", [
    (("graph_add", "write_document"), False, None),
    (("graph_add",), False, None),
    (("write_document", "edit_document"), True, "request_v2"),
    (("write_document",), True, "request_v1"),
    (("edit_document",), True, "destination_v1"),
    (("write_document", "edit_document"), False, None),
    (("revise_passage", "edit_document"), False, "initial_destination_v1"),
    (("revise_passage", "edit_document"), True, "destination_v1"),
    (("revise_passage", "write_document", "edit_document"), True, "request_v2"),
    (("revise_passage",), False, None),
    ((), True, None),
])
def test_world_document_criteria_follow_the_actual_offer(monkeypatch, menu, followup, expected):
    from application_state.agent_conversation.native_context import NativePlayWorldPendingV1
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch

    adapter = _adapter("workspace", "owner")
    adapter.fence = None
    adapter.request.message = "Here are my notes."
    adapter.request.world_question = True
    adapter.native_source_authority = object()
    adapter.native_query = NativePlayWorldPendingV1(managed_world_id="mill", question=adapter.request.message)
    adapter.submitted_intent = SimpleNamespace()
    adapter.authorize_saved_context = lambda: None
    monkeypatch.setattr(opening, "pending_offer", lambda *_: menu)
    history = (dict(role="user", content="Help me."), dict(role="assistant", content="Go ahead."))
    dispatch = PlanJevDispatch(adapter, (), dialogue=history if followup else (),
                               allowed_operations=("discover_more", "finish_retrieval"))
    assert dispatch.parent.authoring_intent == expected
    graph_make = {"graph_add", "write_document"}.issubset(menu)
    assert dispatch.parent.make_action_wording == ("reply_scope_v2" if graph_make else None)
    assert dispatch.parent.inventory_menu == "v2"
    assert dispatch.parent.draft_action_wording == ("v1" if expected == "request_v2" else None)
    assert dispatch.parent.combat_note_wording == ("v1" if "edit_document" in menu else None)
    assert dispatch.parent.play_field_wording == ("v1" if followup and "edit_document" in menu else None)
    both = {"edit_document", "revise_passage"}.issubset(menu)
    assert dispatch.parent.document_read == ("named_v2" if both else None)
    if expected == "request_v2" and not both:
        from application_state.agent_conversation.jev_retrieval_contract import OpeningPresentation
        monkeypatch.setenv("DMB_DEPLOYMENT_ENVIRONMENT", "local")
        monkeypatch.setenv("DMB_AUTH_MODE", "local_operator")
        profile = SimpleNamespace(opening=OpeningPresentation(optional_lookup=False))
        adapter.trace = SimpleNamespace(world_experiment=SimpleNamespace(profile=profile))
        local = PlanJevDispatch(adapter, (), dialogue=history,
                                allowed_operations=("discover_more", "finish_retrieval"))
        assert local.parent.source_scope is None
        assert local.parent.inventory_menu is None
        assert local.parent.draft_action_wording == "v1"

@pytest.mark.parametrize("access", ["owner", "guest", "foreign", "retry", "unadmitted"])
def test_workspace_graph_creation_requires_authorized_world(access):
    from application_state.agent_conversation.surface_action_catalog import opening_action_menu

    adapter = _adapter("workspace", access)
    menu = opening_action_menu("world", capabilities=opening.available(adapter))
    labels = {"graph_add", "graph_create_and_connect", "graph_connect", "preview_graph_connect"}
    assert labels.intersection(menu) == (labels if access == "owner" else set())


@pytest.mark.parametrize("surface", ["build", "plan"])
def test_make_question_policy_requires_editor_offer(monkeypatch, surface):
    from application_state.agent_conversation.native_context import NativePlayWorldPendingV1
    from apps.live_control_server.services import conversation_placement
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch

    adapter = _adapter(surface, "owner")
    adapter.fence = None
    adapter.request.message = "Put the scene in a card here."
    adapter.request.world_question = True
    adapter.request.working_text = None
    adapter.native_source_authority = object()
    adapter.native_query = NativePlayWorldPendingV1(managed_world_id="mill", question=adapter.request.message)
    adapter.submitted_intent = SimpleNamespace()
    adapter.authorize_saved_context = adapter.resolve_saved_context = adapter.draft_reader = lambda: None
    monkeypatch.setattr(opening, "pending_offer", lambda *_: ("write_document", "edit_document", "graph_add"))
    for active in (True, False):
        monkeypatch.setattr(conversation_placement, "available", lambda *_: active)
        dispatch = PlanJevDispatch(adapter, (), allowed_operations=("discover_more", "finish_retrieval"))
        assert dispatch.parent.make_action_wording == ("reply_scope_v3" if active else "reply_scope_v2")
