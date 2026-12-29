import asyncio

import httpx

from application_state.ingest import document_search_work
from apps.live_control_server.routes import agent
from apps.live_control_server.services import hosted_native_graph_access
from tests.hosted_world_discussion import hosted_discussion


def test_hosted_search_publication_status_reads_only_the_owned_queue(monkeypatch, tmp_path):
    lookups = []

    def pending(*, world_id, limit):
        assert limit == 1
        lookups.append(world_id)
        return [object()] if len(lookups) == 1 else []

    monkeypatch.setattr(document_search_work, "pending_document_search_work", pending)
    monkeypatch.setattr(agent, "_managed_world_root", lambda: tmp_path)
    with hosted_discussion(monkeypatch) as (app, headers):
        monkeypatch.setattr(agent, "get_world_container", hosted_native_graph_access.get_world_container)

        async def read_status():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=headers["Origin"], headers=headers,
            ) as client:
                path = "/api/live/agent/worlds/managed/search-publication"
                indexing = await client.get(path)
                ready = await client.get(path)
                assert indexing.status_code == 200, indexing.text
                assert indexing.json() == {"pending": True}
                assert ready.status_code == 200 and ready.json() == {"pending": False}
                denied = await client.get("/api/live/agent/worlds/other/search-publication")
                assert denied.status_code in {403, 404}

        asyncio.run(read_status())
    assert lookups == ["managed", "managed"]
