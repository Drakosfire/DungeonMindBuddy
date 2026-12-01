"""Retry ownership, atomic acceptance and immutable lineage at real PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import psycopg
import pytest
from application_state.agent_conversation import (
    AgentConversationService,
    retry,
    library,
)
from application_state.agent_conversation.types import (
    RetryTurnReference,
    submitted_turn_intent_fingerprint_v2,
)
from application_state.errors import (
    ApplicationStateConflictError,
    ApplicationStateNotFoundError,
)
from tests.test_build_turn_retry import failed_case as _failed_case


@pytest.fixture
def failed_case(tmp_path, monkeypatch, application_state_dsn):
    return _failed_case.__wrapped__(tmp_path, monkeypatch, application_state_dsn)


def successor(parent, submission):
    service = AgentConversationService()
    intent = submission.submitted_intent_v2.model_copy(
        update={
            "retry_of": RetryTurnReference(
                turn_id=parent.turn_id, revision=parent.revision
            ),
            "build_write_capability_sha256": "c" * 64,
        }
    )
    return submission.model_copy(
        update={
            "idempotency_key": uuid4(),
            "expected_conversation_revision": service.get_conversation(
                parent.world_id, parent.conversation_id
            ).revision,
            "submitted_intent_v2": intent,
        }
    )


def test_concurrent_successors_have_one_winner_and_edge_is_immutable(
    failed_case, application_state_dsn
):
    *_, parent, submission, _harness, _writer = failed_case
    one = successor(parent, submission)
    two = one.model_copy(update={"idempotency_key": uuid4()})

    def accept(value):
        try:
            return AgentConversationService().accept_turn(value)
        except ApplicationStateConflictError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(accept, [one, two]))
    winners = [r for r in results if r]
    assert len(winners) == 1
    winner = winners[0]
    receipt = one if results[0] else two
    assert AgentConversationService().accept_turn(receipt) == winner
    changed = receipt.model_copy(
        update={
            "submitted_intent_v2": receipt.submitted_intent_v2.model_copy(
                update={
                    "retry_of": RetryTurnReference(
                        turn_id=uuid4(), revision=parent.revision
                    )
                }
            )
        }
    )
    with pytest.raises(ApplicationStateConflictError):
        AgentConversationService().accept_turn(changed)
    with psycopg.connect(application_state_dsn) as conn:
        edge = conn.execute("SELECT root_id,ordinal FROM agent.turn_retry").fetchall()
        assert edge == [(parent.turn_id, 1)]
        for sql in (
            "UPDATE agent.turn_retry SET ordinal=2",
            "DELETE FROM agent.turn_retry",
        ):
            with pytest.raises(psycopg.errors.RaiseException):
                with conn.transaction():
                    conn.execute(sql)


def test_chain_root_pagination_and_read_only_history(
    failed_case, application_state_dsn
):
    *_, parent, submission, _harness, _writer = failed_case
    service = AgentConversationService()
    child = service.accept_turn(successor(parent, submission))
    # This physical successor has not authorized a provider; a known terminal failure is safe.
    from application_state.agent_conversation.types import TurnFailure

    running = service.begin_turn(
        parent.world_id,
        parent.conversation_id,
        child.turn_id,
        expected_revision=child.revision,
    )
    child = service.fail_turn(
        TurnFailure(
            world_id=parent.world_id,
            conversation_id=parent.conversation_id,
            turn_id=child.turn_id,
            expected_revision=running.revision,
            failure_code="synthetic_before_dispatch",
        ),
        interrupted=True,
    )
    grand = service.accept_turn(successor(child, submission))
    with pytest.raises(ApplicationStateConflictError, match="successor"):
        service.claim_turn(
            parent.world_id,
            parent.conversation_id,
            child.turn_id,
            expected_revision=child.revision,
        )
    context = retry.read_context(
        parent.world_id, parent.conversation_id, [grand.turn_id]
    )["turns"][0]["context"]
    assert context["root_id"] == str(parent.turn_id) and context["ordinal"] == 2
    page = library.read_retry_attempts(
        parent.world_id, parent.conversation_id, grand.turn_id, limit=1
    )
    assert (
        len(page["turns"]) == 1
        and page["turns"][0]["turn_id"] == str(child.turn_id)
        and page["next_before_sequence"] == child.sequence
    )
    older = library.read_retry_attempts(
        parent.world_id,
        parent.conversation_id,
        grand.turn_id,
        limit=1,
        before_sequence=page["next_before_sequence"],
    )
    assert (
        older["turns"][0]["turn_id"] == str(parent.turn_id)
        and older["next_before_sequence"] is None
    )
    snapshot = service.list_turns(parent.world_id, parent.conversation_id)
    assert not library.read_turns(parent.world_id, parent.conversation_id)["turns"][0][
        "retry_context"
    ]["eligible"]
    assert service.list_turns(parent.world_id, parent.conversation_id) == snapshot


@pytest.mark.parametrize(
    "change", ["revision", "message", "page", "foreign", "unknown"]
)
def test_bad_parent_is_rejected_before_acceptance(
    failed_case, application_state_dsn, change
):
    *_, parent, submission, _harness, _writer = failed_case
    value = successor(parent, submission)
    if change == "revision":
        value = value.model_copy(
            update={
                "submitted_intent_v2": value.submitted_intent_v2.model_copy(
                    update={
                        "retry_of": RetryTurnReference(
                            turn_id=parent.turn_id, revision=parent.revision + 1
                        )
                    }
                )
            }
        )
    elif change == "foreign":
        value = value.model_copy(
            update={
                "submitted_intent_v2": value.submitted_intent_v2.model_copy(
                    update={
                        "retry_of": RetryTurnReference(
                            turn_id=uuid4(), revision=parent.revision
                        )
                    }
                )
            }
        )
    elif change == "message":
        value = value.model_copy(
            update={
                "user_text": "Different question",
                "submitted_intent_v2": value.submitted_intent_v2.model_copy(
                    update={"message": "Different question"}
                ),
            }
        )
    elif change == "page":
        value = value.model_copy(
            update={
                "provenance": value.provenance.model_copy(
                    update={
                        "primary_work": value.provenance.primary_work.model_copy(
                            update={"object_id": "foreign-page"}
                        )
                    }
                )
            }
        )
    else:
        # Preserve a valid immutable event sequence except the final known outcome.
        from psycopg.types.json import Jsonb

        with psycopg.connect(application_state_dsn) as conn:
            data = conn.execute(
                "SELECT graph_context_execution FROM agent.turn WHERE turn_id=%s",
                (parent.turn_id,),
            ).fetchone()[0]
            data["events"][-1]["outcome"] = "outcome_unknown"
            conn.execute(
                "UPDATE agent.turn SET graph_context_execution=%s WHERE turn_id=%s",
                (Jsonb(data), parent.turn_id),
            )
    with pytest.raises(
        (ApplicationStateConflictError, ApplicationStateNotFoundError, ValueError)
    ):
        AgentConversationService().accept_turn(value)
    assert (
        len(
            AgentConversationService().list_turns(
                parent.world_id, parent.conversation_id
            )
        )
        == 1
    )


def test_no_retry_fingerprint_unchanged_and_retry_identity_is_bound(failed_case):
    *_, parent, submission, _harness, _writer = failed_case
    intent = submission.submitted_intent_v2
    assert "retry_of" not in intent.model_dump(mode="json")
    first = successor(parent, submission).submitted_intent_v2
    assert submitted_turn_intent_fingerprint_v2(
        first
    ) != submitted_turn_intent_fingerprint_v2(intent)


@pytest.mark.parametrize("state", ["unknown", "proposed", "image_variant"])
def test_existing_or_unresolved_object_blocks_retry(
    failed_case, application_state_dsn, state
):
    *_, parent, submission, _harness, _writer = failed_case
    from psycopg.types.json import Jsonb
    from apps.live_control_server.services.build_document_proposal import _result

    with psycopg.connect(application_state_dsn) as conn:
        action, payload = conn.execute(
            "SELECT action_id,payload FROM agent.build_proposal WHERE world_id=%s",
            (parent.world_id,),
        ).fetchone()
        if state == "image_variant":
            payload["schema_version"] = "dmb_build_image_preparation_v2"
        else:
            payload["state"] = state
            if state == "proposed":
                payload["proposal"] = _result(payload["raw_response"]).model_dump(
                    mode="json"
                )
                payload["failure_code"] = None
        conn.execute(
            "UPDATE agent.build_proposal SET payload=%s WHERE action_id=%s",
            (Jsonb(payload), action),
        )
    assert not retry.read_context(
        parent.world_id, parent.conversation_id, [parent.turn_id]
    )["turns"][0]["context"]["eligible"]
    with pytest.raises(ApplicationStateConflictError, match="existing_result"):
        AgentConversationService().accept_turn(successor(parent, submission))


def test_accepted_retry_receipt_survives_archive_but_new_retry_cannot_switch_conversation(
    failed_case,
):
    *_, parent, submission, _harness, _writer = failed_case
    service = AgentConversationService()
    request = successor(parent, submission)
    accepted = service.accept_turn(request)
    from tests.application_state.test_conversation_library import new

    new(service, parent.world_id)
    assert service.accept_turn(request) == accepted
    assert not retry.read_context(
        parent.world_id, parent.conversation_id, [parent.turn_id]
    )["turns"][0]["context"]["eligible"]
    changed = request.model_copy(update={"idempotency_key": uuid4()})
    with pytest.raises(ApplicationStateConflictError):
        service.accept_turn(changed)


@pytest.fixture
def synthetic_observed_proposal(monkeypatch):
    """Synthetic owner inputs; integration admission is exercised separately."""
    import json
    from datetime import datetime, timedelta, timezone
    from hashlib import sha256
    from types import SimpleNamespace as Row
    from uuid import NAMESPACE_URL, uuid5
    from application_state.agent_conversation import build_draft_context, build_intentional_response
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    from application_state.agent_conversation.native_execution import NativeBuildWriterAuthorizedV2
    from application_state.agent_conversation.types import ProviderOutcomeEventV1
    from application_state.build_proposal.types import (
        BuildProposalOrigin, BuildProposalRecord, BuildProposalReservation,
        BuildProviderAuthorization, BuildWriteCapability,
    )

    world, conversation, turn_id, client_id = "world-one", uuid4(), uuid4(), uuid4()
    action_id, provider_id = uuid4(), uuid4()
    raw = '{"replacement_markdown":"Synthetic result"}'
    origin = BuildProposalOrigin(client_turn_id=client_id, durable_turn_id=turn_id,
        turn_attempt=1, broker_operation_id="operation-one", arguments_sha256="a" * 64)
    capability = BuildWriteCapability(idempotency_key=action_id, conversation_id=conversation,
        expected_pointer_revision=1, basis={"world_id": world, "document_id": "page-one",
        "registry_revision": 1, "content_sha256": "b" * 64, "visibility": "internal",
        "draft_sha256": sha256(b"draft").hexdigest(), "editor_sha256": "c" * 64,
        "caret": 0, "draft_generation": 0, "selection_generation": 0}, draft_markdown="draft")
    reservation = BuildProposalReservation.model_validate_json(json.dumps(
        capability.model_dump(mode="json", exclude={"instruction", "origin", "draft_markdown", "boundary_editor_json"})
        | {"instruction": "Write a summary", "origin": origin.model_dump(mode="json")}))
    now = datetime.now(timezone.utc)
    auth = BuildProviderAuthorization(provider_attempt_id=provider_id, model="synthetic-writer",
        payload_sha256="d" * 64, payload_utf8_bytes=42)
    record = BuildProposalRecord(action_id=action_id, reservation=reservation,
        request_fingerprint=reservation.fingerprint, after_turn_sequence=0, revision=1,
        state="failed", created_at=now, updated_at=now, claim_expires_at=now + timedelta(minutes=1),
        authorization=auth, raw_response=raw)
    writer = NativeBuildWriterAuthorizedV2.model_construct(provider_attempt_id=provider_id,
        envelope_sha256="d" * 64, provider="openai", model="synthetic-writer", api_mode="responses")
    outcome = ProviderOutcomeEventV1.model_construct(kind="provider_outcome", provider_attempt_id=provider_id,
        outcome="response_received", response_sha256=sha256(raw.encode()).hexdigest())
    receipt = SurfaceNativeContextReceiptV1.model_construct(context_receipt_sha256="e" * 64)
    execution = Row(context_receipt_sha256="e" * 64, events=[writer, outcome],
        policy=Row(provider_roles=Row(writer=Row(provider="openai", model="synthetic-writer", api_mode="responses"))))
    turn = Row(world_id=world, conversation_id=conversation, turn_id=turn_id, attempt=1,
        idempotency_key=uuid5(NAMESPACE_URL, f"dmb-agent-turn:{world}:{client_id}"),
        user_text="Write a summary", graph_context_execution=execution, graph_context_receipt=receipt)
    native = Row(write_capability=capability, intent=Row(build_reference_image_id=None))
    monkeypatch.setattr(retry, "_native_action", lambda _: native)
    monkeypatch.setattr(build_draft_context, "context_record", lambda _: Row(record=object()))
    monkeypatch.setattr(build_draft_context, "validate_record", lambda *_: None)
    monkeypatch.setattr(build_intentional_response, "selected_action", lambda _: Row(
        operation="propose_build_insertion", broker_operation_id="operation-one", arguments_sha256="a" * 64))

    class Result:
        def __init__(self, rows): self.rows = rows
        def fetchall(self): return self.rows
        def fetchone(self): return self.rows[0] if self.rows else None
    class Connection:
        def __init__(self):
            self.rows = [(action_id, action_id, record.model_dump(mode="json"))]
            self.reviews = []
            self.queries = []
        def execute(self, sql, params):
            self.queries.append((sql, params))
            if "FROM agent.build_proposal_review" in sql: return Result(self.reviews)
            if "FROM agent.build_proposal " in sql: return Result(self.rows)
            raise AssertionError(sql)
    return turn, native, writer, outcome, record, Connection()


def test_observed_proposal_requires_exact_owner_and_response(synthetic_observed_proposal):
    from copy import deepcopy
    turn, native, writer, outcome, record, conn = synthetic_observed_proposal
    assert retry._settled_observed_build_proposal(conn, turn, lock=True)
    assert all("FOR UPDATE" in sql for sql, _ in conn.queries)
    original = deepcopy(conn.rows)
    for mutation in ("missing", "duplicate", "row_action", "row_key", "payload_action",
                     "provider_model", "response_hash", "inserted", "review"):
        conn.rows = deepcopy(original)
        conn.reviews = []
        if mutation == "missing": conn.rows = []
        elif mutation == "duplicate": conn.rows *= 2
        elif mutation == "row_action": conn.rows[0] = (uuid4(), conn.rows[0][1], conn.rows[0][2])
        elif mutation == "row_key": conn.rows[0] = (conn.rows[0][0], uuid4(), conn.rows[0][2])
        elif mutation == "payload_action": conn.rows[0][2]["action_id"] = str(uuid4())
        elif mutation == "provider_model": conn.rows[0][2]["authorization"]["model"] = "different"
        elif mutation == "response_hash": conn.rows[0][2]["raw_response"] = "different"
        elif mutation == "inserted": conn.rows[0][2]["inserted_in_draft"] = True
        elif mutation == "review": conn.reviews = [(1,)]
        assert not retry._settled_observed_build_proposal(conn, turn), mutation


@pytest.mark.parametrize("mutation", ["missing_writer", "duplicate_writer", "missing_response",
    "duplicate_response", "wrong_writer_model", "missing_capability", "reference_image",
    "foreign_conversation", "wrong_attempt", "pending_receipt"])
def test_observed_proposal_rejects_unsupported_or_changed_turn(synthetic_observed_proposal, mutation):
    from application_state.agent_conversation.native_context import BuildPendingContextReceiptV1
    turn, native, writer, outcome, record, conn = synthetic_observed_proposal
    if mutation == "missing_writer": turn.graph_context_execution.events = [outcome]
    elif mutation == "duplicate_writer": turn.graph_context_execution.events.append(writer)
    elif mutation == "missing_response": turn.graph_context_execution.events = [writer]
    elif mutation == "duplicate_response": turn.graph_context_execution.events.append(outcome)
    elif mutation == "wrong_writer_model":
        turn.graph_context_execution.events[0] = writer.model_copy(update={"model": "different"})
    elif mutation == "missing_capability": native.write_capability = None
    elif mutation == "reference_image": native.intent.build_reference_image_id = uuid4()
    elif mutation == "foreign_conversation": turn.conversation_id = uuid4()
    elif mutation == "wrong_attempt": turn.attempt = 2
    elif mutation == "pending_receipt":
        turn.graph_context_receipt = BuildPendingContextReceiptV1.model_construct(context_receipt_sha256="e" * 64)
    assert not retry._settled_observed_build_proposal(conn, turn)


def test_observed_proposal_locks_actual_row_against_concurrent_review(
    synthetic_observed_proposal, application_state_dsn
):
    from psycopg.types.json import Jsonb
    from tests.application_state.test_conversation_library import new

    turn, native, writer, outcome, record, _ = synthetic_observed_proposal
    conversation = new(AgentConversationService())
    turn.conversation_id = conversation
    native.write_capability = native.write_capability.model_copy(update={"conversation_id": conversation})
    reservation = record.reservation.model_copy(update={"conversation_id": conversation})
    record = record.model_copy(update={"reservation": reservation, "request_fingerprint": reservation.fingerprint})
    payload = record.model_dump(mode="json")
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO agent.build_proposal
            (action_id,world_id,conversation_id,idempotency_key,revision,payload)
            VALUES (%s,%s,%s,%s,%s,%s)""", (record.action_id, turn.world_id,
            conversation, record.action_id, record.revision, Jsonb(payload)))
    review = {"schema": "dmb_build_proposal_review_v2", "action_id": str(record.action_id),
        "world_id": turn.world_id, "revision": 1, "state": "draft", "markdown": "",
        "markdown_sha256": "a" * 64, "reservation_sha256": "b" * 64, "placement_caret": 0}
    def try_review():
        try:
            with psycopg.connect(application_state_dsn) as other:
                other.execute("SET LOCAL lock_timeout = '300ms'")
                other.execute("""INSERT INTO agent.build_proposal_review(action_id,world_id,revision,payload)
                    VALUES (%s,%s,1,%s)""", (record.action_id, turn.world_id, Jsonb(review)))
        except psycopg.errors.LockNotAvailable:
            return "blocked"
        return "inserted"
    with psycopg.connect(application_state_dsn) as conn:
        assert retry._settled_observed_build_proposal(conn, turn, lock=True)
        with ThreadPoolExecutor(max_workers=1) as pool:
            assert pool.submit(try_review).result(timeout=5) == "blocked"
    assert try_review() == "inserted"
    with psycopg.connect(application_state_dsn) as conn:
        assert not retry._settled_observed_build_proposal(conn, turn, lock=True)


@pytest.mark.parametrize("question_only", [False, True])
def test_observed_authoring_retry_requires_fresh_page_capability(
    synthetic_observed_proposal, monkeypatch, question_only
):
    from types import SimpleNamespace as Row
    from application_state.agent_conversation import native_execution, repository
    from application_state.agent_conversation.types import BuildGraphIntentV1, Turn

    original, native, _, _, _, conn = synthetic_observed_proposal
    provenance = Row(surface_id="build", primary_work=Row(kind="build", object_id="page-one"))
    parent = Turn.model_construct(world_id=original.world_id, conversation_id=original.conversation_id,
        turn_id=original.turn_id, revision=3, attempt=original.attempt, idempotency_key=original.idempotency_key,
        user_text=original.user_text, provenance=provenance, status="interrupted", completion=None,
        graph_context_execution=original.graph_context_execution, graph_context_receipt=original.graph_context_receipt)
    monkeypatch.setattr(repository, "lock_turn", lambda *_: parent)
    monkeypatch.setattr(native_execution, "uses_build_source_observation", lambda _: True)
    reference = RetryTurnReference(turn_id=parent.turn_id, revision=parent.revision,
        question_only=True if question_only else None)
    intent = BuildGraphIntentV1.model_construct(retry_of=reference, build_write_capability_sha256=None)
    submission = Row(submitted_intent_v2=intent, world_id=parent.world_id,
        conversation_id=parent.conversation_id, provenance=provenance, user_text=parent.user_text)
    with pytest.raises(retry.AuthoringRetryRequiredError, match="current page"):
        retry.validate_predecessor(conn, submission, capability=None)


@pytest.mark.parametrize("concurrent", [False, True])
def test_observed_authoring_retry_service_accepts_once_with_fresh_capability(
    synthetic_observed_proposal, application_state_dsn, monkeypatch, concurrent
):
    """Exercise APP acceptance with synthetic owner evidence; real capture remains separate."""
    from types import SimpleNamespace as Row
    from psycopg.types.json import Jsonb
    from application_state.agent_conversation import native_execution, repository
    from application_state.agent_conversation.build_draft_context import digest
    from application_state.agent_conversation.types import BuildGraphIntentV1, TurnFailure, TurnSubmission
    from tests.application_state.test_agent_conversation_service import _provenance, _ref, _submitted_intent
    from tests.application_state.test_conversation_library import new

    original, native, _, _, record, _ = synthetic_observed_proposal
    service = AgentConversationService()
    conversation = new(service)
    provenance = _provenance().model_copy(update={"surface_id": "build",
        "primary_work": _ref("build", "page-one", "r1")})
    submission = TurnSubmission(world_id=original.world_id, conversation_id=conversation,
        idempotency_key=original.idempotency_key,
        expected_conversation_revision=service.get_conversation(original.world_id, conversation).revision,
        user_text=original.user_text, provenance=provenance,
        submitted_intent_v1=_submitted_intent(original.world_id, original.user_text, surface_id="build"))
    parent = service.accept_turn(submission)
    running = service.begin_turn(original.world_id, conversation, parent.turn_id, expected_revision=parent.revision)
    parent = service.fail_turn(TurnFailure(world_id=original.world_id, conversation_id=conversation,
        turn_id=parent.turn_id, expected_revision=running.revision, failure_code="synthetic_before_dispatch"), interrupted=True)
    original.conversation_id, original.turn_id = conversation, parent.turn_id
    native.write_capability = native.write_capability.model_copy(update={"conversation_id": conversation})
    native.intent.build_write_capability_sha256 = digest(native.write_capability.model_dump(mode="json"))
    origin = record.reservation.origin.model_copy(update={"durable_turn_id": parent.turn_id})
    reservation = record.reservation.model_copy(update={"conversation_id": conversation, "origin": origin})
    record = record.model_copy(update={"reservation": reservation, "request_fingerprint": reservation.fingerprint})
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("""INSERT INTO agent.build_proposal
            (action_id,world_id,conversation_id,idempotency_key,revision,payload)
            VALUES (%s,%s,%s,%s,%s,%s)""", (record.action_id, parent.world_id,
            conversation, record.action_id, record.revision, Jsonb(record.model_dump(mode="json"))))
    real_lock = repository.lock_turn
    def lock_with_synthetic_proof(conn, world, turn_id):
        actual = real_lock(conn, world, turn_id)
        if turn_id == parent.turn_id:
            return actual.model_copy(update={"graph_context_execution": original.graph_context_execution,
                "graph_context_receipt": original.graph_context_receipt})
        return actual
    monkeypatch.setattr(repository, "lock_turn", lock_with_synthetic_proof)
    monkeypatch.setattr(native_execution, "uses_build_source_observation",
        lambda execution: execution is original.graph_context_execution)
    monkeypatch.setattr(retry, "validate_reference_retry", lambda *_: None)
    fresh = native.write_capability.model_copy(update={"idempotency_key": uuid4()})
    intent = BuildGraphIntentV1(world_id=original.world_id, client_thread_id="synthetic-thread",
        message=original.user_text, surface_id="build", surface_instance_id="build-main",
        client_work_state="saved_clean", primary_work={"kind": "build", "object_id": "page-one",
        "expected_revision": 1, "expected_content_sha256": "b" * 64},
        graph_request={"mode": "world", "world_id": original.world_id, "focus": {"kind": "none"}},
        retry_of=RetryTurnReference(turn_id=parent.turn_id, revision=parent.revision),
        build_write_capability_sha256=digest(fresh.model_dump(mode="json")), build_draft_context_sha256="f" * 64)
    # This test isolates the retry transaction; native capture validation is
    # exercised at its owning boundary, not simulated by this synthetic proof.
    from application_state.agent_conversation import types as turn_types
    monkeypatch.setattr(turn_types, "_validate_build_submission", lambda _: None)
    request = TurnSubmission(world_id=original.world_id, conversation_id=conversation, idempotency_key=uuid4(),
        expected_conversation_revision=service.get_conversation(original.world_id, conversation).revision,
        user_text=original.user_text, provenance=provenance, submitted_intent_v2=intent)
    if not concurrent:
        changed_basis = fresh.basis.model_copy(update={"document_id": "different-page"})
        changed_capability = fresh.model_copy(update={"basis": changed_basis})
        with pytest.raises(retry.AuthoringRetryRequiredError):
            service.accept_turn(request, build_retry_capability=changed_capability)
        unknown = original.graph_context_execution.events[-1].model_copy(
            update={"outcome": "outcome_unknown", "response_sha256": None})
        original.graph_context_execution.events.append(unknown)
        with pytest.raises(retry.RetryUnavailableError, match="unknown_outcome"):
            service.accept_turn(request, build_retry_capability=fresh)
        original.graph_context_execution.events.pop()
        assert len(service.list_turns(original.world_id, conversation)) == 1
    if concurrent:
        competing = request.model_copy(update={"idempotency_key": uuid4()})
        def accept(value):
            try:
                return service.accept_turn(value, build_retry_capability=fresh)
            except ApplicationStateConflictError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(accept, (request, competing)))
        assert sum(result is not None for result in results) == 1
        accepted = next(result for result in results if result is not None)
        receipt = request if results[0] is not None else competing
    else:
        receipt = request
        accepted = service.accept_turn(request, build_retry_capability=fresh)
    assert service.accept_turn(receipt, build_retry_capability=fresh) == accepted
    changed_intent = receipt.submitted_intent_v2.model_copy(update={
        "retry_of": RetryTurnReference(turn_id=uuid4(), revision=parent.revision)})
    changed_receipt = receipt.model_copy(update={"submitted_intent_v2": changed_intent})
    with pytest.raises(ApplicationStateConflictError):
        service.accept_turn(changed_receipt, build_retry_capability=fresh)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT predecessor_id,successor_id FROM agent.turn_retry").fetchall() == [(parent.turn_id, accepted.turn_id)]
