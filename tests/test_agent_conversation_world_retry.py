from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

import psycopg
import pytest
from alembic import command

from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation.types import (
    ConversationCommand,
    ConversationGraphWriteReceipt,
    HistoricalReference,
    SubmittedGraphRequestIntentV1,
    SubmittedPrimaryWorkIntentV1,
    SubmittedTurnIntentV1,
    TurnProvenance,
    TurnResult,
    TurnSubmission,
    turn_idempotency_fingerprint,
)
from application_state.cli import _current_and_head, alembic_config
from application_state.errors import ApplicationStateConflictError


def _provenance(world_id: str, *, work_revision: str = "work-revision-3") -> TurnProvenance:
    return TurnProvenance(
        world_id=world_id,
        surface_resolution="resolved",
        surface_id="plan",
        primary_work=HistoricalReference(
            resolution="resolved",
            kind="plan",
            object_id="plan:main",
            revision=work_revision,
        ),
        supporting_work=[
            HistoricalReference(
                resolution="resolved",
                kind="source_artifact",
                object_id="source:7",
                revision="source-revision-2",
                content_sha256="a" * 64,
            )
        ],
        selected_object=HistoricalReference(resolution="absent"),
    )


def _new_conversation(service: AgentConversationService, world_id: str):
    pointer = service.get_world_pointer(world_id)
    return service.new_conversation(
        ConversationCommand(
            world_id=world_id,
            command_id=uuid4(),
            expected_pointer_revision=pointer.revision,
            expected_active_conversation_id=pointer.active_conversation_id,
        )
    )


def _submission(
    world_id: str,
    conversation_id: UUID,
    idempotency_key: UUID,
    *,
    expected_revision: int = 1,
    user_text: str = "Apply the accepted details.",
    provenance: TurnProvenance | None = None,
) -> TurnSubmission:
    return TurnSubmission(
        world_id=world_id,
        conversation_id=conversation_id,
        idempotency_key=idempotency_key,
        expected_conversation_revision=expected_revision,
        user_text=user_text,
        provenance=provenance or _provenance(world_id),
        submitted_intent_v1=SubmittedTurnIntentV1(
            world_id=world_id,
            client_thread_id="world-retry-client-thread",
            message=user_text,
            surface_id="plan",
            surface_instance_id="plan-main",
            client_work_state="saved_clean",
            primary_work=SubmittedPrimaryWorkIntentV1(
                kind="plan",
                object_id="plan:main",
                expected_revision=3,
                expected_revision_n=17,
                expected_content_sha256="a" * 64,
            ),
            graph_request=SubmittedGraphRequestIntentV1(mode="none"),
            graph_selection=None,
        ),
    )


def test_chat_graph_write_migration_keeps_protected_turn_fingerprint(application_state_dsn: str, application_state_database) -> None:
    from application_state.authority import _fingerprint_table

    service = AgentConversationService()
    world = "world-chat-graph-migration"
    conversation = _new_conversation(service, world)
    service.accept_turn(_submission(world, conversation.conversation_id, uuid4()))
    from tests.application_state.database_fixture import empty_app_state

    # Seed the predecessor directly. Later Connect records forbid downgrade.
    with psycopg.connect(application_state_dsn) as conn:
        snapshot = {
            table: conn.execute(f"SELECT jsonb_agg(r)::text FROM agent.{table} r WHERE world_id=%s", (world,)).fetchone()[0]
            for table in ("conversation", "world_state", "turn")
        }
    with empty_app_state(application_state_database) as dsn:
        config = alembic_config()
        command.upgrade(config, "20261210_0229")
        with psycopg.connect(dsn) as conn:
            for table, rows in snapshot.items():
                conn.execute(f"INSERT INTO agent.{table} SELECT * FROM jsonb_populate_recordset(NULL::agent.{table}, %s)", (rows,))
            before = _fingerprint_table(conn, "agent.turn", "agent.turn", "turn_id")
        assert before.row_count == 1
        command.upgrade(config, "head")
        with psycopg.connect(dsn) as conn:
            assert _fingerprint_table(conn, "agent.turn", "agent.turn", "turn_id") == before


def test_chat_graph_write_aged_opening_preserves_uncertain_owner(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import library, repository
    from application_state.unit_of_work import checked_unit_of_work

    service = AgentConversationService()
    world = "graph-uncertain"
    conversation = _new_conversation(service, world)
    key = uuid4()
    accepted = service.accept_turn(_submission(
        world, conversation.conversation_id, key,
        provenance=_provenance(world).model_copy(update={"direct_graph_write": True}),
    ))
    monkeypatch.setattr(repository, "WORLD_OPENING_SECONDS", -1)
    with checked_unit_of_work() as conn:
        assert repository.turn_delivery_status(conn, world, key)["status"] == "effect_uncertain"
        assert repository.conversation_has_live_reply(conn, world_id=world, conversation_id=conversation.conversation_id)
    message, = library.read_active_messages(world)["messages"]
    assert message["status"] == "unconfirmed"
    assert message["provenance"]["graph_write_root_turn_id"] == str(accepted.turn_id)
    assert "graph_write_receipt" not in message
    assert service.inspect_turn(world_id=world, turn_id=accepted.turn_id).status == "accepted"
    service.begin_turn(world, conversation.conversation_id, accepted.turn_id, expected_revision=accepted.revision)
    with checked_unit_of_work() as conn:
        conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp() WHERE turn_id=%s", (accepted.turn_id,))
    with checked_unit_of_work() as conn:
        assert repository.turn_delivery_status(conn, world, key)["status"] == "effect_uncertain"
        assert repository.conversation_has_live_reply(conn, world_id=world, conversation_id=conversation.conversation_id)
    assert library.read_active_messages(world)["messages"] == [{**message, "revision": message["revision"] + 1}]


def test_chat_graph_write_unverified_failure_has_no_fresh_attempt(application_state_dsn):
    from application_state.agent_conversation import library
    from application_state.agent_conversation.types import TurnFailure

    service = AgentConversationService()
    world = "graph-unverified"
    cid = _new_conversation(service, world).conversation_id
    key = uuid4()
    accepted = service.accept_turn(_submission(
        world, cid, key, provenance=_provenance(world).model_copy(update={"direct_graph_write": True}),
    ))
    running = service.begin_turn(world, cid, accepted.turn_id, expected_revision=accepted.revision)
    service.fail_turn(TurnFailure(
        world_id=world, conversation_id=cid, turn_id=running.turn_id,
        expected_revision=running.revision, failure_code="conversation_graph_write_unverified",
    ))
    assert library.read_active_messages(world)["messages"][0]["status"] == "unconfirmed"
    assert library.read_turns(world, cid)["turns"][0]["status"] == "unconfirmed"
    outcome = library.read_saved_outcome(world, key)
    assert outcome["status"] == "unconfirmed"
    assert outcome["provenance"]["graph_write_root_turn_id"] == str(accepted.turn_id)
    assert outcome["failure_code"] == "conversation_graph_write_unverified"


@pytest.mark.parametrize("assertion_id", ["assertion:g6-edge", None])
def test_chat_graph_write_retains_operation_root_after_reload(application_state_dsn: str, assertion_id) -> None:
    from application_state.agent_conversation.library import read_active_messages

    service = AgentConversationService()
    world_id = "world-chat-graph-recovery"
    conversation = _new_conversation(service, world_id)
    provenance = _provenance(world_id).model_copy(update={"direct_graph_write": True})
    accepted = service.accept_turn(_submission(
        world_id, conversation.conversation_id, uuid4(), provenance=provenance,
    ))
    assert accepted.provenance.graph_write_root_turn_id == accepted.turn_id
    running = service.begin_turn(
        world_id, conversation.conversation_id, accepted.turn_id, expected_revision=accepted.revision,
    )
    receipt = ConversationGraphWriteReceipt(node_id="entity:g6-node", assertion_id=assertion_id)
    service.complete_turn(TurnResult(
        world_id=world_id, conversation_id=conversation.conversation_id, turn_id=accepted.turn_id,
        expected_revision=running.revision, assistant_text="The Graph change was saved.",
        graph_write_receipt=receipt,
    ))
    saved = AgentConversationService().inspect_turn(world_id=world_id, turn_id=accepted.turn_id)
    assert saved.provenance.graph_write_root_turn_id == accepted.turn_id
    assert saved.provenance.direct_graph_write is True
    assert saved.graph_write_receipt == receipt
    page = read_active_messages(world_id)
    projected = page["messages"][0]["provenance"]
    assert projected["direct_graph_write"] is True
    assert projected["graph_write_root_turn_id"] == str(accepted.turn_id)
    assert page["messages"][0]["graph_write_receipt"] == receipt.model_dump(mode="json")
    assert page["messages"][0]["assistant_text"] == "The Graph change was saved."


def test_completed_turn_retry_after_world_switch_returns_original_receipt(
    application_state_dsn: str,
) -> None:
    service = AgentConversationService()
    world_id = "world-retry-after-switch"
    first = _new_conversation(service, world_id)
    key = uuid4()
    original = _submission(world_id, first.conversation_id, key)
    accepted = service.accept_turn(original)
    running = service.begin_turn(
        world_id, first.conversation_id, accepted.turn_id, expected_revision=accepted.revision
    )
    completed = service.complete_turn(
        TurnResult(
            world_id=world_id,
            conversation_id=first.conversation_id,
            turn_id=accepted.turn_id,
            expected_revision=running.revision,
            assistant_text="The details were applied.",
        )
    )

    later = _new_conversation(service, world_id)
    later_before = service.get_active_conversation(world_id)
    assert later_before is not None and later_before.conversation_id == later.conversation_id

    retry = _submission(
        world_id,
        later.conversation_id,
        key,
        expected_revision=later_before.revision,
    )
    replayed = service.accept_turn(retry)

    assert replayed == completed
    assert replayed.conversation_id == first.conversation_id
    assert replayed.status == "completed"
    assert service.get_active_conversation(world_id) == later_before
    assert service.list_turns(world_id, later.conversation_id) == []

    changed_message = "A different submission."
    with pytest.raises(ApplicationStateConflictError, match="different submitted intent"):
        service.accept_turn(
            retry.model_copy(
                update={
                    "user_text": changed_message,
                    "submitted_intent_v1": retry.submitted_intent_v1.model_copy(
                        update={"message": changed_message}
                    ),
                }
            )
        )
    changed_plan_basis = retry.submitted_intent_v1.primary_work.model_copy(
        update={
            "expected_revision_n": retry.submitted_intent_v1.primary_work.expected_revision_n
            + 1,
            "expected_content_sha256": "b" * 64,
        }
    )
    changed_plan_intent = retry.submitted_intent_v1.model_copy(
        update={"primary_work": changed_plan_basis}
    )
    with pytest.raises(ApplicationStateConflictError, match="different submitted intent"):
        service.accept_turn(
            retry.model_copy(update={"submitted_intent_v1": changed_plan_intent})
        )
    assert service.accept_turn(
        retry.model_copy(update={"provenance": _provenance(world_id, work_revision="work-4")})
    ) == completed


def test_same_turn_key_is_independent_across_worlds(application_state_dsn: str) -> None:
    service = AgentConversationService()
    key = uuid4()
    first_world = "world-key-scope-one"
    second_world = "world-key-scope-two"
    first_conversation = _new_conversation(service, first_world)
    second_conversation = _new_conversation(service, second_world)

    first = service.accept_turn(
        _submission(first_world, first_conversation.conversation_id, key)
    )
    second = service.accept_turn(
        _submission(second_world, second_conversation.conversation_id, key)
    )

    assert first.turn_id != second.turn_id
    assert first.world_id == first_world
    assert second.world_id == second_world


def test_retry_racing_world_pointer_switch_has_one_receipt(application_state_dsn: str) -> None:
    service = AgentConversationService()
    world_id = "world-retry-switch-race"
    first = _new_conversation(service, world_id)
    key = uuid4()
    original = _submission(world_id, first.conversation_id, key)
    accepted = service.accept_turn(original)
    running = service.begin_turn(
        world_id, first.conversation_id, accepted.turn_id, expected_revision=accepted.revision
    )
    service.complete_turn(
        TurnResult(
            world_id=world_id,
            conversation_id=first.conversation_id,
            turn_id=accepted.turn_id,
            expected_revision=running.revision,
            assistant_text="Recorded before the race.",
        )
    )
    pointer = service.get_world_pointer(world_id)
    switch = ConversationCommand(
        world_id=world_id,
        command_id=uuid4(),
        expected_pointer_revision=pointer.revision,
        expected_active_conversation_id=pointer.active_conversation_id,
    )
    barrier = Barrier(2)

    def retry():
        barrier.wait()
        return AgentConversationService().accept_turn(original)

    def switch_pointer():
        barrier.wait()
        return AgentConversationService().new_conversation(switch)

    with ThreadPoolExecutor(max_workers=2) as pool:
        retry_future = pool.submit(retry)
        switch_future = pool.submit(switch_pointer)
        retried, later = retry_future.result(), switch_future.result()

    assert retried.turn_id == accepted.turn_id
    assert later.conversation_id != first.conversation_id
    assert service.get_active_conversation(world_id).conversation_id == later.conversation_id
    assert service.list_turns(world_id, later.conversation_id) == []


def _insert_v10_turns(
    dsn: str,
    *,
    world_id: str,
    keys: list[UUID],
    user_texts: list[str],
) -> list[tuple[UUID, UUID]]:
    now_sql = "CURRENT_TIMESTAMP"
    rows: list[tuple[UUID, UUID]] = []
    with psycopg.connect(dsn) as conn:
        for index, (key, user_text) in enumerate(zip(keys, user_texts, strict=True)):
            conversation_id = uuid4()
            turn_id = uuid4()
            rows.append((conversation_id, turn_id))
            conn.execute(
                f"""
                INSERT INTO agent.conversation (
                    conversation_id, world_id, status, revision, next_turn_sequence,
                    created_at, updated_at, archived_at
                ) VALUES (%s, %s, 'archived', 1, 2, {now_sql}, {now_sql}, {now_sql})
                """,
                (conversation_id, world_id),
            )
            conn.execute(
                f"""
                INSERT INTO agent.turn (
                    turn_id, conversation_id, world_id, idempotency_key, sequence,
                    revision, status, request_fingerprint, user_text, assistant_text,
                    failure_code, surface_resolution, surface_id, attempt, accepted_at,
                    completed_at, updated_at
                ) VALUES (%s, %s, %s, %s, 1, 1, 'interrupted', %s, %s, NULL,
                          'legacy_unanswered', 'resolved', 'plan', 0,
                          {now_sql}, {now_sql}, {now_sql})
                """,
                (turn_id, conversation_id, world_id, key, "b" * 64, user_text),
            )
            conn.execute(
                """
                INSERT INTO agent.turn_reference (
                    turn_id, reference_role, ordinal, resolution, kind, object_id,
                    revision, content_sha256
                ) VALUES
                    (%s, 'primary', 0, 'resolved', 'plan', 'plan:main', 'work-revision-3', NULL),
                    (%s, 'supporting', 0, 'resolved', 'source_artifact', 'source:7', 'source-revision-2', %s),
                    (%s, 'selected', 0, 'absent', NULL, NULL, NULL, NULL)
                """,
                (turn_id, turn_id, "a" * 64, turn_id),
            )
    return rows


def test_0011_backfills_stable_fingerprints_for_existing_turns(
    application_state_dsn: str,
) -> None:
    command.downgrade(alembic_config(), "20261001_0010")
    key = uuid4()
    world_id = "world-fingerprint-backfill"
    _insert_v10_turns(
        application_state_dsn,
        world_id=world_id,
        keys=[key],
        user_texts=["Keep the historical receipt."],
    )

    command.upgrade(alembic_config(), "head")

    expected = turn_idempotency_fingerprint(
        world_id,
        "Keep the historical receipt.",
        _provenance(world_id),
    )
    with psycopg.connect(application_state_dsn) as conn:
        (stored,) = conn.execute(
            "SELECT idempotency_fingerprint FROM agent.turn WHERE world_id = %s AND idempotency_key = %s",
            (world_id, key),
        ).fetchone()
    assert stored == expected
    assert _current_and_head(application_state_dsn) == ("20261008_0019", "20261008_0019")


def test_0011_fails_closed_on_legacy_duplicate_world_keys(
    application_state_dsn: str,
) -> None:
    command.downgrade(alembic_config(), "20261001_0010")
    key = uuid4()
    _insert_v10_turns(
        application_state_dsn,
        world_id="world-legacy-key-collision",
        keys=[key, key],
        user_texts=["First receipt.", "Second receipt."],
    )

    with pytest.raises(RuntimeError, match="existing duplicate"):
        command.upgrade(alembic_config(), "head")

    assert _current_and_head(application_state_dsn) == ("20261001_0010", "20261008_0019")
    with psycopg.connect(application_state_dsn) as conn:
        columns = conn.execute(
            """
            SELECT count(*) FROM information_schema.columns
            WHERE table_schema = 'agent' AND table_name = 'turn'
              AND column_name = 'idempotency_fingerprint'
            """
        ).fetchone()[0]
        assert columns == 0
        assert conn.execute(
            "SELECT count(*) FROM agent.turn WHERE world_id = %s AND idempotency_key = %s",
            ("world-legacy-key-collision", key),
        ).fetchone()[0] == 2


def test_continuation_fences_racing_observers_and_retired_worker(application_state_dsn):
    from application_state.agent_conversation.service import TurnContinuation
    from application_state.agent_conversation.types import world_turn_key

    service = AgentConversationService()
    world = "graph-claim-race"
    cid = _new_conversation(service, world).conversation_id
    key = world_turn_key(world, "original")
    submission = _submission(
        world, cid, key, provenance=_provenance(world).model_copy(update={"direct_graph_write": True}),
    ).model_copy(update={"client_turn_id": "original"})
    accepted = service.accept_turn(submission)
    original = service.begin_turn(world, cid, accepted.turn_id, expected_revision=accepted.revision)
    fence = TurnContinuation(cid, original.turn_id, original.revision, "original")
    scoped = service.for_continuation(fence)
    with pytest.raises(ApplicationStateConflictError):
        scoped.reconcile_turn(world, key, submission.submitted_intent_v1)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp() WHERE turn_id=%s", (original.turn_id,))
    from application_state.errors import ApplicationStateUnavailableError

    with psycopg.connect(application_state_dsn) as peer:
        peer.execute("SELECT 1 FROM agent.conversation WHERE conversation_id=%s FOR UPDATE", (cid,))
        with pytest.raises(ApplicationStateUnavailableError):
            scoped.claim_turn(world, cid, original.turn_id, expected_revision=original.revision)
    barrier = Barrier(2)

    def claim():
        assert scoped.reconcile_turn(world, key, submission.submitted_intent_v1).revision == original.revision
        barrier.wait(timeout=5)
        return scoped.claim_turn(world, cid, original.turn_id, expected_revision=original.revision)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [f.result() for f in [pool.submit(claim), pool.submit(claim)]]
    assert sorted(o.disposition for o in outcomes) == ["claimed", "pending"]
    winner, = [o.turn for o in outcomes if o.disposition == "claimed"]
    result = TurnResult(world_id=world, conversation_id=cid, turn_id=original.turn_id,
                        expected_revision=original.revision, assistant_text="Saved.",
                        graph_write_receipt=ConversationGraphWriteReceipt(node_id="entity:one", assertion_id="assertion:one"))
    with pytest.raises(ApplicationStateConflictError):
        service.complete_turn(result)
    scoped.complete_turn(result.model_copy(update={"expected_revision": winner.revision}))
    saved, = service.list_turns(world, cid)
    assert saved.graph_write_receipt == result.graph_write_receipt
