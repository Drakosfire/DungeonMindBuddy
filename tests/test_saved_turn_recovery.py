"""Saved-turn delivery, history and exact recovery over the real APP store."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import psycopg
import pytest
from alembic import command
from fastapi import FastAPI
from fastapi.testclient import TestClient

from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation.types import ConversationCommand, ReopenCommand
from apps.live_control_server.routes import agent, conversation_library
from tests.test_agent_turn_route import FakeRuntime, _payload


TURN_URL = "/api/live/agent/turn"
PREFER_SAVED = {"Prefer": "return=saved-turn"}
PREFER_COMPACT = {**PREFER_SAVED, "X-Buddy-Saved-Discussion": "compact-v1"}


def _conversation_url(world_id):
    return f"/api/live/agent/worlds/{world_id}/conversations"


def _outcome(client, world_id, client_turn_id, *, expected_conversation_id=None):
    params = {"client_turn_id": client_turn_id}
    if expected_conversation_id is not None:
        params["expected_conversation_id"] = str(expected_conversation_id)
    return client.get(f"{_conversation_url(world_id)}/turn-outcome", params=params)


def _status(client, world, key, **extra):
    return client.get(f"{_conversation_url(world)}/turn-outcome",
                      params={"client_turn_id": key, "view": "status", **extra})


def _saved_history(client, world_id, conversation_id):
    response = client.get(
        f"{_conversation_url(world_id)}/{conversation_id}/turns", params={"view": "saved"},
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["schema"] == "dmb_saved_conversation_turns_v1"
    assert result["world_id"] == world_id
    assert result["conversation_id"] == str(conversation_id)
    return result["turns"]


@pytest.fixture
def world_chat(monkeypatch, tmp_path, application_state_dsn):
    world = f"test-saved-turn-{uuid4().hex}"
    token = "synthetic-saved-turn-test-operator-token"
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", token)
    monkeypatch.setattr(agent, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(agent, "_managed_world_root", lambda: tmp_path)
    monkeypatch.setattr(agent, "session_dir", lambda: tmp_path / "sessions")
    monkeypatch.setattr(agent, "get_world_container", lambda world_id: SimpleNamespace(
        world_id=world_id, name="[TEST] Saved Turn Recovery",
    ))
    service = AgentConversationService()
    runtime = FakeRuntime()
    app = FastAPI()
    app.include_router(agent.router, prefix="/api/live")
    app.include_router(conversation_library.router)
    app.state.agent_conversation_service = service
    app.state.agent_turn_runtime = runtime
    client = TestClient(app, client=("127.0.0.1", 54000),
                        headers={"Authorization": f"Bearer {token}"})
    payload = {
        **_payload(),
        "turn_id": f"client-turn-{uuid4().hex}",
        "owner_scope": {"kind": "world", "world_id": world},
        "conversation_baseline": {
            "expected_active_conversation_id": None,
            "expected_pointer_revision": 0,
            "observed_reply_id": None,
        },
    }
    return SimpleNamespace(app=app, client=client, world=world, payload=payload,
                           service=service, runtime=runtime)


def test_authoring_admission_requires_explicit_reply_for_every_principal(world_chat, monkeypatch):
    chat = world_chat
    for method in ("local_operator", "hosted_guest", "hosted_owner"):
        principal = SimpleNamespace(role="gm", subject="fixture", auth_method=method)
        monkeypatch.setattr(agent, "_chat_turn_principal", lambda *_: principal)
        for surface in ("build", "plan", "index", "play"):
            graph = ({"mode": "world", "world_id": chat.world, "campaign_id": None, "revision_pin": None,
                      "focus": {"kind": "none", "campaign_id": None, "session_id": None}}
                     if surface == "play" else chat.payload["graph_request"])
            for baseline in (None, {"expected_active_conversation_id": None, "expected_pointer_revision": 0}):
                response = chat.client.post(TURN_URL, json={
                    **chat.payload, "conversation_baseline": baseline, "graph_request": graph,
                    "surface": {"surface_id": surface, "instance_id": "test"},
                })
                assert response.status_code == 422, response.text[:200]
                assert response.json()["detail"]["code"] == "conversation_baseline_required"
    assert not chat.runtime.invocations and chat.service.get_active_conversation(chat.world) is None


def test_duplicate_replays_winner_after_switch_between_reconciliation_and_admission(world_chat, monkeypatch):
    chat = world_chat
    reconcile = chat.service.reconcile_turn
    winner = []

    def race(*args, **kwargs):
        found = reconcile(*args, **kwargs)
        assert found is None
        monkeypatch.setattr(chat.service, "reconcile_turn", reconcile)
        first = chat.client.post(TURN_URL, json=chat.payload, headers=PREFER_SAVED)
        assert first.status_code == 200, first.text[:200]
        winner.append(first.json())
        pointer = chat.service.get_world_pointer(chat.world)
        chat.service.new_conversation(ConversationCommand(
            world_id=chat.world, command_id=uuid4(), expected_pointer_revision=pointer.revision,
            expected_active_conversation_id=pointer.active_conversation_id))
        return found

    monkeypatch.setattr(chat.service, "reconcile_turn", race)
    duplicate = chat.client.post(TURN_URL, json=chat.payload, headers=PREFER_SAVED)
    assert duplicate.status_code == 200, duplicate.text[:200]
    assert winner[0]["saved_turn"] == duplicate.json()["saved_turn"]
    assert len(chat.runtime.invocations) == 1
    assert not chat.service.list_turns(chat.world, chat.service.get_world_pointer(chat.world).active_conversation_id)


def test_selection_proves_only_the_active_unused_first_send_reservation(world_chat):
    from application_state.agent_conversation.types import ConversationBaseline

    chat = world_chat
    key = chat.payload["turn_id"]
    baseline = ConversationBaseline.model_validate(chat.payload["conversation_baseline"])
    url = f"{_conversation_url(chat.world)}/active/messages?view=selection"

    def selection(turn):
        result = chat.client.get(url + "&first_turn_id=" + turn)
        assert result.status_code == 200, result.text
        assert result.headers["cache-control"] == "no-store"
        return result.json()

    assert selection(key)["active_conversation_id"] is None
    for invalid in ("", "x&first_turn_id=y", "a" * 129, "%20"):
        assert chat.client.get(url + "&first_turn_id=" + invalid).status_code == 422
    assert chat.client.get(url.split("?")[0] + "?first_turn_id=x").status_code == 422
    # Lose the process after the new-thread receipt commits, before accepting a turn.
    created = chat.service.new_conversation(baseline.first_send_command(chat.world, key))
    assert _outcome(chat.client, chat.world, key).json() == {"status": "unseen"}
    current = chat.client.get(url).json()
    assert current["active_conversation_id"] == str(created.conversation_id)
    assert current["pointer_revision"] == 1
    assert "reserved_by" not in current
    assert selection(str(uuid4())) == current
    assert selection(key) == {**current, "reserved_by": key}
    assert chat.runtime.invocations == []
    assert not chat.service.list_turns(chat.world, created.conversation_id)

    next_message = {**chat.payload, "turn_id": str(uuid4()), "message": "What about the crossing?",
                    "conversation_baseline": {"expected_active_conversation_id": str(created.conversation_id),
                                              "expected_pointer_revision": 1, "observed_reply_id": None}}
    result = chat.client.post(TURN_URL, json=next_message, headers=PREFER_SAVED)
    assert result.status_code == 200, result.text
    assert result.json()["saved_turn"]["conversation_id"] == str(created.conversation_id)
    assert "reserved_by" not in selection(key)
    assert len(chat.runtime.invocations) == 1


def test_lost_first_acknowledgement_recovers_exact_saved_turn_after_pointer_switch(world_chat):
    chat = world_chat
    key = chat.payload["turn_id"]
    assert chat.service.get_active_conversation(chat.world) is None
    unseen = _outcome(chat.client, chat.world, key)
    assert unseen.status_code == 200, unseen.text
    assert unseen.json()["status"] == "unseen"
    assert chat.service.get_active_conversation(chat.world) is None

    # Ignore the entire POST response to simulate a lost acknowledgement.
    chat.client.post(TURN_URL, json=chat.payload, headers=PREFER_SAVED)
    original = chat.service.get_world_pointer(chat.world)
    later = chat.service.new_conversation(ConversationCommand(
        world_id=chat.world, command_id=uuid4(),
        expected_pointer_revision=original.revision,
        expected_active_conversation_id=original.active_conversation_id,
    ))
    found = _outcome(chat.client, chat.world, f"  {key}  ")
    assert found.status_code == 200, found.text
    assert found.json()["status"] == "found"
    saved = found.json()["saved_turn"]
    assert saved["schema"] == "dmb_saved_turn_v1"
    assert saved["status"] == "completed"
    assert saved["world_id"] == chat.world
    assert saved["conversation_id"] == str(original.active_conversation_id)
    assert saved["client_turn_id"] == key
    assert saved["client_thread_id"] == chat.payload["client_thread_id"]
    assert saved["user_text"] == chat.payload["message"]
    assert saved["assistant_text"] == "A simple answer."
    assert _saved_history(chat.client, chat.world, original.active_conversation_id) == [saved]

    mismatch = _outcome(chat.client, chat.world, key,
                        expected_conversation_id=later.conversation_id)
    assert mismatch.status_code == 409, mismatch.text
    assert "A simple answer." not in mismatch.text
    assert _status(chat.client, chat.world, key, expected_conversation_id=later.conversation_id).status_code == 409
    status = _status(chat.client, chat.world, key)
    assert status.headers["Cache-Control"] == "no-store"
    assert status.json() == {
        "status": "completed", "revision": saved["revision"], "client_turn_id": key,
        "world_id": chat.world, "turn_id": saved["turn_id"], "conversation_id": saved["conversation_id"],
        "surface_id": "index", "surface_instance_id": "index-home", "graph_write": False,
    }
    assert _status(chat.client, chat.world, "missing").json() == {"status": "unseen"}
    assert chat.service.get_world_pointer(chat.world).active_conversation_id == later.conversation_id
    assert chat.service.list_turns(chat.world, later.conversation_id) == []

    changed_baseline = chat.client.post(TURN_URL, headers=PREFER_SAVED, json={
        **chat.payload,
        "conversation_baseline": {
            "expected_active_conversation_id": str(later.conversation_id),
            "observed_reply_id": None, "expected_pointer_revision": later.pointer_revision,
        },
    })
    assert changed_baseline.status_code == 409, changed_baseline.text
    assert changed_baseline.json()["detail"]["code"] == "turn_idempotency_conflict"

    replay = chat.client.post(TURN_URL, json=chat.payload, headers=PREFER_SAVED)
    assert replay.status_code == 200, replay.text
    assert replay.json()["saved_turn"] == saved
    ordinary = chat.client.post(TURN_URL, json=chat.payload)
    assert ordinary.status_code == 200, ordinary.text
    assert "saved_turn" not in ordinary.json()

    # Reopening restores the same conversation ID but advances its pointer revision.
    reopened = chat.service.reopen_conversation(ReopenCommand(
        world_id=chat.world, command_id=uuid4(), conversation_id=original.active_conversation_id,
        expected_active_conversation_id=later.conversation_id,
        expected_pointer_revision=later.pointer_revision,
    ))
    assert reopened.active_conversation_id == original.active_conversation_id
    stale_key = "first-send-on-stale-pointer"
    stale = chat.client.post(TURN_URL, headers=PREFER_SAVED, json={
        **chat.payload,
        "turn_id": stale_key,
        "conversation_baseline": {
            "expected_active_conversation_id": str(original.active_conversation_id),
            "observed_reply_id": None, "expected_pointer_revision": original.revision,
        },
    })
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "conversation_changed"
    stale_outcome = _outcome(chat.client, chat.world, stale_key)
    assert stale_outcome.status_code == 200, stale_outcome.text
    assert stale_outcome.json()["status"] == "unseen"
    assert _saved_history(chat.client, chat.world, original.active_conversation_id) == [saved]
    assert len(chat.runtime.invocations) == 1


def test_first_send_race_never_silently_redirects_a_second_tab(world_chat, monkeypatch):
    from threading import Barrier

    chat = world_chat
    start = Barrier(2, timeout=15)
    reserve = chat.service.new_conversation

    def together(command):
        start.wait()
        return reserve(command)

    monkeypatch.setattr(chat.service, "new_conversation", together)
    messages = [chat.payload, {**chat.payload, "turn_id": str(uuid4()), "message": "What about the alley?"}]
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda data: chat.client.post(TURN_URL, json=data, headers=PREFER_SAVED), messages))
    assert sorted(r.status_code for r in results) == [200, 409], [r.text[:300] for r in results]
    winner = next(r.json()["saved_turn"] for r in results if r.status_code == 200)
    loser = next(data for data, r in zip(messages, results) if r.status_code == 409)
    conflict = next(r.json()["detail"] for r in results if r.status_code == 409)
    assert conflict["code"] == "conversation_changed"
    assert "refresh" not in conflict["message"].lower()
    assert _outcome(chat.client, chat.world, loser["turn_id"]).json() == {"status": "unseen"}
    assert _saved_history(chat.client, chat.world, winner["conversation_id"]) == [winner]
    assert len(chat.runtime.invocations) == 1


def test_distinct_sends_while_running_keep_admission_order_on_late_completion(world_chat, monkeypatch):
    chat = world_chat
    entered, release = Event(), Event()
    run = chat.runtime.run

    def hold_first(invocation):
        if not entered.is_set():
            entered.set()
            assert release.wait(timeout=15)
        return run(invocation)

    monkeypatch.setattr(chat.runtime, "run", hold_first)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(chat.client.post, TURN_URL, json=chat.payload, headers=PREFER_SAVED)
        try:
            assert entered.wait(timeout=15)
            pointer = chat.service.get_world_pointer(chat.world)
            scope = {"expected_active_conversation_id": str(pointer.active_conversation_id),
                     "expected_pointer_revision": pointer.revision, "observed_reply_id": None}
            correction = {**chat.payload, "turn_id": str(uuid4()), "conversation_baseline": scope,
                          "message": "Correction. The water rises only when the players choose."}
            second = chat.client.post(TURN_URL, json=correction, headers=PREFER_SAVED)
            assert second.status_code == 200, second.text
            repeated = {**correction, "turn_id": str(uuid4())}
            third = chat.client.post(TURN_URL, json=repeated, headers=PREFER_SAVED)
            assert third.status_code == 200, third.text
            assert _status(chat.client, chat.world, chat.payload["turn_id"]).json()["status"] == "running"
        finally:
            release.set()
        first = pending.result(timeout=15)
    assert first.status_code == 200, first.text
    rows = _saved_history(chat.client, chat.world, pointer.active_conversation_id)
    assert [r["client_turn_id"] for r in rows] == [chat.payload["turn_id"], correction["turn_id"], repeated["turn_id"]]
    assert [r["sequence"] for r in rows] == [1, 2, 3]
    assert all(r["status"] == "completed" for r in rows)
    assert len({r["turn_id"] for r in rows}) == 3
    for data, saved in zip((chat.payload, correction, repeated), rows):
        assert _outcome(chat.client, chat.world, data["turn_id"]).json()["saved_turn"] == saved
    replay = chat.client.post(TURN_URL, json=correction, headers=PREFER_SAVED)
    assert replay.json()["saved_turn"] == rows[1]
    assert len(chat.runtime.invocations) == 3


def test_concurrent_same_key_and_changed_intent_keep_one_saved_turn(world_chat, monkeypatch, application_state_dsn):
    chat = world_chat
    entered = Event()
    release = Event()
    runtime_run = chat.runtime.run

    def hold_provider(invocation):
        entered.set()
        assert release.wait(timeout=15)
        return runtime_run(invocation)

    monkeypatch.setattr(chat.runtime, "run", hold_provider)
    with ThreadPoolExecutor(max_workers=1) as pool:
        original = pool.submit(chat.client.post, TURN_URL, json=chat.payload, headers=PREFER_SAVED)
        try:
            assert entered.wait(timeout=15), "Initial send did not reach the fake provider"
            pending = _outcome(chat.client, chat.world, chat.payload["turn_id"])
            assert pending.status_code == 200, pending.text
            assert pending.json()["status"] == "found"
            assert pending.json()["saved_turn"]["status"] == "running"
            with monkeypatch.context() as patch:
                patch.setattr(conversation_library.library, "_project_saved_turns",
                              lambda *_: pytest.fail("status reconstructed full receipt"))
                assert _status(chat.client, chat.world, chat.payload["turn_id"]).json()["status"] == "running"
            with psycopg.connect(application_state_dsn) as holder:
                holder.execute("SELECT turn_id FROM agent.turn WHERE turn_id=%s FOR UPDATE",
                               (pending.json()["saved_turn"]["turn_id"],))
                busy = _status(chat.client, chat.world, chat.payload["turn_id"])
                assert busy.status_code == 409 and "changing" in busy.text
            duplicate = chat.client.post(TURN_URL, json=chat.payload, headers=PREFER_SAVED)
            assert duplicate.status_code == 409, duplicate.text
            changed = chat.client.post(TURN_URL, json={**chat.payload, "message": "A different question."},
                                       headers=PREFER_SAVED)
            assert changed.status_code == 409, changed.text
            assert changed.json()["detail"]["code"] == "turn_idempotency_conflict"
        finally:
            release.set()
        first = original.result(timeout=15)

    assert first.status_code == 200, first.text
    saved = first.json()["saved_turn"]
    assert saved["turn_id"] == pending.json()["saved_turn"]["turn_id"]
    assert _saved_history(chat.client, chat.world, saved["conversation_id"]) == [saved]
    assert len(chat.runtime.invocations) == 1


def test_outcome_checks_current_world_access_and_does_not_cross_worlds(world_chat, monkeypatch):
    from apps.live_control_server.services import hosted_native_graph_access as access

    chat = world_chat
    response = chat.client.post(TURN_URL, json=chat.payload, headers=PREFER_SAVED)
    assert response.status_code == 200, response.text
    saved = response.json()["saved_turn"]
    key = chat.payload["turn_id"]
    other_world = f"test-saved-turn-{uuid4().hex}"
    elsewhere = _outcome(chat.client, other_world, key,
                         expected_conversation_id=saved["conversation_id"])
    assert elsewhere.status_code == 200, elsewhere.text
    assert elsewhere.json()["status"] == "unseen"
    assert "A simple answer." not in elsewhere.text

    # Simulate a previously admitted request, then exercise the current-owner check.
    owner = "current-world-owner"
    monkeypatch.setattr(access.hosted_auth, "deployment_environment",
                        lambda: access.hosted_auth.PRODUCTION_ENVIRONMENT)
    monkeypatch.setattr(access, "_hosted_subject", lambda request: owner)
    monkeypatch.setattr(access.hosted_auth, "authorize_world_access", lambda *args, **kwargs: frozenset())
    monkeypatch.setattr(access.hosted_auth, "hosted_world_access", lambda: None)
    owners = {chat.world: owner}
    monkeypatch.setattr(access.catalog, "get_world_owner", owners.get)

    hosted_app = FastAPI()

    @hosted_app.middleware("http")
    async def authenticated_world_scope(request, call_next):
        request.state.hosted_conversation_world = chat.world
        return await call_next(request)

    hosted_app.include_router(agent.router, prefix="/api/live")
    hosted_app.include_router(conversation_library.router)
    hosted_app.state.agent_conversation_service = chat.service
    hosted = TestClient(hosted_app)
    readable = _outcome(hosted, chat.world, key)
    assert readable.status_code == 200, readable.text
    assert readable.json()["saved_turn"] == saved

    wrong_world = _outcome(hosted, other_world, key)
    assert wrong_world.status_code == 403, wrong_world.text
    assert _status(hosted, other_world, key).status_code == 403
    owners[chat.world] = "new-world-owner"
    assert _status(hosted, chat.world, key).status_code == 403
    revoked = _outcome(hosted, chat.world, key)
    assert revoked.status_code == 403, revoked.text
    assert "A simple answer." not in revoked.text
    assert len(chat.runtime.invocations) == 1


def test_historical_turn_preserves_fingerprint_and_reads_without_raw_client_id(
    world_chat, application_state_database,
):
    from application_state.agent_conversation.types import world_turn_key
    from application_state.authority import _fingerprint_table
    from application_state.cli import alembic_config
    from tests.application_state.database_fixture import empty_app_state
    from tests.test_agent_conversation_world_retry import _insert_v10_turns

    chat = world_chat
    key = "saved-before-raw-client-id"
    with empty_app_state(application_state_database) as dsn:
        command.upgrade(alembic_config(), "20261001_0010")
        (conversation_id, turn_id), = _insert_v10_turns(
            dsn, world_id=chat.world, keys=[world_turn_key(chat.world, key)],
            user_texts=["A historically saved question."],
        )
        command.upgrade(alembic_config(), "20261205_0227")

        def turn_fingerprint():
            with psycopg.connect(dsn) as conn:
                return _fingerprint_table(conn, "agent.turn", "agent.turn", "turn_id")

        old = turn_fingerprint()
        assert old.row_count == 1
        command.upgrade(alembic_config(), "head")
        assert turn_fingerprint() == old

        saved, = _saved_history(chat.client, chat.world, conversation_id)
        assert saved["client_turn_id"] is None
        assert "client_thread_id" not in saved
        assert saved["turn_id"] == str(turn_id)
        assert saved["user_text"] == "A historically saved question."
        assert saved["failure_code"] == "legacy_unanswered"
        assert saved["provenance"]["primary_work"]["object_id"] == "plan:main"
        exact = _outcome(chat.client, chat.world, key)
        assert exact.status_code == 200, exact.text
        assert exact.json()["saved_turn"] == saved
        assert chat.runtime.invocations == []


def test_saved_history_and_outcome_preserve_physical_retry_lineage(world_chat, application_state_dsn):
    from application_state.agent_conversation import retry
    from application_state.agent_conversation.types import TurnFailure, TurnResult, TurnSubmission, world_turn_key
    from tests.application_state.test_agent_conversation_service import _provenance, _ref, _submitted_intent
    from tests.test_agent_conversation_world_retry import _new_conversation

    chat = world_chat
    service, world = chat.service, chat.world
    conversation = _new_conversation(service, world).conversation_id
    def accept(key=None):
        message = "Question"
        return service.accept_turn(TurnSubmission(
            world_id=world, conversation_id=conversation,
            idempotency_key=world_turn_key(world, key) if key else uuid4(), client_turn_id=key,
            expected_conversation_revision=service.get_conversation(world, conversation).revision,
            user_text=message, submitted_intent_v1=_submitted_intent(world, message, surface_id="build"),
            provenance=_provenance(world).model_copy(update={
                "surface_id": "build", "primary_work": _ref("build", "page", "r1"),
            }),
        ))

    parent = accept()
    running = service.begin_turn(world, conversation, parent.turn_id, expected_revision=parent.revision)
    parent = service.fail_turn(TurnFailure(
        world_id=world, conversation_id=conversation, turn_id=parent.turn_id,
        expected_revision=running.revision, failure_code="synthetic_before_dispatch",
    ), interrupted=True)
    key = "physical-retry-client-turn"
    child = accept(key)
    with psycopg.connect(application_state_dsn) as conn:
        retry.retain_edge(conn, child, (parent, None))
    running = service.begin_turn(world, conversation, child.turn_id, expected_revision=child.revision)
    service.complete_turn(TurnResult(
        world_id=world, conversation_id=conversation, turn_id=child.turn_id,
        expected_revision=running.revision, assistant_text="The retried reply.",
    ))

    original, saved_child = _saved_history(chat.client, world, conversation)
    assert original["turn_id"] == str(parent.turn_id)
    assert original["status"] == "interrupted"
    assert original["retry_lineage"] == {
        "root_id": original["turn_id"], "predecessor_id": None,
        "successor_id": str(child.turn_id), "ordinal": 0,
    }
    assert saved_child["turn_id"] == str(child.turn_id)
    assert saved_child["status"] == "completed"
    assert saved_child["retry_lineage"] == {
        "root_id": original["turn_id"], "predecessor_id": original["turn_id"],
        "successor_id": None, "ordinal": 1,
    }
    assert saved_child["client_turn_id"] == key
    exact = _outcome(chat.client, world, key)
    assert exact.status_code == 200, exact.text
    assert exact.json()["saved_turn"] == saved_child
    assert chat.runtime.invocations == []


def test_saved_turn_outcome_is_registered_as_a_hosted_world_read():
    from apps.live_control_server.main import HOSTED_WORLD_SCOPE_RESOLVERS
    from apps.live_control_server.services.hosted_native_graph_access import resolve_hosted_conversation_world

    url = "/api/live/agent/worlds/{world_id}/conversations/turn-outcome"
    assert HOSTED_WORLD_SCOPE_RESOLVERS[("GET", url)] is resolve_hosted_conversation_world


def test_saved_reply_reuses_session_with_fresh_checked_snapshot(world_chat, monkeypatch):
    from application_state.agent_conversation import library, repository

    read = library.read_saved_outcome
    lookup = repository.get_turn_by_world_key
    check = library.assert_connection_at_head
    observed = []

    def observe(*args, **kwargs):
        with library._turn_write() as session:
            previous = session.execute("SELECT txid_current()").fetchone()[0]

        def checked(conn):
            check(conn)
            observed.append(conn)

        def lookup_saved(conn, *params, **options):
            assert observed == [session] and conn is session
            assert conn.execute("SHOW transaction_isolation").fetchone()[0] == "repeatable read"
            assert conn.execute("SHOW transaction_read_only").fetchone()[0] == "on"
            assert conn.execute("SELECT txid_current()").fetchone()[0] != previous
            return lookup(conn, *params, **options)

        with monkeypatch.context() as scoped:
            scoped.setattr(library, "assert_connection_at_head", checked)
            scoped.setattr(repository, "get_turn_by_world_key", lookup_saved)
            saved = read(*args, **kwargs)
        assert session.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
        return saved

    monkeypatch.setattr(library, "read_saved_outcome", observe)
    response = world_chat.client.post(TURN_URL, json=world_chat.payload, headers=PREFER_COMPACT)
    assert response.status_code == 200, response.text
    assert response.json()["saved_turn"]["assistant_text"] == "A simple answer."
    assert len(observed) == 1


def test_compact_saved_discussion_mismatch_recovers_by_original_key(world_chat, monkeypatch):
    from application_state.agent_conversation import library

    chat = world_chat
    read = library.read_saved_outcome

    def changed_projection(*args, **kwargs):
        saved = read(*args, **kwargs)
        return {**saved, "assistant_text": "A different saved answer."}

    with monkeypatch.context() as scoped:
        scoped.setattr(library, "read_saved_outcome", changed_projection)
        denied = chat.client.post(TURN_URL, json=chat.payload, headers=PREFER_COMPACT)

    assert denied.status_code == 409
    assert denied.json() == {"detail": {
        "code": "saved_discussion_mismatch",
        "message": "The response differs from the saved answer. Check the original turn.",
    }}
    recovered = _outcome(chat.client, chat.world, chat.payload["turn_id"])
    assert recovered.status_code == 200
    assert recovered.json()["saved_turn"]["assistant_text"] == "A simple answer."
    assert len(chat.runtime.invocations) == 1


@pytest.mark.parametrize("surface", ["build", "plan", "play"])
@pytest.mark.parametrize("compact", [False, True])
def test_saved_turn_projection_matches_terminal_and_history_across_surfaces(
    world_chat, monkeypatch, surface, compact,
):
    from apps.live_control_server.services import world_container_registry
    from tests.test_agent_conversation_world_retry import _new_conversation
    from tests.test_agent_turn_route import _persisted_world_play_fixture, _play_payload_for_record
    from tests.test_rules_only_parent import RulesOnlyProvider

    chat = world_chat
    conversation = _new_conversation(chat.service, chat.world)
    baseline = {
        "expected_active_conversation_id": str(conversation.conversation_id),
        "observed_reply_id": None, "expected_pointer_revision": conversation.pointer_revision,
    }
    payload = {
        **chat.payload,
        "surface": {"surface_id": surface, "instance_id": f"{surface}-main"},
        "conversation_baseline": baseline,
    }
    runtime = chat.runtime
    if surface in {"plan", "play"}:
        runtime = RulesOnlyProvider("unused")
        chat.app.state.agent_turn_runtime = runtime
        run, committed, _ = _persisted_world_play_fixture(chat.world)
        monkeypatch.setattr(world_container_registry, "get_world_container", agent.get_world_container)
        if surface == "play":
            payload = _play_payload_for_record(
                run, owner_scope=chat.payload["owner_scope"], turn_id=chat.payload["turn_id"],
                conversation_baseline=baseline,
            )
        else:
            payload["primary_work"] = {
                "kind": "plan",
                "object_id": committed["document_id"],
                "expected_revision": committed["object_revision"],
                "expected_revision_n": committed["revision_n"],
                "expected_content_sha256": committed["content_sha256"],
            }
            payload["client_work_state"] = "saved_clean"

    terminal = chat.client.post(TURN_URL, json=payload, headers=PREFER_COMPACT if compact else PREFER_SAVED)
    assert terminal.status_code == 200, terminal.text
    response = terminal.json()
    saved = response["saved_turn"]
    if compact:
        assert response["schema"] == "dmb_saved_discussion_terminal_v1"
        assert set(response) == {
            "schema", "turn_id", "client_thread_id", "surface", "owner_scope", "conversation", "saved_turn",
        }
        assert response["turn_id"] == payload["turn_id"]
        assert response["client_thread_id"] == payload["client_thread_id"]
        assert response["conversation"] == {"conversation_id": str(conversation.conversation_id)}
    else:
        assert response["answer"]["text"] == saved["assistant_text"]
    assert saved["provenance"]["surface_id"] == surface
    assert saved["conversation_id"] == str(conversation.conversation_id)
    assert _saved_history(chat.client, chat.world, saved["conversation_id"]) == [saved]
    outcome = _outcome(chat.client, chat.world, payload["turn_id"])
    assert outcome.status_code == 200, outcome.text
    assert outcome.json()["saved_turn"] == saved
    if surface == "play":
        play_context, = [item["value"] for item in saved["attachments"] if item["kind"] == "play_context"]
        assert play_context["beat_id"] == "beat:hold-the-gate"
        # A Run answer must use the registered question. A stale choice
        # cannot become ordinary discussion, and an offline Run cannot vote.
        reply = {**payload, "turn_id": str(uuid4()), "conversation_baseline": {
            **baseline, "observed_reply_id": saved["turn_id"],
            "question_answer": {"action": "cancel", "question_turn": saved["turn_id"]}}}
        denied = chat.client.post(TURN_URL, json={**reply, "graph_request": {"mode": "none"}})
        assert denied.status_code == 403, denied.text[:300]
        reply["graph_request"] = {"mode": "world", "world_id": chat.world, "campaign_id": None,
                                  "revision_pin": None, "focus": {"kind": "none", "session_id": None, "campaign_id": None}}
        with monkeypatch.context() as identity:
            principal = SimpleNamespace(role="gm", subject="fixture", auth_method="hosted_guest")
            identity.setattr(agent, "_chat_turn_principal", lambda *_: principal)
            assert chat.client.post(TURN_URL, json=reply).status_code == 403
            principal.auth_method = "hosted_owner"
            rejected = chat.client.post(TURN_URL, json=reply)
        assert rejected.status_code == 409, rejected.text[:300]
        assert rejected.json()["detail"]["code"] == "question_answer_stale"
        assert _saved_history(chat.client, chat.world, saved["conversation_id"]) == [saved]
    # Ordinary Send must not drift to the newly active conversation, even
    # when the original Run edition, Build page or Plan is still current.
    _new_conversation(chat.service, chat.world)
    stale = chat.client.post(TURN_URL, json={**payload, "turn_id": str(uuid4())})
    assert stale.status_code == 409, stale.text[:300]
    assert stale.json()["detail"]["code"] == "conversation_changed"
    assert _saved_history(chat.client, chat.world, saved["conversation_id"]) == [saved]
    assert len(runtime.invocations) == 1


@pytest.mark.parametrize("selected,message", [
    ("graph_add", "Create a person named Witness and connect it to Tower as located in."),
    ("graph_create_and_connect", "Create Corvin Vale without any connections"),
])
def test_wrong_creation_shape_clarifies_once_and_keeps_chat_open(world_chat, monkeypatch, selected, message):
    import json
    from apps.live_control_server.services import conversation_graph_write as commands
    from apps.live_control_server.services.play_jev_harness import WorldPiRuntime
    from tests.test_pi_graph_connect import Wire, mock_creation_writer, sibling_arguments
    from tests.test_plan_jev_writer import WriterWire

    chat = world_chat
    key = str(uuid4())
    payload = {
        **chat.payload, "turn_id": key, "client_thread_id": key, "message": message,
        "surface": {"surface_id": "build", "instance_id": key}, "client_work_state": "none",
        "graph_request": {"mode": "world", "world_id": chat.world, "campaign_id": None, "revision_pin": None,
                          "focus": {"kind": "none", "session_id": None, "campaign_id": None}},
    }
    monkeypatch.setattr(agent, "_chat_turn_principal", lambda *_: SimpleNamespace(
        role="gm", subject="fixture", auth_method="hosted_owner"))
    def forbidden(*args, **kwargs):
        pytest.fail("No legacy command, substitute tool or Graph action is authorized")
    monkeypatch.setattr(commands, "command_for_turn", forbidden)
    # Reconciliation may read the journal before the selected writer binds
    # arguments. A mismatched shape must stop before any candidate or save.
    monkeypatch.setattr(commands.explorer, "operation", lambda *a, **kw: {"status": "not_found"})
    monkeypatch.setattr(commands.explorer, "action_candidates", forbidden)
    monkeypatch.setattr(commands.pi_graph_connect, "_add_offer", forbidden)
    extractions = []

    def arguments(state):
        extractions.append(state["request"])
        if selected == "graph_add":
            return dict(name="Witness", kind="person", requires_other_work=True)
        return sibling_arguments(complete=False, existing=None, predicate=None, new_object_end=None)

    mock_creation_writer(monkeypatch, arguments)
    wire = Wire(opening=selected)
    chat.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=wire, decision_api_key="synthetic")
    for _ in range(2):
        response = chat.client.post(TURN_URL, json=payload, headers=PREFER_SAVED)
        assert response.status_code == 200, response.text[:300]
        saved = response.json()["saved_turn"]
        assert saved == _outcome(chat.client, chat.world, key).json()["saved_turn"]
        assert saved["assistant_text"].endswith("? Nothing changed.")
        assert saved["provenance"]["capability_reply"] and not saved.get("graph_write_receipt")
        assert wire.calls == 2 and extractions == [message]

    pointer = chat.service.get_world_pointer(chat.world)
    conversation = pointer.active_conversation_id
    first, = chat.service.list_turns(chat.world, conversation)
    assert chat.service.effect_owner(chat.world, first.turn_id).capability == selected
    idea = "The ferryman trades in secrets."
    writer = WriterWire(SimpleNamespace(world_id=chat.world, turn=first), json.dumps(dict(
        schema="dmb_surface_evidence_answer_v8", limitations=[], requested_detail_gaps=[],
        answer_segments=[dict(kind="proposal", label="invented_idea", text=idea)])), phase="final_answer")
    wire.opening = "discuss"
    chat.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=wire, decision_api_key="synthetic",
        writer_transport=writer, writer_api_key="synthetic")
    next_key = str(uuid4())
    followup = dict(payload, turn_id=next_key, client_thread_id=next_key, message="Imagine a ferryman.",
        conversation_baseline=dict(expected_pointer_revision=pointer.revision,
            expected_active_conversation_id=str(conversation), observed_reply_id=str(first.turn_id)))
    response = chat.client.post(TURN_URL, json=followup, headers=PREFER_SAVED)
    assert response.status_code == 200, response.text[:300]
    previous, latest = chat.service.list_turns(chat.world, conversation)
    assert previous.turn_id == first.turn_id and latest.assistant_text == idea
    assert not latest.provenance.owner_reply and wire.calls == 4 and len(writer.calls) == 1
    assert extractions == [message]


@pytest.mark.parametrize("surface", ["build", "plan", "index"])
def test_graphless_prose_cannot_grant_graph_write(world_chat, monkeypatch, surface):
    from apps.live_control_server.services import conversation_graph_write as commands

    chat = world_chat
    key = str(uuid4())
    monkeypatch.setattr(agent, "_chat_turn_principal", lambda *_: SimpleNamespace(
        role="gm", subject="fixture", auth_method="hosted_owner"))
    for name in ("command_for_turn", "execute"):
        monkeypatch.setattr(commands, name, lambda *_a, **_kw: pytest.fail("graphless Graph command"))
    payload = {**chat.payload, "turn_id": key, "client_thread_id": key,
               "surface": {"surface_id": surface, "instance_id": key},
               "graph_request": {"mode": "none"},
               "message": "Create a person named Witness and connect it to Tower as located in."}
    response = chat.client.post(TURN_URL, json=payload)
    assert response.status_code == 200, response.text[:300]
    saved = _outcome(chat.client, chat.world, key).json()["saved_turn"]
    assert saved["status"] == "completed"
    assert not saved["provenance"].get("direct_graph_write")
    assert not saved.get("graph_write_receipt")


def _legacy_graph_interruption(chat, original):
    # Seed the old v1 journal directly. No fresh Send can create it today.
    from apps.live_control_server.services import agent_turn_service as service
    from application_state.agent_conversation.types import TurnFailure

    request = service.AgentTurnRequest.model_validate(original)
    turn = service._accept_world_turn(
        chat.service, request, world_id=chat.world,
        provenance=service._conversation_provenance(
            request, world_id=chat.world, work=None, playable_target=None,
        ).model_copy(update={"direct_graph_write": True}),
        submitted_intent=service._submitted_turn_intent(request, world_id=chat.world),
    )
    claimed = chat.service.claim_turn(chat.world, turn.conversation_id, turn.turn_id,
                                      expected_revision=turn.revision, lease_seconds=120).turn
    chat.service.fail_turn(TurnFailure(
        world_id=chat.world, conversation_id=turn.conversation_id, turn_id=turn.turn_id,
        expected_revision=claimed.revision, failure_code="conversation_graph_write_unverified",
    ))
    return str(turn.turn_id)


@pytest.mark.parametrize("surface", ["build", "plan", "index"])
@pytest.mark.parametrize("interrupted", [False, True, "legacy"])
def test_world_command_delivery_without_work(world_chat, monkeypatch, surface, interrupted, application_state_dsn):
    import json
    from apps.live_control_server.services import conversation_graph_write as commands

    chat = world_chat
    key = str(uuid4())
    payload = {
        **chat.payload, "turn_id": key, "client_thread_id": key,
        "surface": {"surface_id": surface, "instance_id": key},
        "client_work_state": "new_unsaved",
        "graph_request": {"mode": "world", "world_id": chat.world, "campaign_id": None,
                          "revision_pin": None, "focus": {"kind": "none", "session_id": None, "campaign_id": None}},
        "working_text": {"title":"My Draft","text":"Untrusted", "selection":"", "truncated":False},
        "message": "Create a person named Witness and connect it to Tower as located in.",
    }
    if surface == "index":
        payload.update(client_work_state="none", working_text=None)
    writes = []
    import psycopg
    import asyncio
    from tests.test_pi_graph_connect import Wire, mock_creation_writer, sibling_arguments
    from apps.live_control_server.services.play_jev_harness import WorldPiRuntime
    from apps.live_control_server.services.pi_graph_connect import GraphAction, resolve_connected

    extractions = []

    def arguments(state):
        extractions.append(state["request"])
        return sibling_arguments(name="Witness", existing="Tower", predicate="located_in")

    mock_creation_writer(monkeypatch, arguments)
    wire = Wire("graph_create_and_connect")
    chat.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=wire, decision_api_key="synthetic")

    def execute(command, *, principal, world_id, turn_id, **context):
        assert world_id == chat.world
        assert interrupted != "legacy", "recovery must only inspect"
        assert wire.calls == 2 and command.dispatch.capability == command.tool
        assert command.needs_arguments and command.message == payload["message"]
        action = GraphAction({}, None, commands._identity(world_id, turn_id), principal,
                             context["renew"], context["trace"], context["calls"],
                             context["transport"], context["observe"])
        command = asyncio.run(resolve_connected(action, command))
        assert (command.name, command.existing, command.predicate) == ("Witness", "Tower", "located_in")
        # Model the owner's journal transaction. Worker loss tests use the real store.
        with psycopg.connect(application_state_dsn) as conn:
            command.dispatch.authorize(conn, world_id, principal.subject)
            conn.execute("INSERT INTO agent.turn_graph_write (turn_id, root_turn_id) VALUES (%s, %s)",
                         (turn_id, turn_id))
        writes.append(turn_id)
        if interrupted and len(writes) == 1:
            raise commands.GraphWriteUnverified("Commit reply interrupted")
        return commands.CommittedGraphWrite("Saved Witness.", commands.ConversationGraphWriteReceipt(
            node_id="witness", assertion_id="witness-at-tower"))

    monkeypatch.setattr(commands, "execute", execute)
    monkeypatch.setattr(agent, "_chat_turn_principal", lambda *_: SimpleNamespace(
        role="player", subject="fixture", auth_method="hosted_owner"))
    denied = chat.client.post(TURN_URL, json=payload)
    assert denied.status_code == 403, denied.text[:300]
    assert not writes and not wire.calls
    assert _status(chat.client, chat.world, key).json() == {"status": "unseen"}
    monkeypatch.setattr(agent, "_chat_turn_principal", lambda *_: SimpleNamespace(
        role="gm", subject="fixture", auth_method="hosted_owner"))
    if interrupted:
        # The old direct path dropped the editor and Graph context before
        # accepting v1. Resume that same key using today's World envelope.
        original = ({**payload, "working_text": None, "graph_request": {"mode": "none"}}
                    if interrupted == "legacy" else payload)
        if interrupted == "legacy":
            writes.append(_legacy_graph_interruption(chat, original))
        else:
            first = chat.client.post(TURN_URL, json=original)
            assert first.status_code == 503, first.text[:300]
        failed = _outcome(chat.client, chat.world, key).json()["saved_turn"]
        assert failed["status"] == "unconfirmed" and failed["provenance"]["direct_graph_write"]
        assert "graph_write_receipt" not in failed
        uncertain = _status(chat.client, chat.world, key).json()
        assert uncertain["status"] == "effect_uncertain" and uncertain["graph_write"]
        assert writes == [failed["turn_id"]]
        assert uncertain["continuation"] is True
        payload = {**payload, "working_text": None,
                   "continuation": {k: uncertain[k] for k in ("conversation_id", "turn_id", "revision")}}
        lookups = []

        def lookup(identity, principal, *, receipt_only, resume=False, expected_kind=None):
            assert receipt_only
            if interrupted != "legacy":
                assert resume and expected_kind == "create_and_connect"
            lookups.append(identity)
            if len(lookups) == 1:
                raise commands.explorer.NativeGraphExplorerError("binding_unavailable", "Busy", 503)
            if len(lookups) == 2:
                raise commands.explorer.NativeGraphExplorerError("receipt_unavailable", "Busy", 503)
            return {"status": "committed", "created_node_id": "witness", "assertion_id": "witness-at-tower",
                    "graph": {"graph": {"nodes": [{"id":"witness","name":"Witness"},{"id":"tower","name":"Tower"}],
                        "edges": [{"id":"witness-at-tower","source_id":"witness","target_id":"tower","predicate":"located_in"}]}}}

        monkeypatch.setattr(commands.explorer, "operation", lookup)
        if interrupted == "legacy":
            classic = dict(original)
            if surface != "index":
                classic["graph_request"] = {"mode": "campaign", "campaign_id": "test-campaign",
                                            "revision_pin": None, "focus": payload["graph_request"]["focus"]}
            pending = dict(classic, continuation=payload["continuation"])
            mismatch = chat.client.post(TURN_URL, json=dict(pending, message="Create someone else."))
            assert mismatch.status_code == 409, mismatch.text[:300]
            with monkeypatch.context() as denied:
                denied.setattr(agent, "_chat_turn_principal", lambda *_: SimpleNamespace(
                    role="player", subject="fixture", auth_method="hosted_owner"))
                forbidden = chat.client.post(TURN_URL, json=pending)
                assert forbidden.status_code == 403, forbidden.text[:300]
            assert not lookups and not wire.calls and writes == [failed["turn_id"]]
        for _ in range(2):
            unavailable = chat.client.post(TURN_URL, json=payload)
            assert unavailable.status_code == 503, unavailable.text[:300]
            assert _status(chat.client, chat.world, key).json() == uncertain
    stream = chat.client.post(TURN_URL, json=payload, headers={
        "Accept": "text/event-stream", "X-Buddy-Retrieval-Stream": "1", "X-Buddy-Reply-Stream": "1"})
    assert stream.status_code == 200, stream.text[:300]
    events = [json.loads(line[5:]) for line in stream.text.splitlines() if line.startswith("data:")]
    assert [event["kind"] for event in events] == ["result"], events[-1]
    reply = events[-1]["response"]
    assert reply["graph_write_receipt"] == {"node_id":"witness","assertion_id":"witness-at-tower"}
    saved = _outcome(chat.client, chat.world, key).json()["saved_turn"]
    assert saved["provenance"]["direct_graph_write"]
    assert saved["provenance"]["primary_work"]["resolution"] == "absent"
    assert saved["graph_write_receipt"] == reply["graph_write_receipt"]
    replay = chat.client.post(TURN_URL, json=payload)
    assert replay.status_code == 200, replay.text[:300]
    assert replay.json()["graph_write_receipt"] == reply["graph_write_receipt"]
    assert writes == [saved["turn_id"]] and wire.calls == (0 if interrupted == "legacy" else 2)
    if interrupted != "legacy":
        assert "new person or place" in wire.domain_criteria["make"]
    assert extractions == ([] if interrupted == "legacy" else [payload["message"]])
    if interrupted:
        assert lookups == [commands._identity(chat.world, saved["turn_id"])] * 3
    assert saved["turn_id"] == reply["graph_write_root_turn_id"]
    if interrupted == "legacy":
        replay = chat.client.post(TURN_URL, json=classic)
        assert replay.status_code == 200, replay.text[:300]
        assert replay.json()["graph_write_receipt"] == reply["graph_write_receipt"]
        with monkeypatch.context() as denied:
            denied.setattr(agent, "_chat_turn_principal", lambda *_: SimpleNamespace(
                role="player", subject="fixture", auth_method="hosted_owner"))
            assert chat.client.post(TURN_URL, json=classic).status_code == 403
        assert not wire.calls
    active = chat.client.get(f"{_conversation_url(chat.world)}/active/messages")
    assert active.status_code == 200, active.text[:300]
    row, = active.json()["messages"]
    assert row["graph_write_receipt"] == saved["graph_write_receipt"]
    assert row["provenance"]["surface_id"] == surface
    assert row["provenance"]["surface_instance_id"] == key
    if surface == "index":
        changed = dict(payload, message="Create someone else.")
        changed.pop("continuation", None)
        mismatch = chat.client.post(TURN_URL, json=changed)
        assert mismatch.status_code == 409, mismatch.text[:300]
        assert writes == [saved["turn_id"]] and wire.calls == (0 if interrupted == "legacy" else 2)


def test_world_command_delivery_without_work_index_campaign(world_chat, monkeypatch):
    from apps.live_control_server.services import conversation_graph_write as commands

    def forbidden(*args, **kwargs):
        pytest.fail("Campaign scope must not be dropped for a direct Graph write")

    monkeypatch.setattr(commands, "command_for_turn", forbidden)
    monkeypatch.setattr(commands, "execute", forbidden)
    monkeypatch.setattr(agent, "_chat_turn_principal", lambda *_: SimpleNamespace(
        role="gm", subject="fixture", auth_method="hosted_owner"))
    key = str(uuid4())
    payload = dict(world_chat.payload, turn_id=key, client_thread_id=key,
                   surface=dict(surface_id="index", instance_id=key),
                   client_work_state="none", working_text=None,
                   graph_request=dict(mode="campaign", campaign_id="one", revision_pin=None,
                                      focus=dict(kind="none", session_id=None, campaign_id=None)),
                   message="Create a person named Witness and connect it to Tower as located in.")
    response = world_chat.client.post(TURN_URL, json=payload)
    assert response.status_code == 410, response.text[:300]
    assert _status(world_chat.client, world_chat.world, key).json() == {"status": "unseen"}
