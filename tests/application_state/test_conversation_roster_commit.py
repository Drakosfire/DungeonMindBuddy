"""PostgreSQL checks from a retained capability claim through World turn readback."""
from dataclasses import replace
from types import SimpleNamespace
from uuid import UUID, uuid4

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


async def _send_saving_card(chat, payload, selected, case, calls):
    """Answer the real channel only after the opening transfers to preparation."""
    import json
    import httpx
    from tests.test_saved_turn_recovery import TURN_URL, PREFER_SAVED

    options = dict(base_url="http://testserver", headers={"Authorization": chat.client.headers["Authorization"]})
    seen = []

    async def respond(scope, receive, send):
        async def forward(message):
            await send(message)
            data = message.get("body", b"")
            if not data.startswith(b"data: "):
                return
            row = json.loads(data[6:])
            if row["kind"] != "draft_requested":
                return
            assert calls == [("domain",), ("requested_work", "source_scope")] and not seen
            assert row.pop("world_id") == WORLD and row["purpose"] == "saved_scene"
            row.pop("kind")
            row.pop("schema")
            seen.append(row)
            receipt = dict(target=payload["pending_scene"], revision=selected.obj.object_revision,
                           revision_n=selected.rev.revision_n, content_sha256=selected.rev.content_sha256,
                           work_revision_id=str(selected.rev.work_revision_id))
            if case == "edited":
                receipt["target"] = {**receipt["target"], "generation": 6}
            if case == "other_card":
                receipt["target"] = {**receipt["target"], "scene_id": "scene:bridge"}
            if case == "other_save":
                receipt["work_revision_id"] = str(uuid4())
            path = f"/api/live/agent/worlds/{WORLD}/conversation/draft-reply"
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=chat.app), **options) as client:
                reply = dict(row, draft=None)
                assert (await client.post(path, json=dict(reply, purpose="draft"))).status_code == 404
                private = dict(title="Private", text="Private", selection="", truncated=False)
                assert (await client.post(path, json=dict(reply, draft=private))).status_code == 422
                result = await client.post(path, json=dict(reply, saved_scene=None if case == "no_save" else receipt))
                assert result.status_code == 204, result.text
                assert (await client.post(path, json=reply)).status_code == 404
        await chat.app(scope, receive, forward)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=respond), **options) as client:
        response = await client.post(TURN_URL, json=payload, headers={**PREFER_SAVED,
            "Accept":"text/event-stream", "X-Buddy-Retrieval-Stream":"1", "X-Buddy-Draft-Stream":"1"})
        assert response.status_code == 200, response.text[:320]
        frames = [json.loads(row[6:]) for row in response.text.splitlines() if row.startswith("data: ")]
        assert len(seen) == 1 and frames[-1]["kind"] == "result", response.text[-480:]
        return frames[-1]["response"]["saved_turn"]


@pytest.mark.parametrize("case", ["ready", "edited_reduction", "missing", "choice", "session_choice", "free", "failed", "cancel", "split", "revoked",
                                  "late_denied", "late_error", "late_removed", "late_revoked",
                                  "answer_loss", "bound_loss", "lost_sheet", "intervening", "owner_fault", "saving", "saving_choice", "no_save", "edited",
                                  "other_card", "other_save", "no_sheets", "uncertain_missing", "uncertain_match"])
def test_shared_roster_dispatch(world_chat, selected, monkeypatch, case):
    """Exercise real HTTP, opening transfer, APP transactions and recovery with synthetic provider answers."""
    import json
    import httpx2

    from apps.live_control_server.services import roster_selection
    from apps.live_control_server.services.play_jev_harness import WorldPiRuntime
    from tests.test_saved_turn_recovery import TURN_URL, PREFER_SAVED, _outcome

    calls = []
    explicit = case in ("choice", "session_choice", "bound_loss", "intervening", "owner_fault", "saving_choice")
    ambiguous = explicit or case in ("free", "cancel", "split", "answer_loss")
    if case in ("revoked", "late_revoked"):
        from apps.live_control_server.services import hosted_native_graph_access as access
        check = access.require_conversation_access

        def until_grounded(*args, **kwargs):
            if ("grounding", "group_0") in calls or (case == "late_revoked" and ("requested_work", "source_scope") in calls):
                raise access._denied()
            return check(*args, **kwargs)

        monkeypatch.setattr(access, "require_conversation_access", until_grounded)

    if case.startswith("late_") or case == "answer_loss":
        from dataclasses import replace
        from apps.live_control_server.services import conversation_roster_action, conversation_opening
        binding = conversation_roster_action.PREPARE_BINDING

        def eligible(request, principal):
            if ("requested_work", "source_scope") in calls and (case != "answer_loss" or ("answer",) in calls):
                if case == "late_error":
                    raise RuntimeError("private registration detail")
                return False
            return binding.eligible(request, principal)

        if case == "late_removed":
            registered = conversation_opening.bindings
            monkeypatch.setattr(conversation_opening, "bindings",
                                lambda: tuple(b for b in registered() if ("requested_work", "source_scope") not in calls or b is not binding))
        else:
            monkeypatch.setattr(conversation_roster_action, "PREPARE_BINDING",
                                replace(binding, eligible=eligible))

    if case == "no_sheets":
        from apps.live_control_server.services import conversation_roster
        monkeypatch.setattr(conversation_roster, "iter_saved_mechanics", lambda *args, **kwargs: ())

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
            options = {"domain": "run", "requested_work": "prepare_combat", "source_scope": "exclude",
                       "grounding": "unresolved" if case in ("uncertain_missing", "uncertain_match") else "supported",
                       "answer": "cancel" if case == "cancel" else "sheet_0",
                       "group_0": "ambiguous" if ambiguous else "missing" if case in ("missing", "uncertain_missing") else "unique"}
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
        return validate({"rows": [dict(creatures=list(state["creatures"]), count=1 if case == "edited_reduction" else 2, first_word=2, last_word=4)]})[0]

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
    if case == "edited_reduction":
        from application_state.combat_encounters.service import save_encounter
        from application_state.combat_encounters.types import SaveCombatEncounterRequest
        from application_state.content.service import commit_plan

        first = prepare(selected.selection)
        draft = read(selected).json()["encounter"]["draft"]
        for actor in draft["entities"]:
            actor["notes"] = "Keep my changes"
        save_encounter(world_id=WORLD, encounter_id=first.encounter_id,
                       request=SaveCombatEncounterRequest(expected_revision=1, draft=draft))
        selected.obj, selected.rev = commit_plan(
            str(selected.obj.work_object_id), selected.rev.markdown.replace("Two stronger keepers", "One stronger keeper"),
            expected_world_id=WORLD, expected_revision=selected.obj.object_revision)
        before = read(selected).json()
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
                body = json.loads(request.content)
                picks = {"domain": "imagine", "requested_work": "discuss",
                         "source_use": "conversation_only", "source_scope": "exclude"}
                return httpx2.Response(200, request=request, json={"model": body["model"],
                    "usage": {"input_tokens": 40, "output_tokens": 10},
                    "answers": {key: {"type": "choice", "choice": picks[key], "confidence": 1,
                        "probabilities": {k: float(k == picks[key]) for k in field["criteria"]}}
                        for key, field in body["questions"].items()}})

        class Discuss(WorldPiRuntime):
            def execute(self, adapter, **kwargs):
                writer.adapter = adapter
                return super().execute(adapter, **kwargs)

        class DiscussionWriter(WriterWire):
            async def handle_async_request(self, request):
                schema = json.loads(request.content)["text"]["format"]["schema"]
                self.text = json.dumps(dict(schema=schema["properties"]["schema"]["const"],
                    answer_segments=[dict(kind="discussion", text=reply)],
                    limitations=[], requested_detail_gaps=[]))
                return await super().handle_async_request(request)

        writer = DiscussionWriter(None, "")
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

    if case.startswith("late_") and case != "late_revoked":
        saved = send()
        assert saved["status"] == "completed"
        assert saved["assistant_text"] == "Combat preparation is unavailable right now. I left your World unchanged."
        assert "prepared_roster" not in saved and read(selected).json() is None
        assert _outcome(world_chat.client, WORLD, key).json()["saved_turn"]["assistant_text"] == saved["assistant_text"]
        assert send()["turn_id"] == saved["turn_id"]
        assert calls == [("domain",), ("requested_work", "source_scope")]
        with unit_of_work() as conn:
            assert conn.execute("""SELECT t.status, a.outcome FROM agent.turn t
                JOIN agent.objective_transition a USING (turn_id) WHERE t.turn_id=%s""",
                (saved["turn_id"],)).fetchone() == ("completed", "rejected")
        followup(saved, saved["turn_id"])
        return
    if case in ("revoked", "late_revoked"):
        denied = world_chat.client.post(TURN_URL, json=payload, headers=PREFER_SAVED)
        assert calls[-1] == (("requested_work", "source_scope") if case == "late_revoked" else ("grounding", "group_0"))
        assert read(selected).json() is None
        assert denied.status_code == 403, denied.text[:380]
        monkeypatch.setattr(access, "require_conversation_access", check)
        interrupted = _outcome(world_chat.client, WORLD, key).json()["saved_turn"]
        assert interrupted["status"] == "interrupted"
        assert "prepared_roster" not in interrupted
        trace, = AgentConversationService().list_context_trace_attempts(
            world_id=WORLD, turn_id=UUID(interrupted["turn_id"]))
        assert [e.code for e in trace.observations if e.kind == "failure"] == ["conversation_access_unavailable"]
        followup(interrupted, None)
        return
    if case in ("saving", "saving_choice", "no_save", "edited", "other_card", "other_save"):
        import asyncio
        if case in ("saving", "no_save"):
            # A discussion can still select saved work. Never prepare from that copy.
            payload["origin_work"].pop("scene_saved")
            payload["origin_work"]["work"]["expected_revision"] = 1
        else:
            payload.pop("origin_work")
        payload["pending_scene"] = dict(document_id=str(selected.obj.work_object_id), scene_id="scene:gate", generation=5)
        saved = asyncio.run(_send_saving_card(world_chat, payload, selected, case, calls))
        if case not in ("saving", "saving_choice"):
            assert "unchanged" in saved["assistant_text"] and read(selected).json() is None
            assert send()["turn_id"] == saved["turn_id"]
            assert calls == [("domain",), ("requested_work", "source_scope")]
            payload.pop("pending_scene")
            followup(saved, saved["turn_id"])
            return
        if ambiguous:
            payload.pop("pending_scene")
    else:
        saved = send()
    assert calls == [("domain",), ("requested_work", "source_scope"), ("groups",)] + ([] if case in ("failed", "no_sheets") else [("grounding", "group_0")])
    previous = len(calls)
    if ambiguous:
        assert read(selected).json() is None
        question = saved["user_question"]
        if case == "owner_fault":
            from dataclasses import replace
            from apps.live_control_server.services import conversation_roster_action

            def fail_check(*args):
                raise RuntimeError("private owner failure")

            binding = conversation_roster_action.PREPARE_BINDING
            with monkeypatch.context() as fault:
                fault.setattr(conversation_roster_action, "PREPARE_BINDING", replace(binding, eligible=fail_check))
                saved = followup(saved, saved["turn_id"], "Give me a storm idea.", "Lightning turns the rain red.")
            assert len(calls) == previous
            world_chat.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=Choices())
        if case == "intervening":
            ideas = followup(saved, saved["turn_id"], "Give me two storm ideas.", "1. Red rain. 2. Green lightning.")
            saved = followup(ideas, ideas["turn_id"], "Use the first one.", "Red rain stains the road.")
            assert len(calls) == previous
            world_chat.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=Choices())
        key = str(uuid4())
        payload.update(turn_id=key, client_thread_id=key, message="Brute · saved sheet", origin_work=None,
            surface=({"surface_id": "play", "instance_id": "next"} if case == "session_choice"
                     else {"surface_id": "workspace", "instance_id": "home"}),
            conversation_baseline=dict(expected_active_conversation_id=saved["conversation_id"],
                expected_pointer_revision=world_chat.service.get_world_pointer(WORLD).revision,
                observed_reply_id=saved["turn_id"], question_answer=dict(action="select",
                    question_turn=question["question_turn"], key=question["choices"][0]["key"])))
        if not explicit:
            payload["message"] = "Cancel the preparation" if case == "cancel" else "Use the first sheet, please."
            if case == "split":
                payload["conversation_baseline"]["question_answer"] = dict(action="text", question_turn=saved["turn_id"])
            else:
                payload["conversation_baseline"].pop("question_answer")
            previous += 1
        if case == "bound_loss":
            from apps.live_control_server.services import conversation_opening
            resolve = conversation_opening.resolve_question

            async def remove_after_selection(*args):
                answer = await resolve(*args)
                assert answer.change == "select"
                registrations = conversation_opening.bindings()
                monkeypatch.setattr(conversation_opening, "bindings",
                    lambda: tuple(b for b in registrations if b.capability is not catalog.PREPARE))
                return answer

            monkeypatch.setattr(conversation_opening, "resolve_question", remove_after_selection)
        if case == "owner_fault":
            with monkeypatch.context() as fault:
                fault.setattr(conversation_roster_action, "PREPARE_BINDING", replace(binding, eligible=fail_check))
                denied = world_chat.client.post(TURN_URL, json=payload, headers=PREFER_SAVED)
                assert denied.status_code == 403 and denied.json()["detail"]["code"] == "question_denied"
                assert read(selected).json() is None and len(calls) == previous
        saved = send()
        if not explicit:
            assert calls[-1] == ("answer",)
        assert saved["previous_question"] == question["question_turn"]
    if case in ("answer_loss", "bound_loss"):
        assert saved["status"] == "completed" and "unchanged" in saved["assistant_text"]
        assert "prepared_roster" not in saved and read(selected).json() is None
        assert send()["turn_id"] == saved["turn_id"] and len(calls) == previous
        if case == "bound_loss":
            monkeypatch.setattr(conversation_opening, "resolve_question", resolve)
        followup(saved, saved["turn_id"])
        return
    if case == "edited_reduction":
        assert "remove a combatant you edited" in saved["assistant_text"]
        assert "Combat Tracker" in saved["assistant_text"]
        assert "prepared_roster" not in saved and "user_question" not in saved
        assert read(selected).json() == before
    elif case == "split":
        assert saved["user_question"]["question_turn"] == saved["turn_id"]
        assert read(selected).json() is None
    elif case == "cancel":
        assert "Cancelled" in saved["assistant_text"] and read(selected).json() is None
    elif case in ("failed", "missing", "lost_sheet", "no_sheets", "uncertain_missing", "uncertain_match"):
        assert "unchanged" in saved["assistant_text"] and "prepared_roster" not in saved
        if case == "lost_sheet":
            assert "creature sheets" in saved["assistant_text"]
        if case in ("no_sheets", "uncertain_missing", "uncertain_match"):
            assert ("how many" in saved["assistant_text"]) == (case != "no_sheets")
            assert "user_question" not in saved
            assert "I matched" not in saved["assistant_text"]
            assert ("design" in saved["assistant_text"]) == (case != "uncertain_match")
        if case in ("missing", "no_sheets", "uncertain_missing"):
            assert "Two stronger keepers" in saved["assistant_text"] and "design" in saved["assistant_text"]
        assert read(selected).json() is None
    else:
        receipt = saved["prepared_roster"]
        assert receipt["roster_count"] == 2 and receipt["turn_id"] == saved["turn_id"]
        assert receipt["encounter_id"] == read(selected).json()["encounter"]["encounter_id"]
    replay = send()
    assert replay["turn_id"] == saved["turn_id"]
    if case == "edited_reduction":
        assert replay["assistant_text"] == saved["assistant_text"]
        assert read(selected).json() == before
    outcome = _outcome(world_chat.client, WORLD, key, expected_conversation_id=saved["conversation_id"])
    assert outcome.json()["saved_turn"].get("prepared_roster") == saved.get("prepared_roster")
    assert len(calls) == previous
    if case == "session_choice":
        _check_session_claim(saved["turn_id"])
    if case in ("failed", "lost_sheet"):
        followup(saved, saved["turn_id"])


def _check_session_claim(turn_id):
    """The retained World opening must still prove a transfer after the answer is saved."""
    from psycopg.errors import CheckViolation

    with unit_of_work() as conn:
        row = conn.execute("""SELECT t.surface_id, t.play_context_receipt, t.graph_context_receipt,
                t.graph_context_execution, c.opening#>>'{execution,policy,action,surface_id}'
            FROM agent.turn t JOIN agent.capability_claim c USING (turn_id)
            WHERE t.turn_id=%s""", (turn_id,)).fetchone()
        assert row == ("play", None, None, None, "world")
        # A foreign key may fire before the turn validator on a cross-World UPDATE.
        with pytest.raises(CheckViolation), conn.transaction():
            conn.execute("""SELECT agent.validate_turn_row('UPDATE', t,
                jsonb_populate_record(t, '{"world_id":"another"}'::jsonb))
                FROM agent.turn t WHERE turn_id=%s""", (turn_id,))
        for mutation in (
            "user_text=user_text || '!'",
            "surface_instance_id='another'",
            "attempt=attempt+1",
            "submitted_intent_fingerprint_v2=repeat('a',64)",
            "graph_context_receipt='{}'::jsonb",
            "assistant_text=NULL",
        ):
            with pytest.raises(CheckViolation), conn.transaction():
                conn.execute(f"UPDATE agent.turn SET {mutation} WHERE turn_id=%s", (turn_id,))
        for path in (
            "receipt,schema", "receipt,assembled_input,assembler_version", "receipt,context_receipt_sha256",
            "receipt,source_authority,managed_world_id", "receipt,source_authority,question",
            "receipt,native_query,schema", "receipt,native_query,managed_world_id", "receipt,native_query,question",
            "receipt,work_context,play_basis", "receipt,work_context,world_id",
            "receipt,work_context,surface_id", "receipt,work_context,origin_surface_id",
            "execution,policy,action,surface_id", "execution,policy,action,intent,schema",
            "execution,policy,action,intent,surface_id", "execution,policy,action,intent,surface_instance_id",
            "execution,policy,action,intent,message", "execution,policy,action,intent,world_id",
            "execution,policy,action,intent,working_text", "execution,policy,action,intent,graph_request,focus,kind",
            "execution,policy,action,intent,graph_request,world_id", None,
        ):
            with pytest.raises(CheckViolation) as invalid, conn.transaction():
                if path is None:
                    changed = conn.execute("DELETE FROM agent.capability_claim WHERE turn_id=%s", (turn_id,))
                else:
                    changed = conn.execute("""UPDATE agent.capability_claim SET opening=jsonb_set(
                        opening, %s::text[], '"wrong"'::jsonb) WHERE turn_id=%s""", (path.split(","), turn_id))
                assert changed.rowcount == 1
                conn.execute("UPDATE agent.turn SET assistant_text=assistant_text || '!' WHERE turn_id=%s", (turn_id,))
            assert invalid.value.diag.constraint_name == ("agent_turn_run_transfer_check" if path else
                                                           "agent_turn_graph_completion_check")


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


def test_unavailable_claim_names_each_operation_and_distinguishes_previews():
    from application_state.agent_conversation.surface_action_catalog import CAPABILITIES, unavailable_reply

    replies = {key: unavailable_reply(cap, preview=False) for key, cap in CAPABILITIES.items()}
    assert len(set(replies.values())) == len(CAPABILITIES)
    assert replies["write_document"].startswith("Document creation is unavailable")
    assert replies["edit_document"].startswith("Document editing is unavailable")
    assert replies["undo_document"].startswith("Undoing a document change is unavailable")
    for key, cap in CAPABILITIES.items():
        assert replies[key].endswith("I left your World unchanged.")
        if cap.preview is not None:
            preview = unavailable_reply(cap, preview=True)
            assert preview.startswith("Previewing ") and preview not in replies.values()
            assert preview.endswith("I left your World unchanged.")
