"""Standalone record Add checks use scoped metadata before reservation."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from dungeonmind.application.vnext.errors import KnowledgeStaleParentRevisionError
from graph_memory.vnext import domain_runtime as domain

from apps.live_control_server.services import (
    native_graph_explorer as graph,
    native_graph_record_admission as admission,
)


@pytest.fixture
def create(monkeypatch):
    bound = dict(
        managed_world_id="example", native_world_id="space:A", binding_version=7
    )
    request = graph.NativeGraphExplorerCreateRequest(
        **bound,
        expected_revision_id="rev:1",
        operation_id=str(uuid4()),
        name="Ada",
        object_kind="person",
        kind="create_object",
    )
    principal = graph.NativeGraphPrincipal("editor", "gm", "local_operator")
    head = SimpleNamespace(
        space_id=request.native_world_id,
        revision_id=request.expected_revision_id,
        graph_schema="dm_vnext_graph_v1",
        source_epoch=4,
        domain_contract_ref=SimpleNamespace(
            domain_id=domain.DUNGEONBUDDY_DOMAIN_ID,
            domain_revision=domain.DUNGEONBUDDY_DOMAIN_REVISION,
            descriptor_sha256=domain.DUNGEONBUDDY_DOMAIN_DIGEST,
        ),
        semantic_profile_ref=SimpleNamespace(
            profile_id=domain.DUNGEONBUDDY_PROFILE_ID,
            profile_revision=domain.DUNGEONBUDDY_MANUAL_PROFILE_REVISION,
            descriptor_sha256=domain.DUNGEONBUDDY_MANUAL_PROFILE_DIGEST,
        ),
    )
    current = dict(bound)
    seen = []

    def access(actor, world):
        assert actor == principal and world == request.managed_world_id
        seen.append("access")

    def read(db, *, space_id, expected_revision_id, authorize):
        assert db == "database"
        assert (space_id, expected_revision_id) == ("space:A", "rev:1")
        assert not authorize(None, "other", "rev:1")
        assert not authorize(None, "space:A", None)
        assert not authorize(None, "space:A", "other")
        seen.append("enter")
        assert authorize(None, space_id, expected_revision_id) is True
        seen.append("leave")
        return head

    def forbidden(*args, **kwargs):
        pytest.fail("metadata check attempted full projection or reservation")

    monkeypatch.setattr(graph, "_require_access", access)
    monkeypatch.setattr(graph, "_resolve_binding", lambda world: dict(current))
    monkeypatch.setattr(graph, "_graph_envelope", forbidden)
    monkeypatch.setattr(graph, "_open_store", forbidden)
    monkeypatch.setattr(admission, "_read_head", read)

    def inspect(actor=principal, **changes):
        return admission.inspect_record_create(
            request.model_copy(update=changes),
            principal=actor,
            bound=bound,
            database="database",
        )

    return inspect, head, current, seen


@pytest.mark.parametrize(
    "schema", ["dm_vnext_graph_v1", graph.NATIVE_AUDIENCE_GRAPH_SCHEMA]
)
@pytest.mark.parametrize("kind", ["person", "location"])
def test_record_create_checks_exact_pin_and_profile(create, schema, kind):
    inspect, head, _, seen = create
    head.graph_schema = schema
    context = inspect(object_kind=kind)
    assert context.head is head
    assert context.domain == domain.dungeonbuddy_world_domain_contract()
    assert context.profile == domain.dungeonbuddy_dnd5e_manual_profile()
    assert seen == ["access", "enter", "access", "leave", "access"]


def test_denied_or_displaced_request_does_not_read(create):
    inspect, _, current, seen = create
    with pytest.raises(graph.NativeGraphExplorerError):
        inspect(actor=graph.NativeGraphPrincipal("reader", "player", "local_session"))
    for edit in (
        dict(native_world_id="other"),
        dict(binding_version=8),
        dict(name="   "),
    ):
        with pytest.raises(graph.NativeGraphExplorerError):
            inspect(**edit)
    current["binding_version"] += 1
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        inspect()
    assert error.value.code == "binding_changed"
    assert "enter" not in seen


@pytest.mark.parametrize("field", ["space_id", "revision_id", "graph_schema"])
def test_unexpected_head_is_rejected(create, field):
    inspect, head, *_ = create
    setattr(head, field, "unexpected")
    with pytest.raises(ValueError, match="metadata"):
        inspect()


def test_mismatched_profile_and_missing_capability(create, monkeypatch):
    inspect, head, *_ = create
    ref = head.semantic_profile_ref
    ref.descriptor_sha256 = "0" * 64
    with pytest.raises(domain.DungeonBuddyDescriptorError):
        inspect()
    ref.descriptor_sha256 = domain.DUNGEONBUDDY_MANUAL_PROFILE_DIGEST
    monkeypatch.setattr(
        graph, "_profile_capabilities", lambda profile: {"create": False}
    )
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        inspect()
    assert error.value.code == "write_capability_unavailable"


@pytest.mark.parametrize("after", ["revoked", "changed", "stable"])
def test_stale_revision_preserves_access_and_binding_precedence(
    create, monkeypatch, after
):
    inspect, _, current, _ = create

    def denied(*args):
        raise graph.NativeGraphExplorerError("access_denied", "Denied", 403)

    def stale(*args, **kwargs):
        if after == "revoked":
            monkeypatch.setattr(graph, "_require_access", denied)
        if after == "changed":
            current["binding_version"] += 1
        raise KnowledgeStaleParentRevisionError(
            space_id="space:A",
            expected_parent_revision_id="rev:1",
            actual_head_revision_id="rev:2",
        )

    monkeypatch.setattr(admission, "_read_head", stale)
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        inspect()
    assert (
        error.value.code
        == {
            "revoked": "access_denied",
            "changed": "binding_changed",
            "stable": "stale_revision",
        }[after]
    )


def test_displaced_binding_inside_transaction_blocks_lookup(create, monkeypatch):
    inspect, _, current, _ = create

    def changed(db, *, authorize, **kwargs):
        current["binding_version"] += 1
        try:
            authorize(None, "space:A", "rev:1")
        finally:
            current["binding_version"] -= 1
        pytest.fail("authorized changed binding")

    monkeypatch.setattr(admission, "_read_head", changed)
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        inspect()
    assert error.value.code == "binding_changed"


def test_record_head_dependency_is_explicit(monkeypatch):
    import sys

    monkeypatch.setitem(
        sys.modules, "dungeonmind.infrastructure.postgres.record_head", None
    )
    with pytest.raises(ValueError, match="record head support required"):
        admission._read_head(None)
