import json
from uuid import uuid4
from types import SimpleNamespace
from unittest.mock import ANY, Mock
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from apps.live_control_server.routes import conversation_library as routes


@pytest.fixture
def client(monkeypatch):
    token = "synthetic-library-operator-token-123456"
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "local")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", token)
    world = Mock(return_value="world-one")
    monkeypatch.setattr(routes, "_verified_world_id", world)
    service = SimpleNamespace(
        list_library=Mock(return_value={"items": []}),
        get_name=Mock(return_value={"title": "Synthetic"}),
        read_turns=Mock(return_value={"turns": []}),
        read_messages=Mock(return_value={"messages": []}),
        read_active_messages=Mock(return_value={"messages": []}),
        rename=Mock(return_value={"title": "Saved"}),
    )
    for name in vars(service):
        monkeypatch.setattr(routes.library, name, getattr(service, name))
    app = FastAPI()
    app.include_router(routes.router)
    return SimpleNamespace(
        app=app,
        client=TestClient(
            app,
            client=("127.0.0.1", 54000),
            headers={"Authorization": "Bearer " + token},
        ),
        world=world,
        service=service,
    )


@pytest.mark.parametrize(
    "suffix,method",
    [
        ("", "GET"),
        ("/" + str(uuid4()) + "/name", "GET"),
        ("/" + str(uuid4()) + "/turns", "GET"),
        ("/" + str(uuid4()) + "/messages", "GET"),
        ("/" + str(uuid4()) + "/name", "PUT"),
    ],
)
def test_guard_precedes_world_and_library_io(client, suffix, method):
    unauthorized = TestClient(client.app, client=("127.0.0.1", 54001))
    result = unauthorized.request(
        method,
        "/api/live/agent/worlds/world-one/conversations" + suffix,
        json={"title": "Name", "expected_revision": 0} if method == "PUT" else None,
    )
    assert result.status_code == 401
    client.world.assert_not_called()
    for name in vars(client.service):
        getattr(client.service, name).assert_not_called()


def test_strict_selectors_and_exact_target(client):
    path = "/api/live/agent/worlds/world-one/conversations"
    cid = uuid4()
    assert client.client.get(path + "?status=archived&limit=25").status_code == 200
    client.service.list_library.assert_called_once_with(
        "world-one", status="archived", limit=25, before=None
    )
    assert client.client.get(path + "?status=archived&status=all").status_code == 422
    assert client.client.get(path + "?unknown=1").status_code == 422
    assert (
        client.client.put(
            path + "/" + str(cid) + "/name",
            json={"title": "Named work", "expected_revision": 0},
        ).status_code
        == 200
    )
    assert client.service.rename.call_args.args[:2] == ("world-one", cid)
    assert (
        client.client.put(
            path + "/" + str(cid) + "/name",
            json={"title": "Named", "expected_revision": 0, "extra": True},
        ).status_code
        == 422
    )


def test_retry_context_is_authenticated_and_uses_exact_scoped_turn_ids(client,monkeypatch,caplog):
    from application_state.agent_conversation import retry
    from apps.live_control_server.main import HostedRequestTiming

    client.app.add_middleware(HostedRequestTiming)
    cid,tid=uuid4(),uuid4()
    page = {'schema':'dmb_turn_retry_context_v1', 'turns':[{'turn_id':str(tid),'context':None}]}
    read=Mock(return_value=page)
    monkeypatch.setattr(retry,'read_context',read)
    url=f'/api/live/agent/worlds/world-one/conversations/{cid}/retry-context'
    with caplog.at_level("INFO", logger="uvicorn.error"):
        response=client.client.get(url,params={'turn_ids':str(tid)})
    assert response.status_code==200 and response.json()==page
    read.assert_called_once_with('world-one',cid,[tid])
    [line] = [r.getMessage() for r in caplog.records if "history_timing=" in r.getMessage()]
    timing = json.loads(line.split("history_timing=", 1)[1])
    assert response.headers["x-buddy-history-request"] == timing["trace_id"]
    assert timing["rows"] == 1 and str(tid) not in line and str(cid) not in line
    offsets = timing["offsets_ms"]
    assert offsets["route_scope_end"] <= offsets["history_retry_context_read_start"]
    assert offsets["history_retry_context_read_end"] <= offsets["handler_return"] <= offsets["response_start"]
    read.reset_mock()
    assert client.client.get(url,params={'turn_ids':str(tid),'extra':'bad'}).status_code==422
    invalid = client.client.get(url,params={'turn_ids':'not-a-turn'})
    assert invalid.status_code==422 and "x-buddy-history-request" not in invalid.headers
    assert not read.called
    assert client.client.get(url,params={'turn_ids':str(tid)},headers={'Authorization':'Bearer invalid'}).status_code in {401,403}
    assert not read.called


def test_retained_discussion_input_is_authenticated_read_only_and_strict(client, monkeypatch):
    from application_state.agent_conversation import retry
    read = Mock(return_value={"schema": "dmb_build_retained_discussion_retry_input_v1"})
    monkeypatch.setattr(retry, "read_discussion_retry_input", read)
    cid, tid = uuid4(), uuid4()
    url = f"/api/live/agent/worlds/world-one/conversations/{cid}/turns/{tid}/discussion-retry-input"
    assert client.client.get(url, params={"revision": 4}, headers={"Authorization": "Bearer invalid"}).status_code in {401, 403}
    read.assert_not_called()
    assert client.client.get(url + "?revision=4&revision=5").status_code == 422
    assert client.client.get(url + "?revision=4&extra=x").status_code == 422
    read.assert_not_called()
    assert client.client.get(url, params={"revision": 4}).status_code == 200
    read.assert_called_once_with("world-one", cid, tid, 4)


def test_resume_guard_and_exact_route_owner(client):
    from unittest.mock import Mock
    cid=uuid4()
    service=SimpleNamespace(reopen_conversation=Mock())
    client.app.state.agent_conversation_service=service
    body=dict(world_id='world-one',conversation_id=str(cid),command_id=str(uuid4()),expected_pointer_revision=2,expected_active_conversation_id=None)
    path=f'/api/live/agent/worlds/world-one/conversations/{cid}/resume'
    denied=TestClient(client.app,client=('127.0.0.1',54001)).post(path,json=body)
    assert denied.status_code==401
    client.world.assert_not_called()
    service.reopen_conversation.assert_not_called()
    assert client.client.post(path,json=body|{'world_id':'other'}).status_code==422
    assert client.client.post(path,json=body|{'conversation_id':str(uuid4())}).status_code==422
    service.reopen_conversation.assert_not_called()


def test_mounted_resume_reuses_app_pointer_and_receipt(application_state_dsn,client):
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.types import ConversationCommand
    service=AgentConversationService()
    client.app.state.agent_conversation_service=service
    def new():
        pointer=service.get_world_pointer('world-one')
        return service.new_conversation(ConversationCommand(world_id='world-one',command_id=uuid4(),expected_pointer_revision=pointer.revision,expected_active_conversation_id=pointer.active_conversation_id))
    old=new()
    current=new()
    pointer=service.get_world_pointer('world-one')
    body=dict(world_id='world-one',conversation_id=str(old.conversation_id),command_id=str(uuid4()),expected_pointer_revision=pointer.revision,expected_active_conversation_id=str(current.conversation_id))
    path=f'/api/live/agent/worlds/world-one/conversations/{old.conversation_id}/resume'
    response=client.client.post(path,json=body)
    assert response.status_code==200,response.text
    assert response.json()['command_kind']=='reopen'
    assert service.get_world_pointer('world-one').active_conversation_id==old.conversation_id
    assert service.get_conversation('world-one',current.conversation_id).status=='archived'
    assert client.client.post(path,json=body).json()==response.json()
    newer=new()
    assert client.client.post(path,json=body).json()==response.json()
    assert service.get_world_pointer('world-one').active_conversation_id==newer.conversation_id
    stale=client.client.post(path,json=body|{'command_id':str(uuid4())})
    assert stale.status_code==409
    assert service.get_world_pointer('world-one').active_conversation_id==newer.conversation_id
    missing=uuid4()
    latest=service.get_world_pointer('world-one')
    assert client.client.post(f'/api/live/agent/worlds/world-one/conversations/{missing}/resume',json=body|{'conversation_id':str(missing),'command_id':str(uuid4()),'expected_pointer_revision':latest.revision,'expected_active_conversation_id':str(latest.active_conversation_id)}).status_code==404


@pytest.mark.parametrize("operation", ["trash", "restore"])
def test_lifecycle_auth_and_exact_target(client, monkeypatch, operation):
    from datetime import datetime, timezone
    from application_state.agent_conversation.types import ConversationCommandReceipt
    cid, command_id = uuid4(), uuid4()
    body = dict(world_id="world-one", conversation_id=str(cid), command_id=str(command_id), expected_pointer_revision=4, expected_active_conversation_id=None)
    native = Mock(return_value=ConversationCommandReceipt(world_id="world-one", conversation_id=cid, command_id=command_id, command_kind=operation, active_conversation_id=None, pointer_revision=5, recorded_at=datetime.now(timezone.utc)))
    monkeypatch.setattr(routes, "_conversation_service", lambda request: SimpleNamespace(set_conversation_trash=native))
    url = f"/api/live/agent/worlds/world-one/conversations/{cid}/{operation}"
    unauthorized = TestClient(client.app, client=("127.0.0.1", 54001))
    assert unauthorized.post(url, json=body).status_code == 401
    native.assert_not_called()
    assert client.client.post(url, json={**body, "world_id": "foreign"}).status_code == 422
    assert client.client.post(url, json={**body, "conversation_id": str(uuid4())}).status_code == 422
    assert client.client.post(url + "?unexpected=1", json=body).status_code == 422
    native.assert_not_called()
    assert client.client.post(url, json=body).status_code == 200
    assert native.call_args.kwargs == {"restore": operation == "restore"}


def test_direct_delete_replays_receipt_after_deferred_cleanup(client, application_state_dsn, monkeypatch):
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.types import ConversationCommand
    from application_state.errors import ApplicationStateUnavailableError

    service = AgentConversationService()
    created = service.new_conversation(ConversationCommand(
        world_id="world-one", command_id=uuid4(), expected_pointer_revision=0,
        expected_active_conversation_id=None,
    ))
    cid = str(created.conversation_id)
    command_id = str(uuid4())
    body = dict(world_id="world-one", conversation_id=cid, command_id=command_id,
                expected_pointer_revision=created.pointer_revision, expected_active_conversation_id=cid)
    cleanup = Mock(side_effect=[ApplicationStateUnavailableError("Deletion is finishing."), None])
    monkeypatch.setattr(routes, "finish_conversation_erasure", cleanup)
    monkeypatch.setattr(routes, "_conversation_service", lambda _request: service)
    path = f"/api/live/agent/worlds/world-one/conversations/{cid}/delete"

    assert client.client.post(path, json={**body, "conversation_id": str(uuid4())}).status_code == 422
    cleanup.assert_not_called()
    first = client.client.post(path, json=body)
    assert first.status_code == 503
    assert service.get_world_pointer("world-one").active_conversation_id is None
    retry = client.client.post(path, json=body)
    assert retry.status_code == 200
    assert retry.json()["command_id"] == command_id
    assert retry.json()["pointer_revision"] == created.pointer_revision + 1
    assert retry.json()["active_conversation_id"] is None
    assert cleanup.call_count == 2


def test_message_preview_is_scoped_and_does_not_request_execution_details(client):
    cid = uuid4()
    url = f"/api/live/agent/worlds/world-one/conversations/{cid}/messages"
    assert client.client.get(url, params={"limit": 25, "before_sequence": 12}).status_code == 200
    client.service.read_messages.assert_called_once_with("world-one", cid, limit=25, before_sequence=12, statement_authorizer=ANY)
    client.service.read_turns.assert_not_called()
    assert client.client.get(url + "?limit=2&limit=3").status_code == 422
    assert client.client.get(url + "?unknown=1").status_code == 422


def test_active_selection_has_its_own_signed_in_read(client, monkeypatch):
    url = "/api/live/agent/worlds/world-one/conversations/active/messages?view=selection"
    selection = Mock(return_value={"schema": "dmb_active_conversation_selection_v1"})
    monkeypatch.setattr(routes.library, "read_active_selection", selection)
    assert TestClient(client.app).get(url).status_code == 403
    for extra in ("&view=selection", "&warm_surface=build", "&limit=1", "&retry_lineage=true"):
        assert client.client.get(url + extra).status_code == 422
    selection.assert_not_called()
    result = client.client.get(url)
    assert result.status_code == 200 and result.json() == selection.return_value
    assert result.headers["cache-control"] == "no-store"
    selection.assert_called_once_with("world-one")
    client.service.read_active_messages.assert_not_called()


def test_active_messages_auth_scope_and_selector_use_the_light_owner(client):
    url = "/api/live/agent/worlds/world-one/conversations/active/messages"
    assert (
        client.client.get(url, params={"limit": 25, "before_sequence": 12}).status_code
        == 200
    )
    client.service.read_active_messages.assert_called_once_with(
        "world-one", limit=25, before_sequence=12, statement_authorizer=ANY
    )
    client.service.read_turns.assert_not_called()
    client.service.read_active_messages.reset_mock()
    assert client.client.get(url, params={"retry_lineage": "true"}).status_code == 200
    client.service.read_active_messages.assert_called_once_with(
        "world-one", limit=50, before_sequence=None, retry_lineage=True, statement_authorizer=ANY
    )
    assert client.client.get(url + "?retry_lineage=true&retry_lineage=false").status_code == 422
    assert client.client.get(url + "?limit=2&limit=3").status_code == 422
    assert client.client.get(url + "?unknown=1").status_code == 422
    client.world.reset_mock()
    client.service.read_active_messages.reset_mock()
    assert TestClient(client.app).get(url).status_code == 403
    client.world.assert_not_called()
    client.service.read_active_messages.assert_not_called()


def test_newest_active_build_messages_warm_once_without_changing_response(client, monkeypatch):
    from apps.live_control_server.routes import conversation_library as routes

    cid = uuid4()
    page = {
        "active_conversation_id": str(cid),
        "pointer_revision": 4,
        "messages": [{
            "turn_id": str(uuid4()),
            "revision": 2,
            "status": "completed",
            "provenance": {"surface_id": "build"},
        }],
    }
    client.service.read_active_messages.return_value = page
    pointer = SimpleNamespace(active_conversation_id=cid, revision=4)
    service = SimpleNamespace(get_world_pointer=Mock(return_value=pointer), list_build_dialogue=Mock())
    monkeypatch.setattr(routes, "_dialogue_warmup_snapshots", routes.OrderedDict())
    clock = Mock(return_value=10)
    monkeypatch.setattr(routes, "monotonic", clock)
    monkeypatch.setattr(routes, "_conversation_service", lambda request: service)
    url = "/api/live/agent/worlds/world-one/conversations/active/messages"

    assert client.client.get(url, params={"before_sequence": 12}).json() == page
    assert client.client.get(url, params={"limit": 5}).json() == page
    service.get_world_pointer.assert_not_called()
    assert client.client.get(url).json() == page
    clock.return_value = 40
    assert client.client.get(url).json() == page
    service.list_build_dialogue.assert_called_once_with("world-one", cid)

    pending = {"turn_id": str(uuid4()), "revision": 1, "status": "running",
               "provenance": {"surface_id": "build"}}
    page["messages"].append(pending)
    assert client.client.get(url).json() == page
    assert service.get_world_pointer.call_count == 1
    page["messages"].pop()

    page["messages"][0]["revision"] = 3
    pointer.revision = 5
    assert client.client.get(url).json() == page
    assert service.list_build_dialogue.call_count == 1

    page["pointer_revision"] = 5
    assert client.client.get(url).json() == page
    assert service.list_build_dialogue.call_count == 2


def test_retained_discussion_reports_typed_authoring_capture_requirement(client, monkeypatch):
    from application_state.agent_conversation import retry
    read=Mock(side_effect=retry.AuthoringRetryRequiredError('Authoring needs fresh page context'))
    monkeypatch.setattr(retry,'read_discussion_retry_input',read)
    cid,tid=uuid4(),uuid4()
    url=f'/api/live/agent/worlds/world-one/conversations/{cid}/turns/{tid}/discussion-retry-input?revision=4'
    denied=client.client.get(url,headers={'Authorization':'Bearer invalid'})
    assert denied.status_code in {401,403} and not read.called
    response=client.client.get(url)
    assert response.status_code==409
    assert response.json()=={'detail':{'code':'build_authoring_retry_required','message':'Authoring needs fresh page context'}}
    read.assert_called_once_with('world-one',cid,tid,4)


def test_turn_page_digest_matches_full_view_and_changes_with_retry_lineage(client):
    cid = uuid4()
    path = f"/api/live/agent/worlds/world-one/conversations/{cid}/turns"
    page = {
        "schema": "dmb_conversation_library_turns_v3",
        "world_id": "world-one",
        "conversation_id": str(cid),
        "next_before_sequence": 51,
        "turns": [{"sequence": 51, "assistant_text": "Saved 🐉", "retry_context": None}],
    }
    client.service.read_turns.return_value = page
    assert client.client.get(path).json() == page
    full = client.client.get(path, params={"view": "full", "before_sequence": 101}).json()
    compact = client.client.get(path, params={"view": "digest", "before_sequence": 101}).json()
    assert full == {**page, "page_sha256": compact["page_sha256"]}
    assert len(compact["page_sha256"]) == 64
    assert compact["next_before_sequence"] == 51
    assert "turns" not in compact
    client.service.read_turns.assert_called_with("world-one", cid, limit=50, before_sequence=101, statement_authorizer=ANY)

    page["turns"][0]["retry_context"] = {"successor_id": str(uuid4())}
    changed = client.client.get(path, params={"view": "digest"}).json()
    assert changed["page_sha256"] != compact["page_sha256"]
    assert client.client.get(path + "?view=digest&view=full").status_code == 422


def test_conversation_warmup_only_after_authorized_newest_page(client, monkeypatch):
    url = "/api/live/agent/worlds/world-one/conversations/active/messages"
    warmup = routes.conversation_warmup
    assert {
        "apps.live_control_server.services.plan_jev_harness",
        "apps.live_control_server.services.play_jev_harness",
        "apps.live_control_server.services.conversation_graph_write",
        "apps.live_control_server.services.conversation_document_edit",
        "apps.live_control_server.services.native_authored_references",
        "application_state.agent_conversation.native_plan_session",
    }.issubset(warmup._MODULES)
    name = warmup._MODULES[0]
    modules = {}
    monkeypatch.setattr(warmup, "sys", SimpleNamespace(modules=modules))
    def fake_import(module):
        if module == name and not modules:
            raise ImportError("unavailable")
        modules[module] = object()

    load = Mock(side_effect=fake_import)
    monkeypatch.setattr(warmup, "import_module", load)
    assert TestClient(client.app).get(url).status_code == 403
    assert client.client.get(url, params={"before_sequence": 3}).status_code == 200
    assert client.client.get(url, params={"limit": 1}).status_code == 200
    load.assert_not_called()
    # Import errors after delivery must not break empty or subsequent chats.
    assert client.client.get(url).json() == {"messages": []}
    assert list(modules) == list(warmup._MODULES[1:])
    load.reset_mock()
    assert client.client.get(url).status_code == 200
    assert client.client.get(url).status_code == 200
    load.assert_called_once_with(name)


def test_conversation_warmup_skips_concurrent_import(monkeypatch):
    warmup = routes.conversation_warmup
    monkeypatch.setattr(warmup, "sys", SimpleNamespace(modules={}))
    load = Mock()
    monkeypatch.setattr(warmup, "import_module", load)
    with warmup._lock:
        warmup._load()
    load.assert_not_called()
    warmup._load()
    assert load.call_count == len(warmup._MODULES)


def test_adventure_warms_once_per_selection_and_retries_failed_reads(client, monkeypatch):
    cid = uuid4()
    row = {"turn_id": str(uuid4()), "revision": 2, "status": "completed",
           "provenance": {"surface_id": "plan"}}
    page = {"active_conversation_id": str(cid), "pointer_revision": 4, "messages": [row]}
    client.service.read_active_messages.return_value = page
    pointer = SimpleNamespace(active_conversation_id=cid, revision=3)
    service = Mock()
    service.get_world_pointer.return_value = pointer
    service.opening_context.side_effect = [RuntimeError("unavailable"), [], [], []]
    monkeypatch.setattr(routes, "_dialogue_warmup_snapshots", routes.OrderedDict())
    monkeypatch.setattr(routes, "_conversation_service", lambda request: service)
    url = "/api/live/agent/worlds/world-one/conversations/active/messages"

    def read(**params):
        assert client.client.get(url, params=params).json() == page

    read(before_sequence=12)
    read(limit=5)
    row["status"] = "running"
    read()
    service.get_world_pointer.assert_not_called()
    row["status"] = "completed"
    read()
    service.opening_context.assert_not_called()
    pointer.revision = 4
    read()
    service.opening_context.assert_called_once_with("world-one", cid)
    read()
    row["turn_id"] = str(uuid4())
    read()
    assert service.opening_context.call_count == 2
    pointer.revision = page["pointer_revision"] = 5
    read()
    assert service.opening_context.call_count == 3
    service.list_build_dialogue.assert_not_called()

    page["messages"].insert(0, {**row, "turn_id": str(uuid4()), "provenance": {"surface_id": "build"}})
    pointer.revision = page["pointer_revision"] = 6
    read()
    row["turn_id"] = str(uuid4())
    read()
    assert service.opening_context.call_count == 4
    service.list_turns.assert_not_called()
    assert service.list_build_dialogue.call_count == 2


def test_mixed_opening_primes_adventure_beyond_build_window(client, monkeypatch):
    cid = uuid4()
    def message(surface):
        return {"turn_id": str(uuid4()), "revision": 2, "status": "completed",
                "provenance": {"surface_id": surface}}

    rows = [message("plan")] + [message("build") for _ in range(6)]
    page = {"active_conversation_id": str(cid), "pointer_revision": 4, "messages": rows}
    client.service.read_active_messages.return_value = page
    service = Mock()
    service.get_world_pointer.return_value = SimpleNamespace(active_conversation_id=cid, revision=4)
    monkeypatch.setattr(routes, "_dialogue_warmup_snapshots", routes.OrderedDict())
    monkeypatch.setattr(routes, "_conversation_service", lambda request: service)
    url = "/api/live/agent/worlds/world-one/conversations/active/messages"
    rows[-1]["status"] = "running"
    assert client.client.get(url).json() == page
    service.get_world_pointer.assert_not_called()
    rows[-1]["status"] = "completed"
    assert client.client.get(url).json() == page
    rows.append(message("build"))
    assert client.client.get(url).json() == page
    service.opening_context.assert_called_once_with("world-one", cid)
    assert service.list_build_dialogue.call_count == 2


def test_composer_warm_checks_current_pointer_without_returning_messages(client, monkeypatch):
    cid = uuid4()
    pointer = SimpleNamespace(active_conversation_id=cid, revision=4)
    service = SimpleNamespace(get_world_pointer=Mock(return_value=pointer), opening_context=Mock(), list_build_dialogue=Mock())
    monkeypatch.setattr(routes, "_dialogue_warmup_snapshots", routes.OrderedDict())
    monkeypatch.setattr(routes, "_conversation_service", lambda request: service)
    url = "/api/live/agent/worlds/world-one/conversations/active/messages"
    query = {"warm_conversation": str(cid), "warm_revision": 4}
    assert client.client.get(url, params=query, headers={"Authorization": "Bearer invalid"}).status_code in (401, 403)
    assert client.client.get(url, params=query | {"limit": 10}).status_code == 422
    assert client.client.get(url, params={"warm_revision": 4}).status_code == 422
    assert client.client.get(url, params={"warm_surface": "build"}).status_code == 422
    assert client.client.get(url, params=query | {"warm_surface": "unknown"}).status_code == 422
    service.get_world_pointer.assert_not_called()
    for change in ({"warm_revision": 3}, {"warm_conversation": str(uuid4())}):
        assert client.client.get(url, params=query | change).status_code == 204
    service.opening_context.assert_not_called()
    for _ in range(2):
        response = client.client.get(url, params=query)
        assert response.status_code == 204 and not response.content
    service.opening_context.assert_called_once_with("world-one", cid)
    build = query | {"warm_surface": "build"}
    assert client.client.get(url, params=build | {"warm_revision": 3}).status_code == 204
    service.list_build_dialogue.assert_not_called()
    for _ in range(2):
        response = client.client.get(url, params=build)
        assert response.status_code == 204 and not response.content
    service.list_build_dialogue.assert_called_once_with("world-one", cid)
    service.opening_context.assert_called_once()
    client.service.read_active_messages.assert_not_called()
