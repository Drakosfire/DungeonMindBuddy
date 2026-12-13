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
from tests.test_native_graph_explorer import explorer, recap_lane, _seed_objects  # noqa: F401
from tests.test_saved_turn_recovery import world_chat, TURN_URL, _outcome, _status  # noqa: F401
from tests.turn_worker_loss import kill_worker_at


def test_kill_after_graph_commit(explorer, world_chat, application_state_dsn, monkeypatch):
    chat = world_chat
    _seed_objects(explorer)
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
    assert isinstance(commands.parse_command(payload["message"]), commands.CreateAndConnectCommand)
    parent, worker = multiprocessing.Pipe()
    execute = commands.execute

    def ask_owner(command, **kwargs):
        worker.send((command, kwargs))
        worker.recv()  # The supervisor deliberately withholds acknowledgement.

    def send():
        commands.execute = ask_owner
        response = chat.client.post(TURN_URL, json=payload)
        pytest.fail(response.text[:300])

    def commit(child):
        worker.close()
        assert parent.poll(10)
        command, kwargs = parent.recv()
        result = execute(command, **kwargs)
        assert isinstance(result, commands.CommittedGraphWrite), result
        child.kill()

    with parent, worker:
        kill_worker_at(send, commit)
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
    for _ in range(2):
        response = chat.client.post(TURN_URL, json={**payload, "continuation": identity})
        assert response.status_code == 200, response.text[:300]
        assert response.json()["graph_write_root_turn_id"] == identity["turn_id"]
    saved = _outcome(chat.client, chat.world, key).json()["saved_turn"]
    after = graph.graph(read, principal)["graph"]
    node, = (node for node in after["nodes"] if node["name"] == "Witness")
    edge, = (edge for edge in after["edges"] if edge["source_id"] == node["id"] and edge["target_id"] == target["id"])
    assert saved["graph_write_receipt"] == {"node_id": node["id"], "assertion_id": edge["id"]}
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT turn_id::text,status,attempt FROM agent.turn WHERE conversation_id=%s",
                            (identity["conversation_id"],)).fetchall() == [(identity["turn_id"], "completed", 2)]
        assert conn.execute("SELECT operation_id::text, status FROM application_state.native_graph_explorer_operations "
                            "WHERE managed_world_id=%s", (chat.world,)).fetchall() == [
            (str(commands._identity(chat.world, identity["turn_id"]).operation_id), "committed")]
