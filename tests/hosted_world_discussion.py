"""Exercise real hosted World request checks with offline DMS and provider transports."""
from contextlib import contextmanager
import asyncio
import json
from hashlib import sha256
from types import SimpleNamespace
from uuid import uuid4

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


async def check_hosted_history(app, headers, saved, read_id, expected, monkeypatch, *, session=False, page_read=None):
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
        current = await client.get(selection)
        assert current.status_code == 200, current.text
        assert current.json()["active_conversation_id"] == saved["conversation_id"]
        row, = (await client.get(history)).json()["messages"]
        for field in ("sequence", "turn_id", "user_text", "assistant_text", "status", "citation_preview"):
            assert row[field] == saved[field]
        assert (await client.get(lookup)).json()["saved_turn"] == saved
        evidence = (await client.get(passage)).json()
        if session:
            segment, = saved["citation_preview"]["answer_segments"]
            assert evidence == dict(world_id="managed", turn_id=saved["turn_id"], read_id=str(read_id),
                segment_index=0, source="scene_note", title=segment["title"], ended_at=segment["ended_at"],
                record_sha256=segment["record_sha256"], quote=expected)
            passage += "?include_context=true"
            assert (await client.get(passage)).json() == evidence
            passage += "&include_related=true"
            assert (await client.get(passage)).json() == dict(
                evidence, related_indices=[])
            for other in (passage.replace("/0/", "/1/"), passage.replace(str(read_id), str(uuid4()))):
                mismatch = await client.get(other)
                assert mismatch.status_code == 409 and expected not in mismatch.text
        else:
            segment = row["citation_preview"]["answer_segments"][0]
            page = page_read.page
            assert segment["kind"] == "related_page_claim"
            assert segment["read_id"] == str(read_id) == str(page_read.read_id)
            assert segment["page"] == page.model_dump(mode="json")
            raw = page_read.markdown.encode()
            assert sha256(raw).hexdigest() == page.content_sha256
            excerpt = expected.encode()
            start = raw.index(excerpt)
            assert raw.count(excerpt) == 1
            span = dict(start_byte=start, end_byte=start + len(excerpt), content_sha256=sha256(excerpt).hexdigest())
            assert segment["passages"] == [span]
            assert evidence == dict(
                schema="dmb_agent_related_page_passage_read_v1", world_id="managed", turn_id=saved["turn_id"],
                read_id=str(read_id), segment_index=0, title=f"{page.title} · saved revision {page.registry_revision}",
                passages=[span], excerpts=[expected],
            )
            invalid = [passage.replace("segment_index=0", "segment_index=999"),
                       passage.replace(str(read_id), str(uuid4()))]
            from application_state.agent_conversation.native_execution import FocusedRecapRead
            if isinstance(page_read, FocusedRecapRead):
                invalid.append(passage.split("?")[0])
            for path in invalid:
                mismatch = await client.get(path)
                assert mismatch.status_code == 409 and expected not in mismatch.text

            # Transfer ownership after materialization but before the response leaves the route.
            from apps.live_control_server.services import build_related_pages
            original_open = build_related_pages.open_page
            opened = []

            with monkeypatch.context() as transfer:
                def transfer_after_open(*args, **kwargs):
                    result = original_open(*args, **kwargs)
                    opened.append(result)
                    transfer.setattr(hosted_native_graph_access.catalog, "get_world_owner", lambda _: "peer")
                    return result

                transfer.setattr(build_related_pages, "open_page", transfer_after_open)
                denied = await client.get(passage)
                assert opened == [evidence]
                assert denied.status_code == 403
                assert expected not in denied.text and page.content_sha256 not in denied.text
                assert span["content_sha256"] not in denied.text and page.title not in denied.text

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
