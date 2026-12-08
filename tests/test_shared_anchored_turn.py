"""The ordinary surface entry points share the claim-to-writer work bound."""

from collections import Counter
from contextlib import contextmanager
from time import perf_counter

import pytest

from tests.source_graph_preparation_checks import shared_preparation_work
from tests.test_native_plan_assertions import lane, native_read_admission_probes, _ordinary_native_case
from tests.test_play_authored_source_references import (
    native_source_lane,
    published_lane,
    source_case,
    test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer as ordinary_play,
)
from tests.test_surface_native_build_ordinary import (
    _fresh_case,
    test_ordinary_anchored_discussion_uses_one_opening_without_preparation as ordinary_build,
    test_ordinary_source_citation_with_selective_preparation_gate as ordinary_build_source,
)

ANCHOR_QUESTION = 'What does the current saved work say? Answer from that context alone.'

@pytest.fixture
def writer_ready_operations(monkeypatch):
    from application_state.agent_conversation import repository, types
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_turn_service, plan_jev_writer

    operations = Counter()
    started = ready = None
    storage_phase = repository.storage_phase
    copy_turn = types.Turn.__deepcopy__
    authorize = plan_jev_writer.PlanJevWriter.authorize

    def submit(original):
        def measured(*args, **kwargs):
            nonlocal started
            if started is None:
                started = perf_counter()
            return original(*args, **kwargs)
        return measured

    @contextmanager
    def phase(name):
        if started is not None and ready is None and name == 'turn_decode_validation':
            operations['decode'] += 1
        with storage_phase(name):
            yield

    def copied(turn, *args, **kwargs):
        if started is not None and ready is None:
            operations['copy'] += 1
        return copy_turn(turn, *args, **kwargs)

    def writer_ready(writer, prepared):
        nonlocal ready
        admitted = authorize(writer, prepared)
        if admitted and started is not None and ready is None:
            ready = perf_counter()
        return admitted

    monkeypatch.setattr(repository, 'storage_phase', phase)
    monkeypatch.setattr(types.Turn, '__deepcopy__', copied)
    monkeypatch.setattr(plan_jev_writer.PlanJevWriter, 'authorize', writer_ready)
    monkeypatch.setattr(agent, 'execute_agent_turn', submit(agent.execute_agent_turn))
    monkeypatch.setattr(agent_turn_service, 'execute_agent_turn', submit(agent_turn_service.execute_agent_turn))
    yield
    assert started is not None and ready is not None
    assert operations == {'decode': 1}
    print(f'Agent execution entry to writer-ready: {(ready - started) * 1000:.1f} ms, one Turn decode, zero copies')


@pytest.mark.parametrize('editor_snapshot', [False, True], ids=['saved', 'editor-snapshot'])
def test_build_anchor_work_bound(lane, tmp_path, monkeypatch, writer_ready_operations, editor_snapshot):
    ordinary_build(lane, tmp_path, monkeypatch, None, anchored_question=ANCHOR_QUESTION,
                   editor_snapshot=editor_snapshot)


def test_plan_anchor_work_bound(lane, tmp_path, monkeypatch, native_read_admission_probes,
                                writer_ready_operations):
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, False, None, None, False,
                          native_read_admission_probes, anchored=ANCHOR_QUESTION)


def test_play_anchor_work_bound(application_state_dsn, monkeypatch, tmp_path, source_case,
                                request, writer_ready_operations):
    ordinary_play(application_state_dsn, monkeypatch, tmp_path, source_case, 'work', request,
                  anchored_question=ANCHOR_QUESTION)


def test_build_source_preparation_work_bound(lane, tmp_path, monkeypatch, shared_preparation_work):
    ordinary_build_source(lane, tmp_path, monkeypatch, False)
    shared_preparation_work('settle_pending_build_source')


def test_run_source_preparation_work_bound(application_state_dsn, monkeypatch, tmp_path, source_case,
                                           request, shared_preparation_work):
    ordinary_play(application_state_dsn, monkeypatch, tmp_path, source_case, 'graph', request)
    shared_preparation_work('record_play_source_preparation')


@pytest.mark.parametrize('fault', ['expired-claim', 'replaced-checkpoint', 'revoked-access'])
def test_build_refuses_stale_preparation(lane, tmp_path, monkeypatch, application_state_dsn, fault):
    import psycopg

    from application_state.agent_conversation.native_execution import NativeBuildSourceSettledV1
    from apps.live_control_server.services import plan_source_turn
    from apps.live_control_server.services.build_pending_source import PendingBuildSourcePreparation

    prepare = plan_source_turn.prepare_source_and_graph
    authorize = PendingBuildSourcePreparation._authorize
    prepared = []

    def prepare_then_invalidate(world_id, *args, **kwargs):
        result = prepare(world_id, *args, **kwargs)
        prepared.append(result)
        if fault != 'revoked-access':
            with psycopg.connect(application_state_dsn, options='-c lock_timeout=1000') as conn:
                if fault == 'expired-claim':
                    changed = conn.execute(
                        "UPDATE agent.turn SET claim_expires_at=clock_timestamp() - interval '1 second' "
                        "WHERE world_id=%s AND status='running' RETURNING turn_id", (world_id,),
                    ).fetchall()
                else:
                    changed = conn.execute(
                        "UPDATE agent.plan_execution_checkpoint c SET revision=c.revision "
                        "FROM agent.turn t WHERE c.turn_id=t.turn_id AND t.world_id=%s AND t.status='running' "
                        "RETURNING c.turn_id", (world_id,),
                    ).fetchall()
                assert len(changed) == 1
        return result

    def current_access(owner, conn, turn, result):
        if fault == 'revoked-access' and prepared:
            return False
        return authorize(owner, conn, turn, result)

    monkeypatch.setattr(plan_source_turn, 'prepare_source_and_graph', prepare_then_invalidate)
    monkeypatch.setattr(PendingBuildSourcePreparation, '_authorize', current_access)
    case = _fresh_case(lane, tmp_path, monkeypatch, 'deferred_graph_citation', False, False, False,
        message='Describe A and B.', capture_pending=True)
    assert len(prepared) == 1
    assert case.response.status_code in (409, 503) and not case.writer.calls
    assert not any(type(event) is NativeBuildSourceSettledV1 for event in case.turn.graph_context_execution.events)
