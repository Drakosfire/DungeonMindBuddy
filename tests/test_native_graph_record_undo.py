"""Undo is bound to the verified actor, operation, link and source receipt."""

from dataclasses import replace
from types import SimpleNamespace

import pytest
from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand

from apps.live_control_server.services import (
    native_graph_explorer as graph,
    native_graph_record_undo as undo,
)
from tests.test_native_graph_record_prepare import (  # noqa: F401
    create,
    flow,
    link,
    reviewed_link,
)


@pytest.fixture
def saved(request, monkeypatch):
    case = request.getfixturevalue("reviewed_link")
    assert case.resolve(True)["assertion_id"] == case.edge.assertion_id
    case.head.source_epoch = 7
    case.withdrawn = False
    case.echo_epoch = 8
    case.lost_reply = False
    case.shared = False
    case.history = case.published

    def withdraw(
        database,
        *,
        selection,
        source_intent,
        source,
        expected_epoch,
        request,
        authorize,
        **kwargs,
    ):
        assert not case.withdrawn and expected_epoch == 7
        assert source_intent.expected_published_revision_id == case.child.revision_id
        assert source.authorize(None, source.request)
        assert selection.assertion_id == case.edge.assertion_id
        assert (selection.source_id, selection.target_id) == (
            case.edge.source_id,
            case.edge.target_id,
        )
        assert request.revision_id == case.head.revision_id
        assert authorize(None, selection, request)
        assert not authorize(None, replace(selection, target_id="other"), request)
        case.seen.append("withdraw")
        if case.shared:
            raise undo.RecordLinkChanged
        case.withdrawn = True
        if case.lost_reply:
            raise TimeoutError
        return 8

    def past(reader, prepared, *, source_receipt):
        assert case.withdrawn and source_receipt == case.receipt
        assert prepared == case.review
        case.seen.append("history")
        return SimpleNamespace(committed=case.history, withdrawal_epoch=case.echo_epoch)

    def inverse(
        identity=None,
        source_id=case.edge.source_id,
        assertion_id=case.edge.assertion_id,
    ):
        return graph.withdraw_connection(
            identity or case.identity,
            case.principal,
            source_id=source_id,
            assertion_id=assertion_id,
        )

    case.undo = inverse
    monkeypatch.setattr(
        RecordSourceCommand, "read", lambda *_: None if case.withdrawn else case.receipt
    )
    monkeypatch.setattr(undo, "withdraw_record_link", withdraw)
    monkeypatch.setattr(case.authority, "read_withdrawn_change", past)
    return case


@pytest.mark.parametrize("lost", [False, True])
def test_undo_recovers_one_verified_epoch(saved, lost):
    saved.lost_reply = lost
    if lost:
        with pytest.raises(graph.NativeGraphExplorerError) as error:
            saved.undo()
        assert error.value.code == "withdrawal_unverified"
    else:
        assert saved.undo() == 8
    assert saved.undo() == saved.undo() == 8
    from apps.live_control_server.services import conversation_graph_write as chat

    result = graph.operation(saved.identity, saved.principal, receipt_only=True)
    assert result["status"] == "committed"
    assert {"connection", "connection_at_commit", "graph", "assertion_id"}.isdisjoint(
        result
    )
    for value in (
        saved.edge.source_id,
        saved.edge.target_id,
        saved.edge.assertion_id,
        *saved.source_names,
        *saved.target_names,
    ):
        assert value not in str(result)
    assert isinstance(chat.committed_reply(result, "graph_connect"), chat.HiddenCommit)
    assert saved.seen.count("withdraw") == 1 and saved.seen.count("commit") == 1
    assert saved.saved()["status"] == "committed"


@pytest.mark.parametrize(
    "case", ["operation", "source", "edge", "authority", "shared", "binding"]
)
def test_changed_target_or_support_cannot_be_withdrawn(saved, case):
    kwargs = {}
    if case == "operation":
        kwargs["identity"] = saved.identity.model_copy(update={"operation_id": "other"})
    elif case == "source":
        kwargs["source_id"] = saved.edge.target_id
    elif case == "edge":
        kwargs["assertion_id"] = "asrt:other"
    elif case == "authority":
        saved.published = replace(saved.published, child_revision_id="different")
    elif case == "shared":
        saved.shared = True
    else:
        saved.current["binding_version"] += 1
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        saved.undo(**kwargs)
    assert error.value.status == (503 if case == "authority" else 409)
    assert not saved.withdrawn
    assert saved.seen.count("withdraw") == int(case == "shared")


@pytest.mark.parametrize("failure", ["commit", "epoch"])
def test_acknowledgment_requires_the_same_historical_proof_and_epoch(saved, failure):
    if failure == "commit":
        saved.history = replace(saved.history, child_revision_id="other")
    else:
        saved.echo_epoch = 9
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        saved.undo()
    assert saved.withdrawn and error.value.code == "withdrawal_unverified"
    saved.history = saved.published
    saved.echo_epoch = 8
    assert saved.undo() == 8
    assert saved.seen.count("withdraw") == 1
