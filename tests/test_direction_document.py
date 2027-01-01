"""Exercise actual App constraints, Content revisions and World isolation."""

import pytest

from application_state.content import direction
from application_state.errors import ApplicationStateConflictError, ApplicationStateNotFoundError
from application_state.unit_of_work import checked_unit_of_work
from application_state.world_catalog.service import create_world

pytestmark = pytest.mark.usefixtures("application_state_dsn")


def allow(world):
    assert world


def put(conn, world, revision, text, enabled=True, **options):
    return direction.save(conn, world, expected_revision=revision, markdown=text, enabled=enabled,
                          authorize_world=allow, authorize_commit=lambda *_: None, **options)


def test_document():
    world = create_world(name="Direction").record.world_id
    other = create_world(name="Other").record.world_id
    with checked_unit_of_work() as conn:
        assert direction.read(conn, world, authorize_world=allow) is None
        first = put(conn, world, 0, "Sincere absurdity")
        assert first.enabled
        assert direction.read(conn, other, authorize_world=allow) is None
        off = put(conn, world, first.document.object_revision, first.revision.markdown, False)
        assert not off.enabled and off.revision == first.revision
        with pytest.raises(ApplicationStateConflictError):
            put(conn, world, first.document.object_revision, "stale")
        second = put(conn, world, off.document.object_revision, "Lyrical", False)
        original = first.revision.work_revision_id
        with pytest.raises(ApplicationStateNotFoundError):
            put(conn, other, 0, "", restore=original)
        restored = put(conn, world, second.document.object_revision, "", restore=original)
        assert not restored.enabled
        assert restored.document.work_object_id == first.document.work_object_id
        assert restored.revision.markdown == first.revision.markdown
        assert restored.revision.work_revision_id != original
        assert direction.history(conn, world, authorize_world=allow) == [
            restored.revision, second.revision, first.revision]
        assert not conn.execute("SELECT 1 FROM content.page_metadata WHERE work_object_id=%s",
                                (first.document.work_object_id,)).fetchone()


def test_denied():
    world = create_world(name="Private direction").record.world_id

    def deny(*_):
        raise PermissionError

    with pytest.raises(PermissionError), checked_unit_of_work() as conn:
        direction.save(conn, world, expected_revision=0, markdown="private", enabled=True,
                       authorize_world=allow, authorize_commit=deny)
    with checked_unit_of_work() as conn:
        assert direction.read(conn, world, authorize_world=allow) is None
        with pytest.raises(PermissionError):
            direction.history(conn, world, authorize_world=deny)


def test_build_round_trip(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from apps.live_control_server.routes import creative_direction as api

    world = create_world(name="Round trip").record.world_id
    monkeypatch.setattr(api, "enforce_native_graph_gm", lambda _: None)
    app = FastAPI()
    app.include_router(api.router)
    path = f"/api/live/worlds/{world}/creative-direction"
    with TestClient(app) as client:
        assert client.get(path).json() is None
        first = dict(expected_revision=0, markdown="The sea sings.", enabled=True)
        saved = client.post(path, json=first)
        assert saved.status_code == 200, saved.text
        assert client.get(path).json() == saved.json()
        assert client.post(path, json=first).status_code == 409
        assert client.get(path + "/history").json() == [saved.json()["revision"]]
        assert client.post(path, json=dict(first, world_id="other")).status_code == 422


def test_direction_pinned():
    from types import SimpleNamespace
    import json
    from application_state.agent_conversation.direction_binding import DirectionPin, bind, verify
    from application_state.agent_conversation.domain_link import DomainLinkV1
    from application_state.agent_conversation.native_retrieval import NativeRetrievalAuthorizedV1
    from application_state.agent_conversation.response_prompt import ResponsePrompt, VOICE

    world = create_world(name="Pinned").record.world_id
    adapter = SimpleNamespace(fence=SimpleNamespace(turn=SimpleNamespace(world_id=world)),
                              authorize_saved_context=lambda _: None)
    def selected(name):
        event = NativeRetrievalAuthorizedV1.model_construct(domain_step=DomainLinkV1.model_construct(selected=name))
        return SimpleNamespace(policy=SimpleNamespace(action=SimpleNamespace(surface_id="world")), events=[event])

    with checked_unit_of_work() as conn:
        first = put(conn, world, 0, "The sea sings")
    prompt = ResponsePrompt((VOICE,))
    for domain in ("remember", "understand", "run"):
        assert bind(prompt, adapter, selected(domain), None) == (prompt, None)
    execution = selected("imagine")
    rendered, pin = bind(prompt, adapter, execution, None)
    assert pin == DirectionPin(document_id=first.document.work_object_id, revision_id=first.revision.work_revision_id)
    wire = json.dumps(dict(instructions=rendered.instructions))
    with checked_unit_of_work() as conn:
        verify(conn, world, execution, pin, wire, replay=False)
        with pytest.raises(ApplicationStateConflictError, match="tool selection"):
            verify(conn, world, execution, pin, json.dumps(dict(
                instructions=rendered.instructions, tools=[{"name": "read_source"}])), replay=False)
        with pytest.raises(ApplicationStateConflictError):
            verify(conn, world, execution, pin, wire.replace("sings", "cries"), replay=False)
        put(conn, world, first.document.object_revision, "The sea laughs")
    with checked_unit_of_work() as conn:
        with pytest.raises(ApplicationStateConflictError):
            verify(conn, world, execution, pin, wire, replay=False)
        verify(conn, world, execution, pin, wire, replay=True)
    assert bind(prompt, adapter, execution, SimpleNamespace(creative_direction=pin)) == (rendered, pin)
    assert "laughs" in bind(prompt, adapter, execution, None)[0].instructions
    adapter.authorize_saved_context = None
    with pytest.raises(ApplicationStateConflictError):
        bind(prompt, adapter, execution, SimpleNamespace(creative_direction=pin))


def test_direction_draft(monkeypatch):
    import json

    import httpx
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from apps.live_control_server.routes import creative_direction as api
    from apps.live_control_server.services import plan_jev_writer
    from application_state.content.pages import create_committed_lore_page

    world = create_world(name="Starting point").record.world_id
    other = create_world(name="Private").record.world_id
    with checked_unit_of_work() as conn:
        page, _ = create_committed_lore_page(conn, world_id=world, title="Market",
                                              markdown="The rain sings. Private notes.")
    example = dict(document_id=str(page.page.work_object_id), revision=page.page.object_revision,
                   excerpt="The rain sings.")
    monkeypatch.setattr(api, "enforce_native_graph_gm", lambda _: None)
    provider = plan_jev_writer.PlanWriterProvider
    wires = []
    output = dict(reply="Try this.", draft="Let weather speak.")

    discard = False

    def respond(request):
        if discard:
            with checked_unit_of_work() as conn:
                conn.execute("UPDATE content.work_object SET status='discarded' WHERE work_object_id=%s",
                             (page.page.work_object_id,))
        wire = json.loads(request.content)
        wires.append(wire)
        return httpx.Response(200, json=dict(id="resp_test", object="response", created_at=1,
            status="completed", model=wire["model"], output=[dict(type="message", id="msg_test",
                role="assistant", status="completed",
                content=[dict(type="output_text", text=json.dumps(output), annotations=[])])],
            usage=dict(input_tokens=90, output_tokens=32, total_tokens=122,
                       input_tokens_details=dict(cached_tokens=0), output_tokens_details=dict(reasoning_tokens=0))))

    monkeypatch.setattr(plan_jev_writer, "PlanWriterProvider",
                        lambda **kw: provider(api_key="test", transport=httpx.MockTransport(respond), **kw))
    app = FastAPI()
    app.include_router(api.router)
    path = f"/api/live/worlds/{world}/creative-direction"
    with TestClient(app) as client:
        draft = path + "/draft"
        assert client.post(draft, json={"answers": {}}).status_code == 422
        assert client.post(draft.replace(world, other), json=dict(example=example)).status_code == 409
        for update in [dict(revision=999), dict(excerpt="imagined")]:
            assert client.post(draft, json=dict(example=example | update)).status_code == 409
        assert client.post(draft.replace(world, "missing"), json=dict(question="Hi")).status_code == 404
        assert not wires
        response = client.post(draft, json=dict(example=example, answers=dict(mood="warm")))
        assert response.headers["cache-control"] == "no-store"
        assert response.json()["result"] == output
        assert not response.json()["trace"]["gaps"]
        wire, = wires
        assert wire["tools"] == [] and "Private notes" not in str(wire)
        state = json.loads(wire["input"][0]["content"])
        assert state["selected_style_example"] == example["excerpt"]
        assert state["answers"]["mood"] == "warm"
        history = [dict(question="Draft it", **output)]
        output.update(draft=None)
        question = dict(history=history, question="What else could sing?")
        assert client.post(draft, json=question).json()["result"] == output
        assert json.loads(wires[-1]["input"][0]["content"])["history"] == history
        output.update(reply="")
        assert client.post(draft, json=question).json()["result"] is None
        assert client.get(path).json() is None and len(wires) == 3
        discard = True
        output.update(reply="Stale")
        assert client.post(draft, json=dict(example=example)).status_code == 409
        assert len(wires) == 4
        assert client.post(draft, json=dict(example=example)).status_code == 409
        assert len(wires) == 4
