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
        policy=Row(provider_roles=Row(writer=Row(provider="openai", model="synthetic-writer", api_mode="responses"),
            controller=Row(identity=lambda: ("synthetic", "controller", "responses")))))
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
            if "FROM agent.automatic_retry_grant" in sql: return Result([])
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
        conversation_id=parent.conversation_id, provenance=provenance, user_text=parent.user_text, idempotency_key=uuid4())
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


@pytest.fixture
def persisted_native_failed_proposal(application_state_dsn, monkeypatch):
    """Synthetic ledger seeded after real App admission and draft capture.

    The complete typed ledger and writer proof are validated before the seed;
    selected controller events are not individually dispatched by App APIs.
    """
    import json
    from hashlib import sha256
    from types import SimpleNamespace
    from psycopg.types.json import Jsonb
    from application_state.agent_conversation import service as service_module, types as t
    from application_state.agent_conversation.build_intentional_response import resolution_for
    from application_state.agent_conversation.build_source_free import pending_source_free_terminal
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1
    from application_state.agent_conversation.native_execution import (
        NativeBuildWriterAuthorizedV2, SurfaceNativeExecutionV1, validate_context_binding,
    )
    from application_state.agent_conversation.native_writer import (
        json_container_count, model_input_frame, model_work_frame, verify_input_records,
    )
    from application_state.agent_conversation.writer_evidence_selection import NATIVE_POLICY, close_selection, digest
    from application_state.build_proposal.service import BuildProposalService
    from application_state.build_proposal.types import BuildProviderAuthorization
    from apps.live_control_server.models.build_document_proposal import BuildDocumentProposalRequest
    from apps.live_control_server.services.build_document_proposal import _writer_request
    from tests.application_state.test_conversation_library import new
    from tests.test_build_source_free_protocol import shared_build_wire, split_legacy_opening_fixture
    from tests.test_build_source_free_routing import pending_execution, pending_execution_pair, seal_pending_receipt
    from tests.test_surface_native_authoring import native_case
    from tests.test_surface_native_execution import execution as make_execution, native_writer

    service = AgentConversationService()
    conversation = new(service)
    pointer = service.get_world_pointer("world-one")
    draft = "Synthetic draft."
    proposal_request = BuildDocumentProposalRequest(idempotency_key=uuid4(), conversation_id=conversation,
        expected_pointer_revision=pointer.revision, instruction="Summarize the synthetic source.", draft_markdown=draft,
        basis=dict(world_id="world-one", document_id="page-one", registry_revision=1,
            content_sha256="a" * 64, visibility="internal", draft_sha256=sha256(draft.encode()).hexdigest(),
            caret=0, draft_generation=0, selection_generation=0))
    proposal_request, capability, (old_context, old_execution, work) = native_case(
        proposal_request, "propose_build_insertion")
    receipt, policy = pending_execution_pair(with_source=True,
        captured_case=(old_context, old_execution, old_execution.events[0]))
    receipt_wire = receipt.model_dump(mode="json", by_alias=True)
    receipt_wire.pop("context_receipt_sha256")
    receipt = seal_pending_receipt(receipt_wire | {"provenance_sha256": t.canonical_sha256(work["provenance"])})
    events = list(old_execution.events[:5])
    events[-1] = events[-1].model_copy(update={
        "resolution": resolution_for(policy, "write_current_page", source_scope="anchored")})
    pending = pending_execution(receipt, policy, events)
    row = {"user_text": proposal_request.instruction,
        "graph_context_receipt": receipt.model_dump(mode="json", by_alias=True),
        "graph_context_execution": pending.model_dump(mode="json", by_alias=True), "completion": None}
    shared_build_wire(row)
    split_legacy_opening_fixture(row["graph_context_execution"]["events"])
    context = SurfaceNativeContextReceiptV1.model_validate_json(json.dumps(row["graph_context_receipt"]))
    prefix = SurfaceNativeExecutionV1.model_validate_json(json.dumps(row["graph_context_execution"]))
    validate_context_binding(context, prefix)
    terminal = pending_source_free_terminal(prefix)
    controller = next(event for event in reversed(prefix.events) if isinstance(event, t.ProviderAttemptAuthorizedEventV1))
    selection = t.BuildWriterEvidenceSelectionV2(kind="build_writer_evidence_selection_v2", event_id=uuid4(),
        sequence=len(prefix.events), policy=NATIVE_POLICY, mode="empty_catalog",
        controller_attempt_id=controller.provider_attempt_id, controller_envelope_sha256=controller.envelope_sha256,
        controller_response_sha256=None, catalog_sha256=digest({}), basis_sha256="a" * 64,
        terminal_disposition=terminal, judgments={}, **close_selection({}, {}))
    wire = prefix.model_dump(mode="json", by_alias=True)
    wire["events"].append(selection.model_dump(mode="json", by_alias=True))
    prefix = SurfaceNativeExecutionV1.model_validate_json(json.dumps(wire))
    expected = _writer_request(proposal_request, SimpleNamespace(record=SimpleNamespace(title="Synthetic page")),
        prefix.policy.provider_roles.writer.model, frozen_history=(), _native_context=(context, prefix, work))
    raw = json.dumps(expected, ensure_ascii=False, separators=(",", ":"))
    frame, work_frame = model_input_frame(context, prefix), model_work_frame(context, prefix, **work)
    writer_base = native_writer("build", prefix.policy, sequence=len(prefix.events))
    writer_wire = writer_base.model_dump(mode="json", by_alias=True) | {
        "kind": "native_build_writer_authorized_v2", "envelope_sha256": sha256(raw.encode()).hexdigest(),
        "frame_sha256": t.canonical_sha256(frame), "work_frame_sha256": t.canonical_sha256(work_frame),
        "tool_schema_sha256": t.canonical_sha256([]),
        "input_tokens": len(raw.encode()) + 64 * (1 + json_container_count(expected)),
        "output_token_reserve": expected["max_output_tokens"]}
    writer = NativeBuildWriterAuthorizedV2.model_validate_json(json.dumps(writer_wire))
    wire = prefix.model_dump(mode="json", by_alias=True)
    wire["events"].append(writer.model_dump(mode="json", by_alias=True))
    authorized = SurfaceNativeExecutionV1.model_validate_json(json.dumps(wire))
    verify_input_records(context, authorized, writer, raw, **work)
    response = json.dumps(dict(target="captured", destination="current_page", replacement_markdown="Synthetic output.",
        summary="Fixture", assumptions=[]))
    for index, outcome in enumerate(("sdk_entered", "response_received")):
        event = t.ProviderOutcomeEventV1(kind="provider_outcome", event_id=uuid4(),
            sequence=len(authorized.events) + index, provider_attempt_id=writer.provider_attempt_id, outcome=outcome,
            response_sha256=sha256(response.encode()).hexdigest() if outcome == "response_received" else None)
        wire["events"].append(event.model_dump(mode="json", by_alias=True))
    finished = SurfaceNativeExecutionV1.model_validate_json(json.dumps(wire))
    validate_context_binding(context, finished)
    empty = make_execution(context.context_receipt_sha256, prefix.policy, [])
    submission = t.TurnSubmission(world_id=work["world_id"], conversation_id=work["conversation_id"],
        idempotency_key=work["idempotency_key"], expected_conversation_revision=service.get_conversation(
            work["world_id"], work["conversation_id"]).revision, user_text=proposal_request.instruction,
        provenance=work["provenance"], submitted_intent_v2=prefix.policy.action.intent,
        graph_context_receipt=context, graph_context_execution=empty)
    with monkeypatch.context() as patch:
        patch.setattr(service_module, "uuid4", lambda: work["turn_id"])
        admitted = service.accept_turn(submission)
    claim = service.claim_turn(work["world_id"], conversation, work["turn_id"], expected_revision=admitted.revision)
    captured, fresh = service.record_build_draft_context(work["world_id"], conversation, work["turn_id"],
        expected_revision=claim.turn.revision, expected_attempt=claim.turn.attempt, event=finished.events[0])
    assert fresh
    # The validated historical controller/writer events are seeded only into the
    # disposable fixture; native App admission and retry are not monkeypatched.
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE agent.turn SET graph_context_execution=%s, revision=revision+1 WHERE world_id=%s AND turn_id=%s",
            (Jsonb(finished.model_dump(mode="json", by_alias=True)), work["world_id"], work["turn_id"]))
    current = service.inspect_turn(world_id=work["world_id"], turn_id=work["turn_id"])
    store = BuildProposalService()
    proposal, created = store.reserve(proposal_request.reservation_only())
    assert created
    authorization = BuildProviderAuthorization(provider_attempt_id=writer.provider_attempt_id, provider=writer.provider,
        model=writer.model, api_mode=writer.api_mode, payload_sha256=writer.envelope_sha256, payload_utf8_bytes=len(raw.encode()))
    for state, fields in (("authorized", {"authorization": authorization}), ("sdk_entered", {}),
        ("response_received", {"raw_response": response}), ("failed", {"failure_code": "synthetic_invalid_citation"})):
        proposal = store.advance(work["world_id"], proposal.action_id, expected_revision=proposal.revision, state=state, **fields)
    parent = service.fail_turn(t.TurnFailure(world_id=work["world_id"], conversation_id=conversation,
        turn_id=work["turn_id"], expected_revision=current.revision, failure_code="synthetic_build_failure"), interrupted=True)
    fresh_capability = capability.model_copy(update={"idempotency_key": uuid4()})
    fresh_intent = prefix.policy.action.intent.model_copy(update={
        "retry_of": t.RetryTurnReference(turn_id=parent.turn_id, revision=parent.revision),
        "build_write_capability_sha256": t.canonical_sha256(fresh_capability.model_dump(mode="json"))})
    fresh_action = prefix.policy.action.model_copy(update={"intent": fresh_intent, "write_capability": fresh_capability})
    fresh_execution = make_execution(context.context_receipt_sha256, prefix.policy.model_copy(update={"action": fresh_action}), [])
    fresh_submission = t.TurnSubmission(world_id=work["world_id"], conversation_id=conversation, idempotency_key=uuid4(),
        expected_conversation_revision=service.get_conversation(work["world_id"], conversation).revision,
        user_text=proposal_request.instruction, provenance=work["provenance"], submitted_intent_v2=fresh_intent,
        graph_context_receipt=context, graph_context_execution=fresh_execution)
    return service, parent, proposal, fresh_submission, fresh_capability


@pytest.mark.parametrize("concurrent", [False, True])
def test_persisted_native_failed_proposal_accepts_and_replays_fresh_retry(
    persisted_native_failed_proposal, application_state_dsn, concurrent
):
    service, parent, proposal, submission, capability = persisted_native_failed_proposal
    with psycopg.connect(application_state_dsn) as conn:
        assert retry._settled(conn, parent, lock=True) == "ready"
    if not concurrent:
        with pytest.raises(retry.AuthoringRetryRequiredError):
            service.accept_turn(submission, build_retry_capability=None)
        changed_basis = capability.basis.model_copy(update={"document_id": "different-page"})
        changed_capability = capability.model_copy(update={"basis": changed_basis})
        with pytest.raises(retry.AuthoringRetryRequiredError):
            service.accept_turn(submission, build_retry_capability=changed_capability)
        assert len(service.list_turns(parent.world_id, parent.conversation_id)) == 1
        accepted = service.accept_turn(submission, build_retry_capability=capability)
        receipt = submission
    else:
        competing = submission.model_copy(update={"idempotency_key": uuid4()})
        def accept(request):
            try:
                return service.accept_turn(request, build_retry_capability=capability)
            except ApplicationStateConflictError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(accept, (submission, competing)))
        assert sum(result is not None for result in results) == 1
        accepted = next(result for result in results if result is not None)
        receipt = submission if results[0] is not None else competing
    assert service.accept_turn(receipt, build_retry_capability=capability) == accepted
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT predecessor_id,successor_id FROM agent.turn_retry").fetchall() == [(parent.turn_id, accepted.turn_id)]
    assert service.inspect_turn(world_id=parent.world_id, turn_id=parent.turn_id).status == "interrupted"


def test_persisted_retry_rejects_fresh_capture_reusing_failed_action_key(
    persisted_native_failed_proposal,
):
    from application_state.agent_conversation import types as t

    service, parent, proposal, submission, capability = persisted_native_failed_proposal
    basis = capability.basis.model_copy(update={"caret": 1})
    reused = capability.model_copy(update={"idempotency_key": proposal.action_id, "basis": basis})
    intent = submission.submitted_intent_v2.model_copy(update={
        "build_write_capability_sha256": t.canonical_sha256(reused.model_dump(mode="json")),
    })
    policy = submission.graph_context_execution.policy
    action = policy.action.model_copy(update={"intent": intent, "write_capability": reused})
    from tests.test_surface_native_execution import execution as make_execution
    execution = make_execution(submission.graph_context_receipt.context_receipt_sha256,
        policy.model_copy(update={"action": action}), [])
    request = t.TurnSubmission.model_validate_json(submission.model_copy(update={
        "submitted_intent_v2": intent, "graph_context_execution": execution,
    }).model_dump_json(by_alias=True))
    with pytest.raises(retry.AuthoringRetryRequiredError):
        service.accept_turn(request, build_retry_capability=reused)
    assert len(service.list_turns(parent.world_id, parent.conversation_id)) == 1


@pytest.mark.parametrize('scope_outcome, expected', [
    ('response_received', 'send_again'),
    ('outcome_unknown', 'unknown_outcome'),
])
def test_serving_split_placement_refusal_keeps_its_retry_classification(monkeypatch, scope_outcome, expected):
    from types import SimpleNamespace as Row
    from unittest.mock import Mock
    from application_state.agent_conversation import build_draft_context, types as t
    from application_state.agent_conversation.native_context import BuildPendingContextReceiptV1
    from application_state.agent_conversation.native_execution import (
        BuildPendingExecutionPolicyV1, BuildPendingExecutionV1, BuildSourceScopeAuthorizedV1, NativeBuildActionV1,
    )
    opening_id, scope_id, event_id = uuid4(), uuid4(), uuid4()
    capture = t.BuildDraftContextCapturedV1.model_construct(kind='build_draft_context_captured_v1', record=object(), sequence=0)
    opening = t.ProviderAttemptAuthorizedEventV5.model_construct(kind='provider_attempt_authorized_v5', sequence=1, provider_attempt_id=opening_id,
        context_phase='select', provider='provider', model='controller', api_mode='responses', envelope_sha256='a' * 64)
    first_outcome = t.ProviderOutcomeEventV1.model_construct(kind='provider_outcome', sequence=2, provider_attempt_id=opening_id, outcome='response_received')
    intent = t.BuildOpeningIntentSelectedV1.model_construct(kind='build_opening_intent_selected_v1', sequence=3, event_id=event_id,
        controller_attempt_id=opening_id, controller_envelope_sha256='a' * 64, requested_work='write_current_page')
    scope = BuildSourceScopeAuthorizedV1.model_construct(sequence=4, provider_attempt_id=scope_id,
        opening_intent_event_id=event_id, provider='provider', model='controller', api_mode='responses', envelope_sha256='b' * 64)
    second_outcome = t.ProviderOutcomeEventV1.model_construct(kind='provider_outcome', sequence=5, provider_attempt_id=scope_id, outcome=scope_outcome)
    decision = t.BuildRequestedWorkResolutionV1.model_construct(kind='build_requested_work_resolved_v1', sequence=6, controller_attempt_id=scope_id,
        controller_envelope_sha256='b' * 64, requested_work='write_current_page', operation='answer_from_sources',
        resolution={'barrier': 'current_page_target_absent'})
    native = NativeBuildActionV1.model_construct(write_capability=None, intent=Row(build_reference_image_id=None))
    policy = BuildPendingExecutionPolicyV1.model_construct(action=native,
        provider_roles=Row(controller=Row(identity=lambda: ('provider', 'controller', 'responses'))))
    execution = BuildPendingExecutionV1.model_construct(context_receipt_sha256='c' * 64, policy=policy,
        events=[capture, opening, first_outcome, intent, scope, second_outcome, decision])
    parent = retry.Turn.model_construct(status='interrupted', completion=None, world_id='world-one',
        conversation_id=uuid4(), turn_id=uuid4(), graph_context_execution=execution,
        graph_context_receipt=BuildPendingContextReceiptV1.model_construct(context_receipt_sha256='c' * 64))
    monkeypatch.setattr(build_draft_context, 'validate_record', lambda *_: None)
    monkeypatch.setattr(retry, '_references', lambda _: None)
    conn = Mock()
    conn.execute.return_value.fetchone.return_value = None
    conn.execute.return_value.fetchall.return_value = []
    assert retry._settled(conn, parent, lock=True) == expected


def test_observed_authoring_question_only_retry_is_refused_before_admission(persisted_native_failed_proposal):
    from application_state.agent_conversation import types as t
    from tests.test_surface_native_execution import execution as make_execution

    service, parent, _proposal, submission, _capability = persisted_native_failed_proposal
    intent = submission.submitted_intent_v2.model_copy(update={
        'retry_of': t.RetryTurnReference(turn_id=parent.turn_id, revision=parent.revision,
                                        question_only=True, answer_in_conversation=True),
        'build_write_capability_sha256': None,
    })
    policy = submission.graph_context_execution.policy
    from dataclasses import replace
    capabilities = replace(policy.action.capabilities, operations=tuple(
        op for op in policy.action.capabilities.operations
        if op not in {'propose_build_insertion', 'prepare_build_image'}))
    action = policy.action.model_copy(update={'intent': intent, 'write_capability': None,
                                              'capabilities': capabilities})
    execution = make_execution(submission.graph_context_receipt.context_receipt_sha256,
        policy.model_copy(update={'action': action}), [])
    request = t.TurnSubmission.model_validate_json(submission.model_copy(update={
        'submitted_intent_v2': intent, 'graph_context_execution': execution,
    }).model_dump_json(by_alias=True))
    with pytest.raises(retry.AuthoringRetryRequiredError):
        service.accept_turn(request)
    assert len(service.list_turns(parent.world_id, parent.conversation_id)) == 1


@pytest.fixture
def automatic_chain(application_state_dsn):
    from application_state.agent_conversation.types import TurnFailure, TurnSubmission
    from tests.application_state.test_agent_conversation_service import _provenance, _ref, _submitted_intent
    from tests.application_state.test_conversation_library import new

    service = AgentConversationService()
    conversation = new(service)
    def accept():
        return service.accept_turn(TurnSubmission(
            world_id="world-one", conversation_id=conversation, idempotency_key=uuid4(),
            expected_conversation_revision=service.get_conversation("world-one", conversation).revision,
            user_text="Question", provenance=_provenance().model_copy(update={
                "surface_id": "build", "primary_work": _ref("build", "page", "r1")}),
            submitted_intent_v1=_submitted_intent("world-one", "Question", surface_id="build"),
        ))
    def interrupt(turn):
        running = service.begin_turn("world-one", conversation, turn.turn_id, expected_revision=turn.revision)
        return service.fail_turn(TurnFailure(world_id="world-one", conversation_id=conversation,
            turn_id=turn.turn_id, expected_revision=running.revision,
            failure_code="synthetic_before_dispatch"), interrupted=True)
    def edge(parent, child, root, ordinal, kind="manual"):
        with psycopg.connect(application_state_dsn) as conn:
            if kind == "manual":
                incoming = None if ordinal == 1 else (root.turn_id, None, ordinal - 1)
                retry.retain_edge(conn, child, (parent, incoming))
            else:
                conn.execute("""INSERT INTO agent.turn_retry
                    (predecessor_id,successor_id,root_id,world_id,conversation_id,predecessor_revision,ordinal,recovery_kind)
                    VALUES (%s,%s,%s,'world-one',%s,%s,%s,%s)""",
                    (parent.turn_id,child.turn_id,root.turn_id,conversation,parent.revision,ordinal,kind))
    return service, conversation, accept, interrupt, edge


def test_automatic_retry_accounting_tracks_manual_chain_and_fences_second_edge(automatic_chain, application_state_dsn):
    service, conversation, accept, interrupt, edge = automatic_chain
    parent = interrupt(accept())
    manual = accept()
    edge(parent, manual, parent, 1)
    manual = interrupt(manual)
    automatic = accept()
    with pytest.raises(psycopg.errors.CheckViolation):
        edge(manual, automatic, parent, 2, "invalid")
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(RuntimeError, match="rollback marker"):
            with conn.transaction():
                conn.execute("""INSERT INTO agent.turn_retry
                    (predecessor_id,successor_id,root_id,world_id,conversation_id,predecessor_revision,ordinal,recovery_kind)
                    VALUES (%s,%s,%s,'world-one',%s,%s,2,'automatic_v1')""",
                    (manual.turn_id, automatic.turn_id, parent.turn_id, conversation, manual.revision))
                raise RuntimeError("rollback marker")
        assert retry.read_automatic_retry_accounting(conn, world_id="world-one",
            conversation_id=conversation, turn_id=parent.turn_id) == (parent.turn_id, False)
    edge(manual, automatic, parent, 2, "automatic_v1")
    with psycopg.connect(application_state_dsn) as conn:
        for turn in (parent, manual, automatic):
            assert retry.read_automatic_retry_accounting(conn, world_id="world-one",
                conversation_id=conversation, turn_id=turn.turn_id) == (parent.turn_id, True)
        for world, conv, turn_id in (("foreign", conversation, parent.turn_id),
                                      ("world-one", uuid4(), parent.turn_id),
                                      ("world-one", conversation, uuid4())):
            with pytest.raises(ApplicationStateNotFoundError):
                retry.read_automatic_retry_accounting(conn, world_id=world, conversation_id=conv, turn_id=turn_id)
        assert conn.execute("SELECT recovery_kind FROM agent.turn_retry ORDER BY ordinal").fetchall() == [("manual",), ("automatic_v1",)]
    automatic = interrupt(automatic)
    later = accept()
    edge(automatic, later, parent, 3)
    later = interrupt(later)
    last = accept()
    with pytest.raises(psycopg.errors.UniqueViolation) as conflict:
        edge(later, last, parent, 4, "automatic_v1")
    assert conflict.value.diag.constraint_name == "turn_retry_one_automatic_per_root"
    with psycopg.connect(application_state_dsn) as conn:
        assert retry.read_automatic_retry_accounting(conn, world_id="world-one",
            conversation_id=conversation, turn_id=later.turn_id) == (parent.turn_id, True)
        assert retry.read_automatic_retry_accounting(conn, world_id="world-one",
            conversation_id=conversation, turn_id=last.turn_id) == (last.turn_id, False)
    history = library.read_retry_attempts("world-one", conversation, later.turn_id, limit=10)
    assert [item["turn_id"] for item in history["turns"]] == [
        str(parent.turn_id), str(manual.turn_id), str(automatic.turn_id)
    ]


def test_automatic_reader_rejects_corrupt_non_root(automatic_chain, application_state_dsn):
    from application_state.errors import ApplicationStateIntegrityError
    _, conversation, accept, interrupt, edge = automatic_chain
    parent = interrupt(accept())
    child = accept()
    edge(parent, child, parent, 1)
    child = interrupt(child)
    grandchild = accept()
    # Inject impossible persisted lineage only inside this rolled-back transaction,
    # so the reader's corruption guard is exercised independently of insert guards.
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(RuntimeError, match="rollback corruption"):
            with conn.transaction():
                conn.execute("SET LOCAL session_replication_role = replica")
                conn.execute("""INSERT INTO agent.turn_retry
                    (predecessor_id,successor_id,root_id,world_id,conversation_id,predecessor_revision,ordinal,recovery_kind)
                    VALUES (%s,%s,%s,'world-one',%s,%s,1,'manual')""",
                    (child.turn_id, grandchild.turn_id, child.turn_id, conversation, child.revision))
                conn.execute("SET LOCAL session_replication_role = origin")
                with pytest.raises(ApplicationStateIntegrityError, match="root has a predecessor"):
                    retry.read_automatic_retry_accounting(conn, world_id="world-one",
                        conversation_id=conversation, turn_id=grandchild.turn_id)
                raise RuntimeError("rollback corruption")


def test_automatic_retry_concurrent_identical_edges_have_one_durable_winner(automatic_chain, application_state_dsn):
    from threading import Barrier
    _, conversation, accept, interrupt, _ = automatic_chain
    parent = interrupt(accept())
    child = accept()
    barrier = Barrier(2)
    def insert():
        try:
            with psycopg.connect(application_state_dsn) as conn:
                barrier.wait(timeout=10)
                conn.execute("""INSERT INTO agent.turn_retry
                    (predecessor_id,successor_id,root_id,world_id,conversation_id,predecessor_revision,ordinal,recovery_kind)
                    VALUES (%s,%s,%s,'world-one',%s,%s,1,'automatic_v1')""",
                    (parent.turn_id, child.turn_id, parent.turn_id, conversation, parent.revision))
            return "committed"
        except psycopg.errors.UniqueViolation:
            return "conflict"
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: insert(), range(2)))
    assert sorted(results) == ["committed", "conflict"]
    with psycopg.connect(application_state_dsn) as conn:
        assert retry.read_automatic_retry_accounting(conn, world_id="world-one",
            conversation_id=conversation, turn_id=child.turn_id) == (parent.turn_id, True)
        assert conn.execute("SELECT count(*) FROM agent.turn_retry").fetchone()[0] == 1


def test_automatic_retry_lineage_is_erased_with_trashed_conversation(automatic_chain, application_state_dsn):
    from application_state.agent_conversation.types import ConversationDeleteCommand
    from tests.application_state.test_conversation_trash import command

    service, conversation, accept, interrupt, edge = automatic_chain
    parent = interrupt(accept())
    child = accept()
    edge(parent, child, parent, 1, "automatic_v1")
    interrupt(child)
    service.set_conversation_trash(command(service, conversation), restore=False)
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(psycopg.errors.RaiseException, match="Retry lineage is immutable"):
            with conn.transaction():
                conn.execute("DELETE FROM agent.turn_retry WHERE conversation_id=%s", (conversation,))
    service.delete_conversation(ConversationDeleteCommand(**command(service, conversation).model_dump()))
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT 1 FROM agent.turn_retry WHERE conversation_id=%s", (conversation,)).fetchall() == []


def test_automatic_retry_marker_refuses_downgrade_when_consumed(automatic_chain, application_state_dsn, monkeypatch):
    from importlib import import_module
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine

    _, _, accept, interrupt, edge = automatic_chain
    parent = interrupt(accept())
    child = accept()
    edge(parent, child, parent, 1, "automatic_v1")
    migration = import_module("application_state.migrations.versions.20261201_0222_automatic_retry_reader")
    engine = create_engine(application_state_dsn.replace("postgresql://", "postgresql+psycopg://", 1))
    try:
        with engine.begin() as connection:
            with monkeypatch.context() as patch:
                patch.setattr(migration, "op", Operations(MigrationContext.configure(connection)))
                with pytest.raises(RuntimeError, match="compatible reader"):
                    migration.downgrade()
    finally:
        engine.dispose()


@pytest.mark.parametrize("surface", ["play", "build"])
def test_automatic_accounting_rejects_non_build_work_in_same_conversation(
    application_state_dsn, surface
):
    from application_state.agent_conversation.types import TurnSubmission
    from tests.application_state.test_agent_conversation_service import _provenance, _submitted_intent
    from tests.application_state.test_conversation_library import new

    service = AgentConversationService()
    conversation = new(service)
    text = "Question"
    turn = service.accept_turn(TurnSubmission(
        world_id="world-one", conversation_id=conversation, idempotency_key=uuid4(),
        expected_conversation_revision=service.get_conversation("world-one", conversation).revision,
        user_text=text, provenance=_provenance().model_copy(update={"surface_id": surface}),
        submitted_intent_v1=_submitted_intent("world-one", text, surface_id=surface),
    ))
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(ApplicationStateNotFoundError):
            retry.read_automatic_retry_accounting(
                conn, world_id="world-one", conversation_id=conversation, turn_id=turn.turn_id
            )


def test_automatic_reader_migration_round_trip_without_consumed_edges(
    application_state_dsn, monkeypatch
):
    from importlib import import_module
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine

    migration = import_module("application_state.migrations.versions.20261201_0222_automatic_retry_reader")
    engine = create_engine(application_state_dsn.replace("postgresql://", "postgresql+psycopg://", 1))
    try:
        with engine.begin() as connection:
            with monkeypatch.context() as patch:
                patch.setattr(migration, "op", Operations(MigrationContext.configure(connection)))
                migration.downgrade()
                migration.upgrade()
            assert connection.exec_driver_sql(
                "SELECT count(*) FROM agent.turn_retry WHERE recovery_kind='automatic_v1'"
            ).scalar_one() == 0
    finally:
        engine.dispose()


def test_server_automatic_grant_is_scoped_atomic_and_replayable(
    persisted_native_failed_proposal, application_state_dsn, monkeypatch,
):
    from uuid import NAMESPACE_URL, UUID, uuid5
    service, parent, _proposal, submission, capability = persisted_native_failed_proposal
    def issue():
        return retry.issue_automatic_retry_grant(
            parent.world_id, parent.conversation_id, parent.turn_id, parent.revision)
    with pytest.raises(RuntimeError, match="revoked"):
        retry.issue_automatic_retry_grant(parent.world_id, parent.conversation_id, parent.turn_id,
            parent.revision, authorize=lambda: (_ for _ in ()).throw(RuntimeError("revoked")))
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT count(*) FROM agent.automatic_retry_grant").fetchone()[0] == 0
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(lambda _: issue(), range(2)))
    assert first == second
    client_turn_id = UUID(first["client_turn_id"])
    key = uuid5(NAMESPACE_URL, f"dmb-agent-turn:{parent.world_id}:{client_turn_id}")
    request = submission.model_copy(update={"idempotency_key": key})
    with pytest.raises(retry.AuthoringRetryRequiredError):
        service.accept_turn(request, build_retry_capability=None)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT consumed_turn_id FROM agent.automatic_retry_grant").fetchone() == (None,)
        assert conn.execute("SELECT count(*) FROM agent.turn_retry").fetchone()[0] == 0
    unrelated = request.model_copy(update={"submitted_intent_v2":
        request.submitted_intent_v2.model_copy(update={"retry_of": None})})
    with psycopg.connect(application_state_dsn) as conn:
        with pytest.raises(retry.RetryUnavailableError, match="does not match"):
            retry.validate_predecessor(conn, unrelated, capability=capability)
    retain_edge = retry.retain_edge
    def fail_after_consumption(*args):
        retain_edge(*args)
        raise RuntimeError("synthetic post-consumption rollback")
    with monkeypatch.context() as patch:
        patch.setattr(retry, "retain_edge", fail_after_consumption)
        with pytest.raises(RuntimeError, match="post-consumption rollback"):
            service.accept_turn(request, build_retry_capability=capability)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT consumed_turn_id FROM agent.automatic_retry_grant").fetchone() == (None,)
        assert conn.execute("SELECT count(*) FROM agent.turn_retry").fetchone()[0] == 0
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: service.accept_turn(request, build_retry_capability=capability), range(2)))
    assert results[0] == results[1]
    assert service.accept_turn(request, build_retry_capability=capability) == results[0]
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT recovery_kind FROM agent.turn_retry").fetchall() == [("automatic_v1",)]
        assert conn.execute("SELECT consumed_turn_id FROM agent.automatic_retry_grant").fetchone() == (results[0].turn_id,)
    with pytest.raises(retry.RetryUnavailableError):
        issue()


def test_server_automatic_grant_expiry_invalidates_old_identity(
    persisted_native_failed_proposal, application_state_dsn,
):
    from uuid import NAMESPACE_URL, uuid5
    service, parent, _proposal, submission, capability = persisted_native_failed_proposal
    issue = lambda: retry.issue_automatic_retry_grant(
        parent.world_id, parent.conversation_id, parent.turn_id, parent.revision)
    first = issue()
    key = uuid5(NAMESPACE_URL, f"dmb-agent-turn:{parent.world_id}:{first['client_turn_id']}")
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE agent.automatic_retry_grant SET expires_at=now()-interval '1 second'")
    with pytest.raises(retry.RetryUnavailableError, match="expired"):
        service.accept_turn(submission.model_copy(update={"idempotency_key": key}), build_retry_capability=capability)
    renewed = issue()
    assert first["client_turn_id"] != renewed["client_turn_id"]
    with pytest.raises(retry.RetryUnavailableError, match="expired"):
        service.accept_turn(submission.model_copy(update={"idempotency_key": key}), build_retry_capability=capability)


def test_automatic_grant_migration_refuses_downgrade_after_expiry(
    persisted_native_failed_proposal, application_state_dsn, monkeypatch,
):
    from importlib import import_module
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    from sqlalchemy import create_engine
    _, parent, _, _, _ = persisted_native_failed_proposal
    retry.issue_automatic_retry_grant(parent.world_id, parent.conversation_id, parent.turn_id, parent.revision)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE agent.automatic_retry_grant SET expires_at=now()-interval '1 second'")
    migration = import_module("application_state.migrations.versions.20261201_0223_automatic_retry_grants")
    engine = create_engine(application_state_dsn.replace("postgresql://", "postgresql+psycopg://", 1))
    try:
        with engine.begin() as connection:
            with monkeypatch.context() as patch:
                patch.setattr(migration, "op", Operations(MigrationContext.configure(connection)))
                with pytest.raises(RuntimeError, match="compatible forward reader"):
                    migration.downgrade()
    finally:
        engine.dispose()


def test_prior_schema_head_refuses_granted_retry_before_admission(
    persisted_native_failed_proposal, application_state_dsn, monkeypatch,
):
    from uuid import NAMESPACE_URL, uuid5
    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError
    service, parent, _, submission, capability = persisted_native_failed_proposal
    grant = retry.issue_automatic_retry_grant(parent.world_id, parent.conversation_id, parent.turn_id, parent.revision)
    key = uuid5(NAMESPACE_URL, f"dmb-agent-turn:{parent.world_id}:{grant['client_turn_id']}")
    with monkeypatch.context() as prior:
        prior.setattr(cli, "_alembic_head", lambda: "20261201_0222")
        with pytest.raises(ApplicationStateMigrationError):
            service.accept_turn(submission.model_copy(update={"idempotency_key": key}), build_retry_capability=capability)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute("SELECT consumed_turn_id FROM agent.automatic_retry_grant").fetchone() == (None,)
        assert conn.execute("SELECT count(*) FROM agent.turn_retry").fetchone()[0] == 0
        assert conn.execute("SELECT 1 FROM pg_indexes WHERE schemaname='agent' AND indexname='automatic_retry_grant_predecessor'").fetchone() == (1,)


def _newer_conversation_submission(service, parent):
    from application_state.agent_conversation.types import TurnSubmission
    from tests.application_state.test_agent_conversation_service import _provenance, _ref, _submitted_intent
    message = 'A newer independent task'
    return TurnSubmission(world_id=parent.world_id, conversation_id=parent.conversation_id,
        idempotency_key=uuid4(), expected_conversation_revision=service.get_conversation(parent.world_id, parent.conversation_id).revision,
        user_text=message, provenance=_provenance().model_copy(update={
            'surface_id':'build', 'primary_work':_ref('build','page-one','r1')}),
        submitted_intent_v1=_submitted_intent(parent.world_id,message,surface_id='build'))


def test_automatic_grant_refuses_a_newer_conversation_turn_but_manual_retry_remains_available(
    persisted_native_failed_proposal, application_state_dsn,
):
    from uuid import NAMESPACE_URL, uuid5
    service,parent,_proposal,submission,capability=persisted_native_failed_proposal
    grant=retry.issue_automatic_retry_grant(parent.world_id,parent.conversation_id,parent.turn_id,parent.revision)
    key=uuid5(NAMESPACE_URL,f"dmb-agent-turn:{parent.world_id}:{grant['client_turn_id']}")
    later=service.accept_turn(_newer_conversation_submission(service,parent))
    assert later.sequence>parent.sequence
    updated=submission.model_copy(update={'idempotency_key':key,
        'expected_conversation_revision':service.get_conversation(parent.world_id,parent.conversation_id).revision})
    with pytest.raises(retry.RetryUnavailableError,match='Newer conversation work'):
        service.accept_turn(updated,build_retry_capability=capability)
    with pytest.raises(retry.RetryUnavailableError,match='Newer conversation work'):
        retry.issue_automatic_retry_grant(parent.world_id,parent.conversation_id,parent.turn_id,parent.revision)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute('SELECT consumed_turn_id FROM agent.automatic_retry_grant').fetchone()==(None,)
        assert conn.execute('SELECT count(*) FROM agent.turn_retry').fetchone()[0]==0
    manual=updated.model_copy(update={'idempotency_key':uuid4()})
    assert service.accept_turn(manual,build_retry_capability=capability).sequence>later.sequence


def test_automatic_admission_and_newer_turn_cannot_both_win_same_conversation_revision(
    persisted_native_failed_proposal, application_state_dsn,
):
    from threading import Barrier
    from uuid import NAMESPACE_URL, uuid5
    service,parent,_proposal,submission,capability=persisted_native_failed_proposal
    grant=retry.issue_automatic_retry_grant(parent.world_id,parent.conversation_id,parent.turn_id,parent.revision)
    key=uuid5(NAMESPACE_URL,f"dmb-agent-turn:{parent.world_id}:{grant['client_turn_id']}")
    automatic=submission.model_copy(update={'idempotency_key':key})
    newer=_newer_conversation_submission(service,parent)
    assert automatic.expected_conversation_revision==newer.expected_conversation_revision
    barrier=Barrier(2)
    def admit(item):
        name,request=item
        barrier.wait(timeout=10)
        try:return name,service.accept_turn(request,build_retry_capability=capability if name=='automatic' else None)
        except ApplicationStateConflictError:return name,None
    with ThreadPoolExecutor(max_workers=2) as pool:
        result=dict(pool.map(admit,(('automatic',automatic),('newer',newer))))
    assert sum(value is not None for value in result.values())==1
    with psycopg.connect(application_state_dsn) as conn:
        edges=conn.execute("SELECT recovery_kind FROM agent.turn_retry").fetchall()
        assert edges==([('automatic_v1',)] if result['automatic'] is not None else [])
