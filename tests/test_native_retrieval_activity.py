"""Committed native reads remain inspectable before I/O and after reload."""

import pytest
from tests.test_native_plan_assertions import lane as lane  # noqa: F401
from tests.application_state.test_native_plan_statements import native_read_admission_probes as native_read_admission_probes  # noqa: F401


@pytest.mark.parametrize("direct_source",[False,True])
def test_ordinary_native_progress_is_durable_before_core_io_and_outside_claim_lock(lane,tmp_path,monkeypatch,direct_source):
    from apps.live_control_server.services import agent_turn_trace
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    from tests.test_native_direct_source_selection import install_recap_passage_reader
    from tests.test_surface_native_build_ordinary import _fresh_case
    adapters, before_io = [], []
    logs = []
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
                        lambda trace: logs.append(agent_turn_trace.retained_trace_payload(trace)))
    install_recap_passage_reader(monkeypatch, type(lane.repo.open_native_source_view(lane.world.world_id)), [])
    def inspect_before_io(operation, *, artifact_id=None):
        adapter = adapters[-1]
        turn = adapter.fence.turn
        captured = adapter.service.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id)[-1]
        if artifact_id is None:
            progress = captured.native_source_read_progress[-1]
            assert progress.current
        else:
            events = turn.graph_context_execution.events
            progress, = [row for row in captured.native_source_read_progress
                         if row.status == 'granted' and getattr(events[row.sequence], 'source_artifact_id', None) == artifact_id]
        assert progress.operation == operation and progress.status == 'granted'
        if operation == 'read':
            assert progress.label and progress.label.strip()
        else:
            assert progress.label is None
        before_io.append(progress.sequence)
    original_search=core.capture_native_sources
    def search(**kwargs):
        inspect_before_io('search')
        return original_search(**kwargs)
    original_read=core.read_native_corpus_member
    def read(**kwargs):
        inspect_before_io('read')
        return original_read(**kwargs)
    monkeypatch.setattr(core,'capture_native_sources',search)
    monkeypatch.setattr(core,'read_native_corpus_member',read)
    original_direct=core.DirectNativeSourceBatch.read
    def direct(*args,**kwargs):
        inspect_before_io('read', artifact_id=kwargs['source_artifact_id'])
        return original_direct(*args,**kwargs)
    monkeypatch.setattr(core.DirectNativeSourceBatch,'read',direct)
    case=_fresh_case(lane,tmp_path,monkeypatch,None,False,False,False,native_body='direct_support',
        direct_source=direct_source, before_provider=lambda adapter, _: adapters.append(adapter))
    captured=case.service.list_context_trace_attempts(world_id=case.world,turn_id=case.turn.turn_id)[-1]
    progress=captured.native_source_read_progress
    assert not any(row.kind == 'context_decision' and row.policy_version.startswith('native_source_')
                    and '_progress_v' in row.policy_version for row in captured.observations)
    assert [row.operation for row in progress] == (['read'] * len(before_io) if direct_source else ['search', 'read'])
    assert [row.sequence for row in progress] == before_io
    events = case.turn.graph_context_execution.events
    outcomes = {event.authorization_event_id: event for event in events
                if event.kind in ('native_body_read_observed_v1', 'native_direct_source_observed_v1')}
    for row in progress:
        if row.operation == 'read':
            outcome = outcomes[events[row.sequence].event_id]
            assert row.status == ('complete' if outcome.excerpt is not None else 'unavailable')
        else:
            search = next(event for event in events if event.kind == 'native_body_search_observed_v1')
            assert row.status == ('partial' if search.unavailable_source_count or search.published_recaps_incomplete else 'complete')
    assert case.turn.status=='completed' and case.turn.completion.native_body_citations
    trace, = [log for log in logs if log.get('correlation', {}).get('durable_turn_id') == str(case.turn.turn_id)
              and 'ready_offset_ms' in log.get('writer_timing', {})]
    intervals = trace['retrieval_work']
    selection = [row for row in intervals if row['operation'] == 'native_source_selection']
    validation = [row for row in intervals if row['operation'] == 'native_source_selection_validation']
    grants = [row for row in intervals if row['operation'] == 'native_source_grant_group']
    materialization = [row for row in intervals if row['operation'] == 'native_source_materialization']
    assert selection and len(selection) == len(validation)
    assert len(grants) == (1 if direct_source else 2)
    assert len(materialization) == len(before_io)
    assert all(any(grant['end_offset_ms'] <= read['start_offset_ms'] for grant in grants)
               for read in materialization)
    assert not any(row['operation'] == 'record_native_source_progress' for row in trace['app_storage'])
    # _fresh_case also verifies exact ordinary replay makes no additional provider call,
    # and opens the accepted support through its existing citation owner.


@pytest.mark.parametrize('unavailable', [False, True])
def test_ordinary_graph_read_progress_brackets_native_owner(lane, tmp_path, monkeypatch, unavailable, native_read_admission_probes):
    from application_state.agent_conversation import AgentConversationService
    from apps.live_control_server.services import native_graph_reads
    from tests.test_native_plan_assertions import _ordinary_native_case
    admitted = []
    original_authorize = AgentConversationService.authorize_native_read

    def authorize(service, *args, **fields):
        turn, fresh = original_authorize(service, *args, **fields)
        if fresh:
            admitted.append(turn)
        return turn, fresh

    monkeypatch.setattr(AgentConversationService, 'authorize_native_read', authorize)
    before_io = []
    original_read = native_graph_reads.read_selected

    def reload_progress():
        turn = admitted[-1]
        trace = AgentConversationService().list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id)[-1]
        assert not any(row.kind == 'context_decision' and row.policy_version == 'native_assertion_read_progress_v1'
                       for row in trace.observations)
        return trace.native_graph_read_progress

    def read(context, grant, principal, **timing):
        progress, = reload_progress()
        assert progress.sequence == grant.sequence
        assert progress.record_kind == 'assertion'
        if before_io:  # The ordinary fixture later reopens the accepted citation.
            assert progress.status == 'complete'
        else:
            assert progress.status == 'granted' and progress.current
            before_io.append(grant.event_id)
        return original_read(context, grant, principal, **timing)
    monkeypatch.setattr(native_graph_reads, 'read_selected', read)
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, unavailable, None, None, False, native_read_admission_probes)
    assert len(before_io) == 1  # The fixture also verifies replay does not dispatch again.
    progress, = reload_progress()
    assert progress.status == ('partial' if unavailable else 'complete')
    assert not progress.current
