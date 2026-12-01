"""Real APP/host/SDK retry admission with disposable state and synthetic transports."""

from dataclasses import replace
from uuid import uuid4
import pytest
from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation import retry
from application_state.agent_conversation.build_draft_context import (
    BuildDraftSnapshotV1,
    BuildDraftContextRequestV1,
)
from apps.live_control_server.models.agent_turn import AgentTurnRequest
from apps.live_control_server.services import build_document_proposal as proposals
from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError
from apps.live_control_server.services.build_jev_harness import BuildJevHarness
from tests.test_agent_build_jev_ordinary_harness import (
    build_case as _build_case,
    ordinary_case,
    DecisionWire,
    WriterWire,
)
from tests.test_agent_build_governed_graph import execute
from tests.test_build_jev_estimated_continuations import counter


@pytest.fixture
def failed_case(tmp_path, monkeypatch, application_state_dsn):
    case = _build_case.__wrapped__(tmp_path, monkeypatch, application_state_dsn)
    (source, request, bootstrap), _ = ordinary_case(case, monkeypatch, authoring=True)
    cap = request.build_write_capability
    cap = cap.model_copy(
        update={"basis": cap.basis.model_copy(update={"editor_sha256": "b" * 64})}
    )
    snap = BuildDraftSnapshotV1(
        **{
            k: getattr(cap.basis, k)
            for k in (
                "world_id",
                "document_id",
                "registry_revision",
                "content_sha256",
                "visibility",
                "draft_sha256",
                "editor_sha256",
                "draft_generation",
            )
        },
        draft_markdown=cap.draft_markdown,
    )
    draft = BuildDraftContextRequestV1(
        snapshot=snap,
        conversation_id=cap.conversation_id,
        expected_pointer_revision=cap.expected_pointer_revision,
    )
    request = AgentTurnRequest.model_validate(
        {
            **request.model_dump(mode="json", by_alias=True),
            "build_write_capability": cap.model_dump(mode="json"),
            "build_draft_context": draft.model_dump(mode="json", by_alias=True),
        }
    )
    bootstrap = replace(bootstrap, completed_discovery_query=request.message)
    submissions = []
    accept = AgentConversationService.accept_turn

    def retain(self, submission):
        submissions.append(submission)
        return accept(self, submission)

    monkeypatch.setattr(AgentConversationService, "accept_turn", retain)
    original = proposals._result

    def fail(raw):
        original(raw)
        raise proposals.BuildComposeError("controlled_retry_test")

    monkeypatch.setattr(proposals, "_result", fail)
    decisions, writer = DecisionWire(operation="propose_build_insertion"), WriterWire()

    def harness():
        return BuildJevHarness(
            world_context=True,
            named_citations=True,
            decision_transport=decisions,
            writer_transport=writer,
            accounting=counter(),
        )

    with pytest.raises(AgentTurnServiceError) as caught:
        execute((source, request, bootstrap), tmp_path, harness())
    service = AgentConversationService()
    parent = service.list_turns("elderwyld", cap.conversation_id)[0]
    assert parent.status == "interrupted" and len(writer.calls) == 1, repr(
        caught.value.__cause__
    )
    assert retry.read_context(
        parent.world_id, parent.conversation_id, [parent.turn_id]
    )["turns"][0]["context"]["eligible"]
    monkeypatch.setattr(proposals, "_result", original)
    return source, request, bootstrap, parent, submissions[0], harness, writer


def test_real_host_retry_has_one_edge_and_exact_delivery_replay(failed_case, tmp_path):
    source, request, bootstrap, parent, _, harness, writer = failed_case
    request = AgentTurnRequest.model_validate(
        {
            **request.model_dump(mode="json", by_alias=True),
            "turn_id": str(uuid4()),
            "build_write_capability": {
                **request.build_write_capability.model_dump(mode="json"),
                "idempotency_key": str(uuid4()),
            },
            "retry_of": {"turn_id": str(parent.turn_id), "revision": parent.revision},
        }
    )
    response = execute((source, request, bootstrap), tmp_path, harness())
    service = AgentConversationService()
    turns = service.list_turns(parent.world_id, parent.conversation_id)
    assert [t.status for t in turns] == ["interrupted", "completed"]
    contexts = retry.read_context(
        parent.world_id, parent.conversation_id, [t.turn_id for t in turns]
    )["turns"]
    assert contexts[0]["context"]["successor_id"] == str(turns[1].turn_id)
    assert (
        contexts[1]["context"]["root_id"] == str(parent.turn_id)
        and contexts[1]["context"]["ordinal"] == 1
    )
    assert not any(x["context"]["eligible"] for x in contexts)
    replay = execute((source, request, bootstrap), tmp_path, harness())
    assert (
        replay.knowledge_context.completion == response.knowledge_context.completion
        and len(writer.calls) == 2
    )
    assert len(service.list_turns(parent.world_id, parent.conversation_id)) == 2


def test_ineligible_predecessor_reaches_no_provider(failed_case, tmp_path):
    source, request, bootstrap, parent, _, harness, writer = failed_case
    request = AgentTurnRequest.model_validate(
        {
            **request.model_dump(mode="json", by_alias=True),
            "turn_id": str(uuid4()),
            "build_write_capability": {
                **request.build_write_capability.model_dump(mode="json"),
                "idempotency_key": str(uuid4()),
            },
            "retry_of": {
                "turn_id": str(parent.turn_id),
                "revision": parent.revision + 1,
            },
        }
    )
    controller_calls = len(harness().decision_transport.calls)
    with pytest.raises(AgentTurnServiceError) as failure:
        execute((source, request, bootstrap), tmp_path, harness())
    assert failure.value.code == "build_retry_unavailable"
    assert failure.value.provider_dispatched is False
    assert len(harness().decision_transport.calls) == controller_calls
    assert len(writer.calls) == 1


def test_writing_failure_cannot_be_downgraded_to_retained_discussion(failed_case):
    _, _, _, parent, _, _, _ = failed_case
    with pytest.raises(retry.RetryUnavailableError, match="authoring target"):
        retry.read_discussion_retry_input(parent.world_id, parent.conversation_id, parent.turn_id, parent.revision)


def test_unresolved_selection_requires_fresh_authoring_not_inferred_discussion():
    from types import SimpleNamespace
    unresolved=SimpleNamespace(graph_context_execution=SimpleNamespace(events=[]))
    with pytest.raises(retry.AuthoringRetryRequiredError,match='authoring target'):
        retry.retained_discussion_capture(unresolved)


@pytest.mark.parametrize("disposition,outgoing,accepted", [
    ("ready", None, True),
    ("send_again", None, True),
    ("unknown_outcome", None, False),
    ("ready", ("successor",), False),
])
def test_question_retry_admits_only_a_settled_leaf(monkeypatch, disposition, outgoing, accepted):
    from types import SimpleNamespace

    from application_state.agent_conversation.types import BuildGraphIntentV1, RetryTurnReference

    world, conversation_id, turn_id = "test-world", uuid4(), uuid4()
    old_provenance = SimpleNamespace(
        surface_id="build", primary_work=SimpleNamespace(kind="build", object_id="old-page")
    )
    new_provenance = SimpleNamespace(
        surface_id="build", primary_work=SimpleNamespace(kind="build", object_id="current-page")
    )
    message = "What did we discuss?"
    parent = retry.Turn.model_construct(
        turn_id=turn_id, world_id=world, conversation_id=conversation_id,
        revision=2, provenance=old_provenance, user_text=message,
    )
    intent = BuildGraphIntentV1.model_construct(
        retry_of=RetryTurnReference(turn_id=turn_id, revision=2, question_only=True),
    )
    submission = SimpleNamespace(
        world_id=world, conversation_id=conversation_id, user_text=message,
        provenance=new_provenance, submitted_intent_v2=intent, idempotency_key=uuid4(),
    )
    conn = SimpleNamespace(execute=lambda *_args: SimpleNamespace(fetchone=lambda: None))

    monkeypatch.setattr(retry.repo, "lock_turn", lambda conn, world_id, turn_id: parent)
    monkeypatch.setattr(retry, "_edges", lambda conn, parent: (None, outgoing))
    monkeypatch.setattr(retry, "_settled", lambda conn, parent, lock: disposition)

    if accepted:
        assert retry.validate_predecessor(conn, submission) == (parent, None)
        with pytest.raises(retry.RetryUnavailableError, match="authoring authority"):
            retry.validate_predecessor(conn, submission, capability=object())
    else:
        with pytest.raises(retry.RetryUnavailableError, match=disposition if not outgoing else "retried"):
            retry.validate_predecessor(conn, submission)


@pytest.mark.parametrize("shared", [False, True])
@pytest.mark.parametrize("outcome,expected", [
    ("response_received", "send_again"),
    ("outcome_unknown", "unknown_outcome"),
    (None, "unverified"),
])
def test_question_retry_classifies_pending_placement_refusal(monkeypatch, outcome, expected, shared):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from application_state.agent_conversation import build_draft_context, types
    from application_state.agent_conversation.native_context import BuildPendingContextReceiptV1, SurfaceNativeContextReceiptV1
    from application_state.agent_conversation.native_execution import (
        BuildPendingExecutionPolicyV1, BuildPendingExecutionV1, NativeBuildActionV1,
        SurfaceNativeExecutionPolicyV1, SurfaceNativeExecutionV1,
    )

    provider_id = uuid4()
    controller = types.ProviderAttemptAuthorizedEventV5.model_construct(
        kind="provider_attempt_authorized_v5", provider_attempt_id=provider_id, context_phase="select",
        provider="provider", model="controller", api_mode="responses",
    )
    capture = types.BuildDraftContextCapturedV1.model_construct(kind="build_draft_context_captured_v1", record=object())
    provider_outcome = types.ProviderOutcomeEventV1.model_construct(
        kind="provider_outcome", provider_attempt_id=provider_id, outcome=outcome,
    )
    refusal = types.BuildRequestedWorkResolutionV1.model_construct(
        kind="build_requested_work_resolved_v1", controller_attempt_id=provider_id, requested_work="write_current_page",
        operation="answer_from_sources", resolution={"barrier": "current_page_target_absent"},
    )
    native = NativeBuildActionV1.model_construct(
        write_capability=None, intent=SimpleNamespace(build_reference_image_id=None),
    )
    policy_type = SurfaceNativeExecutionPolicyV1 if shared else BuildPendingExecutionPolicyV1
    policy = policy_type.model_construct(
        **({"build_request_opening": True} if shared else {}),
        action=native,
        provider_roles=SimpleNamespace(controller=SimpleNamespace(
            identity=lambda: ("provider", "controller", "responses"),
        )),
    )
    digest = "a" * 64
    execution_type = SurfaceNativeExecutionV1 if shared else BuildPendingExecutionV1
    execution = execution_type.model_construct(
        context_receipt_sha256=digest, policy=policy,
        events=[] if outcome is None else [capture, controller, provider_outcome, refusal],
    )
    receipt_type = SurfaceNativeContextReceiptV1 if shared else BuildPendingContextReceiptV1
    parent = retry.Turn.model_construct(
        status="interrupted", completion=None, world_id="test-world",
        conversation_id=uuid4(), turn_id=uuid4(),
        graph_context_receipt=receipt_type.model_construct(context_receipt_sha256=digest),
        graph_context_execution=execution,
    )
    validate = Mock()
    monkeypatch.setattr(build_draft_context, "validate_record", validate)
    monkeypatch.setattr(retry, "_references", lambda execution: None)
    conn = Mock()
    conn.execute.return_value.fetchone.return_value = None
    conn.execute.return_value.fetchall.return_value = []

    assert retry._settled(conn, parent, lock=True) == expected
    if outcome is None:
        validate.assert_not_called()
    else:
        validate.assert_called_once_with(capture.record, parent)
