"""Keep the synthetic Graph authority alive while the HTTP worker dies."""
import multiprocessing
from uuid import uuid4

import psycopg
import pytest

from application_state.native_graph_explorer.store import NativeGraphExplorerStore
from apps.live_control_server.models.native_graph_explorer import NativeGraphExplorerGraphRequest
from apps.live_control_server.routes import agent
from apps.live_control_server.services import conversation_graph_write as commands
from apps.live_control_server.services import native_graph_explorer as graph
from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
from tests.test_native_graph_explorer import (  # noqa: F401
    _converted_explorer_repo, _create_test_object, explorer, native_core_dsn, recap_lane,
)
from tests.test_saved_turn_recovery import world_chat, TURN_URL, _outcome, _status  # noqa: F401
from tests.turn_worker_loss import kill_worker_at


@pytest.mark.parametrize("operation,draft", [
    ("atomic", False), ("connect", False), ("connect", True), ("add", False),
])
def test_kill_after_graph_commit(
    explorer, world_chat, application_state_dsn, monkeypatch, native_core_dsn, operation, draft,
):
    chat = world_chat
    step = f"{operation}:1" if operation != "atomic" else None
    from tests.test_pi_graph_connect import SAVE, ADD, Wire
    monkeypatch.setenv("TYPESAFE_JEV_API_KEY", "synthetic-only")
    chat.app.state.native_statement_writer_transport = Wire(
        {"add": "add_person", "connect": "graph_connect", "atomic": "graph_create_and_connect"}[operation],
        opening="graph_add" if operation == "add" else None)
    from apps.live_control_server.services.play_jev_harness import WorldPiRuntime
    chat.app.state.agent_turn_runtime = WorldPiRuntime(decision_transport=chat.app.state.native_statement_writer_transport)
    _converted_explorer_repo(explorer, monkeypatch, native_core_dsn)
    _create_test_object(explorer, "Elira Vale", "person")
    _create_test_object(explorer, "Northern Watch", "location")
    monkeypatch.setattr(graph, "NativeGraphExplorerStore", NativeGraphExplorerStore)
    principal = NativeGraphPrincipal("test-" + uuid4().hex, "gm", "hosted_owner")

    def access(actor, world):
        assert actor == principal and world == chat.world

    monkeypatch.setattr(graph, "_require_access", access)
    monkeypatch.setattr(graph.native, "binding", lambda world: {**explorer.bound, "managed_world_id": chat.world})
    monkeypatch.setattr(agent, "_chat_turn_principal", lambda *_: principal)
    read = NativeGraphExplorerGraphRequest(managed_world_id=chat.world)
    before = graph.graph(read, principal)["graph"]
    target = next(node for node in before["nodes"] if node["kind"] == "location")
    key = str(uuid4())
    payload = {
        **chat.payload, "turn_id": key, "client_thread_id": key,
        "surface": {"surface_id": "build", "instance_id": key},
        "client_work_state": "new_unsaved",
        "graph_request": {"mode": "world", "world_id": chat.world, "campaign_id": None, "revision_pin": None,
                          "focus": {"kind": "none", "session_id": None, "campaign_id": None}},
        "message": f'Create a person named Witness and connect it to "{target["name"]}" as located in.',
    }
    if operation != "atomic":
        payload.update(message=ADD if operation == "add" else SAVE, surface={"surface_id": "plan", "instance_id": key})
    if draft:
        payload.update(surface={"surface_id": "build", "instance_id": key},
                       working_text=dict(title="Orchard", text="Apple pie", selection="", truncated=False))
    if operation in ("atomic", "add"):
        from tests.test_pi_graph_connect import mock_creation_writer, sibling_arguments
        args = (sibling_arguments(name="Witness", existing=target["name"], predicate="located_in")
                if operation == "atomic" else dict(name="Corvin Vale", kind="person", requires_other_work=False))
        mock_creation_writer(monkeypatch, lambda _: args)
    parent, worker = multiprocessing.Pipe()

    def ask_owner(command, **kwargs):
        worker.send((command, kwargs))
        worker.recv()  # The supervisor deliberately withholds acknowledgement.

    def send():
        # Run the real worker and decision in the child. Only the native
        # Graph store survives in the supervisor.
        graph.prepare = lambda request, principal, **kw: ask_owner(request, principal=principal, **kw)
        response = chat.client.post(TURN_URL, json=payload)
        pytest.fail(response.text[:300])

    def commit(child):
        worker.close()
        assert parent.poll(10)
        command, kwargs = parent.recv()
        assert kwargs["dispatch"].capability == {
            "connect": "graph_connect", "add": "graph_add", "atomic": "graph_create_and_connect",
        }[operation]
        from application_state.errors import ApplicationStateConflictError
        dispatch = kwargs["dispatch"]
        for change in ({"attempt": dispatch.attempt + 1}, {"capability": "unknown"}):
            with pytest.raises(graph.NativeGraphExplorerError) as rejected:
                graph.prepare(command, principal, dispatch=dispatch.model_copy(update=change))
            assert isinstance(rejected.value.__context__, ApplicationStateConflictError)
        with psycopg.connect(application_state_dsn) as conn:
            assert not conn.execute("SELECT 1 FROM agent.turn_graph_write WHERE turn_id=%s",
                                    (dispatch.turn_id,)).fetchone()
            assert not conn.execute("SELECT 1 FROM application_state.native_graph_explorer_operations "
                                    "WHERE operation_id=%s", (command.operation_id,)).fetchone()
        assert graph.prepare(command, **kwargs)["status"] == "prepared"
        op = commands._identity(chat.world, _status(chat.client, chat.world, key).json()["turn_id"], step=step)
        assert graph.confirm(op, principal)["status"] == "committed"
        child.kill()

    with parent, worker:
        kill_worker_at(send, commit)
    monkeypatch.setattr(commands, "command_for_turn", lambda *_: pytest.fail("reparsed operation"))
    monkeypatch.setattr(commands, "execute", lambda *_a, **_kw: pytest.fail("redispatched"))
    monkeypatch.setattr(graph, "confirm", lambda *_a, **_kw: pytest.fail("reconfirmed"))
    monkeypatch.setattr(graph, "prepare", lambda *_a, **_kw: pytest.fail("prepared again"))
    status = _status(chat.client, chat.world, key).json()
    assert status.get("status") == "running", status
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' "
                            "WHERE turn_id=%s AND status='running'", (status["turn_id"],)).rowcount == 1
    status = _status(chat.client, chat.world, key).json()
    assert status["continuation"] and status["status"] == "effect_uncertain"
    identity = {k: status[k] for k in ("conversation_id", "turn_id", "revision")}
    if operation == "connect" and not draft:
        def interrupt_inspection():
            import os
            import signal
            lookup = graph.operation

            def stop_after_read(*args, **kwargs):
                assert kwargs.get("receipt_only") and kwargs.get("resume")
                assert lookup(*args, **kwargs)["status"] == "committed"
                os.kill(os.getpid(), signal.SIGKILL)

            graph.operation = stop_after_read
            chat.client.post(TURN_URL, json={**payload, "continuation": identity})

        kill_worker_at(interrupt_inspection)
        observed = _status(chat.client, chat.world, key).json()
        assert observed["status"] == "effect_uncertain"
        assert all(observed[k] == v for k, v in identity.items())
    if draft:
        excerpt = payload.pop("working_text")
        changed = chat.client.post(TURN_URL, json={
            **payload, "continuation": identity, "working_text": {**excerpt, "text": "Different page"},
        })
        assert changed.status_code == 409, changed.text[:300]
        assert changed.json()["detail"]["code"] == "turn_idempotency_conflict"
    for _ in range(2):
        response = chat.client.post(TURN_URL, json={**payload, "continuation": identity})
        assert response.status_code == 200, response.text[:300]
        assert response.json()["graph_write_root_turn_id"] == identity["turn_id"]
    saved = _outcome(chat.client, chat.world, key).json()["saved_turn"]
    after = graph.graph(read, principal)["graph"]
    wanted = {"add": "Corvin Vale", "connect": "Elira Vale", "atomic": "Witness"}[operation]
    node, = (n for n in after["nodes"] if n["name"] == wanted)
    if operation == "add":
        assert not after["edges"] and len(after["nodes"]) == len(before["nodes"]) + 1
        assertion = None
    else:
        edge, = (edge for edge in after["edges"] if edge["source_id"] == node["id"] and edge["target_id"] == target["id"])
        assertion = edge["id"]
        if operation == "connect":
            assert after["nodes"] == before["nodes"] and edge["predicate"] == "allied_with"
    assert chat.app.state.native_statement_writer_transport.calls == 0
    from tests.test_pi_graph_connect import graph_attempts
    lost, recovered = sorted(graph_attempts(chat, identity["turn_id"]), key=lambda row: row["attempt"])
    assert lost["terminal_status"] == "interrupted"
    assert lost["observations"][-1]["stage"] == "invoked"
    assert recovered["terminal_status"] == "completed"
    receipt, = recovered["observations"]
    assert receipt["stage"] == "recovered" and receipt.get("assertion_id") == assertion
    if operation != "connect":
        assert receipt["node_id"] == node["id"]
    assert receipt["operation_id"] == lost["observations"][-1]["operation_id"]
    expected = {"node_id": node["id"], "assertion_id": assertion}
    if operation == "connect":
        expected["change"] = {"before": None, "after": "Elira Vale → allied_with → Northern Watch"}
    assert saved["graph_write_receipt"] == response.json()["graph_write_receipt"] == expected
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT turn_id::text,status,attempt FROM agent.turn WHERE conversation_id=%s",
                            (identity["conversation_id"],)).fetchall() == [(identity["turn_id"], "completed", 2)]
        assert conn.execute("SELECT operation_id::text, status FROM application_state.native_graph_explorer_operations "
                            "WHERE managed_world_id=%s", (chat.world,)).fetchall() == [
            (str(commands._identity(chat.world, identity["turn_id"], step=step).operation_id), "committed")]

    from apps.live_control_server.services import hosted_native_graph_access as access, conversation_opening
    path = (f"/api/live/agent/worlds/{chat.world}/conversations/{identity['conversation_id']}"
            f"/turns/{identity['turn_id']}/undo")
    monkeypatch.setattr(access, "conversation_graph_principal", lambda *a, **kw: principal)
    assert chat.client.post(path, json={"operation_id": str(uuid4())}).status_code == 422
    if operation != "connect":
        assert chat.client.post(path).status_code == 409
        return
    assert chat.client.post(path.replace(str(identity["conversation_id"]), str(uuid4()))).status_code == 409
    with monkeypatch.context() as denied:
        denied.setattr(access, "conversation_graph_principal",
                       lambda *a, **kw: NativeGraphPrincipal("other", "gm", "hosted_owner"))
        assert chat.client.post(path).status_code == 409
    with monkeypatch.context() as denied:
        denied.setattr(conversation_opening, "bindings", lambda: ())
        assert chat.client.post(path).status_code == 409
    assert graph.graph(read, principal)["graph"] == after
    epochs = []

    def withdraw(source, *, expected_head, authorize):
        authorize()
        epoch = explorer.lane.repo.withdraw_native_source(
            space_id=source.space_id, source_artifact_id=source.source_artifact_id,
            source_revision_id=source.source_revision_id)
        epochs.append(epoch)
        if len(epochs) == 1 and draft:
            raise graph.NativeGraphExplorerError("unconfirmed", "Lost receipt", 503)
        return epoch

    monkeypatch.setattr(graph.native, "withdraw_support", withdraw)
    if draft:
        assert chat.client.post(path).status_code == 503
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(chat.client.post, (path, path)))
    assert first.status_code == second.status_code == 200, first.text
    assert first.json() == second.json()
    assert epochs == [epochs[0]] * (2 if draft else 1)
    inverse = first.json()["undo"]
    assert inverse["receipt"] == str(epochs[0])
    assert inverse["operation_id"] != receipt["operation_id"]
    replay = chat.client.post(TURN_URL, json={**payload, "continuation": identity})
    assert replay.status_code == 200, replay.text[:200]
    history = _outcome(chat.client, chat.world, key).json()["saved_turn"]
    assert history["graph_write_receipt"]["change"]["undo"] == inverse
    assert history["assistant_text"] == saved["assistant_text"]
    assert graph.graph(read, principal)["graph"]["edges"] == before["edges"]
    assert chat.app.state.native_statement_writer_transport.calls == 0
    from application_state.agent_conversation.dialogue_projection import completed_pair
    from uuid import UUID
    restored = chat.service.inspect_turn(world_id=chat.world, turn_id=UUID(identity["turn_id"]))
    assert completed_pair(restored)["assistant"] == saved["assistant_text"] + "\nThis change was subsequently undone."
    assert restored.assistant_text == saved["assistant_text"]
