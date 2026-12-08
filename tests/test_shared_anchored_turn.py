"""The ordinary surface entry points share the claim-to-writer work bound."""

from collections import Counter
from contextlib import contextmanager
from time import perf_counter

import pytest

from tests.test_native_plan_assertions import lane, native_read_admission_probes, _ordinary_native_case
from tests.test_play_authored_source_references import (
    native_source_lane,
    source_case,
    test_shared_play_ordinary_factory_uses_jev_writer_and_replays_saved_run_answer as ordinary_play,
)
from tests.test_surface_native_build_ordinary import (
    test_ordinary_anchored_discussion_uses_one_opening_without_preparation as ordinary_build,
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
