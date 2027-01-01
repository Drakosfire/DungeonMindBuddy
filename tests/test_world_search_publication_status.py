import asyncio
from types import SimpleNamespace

import httpx

from application_state.ingest import document_search_work
from apps.live_control_server.routes import agent
from tests.hosted_world_discussion import hosted_discussion


def test_hosted_search_publication_status_reads_only_the_owned_queue(monkeypatch, tmp_path):
    lookups = []

    statuses = iter(("saved_changes", "binding_recheck", "current"))

    def publication_status(world_id):
        lookups.append(world_id)
        return next(statuses)

    monkeypatch.setattr(document_search_work, "document_search_publication_status", publication_status)
    monkeypatch.setattr(agent, "_managed_world_root", lambda: tmp_path)
    with hosted_discussion(monkeypatch) as (app, headers):
        monkeypatch.setattr(agent, "get_world_container", lambda world: SimpleNamespace(world_id=world))

        async def read_status():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=headers["Origin"], headers=headers,
            ) as client:
                path = "/api/live/agent/worlds/managed/search-publication"
                for pending, pending_saved_changes in ((True, True), (True, False), (False, False)):
                    response = await client.get(path)
                    assert response.status_code == 200, response.text
                    assert response.json() == {
                        "pending": pending, "pending_saved_changes": pending_saved_changes,
                    }
                denied = await client.get("/api/live/agent/worlds/other/search-publication")
                assert denied.status_code in {403, 404}

        asyncio.run(read_status())
    assert lookups == ["managed"] * 3
