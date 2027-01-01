from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from application_state.combat_encounters.types import (
    AddGeneratedStatblockRequest,
    CombatEncounterDraft,
    SaveCombatEncounterRequest,
)

pytest_plugins = ["tests.application_state.conftest"]


@pytest.fixture
def client(application_state_dsn: str, monkeypatch: pytest.MonkeyPatch):
    from apps.live_control_server.routes import combat_encounters as route
    from apps.live_control_server.services.managed_world_graph_projection import (
        VerifiedManagedWorldBinding,
    )

    repo = Path(__file__).resolve().parents[1]
    resolved: list[tuple[str, Path]] = []
    monkeypatch.setattr(route, "repo_root", lambda: repo)
    monkeypatch.setattr(route, "managed_world_data_root", lambda root: root)

    def resolve(world_id: str, *, root: Path | None = None):
        assert root == repo
        resolved.append((world_id, root))
        return VerifiedManagedWorldBinding(
            managed_world_id=world_id,
            native_world_id=f"native-{world_id}",
            binding_version=1,
            source_root_relpath=f"corpus/{world_id}",
        )

    monkeypatch.setattr(route, "resolve_managed_world_binding", resolve)
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_MODE", "local_operator")
    monkeypatch.setenv("DMB_AGENT_GRAPH_AUTH_ENVIRONMENT", "development")
    monkeypatch.setenv("DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN", "test-combat-local-operator-token-123456")
    app = FastAPI()
    app.include_router(route.router)
    with TestClient(app, client=("127.0.0.1", 50000), headers={"Authorization": "Bearer test-combat-local-operator-token-123456"}) as test_client:
        yield test_client, resolved


def _create(client: TestClient, title: str = "Mireward Gate") -> dict:
    response = client.post(
        "/api/live/combat/encounters",
        params={"world_id": "elderwyld"},
        json={"title": title, "campaign_id": "longmont-c2", "session": 29},
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("campaign_id", ["", "   "])
@pytest.mark.parametrize("session", [None, 29])
def test_create_rejects_blank_campaign_before_database_write(
    client, campaign_id, session
) -> None:
    test_client, _ = client
    before = test_client.get(
        "/api/live/combat/encounters", params={"world_id": "elderwyld"}
    )
    body = {"title": "Invalid campaign scope", "campaign_id": campaign_id}
    if session is not None:
        body["session"] = session

    response = test_client.post(
        "/api/live/combat/encounters",
        params={"world_id": "elderwyld"},
        json=body,
    )

    assert response.status_code == 422
    assert "campaign_id must not be blank" in response.text
    after = test_client.get(
        "/api/live/combat/encounters", params={"world_id": "elderwyld"}
    )
    assert after.json() == before.json() == []


def test_create_preserves_explicit_dnd5e_and_legacy_ruleset_pins(client) -> None:
    test_client, _ = client
    legacy = _create(test_client)
    query = {"world_id": "elderwyld"}
    base = "/api/live/combat/encounters"
    response = test_client.post(base, params=query, json={
        "title": "Mireward Reach Wall", "campaign_id": "longmont-c2", "session": 26,
        "ruleset_id": "dnd5e.manual-tracking",
    })
    assert response.status_code == 200, response.text
    dnd = response.json()
    assert dnd["ruleset"]["config_id"] == "dnd5e.manual-tracking"
    assert dnd["ruleset"]["system_id"] == "dnd5e"
    assert dnd["ruleset"]["edition_id"] == "5e"
    assert legacy["ruleset"]["config_id"] == "generic.manual-tracking"
    assert dnd["ruleset_digest"] != legacy["ruleset_digest"]
    for record in (dnd, legacy):
        exact = test_client.get(f"{base}/{record['encounter_id']}", params=query)
        assert exact.status_code == 200, exact.text
        assert exact.json() == record


def test_world_scoped_encounter_http_create_open_save_and_conflict(client) -> None:
    test_client, resolutions = client
    created = _create(test_client)
    encounter_id = created["encounter_id"]
    assert created["world_id"] == "elderwyld"
    assert created["revision"] == 1
    assert created["ruleset"]["config_id"] == "generic.manual-tracking"

    listed = test_client.get(
        "/api/live/combat/encounters", params={"world_id": "elderwyld"}
    )
    opened = test_client.get(
        f"/api/live/combat/encounters/{encounter_id}",
        params={"world_id": "elderwyld"},
    )
    assert listed.status_code == 200
    assert listed.json() == [created]
    assert opened.status_code == 200
    assert opened.json() == created

    draft = {**created["draft"], "title": "The Gate Holds"}
    saved = test_client.put(
        f"/api/live/combat/encounters/{encounter_id}",
        params={"world_id": "elderwyld"},
        json={"expected_revision": 1, "draft": draft},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["revision"] == 2
    assert saved.json()["draft"]["title"] == "The Gate Holds"

    stale = test_client.put(
        f"/api/live/combat/encounters/{encounter_id}",
        params={"world_id": "elderwyld"},
        json={"expected_revision": 1, "draft": {**draft, "title": "Stale"}},
    )
    wrong_world = test_client.get(
        f"/api/live/combat/encounters/{encounter_id}",
        params={"world_id": "conks-and-cons"},
    )
    assert stale.status_code == 409
    assert wrong_world.status_code == 404
    assert all(world_id in {"elderwyld", "conks-and-cons"} for world_id, _ in resolutions)


def test_unverified_world_binding_fails_before_encounter_access(client, monkeypatch) -> None:
    from apps.live_control_server.routes import combat_encounters as route
    from apps.live_control_server.services.managed_world_graph_projection import (
        WorldGraphProjectionServiceError,
    )

    test_client, _ = client

    def reject(_world_id: str, *, root: Path | None = None):
        raise WorldGraphProjectionServiceError(
            "Managed World is not verified by its source root.",
            code="managed_world_unverified",
            status_code=409,
        )

    monkeypatch.setattr(route, "resolve_managed_world_binding", reject)
    response = test_client.get(
        "/api/live/combat/encounters", params={"world_id": "elderwyld"}
    )
    assert response.status_code == 409
    assert response.json()["detail"] == "Managed World is not verified by its source root."


def test_generated_statblock_add_targets_selected_durable_encounter(client, monkeypatch) -> None:
    from apps.live_control_server.services import combat_encounters as combat_service

    test_client, _ = client
    created = _create(test_client, "South Road Ambush")
    encounter_id = created["encounter_id"]
    draft = {
        **created["draft"],
        "entities": [{"id": "guard-1", "name": "Gate Guard", "order": 1}],
    }
    saved = test_client.put(
        f"/api/live/combat/encounters/{encounter_id}",
        params={"world_id": "elderwyld"},
        json={"expected_revision": 1, "draft": draft},
    )
    assert saved.status_code == 200, saved.text

    detail = SimpleNamespace(
        artifact_id="statblock:geomantic-drake",
        draft_id="draft:geomantic-drake",
        title="Geomantic Drake",
        corpus_display_path="corpus/eldyrwild-markdown/Longmont/geomantic-drake.md",
        corpus_file_fingerprint="f" * 64,
        combat_defaults=SimpleNamespace(name="Geomantic Drake", armor_class=15, hit_points=76),
        retrieval={"status": "retrieval_verified", "verified_at": "2026-10-17T00:00:00Z"},
        warnings=[],
    )
    detail_reads: list[str] = []

    def read_detail(**_kwargs):
        detail_reads.append("read")
        return detail

    monkeypatch.setattr(combat_service, "read_generated_statblock", read_detail)

    add_options = {
        "team": "enemy",
        "count": 2,
        "insert_after_entity_id": "guard-1",
        "group_key": "drakes",
    }
    missing_revision = test_client.post(
        f"/api/live/combat/encounters/{encounter_id}/statblocks/{detail.artifact_id}",
        params={"world_id": "elderwyld"},
        json=add_options,
    )
    assert missing_revision.status_code == 422

    stale_before_add = test_client.post(
        f"/api/live/combat/encounters/{encounter_id}/statblocks/{detail.artifact_id}",
        params={"world_id": "elderwyld"},
        json={"expected_revision": 1, **add_options},
    )
    assert stale_before_add.status_code == 409
    assert detail_reads == []
    unchanged_before_add = test_client.get(
        f"/api/live/combat/encounters/{encounter_id}",
        params={"world_id": "elderwyld"},
    ).json()
    assert unchanged_before_add["revision"] == 2
    assert [item["id"] for item in unchanged_before_add["draft"]["entities"]] == ["guard-1"]

    added = test_client.post(
        f"/api/live/combat/encounters/{encounter_id}/statblocks/{detail.artifact_id}",
        params={"world_id": "elderwyld"},
        json={"expected_revision": 2, **add_options},
    )
    assert added.status_code == 200, added.text
    body = added.json()
    assert body["encounter"]["revision"] == 3
    assert detail_reads == ["read"]
    assert [item["order"] for item in body["added_entities"]] == [2, 3]
    assert [item["id"] for item in body["added_entities"]] == [
        item["id"] for item in body["encounter"]["draft"]["entities"][1:]
    ]
    assert body["encounter"]["draft"]["groups"][0]["member_ids"] == [
        item["id"] for item in body["added_entities"]
    ]
    assert body["added_entities"][0]["provenance"][0]["artifact_id"] == detail.artifact_id

    stale_after_add = test_client.post(
        f"/api/live/combat/encounters/{encounter_id}/statblocks/{detail.artifact_id}",
        params={"world_id": "elderwyld"},
        json={"expected_revision": 2, **add_options},
    )
    assert stale_after_add.status_code == 409
    assert detail_reads == ["read"]
    unchanged_after_add = test_client.get(
        f"/api/live/combat/encounters/{encounter_id}",
        params={"world_id": "elderwyld"},
    ).json()
    assert unchanged_after_add["revision"] == 3
    assert unchanged_after_add["draft"] == body["encounter"]["draft"]

    invalid_anchor = test_client.post(
        f"/api/live/combat/encounters/{encounter_id}/statblocks/{detail.artifact_id}",
        params={"world_id": "elderwyld"},
        json={"expected_revision": 3, "insert_after_entity_id": "missing-entity"},
    )
    assert invalid_anchor.status_code == 422
    reopened = test_client.get(
        f"/api/live/combat/encounters/{encounter_id}",
        params={"world_id": "elderwyld"},
    )
    assert reopened.json()["revision"] == 3

    copies = test_client.post(
        f"/api/live/combat/encounters/{encounter_id}/statblocks/{detail.artifact_id}",
        params={"world_id": "elderwyld"},
        json={"expected_revision": 3, "count": 3},
    )
    assert copies.status_code == 200, copies.text
    result = copies.json()
    assert len({actor["id"] for actor in result["added_entities"]}) == 3
    assert result["encounter"]["draft"]["groups"] == body["encounter"]["draft"]["groups"]


def test_current_combat_import_only_groups_on_explicit_request(tmp_path, monkeypatch):
    from apps.live_control_server.services import combat_state

    detail = SimpleNamespace(
        artifact_id="statblock:geomantic-drake",
        draft_id="draft:geomantic-drake",
        title="Geomantic Drake",
        corpus_display_path="corpus/eldyrwild-markdown/Longmont/geomantic-drake.md",
        corpus_file_fingerprint="f" * 64,
        combat_defaults=SimpleNamespace(name="Geomantic Drake", armor_class=15, hit_points=76),
        retrieval={"status": "retrieval_verified", "verified_at": "2026-10-17T00:00:00Z"},
        warnings=[],
    )
    monkeypatch.setattr(combat_state, "read_generated_statblock", lambda **kwargs: detail)

    def add(group_key=None):
        return combat_state.add_generated_statblock_to_combat(
            base=tmp_path, root=tmp_path, packet={"campaign_id": "test", "session": 1},
            artifact_id=detail.artifact_id,
            request=combat_state.AddGeneratedStatblockCombatRequest(count=2, group_key=group_key),
        )

    first = add("guards")
    assert len(first.encounter.groups) == 1
    second = add()
    assert len(second.encounter.entities) == 4
    assert second.encounter.groups == first.encounter.groups


def test_generated_statblock_add_cas_preserves_a_concurrent_save(client, monkeypatch) -> None:
    from apps.live_control_server.services import combat_encounters as combat_service

    test_client, _ = client
    created = _create(test_client, "Concurrent statblock add")
    detail = SimpleNamespace(
        artifact_id="statblock:geomantic-drake",
        draft_id="draft:geomantic-drake",
        title="Geomantic Drake",
        corpus_display_path="corpus/eldyrwild-markdown/Longmont/geomantic-drake.md",
        corpus_file_fingerprint="f" * 64,
        combat_defaults=SimpleNamespace(name="Geomantic Drake", armor_class=15, hit_points=76),
        retrieval={"status": "retrieval_verified", "verified_at": "2026-10-17T00:00:00Z"},
        warnings=[],
    )

    def read_and_concurrently_save(**_kwargs):
        saved = combat_service.save_world_combat_encounter(
            world_id="elderwyld",
            encounter_id=created["encounter_id"],
            request=SaveCombatEncounterRequest(
                expected_revision=created["revision"],
                draft=CombatEncounterDraft(title="Saved during statblock lookup"),
            ),
        )
        assert saved.revision == created["revision"] + 1
        return detail

    monkeypatch.setattr(
        combat_service, "read_generated_statblock", read_and_concurrently_save
    )
    response = test_client.post(
        f"/api/live/combat/encounters/{created['encounter_id']}/statblocks/{detail.artifact_id}",
        params={"world_id": "elderwyld"},
        json={"expected_revision": created["revision"]},
    )

    assert response.status_code == 409
    reopened = test_client.get(
        f"/api/live/combat/encounters/{created['encounter_id']}",
        params={"world_id": "elderwyld"},
    ).json()
    assert reopened["revision"] == created["revision"] + 1
    assert reopened["draft"]["title"] == "Saved during statblock lookup"
    assert reopened["draft"]["entities"] == []


def test_generated_statblock_errors_keep_their_http_status(client, monkeypatch) -> None:
    from apps.live_control_server.services import combat_encounters as combat_service
    from apps.live_control_server.services.statblock_draft_store import (
        StatblockDraftNotFoundError,
    )

    test_client, _ = client
    created = _create(test_client)

    def missing(**_kwargs):
        raise StatblockDraftNotFoundError("generated statblock not found")

    monkeypatch.setattr(combat_service, "read_generated_statblock", missing)
    response = test_client.post(
        f"/api/live/combat/encounters/{created['encounter_id']}/statblocks/statblock%3Amissing",
        params={"world_id": "elderwyld"},
        json={"expected_revision": 1},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "generated statblock not found"


def test_real_generated_statblock_uses_configured_artifact_root_through_save_reopen(client, tmp_path, monkeypatch):
    from apps.live_control_server.services import combat_encounters as service
    from apps.live_control_server.services.statblock_draft_store import store_statblock_draft
    from apps.live_control_server.services.statblock_workbench import build_statblock_workbench_sample_response
    from tests.test_statblock_view import _promote_record
    from hashlib import sha256
    test_client, _ = client
    code, artifacts, session = tmp_path/'code', tmp_path/'artifacts', tmp_path/'session'
    for path in (code, artifacts, session):
        path.mkdir()
    monkeypatch.setenv('DMB_ARTIFACT_DATA_ROOT', str(artifacts))
    monkeypatch.setattr(service, 'repo_root', lambda: code)
    monkeypatch.setattr(service, 'session_dir', lambda: session)
    artifact = build_statblock_workbench_sample_response().artifact
    stored = store_statblock_draft(base=session,campaign_id='synthetic',session=1,artifact=artifact)
    promoted = _promote_record(session, artifacts, stored.model_dump(mode='json'))
    created = _create(test_client, 'Isolated artifact-root acceptance')
    added = test_client.post(f"/api/live/combat/encounters/{created['encounter_id']}/statblocks/{artifact.artifact_id}",
        params={'world_id':'elderwyld'}, json={'expected_revision':1,'count':1,'team':'enemy'})
    assert added.status_code == 200, added.text
    encounter = added.json()['encounter']
    row = encounter['draft']['entities'][0]
    source = artifacts/'corpus/eldyrwild-markdown'/promoted.corpus_relpath
    assert row['corpus_fingerprint'] == sha256(source.read_bytes()).hexdigest()[:32]
    draft = encounter['draft']
    draft['entities'][0]['notes'] = 'Retained after reopen'
    saved = test_client.put(f"/api/live/combat/encounters/{created['encounter_id']}", params={'world_id':'elderwyld'},
        json={'expected_revision':2,'draft':draft})
    assert saved.status_code == 200, saved.text
    reopened = test_client.get(f"/api/live/combat/encounters/{created['encounter_id']}",params={'world_id':'elderwyld'})
    assert reopened.json() == saved.json()
    assert reopened.json()['draft']['entities'][0]['notes'] == 'Retained after reopen'
    # A missing configured repository cannot be repaired from a code-local file.
    decoy = code/'corpus/eldyrwild-markdown'/promoted.corpus_relpath
    decoy.parent.mkdir(parents=True)
    decoy.write_text('Wrong checkout copy',encoding='utf-8')
    monkeypatch.setenv('DMB_ARTIFACT_DATA_ROOT',str(tmp_path/'missing'))
    with pytest.raises(RuntimeError):
        service.add_generated_statblock_to_world_combat_encounter(world_id='elderwyld', encounter_id=created['encounter_id'],
            artifact_id=artifact.artifact_id,request=AddGeneratedStatblockRequest(expected_revision=3,count=1,team='enemy'))


def _manual_world_actor():
    return {"id": "scout-instance-a", "name": "Scout", "team": "ally", "order": 1,
            "source": "manual", "hp": 18, "max_hp": 18, "world_identity": {
                "managed_world_id": "elderwyld", "native_world_id": "native-elderwyld",
                "binding_version": 1, "graph_revision_id": "graph-a", "node_id": "scout-node",
                "label": "Scout", "kind": "npc", "role": "", "campaign_scope": "campaign-c2"}}


def _mock_world_identity(monkeypatch):
    from apps.live_control_server.services import world_creature_selection as creatures
    from application_state.world_mechanics.types import WorldMechanicsTarget
    calls = []
    target=WorldMechanicsTarget(**_manual_world_actor()['world_identity'])
    def read(world,**kwargs):
        calls.append((world,kwargs))
        return creatures.CreatureCatalog('elderwyld','native-elderwyld',1,'graph-a','graph-a',(target,),'complete')
    monkeypatch.setattr(creatures,'catalog',read)
    monkeypatch.setattr(creatures.native,'binding',lambda world:{'native_world_id':'native-elderwyld','binding_version':1})
    return calls


def test_world_assembly_verifies_once_and_preserves_instances_through_http_reopen(client, monkeypatch):
    test_client, _ = client
    calls = _mock_world_identity(monkeypatch)
    created = _create(test_client)
    actor = _manual_world_actor()
    second = {**actor, "id": "scout-instance-b", "order": 2, "hp": 11}
    draft = {**created["draft"], "entities": [actor, second]}
    path = f'/api/live/combat/encounters/{created["encounter_id"]}?world_id=elderwyld'
    saved = test_client.put(path, json={"expected_revision": 1, "draft": draft})
    assert saved.status_code == 200, saved.text
    assert len(calls) == 1
    assert calls[0] == ("elderwyld", {"revision_id":"graph-a"})
    assert saved.json()["draft"]["entities"][0]["ac"] is None
    assert saved.json()["draft"]["entities"][0]["world_identity"] == actor["world_identity"]
    replay = test_client.put(path, json={"expected_revision": 1, "draft": draft})
    assert replay.status_code == 409
    assert len(calls) == 1  # No repeated Graph read for a known stale Save.
    assert test_client.get(path).json() == saved.json()
    updated = saved.json()["draft"]
    updated["entities"][0]["hp"] = 7
    changed = test_client.put(path, json={"expected_revision": 2, "draft": updated})
    assert changed.status_code == 200, changed.text
    assert len(calls) == 1  # Retained source facts need no re-hydration on HP edits.
    assert [e["hp"] for e in changed.json()["draft"]["entities"]] == [7, 11]


@pytest.mark.parametrize("field,value", [("managed_world_id", "other-world"), ("native_world_id", "other-native"),
    ("binding_version", 2), ("label", "Fabricated"), ("node_id", "absent"), ("kind", "location"), ("graph_revision_id", "wrong")])
def test_world_assembly_rejects_identity_tampering_without_writing(client, monkeypatch, field, value):
    test_client, _ = client
    _mock_world_identity(monkeypatch)
    created = _create(test_client)
    actor = _manual_world_actor(); actor["world_identity"][field] = value
    path = f'/api/live/combat/encounters/{created["encounter_id"]}?world_id=elderwyld'
    response = test_client.put(path, json={"expected_revision": 1, "draft": {**created["draft"], "entities": [actor]}})
    assert response.status_code == 422, response.text
    assert test_client.get(path).json() == created


def test_saved_world_identity_cannot_be_rewritten_but_tracker_stats_can(client, monkeypatch):
    test_client, _ = client
    _mock_world_identity(monkeypatch)
    created = _create(test_client)
    path = f'/api/live/combat/encounters/{created["encounter_id"]}?world_id=elderwyld'
    saved = test_client.put(path, json={"expected_revision": 1, "draft": {**created["draft"], "entities": [_manual_world_actor()]}}).json()
    draft = saved["draft"];draft["entities"][0]["world_identity"]["label"] = "Changed after verification"
    refused = test_client.put(path, json={"expected_revision": 2, "draft": draft})
    assert refused.status_code == 422
    assert test_client.get(path).json()["draft"]["entities"][0]["world_identity"]["label"] == "Scout"


def test_combat_requires_native_gm_access(client):
    test_client, _ = client
    test_client.headers.pop("authorization")
    response = test_client.get("/api/live/combat/encounters?world_id=elderwyld")
    assert response.status_code == 401


@pytest.mark.parametrize("field,value", [("statblock_title", "Pretend mechanics"), ("corpus_fingerprint", "unverified"), ("tags", ["generated_statblock"])])
def test_manual_world_identity_cannot_claim_mechanics(client, monkeypatch, field, value):
    test_client, _ = client
    _mock_world_identity(monkeypatch)
    created = _create(test_client); actor = _manual_world_actor(); actor[field] = value
    path = f'/api/live/combat/encounters/{created["encounter_id"]}?world_id=elderwyld'
    refused = test_client.put(path,json={"expected_revision":1,"draft":{**created["draft"],"entities":[actor]}})
    assert refused.status_code == 422, refused.text
    assert test_client.get(path).json() == created


def test_registered_corpus_sheet_is_exact_and_scoped_to_saved_participant(client, tmp_path) -> None:
    from hashlib import sha256
    from application_state.world_catalog.service import create_world
    from apps.live_control_server.services.source_artifact_registry import create_source_artifact_from_workspace_document
    from apps.live_control_server.services.tiptap_markdown_write import (
        TiptapMarkdownWriteCommitRequest,
        TiptapMarkdownWritePrepareRequest,
        commit_tiptap_markdown_write,
        prepare_tiptap_markdown_write,
    )
    from apps.live_control_server.services.workspace_document_registry import create_workspace_document

    test_client, _ = client
    world = "elderwyld"
    create_world(name="Elderwyld")
    page = create_workspace_document(
        tmp_path, title="Recorded sheet", kind="worldbuilding_source", world_id=world,
        campaign_id="longmont-c2", source_domain="worldbuilding", document_class="lore",
        authority_state="draft", visibility_state="internal",
    )
    markdown = "# Recorded sheet\n\nExactly recorded abilities.\n"
    digest = sha256(markdown.encode()).hexdigest()
    write = dict(document_id=page.document_id, markdown=markdown, expected_revision=1, write_mode="source_import")
    prepared = prepare_tiptap_markdown_write(root=tmp_path, request=TiptapMarkdownWritePrepareRequest(**write))
    commit_tiptap_markdown_write(
        root=tmp_path,
        request=TiptapMarkdownWriteCommitRequest(**write, writer_confirm_token=prepared.writer_confirm_token),
    )
    source = create_source_artifact_from_workspace_document(
        tmp_path, document_id=page.document_id, expected_revision=2, expected_content_sha256=digest,
    )

    record = _create(test_client)
    base = f"/api/live/combat/encounters/{record['encounter_id']}"
    sheet = f"{base}/participants/keeper/corpus-sheet"
    draft = record["draft"]
    draft["entities"] = [{
        "id": "keeper", "name": "Keeper", "order": 1, "source": "imported",
        "statblock_artifact_id": source.source_artifact_id, "corpus_fingerprint": "0" * 64, "hp": 4,
    }]
    query = {"world_id": world}
    assert test_client.put(base, params=query, json={"expected_revision": 1, "draft": draft}).status_code == 422
    draft["entities"][0]["corpus_fingerprint"] = digest
    saved = test_client.put(base, params=query, json={"expected_revision": 1, "draft": draft})
    assert saved.status_code == 200, saved.text
    assert saved.json()["draft"]["entities"][0]["hp"] == 4

    read = test_client.get(sheet, params=query)
    assert read.status_code == 200, read.text
    assert read.headers["cache-control"] == "private, no-store"
    assert read.json() == {
        "participant_id": "keeper", "source_artifact_id": source.source_artifact_id,
        "content_sha256": digest, "markdown": markdown,
    }
    assert test_client.get(sheet.replace("/keeper/", "/missing/"), params=query).status_code == 404
    assert test_client.get(sheet, params={"world_id": "other-world"}).status_code == 404
    assert test_client.get(sheet, params=query, headers={"Authorization": ""}).status_code in (401, 403)

    other = test_client.post("/api/live/combat/encounters", params={"world_id": "other-world"}, json={"title": "Other"})
    other_base = f"/api/live/combat/encounters/{other.json()['encounter_id']}"
    refused = test_client.put(
        other_base, params={"world_id": "other-world"}, json={"expected_revision": 1, "draft": draft},
    )
    assert refused.status_code == 404, refused.text


def test_effect_check_survives_save_conflict_and_reopen(client):
    api, _ = client
    created = _create(api)
    path = f"/api/live/combat/encounters/{created['encounter_id']}"
    scope = {"world_id": "elderwyld"}
    active = dict(id="spell", name="Summon", concentration=True, source_id="caster",
                  owner_id=None, target_ids=[], summon_ids=["wolf"], notes="",
                  instructions=[], rounds_left=None)
    pending = dict(id="damage", actor_id="caster", effect_id="spell", instruction_index=None,
                   instruction="Concentration", dc=12, amount="", damage=24)
    effects = dict(active=[active], pending=[pending], recent=[], review_summons=[],
                   cursor=1, processed=2)
    actors = [dict(id="caster", name="Caster", order=1, hp=16),
              dict(id="wolf", name="Wolf", order=2)]
    draft = dict(created["draft"], entities=actors, effects=effects)
    saved = api.put(path, params=scope, json=dict(expected_revision=1, draft=draft))
    assert saved.status_code == 200, saved.text
    stale = api.put(path, params=scope, json=dict(expected_revision=1, draft=created["draft"]))
    assert stale.status_code == 409
    reopened = api.get(path, params=scope).json()["draft"]
    assert reopened["effects"] == effects
    assert reopened["entities"][0]["hp"] == 16


def test_shared_pool_atomic_save_and_stale_spend(client, monkeypatch):
    from uuid import uuid4
    from application_state import player_sheets as sheets
    from apps.live_control_server.services import live_pool as pools, native_graph_explorer as graph
    http, _ = client
    operation = uuid4()
    scope = sheets.Scope(world_id="elderwyld", native_world_id="native")
    sheets.append(scope, pc_id="pc", expected=0, operation_id=operation,
                  sheet=sheets.Sheet(name="Caster", level=6, extraction="manual"), pdf=b"%PDF-test")
    monkeypatch.setattr(graph, "_resolve_binding", lambda world: {"native_world_id": "native"})
    monkeypatch.setattr(pools.storage, "_history", lambda *a: True)
    monkeypatch.setattr(pools, "bind", lambda pair: dict(version="a"*64, name="Test", save="Will", dc=15, rounds=10, initial="A", final="B", ends_on_damage=True, pool=dict(id="pool", capacity=2)))

    def save(record, draft):
        return http.put("/api/live/combat/encounters/"+record["encounter_id"], params={"world_id":"elderwyld"},
                        json=dict(expected_revision=record["revision"], draft=draft))

    def opened():
        encounter = _create(http)
        actor = dict(id="x", name="Caster", order=1, team="pc", source="manual",
                     player_sheet=dict(native_world_id="native", pc_id="pc", revision=1,
                                       operation_id=str(operation), initiative_bonus=None))
        result = save(encounter, dict(encounter["draft"], entities=[actor], active_turn_entity_id="x"))
        assert result.status_code == 200, result.text
        return result.json()

    first, other = opened(), opened()
    receipt = dict(native="native", pc="pc", pool="pool", actor="x", reading="a"*64,
                   sequence=1, starting=2, remaining=1, operation="cast")
    assert save(first, dict(first["draft"], pools=[receipt])).status_code == 409
    root = dict(id="r", name="Test", source_id="x", target_ids=[], summon_ids=[], owner_id=None,
                concentration=True, rounds_left=10, notes="", instructions=[])
    step = dict(action="save", timing="end", whose="target", instruction="Will", amount="", dc=15,
                ends_on_success=True)
    child = dict(root, id="c", owner_id="r", concentration=False, target_ids=["x"], instructions=[step],
                 stages=dict(phase="first", initial="A", final="B", ends_on_damage=True))
    prompt = dict(id="p", effect_id="c", actor_id="x", instruction_index=0, damage=None,
                  dc=15, amount="", instruction="Will")
    effects = dict(active=[root, child], pending=[prompt], recent=[], review_summons=[], cursor=0, processed=0)
    import os
    if not os.getenv("BUDDY_ATTACK_WORKER"):
        from apps.live_control_server.services import attack_worker
        def quote(query):
            q=query["economy"]
            return dict(status="quoted",balances={},choices={"paid":[{"receipts":[
                dict(pool=k,actor="x",units=1,window=q["windows"]["own"],event=q["event"])
                for k in ("action","slot")]}]})
        monkeypatch.setattr(attack_worker, "ask",quote)
    saved = save(first, dict(first["draft"], pools=[receipt], effects=effects))
    assert saved.status_code == 200, saved.text
    current=saved.json()
    assert [r["pool"] for r in current["draft"]["expenditures"]]==["action","slot"]
    assert save(current,dict(current["draft"],expenditures=[])).status_code==422
    assert save(other, dict(other["draft"], pools=[receipt], effects=effects)).status_code == 409
    restored = dict(receipt, operation="rest", sequence=2, starting=1, remaining=2)
    assert save(other, dict(other["draft"], pools=[restored])).status_code == 200
    assert save(saved.json(), dict(saved.json()["draft"], title="After rest")).status_code == 200
    pin = pools.storage.Pin(world_id="elderwyld", native_world_id="native", pc_id="pc",
                            revision=1, owner_id="owner")
    assert pools.inspect_pool(pin, operation)["remaining"] == 2


def _prepared_note(manual, world="watch", *, distinct=False, title="Watch"):
    from application_state.combat_encounters import service
    from application_state.combat_encounters.authored_field import CombatNote
    from application_state.combat_encounters.manual_encounters import (
        CreateManualEncounterRequest, ManualParticipant, SaveManualEncounterRequest,
    )
    from application_state.combat_encounters.manual_profiles import ManualCombatProfile, initial_actor_values
    from application_state.combat_encounters.types import CombatEntity, CreateCombatEncounterRequest

    if manual:
        profile = ManualCombatProfile(profile_id="watch", name="Watch", system_id="watch",
            stats=[dict(field_id="post", label="Post", value_type="text", initial="East")],
            resources=[], pacing=dict(mode="ordered", rounds=False))
        request = CreateManualEncounterRequest(profile=profile, title=title)
        actors = [ManualParticipant(id=k, name="Guard", values=initial_actor_values(profile),
                                    statuses=("Hidden",), notes=k) for k in ("east", "west")]
        save = SaveManualEncounterRequest
    else:
        request = CreateCombatEncounterRequest(title=title)
        actors = [CombatEntity(id=k, name="Guard", order=i, hp=8, conditions=["Hidden"], notes=k)
                  for i, k in enumerate(("east", "west"), 1)]
        save = SaveCombatEncounterRequest
    if distinct:
        actors[0].name = "Guard 1"
        actors[1].name = "Guard 2"
    record = service.create_encounter(world_id=world, request=request)
    record.draft.entities = actors
    initial = service.save_encounter(world_id=world, encounter_id=record.encounter_id,
                                    request=save(expected_revision=1, draft=record.draft))
    field = CombatNote(world_id=world, encounter_id=record.encounter_id, participant_id="west", field="notes")
    return initial, field


@pytest.mark.parametrize("manual", [False, True])
def test_authored_combat_note(application_state_dsn, manual):
    from application_state.combat_encounters import service
    from application_state.combat_encounters.authored_field import replace_note
    from application_state.errors import ApplicationStateConflictError
    from application_state.unit_of_work import unit_of_work

    initial, field = _prepared_note(manual)
    with unit_of_work(application_state_dsn) as conn:
        start, text = field.read(conn)
        assert text == "west"
        for change in (dict(world_id="other"), dict(participant_id="missing")):
            with pytest.raises(ApplicationStateConflictError):
                field.model_copy(update=change).read(conn)
        with pytest.raises(ValueError):
            replace_note(conn, start, text="x" * 4097)
        first, _ = replace_note(conn, start, text="west\nDon't move.")
        with pytest.raises(ApplicationStateConflictError):
            replace_note(conn, start, text="stale")
        second, _ = replace_note(conn, first, text="west\nWait.")
    with unit_of_work(application_state_dsn) as conn:
        assert field.read(conn) == (second, "west\nWait.")
        third, _ = replace_note(conn, second, text="west\nDon't move.")
        assert third.equivalent(first)
        last, _ = replace_note(conn, third, text=text)
        assert last.equivalent(start)
    with pytest.raises(RuntimeError, match="journal failure"), unit_of_work(application_state_dsn) as conn:
        replace_note(conn, last, text="uncommitted")
        raise RuntimeError("journal failure")
    final = service.get_encounter(world_id="watch", encounter_id=initial.encounter_id)
    assert final.revision == initial.revision + 4
    assert final.draft == initial.draft


@pytest.mark.parametrize("manual", [False, True])
def test_authored_combat_note_undo(application_state_dsn, manual):
    from uuid import uuid4
    from application_state.agent_conversation.combat_document_edit import CombatChange, apply, reverse
    from application_state.combat_encounters.authored_field import replace_note
    from application_state.errors import ApplicationStateConflictError as Conflict
    from application_state.unit_of_work import unit_of_work

    _, field = _prepared_note(manual)
    owner = dict(conversation_id=uuid4(), actor_key="owner")
    with unit_of_work(application_state_dsn) as conn:
        before, initial = field.read(conn)
        first = apply(conn, before, text="O’Brien\nWatch.", turn_id=uuid4(), **owner)
    with unit_of_work(application_state_dsn) as conn:
        second = apply(conn, first.after, text="", turn_id=uuid4(), **owner)
        with pytest.raises(Conflict):
            reverse(conn, first, [second])
        assert field.read(conn) == (second.after, "")
    with unit_of_work(application_state_dsn) as conn:
        undo = reverse(conn, CombatChange.model_validate_json(second.model_dump_json()), [])
        assert field.read(conn) == (undo.after, "O’Brien\nWatch.")
    with unit_of_work(application_state_dsn) as conn:
        for chain in ([], [undo], [second, undo.model_copy(update={"turn_id": uuid4()})],
                      [second, undo.model_copy(update={"actor_key": "other"})]):
            with pytest.raises(Conflict):
                reverse(conn, first, chain)
        restored = reverse(conn, first, [second, undo])
        assert field.read(conn) == (restored.after, initial)
        assert restored.after.equivalent(before)
        edit = apply(conn, restored.after, text="Wait.", turn_id=uuid4(), **owner)
        peer, _ = replace_note(conn, edit.after, text="Changed.")
        back, _ = replace_note(conn, peer, text="Wait.")
        with pytest.raises(Conflict):
            reverse(conn, edit, [])
        assert field.read(conn) == (back, "Wait.")
        sibling = field.model_copy(update={"participant_id": "east"})
        sibling_version, _ = sibling.read(conn)
        replace_note(conn, sibling_version, text="At the bridge.")
        changed, _ = field.read(conn)
        assert changed.content_sha256 != back.content_sha256
        assert changed.text_sha256 == back.text_sha256
    for patch in ({"original": "Altered"}, {"after": second.after},
                  {"after": first.after.model_copy(update={"content_sha256": "0" * 64})}):
        with pytest.raises(ValueError):
            CombatChange.model_validate({**first.model_dump(), **patch})


def test_rules_identity_requires_authorized_selection_and_cannot_replace_a_manual_actor(client):
    api, _ = client
    saved = _create(api)
    path = f'/api/live/combat/encounters/{saved["encounter_id"]}?world_id=elderwyld'
    row = dict(id="pilot", name="Pilot", order=1)
    draft = dict(saved["draft"], entities=[row])
    forged = dict(row, rule_actor=dict(release="a" * 64, definition="pilot_1"))
    for revision in (1, 2):
        response = api.put(path, json=dict(expected_revision=revision, draft=dict(draft, entities=[forged])))
        assert response.status_code == 422, response.text
        assert api.get(path).json()["revision"] == revision
        if revision == 1:
            assert api.put(path, json=dict(expected_revision=1, draft=draft)).status_code == 200


def test_saved_rules_creature_survives_edits_but_cannot_be_rebound(client):
    from application_state.combat_encounters.types import CombatEncounterRecord, CombatEntity
    from application_state.unit_of_work import checked_unit_of_work
    from apps.live_control_server.services import cast_commit

    api, _ = client
    saved = CombatEncounterRecord.model_validate(_create(api))
    path = f"/api/live/combat/encounters/{saved.encounter_id}?world_id=elderwyld"
    pin = dict(release="a" * 64, definition="pilot_1")
    draft = saved.draft.model_copy(deep=True)
    draft.entities.append(CombatEntity(id="pilot", name="Pilot", order=1, hp=10, max_hp=10, rule_actor=pin))
    with checked_unit_of_work() as conn:
        cast_commit.save(conn, saved, draft, lambda: None)
    body = api.get(path).json()["draft"]
    body["entities"][0]["hp"] = 8
    edited = api.put(path, json=dict(expected_revision=2, draft=body))
    assert edited.status_code == 200, edited.text
    assert edited.json()["draft"]["entities"][0]["rule_actor"] == pin
    for replacement in (None, dict(pin, definition="pilot_2"), dict(pin, release="c" * 64)):
        body["entities"][0]["rule_actor"] = replacement
        assert api.put(path, json=dict(expected_revision=3, draft=body)).status_code == 422
        assert api.get(path).json() == edited.json()


@pytest.mark.parametrize("repeated", [False, True, "choices"])
def test_saved_roster_identity_settlement_and_retry(client, monkeypatch, repeated):
    import os
    import shutil
    if repeated and not os.getenv("BUDDY_ATTACK_WORKER"):
        # app-db isolates the environment, preserving the tool search path.
        binary = shutil.which("buddy-attacks")
        if not binary:
            pytest.skip("requires installed worker")
        monkeypatch.setenv("BUDDY_ATTACK_WORKER", binary)
    from uuid import uuid4
    from apps.live_control_server.routes import players
    from apps.live_control_server.services import creature_actions as service

    http, _ = client
    base = "/api/live/combat/encounters"
    query = {"world_id": "elderwyld"}
    monkeypatch.setattr(players.graph, "_resolve_binding", lambda world: dict(
        native_world_id="native-" + world, binding_version=1))
    created = http.post(base, params=query, json={
        "title": "Ruins", "ruleset_id": "dnd5e.manual-tracking",
    }).json()
    path = f"{base}/{created['encounter_id']}"
    cast = path + "/cast"
    assert http.post(cast, params=query, json={"roster": True},
                     headers={"Authorization": "Bearer denied"}).status_code in (401, 403)
    response = http.post(cast, params=query, json={"roster": True})
    assert response.status_code == 200, response.text
    menu = response.json()
    title = "Bandit Captain" if repeated == "choices" else "Animated Armor" if repeated else "Skeleton"
    card = next(a for a in menu["actors"] if a["title"] == title)
    pin = dict(release=menu["release"], definition=card["definition"])
    rows = [
        dict(id="r", name="Watcher", order=1, ac=card["ac"], hp=card["hp"],
             max_hp=card["hp"], rule_actor=pin),
        dict(id="t", name="Skeleton", order=2, ac=12, hp=16, max_hp=16),
    ]
    draft = dict(created["draft"], entities=rows, active_turn_entity_id="r",
                 round_start_entity_id="r")

    def save(at, body):
        return http.put(path, params=query, json=dict(expected_revision=at, draft=body))

    prior = next(iter(menu["previous"]))
    assert any(a["key"] in menu["previous"][prior] for a in card["actions"])
    # Previously saved grants cannot be issued on a new row.
    for bad in (dict(definition="other"), dict(release="0" * 64), dict(release=prior)):
        forged = [dict(rows[0], rule_actor={**pin, **bad}), rows[1]]
        assert save(1, dict(draft, entities=forged)).status_code in (400, 422)
    assert http.get(path, params=query).json()["revision"] == 1
    accepted = save(1, draft)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["draft"]["entities"][0]["rule_actor"] == pin
    assert save(2, dict(draft, entities=[dict(rows[0], rule_actor=None),
                                        rows[1]])).status_code in (400, 422)

    # Only the subprocess boundary is stubbed here. The installed worker suite
    # separately replays every delivery mode through the same service.
    def worker(payload):
        if "economy" in payload:
            row = payload["economy"]
            receipt = dict(actor="r", event=row["event"], operation="ordinary",
                           parent=row["event"], pool="action", units=1,
                           window=row["windows"]["own"])
            balances = {key: dict(left=1, label=key, window=row["windows"]["own"])
                        for key in ("action", "bonus", "response")}
            return dict(status="quoted", balances=balances,
                        choices=dict(ordinary=[dict(receipts=[receipt])], Attack=[],
                                     Magic=[{}], paid=[{}]))
        attack = payload["owned_attack"]
        assert attack["release"] == pin["release"]
        facts = attack["query"]
        assert facts["grant"]["definition"] == pin["definition"]
        if not facts["answers"]:
            return dict(status="ask", request="a" * 64, decision=dict(kind="attack"))
        life = dict(hp=10, temporary=0, dead=False, incapacitated=False, prone=False)
        return dict(status="settled", debit=dict(pool="action", amount=1),
                    ledger=dict(pools=dict(r=dict(action=0))),
                    strike=dict(actor="r", target="t", event=facts["event"],
                                impact=dict(allocation=dict(taken=6), life=life)))

    if repeated == "choices":
        parent, = card["combinations"]
        action, other = sorted(card["actions"], key=lambda a: "melee" not in a["distances"])
    elif repeated:
        action = next(a for a in card["actions"] if "repeat" in a)
    else:
        monkeypatch.setattr(service.attack_worker, "ask", worker)
        action = next(a for a in card["actions"] if "ranged" in a["distances"])
    request = dict(actor="r", target="t", revision=2, cast=str(uuid4()), mode="melee" if repeated else "ranged",
                   defense="normal", commit=True, strike=action["key"], answers=[])

    if repeated == "choices":
        request.update(strike=parent["key"], child=action["key"],
                       defense={a["damage"]["kind"]: "normal" for a in (action, other)})

    def post(body):
        result = http.post(cast, params=query, json=body)
        assert result.status_code == 200, result.text
        return result.json()

    balance = post(dict(actor="r", revision=2, allowances=True))
    assert balance["economy"]["active"]
    assert balance["economy"]["balances"][0]["left"] == 1
    prompt = post(request)
    assert http.get(path, params=query).json()["revision"] == 2
    request["answers"] = [dict(request=prompt["request"], value=[18])]
    if repeated:
        damage = post(request)
        request["answers"].append(dict(request=damage["request"], value="average"))
        assert post(request)["decision"]["remaining"] == 1
        assert http.get(path, params=query).json() == accepted.json()
        request["prior"] = [{k: request[k] for k in ("target","mode","defense","answers")}]
        if repeated == "choices":
            request["prior"][0]["child"] = action["key"]
            request.update(child=other["key"], mode="ranged")
        request["answers"] = []
        request["answers"].append(dict(request=post(request)["request"], value=[1]))
    else:
        request["answers"].append(dict(request="b" * 64, value="average"))
    result = post(request)["record"]
    assert result == post(request)["record"] == http.get(path, params=query).json()
    assert result["revision"] == 3 and result["draft"]["entities"][1]["hp"] == (16-action["damage"]["average"] if repeated else 10)
    assert len(result["draft"]["expenditures"]) == 1
    assert http.post(cast, params=query, json=dict(request, target="r")).status_code == 409
    restored = post(dict(undo=request["cast"], revision=3))["record"]
    assert restored["draft"]["entities"] == accepted.json()["draft"]["entities"]
    assert restored["draft"]["expenditures"][0]["voided"]


def test_saved_conditional_hit_stand_and_retry(client, monkeypatch):
    import os
    import shutil
    from uuid import uuid4
    from apps.live_control_server.routes import players

    worker = os.getenv("BUDDY_ATTACK_WORKER") or shutil.which("buddy-attacks")
    if not worker:
        pytest.skip("requires installed worker")
    monkeypatch.setenv("BUDDY_ATTACK_WORKER", worker)
    monkeypatch.setattr(players.graph, "_resolve_binding", lambda world: dict(
        native_world_id="native-" + world, binding_version=1))
    http, _ = client
    base = "/api/live/combat/encounters"
    query = {"world_id": "elderwyld"}
    created = http.post(base, params=query, json={
        "title": "Posture", "ruleset_id": "dnd5e.manual-tracking",
    }).json()
    path = f"{base}/{created['encounter_id']}"

    def post(body):
        r = http.post(path + "/cast", params=query, json=body)
        assert r.status_code == 200, r.text
        return r.json()

    def save(revision, draft):
        result = http.put(path, params=query, json=dict(expected_revision=revision, draft=draft))
        assert result.status_code == 200, result.text
        return result.json()

    menu = post({"roster": True})
    cards = {a["title"]: a for a in menu["actors"]}
    rows = []
    for name in ("Wolf", "Skeleton"):
        card = cards[name]
        rows.append(dict(id=name, name=name, order=len(rows)+1, hp=card["hp"],
                         ac=card["ac"], max_hp=card["hp"],
                         rule_actor=dict(definition=card["definition"], release=menu["release"])))
    saved = save(1, dict(created["draft"], entities=rows, active_turn_entity_id="Wolf",
                         round_start_entity_id="Wolf"))
    attack = dict(actor="Wolf", target="Skeleton", revision=2, cast=str(uuid4()), mode="melee",
                  defense="normal", commit=True, strike=cards["Wolf"]["actions"][0]["key"], answers=[])
    for answer in ([18], "average"):
        attack["answers"].append(dict(request=post(attack)["request"], value=answer))
    hit = post(attack)["record"]
    assert hit == post(attack)["record"] == http.get(path, params=query).json()
    effect, = hit["draft"]["effects"]["active"]
    assert effect["target_ids"] == ["Skeleton"] and effect["standard"]["origin_action"] == attack["strike"]
    assert hit["draft"]["entities"][1]["hp"] < saved["draft"]["entities"][1]["hp"]
    next_turn = save(3, dict(hit["draft"], active_turn_entity_id="Skeleton"))
    stand = dict(actor="Skeleton", revision=next_turn["revision"], form="posture",
                 cast=str(uuid4()), commit=True, facts={})
    stood = post(stand)["record"]
    assert stood == post(stand)["record"] == http.get(path, params=query).json()
    assert not stood["draft"]["effects"]["active"]
    assert stood["draft"]["expenditures"][-1]["sequence"] == 15
    back = post(dict(undo=stand["cast"], revision=stood["revision"]))["record"]
    assert back["draft"]["effects"]["active"] == [effect]
    assert back["draft"]["expenditures"][-1]["voided"]
