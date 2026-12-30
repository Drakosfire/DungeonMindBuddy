"""Actual selected SDK → APP grant → existing host/Core read → shared answer."""

from contextlib import contextmanager
from dataclasses import replace
import json
from types import SimpleNamespace
from uuid import uuid4

import pytest

from apps.live_control_server.services.agent_turn_service import _ClaimFence
from apps.live_control_server.services.plan_jev_driver import PlanJevDriver
from application_state.agent_conversation import AgentConversationService, types as t
from application_state.agent_conversation.jev_retrieval_contract import (
    RetrievalCandidate,
)
from tests.application_state.test_surface_native_decisions import sdk_case
from tests.test_surface_native_execution import execution
from tests.test_surface_native_writer import (
    published_lane as published_lane,
    published_case,
)
from tests.test_native_plan_statements import query
from tests.application_state.test_native_plan_statements import native_read_admission_probes as native_read_admission_probes
from tests.test_native_corpus_source_access import lane as lane
from application_state.errors import (
    ApplicationStateValidationError,
    ApplicationStateConflictError,
)


@contextmanager
def host(case, *, query_context=None, source_context=None, expected_claim_error=None):
    existing = getattr(case, 'fence', None)
    fence = existing if existing is not None else _ClaimFence(case.service, case.turn)
    adapter = SimpleNamespace(
        fence=fence,
        _is_build_turn=lambda: False,
        service=case.service,
        world_id=case.turn.world_id,
        bootstrap=None,
        request=SimpleNamespace(
            message=case.turn.user_text, world_question=False, surface=SimpleNamespace(surface_id="plan")
        ),
        native_query=case.turn.graph_context_receipt.native_query,
        native_query_context=query_context,
        native_corpus_context=source_context,
        context_capture=None,
        _broker_execution=lambda: fence.turn.graph_context_execution,
    )
    try:
        yield adapter
    finally:
        if existing is None:
            case.turn, error = fence.stop()
            assert error is None
        else:
            case.turn = fence.turn
            if expected_claim_error is None:
                assert fence.renewer._error is None
            else:
                assert isinstance(fence.renewer._error, expected_claim_error)
                assert fence.renewer._session is None and fence.renewer._stop.is_set()


def record_candidates(case):
    from application_state.agent_conversation.native_plan_assertions import object_selection_handle
    q = case.turn.graph_context_receipt.native_query
    return [RetrievalCandidate(handle=object_selection_handle(q, m.entity_id),
        label=m.label, kind="Native Graph object") for m in q.object_matches]


def test_prospective_codec_refuses_noncurrent_work_before_retrieval_transport(application_state_dsn):
    from generationengine.types import GenerationEngineError
    sent = []
    with pytest.raises(GenerationEngineError) as failure:
        sdk_case(application_state_dsn, native='current', readonly_session=False,
            post_read_plan='finish_if_selected_reads_succeed', sent=sent)
    chain, error = [], failure.value
    while error is not None:
        chain.append(str(error))
        error = error.__cause__
    assert any('readonly Plan' in message for message in chain)
    assert len(sent) == 1  # Requested-work response only; no retrieval SDK IO.


def test_selected_saved_page_closure_requires_its_exact_catalog_read():
    from hashlib import sha256

    from application_state.agent_conversation.build_related_pages import (
        PagePointer, PageReference, RelatedPageRead, plan_handle,
    )
    from application_state.agent_conversation.native_batch_completion import selected_read_closure
    from application_state.agent_conversation.native_execution import (
        NativePlanActionV2, NativePlanOpeningSelectedV2,
        SurfaceNativeExecutionPolicyV1, SurfaceNativeExecutionV1,
    )

    page = PagePointer(world_id="world:one", document_id=uuid4(), registry_revision=2,
                       title="Saved evidence", visibility="internal")
    selection = NativePlanOpeningSelectedV2.model_construct(
        event_id=uuid4(), sequence=0, requested_work="discuss", operation="select_candidates",
        post_read_plan="finish_if_selected_reads_succeed", selected_handles=(plan_handle(page),),
    )
    markdown = "A saved source."
    read = RelatedPageRead(event_id=uuid4(), sequence=1, read_id=uuid4(),
                           selection_event_id=selection.event_id, markdown=markdown,
                           page=PageReference(**page.model_dump(),
                                              content_sha256=sha256(markdown.encode()).hexdigest()))
    action = NativePlanActionV2.model_construct(related_page_catalog=(page,))
    policy = SurfaceNativeExecutionPolicyV1.model_construct(action=action)

    def close(*reads):
        execution = SurfaceNativeExecutionV1.model_construct(policy=policy, events=[selection, *reads])
        return selected_read_closure(None, execution, selection.event_id)

    assert close(read) == (read.event_id,)
    assert close() is None
    assert close(read, read.model_copy(update={"event_id": uuid4()})) is None
    assert close(read.model_copy(update={"selection_event_id": uuid4()})) is None
    for mutation in ({"registry_revision": 3}, {"world_id": "world:other"}, {"document_id": uuid4()}):
        changed = read.page.model_copy(update=mutation)
        assert close(read.model_copy(update={"page": changed})) is None


@pytest.mark.parametrize('plan', ['finish_if_selected_reads_succeed', 'review_after_reads'])
@pytest.mark.parametrize('full', [False, True])
@pytest.mark.parametrize('interrupted', [False, True])
def test_prospective_source_batch_closes_only_actual_successful_reads(application_state_dsn, lane, plan, full, interrupted, monkeypatch):
    from tests.test_surface_native_writer import body_case
    from tests.test_native_corpus_source_access import GM
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from application_state.agent_conversation.plan_jev_decision import current_selection
    from application_state.agent_conversation.native_batch_completion import selected_read_closure
    from application_state.agent_conversation.native_writer import model_input_frame
    from application_state.agent_conversation.native_retrieval import NativeReadBatchConcludedV1
    context, record, _ = body_case('plan', lane, full=full)
    record = execution(context.context_receipt_sha256, record.policy)
    source = prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    def offered(case):
        with host(case, source_context=source) as adapter:
            driver = PlanJevDriver(adapter)
            driver.native_sources.discover_initial()
            prefix = 'native-direct-source:' if full else 'native-body:'
            return tuple(row for row in driver.offered() if row.handle.startswith(prefix))[:1]
    def acquire(case):
        selection = current_selection(case.turn)
        assert selected_read_closure(case.turn.graph_context_receipt,
            case.turn.graph_context_execution, selection.event_id) is None
        before = case.turn
        with pytest.raises(ApplicationStateValidationError):
            case.service.conclude_native_read_batch(world_id=before.world_id,
                conversation_id=before.conversation_id, turn_id=before.turn_id,
                expected_revision=before.revision, expected_attempt=before.attempt,
                event_id=uuid4(), selection_event_id=selection.event_id)
        assert case.service.inspect_turn(world_id=before.world_id, turn_id=before.turn_id) == before
        with host(case, source_context=source) as adapter:
            if interrupted:
                from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
                def stop_after_grant(*args, **kwargs):
                    raise RuntimeError('interrupted source IO after durable grant')
                with monkeypatch.context() as patch:
                    if full:
                        patch.setattr(core.DirectNativeSourceBatch, 'read', stop_after_grant)
                    else:
                        patch.setattr(core, 'read_native_corpus_member', stop_after_grant)
                    with pytest.raises(RuntimeError, match='interrupted source IO'):
                        PlanJevDriver(adapter).native_sources.select(selection.selected_handles)
            else:
                PlanJevDriver(adapter).native_sources.select(selection.selected_handles)
    case = sdk_case(application_state_dsn, context_record=(context, record), native='current',
        readonly_session=True, post_read_plan=plan, acquisitions=((offered, acquire),),
        include_final_decision=False)
    before = case.turn
    selection = current_selection(before)
    params = dict(world_id=before.world_id, conversation_id=before.conversation_id,
        turn_id=before.turn_id, expected_revision=before.revision, expected_attempt=before.attempt,
        event_id=uuid4(), selection_event_id=selection.event_id)
    if plan == 'review_after_reads' or interrupted:
        with pytest.raises(ApplicationStateValidationError):
            case.service.conclude_native_read_batch(**params)
        assert case.service.inspect_turn(world_id=before.world_id, turn_id=before.turn_id) == before
        return
    reads = selected_read_closure(before.graph_context_receipt, before.graph_context_execution, selection.event_id)
    assert reads
    updated, fresh = case.service.conclude_native_read_batch(**params)
    assert fresh
    conclusion = updated.graph_context_execution.events[-1]
    assert type(conclusion) is NativeReadBatchConcludedV1
    assert conclusion.read_event_ids == reads
    recovered = AgentConversationService().inspect_turn(world_id=before.world_id, turn_id=before.turn_id)
    assert recovered == updated
    assert model_input_frame(before.graph_context_receipt, before.graph_context_execution) == model_input_frame(
        recovered.graph_context_receipt, recovered.graph_context_execution)
    assert len(case.sent) == 2  # No synthetic terminal controller call.
    replay, fresh = case.service.conclude_native_read_batch(**(params | {'expected_revision': updated.revision}))
    assert not fresh and replay == updated
    for changes in ({'read_event_ids': (uuid4(),)}, {'selection_event_id': uuid4()}):
        wire = recovered.model_dump(mode='json', by_alias=True)
        wire['graph_context_execution']['events'][-1].update(
            json.loads(conclusion.model_copy(update=changes).model_dump_json(by_alias=True)))
        with pytest.raises(ValueError):
            type(recovered).model_validate(wire)


@pytest.mark.parametrize('session', [False, True])
def test_initial_source_discovery_commits_before_first_retrieval_without_body_exposure(
    application_state_dsn, lane, session, request, monkeypatch
):
    from apps.live_control_server.services import corpus_source_navigation as navigation
    from tests.test_native_plan_assertions import _object_catalog_query
    from tests.test_surface_native_writer import body_case
    from tests.test_native_corpus_source_access import GM
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from application_state.agent_conversation.native_corpus import (
        NativeInitialSourceSearchAuthorizedV1, NativeBodySearchObservedV1, acquired_body_reads,
    )
    from application_state.agent_conversation.jev_retrieval_contract import NativeRetrievalDecisionInputV2, prepare_decision
    from application_state.agent_conversation.plan_jev_decision import _source_pins

    context, record, _ = body_case('plan', lane)
    record = execution(context.context_receipt_sha256, record.policy)
    source = prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    def make_fence(service, turn):
        fence = _ClaimFence(service, turn)
        request.addfinalizer(fence.stop)
        return fence
    case = sdk_case(application_state_dsn, context_record=(context, record), native='current',
        readonly_session=True, include_final_decision=False,
        fence_factory=make_fence if session else None)
    with host(case, source_context=source) as adapter:
        driver = PlanJevDriver(adapter)
        with pytest.raises(ValueError, match='initial source discovery'):
            driver.offered()
        # Required discovery must still run if the view also exposes Graph options.
        navigation_view = navigation._navigation_view
        graph_query = _object_catalog_query()
        with monkeypatch.context() as patch:
            patch.setattr(navigation, '_navigation_view', lambda turn, *, fence=None: replace(
                navigation_view(turn, fence=fence), query=graph_query))
            driver.native_sources.discover_initial()
        stored = case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id)
        grants = [e for e in stored.graph_context_execution.events if isinstance(e, NativeInitialSourceSearchAuthorizedV1)]
        observations = [e for e in stored.graph_context_execution.events if isinstance(e, NativeBodySearchObservedV1)]
        assert len(grants) == len(observations) == 1
        assert observations[0].authorization_event_id == grants[0].event_id
        assert not hasattr(grants[0], 'provider_attempt_id')
        assert observations[0].catalogs
        assert acquired_body_reads(stored.graph_context_execution) == ()
        before = adapter.fence.turn
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
        monkeypatch.setattr(core, 'capture_native_sources', lambda **_: pytest.fail('Settled discovery repeated Core IO'))
        driver.native_sources.discover_initial()
        assert adapter.fence.turn == before
        forged = observations[0].model_copy(update={'unavailable_source_count': 999999})
        def public_events(replacement):
            return before.model_copy(update={'graph_context_execution': before.graph_context_execution.model_copy(
                update={'events': tuple(replacement.get(e.event_id, e) for e in before.graph_context_execution.events)})})
        adapter.fence.renewer._turn = public_events({forged.event_id: forged})
        driver.native_sources.discover_initial()
        assert adapter.fence.turn == before  # Actual replay discards forged public metadata.
        legacy = t.NativeBodySearchAuthorizedV1(**grants[0].model_dump(exclude={'kind', 'work_selection_event_id'}),
            provider_attempt_id=case.steps[0].auth.provider_attempt_id)
        adapter.fence.renewer._turn = public_events({legacy.event_id: legacy})
        with pytest.raises(ValueError, match='retired search route'):
            driver.native_sources.discover_initial()
        adapter.fence.renewer._turn = before
        candidates = driver.offered()
        assert not any(row.handle.startswith('native-corpus-search:') for row in candidates)
        assert any(row.handle.startswith(('native-body:', 'native-full-document:')) for row in candidates)
        parent = NativeRetrievalDecisionInputV2(request_id=uuid4(), parent_attempt_id=uuid4(),
            scope_sha256='0' * 64, question=stored.user_text, candidates=candidates,
            allowed_operations=('select_candidates', 'finish_retrieval'), **_source_pins(stored.graph_context_receipt))
        prepared = prepare_decision(parent)
        assert 'Unselected private context.' not in str(prepared.state)


@pytest.mark.parametrize(('interrupted', 'rules_state'), [
    pytest.param(None, None, id='complete'),
    pytest.param('after-grant', None, id='after-grant'),
    pytest.param('during-read', None, id='during-read'),
    pytest.param(None, 'settled', id='settled-rules'),
    pytest.param(None, 'unresolved', id='unresolved-rules'),
])
def test_actual_sdk_selects_multiple_extents_with_one_core_capture_and_complete_closure(
        application_state_dsn, lane, monkeypatch, record_property, interrupted, rules_state, request):
    from tests.test_surface_native_writer import body_case, BODY
    from tests.test_native_corpus_source_access import GM
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    from application_state.agent_conversation.native_corpus import NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1
    from application_state.agent_conversation.native_batch_completion import selected_read_closure
    from application_state.agent_conversation.plan_jev_decision import current_selection
    from application_state.agent_conversation.native_writer import model_input_frame
    context, record, _ = body_case('plan', lane, all_sections=True)
    record = execution(context.context_receipt_sha256, record.policy)
    source = core.prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    captures = []
    active = []
    original = core.read_native_corpus_member
    def check_grant():
        import psycopg

        adapter = active[0]
        durable = AgentConversationService().inspect_turn(world_id=adapter.world_id,
            turn_id=adapter.fence.turn.turn_id)
        grants = [e for e in durable.graph_context_execution.events if type(e) is NativeBodyReadAuthorizedV1]
        assert len(grants) == 2 and grants[1].sequence == grants[0].sequence + 1
        assert not any(type(e) is NativeBodyReadObservedV1 for e in durable.graph_context_execution.events)
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute('SELECT turn_id FROM agent.turn WHERE turn_id=%s FOR UPDATE NOWAIT',
                (durable.turn_id,)).fetchone() == (durable.turn_id,)

    def read_once(**kwargs):
        check_grant()
        captures.append(kwargs['member'])
        if interrupted == 'during-read':
            raise RuntimeError('synthetic unknown physical group capture')
        return original(**kwargs)
    monkeypatch.setattr(core, 'read_native_corpus_member', read_once)
    if interrupted == 'after-grant':
        from apps.live_control_server.services import native_retrieval_activity

        def stop_before_first_open(_group):
            check_grant()
            raise RuntimeError('synthetic unknown physical group capture before Core entry')

        monkeypatch.setattr(native_retrieval_activity, 'observed_native_source_reads', stop_before_first_open)
    def make_fence(service, turn):
        fence = _ClaimFence(service, turn)
        request.addfinalizer(fence.stop)
        return fence
    def offered(case):
        with host(case, source_context=source) as adapter:
            driver = PlanJevDriver(adapter)
            driver.native_sources.discover_initial()
            return tuple(c for c in driver.offered() if c.handle.startswith('native-body:'))
    def acquire(case):
        from time import perf_counter
        # Core capture runs outside the claim owner. The unresolved grant prevents a second read.
        with host(case, source_context=source,
                  expected_claim_error=ApplicationStateValidationError if rules_state == 'unresolved' else None) as adapter:
            active[:] = [adapter]
            assert adapter.fence.renewer._session is not None
            if rules_state:
                from tests.application_state.test_surface_native_writers import open_rules

                def stage_rules():
                    record = open_rules(case)
                    if rules_state == 'unresolved':
                        from psycopg.types.json import Jsonb
                        from application_state.agent_conversation.rules_authority_store import load_turn_rules_locked
                        from tests.application_state.test_rules_authority_store import authorization

                        # Seed a pending Rules read independently of the passage-only ballot.
                        payload = record.execution.model_dump(mode='json', by_alias=True)
                        payload['events'] = [authorization(case.scope).model_dump(mode='json', by_alias=True)]
                        payload['budget_use'].update(calls=1, distinct_questions=1)
                        with case.service._transaction(application_state_dsn) as conn:
                            assert conn.execute('UPDATE agent.turn_rules_execution SET payload=%s, revision=revision+1 '
                                'WHERE turn_id=%s AND product_attempt=%s AND revision=%s',
                                (Jsonb(payload), case.turn.turn_id, case.turn.attempt, record.revision)).rowcount == 1
                            case.rules = load_turn_rules_locked(conn, case.turn)

                adapter.fence.rules_checkpoint(stage_rules, lambda: case.rules)
            before_revision = adapter.fence.turn.revision
            started = perf_counter()
            driver = PlanJevDriver(adapter)
            handles = current_selection(case.turn).selected_handles
            from generationengine.types import DecisionResult
            from application_state.agent_conversation.jev_retrieval_contract import decode_selection
            step = case.steps[-1]
            dispatch = SimpleNamespace(parent=step.parent, authorization=step.auth,
                selection=decode_selection(step.parent, DecisionResult.model_validate_json(step.proof['response_json'])),
                selection_event=step.selection)
            driver.current = dispatch
            if interrupted:
                from application_state.errors import ApplicationStateError
                with pytest.raises(RuntimeError, match='unknown physical group'):
                    driver.apply(dispatch)
                with pytest.raises((ValueError, ApplicationStateError)):
                    driver.native_sources.select(handles)
                return
            if rules_state == 'unresolved':
                with pytest.raises(ApplicationStateValidationError, match='unresolved Rules read'):
                    driver.apply(dispatch)
                return
            driver.apply(dispatch)
            elapsed_ms = (perf_counter() - started) * 1000
            assert adapter.fence.turn.revision - before_revision == 2 and driver.finished
            record_property('ordinary_selection_complete_owner_elapsed_ms', elapsed_ms)
            record_property('source_grant_observation_commits', 2)
            record_property('closure_commits', 0)
            record_property('physical_core_captures', len(captures))
    case = sdk_case(application_state_dsn, context_record=(context, record), native='current',
        readonly_session=True, post_read_plan='finish_if_selected_reads_succeed',
        acquisitions=((offered, acquire),), include_final_decision=False,
        question='What do the source and the other scene say about the check?', fence_factory=make_fence)
    assert len(captures) == (0 if interrupted == 'after-grant' else 1) and len(case.sent) == 2
    turn = case.turn
    conclusions = [e for e in turn.graph_context_execution.events if e.kind == 'native_read_batch_concluded_v1']
    closure = selected_read_closure(turn.graph_context_receipt, turn.graph_context_execution,
        current_selection(turn).event_id, before_sequence=conclusions[0].sequence if conclusions else None)
    if interrupted:
        assert closure is None and not conclusions
        assert not any(type(e) is NativeBodyReadObservedV1 for e in turn.graph_context_execution.events)
        assert case.service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id) == turn
        return
    if rules_state == 'unresolved':
        assert not conclusions and closure is not None and len(closure) == 2
        assert case.service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id) == turn
        return
    assert closure is not None and len(closure) == 2
    assert len(conclusions) == 1 and conclusions[0].read_event_ids == closure
    frame = model_input_frame(turn.graph_context_receipt, turn.graph_context_execution)
    assert ''.join(e['text'] for e in frame['native_body_evidence']['excerpts']) == BODY
    assert case.service.inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id) == turn


def test_interrupted_initial_discovery_does_not_repeat_core_or_fall_back(
    application_state_dsn, lane, monkeypatch
):
    from tests.test_surface_native_writer import body_case
    from tests.test_native_corpus_source_access import GM
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    context, record, _ = body_case('plan', lane)
    record = execution(context.context_receipt_sha256, record.policy)
    source = core.prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    case = sdk_case(application_state_dsn, context_record=(context, record), native='current',
        readonly_session=True, include_final_decision=False)
    turn, fresh = case.service.authorize_initial_native_source_search(case.turn.world_id,
        case.turn.conversation_id, case.turn.turn_id, expected_revision=case.turn.revision,
        expected_attempt=case.turn.attempt, event_id=uuid4())
    assert fresh
    case.turn = turn
    monkeypatch.setattr(core, 'capture_native_sources', lambda **_: pytest.fail('Interrupted search repeated Core IO'))
    with host(case, source_context=source) as adapter:
        driver = PlanJevDriver(adapter)
        with pytest.raises(ValueError, match='interrupted'):
            driver.native_sources.discover_initial()
        with pytest.raises(ValueError, match='unresolved durable grant'):
            driver.offered()
        assert adapter.fence.turn == turn


def test_settled_event_discovery_rebuilds_same_plan_ballot_without_core(
    application_state_dsn, lane, monkeypatch,
):
    from hashlib import sha256

    from dungeonmind.application.vnext.event_passage_reads import EventPassage, EventPassageResult
    from dungeonmind.infrastructure.postgres import selective_query
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as core
    from application_state.agent_conversation.native_corpus import NativeBodySearchObservedV1
    from tests.test_native_corpus_source_access import GM
    from tests.test_surface_native_writer import BODY, body_case

    context, record, _ = body_case("plan", lane)
    source = core.prepare_native_source_context(managed_world_id="managed", principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    case = sdk_case(application_state_dsn, context_record=(
        context, execution(context.context_receipt_sha256, record.policy)),
        native="current", readonly_session=True, include_final_decision=False)
    label = "A private scene begins"
    raw = BODY.encode()
    start = raw.index(b"Unselected private context.")
    calls = []

    def event_read(_repository, *, passage_request, **_kwargs):
        calls.append(passage_request)
        pin, = passage_request.sources
        return EventPassageResult(passage_request.graph_revision_id, source.authority.acquisition_epoch,
            False, (EventPassage("event:test", label, "assertion:test", "timeline:test", "evidence:test",
                pin.source_artifact_id, pin.source_revision_id, pin.content_sha256,
                "span:test", start, len(raw), sha256(raw[start:]).hexdigest()),))

    monkeypatch.setenv("DMB_EVENT_PASSAGE_OFFERS_ENABLED", "1")
    monkeypatch.setattr(selective_query, "read_selective_event_passages", event_read)
    with host(case, source_context=source) as adapter:
        driver = PlanJevDriver(adapter)
        driver.native_sources.discover_initial()
        ballot = driver.offered()
    assert len(calls) == 1
    event_offer, = [row for row in ballot if f"Event: {label}" in row.label]
    assert "matched terms:" not in event_offer.label
    stored = case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id)
    observation, = [event for event in stored.graph_context_execution.events
                    if type(event) is NativeBodySearchObservedV1]
    assert observation.event_passage_projection.complete is False

    case.turn = stored
    monkeypatch.setattr(core, "capture_native_sources",
        lambda **_: pytest.fail("Recovered Event discovery repeated Core IO"))
    with host(case, source_context=source) as adapter:
        driver = PlanJevDriver(adapter)
        driver.native_sources.discover_initial()
        assert driver.offered() == ballot
        assert adapter.fence.turn == stored


@pytest.mark.parametrize('changed', ['work', 'question', 'context', 'policy', 'authority', 'duplicate', 'after_retrieval'])
def test_initial_discovery_full_owner_rejects_forged_or_late_grants(application_state_dsn, changed):
    from application_state.agent_conversation.native_execution import SurfaceNativeExecutionV1
    case = sdk_case(application_state_dsn, native='current', readonly_session=True,
        include_final_decision=changed == 'after_retrieval')
    if changed == 'after_retrieval':
        before = case.turn
        with pytest.raises(ApplicationStateValidationError, match='original readonly work'):
            case.service.authorize_initial_native_source_search(case.turn.world_id,
                case.turn.conversation_id, case.turn.turn_id, expected_revision=case.turn.revision,
                expected_attempt=case.turn.attempt, event_id=uuid4())
        assert case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id) == before
        return
    turn, _ = case.service.authorize_initial_native_source_search(case.turn.world_id,
        case.turn.conversation_id, case.turn.turn_id, expected_revision=case.turn.revision,
        expected_attempt=case.turn.attempt, event_id=uuid4())
    wire = turn.graph_context_execution.model_dump(mode='json', by_alias=True)
    grant = wire['events'][-1]
    if changed == 'work':
        grant['work_selection_event_id'] = str(uuid4())
    elif changed == 'question':
        grant['query_sha256'] = '0' * 64
    elif changed == 'context':
        grant['context_receipt_sha256'] = '0' * 64
    elif changed == 'policy':
        grant['execution_policy_sha256'] = '0' * 64
    elif changed == 'authority':
        grant['authority']['acquisition_epoch'] += 1
    elif changed == 'duplicate':
        wire['events'].append(grant | {'event_id': str(uuid4()), 'sequence': grant['sequence'] + 1})
    with pytest.raises(ValueError):
        SurfaceNativeExecutionV1.model_validate_json(json.dumps(wire))


def test_initial_catalog_is_metadata_only_in_actual_first_retrieval_sdk_request(application_state_dsn, lane):
    from tests.test_surface_native_writer import body_case, BODY
    from tests.test_native_corpus_source_access import GM
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from application_state.agent_conversation.native_corpus import acquired_body_reads
    context, record, _ = body_case('plan', lane)
    record = execution(context.context_receipt_sha256, record.policy)
    source = prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    def offered(case):
        with host(case, source_context=source) as adapter:
            driver = PlanJevDriver(adapter)
            driver.native_sources.discover_initial()
            return driver.offered()
    case = sdk_case(application_state_dsn, context_record=(context, record), native='current',
        readonly_session=True, acquisitions=((offered, lambda _: None),), include_final_decision=False)
    assert len(case.sent) == 2  # Real requested-work and first retrieval SDK envelopes.
    raw = case.sent[-1].content.decode()
    assert 'Unselected private context.' not in raw
    assert BODY not in raw
    assert not any(c.handle.startswith('native-corpus-search:') for c in case.steps[-1].parent.candidates)
    assert acquired_body_reads(case.turn.graph_context_execution) == ()


@pytest.mark.parametrize('full', [False, True])
def test_initial_discovery_preserves_selected_extent_and_source_support(application_state_dsn, lane, full):
    from tests.test_surface_native_writer import body_case, BODY
    from tests.test_native_corpus_source_access import GM
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from application_state.agent_conversation.plan_jev_decision import current_selection
    from application_state.agent_conversation.native_corpus import (
        acquired_body_reads, acquired_body_catalogs,
        select_native_body_excerpt, select_native_full_document,
    )
    from application_state.agent_conversation.native_writer import model_frame, body_handle
    context, record, _ = body_case('plan', lane, full=full)
    record = execution(context.context_receipt_sha256, record.policy)
    source = prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _: lane.bound)
    def offered(case):
        with host(case, source_context=source) as adapter:
            driver = PlanJevDriver(adapter)
            driver.native_sources.discover_initial()
            prefix = 'native-direct-source:' if full else 'native-body:'
            return tuple(row for row in driver.offered() if row.handle.startswith(prefix))[:1]
    def acquire(case):
        with host(case, source_context=source) as adapter:
            PlanJevDriver(adapter).native_sources.select(current_selection(case.turn).selected_handles)
    case = sdk_case(application_state_dsn, context_record=(context, record), native='current',
        readonly_session=True, acquisitions=((offered, acquire),))
    (read,) = acquired_body_reads(case.turn.graph_context_execution)
    catalog = acquired_body_catalogs(case.turn.graph_context_execution)[read.excerpt.catalog_sha256]
    expected = (select_native_full_document(catalog, BODY) if full else
        select_native_body_excerpt(catalog, BODY, read.excerpt.section.section_id))
    assert read.excerpt == expected
    frame = model_frame(case.turn.graph_context_receipt, case.turn.graph_context_execution)
    (support,) = frame['native_body_evidence']['excerpts']
    assert support['excerpt_handle'] == body_handle(read)
    assert support['text'] == expected.text
    assert ('Unselected private context.' in json.dumps(support)) == full
    assert case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id) == case.turn


def test_initial_discovery_reader_fence_has_no_row_rewrite(application_state_dsn, monkeypatch):
    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError
    from importlib import import_module
    cli.assert_at_head(dsn=application_state_dsn)
    monkeypatch.setattr(cli, '_alembic_head', lambda: '20261109_0144')
    with pytest.raises(ApplicationStateMigrationError):
        cli.assert_at_head(dsn=application_state_dsn)
    fence = import_module('application_state.migrations.versions.20261109_0145_initial_source_discovery')
    assert fence.upgrade() is None
    with pytest.raises(RuntimeError, match='older readers'):
        fence.downgrade()


@pytest.mark.parametrize('session', [False, True, 'prospective'])
def test_actual_driver_selected_native_support_reads_use_shared_claim(
    application_state_dsn, published_lane, monkeypatch, session, request
):
    request.getfixturevalue('native_read_admission_probes')
    context, record = published_case("plan", published_lane)
    record = execution(context.context_receipt_sha256, record.policy)
    query_context, result = query(published_lane, scope_mode="world")
    assert context.native_query == result

    def acquire(case):
        with host(case, query_context=query_context) as adapter:
            driver = PlanJevDriver(adapter)
            if session == 'prospective':
                from generationengine.types import DecisionResult
                from application_state.agent_conversation.jev_retrieval_contract import decode_selection
                step = case.steps[-1]
                dispatch = SimpleNamespace(parent=step.parent, authorization=step.auth,
                    selection=decode_selection(step.parent, DecisionResult.model_validate_json(step.proof['response_json'])),
                    selection_event=step.selection)
                driver.current = dispatch
                driver.apply(dispatch)
                assert driver.finished
                return
            driver._read_native("statement", [m.statement_id for m in result.matches])
            driver._read_native(
                "assertion", [m.assertion_id for m in result.assertion_matches]
            )
            assert driver._native_object_examined()

    def fence_factory(service, turn):
        fence = _ClaimFence(service, turn)
        request.addfinalizer(fence.stop)
        return fence
    case = sdk_case(
        application_state_dsn,
        context_record=(context, record),
        acquisitions=((record_candidates, acquire),),
        native='current' if session else False,
        readonly_session=session,
        fence_factory=fence_factory if session else None,
        post_read_plan='finish_if_selected_reads_succeed' if session == 'prospective' else None,
        include_final_decision=session != 'prospective',
    )
    if session == 'prospective':
        from application_state.agent_conversation.native_retrieval import NativeReadBatchConcludedV1
        concluded = case.turn.graph_context_execution.events[-1]
        assert type(concluded) is NativeReadBatchConcludedV1
        assert len(concluded.read_event_ids) == 2
        assert len(case.sent) == 2
    if session:
        assert case.fence.renewer._session is not None
        case.turn, error = case.fence.stop()
        assert error is None
    assert any(
        type(e) is t.NativePlanStatementReadObservedV1
        for e in case.turn.graph_context_execution.events
    )
    from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadObservedV2
    assert any(
        type(e) is NativePlanAssertionReadObservedV2
        for e in case.turn.graph_context_execution.events
    )
    assert (
        AgentConversationService().inspect_turn(
            world_id=case.turn.world_id, turn_id=case.turn.turn_id
        )
        == case.turn
    )
    if session:
        from application_state.agent_conversation.native_writer import model_input_frame
        recovered = case.service.inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id)
        assert model_input_frame(case.turn.graph_context_receipt, case.turn.graph_context_execution) == model_input_frame(
            recovered.graph_context_receipt, recovered.graph_context_execution)
        # Current-session acceptance stops at genuine recovered context. The
        # original variant below retains its separate legacy writer fixture.
        return

    from tests.application_state.test_surface_native_completion import (
        completed_input,
        finish,
    )

    def rows(writer):
        return [
            dict(
                kind="native_statement_report",
                text="A reported that B fled, with uncertainty.",
                statement_handles=[
                    writer.frame["native_statements"]["statements"][0][
                        "statement_handle"
                    ]
                ],
            ),
            dict(
                kind="native_assertion_claim",
                text="The Graph preserves a provisional speculative belief.",
                assertion_handles=[
                    r["assertion_handle"]
                    for r in writer.frame["native_assertions"]["assertions"]
                ],
            ),
        ]

    writer = completed_input(application_state_dsn, acquired=case, answer_rows=rows)
    from apps.live_control_server.services import native_graph_reads

    monkeypatch.setattr(
        native_graph_reads,
        "read_selected",
        lambda *_: pytest.fail("Late read reached Core"),
    )

    def reject_late_read():
        before = writer.turn
        with host(writer, query_context=query_context) as adapter:
            with pytest.raises(
                (ApplicationStateValidationError, ApplicationStateConflictError)
            ):
                PlanJevDriver(adapter)._read_native(
                    "statement", [result.matches[0].statement_id]
                )
        assert writer.turn == before

    reject_late_read()  # writer has already consumed the exact read prefix
    completed = finish(writer)
    writer.turn = completed
    reject_late_read()  # completed turns cannot grant new acquisition
    assert completed.completion.native_clause_citations
    assert completed.completion.native_assertion_citations
    assert all(
        c.read_revision_id == result.authority.revision_id
        for c in completed.completion.native_assertion_citations
    )
    assert (
        AgentConversationService().inspect_turn(
            world_id=completed.world_id, turn_id=completed.turn_id
        )
        == completed
    )
    assert finish(writer) == completed and len(writer.writer_calls) == 1


@pytest.mark.parametrize("full", [False, True])
def test_actual_source_navigator_and_shared_writer_deliver_exact_corpus_citation(
    application_state_dsn, lane, full
):
    from tests.test_surface_native_writer import body_case
    from tests.test_native_corpus_source_access import GM
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import (
        prepare_native_source_context,
    )
    from tests.application_state.test_surface_native_completion import (
        completed_input,
        finish,
    )

    context, record, _ = body_case("plan", lane, full=full)
    record = execution(context.context_receipt_sha256, record.policy)
    source_context = prepare_native_source_context(
        managed_world_id="managed",
        principal=GM,
        repository=lane.repo,
        resolve_identity=lambda _: lane.bound,
    )
    assert source_context.authority == context.source_authority

    def offered(case):
        with host(case, source_context=source_context) as adapter:
            driver = PlanJevDriver(adapter)
            return driver.native_sources.offered()

    def extent(case):
        prefix = "native-full-document:" if full else "native-body:"
        return tuple(row for row in offered(case) if row.handle.startswith(prefix))[:1]

    def acquire(case):
        from application_state.agent_conversation.plan_jev_decision import (
            current_selection,
        )

        with host(case, source_context=source_context) as adapter:
            driver = PlanJevDriver(adapter)
            driver.native_sources.select(current_selection(case.turn).selected_handles)
            assert driver.native_sources.examined()

    case = sdk_case(
        application_state_dsn,
        context_record=(context, record),
        acquisitions=((offered, acquire), (extent, acquire)),
    )

    def rows(writer):
        return [
            dict(
                kind="native_body_claim",
                text="The check revealed an origin beyond this plane.",
                excerpt_handles=[
                    row["excerpt_handle"]
                    for row in writer.frame["native_body_evidence"]["excerpts"]
                ],
            )
        ]

    writer = completed_input(application_state_dsn, acquired=case, answer_rows=rows)
    completed = finish(writer)
    (citation,) = completed.completion.native_body_citations
    assert citation.selector_policy == (
        "native_full_document_v1" if full else "markdown_sections_v1"
    )
    assert ("Unselected private context." in writer.prepared.body.decode()) == full
    assert completed.completion.native_assertion_citations == []
    assert (
        AgentConversationService().inspect_turn(
            world_id=completed.world_id, turn_id=completed.turn_id
        )
        == completed
    )
    assert finish(writer) == completed and len(writer.writer_calls) == 1


@pytest.mark.parametrize("invalid", ["foreign", "unselected", "stale"])
def test_rejected_selected_read_never_reaches_core(
    application_state_dsn, published_lane, monkeypatch, invalid
):
    from apps.live_control_server.services import native_graph_reads

    context, record = published_case("plan", published_lane)
    record = execution(context.context_receipt_sha256, record.policy)
    query_context, result = query(published_lane, scope_mode="world")
    monkeypatch.setattr(
        native_graph_reads,
        "read_selected",
        lambda *_: pytest.fail("Rejected grant reached Core"),
    )

    class RejectedReadProbeComplete(Exception):
        pass

    def selected(case):
        if invalid == "unselected":
            return [RetrievalCandidate(handle="other-navigation", label="Unrelated navigation", kind="navigation")]
        return record_candidates(case)

    def acquire(case):
        before = case.turn
        with host(case, query_context=query_context) as adapter:
            driver = PlanJevDriver(adapter)
            with pytest.raises(
                (ApplicationStateValidationError, ApplicationStateConflictError)
            ):
                if invalid == "stale":
                    case.service.authorize_native_read(
                        before.world_id,
                        before.conversation_id,
                        before.turn_id,
                        expected_revision=before.revision - 1,
                        expected_attempt=before.attempt,
                        event_id=uuid4(),
                        record_kind="statement",
                        record_ids=(result.matches[0].statement_id,),
                    )
                else:
                    driver._read_native(
                        "assertion" if invalid == "unselected" else "statement",
                        [
                            result.assertion_matches[0].assertion_id
                            if invalid == "unselected"
                            else "foreign"
                        ],
                    )
        assert case.turn == before
        assert (
            case.service.inspect_turn(world_id=before.world_id, turn_id=before.turn_id)
            == before
        )

        # Stop at the rejected read. An actually selected object deliberately
        # remains unacquired; the next provider must not bypass that obligation.
        raise RejectedReadProbeComplete

    with pytest.raises(RejectedReadProbeComplete):
        sdk_case(
            application_state_dsn,
            context_record=(context, record),
            acquisitions=((selected, acquire),),
        )


def test_changed_native_binding_keeps_unresolved_grant_and_cannot_retry(
    application_state_dsn, published_lane
):
    context, record = published_case("plan", published_lane)
    record = execution(context.context_receipt_sha256, record.policy)
    query_context, result = query(published_lane, scope_mode="world")
    query_context = replace(query_context, resolve_binding=lambda _: object())
    cases = []

    def acquire(case):
        cases.append(case)
        with host(case, query_context=query_context) as adapter:
            driver = PlanJevDriver(adapter)
            with pytest.raises(ValueError, match="binding changed"):
                driver._read_native("statement", [result.matches[0].statement_id])
            with pytest.raises(ValueError, match="cannot be reacquired"):
                driver._read_native("statement", [result.matches[0].statement_id])
            # No follow-up decision or writer may launder an unsettled grant.
            driver._native_object_examined()

    with pytest.raises(ValueError, match="must settle"):
        sdk_case(
            application_state_dsn,
            context_record=(context, record),
            acquisitions=((record_candidates, acquire),),
        )
    (case,) = cases
    events = case.turn.graph_context_execution.events
    assert sum(type(e) is t.NativePlanStatementReadAuthorizedV1 for e in events) == 1
    assert not any(type(e) is t.NativePlanStatementReadObservedV1 for e in events)
    assert case.turn.status == "running" and case.turn.completion is None
    assert (
        case.service.inspect_turn(
            world_id=case.turn.world_id, turn_id=case.turn.turn_id
        )
        == case.turn
    )


def test_unavailable_assertion_settles_as_gap_without_fabricated_evidence(
    application_state_dsn, published_lane, monkeypatch
):
    from apps.live_control_server.services import native_graph_reads
    from tests.application_state.test_surface_native_completion import (
        completed_input,
        finish,
    )

    context, record = published_case("plan", published_lane)
    record = execution(context.context_receipt_sha256, record.policy)
    query_context, result = query(published_lane, scope_mode="world")
    monkeypatch.setattr(
        native_graph_reads,
        "open_admitted_native_text",
        lambda *_: SimpleNamespace(status="unavailable"),
    )

    def acquire(case):
        with host(case, query_context=query_context) as adapter:
            driver = PlanJevDriver(adapter)
            if result.matches:
                driver._read_native("statement", [m.statement_id for m in result.matches])
            driver._read_native(
                "assertion", [m.assertion_id for m in result.assertion_matches]
            )
            assert "native_assertion_support_unavailable" in driver.gaps
            from application_state.agent_conversation.native_plan_assertions import object_record_ids
            affected = [c for c in driver._native_object_examined()
                if object_record_ids(result, (c.handle,), assertion=True)]
            assert affected and all(
                ": partial;" in c.kind or ": unavailable;" in c.kind for c in affected
            )  # Other objects can retain readable qualified statements without assertions.

    case = sdk_case(
        application_state_dsn,
        context_record=(context, record),
        acquisitions=((record_candidates, acquire),),
    )
    observed = [
        e
        for e in case.turn.graph_context_execution.events
        if type(e) is t.NativePlanAssertionReadObservedV1
    ]
    assert (
        len(observed) == 1 and observed[0].status == "partial" and not observed[0].reads
    )
    assert set(observed[0].unavailable_assertion_ids) == {
        m.assertion_id for m in result.assertion_matches
    }
    writer = completed_input(
        application_state_dsn, acquired=case, answer_rows=lambda _: []
    )
    assert not writer.frame["native_assertions"]["assertions"]
    completed = finish(writer)
    assert not completed.completion.native_assertion_citations
    assert completed.completion.answer_context_status == "insufficient_evidence"
    assert any(
        type(s) is t.SurfaceLimitationV1 and s.code == "partial_retrieval"
        for s in completed.completion.answer_segments
    )
    assert (
        case.service.inspect_turn(
            world_id=completed.world_id, turn_id=completed.turn_id
        )
        == completed
    )


@pytest.mark.parametrize('mixed', [False, True])
@pytest.mark.parametrize('question,scoped', [('What did the check reveal in session 8?',True),
    ('What did the check reveal?',False), ('What did the check reveal in session 99?',False)])
def test_native_scope_expands_through_actual_sdk_reload_and_exact_core_read(
    application_state_dsn, lane, monkeypatch, mixed, question, scoped
):
    from tests.test_surface_native_writer import body_case, BODY
    from tests.test_native_corpus_source_access import GM, admit
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from apps.live_control_server.services import native_source_display
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
    from application_state.agent_conversation.native_corpus import NativeBodyReadObservedV1

    admit(lane, 'second', body=BODY)
    context, record, _ = body_case('plan', lane)
    record = execution(context.context_receipt_sha256, record.policy)
    source_context = prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _:lane.bound)
    assert source_context.authority == context.source_authority
    def labels(items, world_id):
        return [dict(label='Session '+('8' if item.origin.object_id == 'first' else '9'),
            kind='recap', status='available', origin_matches_current_metadata=True,
            campaign_id='longmont-c1', session_id='session-'+('8' if item.origin.object_id == 'first' else '9'))
            for item in items]
    monkeypatch.setattr(native_source_display, 'source_display_metadata', labels)
    retained = {'expansion':None}
    search_first = scoped and not mixed
    original_head = lane.repo.get_head('world:test')

    def narrow(case):
        with host(case, source_context=source_context) as adapter:
            nav = PlanJevDriver(adapter).native_sources
            rows = nav.offered()
            expansions = [row for row in rows if row.handle.startswith('native-corpus-expand:')]
            assert len(expansions) == int(scoped)
            direct = [row for row in rows if row.handle.startswith('native-direct-source:')]
            assert len(direct) == (1 if scoped else 2)
            if search_first:
                sections = [row for row in rows if row.handle.startswith('native-body:')]
                assert sections and all('Session 8' in row.label for row in sections)
            selected = next(row for row in direct if 'Session 8' in row.label)
            retained['outside_artifact'] = next(pair[0] for pair,display in nav._source_display.items() if display.get('session_id')=='session-9')
            retained['expansion'] = expansions[0].handle if expansions else None
            return (expansions[0], selected) if scoped and mixed else tuple(expansions) if scoped else (selected,)

    def apply(case):
        with host(case, source_context=source_context) as adapter:
            driver = PlanJevDriver(adapter)
            step = case.steps[-1]
            selected = SimpleNamespace(operation=step.selection.operation,
                selected_handles=tuple(step.selection.selected_handles))
            dispatch = SimpleNamespace(parent=step.parent, authorization=step.auth, selection=selected)
            driver.current = dispatch
            if search_first and retained['expansion'] in selected.selected_handles:
                # Parent/selection are already durable. Naming can disappear on
                # reload without revoking this acknowledged navigation choice.
                monkeypatch.setattr(native_source_display, 'source_display_metadata',
                    lambda items,_:[dict(status='unavailable',kind='recap',label=None,
                        campaign_id=None,session_id=None,origin_matches_current_metadata=None) for item in items])
                driver = PlanJevDriver(adapter)
                driver.current = dispatch
            before = tuple(adapter.fence.turn.graph_context_execution.events)
            if retained['expansion'] in selected.selected_handles:
                for parent in (step.parent.model_copy(update={'request_id':uuid4()}),
                        step.parent.model_copy(update={'candidates':()})):
                    dispatch.parent = parent
                    with pytest.raises(ValueError):
                        driver.apply(dispatch)
                dispatch.parent = step.parent
                actual_turn=adapter.fence.renewer._turn
                try:
                    adapter.fence.renewer._turn=actual_turn.model_copy(update={'attempt':actual_turn.attempt+1})
                    with pytest.raises(ValueError, match='another frozen scope'):
                        driver.apply(dispatch)
                finally:
                    adapter.fence.renewer._turn=actual_turn
                assert tuple(adapter.fence.turn.graph_context_execution.events)==before
            handles = selected.selected_handles
            selected.selected_handles = (*handles, 'native-corpus-expand:forged')
            with pytest.raises(ValueError, match='no longer current'):
                driver.apply(dispatch)
            selected.selected_handles = handles
            assert tuple(adapter.fence.turn.graph_context_execution.events) == before
            driver.apply(dispatch)
            after = tuple(adapter.fence.turn.graph_context_execution.events)
            if scoped and not mixed and retained['expansion'] in selected.selected_handles:
                assert after == before  # Expansion alone grants/reads nothing.
                monkeypatch.setattr(native_source_display, 'source_display_metadata', labels)
            elif any(handle.startswith('native-corpus-search:') for handle in selected.selected_handles):
                assert not any(isinstance(event,NativeBodyReadObservedV1) for event in after[len(before):])
            else:
                reads = [event for event in after[len(before):] if isinstance(event, NativeBodyReadObservedV1)]
                assert len(reads) == 1 and reads[0].excerpt is not None
            assert any(type(event) is NativeRetrievalSelectedV1 for event in after)

    def broader(case):
        case.turn = AgentConversationService().inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id)
        with host(case, source_context=source_context) as adapter:
            nav = PlanJevDriver(adapter).native_sources
            rows = nav.offered()
            assert all(not row.handle.startswith('native-corpus-expand:') for row in rows)
            direct = [row for row in rows if row.handle.startswith('native-direct-source:')]
            assert len(direct) == (1 if mixed or not scoped else 2)
            if search_first:
                # Original source IDs/catalog pins survive unavailable names.
                unseen_pair = next(pair for pair,display in nav._source_display.items()
                    if pair[0] == retained['outside_artifact'])
                _,catalog_search,_,_ = nav._events()
                catalog = next(c for c in catalog_search.catalogs
                    if c.source.artifact.source_artifact_id == unseen_pair[0])
                return tuple(row for row in rows if row.handle.startswith('native-body:'+catalog.catalog_sha256+':'))
            return tuple(row for row in direct if 'Session 9' in row.label)

    def search(case):
        with host(case, source_context=source_context) as adapter:
            return tuple(row for row in PlanJevDriver(adapter).native_sources.offered()
                if row.handle.startswith('native-corpus-search:'))

    acquisitions = (((search,apply),) if search_first else ()) + ((narrow,apply),(broader,apply))
    case = sdk_case(application_state_dsn, context_record=(context,record), native=True,
        question=question, acquisitions=acquisitions)
    from tests.application_state.test_surface_native_completion import completed_input, finish
    def answer(writer):
        return [dict(kind='native_body_claim', text='The check revealed an origin beyond this plane.',
            excerpt_handles=[row['excerpt_handle'] for row in writer.frame['native_body_evidence']['excerpts']])]
    writer = completed_input(application_state_dsn, acquired=case, answer_rows=answer)
    completed = finish(writer)
    assert completed.completion.native_body_citations
    assert all(c.selector_policy == ('markdown_sections_v1' if search_first else 'native_full_document_v1')
        for c in completed.completion.native_body_citations)

    assert lane.repo.get_head('world:test') == original_head


def test_native_expansion_fence_rejects_older_reader_without_row_rewrite(application_state_dsn, monkeypatch):
    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError
    from importlib import import_module
    cli.assert_at_head(dsn=application_state_dsn)
    monkeypatch.setattr(cli, '_alembic_head', lambda:'20261106_0121')
    with pytest.raises(ApplicationStateMigrationError):
        cli.assert_at_head(dsn=application_state_dsn)
    fence = import_module('application_state.migrations.versions.20261107_0122_native_candidate_expansion')
    assert fence.upgrade() is None
    with pytest.raises(RuntimeError, match='Older readers'):
        fence.downgrade()


def test_native_graph_objects_survive_source_scope_and_share_exact_expansion_batch(
    application_state_dsn, published_lane, monkeypatch
):
    import json
    from hashlib import sha256
    from tests.test_native_direct_source_selection import install_recap_passage_reader
    from tests.test_source_statements import GM, NOW
    from tests.test_surface_native_context import seal
    from application_state.agent_conversation.native_corpus import NativeBodyReadObservedV1
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
    from apps.live_control_server.services import native_source_display
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from graph_memory.vnext.domain_runtime import dungeonbuddy_world_domain_contract, dungeonbuddy_dnd5e_custom_predicate_profile, GM_LABEL
    from application_state.agent_conversation.plan_jev_decision import current_selection

    world = published_lane.world.world_id
    view_type = type(published_lane.repo.open_native_source_view(world))
    install_recap_passage_reader(monkeypatch, view_type, [])
    for name in ('session-8','session-9'):
        body = ('---\ntitle: Fixture recap\n---\n\nB fled through the garden gate.\n\n'
                'Later the village watch found an unrelated shipment by the river.\n')
        raw = body.encode()
        digest = sha256(raw).hexdigest()
        publish_native_text_source_evidence(repository=published_lane.repo,
            domain_contract=dungeonbuddy_world_domain_contract(), semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),
            request=NativeTextSourceAdmissionV1(space_id=world,admission_id=name,
                expected_parent_revision_id=published_lane.repo.get_head(world).head_revision_id,
                created_at=NOW,body_text=body,expected_body_sha256=digest,
                source_classification='dungeonbuddy.source:session_recap',authority='primary',
                visibility={'kind':'labels_any','labels':[GM_LABEL]},
                origin={'namespace':'test.scope','object_id':name,'revision_id':'1'},
                spans=_recap_source_spans(body, raw, digest)))
    binding = SimpleNamespace(managed_world_id=world,native_world_id=world,binding_version=1,provisioning_id='scope-fixture')
    source_context = prepare_native_source_context(managed_world_id=world,principal=GM,
        repository=published_lane.repo,resolve_identity=lambda _:binding)
    graph_context, graph_query = query(published_lane,text='What did B do in session 8?',scope_mode='world')
    context, record = published_case('plan',published_lane)
    wire = context.model_dump(mode='json',by_alias=True)
    wire['source_authority'] = source_context.authority.model_dump(mode='json')
    wire['native_query'] = graph_query.model_dump(mode='json',by_alias=True)
    context = type(context).model_validate_json(json.dumps(seal(wire)))
    policy = record.policy.model_copy(update={
        'action':record.policy.action.model_copy(update={'intent':record.policy.action.intent.model_copy(update={'message':graph_query.question})}),
        'source_authority_sha256':t.canonical_sha256(context.source_authority),'native_query_sha256':t.canonical_sha256(graph_query)})
    record = execution(context.context_receipt_sha256,policy)
    def labels(items, _):
        return [dict(label=item.origin.object_id,kind='recap' if item.origin.namespace=='test.scope' else 'worldbuilding',
            status='available',origin_matches_current_metadata=True,campaign_id='c1',
            session_id=item.origin.object_id if item.origin.namespace=='test.scope' else None) for item in items]
    monkeypatch.setattr(native_source_display,'source_display_metadata',labels)
    graph_handles = set()
    def select(case):
        with host(case,query_context=graph_context,source_context=source_context) as adapter:
            driver = PlanJevDriver(adapter)
            rows = driver.offered()
            objects = driver._native_object_candidates()
            assert objects and {row.handle for row in objects} <= {row.handle for row in rows}
            graph_handles.update(row.handle for row in objects)
            expansion = next(row for row in rows if row.handle.startswith('native-corpus-expand:'))
            return (expansion,objects[0])
    def apply(case):
        with host(case,query_context=graph_context,source_context=source_context) as adapter:
            adapter.broker_graph_operation=lambda *_:pytest.fail('Native scope expansion reached classic Graph broker')
            driver = PlanJevDriver(adapter)
            step = case.steps[-1]
            selection = current_selection(case.turn)
            before = tuple(adapter.fence.turn.graph_context_execution.events)
            dispatch = SimpleNamespace(parent=step.parent,authorization=step.auth,
                selection=SimpleNamespace(operation=selection.operation,selected_handles=tuple(selection.selected_handles)))
            driver.current=dispatch
            driver.apply(dispatch)
            added=adapter.fence.turn.graph_context_execution.events[len(before):]
            if set(selection.selected_handles)&graph_handles:
                assert any(isinstance(event,(t.NativePlanStatementReadObservedV1,t.NativePlanAssertionReadObservedV1)) for event in added)
                assert not any(isinstance(event,NativeBodyReadObservedV1) for event in added)
            else:
                assert any(isinstance(event,NativeBodyReadObservedV1) and event.excerpt is not None for event in added)
    def wider(case):
        case.turn=AgentConversationService().inspect_turn(world_id=world,turn_id=case.turn.turn_id)
        with host(case,query_context=graph_context,source_context=source_context) as adapter:
            return tuple(row for row in PlanJevDriver(adapter).offered()
                if row.handle.startswith('native-direct-source:') and 'session-9' in row.label)
    original_head=published_lane.repo.get_head(world)
    case=sdk_case(application_state_dsn,context_record=(context,record),native=True,
        acquisitions=((select,apply),(wider,apply)))
    assert any(isinstance(event,NativeBodyReadObservedV1) for event in case.turn.graph_context_execution.events)
    assert published_lane.repo.get_head(world)==original_head


@pytest.mark.parametrize('keyword,corrupt_focus', [('origin',None),('private',None),('unicorn',None),(None,None),
    ('origin','label'),('origin','handle'),('origin','duplicate')])
def test_keyword_first_view_reloads_and_broad_recovery_reads_excluded_source_section(
    application_state_dsn, lane, monkeypatch, keyword, corrupt_focus
):
    from tests.test_surface_native_writer import body_case
    from tests.test_native_corpus_source_access import GM
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from application_state.agent_conversation.native_source_keywords import KEYWORD_KIND, RETAINED_KEYWORD_KIND
    from generationengine import GenerationEngineError
    import json
    from application_state.agent_conversation.native_corpus import NativeBodyReadObservedV1
    from application_state.agent_conversation.native_retrieval import NativeRetrievalSelectedV1
    context, record, _ = body_case('plan', lane)
    record = execution(context.context_receipt_sha256, record.policy)
    source_context = prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _:lane.bound)
    original_head = lane.repo.get_head('world:test')
    retained = {}

    def search_and_hint(case):
        retained['case'] = case
        with host(case, source_context=source_context) as adapter:
            nav = PlanJevDriver(adapter).native_sources
            rows = nav.offered()
            selected = [row for row in rows if row.handle.startswith('native-corpus-search:')]
            assert len(selected) == 1
            hints = [row for row in rows if row.kind == KEYWORD_KIND]
            assert hints
            if keyword:
                chosen = next(row for row in hints if row.label == repr(keyword))
                retained['hint'] = chosen.handle
                selected.append(chosen)
            return selected

    def apply(case):
        with host(case, source_context=source_context) as adapter:
            driver = PlanJevDriver(adapter)
            step = case.steps[-1]
            dispatch = SimpleNamespace(parent=step.parent, authorization=step.auth,
                selection=SimpleNamespace(operation=step.selection.operation,
                    selected_handles=tuple(step.selection.selected_handles)))
            driver.current = dispatch
            before = tuple(adapter.fence.turn.graph_context_execution.events)
            if retained.get('hint') in dispatch.selection.selected_handles:
                for parent in (step.parent.model_copy(update={'request_id':uuid4()}),
                        step.parent.model_copy(update={'candidates':()})):
                    dispatch.parent = parent
                    with pytest.raises(ValueError):
                        driver.apply(dispatch)
                dispatch.parent = step.parent
                actual = adapter.fence.renewer._turn
                try:
                    adapter.fence.renewer._turn = actual.model_copy(update={'attempt':actual.attempt+1})
                    with pytest.raises(ValueError, match='another frozen scope'):
                        driver.apply(dispatch)
                finally:
                    adapter.fence.renewer._turn = actual
                assert tuple(adapter.fence.turn.graph_context_execution.events) == before
            driver.apply(dispatch)
            if any(h.startswith('native-corpus-expand:') for h in dispatch.selection.selected_handles):
                assert tuple(adapter.fence.turn.graph_context_execution.events) == before
            if any(h.startswith('native-corpus-search:') for h in dispatch.selection.selected_handles):
                assert not any(isinstance(e, NativeBodyReadObservedV1)
                    for e in adapter.fence.turn.graph_context_execution.events[len(before):])

    def narrowed(case):
        case.turn = AgentConversationService().inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id)
        with host(case, source_context=source_context) as adapter:
            nav = PlanJevDriver(adapter).native_sources
            rows = nav.offered()
            assert not any(row.kind == KEYWORD_KIND for row in rows)
            sections = [row for row in rows if row.handle.startswith('native-body:')]
            expand = [row for row in rows if row.handle.startswith('native-corpus-expand:')]
            focused = keyword in {'origin','private'}
            assert len(sections) == (1 if focused else 2)
            assert len(expand) == int(focused)
            # Full-source access survives even when sections are prioritized.
            assert any(row.handle.startswith('native-direct-source:') for row in rows)
            return expand if focused else sections

    def recovered(case):
        case.turn = AgentConversationService().inspect_turn(world_id=case.turn.world_id, turn_id=case.turn.turn_id)
        with host(case, source_context=source_context) as adapter:
            rows = PlanJevDriver(adapter).native_sources.offered()
            assert not any(row.handle.startswith('native-corpus-expand:') for row in rows)
            sections = [row for row in rows if row.handle.startswith('native-body:')]
            if keyword in {'origin','private'}:
                assert len(sections) == 2
                return sections
            assert not sections  # Already acquired when no positive keyword existed.
            return ()

    def examined(case):
        with host(case, source_context=source_context) as adapter:
            rows = list(PlanJevDriver(adapter).native_sources.examined())
            focus = [row for row in rows if row.kind == RETAINED_KEYWORD_KIND]
            if focus and corrupt_focus:
                if corrupt_focus == 'duplicate':
                    rows.append(focus[0])
                else:
                    changes = {'label':'private'} if corrupt_focus == 'label' else {'handle':'native-corpus-keyword:'+'0'*64}
                    rows = [row.model_copy(update=changes) if row is focus[0] else row for row in rows]
            return rows

    def execute():
        return sdk_case(application_state_dsn, context_record=(context,record), native=True,
            question='Find origin and private unicorn', examined=examined,
            acquisitions=((search_and_hint,apply),(narrowed,apply)) +
                (((recovered,apply),) if keyword in {'origin','private'} else ()))
    if corrupt_focus:
        from application_state.agent_conversation import native_retrieval
        verify=native_retrieval.verify_input
        def capture_admission(*args,**kwargs):
            try:return verify(*args,**kwargs)
            except ValueError as error:
                retained['admission_error']=str(error)
                raise
        monkeypatch.setattr(native_retrieval,'verify_input',capture_admission)
        with pytest.raises((GenerationEngineError,ValueError)) as caught:
            execute()
        errors=[];error=caught.value
        while error is not None:
            errors.append(str(error));error=error.__cause__
        # The generic fixture's known-not-sent callback can fail after rejected
        # authorization. Assert the actual owning boundary, not that wrapper.
        errors.append(retained.get('admission_error',''))
        assert any('keyword focus' in error.lower() for error in errors), errors
        case=retained['case']
        stored=case.service.inspect_turn(world_id=case.turn.world_id,turn_id=case.turn.turn_id)
        assert not any(isinstance(e,NativeBodyReadObservedV1) for e in stored.graph_context_execution.events)
        assert lane.repo.get_head('world:test') == original_head
        return
    case = execute()
    seen_focus=False
    for step,sent in zip(case.steps,case.sent):
        if step.semantic:continue
        wire=json.loads(sent.content);focus=[c for c in step.parent.examined_candidates if c.kind==RETAINED_KEYWORD_KIND]
        assert len(wire['questions']) == len(step.parent.candidates)+1
        assert all(c['kind'] != RETAINED_KEYWORD_KIND for c in wire['state'].get('examined_subjects',[]))
        if focus:
            seen_focus=True
            assert wire['state']['selected_content_keywords'] == [keyword]
        else:
            assert 'selected_content_keywords' not in wire['state']
    assert seen_focus == (keyword in {'origin','private'})
    selections = [e for e in case.turn.graph_context_execution.events if type(e) is NativeRetrievalSelectedV1]
    assert all(e.operation != 'select_candidates' or any(not h.startswith('native-corpus-keyword:')
        for h in e.selected_handles) for e in selections)
    from tests.application_state.test_surface_native_completion import completed_input, finish
    def answer(writer):
        return [dict(kind='native_body_claim', text='The check revealed an origin beyond this plane.',
            excerpt_handles=[row['excerpt_handle'] for row in writer.frame['native_body_evidence']['excerpts']])]
    writer=completed_input(application_state_dsn, acquired=case, answer_rows=answer)
    assert 'selected_content_keywords' not in json.dumps(writer.frame)
    completed = finish(writer)
    assert completed.completion.native_body_citations
    assert lane.repo.get_head('world:test') == original_head


def test_keyword_reader_fence_has_no_row_rewrite(application_state_dsn, monkeypatch):
    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError
    from importlib import import_module
    cli.assert_at_head(dsn=application_state_dsn)
    monkeypatch.setattr(cli, '_alembic_head', lambda:'20261107_0122')
    with pytest.raises(ApplicationStateMigrationError):
        cli.assert_at_head(dsn=application_state_dsn)
    fence = import_module('application_state.migrations.versions.20261107_0123_native_keyword_choices')
    assert fence.upgrade() is None
    with pytest.raises(RuntimeError, match='Older readers'):
        fence.downgrade()


def test_actual_sdk_keyword_only_vote_finishes_without_source_acquisition(application_state_dsn, lane):
    from tests.test_surface_native_writer import body_case
    from tests.test_native_corpus_source_access import GM
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    from application_state.agent_conversation.native_source_keywords import KEYWORD_KIND
    from application_state.agent_conversation.native_corpus import NativeBodySearchAuthorizedV1, NativeBodyReadAuthorizedV1
    context, record, _ = body_case('plan', lane)
    record = execution(context.context_receipt_sha256, record.policy)
    source_context = prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _:lane.bound)
    def hints(case):
        with host(case, source_context=source_context) as adapter:
            return tuple(row for row in PlanJevDriver(adapter).native_sources.offered() if row.kind == KEYWORD_KIND)
    def finish_without_read(case):
        with host(case, source_context=source_context) as adapter:
            driver = PlanJevDriver(adapter)
            step = case.steps[-1]
            assert step.selection.operation == 'finish_retrieval' and not step.selection.selected_handles
            dispatch = SimpleNamespace(parent=step.parent, authorization=step.auth,
                selection=SimpleNamespace(operation=step.selection.operation, selected_handles=()))
            driver.current = dispatch
            before = tuple(adapter.fence.turn.graph_context_execution.events)
            driver.apply(dispatch)
            assert driver.finished  # The ordinary driver's while loop stops here.
            assert tuple(adapter.fence.turn.graph_context_execution.events) == before
            assert driver.offered() == ()
    case = sdk_case(application_state_dsn, context_record=(context,record), native=True,
        question='Find an origin', acquisitions=((hints,finish_without_read),), include_final_decision=False)
    assert not any(isinstance(e,(NativeBodySearchAuthorizedV1,NativeBodyReadAuthorizedV1))
        for e in case.turn.graph_context_execution.events)


def test_explicit_acquired_source_is_not_replaced_by_keyword_classification(lane):
    from tests.test_surface_native_writer import body_case
    from application_state.agent_conversation.native_writer import model_frame
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation
    context, record, read = body_case('plan', lane)
    turn = SimpleNamespace(user_text='What did that source say?', graph_context_receipt=context,
        graph_context_execution=record)
    from tests.test_native_corpus_source_access import GM
    from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
    source_context = prepare_native_source_context(managed_world_id='managed', principal=GM,
        repository=lane.repo, resolve_identity=lambda _:lane.bound)
    nav = NativeBodyNavigation(SimpleNamespace(fence=SimpleNamespace(turn=turn), native_corpus_context=source_context))
    before = model_frame(context, record)
    assert before['native_body_evidence']['excerpts']
    assert nav._keyword_offers() == ()
    assert model_frame(context, record) == before


def test_retained_keyword_focus_reader_fence_has_no_row_rewrite(application_state_dsn, monkeypatch):
    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError
    from importlib import import_module
    cli.assert_at_head(dsn=application_state_dsn)
    monkeypatch.setattr(cli,'_alembic_head',lambda:'20261107_0123')
    with pytest.raises(ApplicationStateMigrationError):cli.assert_at_head(dsn=application_state_dsn)
    fence=import_module('application_state.migrations.versions.20261107_0124_native_keyword_focus')
    assert fence.upgrade() is None
    with pytest.raises(RuntimeError,match='Older readers'):fence.downgrade()

def test_source_append_connection_reuse_preserves_independent_commits(application_state_dsn):
    from contextlib import nullcontext

    import psycopg
    from application_state.agent_conversation.service import (
        _execution_append_transaction,
        reuse_source_append_connection,
    )

    with psycopg.connect(application_state_dsn) as observer:
        observer.execute("CREATE TABLE source_append_commit_witness (sequence integer PRIMARY KEY)")
    with reuse_source_append_connection():
        with _execution_append_transaction(lambda _: nullcontext(), source_append=True) as first:
            first.execute("INSERT INTO source_append_commit_witness VALUES (1)")
        with psycopg.connect(application_state_dsn) as observer:
            assert observer.execute("SELECT sequence FROM source_append_commit_witness").fetchall() == [(1,)]

        with pytest.raises(RuntimeError, match="failed source read"):
            with _execution_append_transaction(lambda _: nullcontext(), source_append=True) as second:
                assert second is first
                second.execute("INSERT INTO source_append_commit_witness VALUES (2)")
                raise RuntimeError("failed source read")

        with psycopg.connect(application_state_dsn) as observer:
            assert observer.execute("SELECT sequence FROM source_append_commit_witness").fetchall() == [(1,)]
    assert first.closed


def test_turn_connection_reuse_keeps_transactions_and_scopes_independent(application_state_dsn):
    from concurrent.futures import ThreadPoolExecutor
    from contextlib import nullcontext
    from contextvars import copy_context
    from application_state.storage_observation import observe_storage
    from application_state.agent_conversation.service import (
        AgentConversationService, _execution_append_transaction, reuse_turn_connection,
    )

    authorized = []
    service = AgentConversationService(
        authorize_transaction=lambda conn, **kw: authorized.append(conn),
    )

    def independent():
        with service._transaction() as other:
            return other

    with reuse_turn_connection():
        inherited = copy_context()
        with service._transaction() as first:
            first.execute("CREATE TABLE turn_commit_witness (id integer PRIMARY KEY)")
            assert independent() is not first
        with pytest.raises(RuntimeError, match="rollback"):
            with _execution_append_transaction(lambda _: nullcontext()) as second:
                assert second is first
                second.execute("INSERT INTO turn_commit_witness VALUES (1)")
                raise RuntimeError("rollback")
        with observe_storage() as metrics, service._transaction() as third:
            assert third is first
            assert third.execute("SELECT * FROM turn_commit_witness").fetchall() == []
        assert metrics["sql_select"].count == 1
        assert metrics["commit"].count == 1
        assert "connection" not in metrics
        assert authorized.count(first) == 2
        with ThreadPoolExecutor(max_workers=1) as worker:
            assert worker.submit(inherited.run, independent).result() is not first
        with reuse_turn_connection():
            nested = independent()
            assert nested is not first
        assert nested.closed
        assert independent() is first
    assert first.closed
    assert inherited.run(independent).closed


@pytest.mark.parametrize("fail", [False, True])
def test_idle_turn_warmup_is_read_only_and_preserves_an_existing_session(application_state_dsn, monkeypatch, fail):
    from application_state.agent_conversation import service

    idle = service.IdleTurnConnection()
    probes = []
    opened = []
    connect = service.connect

    def track(*args, **kwargs):
        conn = connect(*args, **kwargs)
        opened.append(conn)
        execute = conn.execute

        def check(query, *args, **kwargs):
            if "validate_turn_row" in str(query):
                probes.append(conn)
                assert execute("SHOW transaction_read_only").fetchone() == ("on",)
                if fail:
                    raise RuntimeError("probe failed")
                result = execute(query, *args, **kwargs)
                assert result.rowcount == 6
                return result
            return execute(query, *args, **kwargs)

        monkeypatch.setattr(conn, "execute", check)
        return conn

    monkeypatch.setattr(service, "connect", track)
    try:
        if fail:
            with pytest.raises(RuntimeError, match="probe failed"):
                idle.warm_admission()
            assert opened[0].closed
            with service.reuse_turn_connection(idle=idle), service._turn_write() as conn:
                assert conn is opened[1]
                assert conn.execute("SELECT 1").fetchone() == (1,)
            return
        idle.warm_admission()
        idle.warm_admission()
        assert probes == opened and len(probes) == 2
        assert opened[1].closed
        with service.reuse_turn_connection(idle=idle), service._turn_write() as conn:
            assert conn is opened[0]
            assert conn.execute("SHOW transaction_read_only").fetchone() == ("off",)
            assert conn.execute("SELECT count(*) FROM agent.turn").fetchone() == (0,)
        idle.close()
        idle.warm_admission()
        assert opened[-1].closed
    finally:
        idle.close()


def test_idle_turn_overlap_has_two_reset_exclusive_sessions(application_state_dsn, monkeypatch):
    from application_state.agent_conversation import service

    opened = []
    connect = service.connect

    def track(*args, **kwargs):
        conn = connect(*args, **kwargs)
        opened.append(conn)
        return conn

    monkeypatch.setattr(service, "connect", track)
    idle = service.IdleTurnConnection(retain_overlap=True)
    authorized = []
    owner = AgentConversationService(authorize_transaction=lambda conn, **kw: authorized.append(conn))
    try:
        idle.warm_admission()
        assert len(opened) == 2
        for attempt in range(2):
            with service.reuse_turn_connection(idle=idle), owner._transaction() as first:
                with service.reuse_turn_connection(idle=idle), owner._transaction() as second:
                    assert first is not second and len(opened) == 2
                    assert authorized[-2:] == [first, second]
                    for conn in (first, second):
                        assert conn.execute("SHOW application_name").fetchone() != ("previous-turn",)
                        conn.execute("SET application_name = 'previous-turn'")
                    if attempt:
                        with service.reuse_turn_connection(idle=idle), owner._transaction() as third:
                            assert third is opened[2] and third not in (first, second)
        assert sum(not conn.closed for conn in opened) == 2
    finally:
        idle.close()
    assert all(conn.closed for conn in opened)


def test_idle_turn_connection_resets_between_authorized_transactions(application_state_dsn):
    import psycopg
    from application_state.agent_conversation.service import IdleTurnConnection, reuse_turn_connection

    idle = IdleTurnConnection()
    authorized = []
    service = AgentConversationService(authorize_transaction=lambda conn, **kw: authorized.append(conn))
    try:
        with reuse_turn_connection(idle=idle), service._transaction(check_schema=True) as first:
            original_user = first.execute("SELECT current_user, session_user").fetchone()
            first.execute("SET application_name = 'previous-turn'")
            first.execute("CREATE TEMP TABLE private_turn_state (id integer)")
            first.execute("SELECT pg_advisory_lock(9867)")
            first.execute("PREPARE previous_turn AS SELECT 1")
            first.execute("LISTEN previous_turn")
            first.execute("DECLARE previous_cursor CURSOR WITH HOLD FOR SELECT 1")
            first.execute("CREATE SEQUENCE previous_turn_seq")
            first.execute("SELECT nextval('previous_turn_seq')")
            for _ in range(8):
                first.execute("SELECT 1")
            first.execute("SET ROLE pg_read_all_data")
            assert first.execute("SELECT current_user").fetchone()[0] != original_user[0]
        with reuse_turn_connection(idle=idle), service._transaction(check_schema=True) as second:
            assert first is second and authorized == [first, second]
            assert second.execute("SELECT current_user, session_user").fetchone() == original_user
            assert second.execute("SELECT count(*) FROM pg_prepared_statements").fetchone() == (0,)
            assert second.execute("SELECT count(*) FROM pg_listening_channels()").fetchone() == (0,)
            assert second.execute("SELECT count(*) FROM pg_cursors WHERE name='previous_cursor'").fetchone() == (0,)
            with pytest.raises(psycopg.errors.ObjectNotInPrerequisiteState), second.transaction():
                second.execute("SELECT currval('previous_turn_seq')")
            assert second.execute("SHOW application_name").fetchone()[0] != "previous-turn"
            assert second.execute("SELECT to_regclass('pg_temp.private_turn_state')").fetchone() == (None,)
            assert second.execute("SELECT count(*) FROM pg_locks WHERE pid=pg_backend_pid() AND locktype='advisory'").fetchone() == (0,)
            assert second.execute("SELECT 1").fetchone() == (1,)
            # A second lease while the first is in use must not wait or share.
            with reuse_turn_connection(idle=idle), service._transaction() as concurrent:
                assert concurrent is not first
        assert first.closed and not concurrent.closed
        with pytest.raises(psycopg.OperationalError, match="turn work failed"):
            with reuse_turn_connection(idle=idle), service._transaction() as failed:
                assert failed is concurrent
                raise psycopg.OperationalError("turn work failed")
        assert failed.closed
    finally:
        idle.close()


def test_idle_turn_begins_without_a_separate_probe(application_state_dsn, tmp_path):
    from psycopg.pq import TransactionStatus
    from application_state.agent_conversation.service import IdleTurnConnection, reuse_turn_connection

    idle = IdleTurnConnection()
    service = AgentConversationService()
    try:
        with reuse_turn_connection(idle=idle), service._transaction() as first:
            pid = first.info.backend_pid

        wire_log = tmp_path / "idle-turn-commands.log"
        with wire_log.open("wb") as wire:
            first.pgconn.trace(wire.fileno())
            try:
                with reuse_turn_connection(idle=idle), service._transaction(check_schema=True) as reused:
                    assert reused is first and reused.info.backend_pid == pid
                    assert reused.info.transaction_status == TransactionStatus.INTRANS
                    assert not reused.autocommit
            finally:
                first.pgconn.untrace()

        sent = [line for line in wire_log.read_text().splitlines() if "\tF\t" in line]
        assert not any('"SELECT 1"' in line for line in sent), sent
        begin = next(i for i, line in enumerate(sent) if '"BEGIN"' in line)
        schema = next(i for i, line in enumerate(sent) if "SELECT version_num FROM" in line)
        assert begin < schema
    finally:
        idle.close()


def test_idle_turn_disconnect_target_and_shutdown(application_state_dsn):
    from application_state.agent_conversation.service import IdleTurnConnection, reuse_turn_connection
    from application_state.engine import connect

    idle = IdleTurnConnection()
    service = AgentConversationService()
    try:
        with reuse_turn_connection(idle=idle), service._transaction() as first:
            pid = first.info.backend_pid
        with connect(application_state_dsn) as killer:
            assert killer.execute("SELECT pg_terminate_backend(%s, 3000)", (pid,)).fetchone() == (True,)
        with reuse_turn_connection(idle=idle), service._transaction() as replacement:
            assert replacement is not first and first.closed
        from psycopg.conninfo import make_conninfo
        target = make_conninfo(application_state_dsn, application_name="another-target")
        with reuse_turn_connection(idle=idle), service._transaction(target) as other:
            assert replacement.closed and other is not replacement
            idle.close()
            assert other.execute("SELECT 1").fetchone() == (1,)
        assert other.closed
    finally:
        idle.close()


def test_idle_turn_reset_failure_preserves_commit(application_state_dsn, monkeypatch):
    from psycopg import OperationalError
    from application_state.agent_conversation.service import IdleTurnConnection, reuse_turn_connection

    idle = IdleTurnConnection()
    service = AgentConversationService()
    try:
        with reuse_turn_connection(idle=idle), service._transaction() as first:
            first.execute("CREATE TABLE reset_witness AS SELECT 1 AS value")
            execute = first.execute

            def fail_reset(query, *args, **kwargs):
                from application_state.agent_conversation.service import _RESET_TURN_SESSION
                if query == _RESET_TURN_SESSION:
                    raise OperationalError("failed reset")
                return execute(query, *args, **kwargs)

            monkeypatch.setattr(first, "execute", fail_reset)
        assert first.closed
        with reuse_turn_connection(idle=idle), service._transaction() as second:
            assert second is not first
            assert second.execute("SELECT value FROM reset_witness").fetchall() == [(1,)]
    finally:
        idle.close()
    assert second.closed
