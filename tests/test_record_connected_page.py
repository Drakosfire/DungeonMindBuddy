"""Exercise connected page authoring through mounted routes on isolated record storage."""

from uuid import uuid4

import pytest
from dungeonmind.contracts.vnext.knowledge import PublishKnowledgeRevisionCommand
from dungeonmind.infrastructure.postgres.database import PostgresDatabase

from apps.live_control_server.integrations.dungeonmind import native_registry_source as native
from tests.test_connected_page_authoring import case, confirm, get, prepare, source_case  # noqa: F401
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_record_statement_write import convert_lane


@pytest.fixture
def snapshot(case, native_core_dsn):  # noqa: F811
    c = case
    space = c.bound["native_world_id"]
    from application_state.world_catalog.service import get_world
    from tests.application_state.world_catalog_fixtures import store_world

    world = get_world(c.record.world_id).record
    store_world(world.model_copy(update={"native_graph_binding": {
        "native_world_id": space, "binding_version": 1, "status": "active",
        "validated_at": "2026-10-14T00:00:00Z", "validated_head_revision_id": "rev:fixture",
    }}))
    original = c.repo.get_revision(space, c.repo.get_head(space).head_revision_id)
    c.repo = native._GraphRepository(
        PostgresDatabase(native_core_dsn), source_read_projection=native.project_current_document_sources,
    )
    c.repo.publish_revision(PublishKnowledgeRevisionCommand(
        space_id=space, operation_ids=["fixture-genesis"], graph_schema=original.revision.graph_schema,
        graph_payload=original.graph_payload, domain_contract_ref=original.revision.domain_contract_ref,
        semantic_profile_ref=original.revision.semantic_profile_ref, created_at=original.revision.created_at,
    ))
    c.head = lambda: c.repo.get_head(space).head_revision_id
    return c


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
    assert owner.native_graph.validate_identities(intent, c.principal) == c.bound
    convert_lane(c.repo.record_database, space, c.head())
    assert owner.native_graph.validate_identities(intent, c.principal) == c.bound
    operation = prepare(c)
    assert confirm(c, operation).json()["connections"]["place_node_id"] == "place"
