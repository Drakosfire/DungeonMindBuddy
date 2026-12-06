"""Actual shared Plan claim → TypeSafe SDK → protected selection; no network."""

import asyncio
from datetime import UTC, datetime
from hashlib import sha256
import json
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx2
import pytest
from generationengine import GenerationClient
from generationengine.decision_dispatch import DecisionDispatchGate
from generationengine.providers.typesafe_decision import TypeSafeDecisionProvider

from application_state.agent_conversation import AgentConversationService
from application_state.agent_conversation import types as t
from application_state.agent_conversation.context_trace import (
    TraceContextSnapshot,
    TraceContextMaterial,
)
from application_state.agent_conversation.jev_retrieval_contract import (
    PlanSourceRetrievalDecisionInputV1,
    prepare_decision,
    decode_selection,
)
from application_state.agent_conversation.plan_authoring import (
    prepare_requested_work_decision,
    decode_requested_work_decision,
)
from application_state.agent_conversation.plan_placement import (
    PlanRequestedWorkInputV3,
    work_choice,
)
from application_state.agent_conversation.plan_jev_decision import (
    scope_digest,
    _source_pins,
)
from application_state.errors import (
    ApplicationStateIntegrityError,
    ApplicationStateValidationError,
    ApplicationStateConflictError,
)
from tests.application_state.test_agent_conversation_postgres import _new
from tests.test_surface_native_context import provenance_for, seal
from tests.test_surface_native_execution import component, execution
from tests.test_surface_native_writer import published_lane as published_lane  # noqa: F401


def digest(raw):
    return sha256(raw.encode()).hexdigest()


def test_plan_session_storage_image_covers_root_and_locked_provenance(application_state_dsn):
    import psycopg
    from application_state.agent_conversation import repository as repo

    case = sdk_case(application_state_dsn, native='current')
    turn = case.turn
    with psycopg.connect(application_state_dsn) as conn:
        before = repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id)
        inline = repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id, execution_digest=False)
        assert dict(before[0])["graph_context_execution"] == sha256(
            dict(inline[0])["graph_context_execution"]
        ).digest()
        columns = {row[0] for row in conn.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema='agent' AND table_name='turn'")}
        assert {name for name, _ in before[0]} == columns
        assert before == repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id)
        with psycopg.connect(application_state_dsn) as competing:
            competing.execute("SET LOCAL lock_timeout='30ms'")
            with pytest.raises(psycopg.errors.LockNotAvailable):
                competing.execute("UPDATE agent.turn_reference SET ordinal=ordinal "
                                  "WHERE turn_id=%s", (turn.turn_id,))
            competing.rollback()
        for statement in (
            "UPDATE agent.turn SET request_fingerprint=repeat('f',64) WHERE turn_id=%s",
            "UPDATE agent.turn SET graph_context_execution=jsonb_set("
            "graph_context_execution, '{events,0,sequence}', '0.0'::jsonb) WHERE turn_id=%s",
            "UPDATE agent.turn_reference SET content_sha256=repeat('f',64) "
            "WHERE turn_id=%s AND reference_role='primary'",
        ):
            with conn.transaction(force_rollback=True):
                assert conn.execute(statement, (turn.turn_id,)).rowcount
                changed = repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id)
                assert changed != before
                assert dict(changed[0])['revision'] == turn.revision
            assert repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id) == before
        execution = turn.graph_context_execution
        count = len(execution.events)
        event = execution.events[-1].model_copy(update={"sequence": count})
        candidate = execution.model_copy(update={"events": [*execution.events, event]})
        append_fields = dict(world_id=turn.world_id, turn_id=turn.turn_id,
            before=before, execution=candidate, prior_count=count)
        with pytest.raises(ApplicationStateIntegrityError, match='differs from its checkpoint'):
            repo._append_plan_session_events(conn, **append_fields)
        with conn.transaction(force_rollback=True):
            checkpoint = repo._append_plan_session_events(conn, **append_fields, start_checkpoint=True)
            assert checkpoint.base_count == count
            acknowledged = checkpoint.storage
            assert dict(acknowledged[0])['revision'] == turn.revision + 1
            assert repo._read_plan_checkpoint(conn, turn.turn_id, turn.revision + 1, turn.attempt) == (
                candidate.model_dump(mode="json", by_alias=True)
            )
        assert repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id) == before
        assert repo._activate_plan_checkpoint(conn, turn) == count
        with conn.transaction(force_rollback=True):
            conn.execute("UPDATE agent.plan_execution_checkpoint SET revision = revision + 1 WHERE turn_id = %s",
                         (turn.turn_id,))
            with pytest.raises(ApplicationStateIntegrityError, match='differs from its checkpoint'):
                repo._append_plan_session_events(conn, **append_fields, start_checkpoint=True)
            assert repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id) == before
        with conn.transaction(force_rollback=True):
            acknowledged = repo._append_plan_session_events(conn, **append_fields).storage
            assert dict(acknowledged[0])['revision'] == turn.revision + 1
            assert dict(acknowledged[0])['graph_context_execution'] == dict(before[0])['graph_context_execution']
            assert acknowledged[1:] == before[1:]
            assert repo.update_graph_execution(conn, world_id=turn.world_id, turn_id=turn.turn_id,
                expected_revision=turn.revision + 1, execution=candidate) is None
            for change in (
                "UPDATE agent.plan_execution_event SET payload=payload WHERE turn_id=%s",
                "DELETE FROM agent.plan_execution_event WHERE turn_id=%s",
            ):
                with pytest.raises(psycopg.errors.CheckViolation), conn.transaction():
                    conn.execute(change, (turn.turn_id,))
            assert repo._read_plan_checkpoint(conn, turn.turn_id, turn.revision + 1, turn.attempt) == (
                candidate.model_dump(mode="json", by_alias=True)
            )
        assert repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id) == before
        assert repo._read_plan_checkpoint(conn, turn.turn_id, turn.revision, turn.attempt) == (
            execution.model_dump(mode="json", by_alias=True)
        )
        guarded = repo.capture_retrieval_checkpoint(conn, turn)
        assert guarded is not None
        repo.guard_retrieval_checkpoint(conn, turn, guarded)
        with conn.transaction(force_rollback=True):
            conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 second' WHERE turn_id=%s",
                         (turn.turn_id,))
            expired = repo.capture_retrieval_checkpoint(conn, turn)
            assert expired is not None
            assert repo._append_plan_session_events(
                conn, **(append_fields | {'before': expired.storage}), guarded_image=expired,
            ) is None
            assert repo._read_plan_checkpoint(conn, turn.turn_id, turn.revision, turn.attempt) == (
                execution.model_dump(mode="json", by_alias=True)
            )
        with conn.transaction(force_rollback=True):
            advanced = repo._append_plan_session_events(
                conn, **(append_fields | {'before': guarded.storage}), guarded_image=guarded,
            )
            assert advanced is not None and advanced.marker_version != guarded.marker_version
            assert repo._read_plan_checkpoint(conn, turn.turn_id, turn.revision + 1, turn.attempt) == (
                candidate.model_dump(mode="json", by_alias=True)
            )
        with conn.transaction(force_rollback=True):
            conn.execute("UPDATE agent.plan_execution_checkpoint SET event_count=event_count WHERE turn_id=%s",
                         (turn.turn_id,))
            changed = repo.capture_retrieval_checkpoint(conn, turn)
            assert changed is not None and changed.marker_version != guarded.marker_version
            with pytest.raises(ApplicationStateIntegrityError, match='checkpoint differs from its SQL acknowledgement'):
                with conn.transaction():
                    repo._append_plan_session_events(
                        conn, **(append_fields | {'before': guarded.storage}), guarded_image=guarded,
                    )
            assert repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id) == before
            assert repo._read_plan_checkpoint(conn, turn.turn_id, turn.revision, turn.attempt) == (
                execution.model_dump(mode="json", by_alias=True)
            )
        with conn.transaction(force_rollback=True):
            conn.execute("CREATE FUNCTION pg_temp.change_session_write_time() RETURNS trigger "
                         "LANGUAGE plpgsql AS $$ BEGIN NEW.updated_at := OLD.updated_at; "
                         "RETURN NEW; END $$")
            conn.execute("CREATE TRIGGER change_session_write_time BEFORE UPDATE ON agent.turn "
                         "FOR EACH ROW EXECUTE FUNCTION pg_temp.change_session_write_time()")
            with pytest.raises(ApplicationStateIntegrityError, match='acknowledgement changed its root write'):
                with conn.transaction():
                    repo._append_plan_session_events(
                        conn, **(append_fields | {'before': guarded.storage}), guarded_image=guarded,
                    )
            assert repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id) == before
            assert repo._read_plan_checkpoint(conn, turn.turn_id, turn.revision, turn.attempt) == (
                execution.model_dump(mode="json", by_alias=True)
            )
        assert before[2] is None
        # Exercise the byte-exact storage image of a Rules child without
        # invoking the separate typed Rules admission owner in this test.
        insert_rules = """INSERT INTO agent.turn_rules_execution(turn_id,product_attempt,revision,payload)
            SELECT turn_id,attempt,1,jsonb_build_object(
                'schema','dmb_rules_execution_v1','state','active','events','[]'::jsonb,
                'supports','{}'::jsonb,'budget_use','{}'::jsonb,
                'scope',jsonb_build_object('turn_id',turn_id,'product_attempt',attempt))
            FROM agent.turn WHERE turn_id="""
        with conn.transaction(force_rollback=True):
            conn.execute(insert_rules + '%s', (turn.turn_id,))
            with_rules = repo.capture_retrieval_checkpoint(conn, turn)
            assert with_rules is not None and with_rules.storage[2] is not None
            advanced = repo._append_plan_session_events(
                conn, **(append_fields | {'before': with_rules.storage}), guarded_image=with_rules,
            )
            assert advanced is not None and advanced.storage[2] == with_rules.storage[2]
        for change_after_write in (
            "UPDATE agent.turn SET updated_at=OLD.updated_at WHERE turn_id=NEW.turn_id",
            "UPDATE agent.turn_reference SET content_sha256=repeat('f',64) "
            "WHERE turn_id=NEW.turn_id AND reference_role='primary'",
            insert_rules + "NEW.turn_id",
        ):
            with conn.transaction(force_rollback=True):
                conn.execute("CREATE FUNCTION pg_temp.change_session_after_write() RETURNS trigger "
                             f"LANGUAGE plpgsql AS $$ BEGIN {change_after_write}; RETURN NULL; END $$")
                conn.execute("CREATE TRIGGER change_session_after_write AFTER UPDATE ON agent.turn "
                             "FOR EACH ROW WHEN (OLD.revision IS DISTINCT FROM NEW.revision) "
                             "EXECUTE FUNCTION pg_temp.change_session_after_write()")
                with pytest.raises(ApplicationStateIntegrityError, match='acknowledgement changed its locked storage image'):
                    with conn.transaction():
                        repo._append_plan_session_events(
                            conn, **(append_fields | {'before': guarded.storage}), guarded_image=guarded,
                        )
                assert repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id) == before
                assert repo._read_plan_checkpoint(conn, turn.turn_id, turn.revision, turn.attempt) == (
                    execution.model_dump(mode="json", by_alias=True)
                )
        with conn.transaction(force_rollback=True):
            conn.execute("CREATE FUNCTION pg_temp.change_session_ack() RETURNS trigger "
                         "LANGUAGE plpgsql AS $$ BEGIN NEW.request_fingerprint := repeat('f',64); "
                         "RETURN NEW; END $$")
            conn.execute("CREATE TRIGGER change_session_ack BEFORE UPDATE ON agent.turn "
                         "FOR EACH ROW EXECUTE FUNCTION pg_temp.change_session_ack()")
            with pytest.raises(ApplicationStateIntegrityError, match='acknowledgement changed'):
                repo._append_plan_session_events(conn, **append_fields)
        assert repo._lock_plan_session_image(conn, turn.world_id, turn.turn_id) == before
        conn.rollback()


def test_readonly_session_commits_detached_views_and_finishes_through_real_codec(application_state_dsn, monkeypatch):
    from application_state.agent_conversation.native_plan_session import NativePlanSession, PlanSessionCommand, eligible

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    assert eligible(case.turn)
    session = NativePlanSession(case.turn)
    accounting = t.validate_provider_envelope_accounting
    checked = []
    copied = []
    copy_turn = t.Turn.__deepcopy__

    def record_accounting(assembled, prefix, event):
        checked.append(event.event_id)
        return accounting(assembled, prefix, event)

    def record_copy(turn, *args, **kwargs):
        copied.append(turn.revision)
        return copy_turn(turn, *args, **kwargs)

    monkeypatch.setattr(t, 'validate_provider_envelope_accounting', record_accounting)
    monkeypatch.setattr(t.Turn, '__deepcopy__', record_copy)
    old_receipt, old_execution = case.turn.graph_context_receipt, case.turn.graph_context_execution
    assert session.matches_verified_execution(old_receipt, old_execution)
    step = case.steps[-1]
    updated, fresh = session.execute(PlanSessionCommand.SELECTION,
        expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
        selection=step.selection, producer_proof=step.proof)
    assert fresh
    assert checked == []
    assert copied == []
    revision = updated.revision
    receipt, execution = updated.graph_context_receipt, updated.graph_context_execution
    assert session.matches_verified_execution(receipt, execution)
    assert not session.matches_verified_execution(old_receipt, old_execution)
    assert not session.matches_verified_execution(receipt.model_copy(update={'context_receipt_sha256': '0' * 64}), execution)
    # This event also appears in the newly published view. A mutation through
    # the older orchestration view must never change the private prefix.
    original_id = old_execution.events[0].event_id
    old_execution.events[0].event_id = uuid4()
    assert not session.matches_verified_execution(receipt, execution)
    updated.graph_context_execution.events.clear()
    assert not session.matches_verified_execution(receipt, execution)
    updated.user_text = 'changed public export'
    replay, fresh = session.execute(PlanSessionCommand.SELECTION,
        expected_revision=revision, expected_attempt=case.turn.attempt,
        selection=step.selection, producer_proof=step.proof)
    assert not fresh and replay.graph_context_execution.events
    assert replay.graph_context_execution.events[0].event_id == original_id
    assert replay.user_text == case.turn.user_text
    assert checked == []
    assert copied == [revision]
    final = session.finish()
    assert checked
    assert final == case.service.inspect_turn(world_id=final.world_id, turn_id=final.turn_id)
    assert final == replay
    assert not session.matches_verified_execution(final.graph_context_receipt, final.graph_context_execution)
    with pytest.raises(ApplicationStateConflictError, match='sealed'):
        session.execute(PlanSessionCommand.SELECTION, expected_revision=revision,
            expected_attempt=final.attempt, selection=step.selection, producer_proof=step.proof)


def test_plan_session_rechecks_transaction_authorization_before_append(application_state_dsn):
    from application_state.agent_conversation.native_plan_session import NativePlanSession, PlanSessionCommand

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    allowed = True

    def authorize(_conn, *, read_only):
        assert not read_only
        if not allowed:
            raise ApplicationStateConflictError('guest session expired')

    session = NativePlanSession(case.turn, authorize_transaction=authorize)
    allowed = False
    step = case.steps[-1]
    with pytest.raises(ApplicationStateConflictError, match='guest session expired'):
        session.execute(PlanSessionCommand.SELECTION,
            expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
            selection=step.selection, producer_proof=step.proof)
    stored = case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id)
    assert stored.revision == case.turn.revision


def test_plan_session_rolls_back_append_when_storage_limit_rejects(application_state_dsn):
    from application_state.agent_conversation.native_plan_session import NativePlanSession, PlanSessionCommand

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    allowed = True
    def validate(_conn):
        if not allowed:
            raise ApplicationStateConflictError('guest storage limit')
    session = NativePlanSession(case.turn, validate_transaction=validate)
    allowed = False
    step = case.steps[-1]
    with pytest.raises(ApplicationStateConflictError, match='guest storage limit'):
        session.execute(PlanSessionCommand.SELECTION, expected_revision=case.turn.revision,
            expected_attempt=case.turn.attempt, selection=step.selection, producer_proof=step.proof)
    stored = case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id)
    assert stored.revision == case.turn.revision
    with pytest.raises(ApplicationStateConflictError, match='sealed'):
        session.execute(PlanSessionCommand.SELECTION, expected_revision=case.turn.revision,
            expected_attempt=case.turn.attempt, selection=step.selection, producer_proof=step.proof)


def test_guest_byte_limit_counts_and_rolls_back_split_plan_events(application_state_dsn, monkeypatch):
    from types import SimpleNamespace
    from application_state.unit_of_work import unit_of_work
    from application_state.agent_conversation.native_plan_session import NativePlanSession, PlanSessionCommand
    from apps.live_control_server.services import guest_build_access

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    world = case.turn.world_id
    request = SimpleNamespace(state=SimpleNamespace(guest_build_world=world))
    def validate(conn):
        guest_build_access.guest_conversation_bytes(request, conn, world)
    session = NativePlanSession(case.turn, validate_transaction=validate)
    with unit_of_work() as conn:
        before = guest_build_access.guest_conversation_bytes(request, conn, world)
        initial = conn.execute('SELECT count(*) FROM agent.plan_execution_event WHERE turn_id=%s', (case.turn.turn_id,)).fetchone()[0]
    monkeypatch.setattr(guest_build_access, 'MAX_GUEST_CONVERSATION_BYTES', before)
    step = case.steps[-1]
    with pytest.raises(ApplicationStateConflictError, match='storage limit'):
        session.execute(PlanSessionCommand.SELECTION, expected_revision=case.turn.revision,
            expected_attempt=case.turn.attempt, selection=step.selection, producer_proof=step.proof)
    with unit_of_work() as conn:
        assert conn.execute('SELECT count(*) FROM agent.plan_execution_event WHERE turn_id=%s', (case.turn.turn_id,)).fetchone()[0] == initial
    assert case.service.inspect_turn(world_id=world, turn_id=case.turn.turn_id).revision == case.turn.revision


def test_locked_plan_waiter_reconstructs_suffix_committed_while_waiting(application_state_dsn):
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic, sleep

    import psycopg
    from psycopg.types.json import Jsonb

    from application_state.agent_conversation import repository as repo

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    turn = case.turn
    execution = turn.graph_context_execution
    event = execution.events[-1]
    base = execution.model_dump(mode='json', by_alias=True)
    base['events'].pop()

    def read(waiter):
        return repo.lock_turn(waiter, turn.world_id, turn.turn_id)

    with ThreadPoolExecutor(max_workers=1) as worker:
        with (
            psycopg.connect(application_state_dsn) as writer,
            psycopg.connect(application_state_dsn) as waiter,
        ):
            writer.execute(
                'UPDATE agent.turn SET revision=revision+1, graph_context_execution=%s WHERE turn_id=%s',
                (Jsonb(base), turn.turn_id),
            )
            writer.execute(
                'INSERT INTO agent.plan_execution_checkpoint '
                '(turn_id, revision, attempt, base_count, event_count) VALUES (%s,%s,%s,%s,%s)',
                (turn.turn_id, turn.revision + 1, turn.attempt, event.sequence, event.sequence + 1),
            )
            writer.execute(
                'INSERT INTO agent.plan_execution_event (turn_id, sequence, payload) VALUES (%s,%s,%s)',
                (turn.turn_id, event.sequence, Jsonb(event.model_dump(mode='json', by_alias=True))),
            )
            waiting = worker.submit(read, waiter)
            try:
                deadline = monotonic() + 5
                while monotonic() < deadline:
                    blockers = writer.execute(
                        'SELECT pg_blocking_pids(%s)', (waiter.info.backend_pid,),
                    ).fetchone()[0]
                    if writer.info.backend_pid in blockers:
                        break
                    sleep(0.01)
                else:
                    pytest.fail('Reader did not wait on the Plan root lock')
            finally:
                writer.commit()
            locked = waiting.result(timeout=5)
            assert locked.revision == turn.revision + 1
            assert locked.graph_context_execution == execution


@pytest.mark.parametrize('project_outcomes', [False, True])
def test_runtime_fence_activates_session_for_current_plan_and_preserves_renewal(
    application_state_dsn, project_outcomes, monkeypatch,
):
    from contextlib import ExitStack
    from apps.live_control_server.services.agent_turn_service import _ClaimFence

    with ExitStack() as cleanup:
        def make_fence(service, turn):
            fence = _ClaimFence(service, turn)
            cleanup.callback(fence.stop)
            return fence
        def assert_refused_outcomes(case, outcome):
            from contextlib import contextmanager
            from application_state.agent_conversation import service as service_owner
            from application_state.agent_conversation.native_plan_session import NativePlanSession

            before = case.turn
            fields = dict(expected_revision=before.revision, expected_attempt=before.attempt, outcome=outcome)
            stale = NativePlanSession(before)
            with pytest.raises(ApplicationStateConflictError, match='claim fence'):
                stale.record_provider_outcome(**(fields | {'expected_revision': before.revision - 1}))

            original = service_owner.unit_of_work

            @contextmanager
            def rollback(dsn):
                with original(dsn) as conn:
                    yield conn
                    raise RuntimeError('provider outcome rollback')

            session = NativePlanSession(before)
            with monkeypatch.context() as patch:
                patch.setattr(service_owner, 'unit_of_work', rollback)
                with pytest.raises(RuntimeError, match='provider outcome rollback'):
                    session.record_provider_outcome(**fields)
            with pytest.raises(ApplicationStateConflictError, match='sealed'):
                session.record_provider_outcome(**fields)
            assert AgentConversationService().inspect_turn(
                world_id=before.world_id, turn_id=before.turn_id,
            ) == before

        case = sdk_case(application_state_dsn, native='current', readonly_session=True,
            fence_factory=make_fence, project_outcomes=project_outcomes,
            before_projected_outcome=assert_refused_outcomes if project_outcomes else None)
        assert case.fence.renewer._session is not None
        assert append(case)
        assert not append(case)
        with case.fence.renewer._lock:
            renewed = case.fence.renewer._session.renew(
                expected_revision=case.turn.revision, lease_seconds=120)
            case.fence.renewer._turn = renewed
        assert renewed.revision == case.turn.revision + 1
        final, error = case.fence.stop()
        assert error is None and case.fence.renewer._session is None
        assert final == case.service.inspect_turn(world_id=final.world_id, turn_id=final.turn_id)


@pytest.mark.parametrize('failure', ['append', 'expiry'])
def test_plan_selection_rolls_back_the_session_checkpoint_before_publication(application_state_dsn, monkeypatch, failure):
    import psycopg
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.native_execution import NATIVE_PLAN_WORK_SELECTION_TYPES
    from apps.live_control_server.services.agent_turn_service import _ClaimFence

    fences = []
    saved = []
    append = repository._append_plan_session_events
    lock_checkpoint = repository._lock_plan_checkpoint

    def fence_factory(service, turn):
        fence = _ClaimFence(service, turn)
        fences.append(fence)
        return fence

    def interrupted_append(conn, **fields):
        checkpoint = append(conn, **fields)
        selection = fields['execution'].events[-1]
        if fields.get('start_checkpoint') and type(selection) in NATIVE_PLAN_WORK_SELECTION_TYPES:
            assert checkpoint is not None
            saved.append(selection)
            raise RuntimeError('interrupt Plan selection before commit')
        return checkpoint

    def expire_after_checkpoint(conn, turn_id, revision, attempt, count, *, start=False):
        checkpoint = lock_checkpoint(conn, turn_id, revision, attempt, count, start=start)
        if start:
            saved.append(turn_id)
            conn.execute(
                "UPDATE agent.turn SET claim_expires_at=clock_timestamp() - interval '1 second' WHERE turn_id=%s",
                (turn_id,),
            )
        return checkpoint

    if failure == 'append':
        monkeypatch.setattr(repository, '_append_plan_session_events', interrupted_append)
        expected = pytest.raises(RuntimeError, match='interrupt Plan selection before commit')
    else:
        monkeypatch.setattr(repository, '_lock_plan_checkpoint', expire_after_checkpoint)
        expected = pytest.raises(ApplicationStateConflictError, match='lost its claim before checkpoint admission')
    try:
        with expected:
            sdk_case(application_state_dsn, native='current', readonly_session=True, fence_factory=fence_factory)
        [fence] = fences
        turn = fence.turn
        assert len(saved) == 1
        assert fence.renewer._session is None and fence._checkpoint_handoff.committed is None
        assert AgentConversationService().inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id) == turn
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute(
                'SELECT 1 FROM agent.plan_execution_checkpoint WHERE turn_id=%s', (turn.turn_id,),
            ).fetchone() is None
    finally:
        for fence in fences:
            fence.stop()


@pytest.mark.parametrize('phase', ['before_commit', 'after_commit'])
def test_session_commit_failure_seals_without_publishing_or_replaying(application_state_dsn, monkeypatch, phase):
    from contextlib import contextmanager
    from application_state.agent_conversation import service as service_owner
    from application_state.agent_conversation.native_plan_session import NativePlanSession, PlanSessionCommand

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    session = NativePlanSession(case.turn)
    original = service_owner.unit_of_work
    @contextmanager
    def broken_commit(dsn):
        with original(dsn) as conn:
            yield conn
            if phase == 'before_commit':
                raise RuntimeError('synthetic commit boundary failure')
        raise RuntimeError('synthetic commit boundary failure')
    step = case.steps[-1]
    fields = dict(expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
        selection=step.selection, producer_proof=step.proof)
    with monkeypatch.context() as patch:
        patch.setattr(service_owner, 'unit_of_work', broken_commit)
        with pytest.raises(RuntimeError, match='commit boundary failure'):
            session.execute(PlanSessionCommand.SELECTION, **fields)
    with pytest.raises(ApplicationStateConflictError, match='sealed'):
        session.execute(PlanSessionCommand.SELECTION, **fields)
    actual = case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id)
    assert actual.revision == case.turn.revision + (phase == 'after_commit')


def test_session_reuses_work_context_only_inside_guarded_read(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import native_context, native_execution
    from application_state.agent_conversation.native_plan_session import NativePlanSession, PlanSessionCommand
    from application_state.agent_conversation.native_retrieval import owner
    from application_state.errors import ApplicationStateValidationError

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    session = NativePlanSession(case.turn)
    validate_work = native_context.validate_work_context
    join_request = native_execution._join_request_identity
    verified_outside = []

    def check_work(*args, **kwargs):
        assert native_execution._locked_plan_read_turn.get() is None
        verified_outside.append(True)
        return validate_work(*args, **kwargs)

    def check_request(receipt, execution, turn):
        if native_execution._locked_plan_read_turn.get() is turn:
            raise ValueError('synthetic request binding rejection')
        return join_request(receipt, execution, turn)

    monkeypatch.setattr(native_context, 'validate_work_context', check_work)
    monkeypatch.setattr(native_execution, '_join_request_identity', check_request)
    with pytest.raises(ApplicationStateValidationError, match='request binding rejection'):
        session.execute(PlanSessionCommand.RECORD_GRANT, event_id=uuid4(),
            record_kind='statement', record_ids=('invalid',), expected_revision=case.turn.revision,
            expected_attempt=case.turn.attempt)
    assert native_execution._locked_plan_read_turn.get() is None
    owner(case.turn)
    assert verified_outside
    actual = case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id)
    assert actual.revision == case.turn.revision
    assert actual.graph_context_execution == case.turn.graph_context_execution


def test_session_refuses_unchanged_revision_storage_corruption(application_state_dsn):
    import psycopg
    from application_state.errors import ApplicationStateIntegrityError
    from application_state.agent_conversation.native_plan_session import NativePlanSession, PlanSessionCommand

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    session = NativePlanSession(case.turn)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("UPDATE agent.turn SET request_fingerprint=repeat('f',64) WHERE turn_id=%s", (case.turn.turn_id,))
    step = case.steps[-1]
    with pytest.raises(ApplicationStateIntegrityError, match='current locked storage'):
        session.execute(PlanSessionCommand.SELECTION, expected_revision=case.turn.revision,
            expected_attempt=case.turn.attempt, selection=step.selection, producer_proof=step.proof)
    with pytest.raises(ApplicationStateConflictError, match='sealed'):
        session.finish()


@pytest.mark.parametrize(('trigger_action', 'error'), [
    ("UPDATE agent.turn SET claim_expires_at=NEW.claim_expires_at+interval '1 hour' WHERE turn_id=NEW.turn_id",
     'renewal changed'),
    ("INSERT INTO agent.plan_execution_event(turn_id, sequence, payload) "
     "SELECT turn_id, event_count, jsonb_build_object('sequence', event_count) "
     "FROM agent.plan_execution_checkpoint WHERE turn_id=NEW.turn_id", 'current event checkpoint'),
], ids=['lease', 'suffix'])
def test_session_renewal_refuses_trigger_changes(application_state_dsn, trigger_action, error):
    import psycopg
    from application_state.errors import ApplicationStateIntegrityError
    from application_state.agent_conversation.native_plan_session import NativePlanSession

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    session = NativePlanSession(case.turn)
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute("CREATE FUNCTION agent.session_renewal_probe() RETURNS trigger LANGUAGE plpgsql AS $$ "
            f"BEGIN IF pg_trigger_depth()=1 THEN {trigger_action}; "
            "END IF; RETURN NEW; END $$")
        conn.execute("CREATE TRIGGER session_renewal_probe AFTER UPDATE ON agent.turn "
            "FOR EACH ROW EXECUTE FUNCTION agent.session_renewal_probe()")
    with pytest.raises(ApplicationStateIntegrityError, match=error):
        session.renew(expected_revision=case.turn.revision, lease_seconds=120)
    assert case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id) == case.turn
    with pytest.raises(ApplicationStateConflictError, match='sealed'):
        session.finish()


@pytest.mark.parametrize('forged_result', [False, True])
def test_session_rules_checkpoint_requires_exact_committed_child_result(application_state_dsn, forged_result):
    from application_state.errors import ApplicationStateIntegrityError
    from application_state.agent_conversation.native_plan_session import NativePlanSession, PlanSessionCommand
    from tests.application_state.test_plan_jev_decision_admission import rules_scope

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    session = NativePlanSession(case.turn)
    scope = rules_scope(case)
    retained = {}
    def begin():
        retained['record'] = case.service.begin_rules_execution(scope,
            expected_turn_revision=case.turn.revision)
        return 'ordinary Rules frame checkpoint'
    def expected():
        actual = retained['record']
        return actual.model_copy(update={'revision': actual.revision + 1}) if forged_result else actual
    if forged_result:
        with pytest.raises(ApplicationStateIntegrityError, match='committed owner result'):
            session.rules_checkpoint(begin, expected)
        with pytest.raises(ApplicationStateConflictError, match='sealed'):
            session.finish()
    else:
        assert session.rules_checkpoint(begin, expected) == 'ordinary Rules frame checkpoint'
        step = case.steps[-1]
        updated, fresh = session.execute(PlanSessionCommand.SELECTION,
            expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
            selection=step.selection, producer_proof=step.proof)
        assert fresh and session.finish() == updated
    # The Rules owner's successful commit is preserved even if checkpoint
    # verification fails; no unknown operation is silently replayed.
    assert case.service.begin_rules_execution(scope,
        expected_turn_revision=case.turn.revision + (not forged_result)) == retained['record']


def test_session_checkpoint_reentry_refuses_before_another_transaction(application_state_dsn):
    from application_state.agent_conversation.native_plan_session import NativePlanSession

    case = sdk_case(application_state_dsn, native='current', readonly_session=True)
    session = NativePlanSession(case.turn)
    with pytest.raises(ApplicationStateConflictError, match='reenter'):
        session.rules_checkpoint(session.finish, lambda: None)
    assert case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id) == case.turn
    with pytest.raises(ApplicationStateConflictError, match='sealed'):
        session.finish()


@pytest.mark.parametrize('command', ['missing_execution_method', 'inspect_turn'])
def test_runtime_refusal_aborts_session_before_dispatch(application_state_dsn, command):
    from contextlib import ExitStack
    from apps.live_control_server.services.agent_turn_service import _ClaimFence
    from application_state.errors import ApplicationStateError

    with ExitStack() as cleanup:
        def make_fence(service, turn):
            fence = _ClaimFence(service, turn)
            cleanup.callback(fence.stop)
            return fence
        case = sdk_case(application_state_dsn, native='current', readonly_session=True,
            fence_factory=make_fence)
        retained = case.fence.renewer._session
        with pytest.raises((ApplicationStateError, ValueError)):
            case.fence.commit(command)
        assert case.fence.renewer._session is None
        with pytest.raises(ApplicationStateConflictError, match='sealed'):
            retained.finish()
        assert case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id) == case.turn


def append(case, **updates):
    step = case.steps[-1]
    params = dict(
        expected_revision=case.turn.revision,
        expected_attempt=case.turn.attempt,
        selection=step.selection,
        producer_proof=step.proof,
    )
    method = (
        case.service.record_plan_requested_work_selection
        if step.semantic
        else case.service.record_plan_jev_retrieval_selection
    )
    if getattr(case, 'fence', None) is not None:
        assert not updates
        case.turn, fresh = case.fence.append(method.__name__, 'selection', step.selection,
            producer_proof=step.proof)
    else:
        case.turn, fresh = method(case.turn.world_id, case.turn.conversation_id,
            case.turn.turn_id, **(params | updates))
    return fresh


def sdk_case(
    dsn,
    *,
    unavailable=False,
    capture=True,
    unknown=False,
    acquisitions=(),
    context_record=None,
    context_window_limit=128000,
    question=None,
    native=False,
    include_final_decision=True,
    examined=None,
    readonly_session=False,
    fence_factory=None,
    project_outcomes=False,
    before_projected_outcome=None,
    post_read_plan=None,
    sent=None,
):
    context, ledger = (
        context_record
        if context_record is not None
        else component("plan", unavailable=unavailable)
    )
    if readonly_session:
        from application_state.agent_conversation.native_execution import NativePlanActionV2
        action = NativePlanActionV2.model_validate(ledger.policy.action.model_dump(by_alias=True)
            | {'action_version': 'plan_saved_authored_pages_v2', 'related_page_catalog': ()})
        ledger = execution(context.context_receipt_sha256, ledger.policy.model_copy(update={'action': action}))
    if question is not None:
        wire = context.model_dump(mode="json", by_alias=True)
        if "question" in wire["native_query"]:
            wire["native_query"]["question"] = question
        context = type(context).model_validate_json(json.dumps(seal(wire)))
        action = ledger.policy.action.model_copy(
            update={
                "intent": ledger.policy.action.intent.model_copy(
                    update={"message": question}
                )
            }
        )
        ledger = execution(
            context.context_receipt_sha256,
            ledger.policy.model_copy(
                update={
                    "action": action,
                    "native_query_sha256": t.canonical_sha256(context.native_query),
                }
            ),
        )
    case = SimpleNamespace(
        dsn=dsn, service=AgentConversationService(), sent=[] if sent is None else sent, steps=[], trace_id=uuid4()
    )
    for phase, semantic in enumerate((True, *([False] * (len(acquisitions) + int(include_final_decision))))):
        common = dict(
            request_id=uuid4(),
            parent_attempt_id=uuid4(),
            scope_sha256="0" * 64,
            question=ledger.policy.action.intent.message,
        )
        if semantic:
            from application_state.agent_conversation.plan_placement import PlanRequestedWorkInputV8
            parent = (PlanRequestedWorkInputV8 if readonly_session else PlanRequestedWorkInputV3)(
                **common,
                page_title="Synthetic Plan",
                target_available=False,
                target_capture_sha256=None,
                placement_catalog=None,
                original_capture=None,
                **({'authored_references': None} if readonly_session else {}),
            )
            prepare = prepare_requested_work_decision
        else:
            from application_state.agent_conversation.jev_retrieval_contract import NativeRetrievalDecisionInputV1, NativeRetrievalDecisionInputV2, NativePlanBatchDecisionInputV3
            parent = (NativePlanBatchDecisionInputV3 if post_read_plan is not None else NativeRetrievalDecisionInputV2 if native == 'current' else
                NativeRetrievalDecisionInputV1 if native else PlanSourceRetrievalDecisionInputV1)(
                **common,
                **_source_pins(case.turn.graph_context_receipt),
                candidates=tuple(acquisitions[phase - 1][0](case))
                if 0 < phase <= len(acquisitions)
                else (),
                examined_candidates=tuple(examined(case)) if examined is not None else (),
                allowed_operations=("select_candidates", "finish_retrieval"),
            )
            prepare = prepare_decision
        step = SimpleNamespace(parent=parent, semantic=semantic)

        async def authorize(prepared):
            from apps.live_control_server.services.agent_turn_service import (
                _json_node_count,
            )

            count = len(prepared.body) + 64 * (
                1 + _json_node_count(json.loads(prepared.body))
            )
            accounting = t.GraphExecutionAccountingV1(
                kind="conservative_upper_bound",
                estimator="utf8_json_bytes_plus_64_per_node_v1",
            )
            if semantic:
                # Freeze the actual SDK body BEFORE APP admission and claim.
                wire = context.model_dump(mode="json", by_alias=True)
                wire["assembled_input"].update(
                    assembled_input_sha256=prepared.body_sha256,
                    provider_envelope_input_tokens=count,
                    output_token_reserve=200,
                    context_window_limit=context_window_limit,
                    tokenizer_name=accounting.estimator,
                )
                admitted_context = type(context).model_validate_json(
                    json.dumps(seal(wire))
                )
                policy = ledger.policy.model_copy(
                    update={"provider_input_accounting": accounting}
                )
                admitted_execution = execution(
                    admitted_context.context_receipt_sha256, policy
                )
                intent = policy.action.intent
                provenance = provenance_for(admitted_context.work_context).model_copy(
                    update={"surface_instance_id": intent.surface_instance_id}
                )
                conversation = _new(case.service, intent.world_id)
                case.submission = t.TurnSubmission(
                    world_id=intent.world_id,
                    conversation_id=conversation.conversation_id,
                    idempotency_key=uuid4(),
                    expected_conversation_revision=1,
                    user_text=intent.message,
                    provenance=provenance,
                    submitted_intent_v2=intent,
                    graph_context_receipt=admitted_context,
                    graph_context_execution=admitted_execution,
                )
                accepted = case.service.accept_turn(case.submission)
                case.turn = case.service.claim_turn(
                    accepted.world_id,
                    accepted.conversation_id,
                    accepted.turn_id,
                    expected_revision=accepted.revision,
                ).turn
                if fence_factory is not None:
                    case.fence = fence_factory(case.service, case.turn)
                case.service.start_context_trace(
                    world_id=case.turn.world_id,
                    conversation_id=case.turn.conversation_id,
                    turn_id=case.turn.turn_id,
                    expected_revision=case.turn.revision,
                    attempt=case.turn.attempt,
                    trace_id=case.trace_id,
                    started_at=datetime.now(UTC),
                )
            step.parent = parent.model_copy(
                update={
                    "parent_attempt_id": UUID(prepared.attempt_id),
                    "scope_sha256": scope_digest(case.turn),
                }
            )
            from application_state.agent_conversation.native_retrieval import NativeRetrievalAuthorizedV1
            cls = (
                t.PlanRequestedWorkAuthorizedV2
                if semantic
                else NativeRetrievalAuthorizedV1 if native else t.PlanJevProviderAuthorizedV1
            )
            step.auth = cls(
                kind="plan_requested_work_authorized_v2"
                if semantic
                else "native_retrieval_authorized_v1" if native else "plan_jev_provider_authorized_v1",
                event_id=uuid4(),
                sequence=len(case.turn.graph_context_execution.events),
                provider_attempt_id=UUID(prepared.attempt_id),
                envelope_sha256=prepared.body_sha256,
                serializer_version="typesafe-sdk-json-v1",
                provider="typesafe",
                model="jev-1.14.0",
                api_mode="decision",
                tool_schema_sha256=digest("[]"),
                input_accounting_kind=accounting.kind,
                input_estimator=accounting.estimator,
                input_tokens=count,
                output_token_reserve=200,
                included_assertion_ids=[],
                included_relationship_ids=[],
                included_evidence_ref_ids=[],
                included_graph_event_ids=[],
                included_source_read_event_ids=[],
                decision_request_id=step.parent.request_id,
                parent_request_sha256=step.parent.digest,
            )
            step.proof = dict(
                parent_request_json=step.parent.model_dump_json(by_alias=True),
                request_json=prepared.body.decode(),
            )
            if getattr(case, 'fence', None) is not None:
                case.turn, fresh = case.fence.append('authorize_plan_jev_provider', 'authorization',
                    step.auth, producer_proof=step.proof)
            else:
                case.turn, fresh = case.service.authorize_plan_jev_provider(
                    case.turn.world_id, case.turn.conversation_id, case.turn.turn_id,
                    expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
                    authorization=step.auth, producer_proof=step.proof)
            assert fresh
            assert (
                AgentConversationService().inspect_turn(
                    world_id=case.turn.world_id, turn_id=case.turn.turn_id
                )
                == case.turn
            )
            return True

        async def record(event):
            if event.outcome == 'known_not_sent' and not any(
                    isinstance(e, t.ProviderAttemptAuthorizedEventV1)
                    and str(e.provider_attempt_id) == event.request.attempt_id
                    for e in case.turn.graph_context_execution.events):
                return True  # Refused before APP admission: no durable attempt to settle.
            transition = (
                "sdk_entered"
                if event.outcome == "sending"
                else "outcome_unknown"
                if unknown and not semantic
                else event.outcome
            )
            outcome = t.ProviderOutcomeEventV1(
                kind="provider_outcome",
                event_id=uuid4(),
                sequence=len(case.turn.graph_context_execution.events),
                provider_attempt_id=UUID(event.request.attempt_id),
                outcome=transition,
            )
            if getattr(case, 'fence', None) is not None:
                checkpoint = case.fence.plan_provider_checkpoint(outcome.provider_attempt_id) if project_outcomes else None
                if checkpoint is None:
                    case.turn, fresh = case.fence.append('record_provider_outcome', 'outcome', outcome)
                else:
                    assert checkpoint.sequence == outcome.sequence
                    if before_projected_outcome is not None:
                        before_projected_outcome(case, outcome)
                    fresh = case.fence.commit_plan_provider_outcome(outcome)
                    from application_state.agent_conversation.native_plan_session import PlanSessionClaim
                    assert isinstance(case.fence.renewer._claim, PlanSessionClaim)
                    after = case.fence.plan_execution_checkpoint()
                    assert after.sequence == outcome.sequence + 1
                    case.turn = case.fence.turn
                    assert case.turn.graph_context_execution.events[-1] == outcome
                    assert AgentConversationService().inspect_turn(
                        world_id=case.turn.world_id, turn_id=case.turn.turn_id,
                    ) == case.turn
            else:
                case.turn, fresh = case.service.record_provider_outcome(
                    case.turn.world_id, case.turn.conversation_id, case.turn.turn_id,
                    expected_revision=case.turn.revision, expected_attempt=case.turn.attempt,
                    outcome=outcome)
            assert fresh
            return True

        class Wire(httpx2.AsyncBaseTransport):
            async def handle_async_request(self, request):
                case.sent.append(request)
                assert request.content == step.proof["request_json"].encode()
                body = json.loads(request.content)
                assert not {"scope_sha256", "request_id", "parent_attempt_id"} & set(
                    body["state"]
                )
                answers = {}
                for name, question in body["questions"].items():
                    selected = (
                        post_read_plan
                        if name == "post_read_plan"
                        else "discuss"
                        if name == "requested_work"
                        else "include"
                        if 0 < phase <= len(acquisitions) and name != "operation"
                        else "finish_retrieval"
                    )
                    answers[name] = dict(
                        type="choice",
                        choice=selected,
                        confidence=1,
                        probabilities={
                            key: float(key == selected) for key in question["criteria"]
                        },
                    )
                return httpx2.Response(
                    200,
                    request=request,
                    json=dict(
                        model="jev-1.14.0",
                        answers=answers,
                        usage=dict(input_tokens=37, output_tokens=9),
                    ),
                )

        async def run():
            client = GenerationClient(
                decision_providers={
                    "typesafe": TypeSafeDecisionProvider(
                        api_key="synthetic-not-secret",
                        transport=Wire(),
                        dispatch_gate=DecisionDispatchGate(authorize, record),
                    )
                }
            )
            try:
                return await client.decide(prepare(parent))
            finally:
                await client.aclose()

        result = asyncio.run(run())
        raw = result.model_dump_json()
        step.proof |= dict(response_json=raw)
        fields = dict(
            event_id=uuid4(),
            sequence=len(case.turn.graph_context_execution.events),
            context_receipt_sha256=case.turn.graph_context_receipt.context_receipt_sha256,
            execution_policy_sha256=case.turn.graph_context_execution.execution_policy_sha256,
            decision_request_id=step.parent.request_id,
            controller_attempt_id=step.auth.provider_attempt_id,
            controller_envelope_sha256=step.auth.envelope_sha256,
            controller_response_sha256=digest(raw),
            parent_request_sha256=step.parent.digest,
            actual_input_tokens=result.observation.input_tokens,
            actual_output_tokens=result.observation.output_tokens,
        )
        if semantic:
            from application_state.agent_conversation.native_execution import NativePlanRequestedWorkSelectedV3
            step.selection = (NativePlanRequestedWorkSelectedV3 if readonly_session else t.PlanRequestedWorkSelectedV2)(
                kind="plan_requested_work_selected_v3" if readonly_session else "plan_requested_work_selected_v2",
                **fields,
                **work_choice(
                    step.parent, decode_requested_work_decision(step.parent, result)
                ),
                original_capture_sha256=None,
                placement_catalog_sha256=None,
                original_capture=None,
                placement_catalog=None,
            )
        else:
            choice = decode_selection(step.parent, result)
            from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1, NativeRetrievalSelectedV2
            step.selection = (NativeRetrievalSelectedV2 if post_read_plan is not None else NativeRetrievalSelectedV1 if native else t.PlanJevRetrievalSelectionV1)(
                kind="native_retrieval_selected_v2" if post_read_plan is not None else "native_retrieval_selected_v1" if native else "plan_jev_retrieval_selected_v1",
                **fields,
                operation=choice.operation,
                selected_handles=list(choice.selected_handles),
                **({'post_read_plan': choice.post_read_plan} if post_read_plan is not None else {}),
            )
        if semantic or capture:
            case.service.append_context_trace(
                world_id=case.turn.world_id,
                conversation_id=case.turn.conversation_id,
                turn_id=case.turn.turn_id,
                expected_revision=case.turn.revision,
                attempt=case.turn.attempt,
                trace_id=case.trace_id,
                observation=TraceContextSnapshot(
                    sequence=len(case.steps),
                    elapsed_ms=1,
                    stage="after",
                    materials=[
                        TraceContextMaterial(
                            item_id=f"{'unvalidated-native-retrieval-result' if native and not semantic else 'unvalidated-plan-jev-result'}:{step.auth.provider_attempt_id}",
                            state="model_context",
                            role="fact",
                            text=raw,
                        )
                    ],
                ),
            )
        case.steps.append(step)
        if semantic or 0 < phase <= len(acquisitions):
            assert append(case)
            if not semantic:
                acquisitions[phase - 1][1](case)
    return case


@pytest.mark.parametrize("unavailable", [False, True])
def test_actual_shared_plan_sdk_selection_reload_and_no_resend(
    application_state_dsn, unavailable
):
    case = sdk_case(application_state_dsn, unavailable=unavailable)
    assert append(case)
    assert not append(case)
    step = case.steps[-1]
    replay, fresh = case.service.authorize_plan_jev_provider(
        case.turn.world_id,
        case.turn.conversation_id,
        case.turn.turn_id,
        expected_revision=case.turn.revision,
        expected_attempt=case.turn.attempt,
        authorization=step.auth,
        producer_proof={
            key: step.proof[key] for key in ("parent_request_json", "request_json")
        },
    )
    assert not fresh and replay == case.turn and len(case.sent) == 2
    assert AgentConversationService().list_turns(
        case.turn.world_id, case.turn.conversation_id
    ) == [case.turn]
    assert not hasattr(case.turn.graph_context_receipt, "graph_authority")


@pytest.mark.parametrize(
    "mutation",
    [
        "parent",
        "wire",
        "scope",
        "response",
        "usage",
        "handles",
        "stale",
        "missing_capture",
        "unknown",
    ],
)
def test_shared_selection_refuses_changed_or_unacknowledged_proof_without_appending(
    application_state_dsn, mutation
):
    case = sdk_case(
        application_state_dsn,
        capture=mutation != "missing_capture",
        unknown=mutation == "unknown",
    )
    before = case.turn
    proof = dict(case.steps[-1].proof)
    selection = case.steps[-1].selection
    params = {}
    if mutation == "parent":
        proof["parent_request_json"] = (
            case.steps[-1]
            .parent.model_copy(update={"request_id": uuid4()})
            .model_dump_json(by_alias=True)
        )
    elif mutation == "wire":
        proof["request_json"] += " "
    elif mutation == "scope":
        proof["parent_request_json"] = (
            case.steps[-1]
            .parent.model_copy(update={"scope_sha256": "f" * 64})
            .model_dump_json(by_alias=True)
        )
    elif mutation == "response":
        proof["response_json"] += " "
    elif mutation == "usage":
        selection = selection.model_copy(update={"actual_input_tokens": 0})
    elif mutation == "handles":
        selection = selection.model_copy(update={"selected_handles": ["foreign"]})
    elif mutation == "stale":
        params["expected_revision"] = before.revision - 1
    with pytest.raises(
        (ApplicationStateValidationError, ApplicationStateConflictError)
    ):
        append(case, selection=selection, producer_proof=proof, **params)
    assert (
        AgentConversationService().inspect_turn(
            world_id=before.world_id, turn_id=before.turn_id
        )
        == before
    )
    assert len(case.sent) == 2


def test_native_plan_proof_cannot_authorize_another_actual_turn_or_generic_path(
    application_state_dsn,
):
    case = sdk_case(application_state_dsn)
    before = case.turn
    step = case.steps[0]
    proof = {key: step.proof[key] for key in ("parent_request_json", "request_json")}
    # Same frozen SDK body, another actual Turn; host-only scope must still fail.
    conversation = case.service.get_conversation(
        before.world_id, before.conversation_id
    )
    sub = case.submission.model_copy(
        update={
            "idempotency_key": uuid4(),
            "expected_conversation_revision": conversation.revision,
        }
    )
    accepted = case.service.accept_turn(sub)
    foreign = case.service.claim_turn(
        accepted.world_id,
        accepted.conversation_id,
        accepted.turn_id,
        expected_revision=accepted.revision,
    ).turn
    for generic in (False, True):
        kwargs = dict(
            expected_revision=foreign.revision, expected_attempt=foreign.attempt
        )
        with pytest.raises(ApplicationStateValidationError):
            if generic:
                case.service.authorize_provider_attempt(
                    foreign.world_id,
                    foreign.conversation_id,
                    foreign.turn_id,
                    **kwargs,
                    provider_attempt_event=step.auth,
                )
            else:
                case.service.authorize_plan_jev_provider(
                    foreign.world_id,
                    foreign.conversation_id,
                    foreign.turn_id,
                    **kwargs,
                    authorization=step.auth,
                    producer_proof=proof,
                )
        assert (
            case.service.inspect_turn(
                world_id=foreign.world_id, turn_id=foreign.turn_id
            )
            == foreign
        )
    assert (
        case.service.inspect_turn(world_id=before.world_id, turn_id=before.turn_id)
        == before
    )


def test_current_plan_shared_guidance_sdk_admission_replay_and_codec_refusal(application_state_dsn,published_lane):
    from tests.test_surface_native_writer import published_case
    from tests.test_native_plan_statements import query
    from tests.application_state.test_surface_native_acquisition import host,record_candidates
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
    from application_state.agent_conversation.jev_retrieval_contract import NativeRetrievalDecisionInputV1,NativeRetrievalDecisionInputV2
    from application_state.agent_conversation.native_retrieval import verify_input
    context,record=published_case('plan',published_lane)
    record=execution(context.context_receipt_sha256,record.policy)
    query_context,result=query(published_lane,scope_mode='world')
    assert context.native_query==result
    def acquire(case):
        with host(case,query_context=query_context) as adapter:
            driver=PlanJevDriver(adapter)
            driver._read_native('statement',[m.statement_id for m in result.matches])
            driver._read_native('assertion',[m.assertion_id for m in result.assertion_matches])
    case=sdk_case(application_state_dsn,context_record=(context,record),native='current',
        acquisitions=((record_candidates,acquire),))
    step=case.steps[1]
    assert type(step.parent) is NativeRetrievalDecisionInputV2 and step.parent.candidates
    body=json.loads(step.proof['request_json'])
    assert all(v['instructions'].endswith('Apply relevance_guidance.')
        for k,v in body['questions'].items() if k.startswith('candidate_'))
    proof={key:step.proof[key] for key in ('parent_request_json','request_json')}
    assert verify_input(case.turn,step.auth,proof)==step.parent
    old=NativeRetrievalDecisionInputV1.model_validate(step.parent.model_dump(by_alias=True)|{'schema':'dmb_native_retrieval_decision_input_v1'})
    changed=dict(proof,parent_request_json=old.model_dump_json(by_alias=True))
    with pytest.raises(ValueError,match='changed'):
        verify_input(case.turn,step.auth.model_copy(update={'parent_request_sha256':old.digest}),changed)
    assert append(case)
    sent=len(case.sent)
    assert not append(case) and len(case.sent)==sent
    assert case.service.inspect_turn(world_id=case.turn.world_id,turn_id=case.turn.turn_id)==case.turn


def test_execution_append_checks_schema_on_its_own_connection(application_state_dsn, monkeypatch):
    from contextlib import contextmanager

    from application_state.agent_conversation import service as service_owner
    from application_state.errors import ApplicationStateMigrationError

    case = sdk_case(application_state_dsn, native="current")
    before = case.turn
    original = service_owner.unit_of_work

    @contextmanager
    def different_schema(dsn):
        with original(dsn) as conn:
            conn.execute("UPDATE application_state.schema_migrations SET version_num='fixture-stale'")
            yield conn

    with monkeypatch.context() as patch:
        patch.setattr(service_owner, "unit_of_work", different_schema)
        with pytest.raises(ApplicationStateMigrationError, match="behind Alembic head"):
            append(case)
    assert case.service.inspect_turn(world_id=before.world_id, turn_id=before.turn_id) == before
    assert append(case)


def test_graph_write_guard_validates_final_rows_and_restores_checks(application_state_dsn):
    from importlib import import_module

    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    import psycopg
    from sqlalchemy import create_engine
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.engine import make_url

    migration = import_module(
        "application_state.migrations.versions.20261123_0195_turn_graph_write_guards"
    )
    lifecycle = import_module("application_state.migrations.versions.20261123_0196_turn_lifecycle_write_guard")
    case = sdk_case(application_state_dsn, native="current")
    turn_id = case.turn.turn_id
    url = make_url(application_state_dsn).set(drivername="postgresql+psycopg")
    engine = create_engine(url)
    try:
        with engine.connect() as conn, Operations.context(MigrationContext.configure(conn)):
            enabled = conn.exec_driver_sql("""
                SELECT tgname, tgenabled FROM pg_trigger WHERE tgrelid = 'agent.turn'::regclass
                AND tgname LIKE 'turn_graph_validate_%%' ORDER BY tgname
            """).all()
            assert enabled == [(name, "A") for name in migration._TRIGGERS]
            conn.exec_driver_sql("UPDATE agent.turn SET revision=revision+1 WHERE turn_id=%s", (turn_id,))
            lifecycle.downgrade()
            assert conn.exec_driver_sql("""
                SELECT convalidated FROM pg_constraint WHERE conrelid='agent.turn'::regclass
                AND conname='agent_turn_lifecycle_check'
            """).scalar_one()
            migration.downgrade()
            restored = conn.exec_driver_sql("""
                SELECT conname FROM pg_constraint WHERE conrelid='agent.turn'::regclass
                AND conname = ANY(%s) AND convalidated ORDER BY conname
            """, (list(migration._CHECKS),)).scalars().all()
            assert restored == list(migration._CHECKS)
            migration.upgrade()
            original_lifecycle = conn.exec_driver_sql("""
                SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid='agent.turn'::regclass
                AND conname='agent_turn_lifecycle_check'
            """).scalar_one()
            # Isolate the target predicate so overlapping lifecycle checks
            # cannot account for the rejection in this rollback-only test.
            conn.exec_driver_sql("ALTER TABLE agent.turn DROP CONSTRAINT agent_turn_lifecycle_check")
            conn.exec_driver_sql("""
                CREATE FUNCTION pg_temp.bad_graph() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    NEW.graph_context_execution := '[]'::jsonb;
                    NEW.graph_context_receipt := '[]'::jsonb;
                    RETURN NEW;
                END; $$
            """)
            conn.exec_driver_sql("""
                CREATE TRIGGER bad_graph BEFORE UPDATE OF revision ON agent.turn
                FOR EACH ROW EXECUTE FUNCTION pg_temp.bad_graph()
            """)
            with pytest.raises(IntegrityError) as failure, conn.begin_nested():
                conn.exec_driver_sql("UPDATE agent.turn SET revision=revision+1 WHERE turn_id=%s", (turn_id,))
            assert isinstance(failure.value.orig, psycopg.errors.CheckViolation)
            assert failure.value.orig.diag.constraint_name in migration._CHECKS
            conn.exec_driver_sql("DROP TRIGGER bad_graph ON agent.turn")
            conn.exec_driver_sql(
                f"ALTER TABLE agent.turn ADD CONSTRAINT agent_turn_lifecycle_check {original_lifecycle}"
            )
            lifecycle.upgrade()
            conn.exec_driver_sql("""
                CREATE FUNCTION pg_temp.bad_lifecycle() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    NEW.user_text := NEW.user_text || ' changed by before trigger';
                    RETURN NEW;
                END; $$
            """)
            conn.exec_driver_sql("""
                CREATE TRIGGER bad_lifecycle BEFORE UPDATE OF revision ON agent.turn
                FOR EACH ROW EXECUTE FUNCTION pg_temp.bad_lifecycle()
            """)
            with pytest.raises(IntegrityError) as failure, conn.begin_nested():
                conn.exec_driver_sql("UPDATE agent.turn SET revision=revision+1 WHERE turn_id=%s", (turn_id,))
            assert isinstance(failure.value.orig, psycopg.errors.CheckViolation)
            assert failure.value.orig.diag.constraint_name == lifecycle._LIFECYCLE
    finally:
        engine.dispose()
