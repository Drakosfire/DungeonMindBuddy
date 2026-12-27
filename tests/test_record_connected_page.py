"""Exercise connected page authoring through mounted routes on isolated record storage."""

from uuid import uuid4

import pytest
from dungeonmind.contracts.vnext.knowledge import PublishKnowledgeRevisionCommand

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from tests.test_connected_page_authoring import (  # noqa: F401
    confirm, draft_case, get, prepare, snapshot_case as snapshot, source_case,
)
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import convert_lane


@pytest.fixture
def lane(snapshot, monkeypatch):
    c = snapshot
    convert_lane(c.repo.record_database, c.bound["native_world_id"], c.head())

    def forbidden(*args, **kwargs):
        pytest.fail("opened an entire graph on connected page record storage")

    monkeypatch.setattr(type(c.repo), "get_revision", forbidden)
    monkeypatch.setattr(native, "access_context", forbidden)
    monkeypatch.setattr(native, "read_context", forbidden)
    return c


def test_connected_page_and_repeat_mentions(lane):
    c = lane
    review = prepare(c)
    assert prepare(c) == review
    parent = c.head()
    response = confirm(c, review)
    assert response.status_code == 200, response.text
    done = response.json()
    assert done["phase"] == "complete"
    assert done["connections"]["relationships"] == ["owns", "operates"]
    child = c.head()
    assert child != parent and child == done["receipt"]["published_revision_id"]
    assert confirm(c, review).json() == get(c).json() == done
    assert c.head() == child
    c.request["operation_id"] = str(uuid4())
    for kind in ("place", "person"):
        c.request[kind]["node_id"] = done["connections"][kind + "_node_id"]
    second = prepare(c)
    result = confirm(c, second)
    assert result.status_code == 200, result.text
    assert result.json()["connections"] == done["connections"]
    assert result.json()["receipt"]["created_node_ids"] == {}


def test_lost_reply_after_later_page_change(lane, monkeypatch):
    from apps.live_control_server.services import connected_page_authoring as owner
    from tests.page_fixtures import save_page

    review = prepare(lane)
    actual = owner.native_graph.confirm

    def lost(*args, **kwargs):
        actual(*args, **kwargs)
        raise owner.ConnectedPageError("lost journal reply")

    with monkeypatch.context() as patch:
        patch.setattr(owner.native_graph, "confirm", lost)
        assert confirm(lane, review).status_code == 409
    child = lane.head()
    save_page(lane.root, review["page"]["document_id"], "# Later writing after commit\n")
    assert prepare(lane)["prepared"] == review["prepared"]
    recovered = confirm(lane, review)
    assert recovered.status_code == 200, recovered.text
    assert lane.head() == child == recovered.json()["receipt"]["published_revision_id"]


def test_changed_page_blocks_first_write(lane):
    from tests.page_fixtures import save_page

    review = prepare(lane)
    parent = lane.head()
    save_page(lane.root, review["page"]["document_id"], "# Changed before publication\n")
    assert confirm(lane, review).status_code == 409
    assert get(lane).json()["phase"] == "prepared"
    assert lane.head() == parent


def test_stale_review_needs_new_confirmation(lane):
    first = prepare(lane)
    second = dict(lane.request, operation_id=str(uuid4()))
    other = prepare(lane, second)
    parent = lane.head()
    assert confirm(lane, first).status_code == 409
    assert lane.head() == parent
    retry = prepare(lane)
    assert retry["page"]["document_id"] == first["page"]["document_id"] != other["page"]["document_id"]
    assert retry["prepared"]["confirm_token"] != first["prepared"]["confirm_token"]
    assert confirm(lane, first).status_code == 409
    response = confirm(lane, retry)
    assert response.status_code == 200, response.text


def prepare_archived_page(c, monkeypatch, *, committed):
    from datetime import UTC, datetime

    from dungeonmind.application.vnext import publish_native_source_evidence_extension
    from dungeonmind.application.vnext.builder import NATIVE_AUDIENCE_GRAPH_SCHEMA
    from dungeonmind.contracts.vnext.native_source import NativeSourceEvidenceExtensionV1

    from apps.live_control_server.services import connected_page_authoring as owner
    from graph_memory.vnext.domain_runtime import GM_LABEL, PLAYER_LABEL

    graph = owner.native_graph

    def seed(root, state, intent, principal, declarations, *, authorize):
        snapshot = graph._source(root, state)
        admission = graph.admit_native_world_source(
            root, state["page_id"], expected_revision=snapshot.loaded_revision,
            expected_body_sha256=snapshot.content_sha256,
        )
        repo, space = c.repo, c.bound["native_world_id"]
        context, _ = native.access_context(repo, space)
        domain, profile = native.descriptors(repo, space, context["revision_id"])
        operation = graph.publication_id(intent)
        now = datetime.now(UTC)
        extension = NativeSourceEvidenceExtensionV1(
            space_id=space, extension_id=operation + ":source", original_admission_id=admission.admission_id,
            source_artifact_id=admission.source_artifact_id, source_revision_id=admission.source_revision_id,
            expected_body_sha256=admission.body_sha256, expected_parent_revision_id=context["revision_id"],
            expected_source_authority_epoch=context["source_epoch"], created_at=now,
            spans=graph._spans(snapshot, declarations),
        )
        receipt = publish_native_source_evidence_extension(
            repository=repo, request=extension, domain_contract=domain, semantic_profile=profile,
            audience_labels=(GM_LABEL, PLAYER_LABEL),
        )
        packet = {
            "schema": graph.PURPOSE, "binding": c.bound, "admission": admission.model_dump(mode="json"),
            "extension_request": extension.model_dump(mode="json"), "extension_receipt": receipt.model_dump(mode="json"),
        }
        state["graph_request"] = packet
        context, access = native.access_context(repo, space)
        runtime = graph.transport.runtime(repo, domain, profile, now=now, operation_id=operation)
        change = graph._intent(intent, packet, audience_schema=access.parsed.graph_schema == NATIVE_AUDIENCE_GRAPH_SCHEMA)
        prepared = runtime.prepare_change(change)
        graph.transport.verify_prepared_parent(prepared, context)
        if committed:
            runtime.commit_prepared_change(prepared, confirmed_by=principal.subject)
        return graph._review(principal, c.bound, intent, state, graph.transport.encode_prepared(prepared), now)

    with monkeypatch.context() as archived:
        from tests.historical_saved_page import install_historical_page_writer

        install_historical_page_writer(archived)
        archived.setattr(graph, "validate_identities", lambda *_: c.bound)
        archived.setattr(graph, "prepare", seed)
        return prepare(c)


@pytest.mark.parametrize("committed", [False, True])
def test_archived_page_confirmation_across_conversion(snapshot, monkeypatch, committed):
    refused = snapshot.client.post("/api/live/connected-pages/prepare", json=snapshot.request)
    assert refused.status_code == 409, refused.text
    archived = prepare_archived_page(snapshot, monkeypatch, committed=committed)
    parent = snapshot.head()
    assert confirm(snapshot, archived).status_code == 409
    assert snapshot.head() == parent
    convert_lane(snapshot.repo.record_database, snapshot.bound["native_world_id"], parent)
    assert confirm(snapshot, archived).status_code == (200 if committed else 409)
    assert snapshot.head() == parent
    if not committed:
        fresh = prepare(snapshot)
        assert fresh["page"]["document_id"] == archived["page"]["document_id"]
        assert fresh["prepared"]["confirm_token"] != archived["prepared"]["confirm_token"]
        result = confirm(snapshot, fresh)
        assert result.status_code == 200, result.text


def test_interrupted_archived_page_cannot_move_to_replacement_graph(snapshot, monkeypatch):
    from dataclasses import replace

    from application_state.content.connected_pages import locked_operation
    from application_state.world_catalog.service import get_world
    from tests.application_state.world_catalog_fixtures import store_world

    c = snapshot
    previous_space = c.bound["native_world_id"]
    root = c.repo.get_revision(previous_space, c.head())
    prepare_archived_page(c, monkeypatch, committed=False)
    with locked_operation(c.request["operation_id"]) as journal:
        interrupted = journal.read()
        interrupted.update(phase="saved", prepared=None)
        journal.save(interrupted)
    previous_head = c.head()
    convert_lane(c.repo.record_database, previous_space, previous_head)
    replacement = "space:replacement-page-graph"
    fresh = c.repo.publish_revision(PublishKnowledgeRevisionCommand(
        space_id=replacement, operation_ids=["fixture-replacement"], created_at=root.revision.created_at,
        graph_schema=root.revision.graph_schema, graph_payload=root.graph_payload,
        domain_contract_ref=root.revision.domain_contract_ref, semantic_profile_ref=root.revision.semantic_profile_ref,
    ))
    replacement_head = fresh.revision.revision_id
    convert_lane(c.repo.record_database, replacement, replacement_head)
    c.bound.update(native_world_id=replacement, binding_version=2)
    c.native_binding = replace(c.native_binding, native_world_id=replacement, binding_version=2)
    world = get_world(c.record.world_id).record
    store_world(world.model_copy(update={"native_graph_binding": {
        "native_world_id": replacement, "binding_version": 2, "status": "active",
        "validated_at": "2026-10-14T00:00:00Z", "validated_head_revision_id": replacement_head,
    }}))
    refused = c.client.post("/api/live/connected-pages/prepare", json=c.request)
    assert refused.status_code == 409 and "World binding changed" in refused.text
    assert c.repo.get_head(previous_space).head_revision_id == previous_head
    assert c.repo.get_head(replacement).head_revision_id == replacement_head
    with locked_operation(c.request["operation_id"]) as journal:
        assert journal.read() == interrupted


def test_campaign_identity_survives_conversion(snapshot):
    from datetime import UTC, datetime
    from apps.live_control_server.services import connected_page_authoring as owner
    from tests.test_native_recap_preparation import META

    c = snapshot
    space = c.bound["native_world_id"]
    parent = c.repo.get_revision(space, c.head())
    payload = parent.graph_payload
    payload["entities"].append({"entity_id": "place"})
    for key, value in (
        ("name", {"kind": "literal", "value": c.request["place"]["label"]}),
        ("classification", {"kind": "term_ref", "term": "dnd5e:location"}),
    ):
        payload["assertions"].append({
            "assertion_id": "place:" + key, "subject_entity_id": "place", "predicate": "dnd5e:" + key,
            "value": value, "metadata": META | {"scope": [{"axis": "dungeonbuddy.scope:campaign", "value": "one"}]},
        })
    c.repo.publish_revision(PublishKnowledgeRevisionCommand(
        space_id=space, operation_ids=["campaign"], graph_schema=parent.revision.graph_schema,
        graph_payload=payload, domain_contract_ref=parent.revision.domain_contract_ref,
        semantic_profile_ref=parent.revision.semantic_profile_ref, created_at=datetime.now(UTC),
        expected_parent_revision_id=c.head(), parent_revision_id=c.head(),
    ))
    c.request["place"]["node_id"] = "place"
    intent = owner.parse_connected_page_intent(c.request)
    with pytest.raises(owner.native_graph.ConnectedGraphError, match="Convert the World to records"):
        owner.native_graph.validate_identities(intent, c.principal)
    convert_lane(c.repo.record_database, space, c.head())
    assert owner.native_graph.validate_identities(intent, c.principal) == c.bound
    operation = prepare(c)
    assert confirm(c, operation).json()["connections"]["place_node_id"] == "place"
