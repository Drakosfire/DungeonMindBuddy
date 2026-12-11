"""Actual native history wire retains frozen recovery proof without inventing an answer."""
import asyncio
from contextlib import nullcontext
import json
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest
from fastapi import FastAPI, HTTPException

from application_state.agent_conversation import service as storage
from apps.live_control_server.routes import agent
from apps.live_control_server.services.agent_turn_service import project_play_turn_context, AgentTurnServiceError
from tests.test_play_graph_records import retained, NOW


@pytest.mark.parametrize("status", ["accepted", "running", "failed", "interrupted"])
@pytest.mark.parametrize("correlation", [False, True])
def test_native_history_projects_exact_noncompleted_receipt(status, correlation, monkeypatch, caplog):
    from apps.live_control_server.main import HostedRequestTiming

    turn = retained(status=status)
    if status in {"failed", "interrupted"}:
        turn = turn.model_copy(update={"completed_at": NOW, "failure_code": "provider_failed"})
    token = "native-play-history-operator-token" * 2
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", token)
    monkeypatch.setattr(agent, "_verified_world_id", lambda world: world)
    pointer = SimpleNamespace(revision=1, active_conversation_id=turn.conversation_id)
    service = storage.AgentConversationService()
    conn = object()
    monkeypatch.setattr(service, "_transaction", lambda: nullcontext(conn))
    monkeypatch.setattr(storage, "assert_connection_at_head", Mock())
    active = SimpleNamespace(conversation_id=turn.conversation_id)
    monkeypatch.setattr(storage.repo, "get_active_conversation_snapshot", Mock(return_value=(pointer, active)))
    monkeypatch.setattr(storage.repo, "get_world_state", Mock(return_value=pointer))
    monkeypatch.setattr(storage.repo, "list_turn_page", Mock(return_value=([turn], False)))
    app = FastAPI()
    app.state.agent_conversation_service = service
    app.include_router(agent.router, prefix="/api/live")
    app.add_middleware(HostedRequestTiming)

    async def get():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, client=("127.0.0.1", 1234)), base_url="http://test") as client:
            return await client.get(f"/api/live/agent/worlds/{turn.world_id}/conversation",
                params={"include_turn_correlation": str(correlation).lower(), "limit": 1, "before_sequence": turn.sequence + 1},
                headers={"Authorization": f"Bearer {token}"})
    with caplog.at_level("INFO", logger="uvicorn.error"):
        response = asyncio.run(get())
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["schema"] == ("dmb_agent_conversation_history_v3" if correlation else "dmb_agent_conversation_history_v2")
    row = body["turns"][0]
    assert row["lifecycle_status"] == status and row["assistant_text"] is None
    assert ("idempotency_key" in row) == correlation
    context = row["play_context"]
    assert context["receipt"] == turn.graph_context_receipt.model_dump(mode="json", by_alias=True)
    assert context["completion"] is None and context["delivery_replay"] is True
    assert context["execution"]["automatic_redispatch"] is False
    assert context["receipt"]["play_basis"]["edition_revision"] == 0
    assert context["receipt"]["play_basis"]["scene_id"] == "scene:boardwalk"
    storage.assert_connection_at_head.assert_called_once_with(conn)
    storage.repo.list_turn_page.assert_called_once_with(
        conn, turn.world_id, turn.conversation_id, limit=1, before_sequence=turn.sequence + 1, lookahead=False,
    )
    storage.repo.get_active_conversation_snapshot.assert_called_once_with(conn, turn.world_id)
    storage.repo.get_world_state.assert_called_once_with(conn, turn.world_id)
    [line] = [r.getMessage() for r in caplog.records if "history_timing=" in r.getMessage()]
    timing = json.loads(line.split("history_timing=", 1)[1])
    assert response.headers["x-buddy-history-request"] == timing["trace_id"]
    assert timing["rows"] == 1 and timing["body_bytes"] == len(response.content)
    assert str(turn.turn_id) not in line and str(turn.conversation_id) not in line
    snapshot = timing["app_storage"]["history_snapshot_read"]
    assert [snapshot[key]["count"] for key in ("history_pointer", "history_active_conversation", "history_full_turns")] == [1, 1, 1]
    offsets = timing["offsets_ms"]
    assert offsets["route_scope_end"] <= offsets["history_snapshot_read_start"]
    assert offsets["history_snapshot_read_end"] <= offsets["history_projection_start"]
    assert offsets["history_projection_end"] <= offsets["handler_return"] <= offsets["response_start"]


def test_native_history_stops_after_three_changed_pointer_reads(monkeypatch):
    turn = retained(status="accepted")
    service = storage.AgentConversationService()
    monkeypatch.setattr(service, "_transaction", lambda: nullcontext(object()))
    monkeypatch.setattr(storage, "assert_connection_at_head", Mock())
    active = SimpleNamespace(conversation_id=turn.conversation_id)
    # A switch away and back changes only the revision, never the observed ID.
    pointers = [
        storage.WorldPointer(world_id=turn.world_id, active_conversation_id=turn.conversation_id, revision=n)
        for n in range(6)
    ]
    monkeypatch.setattr(storage.repo, "get_active_conversation_snapshot",
                        Mock(side_effect=[(pointer, active) for pointer in pointers[::2]]))
    monkeypatch.setattr(storage.repo, "get_world_state", Mock(side_effect=pointers[1::2]))
    monkeypatch.setattr(storage.repo, "list_turn_page", Mock(return_value=([turn], False)))

    with pytest.raises(HTTPException) as rejected:
        agent._read_conversation_history_snapshot(service, turn.world_id, 1, turn.sequence + 1)

    assert rejected.value.status_code == 409
    assert rejected.value.detail["code"] == "conversation_changed"
    assert storage.repo.get_active_conversation_snapshot.call_count == 3
    assert storage.repo.get_world_state.call_count == storage.repo.list_turn_page.call_count == 3


@pytest.mark.parametrize("field", ["world_id", "provenance", "play_context_receipt"])
def test_native_history_refuses_foreign_terminal_receipt(field):
    turn = retained(status="failed")
    if field == "world_id": value = "foreign-world"
    elif field == "provenance": value = turn.provenance.model_copy(update={"surface_id": "plan"})
    else: value = turn.play_context_receipt.model_copy(update={"scene_id": "scene:other"})
    turn = turn.model_copy(update={field: value})
    with pytest.raises(AgentTurnServiceError, match="historical receipt"):
        project_play_turn_context(turn, delivery_replay=True)
