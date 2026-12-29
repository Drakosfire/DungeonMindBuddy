"""Buddy reservation, scoped evidence admission and interruption boundaries."""

from dataclasses import replace
from importlib import reload
from types import SimpleNamespace
from uuid import uuid4

import pytest
from dungeonmind.infrastructure.postgres.record_source import RecordSourceCommand
from worldkeeper.application.commit import PreparedChangeStale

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
            return service.prepare_record_change(
                value,
                principal,
                store=store,
                bound=bound,
                database="database",
                record=store.get_operation(value.operation_id),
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

    def read(source, database, pin=None):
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

    def review(db, source, pin, payload, *args):
        assert case.receipt is not None
        assert payload["name"] == "Écho"
        seen.append("review")
        return {"review": "one"}, case.receipt

    case.run = run
    monkeypatch.setattr(store, "bind_turn", seen.append, raising=False)
    monkeypatch.setattr(store, "checkpoint", lambda: seen.append("checkpoint"))
    monkeypatch.setattr(RecordSourceCommand, "prepare", pin)
    monkeypatch.setattr(RecordSourceCommand, "read", read)
    monkeypatch.setattr(RecordSourceCommand, "read_from_request", read)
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
        "publish",
        *(["read"] if lost else []),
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
    before_retry = len(flow.seen)
    assert flow.run()["status"] == "prepared"
    assert len(flow.commands) == 2 and flow.commands[0] == flow.commands[1]
    assert flow.seen.count("publish") == flow.seen.count("turn") == 1
    assert [x for x in flow.seen[before_retry:] if x in {"read", "publish", "review"}] == [
        "read", "review",
    ]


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
        entity_ids,
    ):
        exact = service.AddLookup(
            "space:A", "rev:source", frozenset(), frozenset(), frozenset({"ref"})
        )
        assert authorize(None, exact, flow.receipt)
        assert not authorize(None, replace(exact, revision_id="other"), flow.receipt)
        assert not authorize(None, replace(exact, evidence_ids=frozenset({"other"})), flow.receipt)
        assert not authorize(None, replace(exact, entity_ids=frozenset({"hidden"})), flow.receipt)
        raise service.KnowledgeStaleParentRevisionError(
            space_id=exact.space_id,
            expected_parent_revision_id=exact.revision_id,
            actual_head_revision_id="other",
        )

    monkeypatch.setattr(service, "_review", flow.real_review)
    monkeypatch.setattr(service, "read_native_source_preparation", select)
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


def _public_record_route(flow, monkeypatch):
    from contextlib import nullcontext

    monkeypatch.setattr(graph, "_open_store", lambda *args: nullcontext(flow.store))
    monkeypatch.setattr(
        graph.native,
        "read_repository",
        lambda: graph.native.GraphReadRepository("database"),
    )
    monkeypatch.setattr(graph.native, "record_database", lambda: "database")


def _prepare_worldkeeper(flow, monkeypatch, *, connect=False, connected=False):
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

    if connect:
        request = graph.NativeGraphExplorerConnectRequest(
            **flow.current,
            operation_id=request.operation_id,
            expected_revision_id=parent.revision_id,
            kind="connect",
            source_id="entity:A",
            target_id="entity:B",
            predicate="visited",
        )

    def read(db, *, space_id, expected_revision_id, authorize):
        assert authorize(None, case.space, expected_revision_id)
        assert expected_revision_id in (None, flow.head.revision_id)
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
        if connect or connected:
            flow.head.revision_id = flow.child.revision_id

    def lookup(
        db,
        *,
        source,
        source_intent,
        authorize,
        entity_ids,
    ):
        selected = service.AddLookup(
            source_intent.space_id,
            flow.child.revision_id,
            entity_ids,
            frozenset(),
            frozenset(binding.evidence_ref_id for binding in flow.receipt.bindings),
        )
        if connected:
            assert entity_ids == {"entity:A"}
            assert not authorize(None, replace(selected, entity_ids=frozenset()), flow.receipt)
            assert not authorize(
                None, replace(selected, entity_ids=entity_ids | {"entity:B"}), flow.receipt,
            )
        assert authorize(None, selected, flow.receipt) and source.authorize(None, source.request)
        return RecordPreparation(
            flow.child,
            source_intent,
            AddDependencies(
                selected, entity_ids, frozenset(), tuple(flow.parts.evidence)
            ),
        ), flow.receipt

    monkeypatch.setattr(service.admission, "_read_head", read)
    monkeypatch.setattr(service, "_review", flow.real_review)
    monkeypatch.setattr(RecordSourceCommand, "prepare", prepare)
    monkeypatch.setattr(RecordSourceCommand, "dispatch", dispatch)
    monkeypatch.setattr(service, "read_native_source_preparation", lookup)
    identity = graph.NativeGraphExplorerOperationRequest(
        managed_world_id="example", operation_id=request.operation_id
    )
    principal = graph.NativeGraphPrincipal("editor", "gm", "local_operator")
    _public_record_route(flow, monkeypatch)
    result = graph.prepare(request, principal)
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
    flow.request, flow.identity, flow.principal = request, identity, principal
    flow.review = review
    return flow


def test_exact_worldkeeper_packet_reopens_from_the_reserved_source(flow, monkeypatch):
    _prepare_worldkeeper(flow, monkeypatch)
    review = flow.review
    assert review.record_parent.header_sha256 == flow.child.header_sha256
    assert review.expected_parent_revision_id == flow.child.revision_id
    assert review.dungeonmind_publication_id == graph._publication_id(
        flow.request.operation_id, "editor", flow.current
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
        monkeypatch.setattr(service, "_review", flow.real_review)

        def missing(*args, **kwargs):
            raise service.NativeSourceReceiptUnavailable

        monkeypatch.setattr(service, "read_native_source_preparation", missing)
        with pytest.raises(graph.NativeGraphExplorerError) as error:
            flow.run()
        assert error.value.code == (
            "access_denied" if issue == "access" else "source_unverified"
        )
    assert flow.saved()["status"] == "unknown"
    assert flow.saved()["prepared"] is None


@pytest.fixture
def reviewed(flow, monkeypatch):
    return _reviewed_creation(flow, monkeypatch)


def _reviewed_creation(flow, monkeypatch, *, connected=False):
    from dungeonmind.application.vnext.record_revision import record_revision_id
    from worldkeeper.application.authority import (
        CommitAuthorityWitness,
        CommitResultBinding,
    )
    from worldkeeper.application.contracts import RecordChildProof

    from apps.live_control_server.services import native_graph_record_commit as commit

    _prepare_worldkeeper(flow, monkeypatch, connected=connected)
    review = flow.review
    proof = RecordChildProof("d" * 64, "e" * 64)
    child = record_revision_id(proof.header_sha256)
    witness = CommitAuthorityWitness(
        review.space_id,
        review.prepared_change_id,
        review.expected_parent_revision_id,
        child,
        None,
        (
            CommitResultBinding("new-object", "entity", "ent:1"),
            CommitResultBinding("new-object-name", "assertion", "asrt:1"),
            CommitResultBinding("new-object-classification", "assertion", "asrt:2"),
        )
        + (
            (CommitResultBinding("new-relationship", "assertion", "asrt:edge"),)
            if connected
            else ()
        ),
        proof,
    )
    flow.authority = commit.DungeonMindRecordCommitAuthority
    flow.published = None
    flow.visible = True
    flow.narrow = False
    flow.name_row = SimpleNamespace(
        subject_entity_id="ent:1",
        assertion_id="asrt:1",
        predicate="dnd5e:name",
        value=SimpleNamespace(kind="literal", value="Écho"),
    )

    def current(db, *, space_id, expected_revision_id, authorize):
        assert expected_revision_id is None and authorize(None, space_id, None)
        return flow.head

    def send(writer, prepared):
        assert flow.saved()["status"] == "unknown"
        assert prepared == review
        if connected:
            gate = writer.link_admission
            assert gate.visibility_witness_predicate == "dnd5e:name"
            assert gate.request.revision_id == review.expected_parent_revision_id
            assert gate.intent.existing_id == "entity:A"
            assert gate.intent.new_object_end == flow.request.new_object_end
            assert gate.authorize(None, frozenset({"entity:A"}), gate.request)
            assert not gate.authorize(None, frozenset({"ent:1"}), gate.request)
        assert writer.expected_review == prepared
        command = writer._command(prepared)
        assert command.authorize(None, command.contribution.model_copy(deep=True))
        assert not command.authorize(None, command.contribution.model_copy(update={"items": []}))
        flow.seen.append("commit")
        flow.published = commit.WorldChangeCommitter.verified_change_from_witness(
            prepared, witness
        )
        return witness

    def lookup(writer, prepared):
        assert prepared == review
        flow.seen.append("lookup")
        return flow.published

    def visible(db, *, selection, request, authorize, source_intent, **kw):
        assert selection.entity_id == "ent:1"
        assert selection.assertion_ids == {"asrt:1", "asrt:2"}
        assert request.revision_id == (None if flow.narrow else "current")
        assert source_intent.expected_published_revision_id == flow.child.revision_id
        assert authorize(None, selection, request)
        assert not authorize(None, replace(selection, entity_id="ent:other"), request)
        if flow.visible:
            return SimpleNamespace(
                space_id=review.space_id,
                current_revision_id="current",
                child_revision_id=child,
                entity_id="ent:1",
                assertions=(flow.name_row, SimpleNamespace(assertion_id="asrt:2")),
            )

    def canvas(*args):
        assert flow.saved()["status"] == "committed"
        return {
            "graph": {
                "revision_id": "current",
                "nodes": [{"id": "ent:1"}, {"id": "ent:other"}],
            }
        }

    monkeypatch.setattr(service.admission, "_read_head", current)
    monkeypatch.setattr(flow.authority, "commit_and_verify", send)
    monkeypatch.setattr(flow.authority, "read_prepared_change", lookup)
    monkeypatch.setattr(commit, "read_admitted_record_object", visible)
    flow.read_object = visible
    flow.child_id = child
    monkeypatch.setattr(graph, "_graph_envelope", canvas)
    flow.confirm = lambda: graph.confirm(flow.identity, flow.principal)
    flow.lookup = lambda: graph.operation(flow.identity, flow.principal, resume=True)
    flow.prepare = lambda: graph.prepare(flow.request, flow.principal)
    return flow


def test_confirm_replay_checks_the_same_commit_and_current_visibility(reviewed):
    case = reviewed
    assert case.prepare()["status"] == case.lookup()["status"] == "prepared"
    assert "commit" not in case.seen
    saved = case.confirm()
    assert saved["status"] == "committed" and saved["created_node_id"] == "ent:1"
    assert len(saved["graph"]["graph"]["nodes"]) == 2
    assert case.lookup() == case.confirm() == case.prepare() == saved
    case.visible = False
    assert "created_node_id" not in case.lookup()
    assert case.seen.count("commit") == 1


def test_lost_confirmation_reconciles_before_dispatch(reviewed, monkeypatch):
    case = reviewed
    send = case.authority.commit_and_verify

    def lose(writer, prepared):
        send(writer, prepared)
        raise TimeoutError

    monkeypatch.setattr(case.authority, "commit_and_verify", lose)
    with pytest.raises(
        graph.NativeGraphExplorerError, match="verification unavailable"
    ):
        case.confirm()
    assert case.saved()["status"] == "unknown"
    assert case.lookup()["created_node_id"] == "ent:1"
    assert case.saved()["status"] == "committed"
    assert case.seen.count("commit") == 1


def test_missing_receipt_does_not_dispatch_on_read(reviewed):
    case = reviewed
    case.store.mark_unknown(case.request.operation_id, updated_at=graph._now())
    result = case.lookup()
    assert result["status"] == "unknown"
    assert result["recovery_action"] == "retry_confirm"
    assert "commit" not in case.seen
    assert case.confirm()["status"] == "committed"
    case.published = None
    with pytest.raises(graph.NativeGraphExplorerError):
        case.confirm()
    assert case.seen.count("commit") == 1


def test_stale_confirmation_is_terminal(reviewed, monkeypatch):
    def stale(*args):
        raise PreparedChangeStale("moved")

    monkeypatch.setattr(reviewed.authority, "commit_and_verify", stale)
    result = reviewed.confirm()
    assert result["status"] == "rejected" and result["code"] == "stale_revision"
    assert reviewed.confirm() == reviewed.lookup() == result


def test_record_review_cannot_be_sent_after_binding_change(reviewed):
    reviewed.current["binding_version"] += 1
    assert reviewed.confirm()["status"] == "unknown"
    assert "commit" not in reviewed.seen


def test_managed_http_routes_keep_canvas_and_operation_contract(reviewed):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from apps.live_control_server.routes import native_graph_explorer as routes

    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[routes.native_graph_explorer_dependency] = lambda: (
        reviewed.principal
    )
    prefix = "/api/live/native-graph-explorer/"
    with TestClient(app) as client:
        prepared = client.post(prefix + "prepare", json=reviewed.request.model_dump())
        assert prepared.status_code == 200
        assert prepared.json()["status"] == "prepared"
        assert "created_node_id" not in prepared.json()
        key = reviewed.identity.model_dump()
        saved = client.post(prefix + "confirm", json=key)
        assert saved.status_code == 200
        result = saved.json()
        assert result["schema"] == "dmb_native_graph_explorer_v1"
        assert result["status"] == "committed"
        assert result["operation_id"] == key["operation_id"]
        assert result["created_node_id"] == "ent:1"
        assert len(result["graph"]["graph"]["nodes"]) == 2
        assert client.post(prefix + "operations/read", json=key).json() == result


def test_failed_record_head_does_not_reserve_an_operation(flow, monkeypatch):
    from contextlib import nullcontext

    def fail(*args, **kwargs):
        raise TimeoutError

    monkeypatch.setattr(graph, "_open_store", lambda *args: nullcontext(flow.store))
    monkeypatch.setattr(graph.native, "record_database", lambda: "database")
    monkeypatch.setattr(service.admission, "_read_head", fail)
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        graph.prepare(
            flow.request, graph.NativeGraphPrincipal("editor", "gm", "local_operator")
        )
    assert error.value.code == "native_preparation_unavailable"
    assert flow.saved() is None


def test_access_revoked_on_commit_readback_prevents_display(reviewed, monkeypatch):
    def deny(*args):
        raise graph.NativeGraphExplorerError("access_denied", "Denied", 403)

    send = reviewed.authority.commit_and_verify

    def revoke(writer, plan):
        result = send(writer, plan)
        monkeypatch.setattr(graph, "_require_access", deny)
        return result

    monkeypatch.setattr(reviewed.authority, "commit_and_verify", revoke)
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        reviewed.confirm()
    assert error.value.status == 403
    assert reviewed.saved()["status"] == "unknown"


def test_canvas_limit_after_commit_is_recoverable_without_republishing(
    reviewed, monkeypatch
):
    def oversized(*args):
        raise graph.NativeGraphExplorerError(
            "native_graph_response_limit", "Canvas too large.", 413
        )

    with monkeypatch.context() as patch:
        patch.setattr(graph, "_graph_envelope", oversized)
        with pytest.raises(graph.NativeGraphExplorerError) as error:
            reviewed.confirm()
        assert error.value.status == 503 and error.value.code == "receipt_unavailable"
        assert reviewed.saved()["status"] == "committed"
    assert reviewed.lookup()["created_node_id"] == "ent:1"
    assert reviewed.seen.count("commit") == 1


@pytest.mark.parametrize(
    "code,status", [("access_denied", 403), ("binding_changed", 409)]
)
def test_conversation_cannot_infer_rejection_from_failed_post_commit_access(
    reviewed, monkeypatch, code, status
):
    from apps.live_control_server.services import conversation_graph_write as chat

    events = []

    def denied(*args):
        raise graph.NativeGraphExplorerError(code, "Access changed", status)

    def complete(*args, **kwargs):
        return reviewed.confirm()

    with monkeypatch.context() as patch:
        patch.setattr(graph, "_graph_envelope", denied)
        patch.setattr(chat.pi_graph_connect, "execute", complete)
        with pytest.raises(chat.GraphWriteUnverified) as error:
            chat.execute(
                SimpleNamespace(step=None, tool="graph_add"),
                principal=reviewed.principal,
                world_id="example",
                turn_id="test",
                observe=events.append,
            )
        assert error.value.__cause__.status == status
        assert [event["stage"] for event in events] == ["unknown"]
        assert reviewed.saved()["status"] == "committed"
    assert reviewed.lookup()["created_node_id"] == "ent:1"
    assert reviewed.seen.count("commit") == 1


def test_hosted_revocation_releases_claim_without_rejecting_save(reviewed, monkeypatch):
    from fastapi import HTTPException

    from apps.live_control_server.services import (
        conversation_graph_write as chat,
    )
    from apps.live_control_server.services import (
        hosted_native_graph_access as hosted,
    )
    from apps.live_control_server.services.agent_turn_service import (
        AgentTurnServiceError,
    )

    events, failures = [], []
    turn = SimpleNamespace(
        world_id="example",
        conversation_id=uuid4(),
        turn_id=uuid4(),
        revision=3,
        effect_root=uuid4(),
    )
    fence = SimpleNamespace(
        turn=turn,
        trace=None,
        renewer=SimpleNamespace(renew_now=lambda: None),
        stop=lambda: (turn, None),
        service=SimpleNamespace(fail_turn=failures.append),
    )

    def denied(*args):
        raise hosted._denied()

    def complete(*args, **kwargs):
        return reviewed.confirm()

    with monkeypatch.context() as patch:
        patch.setattr(graph, "_graph_envelope", denied)
        patch.setattr(chat.pi_graph_connect, "execute", complete)
        with pytest.raises(AgentTurnServiceError) as error:
            chat.complete_claim(
                fence,
                SimpleNamespace(step=None, tool="graph_add"),
                principal=reviewed.principal,
                calls=[],
                transport=None,
                capture=SimpleNamespace(observe=events.append),
            )
        assert error.value.code == "conversation_graph_write_unverified"
        assert [event["stage"] for event in events] == ["unknown"]
        assert len(failures) == 1 and failures[0].turn_id == turn.turn_id
        assert failures[0].expected_revision == turn.revision
        assert failures[0].failure_code == error.value.code
        with pytest.raises(HTTPException) as direct:
            reviewed.confirm()
        assert direct.value.status_code == 403
        assert reviewed.saved()["status"] == "committed"
    assert reviewed.lookup()["created_node_id"] == "ent:1"
    assert reviewed.seen.count("commit") == 1


def test_conversation_receipt_uses_admitted_name_without_projecting_a_canvas(
    reviewed, monkeypatch
):
    from apps.live_control_server.services import conversation_graph_write as chat

    case = reviewed
    case.narrow = True

    def canvas(*args):
        pytest.fail("a conversation receipt must not load the graph")

    with monkeypatch.context() as patch:
        patch.setattr(graph, "_graph_envelope", canvas)
        result = graph.confirm(case.identity, case.principal, receipt_only=True)
        assert "graph" not in result
        assert result["creation"] == graph.AdmittedGraphCreation("ent:1", "Écho")
        assert result == graph.operation(
            case.identity, case.principal, receipt_only=True
        )
        assert result == graph.prepare(case.request, case.principal, receipt_only=True)
        reply = chat.committed_reply(result, "graph_add")
        assert reply.receipt.node_id == "ent:1" and "Écho" in reply.text
        case.visible = False
        hidden = graph.operation(case.identity, case.principal, receipt_only=True)
        assert hidden["status"] == "committed"
        assert "creation" not in hidden and "created_node_id" not in hidden
        assert "Écho" not in str(hidden)
        assert isinstance(chat.committed_reply(hidden, "graph_add"), chat.HiddenCommit)
    case.visible = True
    case.narrow = False
    public = case.lookup()
    assert "creation" not in public and public["created_node_id"] == "ent:1"
    assert public["graph"]["graph"]["revision_id"] == "current"
    assert case.seen.count("commit") == 1


@pytest.mark.parametrize("mismatch", ["subject", "assertion", "value", "predicate"])
def test_conversation_receipt_rejects_unrelated_or_changed_name(reviewed, mismatch):
    case = reviewed
    case.narrow = True
    if mismatch == "subject":
        case.name_row.subject_entity_id = "ent:other"
    elif mismatch == "assertion":
        case.name_row.assertion_id = "asrt:other"
    elif mismatch == "value":
        case.name_row.value.value = "other"
    else:
        case.name_row.predicate = "other"
    with pytest.raises(graph.NativeGraphOutcomeUnverified):
        graph.confirm(case.identity, case.principal, receipt_only=True)
    assert case.saved()["status"] == "committed"
    assert case.seen.count("commit") == 1


@pytest.fixture
def link(flow, monkeypatch):
    flow.link = graph.NativeGraphExplorerConnectRequest(
        **flow.current,
        operation_id=flow.request.operation_id,
        expected_revision_id=flow.head.revision_id,
        kind="connect",
        source_id="entity:A",
        target_id="entity:B",
        predicate=" visited ",
    )
    ids = frozenset(("entity:A", "entity:B"))
    flow.endpoints = SimpleNamespace(head=flow.head, entity_ids=ids, links=())
    flow.edge = SimpleNamespace(
        source_id="entity:A",
        target_id="entity:B",
        assertion_id="asrt:one",
        predicate="dungeonbuddy.custom:visited",
    )

    initial = service.admission._read_head
    dispatch = RecordSourceCommand.dispatch

    def read(db, *, space_id, expected_revision_id, authorize):
        if expected_revision_id == "rev:1":
            return initial(
                db,
                space_id=space_id,
                expected_revision_id=expected_revision_id,
                authorize=authorize,
            )
        assert expected_revision_id is None
        assert authorize(None, space_id, expected_revision_id)
        return flow.head

    def publish(source, db, pin):
        try:
            return dispatch(source, db, pin)
        finally:
            if flow.receipt is not None:
                flow.head.revision_id = flow.receipt.publication_receipt.published_revision_id

    monkeypatch.setattr(service.admission, "_read_head", read)
    monkeypatch.setattr(RecordSourceCommand, "dispatch", publish)

    def select(db, *, request, entity_ids, authorize, **kwargs):
        assert entity_ids == ids and authorize(None, entity_ids, request)
        assert request.revision_id == flow.head.revision_id
        flow.seen.append("select")
        return flow.endpoints

    def review(db, source, pin, payload, *args):
        assert payload["predicate"] == "visited"
        assert (payload["source_id"], payload["target_id"]) == ("entity:A", "entity:B")
        flow.seen.append("review")
        return {"review": "link"}, flow.receipt

    monkeypatch.setattr(service.admission, "_read_endpoints", select)
    monkeypatch.setattr(service, "_review", review)
    return flow


def test_link_admits_both_endpoints_before_binding_and_reuses_lost_reply(link):
    link.lost = True
    link.endpoints.links = (
        SimpleNamespace(
            **(vars(link.edge) | {"target_id": "entity:A", "source_id": "entity:B"})
        ),
    )
    result = link.run(link.link)
    assert result["status"] == "prepared"
    assert result["parent_revision_id"] == "rev:source"
    assert link.saved()["prepared"] == {"review": "link"}
    assert (
        link.seen.index("select") < link.seen.index("turn") < link.seen.index("publish")
    )
    assert link.seen.count("publish") == 1


def test_duplicate_or_hidden_link_does_not_reserve_or_publish(link):
    link.endpoints.links = (link.edge,)
    result = link.run(link.link)
    assert result["status"] == "already_exists" and "assertion_id" not in result
    link.endpoints.entity_ids = frozenset({"entity:A"})
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        link.run(link.link)
    assert error.value.code == "unknown_endpoint"
    assert link.saved() is None
    assert "turn" not in link.seen and "pin" not in link.seen


@pytest.mark.parametrize("state", ["same", "advanced", "missing", "reversed"])
def test_public_duplicate_rechecks_revision_and_direction(link, monkeypatch, state):
    _public_record_route(link, monkeypatch)
    link.endpoints.links = (link.edge,)
    request = link.link
    principal = graph.NativeGraphPrincipal("editor", "gm", "local_operator")
    source, target = request.source_id, request.target_id
    if state == "reversed":
        source, target = target, source
    edge = {"source_id": source, "target_id": target, "predicate": "visited"}
    canvas = {
        "graph": {
            "revision_id": "later"
            if state == "advanced"
            else request.expected_revision_id,
            "edges": [] if state == "missing" else [edge],
        }
    }
    monkeypatch.setattr(graph, "_graph_envelope", lambda *_: canvas)
    if state == "same":
        result = graph.prepare(request, principal, dispatch="turn")
        assert result["status"] == "already_exists" and result["graph"] == canvas
    else:
        with pytest.raises(graph.NativeGraphExplorerError) as error:
            graph.prepare(request, principal, dispatch="turn")
        assert (error.value.status, error.value.code) == (409, "stale_revision")
    assert link.saved() is None
    assert {"turn", "checkpoint", "pin", "publish"}.isdisjoint(link.seen)


@pytest.mark.parametrize("later", ["visible", "hidden", "duplicate"])
def test_interrupted_link_rechecks_current_endpoints_without_rebasing(
    link, monkeypatch, later
):
    def stop(*args):
        raise TimeoutError

    with monkeypatch.context() as patch:
        patch.setattr(service, "_review", stop)
        with pytest.raises(TimeoutError):
            link.run(link.link)
    assert link.saved()["status"] == "unknown"
    with pytest.raises(graph.NativeGraphExplorerError) as error:
        link.run(link.link.model_copy(update={"target_id": "different"}))
    assert error.value.code == "operation_id_conflict"

    link.head.revision_id = "rev:source"
    if later == "hidden":
        link.endpoints.entity_ids = frozenset()
        with pytest.raises(graph.NativeGraphExplorerError) as error:
            link.run(link.link)
        assert error.value.code == "unknown_endpoint"
        assert link.saved()["prepared"] is None
    elif later == "duplicate":
        link.head.revision_id = "rev:other"
        link.endpoints.links = (link.edge,)
        assert link.run(link.link)["code"] == "stale_revision"
        assert link.saved()["status"] == "rejected"
    else:
        assert link.run(link.link)["status"] == "prepared"
        assert len(link.commands) == 2 and link.commands[0] == link.commands[1]
    assert link.seen.count("select") == (3 if later == "visible" else 2)
    assert link.seen.count("publish") == link.seen.count("turn") == 1


def test_link_worldkeeper_lookup_only_authorizes_exact_endpoints_and_evidence(
    link, monkeypatch
):
    def select(db, *, entity_ids, authorize, **kwargs):
        assert entity_ids == {"entity:A", "entity:B"}
        exact = service.AddLookup(
            "space:A", "rev:source", entity_ids, frozenset(), frozenset({"ref"})
        )
        assert authorize(None, exact, link.receipt)
        for edits in (
            {"entity_ids": entity_ids | {"extra"}},
            {"entity_ids": frozenset({"entity:A"})},
            {"evidence_ids": frozenset()},
            {"assertion_ids": frozenset({"edge:one"})},
            {"revision_id": "rev:1"},
        ):
            assert not authorize(None, replace(exact, **edits), link.receipt)
        raise service.KnowledgeStaleParentRevisionError(
            space_id="space:A",
            expected_parent_revision_id="rev:source",
            actual_head_revision_id="other",
        )

    monkeypatch.setattr(service, "_review", link.real_review)
    monkeypatch.setattr(service, "read_native_source_preparation", select)
    assert link.run(link.link)["code"] == "stale_revision"
    assert link.saved()["prepared"] is None


@pytest.mark.parametrize("change", ["hidden", "duplicate", "denied", "advanced", "new_epoch"])
def test_recheck_link_admission_after_worldkeeper_review(link, monkeypatch, change):
    review = service._review

    def changed(*args):
        packet = review(*args)
        link.head.revision_id = "rev:source"
        if change == "hidden":
            link.endpoints.entity_ids = frozenset({"entity:A"})
        elif change == "duplicate":
            link.endpoints.links = (link.edge,)
        elif change == "new_epoch":
            link.endpoints.head = SimpleNamespace(**(vars(link.head) | {"source_epoch": 5}))
        elif change == "advanced":
            def stale(*args, **kwargs):
                raise service.KnowledgeStaleParentRevisionError(
                    space_id=link.head.space_id,
                    expected_parent_revision_id="rev:source",
                    actual_head_revision_id="rev:other",
                )

            monkeypatch.setattr(service.admission, "_read_endpoints", stale)
        else:

            def deny(*args, **kwargs):
                raise graph.NativeGraphExplorerError("access_denied", "Denied", 403)

            monkeypatch.setattr(service.admission, "_read_endpoints", deny)
        return packet

    monkeypatch.setattr(service, "_review", changed)
    if change == "denied":
        with pytest.raises(graph.NativeGraphExplorerError) as exc:
            link.run(link.link)
        assert exc.value.code == "access_denied"
    elif change == "new_epoch":
        assert link.run(link.link)["status"] == "prepared"
    else:
        assert link.run(link.link)["code"] == "stale_revision"
        assert link.saved()["status"] == "rejected"
    assert (link.saved()["prepared"] is not None) == (change == "new_epoch")
    assert link.seen.count("publish") == 1


@pytest.fixture
def withdraw(reviewed, monkeypatch):
    def apply():
        receipt = reviewed.receipt

        def history(writer, candidate, *, source_receipt):
            assert candidate == reviewed.review and source_receipt == receipt
            assert writer.expected_review == candidate
            command = writer._command(candidate)
            assert command.authorize(None, command.contribution.model_copy(deep=True))
            reviewed.seen.append("history")
            if reviewed.published is not None:
                return SimpleNamespace(committed=reviewed.published, withdrawal_epoch=5)

        monkeypatch.setattr(RecordSourceCommand, "read_from_request", lambda *a: None)
        monkeypatch.setattr(reviewed.authority, "read_withdrawn_change", history)
        for name in ("read_prepared_change", "commit_and_verify"):
            monkeypatch.setattr(
                reviewed.authority,
                name,
                lambda *a: pytest.fail("active path after withdrawal"),
            )

    return apply


@pytest.mark.parametrize("lost", [True, False])
def test_withdrawn_commit_is_recovered_without_disclosing_the_object(
    reviewed, monkeypatch, withdraw, lost
):
    from apps.live_control_server.services import conversation_graph_write as chat

    if lost:
        send = reviewed.authority.commit_and_verify

        def lose(*args):
            send(*args)
            raise TimeoutError

        monkeypatch.setattr(reviewed.authority, "commit_and_verify", lose)
        with pytest.raises(graph.NativeGraphOutcomeUnverified):
            reviewed.confirm()
        assert reviewed.saved()["status"] == "unknown"
    else:
        assert reviewed.confirm()["created_node_id"] == "ent:1"

    withdraw()
    hidden = graph.operation(reviewed.identity, reviewed.principal, receipt_only=True)
    assert hidden["status"] == "committed" and reviewed.saved()["status"] == "committed"
    assert (
        "graph" not in hidden
        and "creation" not in hidden
        and "created_node_id" not in hidden
    )
    assert "Écho" not in str(hidden) and "ent:1" not in str(hidden)
    assert isinstance(chat.committed_reply(hidden, "graph_add"), chat.HiddenCommit)
    for public in (reviewed.lookup(), reviewed.confirm(), reviewed.prepare()):
        assert public["status"] == "committed" and "graph" in public
        assert "created_node_id" not in public and "creation" not in public
    assert reviewed.seen.count("history") == 4 and reviewed.seen.count("commit") == 1


@pytest.mark.parametrize("status", ["prepared", "unknown", "committed"])
def test_no_historical_commit_never_dispatches_after_withdrawal(
    reviewed, withdraw, status
):
    if status == "unknown":
        reviewed.store.mark_unknown(
            reviewed.request.operation_id, updated_at=graph._now()
        )
    elif status == "committed":
        reviewed.confirm()
        reviewed.published = None
    withdraw()
    if status == "committed":
        with pytest.raises(graph.NativeGraphOutcomeUnverified):
            reviewed.lookup()
        assert reviewed.saved()["status"] == "committed"
    elif status == "unknown":
        result = reviewed.lookup()
        assert result["status"] == "unknown" and "recovery_action" not in result
        assert reviewed.confirm()["status"] == "unknown"
    else:
        assert reviewed.confirm()["code"] == "source_withdrawn"
        assert reviewed.saved()["status"] == "rejected"


@pytest.mark.parametrize("issue", ["mismatch", "denied", "missing_source"])
def test_withdrawal_cannot_override_authority_or_journal(
    reviewed, withdraw, monkeypatch, issue
):
    reviewed.confirm()
    withdraw()
    if issue == "mismatch":
        reviewed.published = replace(reviewed.published, child_revision_id="other")
    else:

        def refuse(*args, **kwargs):
            if issue == "denied":
                raise PermissionError
            raise ValueError("missing source publication")

        monkeypatch.setattr(reviewed.authority, "read_withdrawn_change", refuse)
    with pytest.raises(graph.NativeGraphOutcomeUnverified):
        reviewed.lookup()
    assert reviewed.saved()["status"] == "committed"
    assert reviewed.seen.count("commit") == 1


@pytest.fixture
def reviewed_link(link, monkeypatch):
    from dungeonmind.application.vnext.record_revision import record_revision_id
    from worldkeeper.application.authority import (
        CommitAuthorityWitness,
        CommitResultBinding,
    )
    from worldkeeper.application.contracts import RecordChildProof

    from apps.live_control_server.services import native_graph_record_commit as commit

    _prepare_worldkeeper(link, monkeypatch, connect=True)
    plan = link.review
    (operation,) = plan.prepared_operations
    proof = RecordChildProof("d" * 64, "e" * 64)
    child = record_revision_id(proof.header_sha256)
    edge = link.edge
    witness = CommitAuthorityWitness(
        plan.space_id,
        plan.prepared_change_id,
        plan.expected_parent_revision_id,
        child,
        None,
        (CommitResultBinding(operation.client_op_id, "assertion", edge.assertion_id),),
        proof,
    )
    link.published = None
    link.visible = True
    link.claim = SimpleNamespace(
        assertion_id=edge.assertion_id,
        subject_entity_id=edge.source_id,
        predicate=operation.predicate,
        value=SimpleNamespace(entity_id=edge.target_id),
    )

    def send(writer, prepared):
        assert prepared == plan and link.saved()["status"] == "unknown"
        link.seen.append("commit")
        gate = writer.link_admission
        assert gate.visibility_witness_predicate == "dnd5e:name"
        assert gate.request.revision_id == plan.expected_parent_revision_id
        assert gate.authorize(None, link.endpoints.entity_ids, gate.request)
        assert not gate.authorize(None, frozenset({"other"}), gate.request)
        assert not gate.allow_links((edge,))
        reverse = SimpleNamespace(
            source_id=edge.target_id, target_id=edge.source_id, predicate=edge.predicate
        )
        assert gate.allow_links((reverse,))
        link.published = commit.WorldChangeCommitter.verified_change_from_witness(
            plan, witness
        )
        if link.lost:
            raise TimeoutError
        return witness

    def lookup(writer, prepared):
        assert prepared == plan
        link.seen.append("lookup")
        return link.published

    def visible(db, *, selection, request, authorize, source_intent, **kw):
        assert selection.assertion_id == edge.assertion_id
        assert (selection.source_id, selection.target_id) == (
            edge.source_id,
            edge.target_id,
        )
        assert selection.predicate == operation.predicate
        assert (
            request.revision_id == getattr(link, "canvas_revision", None)
            or request.revision_id is None
        )
        assert (
            source_intent.expected_published_revision_id
            == plan.expected_parent_revision_id
        )
        assert authorize(None, selection, request)
        assert not authorize(None, replace(selection, target_id="other"), request)
        if link.visible:
            return SimpleNamespace(
                space_id=plan.space_id,
                current_revision_id="later",
                child_revision_id=child,
                assertion=link.claim,
            )

    def strings(db, *, predicate, authorize, selection, request, **kw):
        assert predicate == "dnd5e:name" and request.revision_id is None
        assert not authorize(None, selection, "other", request)
        assert (
            kw["source_projection"]
            is service.admission.project_current_document_sources
        )
        edge = visible(
            db,
            selection=selection,
            request=request,
            authorize=lambda c, key, scope: authorize(c, key, predicate, scope),
            **kw,
        )
        if edge is not None:
            return SimpleNamespace(
                relationship=edge,
                source_values=link.source_names,
                target_values=link.target_names,
            )

    link.source_names = ("Ada",)
    link.target_names = ("Bay",)
    monkeypatch.setattr(commit, "read_admitted_link_strings", strings)

    def resolve(confirm=False):
        with link.store.atomic():
            return commit.resolve_link(
                link.saved(), link.current, link.principal, link.store, confirm=confirm
            )

    link.resolve = resolve
    link.authority = commit.DungeonMindRecordCommitAuthority
    monkeypatch.setattr(link.authority, "commit_and_verify", send)
    monkeypatch.setattr(link.authority, "read_prepared_change", lookup)
    monkeypatch.setattr(commit, "read_admitted_record_relationship", visible)
    return link


@pytest.mark.parametrize("lost", [True, False])
def test_internal_link_confirmation_verifies_visibility_without_redispatch(
    reviewed_link, lost
):
    case = reviewed_link
    assert case.resolve()["status"] == "prepared" and "commit" not in case.seen
    if lost:
        case.lost = True
        with pytest.raises(graph.NativeGraphOutcomeUnverified):
            case.resolve(True)
        assert case.saved()["status"] == "unknown"
        result = case.resolve()
    else:
        result = case.resolve(True)
    assert (
        result["status"] == "committed"
        and result["assertion_id"] == case.edge.assertion_id
    )
    assert "graph" not in result and "created_node_id" not in result
    assert case.resolve(True) == result
    case.visible = False
    hidden = case.resolve()
    assert hidden["status"] == "committed" and case.edge.assertion_id not in str(hidden)
    assert case.seen.count("commit") == 1


def test_internal_link_conflict_is_distinct_from_loss_of_access(
    reviewed_link, monkeypatch
):
    from worldkeeper.integrations.dungeonmind.record_commit import RecordLinkRefused

    case = reviewed_link

    def deny(*args):
        raise PermissionError

    monkeypatch.setattr(case.authority, "commit_and_verify", deny)
    with pytest.raises(graph.NativeGraphOutcomeUnverified):
        case.resolve(True)
    assert case.saved()["status"] == "unknown"

    def refuse(*args):
        raise RecordLinkRefused

    monkeypatch.setattr(case.authority, "commit_and_verify", refuse)
    assert case.resolve(True)["code"] == "connection_changed"
    assert case.saved()["status"] == "rejected"


@pytest.mark.parametrize(
    "field", ["assertion_id", "subject_entity_id", "predicate", "target"]
)
def test_internal_link_requires_the_original_directed_assertion(reviewed_link, field):
    case = reviewed_link
    if field == "target":
        case.claim.value.entity_id = "other"
    else:
        setattr(case.claim, field, "other")
    with pytest.raises(graph.NativeGraphOutcomeUnverified):
        case.resolve(True)
    assert case.saved()["status"] == "committed"


@pytest.fixture
def linked_canvas(reviewed_link, monkeypatch):
    case = reviewed_link
    case.canvas_revision = "later"
    case.hide = None

    def canvas(bound, principal, *, revision_id=None):
        assert case.saved()["status"] == "committed"
        assert principal == case.principal and bound == case.current
        at_child = revision_id is not None
        if at_child:
            assert revision_id == case.published.child_revision_id
        edge = case.edge
        visible = case.hide != ("child" if at_child else "current")
        return {
            "graph": {
                "revision_id": revision_id or "later",
                "nodes": [
                    {"id": edge.source_id, "name": "Ada" if at_child else "Ada Now"},
                    {"id": edge.target_id, "name": "Bay"},
                ],
                "edges": [
                    {
                        "id": edge.assertion_id,
                        "source_id": edge.source_id,
                        "target_id": edge.target_id,
                        "predicate": "visited",
                    }
                ]
                if visible
                else [],
            }
        }

    monkeypatch.setattr(graph, "_graph_envelope", canvas)
    return case


def test_managed_link_recovery_uses_child_labels_and_current_canvas(linked_canvas):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from apps.live_control_server.routes import native_graph_explorer as routes
    from apps.live_control_server.services import conversation_graph_write as chat

    case = linked_canvas
    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[routes.native_graph_explorer_dependency] = lambda: (
        case.principal
    )
    prefix = "/api/live/native-graph-explorer/"
    key = case.identity.model_dump()
    with TestClient(app) as client:
        confirmed = client.post(prefix + "confirm", json=key)
        assert confirmed.status_code == 200
        result = confirmed.json()
        assert result["status"] == "committed"
        assert result["assertion_id"] == case.edge.assertion_id
        assert result["connection_at_commit"] == ["Ada", "visited", "Bay"]
        assert result["graph"]["graph"]["nodes"][0]["name"] == "Ada Now"
        assert client.post(prefix + "operations/read", json=key).json() == result
        assert (
            client.post(prefix + "prepare", json=case.request.model_dump()).json()
            == result
        )
    recovered = graph.operation(case.identity, case.principal, receipt_only=True)
    assert "graph" not in recovered
    reply = chat.committed_reply(recovered, chat.pi_graph_connect.CONNECT.key)
    assert reply.receipt.assertion_id == case.edge.assertion_id
    assert reply.receipt.node_id == case.edge.source_id
    assert "Ada → visited → Bay" in reply.text
    assert case.seen.count("commit") == 1


@pytest.mark.parametrize("missing", ["child", "current", "admission"])
def test_link_labels_require_both_canvases_and_scoped_admission(linked_canvas, missing):
    case = linked_canvas
    case.hide = missing
    case.visible = missing != "admission"
    result = graph.confirm(case.identity, case.principal)
    assert result["status"] == "committed" and "graph" in result
    assert "assertion_id" not in result and "connection_at_commit" not in result
    assert case.seen.count("commit") == 1


def test_reopened_link_review_cannot_display_a_hidden_endpoint(reviewed_link):
    case = reviewed_link
    case.endpoints.entity_ids = frozenset({case.edge.source_id})
    result = graph.operation(case.identity, case.principal)
    assert result["status"] == "rejected" and result["code"] == "stale_revision"
    assert "review" not in result and case.edge.target_id not in str(result)
    assert graph.confirm(case.identity, case.principal) == result
    assert "commit" not in case.seen


def test_conversation_link_receipt_never_requests_canvas(reviewed_link, monkeypatch):
    from apps.live_control_server.services import conversation_graph_write as chat

    case = reviewed_link
    monkeypatch.setattr(
        graph, "_graph_envelope", lambda *a, **kw: pytest.fail("canvas")
    )
    action = chat.pi_graph_connect
    ready = graph.prepare(case.request, case.principal, receipt_only=True)
    status, reply = action.finish(
        ready, case.identity, case.principal, lambda: None, None, action.CONNECT.key
    )
    assert status == "committed"
    assert reply.receipt.node_id == case.edge.source_id
    assert reply.receipt.assertion_id == case.edge.assertion_id
    assert reply.receipt.change.after == "Ada → visited → Bay"
    assert action.reconcile(
        case.identity, case.principal, "connect", action.CONNECT.key, lambda: None, None
    ) == (status, reply)
    repeated = graph.prepare(case.request, case.principal, receipt_only=True)
    assert (
        "graph" not in repeated
        and chat.committed_reply(repeated, action.CONNECT.key) == reply
    )
    case.source_names = ()
    case.target_names = ("Bay", "Harbor")
    result = graph.operation(case.identity, case.principal, receipt_only=True)
    assert result["connection"].source_name == graph._display_name(
        case.edge.source_id, set()
    )
    assert result["connection"].target_name == graph._display_name(
        case.edge.target_id, {"Bay", "Harbor"}
    )
    assert "Harbor" not in str(result)
    case.visible = False
    hidden = graph.confirm(case.identity, case.principal, receipt_only=True)
    assert (
        "connection" not in hidden
        and "assertion_id" not in hidden
        and "graph" not in hidden
    )
    assert isinstance(
        chat.committed_reply(hidden, action.CONNECT.key), chat.HiddenCommit
    )
    assert case.seen.count("commit") == 1


def test_conversation_duplicate_uses_admitted_endpoints_without_canvas(
    link, monkeypatch
):
    _public_record_route(link, monkeypatch)
    link.endpoints.links = (link.edge,)
    monkeypatch.setattr(
        graph, "_graph_envelope", lambda *a, **kw: pytest.fail("canvas")
    )
    principal = graph.NativeGraphPrincipal("editor", "gm", "local_operator")
    result = graph.prepare(link.link, principal, dispatch="turn", receipt_only=True)
    assert result["status"] == "already_exists" and "graph" not in result
    assert "select" in link.seen and link.saved() is None
    assert {"turn", "checkpoint", "pin", "publish"}.isdisjoint(link.seen)


@pytest.fixture
def connected(link, monkeypatch):
    link.request = graph.NativeGraphExplorerCreateAndConnectRequest(
        **(link.request.model_dump() | {"kind": "create_and_connect"}),
        existing_id="entity:A",
        predicate=" visited ",
        new_object_end="source",
    )
    link.endpoints.entity_ids = frozenset({"entity:A"})

    def select(db, *, request, entity_ids, authorize, **kwargs):
        assert entity_ids == {"entity:A"} and authorize(None, entity_ids, request)
        assert not authorize(None, entity_ids | {"entity:B"}, request)
        link.seen.append(request.revision_id)
        return link.endpoints

    def review(db, source, pin, payload, *args):
        assert payload["existing_id"] == "entity:A"
        assert payload["predicate"] == "visited"
        link.seen.append("review")
        return {"review": "combined"}, link.receipt

    monkeypatch.setattr(service.admission, "_read_endpoints", select)
    monkeypatch.setattr(service, "_review", review)
    return link


@pytest.mark.parametrize("end", ["source", "target"])
def test_connected_review_reopens_with_one_existing_endpoint(
    connected, monkeypatch, end
):
    connected.request = connected.request.model_copy(update={"new_object_end": end})
    _prepare_worldkeeper(connected, monkeypatch, connected=True)
    assert connected.review.expected_parent_revision_id == connected.child.revision_id
    assert connected.saved()["request"]["new_object_end"] == end
    assert connected.seen.count(connected.child.revision_id) == 1


def test_connected_lost_source_reply_does_not_repeat_write(connected):
    connected.lost = True
    assert connected.run(connected.request)["status"] == "prepared"
    seen = connected.seen
    assert seen.index("rev:1") < seen.index("turn") < seen.index("publish")
    assert seen.index("publish") < seen.index("review") < seen.index("rev:source")
    assert seen.count("publish") == 1
    with pytest.raises(graph.NativeGraphExplorerError) as exc:
        connected.run(connected.request.model_copy(update={"new_object_end": "target"}))
    assert exc.value.code == "operation_id_conflict"


def test_connected_requires_visible_endpoint_before_reservation(connected):
    connected.endpoints.entity_ids = frozenset()
    with pytest.raises(graph.NativeGraphExplorerError) as exc:
        connected.run(connected.request)
    assert exc.value.code == "unknown_endpoint"
    assert connected.saved() is None and "publish" not in connected.seen


def test_connected_rechecks_visibility_at_source_revision(connected, monkeypatch):
    review = service._review

    def withdrawn(*args):
        result = review(*args)
        connected.endpoints.entity_ids = frozenset()
        return result

    monkeypatch.setattr(service, "_review", withdrawn)
    assert connected.run(connected.request)["code"] == "stale_revision"
    assert connected.saved()["prepared"] is None
    assert connected.seen.count("publish") == 1


def test_connected_rejects_unbound_followup_before_reservation(connected):
    chained = graph.ChainedCreation(
        **connected.request.model_dump(),
        next_operation_id=str(uuid4()),
        next_target_id="entity:B",
        next_predicate="knows",
    )
    with pytest.raises(ValueError, match="unexpected dependent Graph operation"):
        connected.run(chained)
    assert connected.saved() is None and "publish" not in connected.seen


def _connected_canvas(case, monkeypatch, end="source"):
    from apps.live_control_server.services import native_graph_record_commit as commit

    case.request = case.request.model_copy(update={"new_object_end": end})
    _reviewed_creation(case, monkeypatch, connected=True)
    source, target = ("ent:1", "entity:A") if end == "source" else ("entity:A", "ent:1")
    case.claim = SimpleNamespace(
        assertion_id="asrt:edge",
        subject_entity_id=source,
        predicate=case.review.prepared_operations[-1].predicate,
        value=SimpleNamespace(entity_id=target),
    )

    def visible(db, *, selection, **kwargs):
        assert selection.relationship_id == "asrt:edge"
        assert (
            selection.intent.predicate == case.review.prepared_operations[-1].predicate
        )
        assert (
            kwargs["source_projection"]
            is service.admission.project_current_document_sources
        )
        creation = case.read_object(db, selection=selection, **kwargs)
        if creation:
            return SimpleNamespace(creation=creation, relationship=case.claim)

    def canvas(revision):
        return {
            "graph": {
                "revision_id": revision,
                "nodes": [{"id": source}, {"id": target}],
                "edges": [
                    dict(
                        id="asrt:edge",
                        source_id=source,
                        target_id=target,
                        predicate="visited",
                    )
                ],
                "completeness": dict(omitted_entities=0, unexamined_entities=0),
            }
        }

    case.canvases = {None: canvas("current"), case.child_id: canvas(case.child_id)}
    monkeypatch.setattr(
        graph,
        "_graph_envelope",
        lambda *args, revision_id=None: case.canvases[revision_id],
    )
    monkeypatch.setattr(commit, "read_admitted_connected_creation", visible)
    return case


@pytest.mark.parametrize("end", ["source", "target"])
def test_connected_commit_recovers_both_ids_after_lost_reply(
    connected, monkeypatch, end
):
    case = _connected_canvas(connected, monkeypatch, end)
    send = case.authority.commit_and_verify

    def lose(writer, prepared):
        send(writer, prepared)
        raise TimeoutError

    monkeypatch.setattr(case.authority, "commit_and_verify", lose)
    with pytest.raises(graph.NativeGraphOutcomeUnverified):
        case.confirm()
    assert case.saved()["status"] == "unknown"
    result = case.lookup()
    assert (
        result["created_node_id"] == "ent:1" and result["assertion_id"] == "asrt:edge"
    )
    assert result == case.prepare() == case.confirm()
    assert case.seen.count("commit") == 1


@pytest.mark.parametrize(
    "missing",
    [
        "current",
        "exact",
        "incomplete",
        "partial",
        "unexamined",
        "admission",
        "direction",
    ],
)
def test_connected_commit_omits_both_ids_together(connected, monkeypatch, missing):
    case = _connected_canvas(connected, monkeypatch)
    if missing == "current":
        case.canvases[None]["graph"]["nodes"].pop()
    elif missing == "exact":
        case.canvases[case.child_id]["graph"]["edges"].clear()
    elif missing == "incomplete":
        case.canvases[case.child_id]["graph"]["completeness"]["omitted_entities"] = 1
    elif missing == "partial":
        case.canvases[case.child_id]["graph"]["completeness"].update(
            reasons=["core_listing_incomplete"], unexamined_assertions=2
        )
    elif missing == "unexamined":
        case.canvases[case.child_id]["graph"]["completeness"][
            "unexamined_assertions"
        ] = 1
    elif missing == "direction":
        case.canvases[None]["graph"]["edges"][0].update(
            source_id="entity:A", target_id="ent:1"
        )
    else:
        case.visible = False
    result = case.confirm()
    assert result["status"] == "committed"
    assert "created_node_id" not in result and "assertion_id" not in result


def test_connected_commit_refuses_different_claim(connected, monkeypatch):
    case = _connected_canvas(connected, monkeypatch)
    case.claim.subject_entity_id = "other"
    with pytest.raises(graph.NativeGraphOutcomeUnverified):
        case.confirm()
    assert case.saved()["status"] == "committed"


def test_connected_writer_refusal_is_terminal(connected, monkeypatch):
    from worldkeeper.integrations.dungeonmind.record_commit import RecordLinkRefused

    case = _connected_canvas(connected, monkeypatch)

    def refuse(*args):
        raise RecordLinkRefused

    monkeypatch.setattr(case.authority, "commit_and_verify", refuse)
    assert case.confirm()["code"] == "connection_changed"
    assert case.saved()["status"] == "rejected"


def test_connected_creation_allows_unrelated_non_graph_omissions(
    connected, monkeypatch
):
    case = _connected_canvas(connected, monkeypatch)
    case.canvases[case.child_id]["graph"]["completeness"].update(
        reasons=["unsupported_predicate"], omitted_assertions=3, unexamined_assertions=0
    )
    result = case.confirm()
    assert (
        result["created_node_id"] == "ent:1" and result["assertion_id"] == "asrt:edge"
    )


@pytest.mark.parametrize("end", ["source", "target"])
def test_connected_conversation_uses_current_strings_without_canvas(
    connected, monkeypatch, end
):
    from apps.live_control_server.services import (
        conversation_graph_write as chat,
        native_graph_record_commit as commit,
        pi_graph_connect as actions,
    )

    case = _connected_canvas(connected, monkeypatch, end)
    case.narrow = True
    verify = commit.read_admitted_connected_creation

    def strings(db, *, predicate, selection, request, authorize, **kwargs):
        assert predicate == "dnd5e:name" and request.revision_id is None
        assert not authorize(None, selection, "other", request)
        result = verify(
            db,
            selection=selection,
            request=request,
            authorize=lambda c, s, p: authorize(c, s, predicate, p),
            **kwargs,
        )
        if result is None:
            return None
        return SimpleNamespace(
            result=result, created_values=("New name",), existing_values=case.names
        )

    monkeypatch.setattr(commit, "read_admitted_connected_strings", strings)
    monkeypatch.setattr(
        graph, "_graph_envelope", lambda *a, **kw: pytest.fail("canvas")
    )
    case.names = ("Current harbor",)
    status, saved = actions.finish(
        {"status": "prepared"},
        case.identity,
        case.principal,
        lambda: None,
        None,
        "graph_create_and_connect",
    )
    assert status == "committed"
    assert (saved.receipt.node_id, saved.receipt.assertion_id) == ("ent:1", "asrt:edge")
    phrase = (
        "New name → visited → Current harbor"
        if end == "source"
        else "Current harbor → visited → New name"
    )
    assert phrase in str(saved)
    case.names = ()
    status, hidden_name = actions.reconcile(
        case.identity,
        case.principal,
        "create_and_connect",
        "graph_create_and_connect",
        lambda: None,
        None,
    )
    assert status == "committed" and "Unnamed object" in str(hidden_name)
    assert "Current harbor" not in str(hidden_name)
    case.visible = False
    raw = graph.operation(case.identity, case.principal, receipt_only=True)
    assert "graph" not in raw and "connected_creation" not in raw
    assert "ent:1" not in str(raw) and "asrt:edge" not in str(raw)
    assert isinstance(
        chat.committed_reply(raw, "graph_create_and_connect"), chat.HiddenCommit
    )
    assert case.seen.count("commit") == 1


@pytest.mark.parametrize("hidden", [True, False])
def test_chained_checks_both_existing_endpoints_before_first_review(
    connected, monkeypatch, hidden
):
    from apps.live_control_server.services.pi_graph_connect import dependent_id

    identity = graph.NativeGraphExplorerOperationRequest(
        managed_world_id=connected.request.managed_world_id,
        operation_id=connected.request.operation_id,
    )
    request = graph.ChainedCreation(
        **connected.request.model_dump(),
        next_operation_id=dependent_id(identity),
        next_target_id="entity:B",
        next_predicate="knows",
    )
    selected = []

    def inspect(db, *, request, entity_ids, authorize, **kwargs):
        assert entity_ids == {"entity:A", "entity:B"}
        assert authorize(None, entity_ids, request)
        selected.append(request.revision_id)
        if not hidden:
            connected.endpoints.entity_ids = entity_ids
        return connected.endpoints

    monkeypatch.setattr(service.admission, "_read_endpoints", inspect)
    if hidden:
        with pytest.raises(graph.NativeGraphExplorerError) as exc:
            connected.run(request)
        assert exc.value.code == "unknown_endpoint"
        assert connected.saved() is None and "publish" not in connected.seen
    else:
        assert connected.run(request)["status"] == "prepared"
        assert selected == ["rev:1", "rev:source"]
        assert connected.saved()["request"]["next_target_id"] == "entity:B"


def test_dependent_request_requires_verified_pair_and_uses_its_exact_child(
    connected, monkeypatch
):
    from apps.live_control_server.services import native_graph_record_commit as commit
    from apps.live_control_server.services.pi_graph_connect import dependent_id

    identity = graph.NativeGraphExplorerOperationRequest(
        managed_world_id=connected.request.managed_world_id,
        operation_id=connected.request.operation_id,
    )
    connected.request = graph.ChainedCreation(
        **connected.request.model_dump(),
        next_operation_id=dependent_id(identity),
        next_target_id="entity:A",
        next_predicate="knows",
    )
    case = _connected_canvas(connected, monkeypatch)
    case.narrow = True
    visible = commit.read_admitted_connected_creation

    def strings(db, *, predicate, authorize, **kwargs):
        result = visible(
            db, authorize=lambda c, s, p: authorize(c, s, predicate, p), **kwargs
        )
        if result is not None:
            return SimpleNamespace(
                result=result, created_values=("Scout",), existing_values=("Harbor",)
            )

    monkeypatch.setattr(commit, "read_admitted_connected_strings", strings)
    monkeypatch.setattr(
        graph, "_graph_envelope", lambda *a, **kw: pytest.fail("canvas")
    )
    saved = graph.confirm(case.identity, case.principal, receipt_only=True)[
        "connected_creation"
    ]

    def follow(created=saved.node_id, assertion=saved.assertion_id):
        return graph.connection_from_receipt(
            case.identity, case.principal, created=created, assertion=assertion
        )

    next_request = follow()
    assert next_request.operation_id == dependent_id(identity)
    assert next_request.expected_revision_id == case.child_id
    assert next_request.source_id == saved.node_id
    assert next_request.target_id == "entity:A" and next_request.predicate == "knows"
    for edits in ({"created": "other"}, {"assertion": "other"}):
        with pytest.raises(graph.NativeGraphExplorerError, match="receipt unavailable"):
            follow(**edits)
    case.visible = False
    with pytest.raises(graph.NativeGraphExplorerError, match="receipt unavailable"):
        follow()
    assert case.seen.count("commit") == 1


@pytest.mark.parametrize("fixture", ["reviewed", "reviewed_link"])
def test_confirmation_retry_matches_saved_draft_and_never_dispatches_on_read(request, fixture):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from apps.live_control_server.routes import native_graph_explorer as routes
    from apps.live_control_server.services.hosted_native_graph_access import _REQUESTS

    case = request.getfixturevalue(fixture)
    case.narrow = True
    key = case.identity.model_dump()
    draft = case.saved()["request"]
    case.store.mark_unknown(key["operation_id"], updated_at=graph._now())
    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[routes.native_graph_explorer_dependency] = lambda: case.principal
    prefix = "/api/live/native-graph-explorer/"
    path = prefix + "operations/read"
    assert _REQUESTS[path].validate_python(draft).operation_id == key["operation_id"]
    with TestClient(app, headers={"X-Buddy-Graph-Response": "change-v1"}) as client:
        plain = client.post(path, json=key).json()
        assert plain["status"] == "unknown" and "recovery_action" not in plain
        changed = {"name": "Other"} if fixture == "reviewed" else {"predicate": "other"}
        for edit in (changed, {"expected_revision_id": "other"}, {"binding_version": 42}):
            conflict = client.post(path, json=draft | edit)
            assert conflict.status_code == 409 and conflict.json()["detail"]["code"] == "operation_id_conflict"
        assert client.post(prefix + "confirm", json=draft).status_code == 422
        result = client.post(path, json=draft).json()
        assert result["status"] == "unknown" and result["recovery_action"] == "retry_confirm"
        assert "commit" not in case.seen
        committed = client.post(prefix + "confirm", json=key).json()
        assert committed["status"] == "committed"
        assert client.post(path, json=draft).json() == committed
        assert case.seen.count("commit") == 1


@pytest.mark.parametrize("fixture", ["reviewed", "reviewed_link"])
def test_managed_change_response_as_of_verification(request, fixture, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from apps.live_control_server.routes import native_graph_explorer as routes

    case = request.getfixturevalue(fixture)
    case.narrow = True
    monkeypatch.setattr(
        graph, "_graph_envelope", lambda *a, **kw: pytest.fail("canvas")
    )
    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[routes.native_graph_explorer_dependency] = lambda: (
        case.principal
    )
    prefix = "/api/live/native-graph-explorer/"
    body = case.identity.model_dump()
    with TestClient(app, headers={"X-Buddy-Graph-Response": "change-v1"}) as client:
        ready = client.post(prefix + "operations/read", json=body)
        assert ready.json()["status"] == "prepared" and "change" not in ready.json()
        saved = client.post(prefix + "confirm", json=body)
        assert saved.status_code == 200, saved.text
        result = saved.json()
        assert set(result) == {
            "operation_id",
            "managed_world_id",
            "native_world_id",
            "binding_version",
            "schema",
            "status",
            "change",
        }
        assert result["schema"] == "dmb_native_graph_change_v1"
        assert result["status"] == "committed"
        assert result["operation_id"] == case.identity.operation_id
        ids = (
            {"created_node_id": "ent:1"}
            if fixture == "reviewed"
            else {"assertion_id": case.edge.assertion_id}
        )
        assert result["change"] == {
            **ids,
            "kind": case.request.kind,
            "expected_revision_id": case.request.expected_revision_id,
            "committed_revision_id": case.published.child_revision_id,
            "verified_revision_id": "current" if fixture == "reviewed" else "later",
        }
        for path in ("operations/read", "confirm"):
            assert client.post(prefix + path, json=body).json() == result
        from apps.live_control_server.services import native_graph_record_commit as commit

        read = commit._visible

        def deny(*args):
            raise graph.NativeGraphExplorerError("access_denied", "Denied", 403)

        with monkeypatch.context() as guard:
            def revoke_after_read(*args, **kwargs):
                visible = read(*args, **kwargs)
                guard.setattr(graph, "_require_access", deny)
                return visible

            guard.setattr(commit, "_visible", revoke_after_read)
            denied = client.post(prefix + "operations/read", json=body)
            assert denied.status_code == 403 and "change" not in denied.json()
        case.visible = False
        assert client.post(prefix + "operations/read", json=body).json() == dict(
            result, change=None
        )
        assert case.seen.count("commit") == 1
        case.current["binding_version"] += 1
        conflict = client.post(prefix + "operations/read", json=body).json()
        assert conflict["status"] == "unknown" and "change" not in conflict


def test_display_survives_worker_restart_and_falls_back_on_replay(reviewed, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from application_state.graph_support import GraphSupportGeneration

    from apps.live_control_server.routes import native_graph_explorer as routes
    from apps.live_control_server.services import native_graph_display as display
    from apps.live_control_server.services import native_graph_record_commit as commit

    case = reviewed
    case.narrow = True
    epoch = case.receipt.source_authority_epoch
    head = case.head
    original_support = GraphSupportGeneration(
        case.request.managed_world_id, head.space_id, case.request.binding_version, uuid4(), uuid4()
    )
    support = original_support
    reads = []

    def current_support(*binding):
        reads.append(binding)
        return support

    def admitted(*args, **kwargs):
        visible = case.read_object(*args, **kwargs)
        if visible is not None:
            visible.current_revision_id = visible.child_revision_id
            visible.source_epoch = epoch
            classification = visible.assertions[1]
            classification.subject_entity_id = visible.entity_id
            classification.predicate = "dnd5e:classification"
            classification.value = SimpleNamespace(kind="term_ref", term="dnd5e:npc")
        return visible

    monkeypatch.setattr(commit, "read_admitted_record_object", admitted)
    monkeypatch.setattr(graph, "_graph_envelope", lambda *a, **kw: pytest.fail("canvas"))
    monkeypatch.setattr(display, "_support", current_support)
    base = display.DisplayBase(
        case.principal, case.request.managed_world_id, head.space_id,
        case.request.binding_version, head.revision_id, epoch - 1,
        head.domain_contract_ref, head.semantic_profile_ref, support,
    )
    app = FastAPI()
    app.include_router(routes.router)
    app.dependency_overrides[routes.native_graph_explorer_dependency] = lambda: case.principal
    token = display.finish(base, support)
    reload(display)
    monkeypatch.setattr(display, "_support", current_support)
    with TestClient(app, headers={"X-Buddy-Graph-Response": "change-v1"}) as client:
        def call(key, path="operations/read"):
            response = client.post(
                "/api/live/native-graph-explorer/" + path, json=case.identity.model_dump(),
                headers={"X-Buddy-Graph-Display": key},
            )
            assert response.status_code == 200, response.text
            return response.json()

        reads.clear()
        saved = call(token, "confirm")
        assert reads == [(base.world, base.native, base.version)]
        update = saved.pop("display")
        assert set(update) == {"node", "edge", "token"} and update["edge"] is None
        assert update["node"] == {
            "id": "ent:1", "name": "Écho", "kind": "person",
            "presentation": {"recorded_names": ["Écho"], "classification_terms": ["dnd5e:npc"]},
        }
        assert call(token)["display"]["node"] == update["node"]
        assert call(update["token"]) == call("0" * 64) == saved
        for changes in (
            {"principal": replace(case.principal, subject="other")},
            {"principal": replace(case.principal, auth_method="local_session")},
            {"world": "other"}, {"native": "other"}, {"version": 8},
            {"revision": "different"}, {"domain": None}, {"profile": None},
        ):
            assert call(display.finish(replace(base, **changes), support)) == saved
        # The source can commit between opening the graph head and its
        # source view. A subsequent withdrawal then also looks like +1.
        overlap = display.finish(replace(base, epoch=epoch), support)
        epoch += 1
        assert call(token) == saved
        assert call(overlap) == saved
        epoch -= 1
        for change in ({"local": uuid4()}, {"shared": uuid4()}):
            support = replace(original_support, **change)
            assert call(token) == saved
        support = None
        assert call(token) == saved
        case.visible = False
        assert call(token) == {**saved, "change": None}
        assert case.seen.count("commit") == 1


@pytest.mark.parametrize("kind", ["connect", "create_and_connect"])
def test_display_keeps_admitted_edge_direction_and_requires_exact_child(kind):
    from apps.live_control_server.services import native_graph_record_commit as commit

    head = SimpleNamespace(domain_contract_ref="domain", semantic_profile_ref="profile")
    context = SimpleNamespace(head=head)
    source = SimpleNamespace(request=SimpleNamespace(expected_parent_revision_id="before"))
    payload = dict(kind=kind, expected_revision_id="before", name="Lantern Inn")
    edge = SimpleNamespace(
        assertion_id="asrt:edge", subject_entity_id="ent:visitor",
        predicate="dungeonbuddy.custom:visited",
        value=SimpleNamespace(kind="entity_ref", entity_id="ent:inn"),
    )
    facts = (
        SimpleNamespace(subject_entity_id="ent:inn", predicate="dnd5e:name",
                        value=SimpleNamespace(kind="literal", value="Lantern Inn")),
        SimpleNamespace(subject_entity_id="ent:inn", predicate="dnd5e:classification",
                        value=SimpleNamespace(kind="term_ref", term="dnd5e:location")),
    )
    visible = SimpleNamespace(
        current_revision_id="child", child_revision_id="child", source_epoch=2,
        assertion=edge, assertions=facts, entity_id="ent:inn",
    )

    def edit():
        return commit._display_edit(
            context, source, payload, visible, edge if kind == "create_and_connect" else None,
            admission_epoch=2,
        )

    assert edit().edge == dict(
        id="asrt:edge", source_id="ent:visitor", target_id="ent:inn", predicate="visited"
    )
    if kind == "connect":
        assert edit().node is None
    else:
        assert edit().node["id"] == "ent:inn" and edit().node["kind"] == "location"
        visible.assertions = facts[:1]
        assert edit() is None
        visible.assertions = facts
    visible.current_revision_id = "later"
    assert edit() is None
    visible.current_revision_id = "child"
    source.request.expected_parent_revision_id = "other"
    assert edit() is None
