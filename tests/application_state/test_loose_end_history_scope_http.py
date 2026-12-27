"""Historical recap coverage uses only authorized committed revisions and the selected cutoff."""

from application_state.content import pages
from tests.application_state.test_loose_ends_http import OWNER, WORLD, _client, _seed

CATALOG = WORLD + "/history/catalog"
REVIEW = WORLD + "/history/review"


def _save(world, campaign, session, title, markdown, *, document_class="recap"):
    metadata = pages.PageMetadata(document_class=document_class,
                                  recap_campaign_id=campaign if document_class == "recap" else None,
                                  recap_session=session if document_class == "recap" else None)
    page = pages.create_page(world_id=world, title=title, metadata=metadata)
    return pages.commit_page(
        str(page.page.work_object_id), markdown, world_id=world, expected_revision=page.page.object_revision,
        expected_working_copy_revision=None,
    )


def test_ordered_history_scope_clips_the_exact_revision_and_reports_gaps(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    world = "lantern-reach"
    _save(world, "old", 1, "First bridge crossing", "A gift was promised.")
    _save(world, "old", 3, "Bridge crossing follow-up", "A box was set aside.")
    _save(world, "old", 3, "Another account", "A second witness remembers a sack.")
    _save(world, "new", 1, "Quiet morning", "The recipient was seen at the quay.")
    terminal, revision = _save(world, "new", 2, "Council meeting",
                               "Lanterns dimmed. The Council summoned them. The sealed verdict is AFTER CUTOFF.")
    _save(world, "new", 2, "Unordered secondary recap", "OTHER ACCOUNT AFTER UNKNOWN POINT.")
    _save(world, "new", 3, "Following day", "LATER SESSION CONTENT.")
    _save(world, "new", 1, "Clockmaker’s agenda", "PLANNING ONLY.", document_class="lore")
    _save("river-reach", "old", 2, "Other World", "FOREIGN WORLD CONTENT.")
    terminal_id = str(terminal.page.work_object_id)
    draft_basis = pages.snapshot_page(terminal_id, world_id=world)
    pages.save_draft(terminal_id, "UNSAVED DRAFT CONTENT.", world_id=world, expected_revision=draft_basis.page.object_revision,
                     expected_working_copy_revision=draft_basis.working_copy_revision)

    order = [
        {"campaign_id": "old", "first_session": 1, "last_session": 3},
        {"campaign_id": "new", "first_session": 1, "last_session": 2},
    ]
    cutoff = {"document_id": str(terminal.page.work_object_id),
              "work_revision_id": str(revision.work_revision_id), "through": "The Council summoned them."}
    request = {"campaigns": order, "cutoff": cutoff}

    catalog = client.get(CATALOG, headers=OWNER)
    assert catalog.status_code == 200, catalog.text
    assert all(item["title"] not in {"Other World", "Clockmaker’s agenda"} for item in catalog.json())
    assert "AFTER CUTOFF" not in catalog.text

    denied = {"Origin": OWNER["Origin"], "X-Test-Subject": "player"}
    assert client.get(CATALOG, headers=denied).status_code == 403
    assert client.post(REVIEW, headers=denied, json=request).status_code == 403
    response = client.post(REVIEW, headers=OWNER, json=request)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    earlier, following = response.json()["campaigns"]
    assert earlier["campaign"] == order[0]
    assert following["campaign"] == order[1]
    assert earlier["gaps"] == [{"first_session": 2, "last_session": 2}]
    assert earlier["unsequenced_sessions"] == [3]
    assert [item["session"] for item in earlier["recaps"]] == [1, 3, 3]
    assert following["gaps"] == []
    assert following["recaps"][-1]["included_text"] == "Lanterns dimmed. The Council summoned them."
    assert following["recaps"][-1]["work_revision_id"] == str(revision.work_revision_id)
    assert following["recaps"][-1]["clipped"] is True
    assert response.json()["excluded_final_recaps"] == 1
    for marker in ("AFTER CUTOFF", "OTHER ACCOUNT", "LATER SESSION", "PLANNING ONLY", "FOREIGN WORLD", "UNSAVED DRAFT"):
        assert marker not in response.text


def test_invalid_or_stale_cutoff_cannot_widen_the_review(application_state_dsn, monkeypatch):
    _seed(application_state_dsn)
    client = _client(monkeypatch)
    world = "lantern-reach"
    final, revision = _save(world, "north", 1, "Boundary recap", "Repeated. Repeated. Terminal.")
    campaign = {"campaign_id": "north", "first_session": 1, "last_session": 1}
    target = {"document_id": str(final.page.work_object_id), "work_revision_id": str(revision.work_revision_id)}
    payload = {"campaigns": [campaign], "cutoff": {**target, "through": "Repeated."}}
    repeated = client.post(REVIEW, headers=OWNER, json=payload)
    assert repeated.status_code == 422
    assert "Terminal" not in repeated.text
    assert client.post(REVIEW, headers=OWNER, json={**payload, "campaigns": [campaign, campaign]}).status_code == 422

    document_id = str(final.page.work_object_id)
    basis = pages.snapshot_page(document_id, world_id=world)
    pages.commit_page(document_id, "Different text.", world_id=world, expected_revision=basis.page.object_revision,
                      expected_working_copy_revision=basis.working_copy_revision)
    stale = client.post(REVIEW, headers=OWNER, json={**payload, "cutoff": {**target, "through": "Terminal."}})
    assert stale.status_code == 409
    assert "Different text." not in stale.text

    wide = client.post(REVIEW, headers=OWNER, json={"campaigns": [{**campaign, "last_session": 2147483647}]})
    assert wide.status_code == 200
    assert wide.json()["campaigns"][0]["gaps"] == [{"first_session": 2, "last_session": 2147483647}]
