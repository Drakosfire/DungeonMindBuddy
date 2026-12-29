"""Reference-aware Plan uses its real authenticated/native/writer boundaries."""
import pytest
from tests.test_native_recap_source_admission import native_core_dsn as native_core_dsn
from tests.test_native_plan_assertions import lane as lane, _ordinary_native_case
from tests.application_state.test_native_plan_statements import native_read_admission_probes as native_read_admission_probes


@pytest.mark.parametrize('authoring',[False,True])
def test_plan_human_object_is_required_without_model_selection(lane,tmp_path,monkeypatch,native_read_admission_probes,authoring):
    _ordinary_native_case(lane,tmp_path,monkeypatch,True,False,None,None,False,
        native_read_admission_probes,authoring=authoring,authored=True)


@pytest.mark.parametrize('selection',['section','full_document','source_only'])
def test_plan_human_source_reaches_writer_and_exact_citation_without_object_dependency(lane,tmp_path,monkeypatch,native_read_admission_probes,selection):
    _ordinary_native_case(lane,tmp_path,monkeypatch,True,False,None,None,False,
        native_read_admission_probes,authored=True,authored_source=selection)


@pytest.mark.parametrize('field',['content_sha256','section_id','source_revision_id'])
def test_plan_exact_source_refusal_retains_input_and_never_reaches_writer(lane,tmp_path,monkeypatch,native_read_admission_probes,field):
    _ordinary_native_case(lane,tmp_path,monkeypatch,True,False,None,'selected_source_'+field,False,
        native_read_admission_probes,authored=True,authored_source='section')


@pytest.mark.parametrize('mutation',['foreign_world','play_surface','empty','without_native_policy'])
def test_plan_reference_input_requires_its_actual_surface_world_and_policy(mutation):
    from pydantic import ValidationError
    from tests.test_agent_turn_service import _pinned_plan_request
    from apps.live_control_server.models.agent_turn import AgentTurnRequest
    original=_pinned_plan_request().model_dump(mode='json',by_alias=True)
    world=original['owner_scope']['world_id']
    original['plan_context_policy']={'schema':'dmb_plan_context_policy_v2','policy':'auto_plan_world','graph_source':'reviewed_native_graph'}
    original['graph_request']={'mode':'none'}
    original['authored_references']={'schema':'dmb_authored_references_v2','references':[{
        'schema':'dmb_authored_graph_reference_v1','managed_world_id':world,'native_world_id':'native',
        'binding_version':1,'graph_revision':'revision','node_id':'node','label':'Selection'}]}
    AgentTurnRequest.model_validate(original)
    if mutation=='foreign_world':original['authored_references']['references'][0]['managed_world_id']='foreign'
    elif mutation=='play_surface':original['surface']['surface_id']='play'
    elif mutation=='empty':original['authored_references']['references']=[]
    else:original['plan_context_policy']=None
    with pytest.raises(ValidationError):AgentTurnRequest.model_validate(original)


def test_plan_human_object_keeps_unavailable_support_partial(lane,tmp_path,monkeypatch,native_read_admission_probes):
    _ordinary_native_case(lane,tmp_path,monkeypatch,True,True,None,None,False,
        native_read_admission_probes,authored=True)


@pytest.mark.parametrize('authoring',[False,True])
@pytest.mark.parametrize('with_references',[False,True])
def test_explicit_plan_operation_uses_native_sdk_writer_and_retained_history(
        lane,tmp_path,monkeypatch,native_read_admission_probes,authoring,with_references):
    _ordinary_native_case(lane,tmp_path,monkeypatch,True,False,None,None,False,
        native_read_admission_probes,authoring=authoring,authored=with_references,
        plan_operation='write_current_page' if authoring else 'discuss')


@pytest.mark.parametrize('mutation',['play_surface','without_native_policy','invalid_operation'])
def test_explicit_plan_operation_rejects_wrong_scope_or_contract(mutation):
    from pydantic import ValidationError
    from tests.test_agent_turn_service import _pinned_plan_request
    from apps.live_control_server.models.agent_turn import AgentTurnRequest
    original=_pinned_plan_request().model_dump(mode='json',by_alias=True)
    original.update(plan_requested_operation='discuss',graph_request={'mode':'none'},
        plan_context_policy={'schema':'dmb_plan_context_policy_v2','policy':'auto_plan_world','graph_source':'reviewed_native_graph'})
    AgentTurnRequest.model_validate(original)
    if mutation=='play_surface':
        original['surface']['surface_id']='play'
    elif mutation=='without_native_policy':
        original['plan_context_policy']=None
    else:
        original['plan_requested_operation']='save'
    with pytest.raises(ValidationError):
        AgentTurnRequest.model_validate(original)


def test_explicit_operation_changes_frozen_intent_fingerprint():
    from tests.test_agent_turn_service import _pinned_plan_request
    from apps.live_control_server.services.agent_turn_service import _submitted_turn_intent
    from application_state.agent_conversation.types import submitted_turn_intent_fingerprint_v2
    request=_pinned_plan_request()
    raw=request.model_dump(mode='json',by_alias=True)
    raw.update(graph_request={'mode':'none'},plan_context_policy={
        'schema':'dmb_plan_context_policy_v2','policy':'auto_plan_world','graph_source':'reviewed_native_graph'})
    intents=[_submitted_turn_intent(type(request).model_validate(raw | {'plan_requested_operation':operation}),
        world_id=raw['owner_scope']['world_id']) for operation in ('discuss','write_current_page')]
    assert len({submitted_turn_intent_fingerprint_v2(intent) for intent in intents})==2


@pytest.fixture
def archived_plan_opening(monkeypatch):
    """Build historical saved pointers for the citation and grant replay tests."""
    from application_state.agent_conversation import native_plan_opening
    original = native_plan_opening.plan_intent_input

    def retained(*args, **kwargs):
        kwargs["core_page_search"] = None
        return original(*args, **kwargs)

    monkeypatch.setattr(native_plan_opening, "plan_intent_input", retained)


@pytest.mark.parametrize(("recover_after_intent", "saved_page_only"), [(False, False), (True, False), (False, True)])
@pytest.mark.usefixtures("archived_plan_opening")
def test_archived_ordinary_plan_reads_saved_worldbuilding_and_reopens_exact_capture(
        lane,tmp_path,monkeypatch,native_read_admission_probes,recover_after_intent,saved_page_only,application_state_dsn):
    _ordinary_native_case(lane,tmp_path,monkeypatch,False,False,None,None,False,
        native_read_admission_probes,related_page=True,saved_page_only=saved_page_only,
        recovery_dsn=application_state_dsn if recover_after_intent else None)


@pytest.mark.usefixtures("archived_plan_opening")
def test_archived_ordinary_plan_batches_pages_selected_with_graph_and_source(
        lane, tmp_path, monkeypatch, native_read_admission_probes, application_state_dsn):
    from uuid import uuid4
    import psycopg

    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.build_related_pages import RelatedPageRead
    from application_state.agent_conversation.native_execution import NATIVE_PLAN_OPENING_SELECTION_TYPES
    from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadObservedV1
    from application_state.content import pages
    from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
    from apps.live_control_server.services import agent_turn_trace, build_related_pages
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

    traces, issued_with_pages = [], []
    select = NativeBodyNavigation.select
    acquire = build_related_pages.acquire_plan_pages_with_passages

    def check_admission(adapter, pointers, selection, following_handles):
        pointers = tuple(pointers)
        current = adapter.fence.turn
        events = current.graph_context_execution.events
        opening, = (event for event in events if type(event) in NATIVE_PLAN_OPENING_SELECTION_TYPES)
        assert opening.post_read_plan == 'review_after_reads'
        assert opening.sequence < selection.sequence
        assert any(isinstance(event, NativePlanAssertionReadObservedV1) and event.reads
                   for event in events[opening.sequence + 1:selection.sequence])
        assert all(handle not in opening.selected_handles for handle in following_handles)
        requests = tuple((page.document_id, uuid4(), uuid4()) for page in pointers)
        service = AgentConversationService()
        args = (current.world_id, current.conversation_id, current.turn_id)
        fields = dict(expected_revision=current.revision, expected_attempt=current.attempt,
            selection_event_id=selection.event_id, requests=requests, following_passage_handles=following_handles)
        with monkeypatch.context() as rejected:
            rejected.setattr(pages, 'read_selected_page_body_in_transaction',
                lambda *_args, **_kwargs: pytest.fail('Rejected mixed ballot reached Content storage'))
            with pytest.raises(ApplicationStateConflictError, match='active claimed Turn'):
                service.read_plan_saved_pages_with_passages(*args, **(fields | {'expected_revision': current.revision - 1}))
            with pytest.raises(ApplicationStateValidationError, match='immediately follow'):
                service.read_plan_saved_pages_with_passages(*args, **(fields | {'requests': requests[::-1]}))
        return acquire(adapter, pointers, selection, following_handles)

    def inspect_granted_passages(navigator, handles, *, admitted_passages=(), **fields):
        if admitted_passages:
            turn = navigator.adapter.fence.turn
            stored = AgentConversationService().inspect_turn(world_id=turn.world_id, turn_id=turn.turn_id)
            assert stored.revision == turn.revision
            events = stored.graph_context_execution.events
            assert tuple(events[-len(admitted_passages):]) == admitted_passages
            final_page = events[-len(admitted_passages) - 1]
            assert type(final_page) is RelatedPageRead
            with psycopg.connect(application_state_dsn) as conn:
                assert conn.execute('SELECT turn_id FROM agent.turn WHERE turn_id=%s FOR UPDATE NOWAIT',
                    (stored.turn_id,)).fetchone() == (stored.turn_id,)
            issued_with_pages.extend(admitted_passages)
            selection = fields['admitted_selection']
            stale = selection.model_copy(update={'event_id': uuid4()})
            altered = admitted_passages[0].model_copy(update={'event_id': uuid4()})
            with monkeypatch.context() as fresh:
                fresh.setattr(NativeBodyNavigation, 'offered',
                    lambda *_args, **_kwargs: pytest.fail('An acknowledged source batch rebuilt its offers'))
                with pytest.raises(ValueError, match='unresolved durable grant'):
                    select(navigator, handles, admitted_passages=(altered, *admitted_passages[1:]), **fields)
                with pytest.raises(ValueError, match='current acknowledged selection'):
                    select(navigator, handles, admitted_passages=admitted_passages,
                        **(fields | {'admitted_selection': stale}))
                with pytest.raises(ValueError, match='current acknowledged selection'):
                    select(navigator, (*handles, 'native-body:unselected:section'),
                        admitted_passages=admitted_passages, **fields)
                return select(navigator, handles, admitted_passages=admitted_passages, **fields)
        return select(navigator, handles, admitted_passages=admitted_passages, **fields)

    monkeypatch.setattr(NativeBodyNavigation, 'select', inspect_granted_passages)
    monkeypatch.setattr(build_related_pages, 'acquire_plan_pages_with_passages', check_admission)
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
        lambda row: traces.append(agent_turn_trace.retained_trace_payload(row)))
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, False, None, None, False,
        native_read_admission_probes, related_page=True, two_saved_pages=True)
    scope, = [row for trace in traces for row in trace.get('app_storage', ()) if row['operation'] == 'read_plan_saved_pages_with_passages']
    assert scope['metrics']['commit']['count'] == 1
    grants = [row for trace in traces for row in trace.get('app_storage', ())
              if row['operation'] == 'authorize_native_body_reads']
    assert not grants
    assert len(issued_with_pages) == 1


@pytest.mark.usefixtures("archived_plan_opening")
def test_archived_plan_page_failure_does_not_grant_following_passages(lane, tmp_path, monkeypatch, native_read_admission_probes):
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, False, None, 'second_page_unavailable', False,
        native_read_admission_probes, related_page=True, two_saved_pages=True)


@pytest.mark.usefixtures("archived_plan_opening")
def test_archived_plan_interruption_after_page_commit_keeps_the_grant_without_reopening(
        lane, tmp_path, monkeypatch, native_read_admission_probes):
    from application_state.agent_conversation.build_related_pages import RelatedPageRead
    from application_state.agent_conversation.native_corpus import NativeBodyReadObservedV1
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

    select = NativeBodyNavigation.select
    pending = []

    def interrupt_before_source(navigator, handles, *, admitted_passages=(), **fields):
        if admitted_passages:
            pending.extend(admitted_passages)
            raise RuntimeError('Interrupted after combined page and source admission')
        return select(navigator, handles, **fields)

    monkeypatch.setattr(NativeBodyNavigation, 'select', interrupt_before_source)
    failed = _ordinary_native_case(lane, tmp_path, monkeypatch, False, False, None,
        'page_passage_interrupted', False, native_read_admission_probes, related_page=True, two_saved_pages=True)
    grant, = pending
    events = failed.graph_context_execution.events
    assert all(type(event) is RelatedPageRead for event in events[grant.sequence - 2:grant.sequence])
    assert events[grant.sequence] == grant
    assert not any(type(event) is NativeBodyReadObservedV1 for event in events)


@pytest.mark.usefixtures("archived_plan_opening")
def test_archived_ordinary_plan_finds_different_saved_source_after_discussion(
        lane, tmp_path, monkeypatch, native_read_admission_probes):
    import json
    from pathlib import Path
    from time import monotonic
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import agent_turn_trace
    from apps.live_control_server.services.agent_turn_http_timing import AgentTurnHttpTiming, active_turn_http_timing
    from tests.test_agent_turn_trace import assert_writer_completion_trace, assert_writer_post_app_authorization_trace
    from tests.test_plan_jev_dispatch import (
        assert_controller_response_trace, assert_controller_sdk_trace, assert_retrieval_driver_entry_trace,
    )

    fixture_path = Path(__file__).parents[1] / 'evals/negative_retrieval/fixtures/development.json'
    fixture = next(row for row in json.loads(fixture_path.read_text())['cases']
        if row['id'] == 'dev-different-saved-source')
    retained = []
    monkeypatch.setattr(agent_turn_trace, "emit_baseline_trace_log",
                        lambda trace: retained.append(agent_turn_trace.retained_trace_payload(trace)))
    execute = agent.execute_agent_turn
    timings = []

    def capture_projection_timing(*args, **kwargs):
        timing = AgentTurnHttpTiming(monotonic(), trace_id=kwargs["trace_builder"].trace_id)
        token = active_turn_http_timing.set(timing)
        try:
            return execute(*args, **kwargs)
        finally:
            active_turn_http_timing.reset(token)
            timings.append(timing)

    monkeypatch.setattr(agent, "execute_agent_turn", capture_projection_timing)
    _ordinary_native_case(lane, tmp_path, monkeypatch, False, False, None, None, False,
        native_read_admission_probes, related_page=True, saved_page_only=True, different_saved_source=fixture)
    fresh = [timing for timing in timings if "fresh_reply_receipt_projection_start" in timing.offsets_ms]
    assert len(fresh) == 2
    for timing in fresh:
        markers = [timing.offsets_ms[name] for name in (
            "turn_trace_log_snapshot_end", "fresh_reply_receipt_projection_start", "receipt_trace_finalize_start",
            "receipt_trace_log_snapshot_end", "receipt_base_context_projection_start", "receipt_base_context_projection_end",
            "receipt_variant_response_start", "receipt_variant_response_end", "fresh_reply_receipt_projection_end",
            "fresh_reply_response_dump_start", "fresh_reply_response_dump_end",
            "fresh_reply_response_validation_start", "fresh_reply_response_validation_end",
        )]
        assert markers == sorted(markers)
        assert "app_storage" not in timing.log_record()
    first, continued = [trace for trace in retained if trace.get("jev_transport")]
    history, = [row for row in continued["app_storage"]
                if row["operation"] == "turn_opening_conversation_history"]
    assert all(row["operation"] != "turn_opening_conversation_history" for row in first["app_storage"])
    admission, = [row for row in continued["retrieval_work"]
                  if row["operation"] == "turn_admission_receipt_preparation"]
    assert not history["failed"] and history["metrics"]["sql_select"]["count"] > 0
    assert history["end_offset_ms"] <= admission["start_offset_ms"]
    for trace in (first, continued):
        assert_controller_sdk_trace(trace["retrieval_work"])
        assert_controller_response_trace(trace)
        assert_retrieval_driver_entry_trace(trace["retrieval_work"], next_operation="writer_packet_composition")
        work = {row["operation"]: row for row in trace["retrieval_work"]}
        [writer_app] = [row for row in trace["app_storage"] if row["operation"] == "authorize_native_writer"]
        assert work["writer_packet_composition"]["end_offset_ms"] <= work["writer_sdk_preparation"]["start_offset_ms"]
        assert work["writer_sdk_preparation"]["end_offset_ms"] <= work["writer_wire_validation"]["start_offset_ms"]
        # Compare with the precision of the adjacent retained writer spans.
        assert work["writer_pre_app_authorization"]["end_offset_ms"] <= round(writer_app["start_offset_ms"], 1)
        assert round(writer_app["end_offset_ms"], 1) <= trace["writer_timing"]["ready_offset_ms"]
        assert_writer_post_app_authorization_trace(trace)
        assert_writer_completion_trace(trace)


@pytest.mark.parametrize('mixed',[False,True])
def test_plan_new_page_uses_saved_worldbuilding_origin_and_existing_reviewed_publication(
        lane,tmp_path,monkeypatch,native_read_admission_probes,mixed):
    result=_ordinary_native_case(lane,tmp_path,monkeypatch,False,False,None,None,mixed,
        native_read_admission_probes,connected_review=True)
    assert result['confirmed']['phase']=='complete'


@pytest.mark.parametrize('mutation',['alias','quote','kind'])
def test_plan_new_page_rejects_unincluded_origin_or_other_collaboration(
        lane,tmp_path,monkeypatch,native_read_admission_probes,mutation):
    _ordinary_native_case(lane,tmp_path,monkeypatch,False,False,None,None,False,
        native_read_admission_probes,connected_review=True,connected_mutation=mutation)


@pytest.fixture
def record_lane(application_state_dsn, native_core_dsn, tmp_path, monkeypatch):
    """Create historical facts first, then migrate before mounting the current app."""
    from tests import test_native_plan_assertions as fixture
    from tests.test_native_recap_source_admission import upgrade_core_fixture
    from tests.test_source_statements import convert_statement_lane, make_lane, service

    monkeypatch.setattr(service.native.config, "world_graph_authority_database_url", lambda: native_core_dsn)
    repo = service.native.repository()
    original = fixture.publish

    def publish(lane, **kwargs):
        result = original(lane, **kwargs)
        convert_statement_lane(lane)
        upgrade_core_fixture("head")
        return result

    monkeypatch.setattr(fixture, "publish", publish)
    return make_lane(tmp_path, monkeypatch, repo=repo, narrow=True)


@pytest.mark.parametrize("authoring", [False, True])
def test_fresh_plan_discussion_cannot_nominate_app_pages(lane, tmp_path, monkeypatch, native_read_admission_probes, authoring):
    from apps.live_control_server.services import build_related_pages
    from application_state.agent_conversation.build_related_pages import PlanPageCatalogObservedV1
    from application_state.agent_conversation.native_plan_opening import NativePlanAuthorScopeObservedV1

    from apps.live_control_server.services import page_search_backfill, plan_source_turn

    order = []
    prepare = plan_source_turn.prepare_source_and_graph

    def pin(*args, **kwargs):
        order.append("pin")
        return prepare(*args, **kwargs)

    def publish(root, *, world_id, authorize_world):
        authorize_world(world_id)
        order.append("publish")

    monkeypatch.setattr(plan_source_turn, "prepare_source_and_graph", pin)
    monkeypatch.setattr(page_search_backfill, "reconcile_page_search", publish)
    monkeypatch.setattr(build_related_pages, "discover", lambda *_: pytest.fail("App page search"))
    turn = _ordinary_native_case(lane, tmp_path, monkeypatch, False, False, None, None, False,
                                 native_read_admission_probes, authoring=authoring)
    events = turn.graph_context_execution.events
    opening, = (e.scope_observation for e in events if isinstance(e, NativePlanAuthorScopeObservedV1))
    assert opening.uses_core_for_pages and opening.source_use == "source_needed"
    assert opening.requested_work == ("write_current_page" if authoring else "discuss")
    catalog, = (e for e in events if isinstance(e, PlanPageCatalogObservedV1))
    assert not catalog.pages
    assert order == ["publish", "pin"]

    from uuid import uuid4
    execution = turn.graph_context_execution
    changed = execution.model_dump(mode="json", by_alias=True)
    changed["events"][catalog.sequence]["pages"] = [dict(
        world_id=turn.provenance.world_id, document_id=str(uuid4()), registry_revision=1,
        title="Unrequested Page", visibility="internal")]
    with pytest.raises(ValueError, match="Core Plan search cannot admit App page pointers"):
        type(execution).model_validate(changed)


def test_adventure_writer_receives_committed_passage(record_lane, tmp_path, monkeypatch, native_read_admission_probes):
    from application_state.content import pages
    from apps.live_control_server.services import build_related_pages
    world = record_lane.world.world_id
    saved = pages.create_page(world_id=world, title="South gate", metadata=pages.PageMetadata(document_class="location"))
    pages.commit_page(str(saved.page.work_object_id),
                      "# South gate\n\nB fled through the south gate before dawn.\n\nThe lantern was out.\n",
                      world_id=world, expected_revision=saved.page.object_revision, expected_working_copy_revision=None)
    monkeypatch.setattr(build_related_pages, "discover", lambda *_: pytest.fail("App catalog"))
    _ordinary_native_case(record_lane, tmp_path, monkeypatch, False, False, None, None, False,
                          native_read_admission_probes, authoring=True, published_page=True)
