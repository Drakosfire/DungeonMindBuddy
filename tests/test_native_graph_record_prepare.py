"""Buddy reservation, scoped evidence admission and interruption boundaries."""

from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest
from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand

from apps.live_control_server.services import (
    native_graph_explorer as graph,
)
from apps.live_control_server.services import (
    native_graph_record_prepare as service,
)
from tests.test_native_graph_explorer import InMemoryExplorerStore
from tests.test_native_graph_record_admission import create  # noqa: F401


@pytest.fixture
def flow(request, monkeypatch):
    _, head, current, seen = request.getfixturevalue("create")
    bound = dict(current)
    principal = graph.NativeGraphPrincipal("editor", "gm", "local_operator")
    request = graph.NativeGraphExplorerCreateRequest(
        **bound,
        expected_revision_id=head.revision_id,
        operation_id=str(uuid4()),
        name=" Écho ",
        object_kind="person",
        kind="create_object",
    )
    store = InMemoryExplorerStore(principal.subject, request.managed_world_id)
    store.rows = {}
    case = SimpleNamespace(
        request=request,
        store=store,
        seen=seen,
        head=head,
        current=current,
        receipt=None,
        lost=False,
        commands=[],
        saved=lambda: store.get_operation(request.operation_id),
    )

    def run(value=request):
        with store.atomic():
            return service.prepare_record_create(
                value,
                principal,
                store=store,
                bound=bound,
                database="database",
                dispatch="turn",
            )

    def pin(source, database):
        assert database == "database"
        assert case.saved()["status"] == "unknown"
        assert source.authorize(None, source.request)
        assert not source.authorize(
            None, source.request.model_copy(update={"body_text": "different"})
        )
        case.commands.append(source.request.model_dump_json())
        seen.append("pin")
        return SimpleNamespace(
            space_id=source.request.space_id, publication_id=source.request.admission_id
        )

    def read(source, database, pin):
        assert source.authorize(None, source.request)
        seen.append("read")
        return case.receipt

    def publish(source, database, pin):
        assert source.authorize(None, source.request)
        seen.append("publish")
        case.receipt = SimpleNamespace(
            publication_receipt=SimpleNamespace(published_revision_id="rev:source"),
            bindings=(SimpleNamespace(evidence_ref_id="ref"),),
            model_dump_json=lambda: '{"source":true}',
        )
        if case.lost:
            raise TimeoutError

    def review(db, source, pin, receipt, payload, *args):
        assert receipt is case.receipt
        assert payload["name"] == "Écho"
        seen.append("review")
        return {"review": "one"}

    case.run = run
    monkeypatch.setattr(store, "bind_turn", seen.append, raising=False)
    monkeypatch.setattr(store, "checkpoint", lambda: seen.append("checkpoint"))
    monkeypatch.setattr(RecordSourceCommand, "prepare", pin)
    monkeypatch.setattr(RecordSourceCommand, "read", read)
    monkeypatch.setattr(RecordSourceCommand, "dispatch", publish)
    case.real_review = service._review
    monkeypatch.setattr(service, "_review", review)
    return case


@pytest.mark.parametrize("lost", [True, False])
def test_prepare_binds_turn_before_evidence_and_verifies_reply(flow, lost):
    flow.lost = lost
    result = flow.run()
    assert result["status"] == "prepared"
    assert result["parent_revision_id"] == "rev:source"
    assert result["operation_id"] == flow.request.operation_id
    assert "Écho" in result["review"]["summary"]
    assert "created_node_id" not in result
    assert flow.saved()["prepared"] == {"review": "one"}
    assert [x for x in flow.seen if x != "access"] == [
        "enter",
        "leave",
        "turn",
        "checkpoint",
        "pin",
        "read",
        "publish",
        "read",
        "review",
    ]
    with pytest.raises(ValueError, match="pre-review"):
        flow.run()
    assert flow.seen.count("publish") == 1


def test_resume_after_admission_uses_original_reservation(flow, monkeypatch):
    review = service._review

    def interrupt(*args):
        raise TimeoutError

    monkeypatch.setattr(service, "_review", interrupt)
    with pytest.raises(TimeoutError):
        flow.run()
    assert flow.saved()["status"] == "unknown"
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        flow.run(flow.request.model_copy(update={"name": "another"}))
    assert error.value.code == "operation_id_conflict"

    def current(db, *, space_id, expected_revision_id, authorize):
        assert expected_revision_id is None
        assert authorize(None, space_id, None)
        flow.head.revision_id = "rev:source"
        return flow.head

    monkeypatch.setattr(service.admission, "_read_head", current)
    monkeypatch.setattr(service, "_review", review)
    assert flow.run()["status"] == "prepared"
    assert len(flow.commands) == 2 and flow.commands[0] == flow.commands[1]
    assert flow.seen.count("publish") == flow.seen.count("turn") == 1


def test_new_head_without_source_cannot_rebase_a_retry(flow, monkeypatch):
    def stop(*args):
        raise TimeoutError

    monkeypatch.setattr(RecordSourceCommand, "dispatch", stop)
    with pytest.raises(TimeoutError):
        flow.run()
    flow.head.revision_id = "other"
    monkeypatch.setattr(service.admission, "_read_head", lambda *a, **kw: flow.head)
    assert flow.run()["code"] == "stale_revision"
    assert flow.saved()["status"] == "rejected"


def test_worldkeeper_lookup_is_limited_to_the_admitted_source(flow, monkeypatch):
    def select(
        database,
        *,
        source,
        source_intent,
        authorize,
        space_id,
        expected_parent_revision_id,
        entity_ids,
        evidence_ref_ids,
    ):
        exact = service.AddLookup(
            "space:A", "rev:source", frozenset(), frozenset(), frozenset({"ref"})
        )
        assert authorize(None, exact)
        assert not authorize(None, replace(exact, revision_id="other"))
        assert not authorize(None, replace(exact, evidence_ids=frozenset({"other"})))
        assert not authorize(None, replace(exact, entity_ids=frozenset({"hidden"})))
        raise service.KnowledgeStaleParentRevisionError(
            space_id=space_id,
            expected_parent_revision_id=expected_parent_revision_id,
            actual_head_revision_id="other",
        )

    monkeypatch.setattr(service, "_review", flow.real_review)
    monkeypatch.setattr(service, "read_record_preparation", select)
    assert flow.run()["status"] == "rejected"
    assert flow.saved()["prepared"] is None


def test_binding_changed_inside_source_transaction(flow, monkeypatch):
    def revoke(source, db, pin):
        flow.current["binding_version"] += 1
        source.authorize(None, source.request)
        pytest.fail("displaced binding admitted")

    monkeypatch.setattr(RecordSourceCommand, "dispatch", revoke)
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        flow.run()
    assert error.value.code == "binding_changed"
    assert flow.saved()["status"] == "unknown"
    assert "review" not in flow.seen


def test_exact_worldkeeper_packet_reopens_from_the_reserved_source(flow, monkeypatch):
    from dungeonmind.application.vnext.native_source_admission import (
        plan_source_record_revision,
    )
    from dungeonmind.application.vnext.record_add import AddDependencies
    from dungeonmind.application.vnext.record_publication import RecordPublicationIntent
    from dungeonmind.application.vnext.record_source import source_companion
    from dungeonmind.contracts.vnext.publication import KnowledgePublicationReceiptV2
    from dungeonmind.infrastructure.postgres.record_add import RecordPreparation

    from tests.test_governed_native_source_publication_adoption import setup

    case = setup()
    parent = case.repo.get_revision(
        case.space, case.root.published_revision_id
    ).revision
    flow.current["native_world_id"] = case.space
    flow.head.space_id = case.space
    flow.head.revision_id = parent.revision_id
    request = flow.request.model_copy(
        update={
            "native_world_id": case.space,
            "expected_revision_id": parent.revision_id,
        }
    )

    def read(db, *, space_id, expected_revision_id, authorize):
        assert authorize(None, case.space, parent.revision_id)
        return flow.head

    def prepare(source, db):
        _, child = plan_source_record_revision(
            parent=parent,
            request=source.request,
            domain_contract=case.domain,
            semantic_profile=case.profile,
        )
        flow.child = child
        return RecordPublicationIntent.from_plan(source.request.admission_id, child)

    def dispatch(source, db, pin):
        publication = KnowledgePublicationReceiptV2(
            schema_version="dm_knowledge_publication_receipt_v2",
            space_id=case.space,
            publication_id=pin.publication_id,
            command_sha256=pin.command_sha256,
            expected_parent_revision_id=parent.revision_id,
            published_revision_id=flow.child.revision_id,
            header_sha256=pin.header_sha256,
            change_sha256=flow.child.change_sha256,
            status="published",
        )
        flow.receipt, flow.parts = source_companion(
            request=source.request, publication=publication, epoch=4
        )

    def lookup(
        db,
        *,
        source,
        source_intent,
        authorize,
        space_id,
        expected_parent_revision_id,
        entity_ids,
        evidence_ref_ids,
    ):
        selected = service.AddLookup(
            space_id,
            expected_parent_revision_id,
            entity_ids,
            frozenset(),
            evidence_ref_ids,
        )
        assert authorize(None, selected) and source.authorize(None, source.request)
        return RecordPreparation(
            flow.child,
            source_intent,
            AddDependencies(
                selected, frozenset(), frozenset(), tuple(flow.parts.evidence)
            ),
        )

    monkeypatch.setattr(service.admission, "_read_head", read)
    monkeypatch.setattr(service, "_review", flow.real_review)
    monkeypatch.setattr(RecordSourceCommand, "prepare", prepare)
    monkeypatch.setattr(RecordSourceCommand, "dispatch", dispatch)
    monkeypatch.setattr(service, "read_record_preparation", lookup)
    identity = graph.NativeGraphExplorerOperationRequest(
        managed_world_id="example", operation_id=request.operation_id
    )
    principal = graph.NativeGraphPrincipal("editor", "gm", "local_operator")
    with flow.store.atomic():
        result = service.prepare_record_create(
            request,
            principal,
            store=flow.store,
            database="database",
            bound=flow.current,
        )
    assert result["status"] == "prepared"
    review = service.recovery.reopen_record_review(
        flow.saved(),
        identity=identity,
        principal=principal,
        bound=flow.current,
        database="database",
        domain=case.domain,
        profile=case.profile,
        graph_schema=flow.head.graph_schema,
        authorize=lambda *_: True,
    )
    assert review.record_parent.header_sha256 == flow.child.header_sha256
    assert review.expected_parent_revision_id == flow.child.revision_id
    assert review.dungeonmind_publication_id == graph._publication_id(
        request.operation_id, "editor", flow.current
    )


@pytest.mark.parametrize("issue", ["access", "journal", "unverified"])
def test_never_save_a_review_after_a_failed_boundary(flow, monkeypatch, issue):
    def denied(*args):
        raise graph.NativeGraphExplorerError("access_denied", "Denied", 403)

    def publish(source, db, pin):
        if issue == "access":
            monkeypatch.setattr(graph, "_require_access", denied)

    if issue == "journal":
        monkeypatch.setattr(flow.store, "mark_prepared", lambda *args, **kwargs: None)
        with pytest.raises(ValueError, match="readback"):
            flow.run()
    else:
        monkeypatch.setattr(RecordSourceCommand, "dispatch", publish)
        with pytest.raises(graph.NativeGraphExplorerError) as error:
            flow.run()
        assert error.value.code == (
            "access_denied" if issue == "access" else "source_unverified"
        )
    assert flow.saved()["status"] == "unknown"
    assert flow.saved()["prepared"] is None
