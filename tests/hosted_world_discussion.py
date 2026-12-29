"""Exercise real hosted World request checks with offline DMS and provider transports."""
from contextlib import contextmanager
import asyncio
import json
from types import SimpleNamespace

import httpx


@contextmanager
def hosted_discussion(monkeypatch):
    from apps.live_control_server.main import create_app
    from apps.live_control_server.services import hosted_auth, hosted_native_graph_access
    from apps.live_control_server.services.dms_principal import DmsPrincipalResolver

    origin = "https://buddy.example.test"
    monkeypatch.setenv(hosted_auth.DEPLOYMENT_ENVIRONMENT_ENV, "production")
    monkeypatch.setenv(hosted_auth.AUTH_MODE_ENV, "hosted_dms")
    monkeypatch.setenv(hosted_auth.TRUSTED_FRONTEND_ORIGINS_ENV, origin)
    monkeypatch.setenv(hosted_auth.HOSTED_WORLD_ACCESS_ENV, json.dumps({"managed": ["owner", "peer"]}))
    monkeypatch.setattr(hosted_native_graph_access.catalog, "get_world_owner",
                        lambda world: "owner" if world == "managed" else None)

    # History loads the container, including after a simulated ownership transfer.
    def container(world, *, required_owner_subject=None):
        owner = hosted_native_graph_access.catalog.get_world_owner(world)
        if required_owner_subject is not None and owner != required_owner_subject:
            raise hosted_native_graph_access.WorldContainerRegistryError("Unknown World")
        return SimpleNamespace(world_id=world, owner_subject=owner)

    monkeypatch.setattr(hosted_native_graph_access, "get_world_container", container)

    def identity(request):
        assert str(request.url) == "https://dms.example.test/api/auth/current-user"
        subject = {"dungeonmind_session=one": "owner", "dungeonmind_session=two": "peer"}
        return httpx.Response(200, json={"sub": subject[request.headers["cookie"]]})

    app = create_app()
    dms = httpx.AsyncClient(transport=httpx.MockTransport(identity))
    app.state.dms_principal_resolver = DmsPrincipalResolver(api_origin="https://dms.example.test", http_client=dms)
    try:
        yield app, {"Origin": origin, "Cookie": "dungeonmind_session=one"}
    finally:
        asyncio.run(dms.aclose())


async def check_hosted_history(app, headers, saved, read_id, expected, monkeypatch, *, session=False):
    from apps.live_control_server.services import hosted_native_graph_access

    scope = "/api/live/agent/worlds/managed"
    history = scope + "/conversations/active/messages"
    selection = history + "?view=selection"
    lookup = scope + "/conversations/turn-outcome?client_turn_id=" + saved["client_turn_id"]
    passage = scope + f"/conversation/turns/{saved['turn_id']}/related-pages/{read_id}?segment_index=0"
    if session:
        passage = scope + f"/conversation/turns/{saved['turn_id']}/session-records/0/{read_id}"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                 base_url=headers["Origin"], headers=headers) as client:
        assert (await client.get(selection)).json()["active_conversation_id"] == saved["conversation_id"]
        row, = (await client.get(history)).json()["messages"]
        for field in ("sequence", "turn_id", "user_text", "assistant_text", "status", "citation_preview"):
            assert row[field] == saved[field]
        assert (await client.get(lookup)).json()["saved_turn"] == saved
        evidence = (await client.get(passage)).json()
        if session:
            from uuid import uuid4
            segment, = saved["citation_preview"]["answer_segments"]
            assert evidence == dict(world_id="managed", turn_id=saved["turn_id"], read_id=str(read_id),
                segment_index=0, source="scene_note", title=segment["title"], ended_at=segment["ended_at"],
                record_sha256=segment["record_sha256"], quote=expected)
            for other in (passage.replace("/0/", "/1/"), passage.replace(str(read_id), str(uuid4()))):
                mismatch = await client.get(other)
                assert mismatch.status_code == 409 and expected not in mismatch.text
        else:
            assert evidence["excerpts"] == [expected]

        async def no_access():
            for path in (history, selection, lookup, passage):
                denied = await client.get(path)
                assert denied.status_code == 403
                assert "silver bell" not in denied.text and expected not in denied.text

        # Static grants alone cannot open a thread before or after transfer.
        client.headers["Cookie"] = "dungeonmind_session=two"
        await no_access()
        client.headers["Cookie"] = headers["Cookie"]
        with monkeypatch.context() as transfer:
            transfer.setattr(hosted_native_graph_access.catalog, "get_world_owner", lambda _: "peer")
            await no_access()
