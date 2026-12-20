"""PostgreSQL checks from a retained capability claim through World turn readback."""
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest
from psycopg.types.json import Jsonb

from application_state.agent_conversation import AgentConversationService, library, repository, roster_commit
from application_state.agent_conversation import surface_action_catalog as catalog
from application_state.agent_conversation.conversation_objective import Transition, actor_key
from application_state.agent_conversation.roster_question import (
    PendingRoster, RosterGap, RosterReview, SheetChoice,
)
from application_state.agent_conversation.types import ConversationBaseline, TurnProvenance, TurnResult, TurnSubmission, world_turn_key
from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
from application_state.unit_of_work import unit_of_work

from tests.application_state.test_agent_conversation_service import _submitted_intent
from tests.application_state.test_conversation_library import new
from tests.application_state.test_scene_roster_postgres import WORLD, _origin, followup, prepare, read, selected  # noqa: F401
from tests.test_saved_turn_recovery import world_chat  # noqa: F401
from tests.test_combat_scene_templates import scene_case  # noqa: F401
from tests.test_statblock_saved_revisions import revision_case  # noqa: F401
from tests.test_world_mechanics_associations import prepared  # noqa: F401

SUBJECT = "test-gm"


@pytest.fixture
def chat(selected):
    service = AgentConversationService()
    return SimpleNamespace(service=service, conversation=new(service, WORLD), card=selected)


def claim(chat, *, request=None, grant="instruction", origin=None, pending=None):
    service = chat.service
    client = str(uuid4())
    text = "Brute · saved sheet" if pending else "Prepare the combat."
    surface = "workspace" if pending else "plan"
    prior = pending.question_turn if pending else None
    pointer = service.get_world_pointer(WORLD)
    baseline = ConversationBaseline(expected_active_conversation_id=chat.conversation,
                                    expected_pointer_revision=pointer.revision, observed_reply_id=prior,
                                    question_answer=dict(question_turn=prior, action="select",
                                                         key=pending.keys()[0]) if pending else None)
    admission = service.admit_conversation(WORLD, actor_key(SUBJECT), client, baseline, message=text)
    accepted = service.accept_turn(TurnSubmission(
        world_id=WORLD, conversation_id=chat.conversation, client_turn_id=client,
        idempotency_key=world_turn_key(WORLD, client), conversation_baseline=baseline,
        expected_conversation_revision=admission.conversation.revision, user_text=text,
        provenance=TurnProvenance(world_id=WORLD, surface_resolution="resolved", surface_id=surface,
            surface_instance_id="adventure", primary_work={"resolution": "absent"},
            selected_object={"resolution": "absent"}),
        submitted_intent_v1=_submitted_intent(WORLD, text, client_thread_id=client,
            surface_id=surface, surface_instance_id="adventure")))
    service.begin_turn(WORLD, chat.conversation, accepted.turn_id, expected_revision=accepted.revision)
    # Seed the retained opening at the transfer boundary. No model or selector in this test.
    intent = {"origin_work": {**(origin or _origin(chat.card)).model_dump(mode="json", by_alias=True), "scene_saved": True}}
    opening = {"attempt": 1, "receipt": {}, "execution": {"policy": {"action": {"intent": intent}}}}
    if pending:
        decision = pending.selection(question_turn=prior, turn_id=accepted.turn_id, key=str(pending.keys()[0]))
        opening = {"attempt": 1, "receipt": {}, "execution": {}, "continuation": decision.model_dump(mode="json")}
    with unit_of_work() as conn:
        conn.execute("""INSERT INTO agent.capability_claim
            (turn_id, capability, actor_key, origin_turn, grant_basis, opening, answer_to)
            VALUES (%s,%s,%s,%s,%s,%s,%s)""",
            (accepted.turn_id, roster_commit.KEY, admission.actor,
             pending.origin_turn if pending else accepted.turn_id, grant, Jsonb(opening), prior))
        turn = repository.get_turn(conn, WORLD, accepted.turn_id)
    selection = (request or chat.card.selection).model_copy(update={"operation_id": turn.turn_id})
    return dict(service=service, turn=turn, admission=admission, subject=SUBJECT,
                request=selection, authorize=lambda: None)


def test_retained_sheet_answer_binds_the_original_card_across_navigation(chat):
    step = claim(chat)
    first, selection = step["turn"], step["request"]
    row, = selection.rows
    other = row.model_copy(update={"draft_id": uuid4(), "locator": row.locator.model_copy(
        update={"statblock_id": "sb_other"})})
    binding = RosterGap.passage(selection.body_sha256, row.quote, row.count, row.start, row.end, row.quote)
    gap = RosterGap(row.quote, row.count, "ambiguous",
                    (SheetChoice("Brute", row), SheetChoice("Guardian", other)), binding)
    review = RosterReview(first.turn_id, selection.pin, selection.expected, selection.title,
                          selection.body_sha256, (), (gap,), True)
    pending = PendingRoster(origin_turn=first.turn_id, question_turn=first.turn_id,
                            revision_id=selection.body_sha256, review=review)
    result = TurnResult(
        world_id=WORLD, conversation_id=chat.conversation, turn_id=first.turn_id,
        expected_revision=first.revision, assistant_text="I found two possible sheets.")
    transition = Transition(capability=roster_commit.KEY, actor_key=actor_key(SUBJECT),
                            previous_question=None, outcome="question", pending=pending)
    with pytest.raises(ApplicationStateConflictError, match="Invalid saved question"):
        chat.service.complete_objective_turn(result, transition.model_copy(update={
            "pending": pending.model_copy(update={"picks": (0,)})}))
    chat.service.complete_objective_turn(result, transition)
    question = library.read_active_messages(WORLD)["messages"][0]["user_question"]
    assert question == {**pending.card(), "surfaces": list(catalog.PREPARE.surfaces)}
    assert read(chat.card).json() is None

    answer = claim(chat, pending=pending)
    changed = answer["request"].model_copy(update={"title": "Substitution"})
    with pytest.raises(ApplicationStateConflictError, match="selected sheets"):
        roster_commit.complete(**{**answer, "request": changed})
    assert read(chat.card).json() is None
    completed = roster_commit.complete(**answer)
    assert completed.provenance.surface_id == "workspace"
    assert completed.prepared_roster.turn_id == completed.turn_id != first.turn_id
    assert completed.prepared_roster.scene_id == "scene:gate"
    assert len(read(chat.card).json()["encounter"]["draft"]["entities"]) == 2
    saved = library.read_saved_outcome(WORLD, completed.idempotency_key, expected_conversation_id=chat.conversation)
    assert saved["previous_question"] == str(first.turn_id)


@pytest.mark.parametrize("case", ["ready", "missing", "choice", "free", "failed", "cancel", "split", "revoked", "lost_sheet", "intervening"])
def test_shared_roster_dispatch(world_chat, selected, monkeypatch, case):
    """Exercise real HTTP, opening transfer, APP transactions and recovery with synthetic provider answers."""
    import json
    import httpx2

    from apps.live_control_server.services import roster_selection
    from apps.live_control_server.services.play_jev_harness import WorldPiRuntime
    from tests.test_saved_turn_recovery import TURN_URL, PREFER_SAVED, _outcome

    calls = []
    ambiguous = case in ("choice", "free", "cancel", "split", "intervening")
    if case == "revoked":
        from apps.live_control_server.services import hosted_native_graph_access as access
        check = access.require_conversation_access

        def until_grounded(*args, **kwargs):
            if ("grounding", "group_0") in calls:
                raise access._denied()
            return check(*args, **kwargs)

        monkeypatch.setattr(access, "require_conversation_access", until_grounded)

    if case == "lost_sheet":
        from apps.live_control_server.services import combat_mechanics
        from apps.live_control_server.integrations.dungeonmind_statblocks.errors import StatblockIntegrationError

        def missing(**kwargs):
            assert calls[-1] == ("grounding", "group_0")
            raise StatblockIntegrationError("not_found", "Fixture sheet disappeared", 404)

        monkeypatch.setattr(combat_mechanics, "prepare_saved_override", missing)

    class Choices(httpx2.AsyncBaseTransport):
        async def handle_async_request(self, request):
            body = json.loads(request.content)
            fields = body["questions"]
            calls.append(tuple(fields))
            if "answer" in fields:
                assert body["state"]["sheets"] == {"sheet_0": "Brute", "sheet_1": "Brutes"}
                assert "sb_" not in str(body["state"])
            options = {"requested_work": "prepare_combat", "grounding": "supported",
                       "answer": "cancel" if case == "cancel" else "sheet_0",
                       "group_0": "ambiguous" if ambiguous else "missing" if case == "missing" else "unique"}
            return httpx2.Response(200, request=request, json={"model": body["model"],
                "usage": {"input_tokens": 132, "output_tokens": 14},
                "answers": {name: {"type": "choice", "choice": options[name], "confidence": 1,
                    "probabilities": {k: (.5 if k in ("sheet_0", "new") else 0.)
                        if case == "split" and name == "answer" else float(k == options[name])
                        for k in question["criteria"]}}
                    for name, question in fields.items()}})

    async def extract(action, state, *, validate, **kwargs):
        action.renew()
        calls.append(("groups",))
        if case == "failed":
            raise ValueError("Provider unavailable")
        return validate({"rows": [dict(creatures=list(state["creatures"]), count=2, quote="Two stronger keepers")]})[0]

    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    monkeypatch.setattr(roster_selection, "resolve_arguments", extract)
    if ambiguous:
        from apps.live_control_server.services import conversation_roster
        # Offer the actual saved source and a second plausible name, select the real one.
        row = selected.selection.rows[0]
        monkeypatch.setattr(conversation_roster, "iter_saved_mechanics", lambda *a, **kw: [
            ("Brute", row.draft_id, row.locator),
            ("Brutes", uuid4(), row.locator.model_copy(update={"statblock_id": "sb_other"}))])
    world_chat.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=Choices())
    key = str(uuid4())
    payload = {**world_chat.payload, "turn_id": key, "client_thread_id": key,
        "surface": {"surface_id": "plan", "instance_id": key},
        "owner_scope": {"kind": "world", "world_id": WORLD},
        "origin_work": {**_origin(selected).model_dump(mode="json", by_alias=True), "scene_saved": True},
        "graph_request": {"mode": "world", "world_id": WORLD, "campaign_id": None, "revision_pin": None,
                          "focus": {"kind": "none", "session_id": None, "campaign_id": None}},
        "message": "Prepare the combat."}

    def send():
        response = world_chat.client.post(TURN_URL, json=payload, headers=PREFER_SAVED)
        assert response.status_code == 200, response.text[:420]
        return response.json()["saved_turn"]

    def followup(saved, observed, message="What might happen next?", reply="What if the gate opens by itself?"):
        from tests.test_plan_jev_harness import Finish, WriterWire

        class DiscussionChoices(Finish):
            async def handle_async_request(self, request):
                if "answer" in json.loads(request.content)["questions"]:
                    # First move to a new topic. A later ordinal would pick a sheet if misrouted.
                    if message == "Use the first one.":
                        return await Choices().handle_async_request(request)
                    body = json.loads(request.content)
                    return httpx2.Response(200, request=request, json={"model": body["model"],
                        "usage": {"input_tokens": 40, "output_tokens": 10},
                        "answers": {"answer": {"type": "choice", "choice": "new", "confidence": 1,
                            "probabilities": {k: float(k == "new") for k in body["questions"]["answer"]["criteria"]}}}})
                return await super().handle_async_request(request)

        class Discuss(WorldPiRuntime):
            def execute(self, adapter, **kwargs):
                writer.adapter = adapter
                return super().execute(adapter, **kwargs)

        writer = WriterWire(None, json.dumps(dict(schema="dmb_surface_evidence_answer_v8",
            answer_segments=[dict(kind="discussion", text=reply)],
            limitations=[], requested_detail_gaps=[])))
        world_chat.app.state.agent_turn_runtime = Discuss(decision_transport=DiscussionChoices(), writer_transport=writer,
            decision_api_key="synthetic", writer_api_key="synthetic")
        next_id = str(uuid4())
        payload.update(turn_id=next_id, client_thread_id=next_id, origin_work=None, message=message,
            conversation_baseline=dict(expected_active_conversation_id=saved["conversation_id"],
                expected_pointer_revision=world_chat.service.get_world_pointer(WORLD).revision,
                observed_reply_id=observed))
        response = send()
        assert reply in response["assistant_text"]
        assert read(selected).json() is None
        return response

    if case == "revoked":
        denied = world_chat.client.post(TURN_URL, json=payload, headers=PREFER_SAVED)
        assert calls[-1] == ("grounding", "group_0")
        assert read(selected).json() is None
        assert denied.status_code == 403, denied.text[:380]
        monkeypatch.setattr(access, "require_conversation_access", check)
        interrupted = _outcome(world_chat.client, WORLD, key).json()["saved_turn"]
        assert interrupted["status"] == "interrupted"
        assert "prepared_roster" not in interrupted
        followup(interrupted, None)
        return
    saved = send()
    assert calls == [("requested_work",), ("groups",)] + ([] if case == "failed" else [("grounding", "group_0")])
    previous = len(calls)
    if ambiguous:
        assert read(selected).json() is None
        question = saved["user_question"]
        if case == "intervening":
            ideas = followup(saved, saved["turn_id"], "Give me two storm ideas.", "1. Red rain. 2. Green lightning.")
            saved = followup(ideas, ideas["turn_id"], "Use the first one.", "Red rain stains the road.")
            assert len(calls) == previous
            world_chat.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=Choices())
        key = str(uuid4())
        payload.update(turn_id=key, client_thread_id=key, message="Brute · saved sheet", origin_work=None,
            surface={"surface_id": "workspace", "instance_id": "home"},
            conversation_baseline=dict(expected_active_conversation_id=saved["conversation_id"],
                expected_pointer_revision=world_chat.service.get_world_pointer(WORLD).revision,
                observed_reply_id=saved["turn_id"], question_answer=dict(action="select",
                    question_turn=question["question_turn"], key=question["choices"][0]["key"])))
        if case not in ("choice", "intervening"):
            payload["message"] = "Cancel the preparation" if case == "cancel" else "Use the first sheet, please."
            if case == "split":
                payload["conversation_baseline"]["question_answer"] = dict(action="text", question_turn=saved["turn_id"])
            else:
                payload["conversation_baseline"].pop("question_answer")
            previous += 1
        saved = send()
        if case not in ("choice", "intervening"):
            assert calls[-1] == ("answer",)
        assert saved["previous_question"] == question["question_turn"]
    if case == "split":
        assert saved["user_question"]["question_turn"] == saved["turn_id"]
        assert read(selected).json() is None
    elif case == "cancel":
        assert "Cancelled" in saved["assistant_text"] and read(selected).json() is None
    elif case in ("failed", "missing", "lost_sheet"):
        assert "unchanged" in saved["assistant_text"] and "prepared_roster" not in saved
        if case == "lost_sheet":
            assert "creature sheets" in saved["assistant_text"]
        if case == "missing":
            assert "Two stronger keepers" in saved["assistant_text"] and "design" in saved["assistant_text"]
        assert read(selected).json() is None
    else:
        receipt = saved["prepared_roster"]
        assert receipt["roster_count"] == 2 and receipt["turn_id"] == saved["turn_id"]
        assert receipt["encounter_id"] == read(selected).json()["encounter"]["encounter_id"]
    assert send()["turn_id"] == saved["turn_id"]
    outcome = _outcome(world_chat.client, WORLD, key, expected_conversation_id=saved["conversation_id"])
    assert outcome.json()["saved_turn"].get("prepared_roster") == saved.get("prepared_roster")
    assert len(calls) == previous
    if case in ("failed", "lost_sheet"):
        followup(saved, saved["turn_id"])


def test_readback_after_repeat_and_manual_revision(chat):
    from application_state.combat_encounters.service import save_encounter
    from application_state.combat_encounters.types import SaveCombatEncounterRequest

    step = claim(chat)
    first = roster_commit.complete(**step)
    saved = first.prepared_roster
    assert saved.turn_id == first.turn_id and saved.outcome == "created"
    assert saved.roster_count == 2 and saved.revision == 1
    assert saved.document_id == chat.card.obj.work_object_id and saved.scene_id == "scene:gate"
    assert first.verified_change == saved.change and first.verified_change.undo is None
    with pytest.raises(ApplicationStateConflictError, match="original saved action"):
        roster_commit.complete(**step)
    second = roster_commit.complete(**claim(chat, request=followup(step["request"], saved)))
    assert second.prepared_roster.outcome == "reused"
    assert second.turn_id != first.turn_id and second.prepared_roster.encounter_id == saved.encounter_id
    draft = read(chat.card).json()["encounter"]["draft"]
    draft["entities"].pop()
    save_encounter(world_id=WORLD, encounter_id=saved.encounter_id,
                   request=SaveCombatEncounterRequest(expected_revision=1, draft=draft))
    expected = [turn.prepared_roster.model_dump(mode="json") for turn in (first, second)]
    active = library.read_active_messages(WORLD)["messages"]
    history = library.read_saved_turns(WORLD, chat.conversation)["turns"]
    for page in (active, history):
        assert [item["prepared_roster"] for item in page] == expected
    new(chat.service, WORLD)
    exact = library.read_saved_outcome(WORLD, first.idempotency_key, expected_conversation_id=chat.conversation)
    assert exact["prepared_roster"] == expected[0] and exact["assistant_text"] == roster_commit.ANSWER
    assert len(read(chat.card).json()["encounter"]["draft"]["entities"]) == 1
    with unit_of_work() as conn:
        for world, thread, answer in [(WORLD, uuid4(), roster_commit.ANSWER),
                                      ("other", chat.conversation, roster_commit.ANSWER),
                                      (WORLD, chat.conversation, "Wrong answer")]:
            with pytest.raises(ApplicationStateIntegrityError):
                catalog.PREPARE.atomic.load(conn, world, thread, {first.turn_id: answer})


def test_running_turn_cannot_adopt_a_standalone_receipt(chat):
    from application_state.combat_encounters.service import save_encounter
    from application_state.combat_encounters.types import SaveCombatEncounterRequest

    step = claim(chat)
    prior = prepare(step["request"])
    draft = read(chat.card).json()["encounter"]["draft"]
    draft["entities"][0].update(notes="Keep the key")
    save_encounter(world_id=WORLD, encounter_id=prior.encounter_id,
                   request=SaveCombatEncounterRequest(expected_revision=1, draft=draft))
    before = read(chat.card).json()
    with pytest.raises(ApplicationStateConflictError, match="already prepared this operation"):
        roster_commit.complete(**step)
    assert read(chat.card).json() == before
    assert prepare(step["request"]) == prior
    with unit_of_work() as conn:
        key = step["turn"].turn_id
        assert not conn.execute("SELECT 1 FROM agent.objective_transition WHERE turn_id=%s", (key,)).fetchone()
        assert repository.get_turn(conn, WORLD, key).status == "running"


@pytest.mark.parametrize("failure", ["subject", "preview", "operation", "changed_card", "wrong_scene",
                                     "switched", "revoked", "lost_claim", "bad_receipt", "wrong_encounter",
                                     "wrong_client", "denied", "missing_admission"])
def test_no_partial_effect(chat, monkeypatch, failure):
    origin = _origin(chat.card)
    if failure == "wrong_scene":
        origin = origin.model_copy(update={"playable_target": origin.playable_target.model_copy(update={"id": "scene:bridge"})})
    if failure == "changed_card":
        origin = origin.model_copy(update={"work": origin.work.model_copy(update={"expected_revision": 999})})
    step = claim(chat, grant="preview" if failure == "preview" else "instruction", origin=origin)
    if failure == "missing_admission":
        step["admission"] = None
    if failure == "subject":
        step["subject"] = "another-gm"
    if failure == "wrong_client":
        step["admission"] = replace(step["admission"], client_turn_id=str(uuid4()))
    if failure == "denied":
        step["authorize"] = lambda: False
    if failure == "operation":
        step["request"] = chat.card.selection
    if failure == "switched":
        new(chat.service, WORLD)
    if failure == "revoked":
        calls = []
        def revoke():
            calls.append(True)
            if len(calls) == 4:
                raise ApplicationStateConflictError("World access revoked")
        step["authorize"] = revoke
    if failure == "lost_claim":
        monkeypatch.setattr(repository, "complete_claimed_turn", lambda *args, **kwargs: None)
    if failure in ("bad_receipt", "wrong_encounter"):
        original = catalog.PREPARE.atomic.read_receipts
        def invalid(*args):
            key, receipt = next(iter(original(*args).items()))
            changed = {"roster_count": 3} if failure == "bad_receipt" else {"encounter_id": uuid4()}
            return {key: receipt.model_copy(update=changed)}
        monkeypatch.setattr(catalog, "CAPABILITIES", {roster_commit.KEY: replace(
            catalog.CAPABILITIES[roster_commit.KEY], atomic=replace(catalog.PREPARE.atomic, read_receipts=invalid))})
    with pytest.raises((ApplicationStateConflictError, ApplicationStateIntegrityError)):
        roster_commit.complete(**step)
    assert read(chat.card).json() is None
    with unit_of_work() as conn:
        key = step["turn"].turn_id
        assert not conn.execute("SELECT 1 FROM combat.scene_roster_receipt WHERE operation_id=%s", (key,)).fetchone()
        assert not conn.execute("SELECT 1 FROM agent.objective_transition WHERE turn_id=%s", (key,)).fetchone()
        assert repository.get_turn(conn, WORLD, key).status == "running"
