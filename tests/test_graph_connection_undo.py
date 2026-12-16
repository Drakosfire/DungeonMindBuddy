"""Connect reversals touch only the exact source admitted for one operation."""

from datetime import UTC, datetime
from unittest.mock import Mock

import pytest

from apps.live_control_server.services import native_graph_explorer as service
from apps.live_control_server.services.agent_graph_auth import NativeGraphPrincipal
from tests.test_native_graph_explorer import (
    _publish_custom_connection, _read, _snapshot, explorer as graph, recap_lane,  # noqa: F401
    transport,
)
from tests.test_native_recap_preparation import (
    description_native_core_dsn, persistent_world_core,  # noqa: F401
)


@pytest.fixture
def explorer(graph, monkeypatch):
    lane = graph.lane

    def withdraw(source, *, expected_head, authorize):
        authorize()
        if expected_head and lane.repo.get_head(source.space_id).head_revision_id != expected_head:
            raise service.native.ConnectionHeadChanged
        return lane.repo.withdraw_native_source(
            space_id=source.space_id, source_artifact_id=source.source_artifact_id,
            source_revision_id=source.source_revision_id)

    monkeypatch.setattr(service.native, "withdraw_support", withdraw)
    return graph


def test_withdraw_connection_reconciles_exact_support_once(explorer):
    request, ids, committed = _publish_custom_connection(explorer)
    identity = service.NativeGraphExplorerOperationRequest(
        managed_world_id="managed", operation_id=request["operation_id"])
    before = committed["graph"]["graph"]
    assertion = committed["assertion_id"]

    def undo():
        return service.withdraw_connection(identity, explorer.principal, source_id=ids["alice"],
                                           assertion_id=assertion)

    epoch = undo()
    assert epoch > 0 and undo() == epoch
    after = _read(explorer).json()["graph"]
    assert after["nodes"] == before["nodes"]
    assert after["edges"] == [edge for edge in before["edges"] if edge["id"] != assertion]


@pytest.mark.parametrize("case", ["actor", "role", "binding", "source", "assertion", "race"])
def test_withdraw_connection_denies_conflicts_without_effect(explorer, monkeypatch, case):
    request, ids, committed = _publish_custom_connection(explorer)
    identity = service.NativeGraphExplorerOperationRequest(
        managed_world_id="managed", operation_id=request["operation_id"])
    principal = explorer.principal
    if case == "actor":
        principal = NativeGraphPrincipal("someone-else", "gm", "local_operator")
    if case == "role":
        principal = NativeGraphPrincipal("local_operator", "player", "local_operator")
    if case == "binding":
        explorer.bound["binding_version"] += 1
    if case == "race":
        monkeypatch.setattr(service.native, "withdraw_support",
                            Mock(side_effect=service.native.ConnectionHeadChanged))
    before = _snapshot(explorer.lane.repo)
    with pytest.raises(service.NativeGraphExplorerError) as rejected:
        service.withdraw_connection(
            identity, principal, source_id=ids["tower" if case == "source" else "alice"],
            assertion_id="another" if case == "assertion" else committed["assertion_id"])
    assert rejected.value.status in (403, 409)
    assert _snapshot(explorer.lane.repo) == before


def test_withdraw_connection_after_lost_ack_does_not_replay_commit(explorer, monkeypatch):
    request, ids, committed = _publish_custom_connection(explorer)
    identity = service.NativeGraphExplorerOperationRequest(
        managed_world_id="managed", operation_id=request["operation_id"])
    withdraw = service.native.withdraw_support
    epochs = []

    def lose_first_ack(*args, **kwargs):
        epochs.append(withdraw(*args, **kwargs))
        if len(epochs) == 1:
            raise TimeoutError
        return epochs[-1]

    monkeypatch.setattr(service.native, "withdraw_support", lose_first_ack)
    monkeypatch.setattr(transport, "runtime", Mock(side_effect=AssertionError("replayed original")))

    def undo():
        return service.withdraw_connection(identity, explorer.principal, source_id=ids["alice"],
                                           assertion_id=committed["assertion_id"])

    with pytest.raises(TimeoutError):
        undo()
    snapshot = _snapshot(explorer.lane.repo)
    assert undo() == epochs[0]
    assert _snapshot(explorer.lane.repo) == snapshot


def test_withdraw_connection_postgres_rollback_and_recovery(
    persistent_world_core, description_native_core_dsn, request, monkeypatch,
):
    native = service.native
    explorer = request.getfixturevalue("graph")
    monkeypatch.setattr(native.config, "world_graph_authority_database_url",
                        lambda: description_native_core_dsn)
    payload, ids, committed = _publish_custom_connection(explorer)
    identity = service.NativeGraphExplorerOperationRequest(
        managed_world_id="managed", operation_id=payload["operation_id"])
    admission = service._source_admission_id(payload["operation_id"], explorer.principal.subject, explorer.bound)
    space = explorer.bound["native_world_id"]
    source = persistent_world_core.get_native_source_admission_receipt(space, admission)
    with pytest.raises(native.ConnectionHeadChanged):
        native.withdraw_support(source, expected_head=payload["expected_revision_id"], authorize=lambda: None)
    with pytest.raises(PermissionError):
        native.withdraw_support(source, expected_head=committed["graph"]["graph"]["revision_id"],
                 authorize=Mock(side_effect=PermissionError))
    assert service._connection_support_status(persistent_world_core, space, source) == "active"

    def undo():
        return service.withdraw_connection(identity, explorer.principal, source_id=ids["alice"],
                                           assertion_id=committed["assertion_id"])

    assert undo() == undo()
    assert service._connection_support_status(persistent_world_core, space, source) == "retracted"
    assert not service._existing_edge(payload, _read(explorer).json())


@pytest.mark.parametrize("reuse", [False, True])
def test_withdraw_connection_preserves_independent_facts_and_rejects_shared_support(explorer, reuse):
    request, ids, committed = _publish_custom_connection(explorer)
    repo = explorer.lane.repo
    space = explorer.bound["native_world_id"]
    head = repo.get_head(space).head_revision_id
    domain, profile = service.native.descriptors(repo, space, head)
    admission = service._source_admission_id(request["operation_id"], explorer.principal.subject, explorer.bound)
    source = repo.get_native_source_admission_receipt(space, admission)
    evidence = source.bindings[0].evidence_ref_id if reuse else explorer.lane.support_ids["first"]
    runtime = transport.runtime(repo, domain, profile, now=datetime.now(UTC), operation_id="second-support")
    intent = service._intent(
        {**request, "expected_revision_id": head, "predicate": "visited" if reuse else request["predicate"]},
        evidence, space, profile, audience_schema=False, principal_subject="local_operator")
    runtime.commit_prepared_change(runtime.prepare_change(intent), confirmed_by="local_operator")
    before = _read(explorer).json()["graph"]
    identity = service.NativeGraphExplorerOperationRequest(
        managed_world_id="managed", operation_id=request["operation_id"])

    def undo():
        return service.withdraw_connection(identity, explorer.principal, source_id=ids["alice"],
                                           assertion_id=committed["assertion_id"])

    if reuse:
        with pytest.raises(service.NativeGraphExplorerError, match="Undo unavailable"):
            undo()
        assert _read(explorer).json()["graph"] == before
    else:
        undo()
        after = _read(explorer).json()
        assert service._existing_edge(request, after)
        assert not service._existing_edge(request, after, assertion_id=committed["assertion_id"])


@pytest.mark.parametrize("reuse", ["alias", "second_span"])
def test_inverse_checks_entire_source_revision(explorer, reuse):
    request, _, committed = _publish_custom_connection(explorer)
    repo = explorer.lane.repo
    space = explorer.bound["native_world_id"]
    head = repo.get_head(space).head_revision_id
    admission = service._source_admission_id(request["operation_id"], explorer.principal.subject, explorer.bound)
    source = repo.get_native_source_admission_receipt(space, admission)
    graph = repo.get_revision(space, head).graph_payload
    assertion = committed["assertion_id"]
    assert service._exclusive_connection_support(graph, assertion, source)
    evidence = source.bindings[0].evidence_ref_id
    if reuse == "alias":
        graph["aliases"].append({"alias_id": "other", "evidence_ref_ids": [evidence]})
    else:
        row = next(item for item in graph["evidence"] if item["evidence_ref_id"] == evidence)
        graph["evidence"].append({**row, "evidence_ref_id": "other"})
        graph["assertions"].append({"assertion_id": "other", "metadata": {"evidence_ref_ids": ["other"]}})
    assert service._exclusive_connection_support(graph, assertion, source) is None
