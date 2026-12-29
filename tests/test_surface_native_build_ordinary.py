"""Ordinary Build HTTP/default factory proof, not a prebuilt native component."""
import json
from types import SimpleNamespace
from hashlib import sha256
from uuid import UUID, uuid4

import httpx
import httpx2
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from tests.page_fixtures import create_page_fixture, save_page
from tests.test_native_plan_assertions import publish, admit_unrelated, install_passage_reader
from tests.test_build_jev_estimated_continuations import counter
from application_state.agent_conversation import AgentConversationService, types as t
from application_state.agent_conversation.native_plan_assertions import POLICY as NATIVE_ANSWER_POLICY
from application_state.agent_conversation.authored_graph_references import AuthoredGraphReferenceV1, AuthoredGraphReferencesV1
from apps.live_control_server.services.workspace_document_registry import get_workspace_document_snapshot


STORED_STATBLOCK_EVIDENCE_ID = "ev:" + "a" * 64


@pytest.fixture
def lane(application_state_dsn, tmp_path, monkeypatch):
    from tests.test_source_statements import make_lane

    # Seed support directly. A snapshot writer would let live search advance
    # a test World that has no record storage for the matching passages.
    fixture = make_lane(tmp_path, monkeypatch, narrow=True, historical_page_writer=False)
    install_passage_reader(monkeypatch, type(fixture.repo.open_native_source_view(fixture.world.world_id)), [])
    return fixture


def test_source_projection_requires_exact_live_detached_checkpoint():
    from threading import RLock

    from application_state.agent_conversation.service import NativeCheckpointHandoff
    from apps.live_control_server.services.agent_turn_service import _ClaimFence

    runtime = t.Turn.model_construct(user_text="original question")
    private = runtime.model_copy(deep=True)
    fence = object.__new__(_ClaimFence)
    fence.renewer = SimpleNamespace(_claim=runtime, _error=None, _lock=RLock())
    fence._checkpoint_handoff = NativeCheckpointHandoff(committed=(private, None))

    assert fence.matches_pending_retrieval_checkpoint(runtime)
    assert fence._checkpoint_handoff.committed[0] is private
    assert not fence.matches_pending_retrieval_checkpoint(runtime.model_copy())

    runtime.user_text = "modified question"
    assert not fence.matches_pending_retrieval_checkpoint(runtime)
    assert private.user_text == "original question"

    fence.renewer._claim = private
    assert not fence.matches_pending_retrieval_checkpoint(private)
    assert not fence.matches_pending_retrieval_checkpoint(runtime)


def test_build_context_capture_stops_at_local_writer_transport(lane, tmp_path, monkeypatch):
    from evals.buddy_benchmark import workflow
    from evals.buddy_benchmark.context_capture import validate_context_packet

    directory = tmp_path / "build-context-capture"

    def capture(client, world, body, _decisions):
        fields = {"schema", "surface", "owner_scope", "primary_work", "client_work_state",
                  "graph_request", "graph_selection", "build_authored_references"}
        template = {key: value for key, value in body.items() if key in fields}
        return workflow.capture_case(
            client, world, template, {"id": "build", "question": body["message"]}, directory,
            context_only=True, writer_transport=True, build_thread_id=body["client_thread_id"],
        )

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        requested_work="discuss", source_need="source_lookup", dispatch=capture, capture_pending=True,
        real_world_binding=True,
    )
    ready = json.loads((directory / "context-ready.json").read_text())
    request = json.loads((directory / "context-request.json").read_text())
    terminal = json.loads((directory / "context-stop.json").read_text())
    packet = validate_context_packet(ready, request, terminal, writer_transport=True)
    assert packet["request_to_transport_ms"] >= packet["request_to_ready_ms"] >= 0
    assert ready["surface_id"] == "build"
    assert terminal["status"] == "captured"
    assert terminal["writer_io_guard_hits"] == 1
    assert terminal["transport_sink"]["body_hex"] == request["body_hex"]
    assert case.turn.status == "interrupted"
    assert terminal["turn"]["turn_id"] == str(case.turn.turn_id)
    assert not case.writer.calls


@pytest.mark.parametrize('failure,with_draft,saved,proposal',
    [(f,d,s,False) for f,d,s in ([(f,d,False) for f in (None,'revision','node','reference_world') for d in (False,True)]
        +[(None,d,True) for d in (False,True)]+[('section_scope',False,True)])]
    +[(f,True,False,mode) for mode in (True,'image')
        for f in (None,'native_work','rules_frame','attempt_count','sdk_model','stale_rules','used_rules')]
    +[('unsafe_direction',True,False,'image')])
def test_fresh_build_default_factory_answers_human_reference_and_reopens_exact_support(lane, tmp_path, monkeypatch, failure, with_draft,saved,proposal):
    _fresh_case(lane,tmp_path,monkeypatch,failure,with_draft,saved,proposal)


@pytest.mark.parametrize("work, scope_failure", [
    ("clarify_request", None), ("discuss", "discussion_source_tie"),
], ids=["clarification", "tied-discussion-scope"])
def test_pending_build_clarifies_without_source_acquisition(lane, tmp_path, monkeypatch, work, scope_failure):
    _forbid_unused_build_assembly(monkeypatch)
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from apps.live_control_server.services import build_related_pages, plan_source_turn

    def forbidden(*args, **kwargs):
        pytest.fail("Clarification attempted new source acquisition")

    monkeypatch.setattr(build_related_pages, "discover", forbidden)
    monkeypatch.setattr(native_corpus_source, "prepare_native_source_context", forbidden)
    monkeypatch.setattr(plan_source_turn, "prepare_native_source_context", forbidden)
    monkeypatch.setattr(native_corpus_source, "turn_source_repository", lambda **kwargs: lane.repo)

    def send(client, world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(
        lane, tmp_path, monkeypatch, scope_failure,
        True, False, False, message="Make that work.", requested_work=work,
        dispatch=send, capture_pending=True,
    )
    calls = [json.loads(call.content) for call in case.decisions.calls]
    if work == "discuss":
        assert case.response.status_code == 409, case.response.text
        assert case.response.json()["detail"]["code"] == "build_discussion_source_uncertain"
        assert [set(call["questions"]) for call in calls] == [{"requested_work", "source_need"}]
        assert tuple(calls[0]["questions"]["source_need"]["criteria"]) == ("anchored", "source_lookup", "current_page_only")
        intent, = [e for e in case.turn.graph_context_execution.events if type(e) is t.BuildOpeningIntentSelectedV1]
        assert intent.discussion_scope == "unresolved"
        assert not any(type(e) is t.BuildRequestedWorkResolutionV1 for e in case.turn.graph_context_execution.events)
        assert not case.writer.calls
        return
    assert case.response.status_code == 200, case.response.text
    opening, = calls
    assert set(opening["questions"]) == {"requested_work", "source_need"}
    assert case.turn.status == "completed"
    assert case.turn.completion.collaboration.kind == "questions"
    assert "partial retrieval" not in case.turn.assistant_text
    intent, = [event for event in case.turn.graph_context_execution.events
               if type(event) is t.BuildOpeningIntentSelectedV1]
    assert intent.requested_work == "clarify_request"
    trace, = AgentConversationService().list_context_trace_attempts(world_id=case.world, turn_id=case.turn.turn_id)
    assert trace.native_assertion_steps is None


def _forbid_unused_build_assembly(monkeypatch):
    from apps.live_control_server.services import agent_turn_service as service

    def unexpected(*args, **kwargs):
        pytest.fail("Pi Build entered legacy invocation assembly")

    monkeypatch.setattr(service, "_build_invocation_message", unexpected)
    monkeypatch.setattr(service.HermesSessionPointerStore, "resolve_structured_for_request", unexpected)
    monkeypatch.setattr(service, "assemble_agent_conversation_context", unexpected)
    monkeypatch.setattr(service, "assemble_agent_graph_context", unexpected)


@pytest.mark.parametrize("entry_refusal", [None, "checkpoint", "request", "access", "expiry", "work_checkpoint"])
def test_ordinary_anchored_discussion_uses_one_opening_without_preparation(
        lane, tmp_path, monkeypatch, entry_refusal, *, anchored_question=None, editor_snapshot=False):
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.build_app_access import PendingBuildWorldAccess
    from apps.live_control_server.services import agent_turn_trace, plan_source_turn, pi_world_loop

    events_seen = []
    exchange = pi_world_loop._Worker.exchange

    def record(worker, payload, *args, **kwargs):
        reply = exchange(worker, payload, *args, **kwargs)
        events_seen.append((worker, reply))
        return reply

    monkeypatch.setattr(pi_world_loop._Worker, "exchange", record)
    traces = []
    monkeypatch.setattr(agent_turn_trace, "emit_baseline_trace_log",
        lambda trace: traces.append(agent_turn_trace.retained_trace_payload(trace)))

    def unexpected_preparation(*args, **kwargs):
        pytest.fail("An anchored Build discussion attempted preparation")

    if entry_refusal in {"checkpoint", "work_checkpoint"}:
        guard = repository.guard_retrieval_checkpoint

        def replace_opening_checkpoint(conn, turn, image):
            events = turn.graph_context_execution.events
            if not events or type(events[-1]) is t.BuildDraftContextCapturedV1:
                return guard(conn, turn, image)
            preceding = events[-1]
            if entry_refusal == "work_checkpoint":
                if type(preceding) is not t.BuildOpeningIntentSelectedV1:
                    return guard(conn, turn, image)
            else:
                assert type(preceding) is t.ProviderAttemptAuthorizedEventV5
                assert preceding.context_phase == "select"
            with conn.transaction(force_rollback=True):
                assert conn.execute("UPDATE agent.plan_execution_checkpoint SET event_count=event_count "
                    "WHERE turn_id=%s", (turn.turn_id,)).rowcount == 1
                guard(conn, turn, image)

        monkeypatch.setattr(repository, "guard_retrieval_checkpoint", replace_opening_checkpoint)

    if entry_refusal in {"request", "access", "expiry"}:
        enter = AgentConversationService.enter_pending_app_page_sdk
        reached_entry = []

        def reject_opening_entry(service, *args, **kwargs):
            turn, _ = kwargs["checkpoint_handoff"].committed
            preceding = turn.graph_context_execution.events[-1]
            assert type(preceding) is t.ProviderAttemptAuthorizedEventV5
            assert preceding.context_phase == "select"
            reached_entry.append(preceding.provider_attempt_id)
            with monkeypatch.context() as patch:
                if entry_refusal == "request":
                    kwargs["prepared_request_json"] += " "
                elif entry_refusal == "access":
                    patch.setattr(PendingBuildWorldAccess, "__call__", lambda *_: False)
                else:
                    patch.setattr(repository, "database_clock", lambda _: turn.claim_expires_at)
                return enter(service, *args, **kwargs)

        monkeypatch.setattr(AgentConversationService, "enter_pending_app_page_sdk", reject_opening_entry)

    def send(client, _world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    _forbid_unused_build_assembly(monkeypatch)
    monkeypatch.setattr(plan_source_turn, "prepare_source_and_graph", unexpected_preparation)
    case = _fresh_case(lane, tmp_path, monkeypatch, "anchored_discussion", editor_snapshot, False, False,
        message=anchored_question or "Brainstorm with me from this page alone.", requested_work="discuss",
        source_need="anchored", dispatch=send, capture_pending=True)
    if entry_refusal == "work_checkpoint":
        assert case.response.status_code >= 400, case.response.text
        assert len(case.decisions.calls) == 1 and not case.writer.calls
        assert any(type(event) is t.BuildOpeningIntentSelectedV1 for event in case.turn.graph_context_execution.events)
        assert not any(type(event) is t.BuildRequestedWorkResolutionV1 for event in case.turn.graph_context_execution.events)
        return
    if entry_refusal is not None:
        assert case.response.status_code >= 400, case.response.text
        assert not case.decisions.calls and not case.writer.calls
        assert not any(type(event) is t.ProviderOutcomeEventV1 and event.outcome == "sdk_entered"
                       for event in case.turn.graph_context_execution.events)
        if entry_refusal != "checkpoint":
            assert len(reached_entry) == 1
        return
    assert case.response.status_code == 200, case.response.text
    assert [event for _, event in events_seen] == ["document", "document_work", "revision_write", "complete"]
    assert len({worker for worker, _ in events_seen}) == 1
    writer_wire = case.writer.calls[0].content.decode()
    if editor_snapshot:
        assert 'An unsaved orchid possibility.' in writer_wire
    else:
        assert 'A proposed conversation.' in writer_wire
        assert 'Earlier source' in writer_wire and 'Image: Orchard map' in writer_wire
        assert 'private-anchor-world' not in writer_wire and 'private-anchor-image' not in writer_wire
    opening, = case.decisions.calls
    assert set(json.loads(opening.content)["questions"]) == {"requested_work", "source_need"}
    events = case.turn.graph_context_execution.events
    intent, = [e for e in events if type(e) is t.BuildOpeningIntentSelectedV1]
    resolution, = [e for e in events if type(e) is t.BuildRequestedWorkResolutionV1]
    assert intent.controller_attempt_id == resolution.controller_attempt_id
    assert intent.discussion_scope == "anchored"
    assert resolution.resolution["source_scope"] == "anchored" and case.turn.status == "completed"
    (trace,) = [row for row in traces if row.get("jev_transport")]
    opening_steps = ("authorize_pending_build_opening_with_prompt", "enter_pending_app_page_sdk",
                     "record_pending_app_controller_outcome", "record_pending_build_opening_intent")
    for operation in (*opening_steps, "record_build_requested_work_resolution"):
        step = next(row for row in trace["app_storage"] if row["operation"] == operation)
        if operation in opening_steps:
            assert "connection" not in step["metrics"]
        if operation != "authorize_pending_build_opening_with_prompt":
            assert "turn_decode_validation" not in step["metrics"]
        assert step["metrics"]["commit"]["count"] == 1


@pytest.mark.parametrize('mode', ['legacy', 'pending', 'recover', 'cited-recover'])
def test_aw_edge_table_proposal_saves_and_reopens(lane, tmp_path, monkeypatch, mode):
    table = (
        "| NPC | Job | Detail |\n| --- | --- | --- |\n"
        "| Nia | Baker | Carries a copper bell |\n"
        "| Oren | Ferryman | Keeps a tide diary |\n"
        "| Tavi | Mason | Carves tiny birds |\n"
        "| Ivo | Cobbler | Sings while working |\n"
        "| Mara | Courier | Knows the flood routes |\n"
        "| Sela | Gardener | Grows striped mint |"
    )
    if mode == 'cited-recover':
        table = ("An\n\n| Supply | Quantity |\n| --- | ---: |\n| towels | 6 |\n| slippers | 6 |"
                 "\n| washcloths | 12 |\n| soap | 3 |\n| lanterns | 2 |\n| buckets | 2 |")
    if mode != 'legacy':
        from application_state.build_proposal.service import BuildProposalService
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source
        from apps.live_control_server.services import build_related_pages, plan_source_turn

        def forbidden(*args, **kwargs):
            pytest.fail('Anchored pending placement attempted new source acquisition')

        if mode != 'cited-recover':
            monkeypatch.setattr(build_related_pages, 'discover', forbidden)
        monkeypatch.setattr(native_corpus_source, 'prepare_native_source_context', forbidden)
        monkeypatch.setattr(plan_source_turn, 'prepare_native_source_context', forbidden)
        monkeypatch.setattr(native_corpus_source, 'turn_source_repository', lambda **kwargs: lane.repo)

        def send(client, world, body, decision_requests):
            body['build_authored_references'] = None
            if mode != 'recover':
                capability = body['build_write_capability']
                capability.pop('boundary_editor_json', None)
                capability['basis']['selection'] = {'end': 3, 'text': 'An'}
                if mode == 'pending':
                    return client.post('/api/live/agent/turn', json=body)

            def stop_before_terminal(*args, **kwargs):
                raise RuntimeError('synthetic interruption after proposal persistence')

            with monkeypatch.context() as interrupted:
                interrupted.setattr(AgentConversationService, 'complete_pending_native_base_turn', stop_before_terminal)
                first = client.post('/api/live/agent/turn', json=body)
            assert first.status_code == 503, first.text
            key = UUID(body['build_write_capability']['idempotency_key'])
            stored = BuildProposalService().get(world, key)
            assert stored.state == 'proposed'
            attempts = len(decision_requests.calls)
            recovered = client.post('/api/live/agent/turn', json=body)
            assert len(decision_requests.calls) == attempts
            assert recovered.status_code == 200, recovered.text
            assert recovered.json()['knowledge_context']['delivery_replay'] is True
            assert BuildProposalService().get(world, key) == stored
            return recovered

        case = _fresh_case(
            lane, tmp_path, monkeypatch, None, True, False, True,
            message=("Stage six supply rows after the selection. Verify towels from Optional lore and cite it. "
                     "Use slippers 6, washcloths 12, soap 3, lanterns 2, buckets 2. Do not apply or save."
                     if mode == 'cited-recover' else
                     "Create six NPCs for Edge, with jobs and a distinguishing detail, and add them as a table."),
            proposal_markdown=table, requested_work='write_current_page',
            source_need='source_lookup' if mode == 'cited-recover' else 'anchored',
            dispatch=send, capture_pending=True, cite_optional_page=mode == 'cited-recover',
            read_optional_page=mode == 'cited-recover',
        )
        assert case.response.status_code == 200, case.response.text
        assert case.turn.graph_context_receipt.native_query.schema_ == 'dmb_native_build_request_query_v1'
        assert case.turn.status == 'completed'
        assert len(case.writer.calls) == 1
        if mode in {'pending', 'cited-recover'}:
            opening, followup = [json.loads(call.content) for call in case.decisions.calls[:2]]
            assert set(opening["questions"]) == {"requested_work", "source_need"}
            assert set(followup["questions"]) == {"source_need"}
            assert followup["state"] == opening["state"] | {"selected_work": "write_current_page"}
            assert opening["state"]["interaction"]["surface"] == "build"
            assert "related_page_labels" not in opening["state"]["interaction"]
            page_reads = [event for event in case.turn.graph_context_execution.events if isinstance(event, t.RelatedPageRead)]
            assert len(page_reads) == int(mode == 'cited-recover')
        if mode == 'pending':
            request = json.loads(case.writer.calls[0].content)
            target = json.loads(request['input'])['surface_work']['build_work']['edit_target']
            assert target['selection']['text'] == 'An'
            assert 'edit_target is an offered captured edit target' in request['instructions']
        proposed, = BuildProposalService().list(case.world, case.turn.conversation_id)
        assert proposed.state == 'proposed' and proposed.proposal.replacement_markdown == table
        if mode == 'cited-recover':
            citation, = proposed.proposal.citations
            assert citation.quote == "The linen inventory lists six towels."
            assert citation.supports == "| towels | 6 |"
            route = f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/related-pages"
            opened = case.client.get(f"{route}/{citation.read_id}")
            assert opened.status_code == 200, opened.text
            assert opened.json()["markdown"] == citation.quote
            assert opened.json()["page"] == citation.page.model_dump(mode="json")
            assert case.client.get(f"{route}/{uuid4()}").status_code == 409
        return

    _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, True,
        message="Create six NPCs for Edge, with jobs and a distinguishing detail, and add them as a table.",
        proposal_markdown=table,
    )


@pytest.mark.parametrize("source_scope", ["anchored", "source_lookup"])
@pytest.mark.parametrize("contextual", [False, "unique"])
def test_optional_page_votes_respect_anchored_current_page_edit(lane, tmp_path, monkeypatch, source_scope, contextual):
    from evals.negative_retrieval.related_page_probe import observe_related_page_owners

    with observe_related_page_owners() as observations:
        _fresh_case(
            lane, tmp_path, monkeypatch, None, True, False, True,
            message=("Add a copper lamp for review after the orchid paragraph in East."
                     if contextual else "Add a copper lamp here for review."),
            contextual=contextual,
            requested_work="write_current_page",
            source_need=source_scope,
            read_optional_page=True,
        )
    opened = any(row["owner"] == "related_page_materialization" for row in observations)
    assert opened == (source_scope == "source_lookup")


@pytest.mark.parametrize("interrupted", [False, True], ids=["ordinary", "recovered"])
def test_contextual_build_reopens_deferred_page_citation(lane, tmp_path, monkeypatch, interrupted):
    from application_state.agent_conversation.build_related_pages import PagePointer, RelatedPageRead
    from application_state.agent_conversation.build_source_free import shared_build_page_selection
    from application_state.agent_conversation.native_execution import BuildSourceScopeAuthorizedV1
    from application_state.build_proposal.service import BuildProposalService

    def dispatch(client, world, body, decisions):
        def stop_before_completion(*_args, **_kwargs):
            raise RuntimeError("Synthetic interruption after durable proposal")

        with monkeypatch.context() as cut:
            cut.setattr(AgentConversationService, "complete_native_base_turn", stop_before_completion)
            first = client.post("/api/live/agent/turn", json=body)
        assert first.status_code == 503, first.text
        key = UUID(body["build_write_capability"]["idempotency_key"])
        saved = BuildProposalService().get(world, key)
        assert saved.state == "proposed" and len(saved.proposal.citations) == 1
        attempts = len(decisions.calls)
        recovered = client.post("/api/live/agent/turn", json=body)
        assert len(decisions.calls) == attempts
        assert recovered.status_code == 200, recovered.text
        assert recovered.json()["knowledge_context"]["delivery_replay"] is True
        assert BuildProposalService().get(world, key) == saved
        return recovered

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, True,
        contextual="unique", requested_work="write_current_page", source_need="source_lookup",
        message="After the orchid paragraph in East, add a supply note and cite the towel count from Optional lore.",
        proposal_markdown="Set out six towels.",
        capture_pending=True, read_optional_page=True, cite_optional_page=True,
        dispatch=dispatch if interrupted else None,
    )
    assert case.response.status_code == 200, case.response.text
    assert len(case.writer.calls) == 1
    execution = case.turn.graph_context_execution
    ballot, = [event for event in execution.events if type(event) is BuildSourceScopeAuthorizedV1]
    proposed, = BuildProposalService().list(case.world, case.turn.conversation_id)
    citation, = proposed.proposal.citations
    pointer = PagePointer.model_validate(citation.page.model_dump(exclude={"content_sha256"}))
    assert ballot.discovered_pages is None
    read, = [event for event in execution.events if isinstance(event, RelatedPageRead)
             and event.read_id == citation.read_id]
    selected, selection = shared_build_page_selection(execution.events[:read.sequence], pointer.document_id)
    assert selected == pointer and selection.event_id == read.selection_event_id
    assert read.page == citation.page
    route = f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/related-pages"
    opened = case.client.get(f"{route}/{citation.read_id}")
    assert opened.status_code == 200, opened.text
    assert opened.json()["markdown"] == citation.quote == "The linen inventory lists six towels."
    assert opened.json()["page"] == citation.page.model_dump(mode="json")


@pytest.mark.parametrize("work", ["write_current_page", "clarify_request"])
def test_pending_build_resolves_paragraph_after_intent(lane, tmp_path, monkeypatch, work):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from apps.live_control_server.services import agent_turn_trace
    from application_state.build_proposal.service import BuildProposalService

    logs = []
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
                        lambda trace: logs.append(agent_turn_trace.retained_trace_payload(trace)))
    monkeypatch.setattr(native_corpus_source, "turn_source_repository", lambda **kwargs: lane.repo)

    def send(client, world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, True, contextual="unique",
        message=("After the orchid paragraph in East, add a line about a copper lamp."
                 if work == "write_current_page" else "Can you take care of that?"),
        requested_work=work, source_need="anchored", dispatch=send, capture_pending=True,
    )
    assert case.response.status_code == 200, case.response.text
    if work == "clarify_request":
        opening, = [json.loads(call.content) for call in case.decisions.calls]
        assert set(opening["questions"]) == {"requested_work", "source_need"}
        assert opening["state"]["interaction"]["page_target"] == {"kind": "contextual_paragraph"}
        assert "paragraph_placement" not in opening["state"]["interaction"]
        assert case.turn.completion.collaboration.kind == "questions"
        trace, = [row for row in logs if row.get('jev_transport')]
        assert {'retrieval_driver_initialization', 'retrieval_run_preflight'}.isdisjoint(
            row['operation'] for row in trace.get('retrieval_work', ()))
        assert not BuildProposalService().list(case.world, case.turn.conversation_id)
        return
    opening, followup = [json.loads(call.content) for call in case.decisions.calls[:2]]
    assert set(opening["questions"]) == {"requested_work", "source_need"}
    assert "paragraph_placement" not in opening["state"]["interaction"]
    assert opening["state"]["interaction"]["page_target"] == {"kind": "contextual_paragraph"}
    assert followup["state"]["interaction"]["paragraph_placement"]["existing_passages"]
    assert "paragraph_work" in followup["questions"]
    assert "requested_work" not in followup["questions"]
    resolution, = [event for event in case.turn.graph_context_execution.events
                   if type(event) is t.BuildRequestedWorkResolutionV1]
    assert resolution.paragraph_placement.disposition == "unique"
    proposal, = BuildProposalService().list(case.world, case.turn.conversation_id)
    assert proposal.state == "proposed"


@pytest.mark.parametrize("retry_mutation", ["unchanged", "later_turn"])
def test_build_paragraph_retry_after_unavailable_page_body(lane, tmp_path, monkeypatch, retry_mutation):
    _fresh_case(lane, tmp_path, monkeypatch, "target_unavailable", True, False, True,
                contextual="page_body", requested_work="write_current_page", retry_mutation=retry_mutation)


def test_build_proposal_without_a_target_returns_selection_guidance(lane, tmp_path, monkeypatch):
    _fresh_case(lane, tmp_path, monkeypatch, "target_unavailable", True, False, True)


@pytest.mark.parametrize("boundary_scope", ["unique", "mixed", "caret", "ambiguous", "typed_east", "missing", "different", "stale", "foreign", "page_end", "page_body"])
def test_build_native_paragraph_proposal_replays_exact_boundary(lane, tmp_path, monkeypatch, boundary_scope):
    typed_heading = boundary_scope == "typed_east"
    if typed_heading:
        boundary_scope = "ambiguous"
    location = {"ambiguous": "", "missing": " in North"}.get(boundary_scope, " in East")
    message = {
        "caret": "Add two ordinary paragraphs about how the station maintains this road.",
        "page_end": "Append a line about a copper lamp at the end of this page.",
        "page_body": "Replace the whole page with a paragraph about a copper lamp.",
        "different": "On the separate Lanterns page, add a line after the orchid paragraph in East.",
    }.get(boundary_scope, f"After the orchid paragraph{location}, add a line about a copper lamp.")
    proposal_markdown = {
        "mixed": (
            "> [!READ-ALOUD] Watchtower\n> A copper lamp glows in the window.\n\n"
            "> [!GM-NOTE] Signal\n> Keep its meaning private."
        ),
        "caret": (
            "The station replaces loose planks at dawn.\n\n"
            "Its crew checks the supports where the marsh runs deepest."
        ),
    }.get(boundary_scope)
    _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, True, contextual=boundary_scope,
        message=message, proposal_markdown=proposal_markdown, typed_heading=typed_heading,
    )


def test_ordinary_build_asks_for_placement_before_source_lookup(lane, tmp_path, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from application_state.build_proposal.service import BuildProposalService
    from apps.live_control_server.services import build_pending_app_pages, build_pending_source

    def forbidden(*args, **kwargs):
        pytest.fail("Unresolved placement attempted source acquisition")

    monkeypatch.setattr(build_pending_app_pages, "discover_pending_app_pages", forbidden)
    monkeypatch.setattr(build_pending_source, "prepare_pending_native_source", forbidden)
    monkeypatch.setattr(native_corpus_source, "turn_source_repository", lambda **kwargs: lane.repo)

    def send(client, world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, True,
        message="After the orchid paragraph, add a recap-backed timeline.",
        contextual="ambiguous",
        requested_work="write_current_page",
        source_need="source_lookup", dispatch=send, capture_pending=True,
    )
    assert case.response.status_code == 200, case.response.text
    assert case.turn.completion.collaboration.kind == "questions"
    assert len(case.turn.completion.collaboration.questions) == 1
    assert not BuildProposalService().list(case.world, case.turn.conversation_id)


STAFL_REQUEST = "This page is going to be a timeline of the player character Stafl, retrieve the first several session and summarize Stafl's impact"
STAFL_QUESTION = ("Where should the Stafl timeline go on this page—which existing paragraph should I use "
                  "as an anchor, and should I insert it before or after that paragraph?")
STAFL_EDITOR = (
    (2, "Start with a spark", "A place, a person, a strange rumor. What makes this corner of your world worth exploring?"),
    (3, "The place", "What do we see, hear, and feel when we arrive?"),
    (3, "The people", "Who belongs here? What do they want, and who stands in their way?"),
    (3, "The unexpected", "A secret, a tension, or a choice that could change everything."),
)
STAFL_RECAP = ("# Intro\n\nA separate recap section.\n\n# Longmont Session 3\n\nThe party heads back to the Inn. Before heading to sleep Stafl asks "
    "if anyone else has an item that they would like him to Identify. Caelynn, Kasemine, Baergrom "
    "and Bonogo all have items.\n")


@pytest.mark.parametrize("destination", ["page_body", "prose_target"])
def test_ordinary_stafl_retrieval_continues_reviewed_placement(lane, tmp_path, monkeypatch, destination):
    from apps.live_control_server.services import plan_source_turn

    calls = []
    prepare = plan_source_turn.prepare_source_and_graph

    def observe(*args, **kwargs):
        result = prepare(*args, **kwargs)
        calls.append(result)
        return result

    monkeypatch.setattr(plan_source_turn, "prepare_source_and_graph", observe)
    _stafl_placement_replay(lane, tmp_path, monkeypatch, destination, finish_after_reads=True)
    (query_context, query, source, authority), = calls
    assert source.authority == authority and query_context.query == query


@pytest.mark.parametrize("lexical", [False, True], ids=["nomination", "relabel"])
def test_ordinary_event_passage_reaches_jev_and_reopens(lane, tmp_path, monkeypatch, lexical):
    from contextvars import ContextVar
    from dungeonmind.application.vnext.event_passage_reads import EventPassage, EventPassageResult
    from dungeonmind.infrastructure.postgres import selective_query
    from application_state.agent_conversation import AgentConversationService, build_pending_native, corpus_source_search

    active = ContextVar("lexical_app_operation", default=None)
    owner_calls = {"search_grant": [], "search_observe": [], "body_grant": [], "body_observe": []}
    bind_owner = build_pending_native.pending_native_owner

    def record_owner(turn, *, reuse_locked_turn=False, **kwargs):
        if (operation := active.get()) is not None:
            owner_calls[operation].append(reuse_locked_turn)
        return bind_owner(turn, reuse_locked_turn=reuse_locked_turn, **kwargs)

    def record_operation(operation, callback):
        def call(*args, **kwargs):
            token = active.set(operation)
            try:
                return callback(*args, **kwargs)
            finally:
                active.reset(token)
        return call

    monkeypatch.setattr(build_pending_native, "pending_native_owner", record_owner)
    for operation, name in (("search_grant", "authorize_native_body_search"),
                            ("search_observe", "observe_native_body_search"),
                            ("body_grant", "authorize_native_body_reads"),
                            ("body_observe", "observe_native_body_reads")):
        monkeypatch.setattr(AgentConversationService, name,
                            record_operation(operation, getattr(AgentConversationService, name)))

    monkeypatch.setenv("DMB_EVENT_PASSAGE_OFFERS_ENABLED", "1")
    if not lexical:
        monkeypatch.setattr(corpus_source_search, "terms", lambda _: ["no_lexical_match"])
    label = "The party returns to the inn"
    captures = []
    raw = STAFL_RECAP.encode()
    start = raw.index(b"The party heads back")
    end = raw.index(b".", start) + 1

    def event_read(repository, *, request, passage_request, **scope):
        assert repository is lane.repo
        assert request.revision_id == passage_request.graph_revision_id
        assert passage_request.terms.label_predicate == "dnd5e:name"
        assert scope["source_audience_labels"]
        pins = [pin for pin in passage_request.sources if pin.content_sha256 == sha256(raw).hexdigest()]
        assert len(pins) == 1
        pin = pins[0]
        captures.append(passage_request)
        return EventPassageResult(request.revision_id, repository.open_native_source_view(request.space_id).epoch, False, (
            EventPassage("event:test", label, "assertion:test", "timeline:test", "evidence:test",
                pin.source_artifact_id, pin.source_revision_id, pin.content_sha256,
                "span:test", start, end, sha256(raw[start:end]).hexdigest()),
        ))

    monkeypatch.setattr(selective_query, "read_selective_event_passages", event_read)
    replay = _stafl_placement_replay(lane, tmp_path, monkeypatch, "page_body",
                                    finish_after_reads=True)
    assert owner_calls == {"search_grant": [True], "search_observe": [True],
                           "body_grant": [True], "body_observe": [True]}
    assert len(captures) == 1, (replay.measurements,
        [[row["label"] for row in ballot if "Longmont" in row["label"] or "Search admitted" in row["label"]]
         for ballot in replay.source_ballots if ballot])
    section = raw[start:]
    assert replay.source_content.encode() == section
    assert replay.excerpt_sha256 == sha256(section).hexdigest()
    offered = [row for ballot in replay.source_ballots for row in ballot if f"Event: {label}" in row["label"]]
    row, = offered
    assert row["kind"] == "Exact source section"
    assert ("matched terms:" in row["label"]) is lexical
    ballot, = [ballot for ballot in replay.source_ballots if row in ballot]
    assert sum("Longmont Session 3" in candidate["label"] and candidate["kind"] == row["kind"]
               for candidate in ballot) == 1


def _publish_timeline_recaps(lane, world, monkeypatch, sources):
    import re
    from apps.live_control_server.services import native_source_display
    from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans
    from tests.test_native_direct_source_selection import install_recap_passage_reader
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from graph_memory.vnext.domain_runtime import dungeonbuddy_world_domain_contract, dungeonbuddy_dnd5e_custom_predicate_profile
    from tests.test_native_plan_assertions import NOW

    metadata = {}
    for digest, markdown in sources:
        raw = markdown.encode()
        if markdown == STAFL_RECAP:
            campaign, session, title = 'longmont-c2', 3, 'Longmont Session 3'
        else:
            header = markdown.split('---', 2)[1]
            campaign = re.search(r'^campaign_id: (.+)$', header, re.M)[1]
            session = int(re.search(r'^session: (\d+)', header, re.M)[1])
            title = re.search(r'^title: (.+)$', header, re.M)[1].strip('"')
        metadata[digest] = dict(label=title, kind='recap', campaign_id=campaign, session_id=f'session-{session}',
                                status='available', metadata_revision=digest, origin_matches_current_metadata=True)
        publish_native_text_source_evidence(repository=lane.repo, domain_contract=dungeonbuddy_world_domain_contract(),
            semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(), request=NativeTextSourceAdmissionV1(
                space_id=world, admission_id=digest, expected_parent_revision_id=lane.repo.get_head(world).head_revision_id,
                created_at=NOW, body_text=markdown, expected_body_sha256=digest,
                source_classification='dungeonbuddy.source:session_recap', authority='primary',
                origin=dict(namespace='dungeonbuddy.app-recap-source.v1', object_id=digest, revision_id=digest),
                visibility={'kind':'labels_any','labels':['dungeonbuddy.visibility:gm']},
                spans=_recap_source_spans(markdown, raw, digest)))

    original = native_source_display.source_display_metadata
    def display(items, world_id):
        rows = original(items, world_id)
        for item, row in zip(items, rows, strict=True):
            if item.origin and item.origin.object_id in metadata:
                row.update(metadata[item.origin.object_id])
        return rows

    monkeypatch.setattr(native_source_display, 'source_display_metadata', display)
    install_recap_passage_reader(monkeypatch, type(lane.repo.open_native_source_view(world)), [])


def _stafl_placement_replay(lane, tmp_path, monkeypatch, destination, *, finish_after_reads,
                            target_recap=STAFL_RECAP, corpus_sources=(), detailed_trace=False):
    from copy import deepcopy
    from time import perf_counter
    from application_state.build_proposal.service import BuildProposalService
    from apps.live_control_server.services import build_pending_app_pages, build_pending_source, plan_source_turn
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source

    read_stages = []
    pre_save_citations = []
    measurements = {}
    started = 0.0

    def submit(client, body, stage):
        if not detailed_trace:
            return client.post("/api/live/agent/turn", json=body)
        from apps.live_control_server.services.agent_turn_trace import host_work_observer

        spans = {}

        def record_interval(_trace_id, name, start, end, failed):
            span = spans.setdefault(name, {"count": 0, "elapsed_ms": 0.0, "errors": 0})
            span["count"] += 1
            span["elapsed_ms"] += (end - start) * 1000
            span["errors"] += int(failed)

        token = host_work_observer.set(record_interval)
        try:
            return client.post("/api/live/agent/turn", json=body)
        finally:
            host_work_observer.reset(token)
            measurements[stage + "_host_spans"] = spans

    def capture_writer_ready(adapter, provider):
        if provider == "openai":
            measurements["writer_ready_s"] = perf_counter() - started
    monkeypatch.setattr(native_corpus_source, "turn_source_repository", lambda **kwargs: lane.repo)
    monkeypatch.setattr(plan_source_turn, "turn_source_repository", lambda **kwargs: lane.repo)

    def record_read(name, operation):
        def measured(adapter, *args, **kwargs):
            read_stages.append((name, adapter.request.message))
            return operation(adapter, *args, **kwargs)
        return measured

    for owner, name in ((build_pending_app_pages, "discover_pending_app_pages"),
                        (build_pending_source, "prepare_pending_native_source")):
        monkeypatch.setattr(owner, name, record_read(name, getattr(owner, name)))

    proposal_service = BuildProposalService()
    detail = "In Session 3, Stafl offered to identify the party’s items at the inn."
    timeline = f"## Session 3\n\n{detail}" if destination == "page_body" else detail

    def send(client, world, body, decisions):
        nonlocal started
        body["build_authored_references"] = None
        started = perf_counter()
        initial = submit(client, body, "opening")
        measurements["opening_s"] = perf_counter() - started
        assert initial.status_code == 200, initial.text
        question, = initial.json()["knowledge_context"]["completion"]["collaboration"]["questions"]
        assert question["text"] == STAFL_QUESTION
        assert not read_stages
        conversation_id = UUID(body["build_write_capability"]["conversation_id"])
        assert not proposal_service.list(world, conversation_id)
        measurements["opening_jev"] = len(decisions.calls)

        answer = "Fill the page" if destination == "page_body" else "Insert after the paragraph in The place."
        continuation = deepcopy(body)
        service = AgentConversationService()
        revision = service.get_world_pointer(world).revision
        original, = service.list_turns(world, conversation_id)
        continuation.update(turn_id=str(uuid4()), message=answer, clarification_choice=dict(
            turn_id=str(original.turn_id), pointer_revision=revision, answers=[answer]))
        continuation["build_draft_context"]["expected_pointer_revision"] = revision
        capability = continuation["build_write_capability"]
        capability.update(idempotency_key=str(uuid4()), expected_pointer_revision=revision)
        started = perf_counter()
        resumed = submit(client, continuation, "continuation")
        measurements["continuation_jev"] = len(decisions.calls) - measurements["opening_jev"]
        assert resumed.status_code == 200, resumed.text
        record = proposal_service.get(world, UUID(capability["idempotency_key"]))
        assert record.state == "proposed" and not record.inserted_in_draft
        assert record.proposal.target == destination
        assert record.proposal.replacement_markdown == timeline
        assert len(record.proposal.recap_citations) == 1, [
            json.loads(call.content).get("state", {}).get("candidates") for call in decisions.calls
        ]
        citation, = record.proposal.recap_citations
        assert citation.supports == detail
        turn_id = record.reservation.origin.durable_turn_id
        opened = client.get(f"/api/live/agent/worlds/{world}/conversation/turns/{turn_id}/native-body-excerpts/0")
        assert opened.status_code == 200, opened.text
        assert citation.quote in opened.json()["content"]
        pre_save_citations.append(opened.content)
        proof = opened.json()["citation"]
        assert sha256(opened.json()["content"].encode()).hexdigest() == citation.excerpt_sha256
        assert (proof["read_event_id"], proof["section_id"], proof["excerpt_sha256"]) == (
            str(citation.read_event_id), citation.section_id, citation.excerpt_sha256)
        from apps.live_control_server.services import hosted_native_graph_access
        with monkeypatch.context() as denied:
            denied.setattr(hosted_native_graph_access, "conversation_graph_principal",
                lambda *args, **kwargs: SimpleNamespace(role="player"))
            refused = client.get(f"/api/live/agent/worlds/{world}/conversation/turns/{turn_id}/native-body-excerpts/0")
            assert refused.status_code == 403
        if destination == "prose_target":
            assert record.reservation.prose_target.alias == "passage2:insert_after"
        assert all(message == continuation["message"] for _, message in read_stages)
        return resumed

    replay = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True,
        contextual="ambiguous", requested_work="write_current_page", capture_pending=True,
        message=STAFL_REQUEST, dispatch=send, native_body="direct_support", native_source_text=target_recap,
        native_corpus_sources=corpus_sources,
        finish_after_reads=finish_after_reads, stafl_target=destination, proposal_markdown=timeline,
        before_provider=capture_writer_ready)
    assert any(name == "prepare_pending_native_source" for name, _ in read_stages)
    assert replay.turn.status == "completed"
    events = replay.turn.graph_context_execution.events
    selected = next(event for event in reversed(events) if event.kind == "native_retrieval_selected_v2")
    conclusions = [event for event in events if event.kind == "native_read_batch_concluded_v1"]
    if finish_after_reads:
        conclusion, = conclusions
        assert selected.operation == "select_candidates" and conclusion.selection_event_id == selected.event_id
    else:
        assert not conclusions and selected.operation == "finish_retrieval"

    from apps.live_control_server.services.workspace_document_registry import get_committed_page_snapshot

    client, world, turn = replay.client, replay.world, replay.turn
    document_id = replay.request["build_write_capability"]["basis"]["document_id"]
    before = get_committed_page_snapshot(tmp_path, document_id)
    review_url = f"/api/live/agent/worlds/{world}/build-proposals/{turn.completion.action_id}/review"
    without_review = client.post(review_url, json={
        "operation": "confirm", "expected_revision": 1, "apply_id": str(uuid4()),
    })
    assert without_review.status_code == 409, without_review.text
    opened = client.post(review_url, json={"operation": "open", "expected_revision": 0})
    assert opened.status_code == 200, opened.text
    review = opened.json()
    assert review["state"] == "editing" and review["markdown"] == timeline
    assert get_committed_page_snapshot(tmp_path, document_id) == before

    node = {"type": "paragraph", "content": [{"type": "text", "text": detail}]}
    if destination == "prose_target":
        original = replay.request["build_draft_context"]["snapshot"]["draft_markdown"]
        anchor = STAFL_EDITOR[1][2]
        prefix, suffix = original.split(anchor, 1)
        expected = prefix + anchor + "\n\n" + timeline + suffix
        editor = json.loads(review["original_editor_json"])
        anchor_index, = [i for i, block in enumerate(editor["content"])
                         if block["type"] == "paragraph" and block["content"][0]["text"] == anchor]
        editor["content"].insert(anchor_index + 1, node)
        target = {"prose_target": review["prose_target"]}
    else:
        expected = timeline + "\n"
        editor = {"type": "doc", "content": [
            {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "Session 3"}]},
            node,
        ]}
        target = {"page_body_target": review["page_body_target"]}
    apply_id = str(uuid4())
    prepare = {"operation": "prepare", "expected_revision": review["revision"],
        "apply_id": apply_id, **target,
        "after_editor_sha256": sha256(json.dumps(editor, ensure_ascii=False).encode()).hexdigest(),
        "after_draft_sha256": sha256(expected.encode()).hexdigest()}
    withheld = client.post(review_url, json={key: value for key, value in prepare.items() if key not in target})
    assert withheld.status_code in {409, 422}, withheld.text
    pending = client.post(review_url, json=prepare)
    assert pending.status_code == 200, pending.text
    assert pending.json()["state"] == "applying"
    assert get_committed_page_snapshot(tmp_path, document_id) == before

    save_page(tmp_path, document_id, expected)
    saved = get_committed_page_snapshot(tmp_path, document_id)
    assert saved.loaded_revision == before.loaded_revision + 1
    assert saved.markdown == expected
    assert saved.markdown.count(detail) == 1
    confirm = {"operation": "confirm", "expected_revision": pending.json()["revision"], "apply_id": apply_id}
    applied = client.post(review_url, json=confirm)
    assert applied.status_code == 200 and applied.json()["state"] == "applied", applied.text
    assert client.post(review_url, json=confirm).json() == applied.json()
    assert client.get(review_url).json() == applied.json()
    assert get_committed_page_snapshot(tmp_path, document_id) == saved
    citation_url = f"/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/native-body-excerpts/0"
    reopened = client.get(citation_url)
    assert reopened.status_code == 200, reopened.text
    assert pre_save_citations == [reopened.content]

    citations = reopened.json()
    from application_state.agent_conversation.native_corpus import acquired_body_reads

    body_reads = acquired_body_reads(replay.turn.graph_context_execution)
    full_documents = sum(read.excerpt.selector_policy == "native_full_document_v1" for read in body_reads)
    assert full_documents == 0
    assert "Before heading to sleep Stafl asks" in citations["content"]
    assert citations["content"] != target_recap
    measurements.update(section_reads=len(body_reads) - full_documents, full_document_reads=full_documents,
                        source_searches=sum(event.kind == "native_body_search_observed_v1" for event in events))
    return SimpleNamespace(
        requests=tuple(bytes(request.content) for request in replay.writer.calls),
        source_ballots=tuple(json.loads(request.content).get("state", {}).get("candidates", ())
                             for request in replay.decisions.calls),
        source_content=citations["content"],
        excerpt_sha256=citations["citation"]["excerpt_sha256"],
        measurements=measurements,
    )


@pytest.mark.parametrize("destination", ["page_body", "prose_target"])
def test_stafl_on_original_longmont_recap_corpus(lane, tmp_path, monkeypatch, destination):
    from pathlib import Path

    root = Path(__file__).parents[1] / "corpus/eldyrwild-markdown/Longmont Campaign"
    target = root / "Campaign 2/Session Recaps/Session 3 - Recap.md"
    bodies = {}
    for path in sorted(root.glob("Campaign */Session Recaps/Session *.md")):
        raw = path.read_bytes()
        bodies.setdefault(sha256(raw).hexdigest(), (path.relative_to(root).as_posix(), raw.decode()))
    target_body = target.read_bytes()
    target_digest = sha256(target_body).hexdigest()
    assert target_digest in bodies and len(bodies) > 30
    extras = tuple((digest, text) for digest, (_, text) in bodies.items() if digest != target_digest)
    replay = _stafl_placement_replay(lane, tmp_path, monkeypatch, destination, finish_after_reads=True,
        target_recap=target_body.decode(), corpus_sources=extras, detailed_trace=True)
    assert "Before heading to sleep Stafl asks" in replay.source_content
    print(json.dumps({
        "original_recap_count": len(bodies),
        "original_recap_bytes": sum(len(text.encode()) for _, text in bodies.values()),
        "original_recap_inventory_sha256": sha256(json.dumps(list(bodies), separators=(",", ":")).encode()).hexdigest(),
        "excerpt_sha256": replay.excerpt_sha256,
        **replay.measurements,
    }, sort_keys=True))


def test_stafl_final_batch_preserves_exact_writer_requests_and_citation(application_state_dsn, tmp_path, monkeypatch):
    from apps.live_control_server.services.plan_jev_dispatch import PlanJevDispatch
    from tests.test_source_statements import make_lane

    clients = []
    original_run = PlanJevDispatch.run

    async def observe_client(dispatch, **kwargs):
        if dispatch._pending_prefix is not None:
            clients.append(kwargs.get("client"))
        return await original_run(dispatch, **kwargs)

    monkeypatch.setattr(PlanJevDispatch, "run", observe_client)
    arms = []
    for finish_after_reads in (False, True):
        directory = tmp_path / ("final-batch" if finish_after_reads else "explicit-finish")
        directory.mkdir()
        clients.clear()
        with monkeypatch.context() as isolated:
            lane = make_lane(directory, isolated, narrow=True)
            arms.append(_stafl_placement_replay(lane, directory, isolated, "page_body",
                finish_after_reads=finish_after_reads))
        assert len(clients) >= (1 if finish_after_reads else 2)
        assert clients[0] is not None and all(client is clients[0] for client in clients)
    control, candidate = arms
    assert len(control.requests) == len(candidate.requests) == 2
    for left, right in zip(control.requests, candidate.requests, strict=True):
        if left == right:
            continue
        before, after = json.loads(left), json.loads(right)
        compared = {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}
        if compared == {"input"} and isinstance(before["input"], str):
            before, after = json.loads(before["input"]), json.loads(after["input"])
            compared = {key for key in before.keys() | after.keys() if before.get(key) != after.get(key)}
        raise AssertionError({key: (before.get(key), after.get(key)) for key in compared})
    assert control.source_content == candidate.source_content
    assert control.excerpt_sha256 == candidate.excerpt_sha256
    assert candidate.measurements["opening_jev"] == control.measurements["opening_jev"]
    assert candidate.measurements["continuation_jev"] + 1 == control.measurements["continuation_jev"]
    print(json.dumps({
        "explicit_finish": control.measurements,
        "final_batch": candidate.measurements,
        "writer_request_sha256": [sha256(value).hexdigest() for value in candidate.requests],
        "excerpt_sha256": candidate.excerpt_sha256,
    }, sort_keys=True))


@pytest.mark.parametrize("disposition", ["ready", "wrong_kind", "different_page", "remapped_inventory"])
def test_ordinary_build_graph_reference_replays_without_writer(lane, tmp_path, monkeypatch, disposition):
    from apps.live_control_server.services import pi_world_loop

    terminals = []
    reply = pi_world_loop._Worker.reply

    def record(worker, result, expected, *args):
        event = reply(worker, result, expected, *args)
        if event == "complete":
            terminals.append(result)
        return event

    monkeypatch.setattr(pi_world_loop._Worker, "reply", record)
    request = ("Insert a reference to the selected object on the separate Lanterns page."
               if disposition == "different_page"
               else "Insert a reference to the selected object after the orchid paragraph in East.")
    _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True, contextual="unique",
                message=request,
                graph_reference=disposition, read_optional_page=True)
    if disposition in ("ready", "wrong_kind"):
        assert terminals == ["committed" if disposition == "ready" else "question"]


@pytest.mark.parametrize(("message", "disposition"), [
    ("Move the Harbour map to the empty slot on its right.", "ready"),
    ("What would happen if we moved the Harbour map to the right?", "discussion"),
    ("Move the Harbour map to the right slot in the Watchtower row.", "different_row"),
    ("Move the Harbour map to the slot on its right.", "foreign_capture"),
    ("Move the Harbour map to the slot on its right.", "forged_editor"),
    ("What would happen if we moved the Harbour map to the next slot?", "other_discussion"),
    ("How would it look in the empty slot?", "other_discussion"),
    ("How would it look in the empty slot?", "other_discussion_tied_work"),
    ("Move the Harbour map to the empty slot on its right.", "tied_menu"),
    ("Move the Harbour map beside the departure advice to the empty slot on its right.", "duplicate_context"),
])
def test_ordinary_build_image_move_replays_inert_review(lane, tmp_path, monkeypatch, message, disposition):
    if disposition in {"ready", "tied_menu", "duplicate_context", "different_row"}:
        from apps.live_control_server.services import build_related_pages, native_graph_reads

        def unexpected_graph_preparation(*_args, **_kwargs):
            pytest.fail("A local image Review prepared a Graph query")

        def unexpected_page_discovery(*_args, **_kwargs):
            pytest.fail("A local image Review discovered saved pages")

        monkeypatch.setattr(native_graph_reads, "prepare_query", unexpected_graph_preparation)
        monkeypatch.setattr(build_related_pages, "discover", unexpected_page_discovery)
    _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
                message=message, image_move=disposition,
                requested_work=("write_current_page" if disposition in {"ready", "different_row", "duplicate_context"}
                                else None))


def test_ordinary_read_only_discussion_clarifies_a_tied_source_scope(lane, tmp_path, monkeypatch):
    _fresh_case(
        lane, tmp_path, monkeypatch, "discussion_source_tie", False, False, False,
        message="Describe what the image shows and how it relates to the surrounding notes.",
        requested_work="discuss",
    )


def test_native_image_clarification_uses_only_the_intent_ballot(lane, tmp_path, monkeypatch):
    from apps.live_control_server.services import build_related_pages, native_graph_reads

    def unexpected_graph_preparation(*_args, **_kwargs):
        pytest.fail("Image clarification prepared a Graph query")

    monkeypatch.setattr(native_graph_reads, "prepare_query", unexpected_graph_preparation)
    def unexpected_page_discovery(*_args, **_kwargs):
        pytest.fail("Image clarification discovered saved pages")

    monkeypatch.setattr(build_related_pages, "discover", unexpected_page_discovery)
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        message="Can you do that to the picture?", requested_work="clarify_request",
        image_move="clarification", capture_pending=True,
    )
    assert case.response.status_code == 200, case.response.text
    opening, = [json.loads(call.content) for call in case.decisions.calls]
    assert set(opening["questions"]) == {"requested_work"}
    from application_state.agent_conversation.surface_action_catalog import opening_action_menu

    assert opening["state"]["interaction"]["surface"] == "build"
    assert opening["questions"]["requested_work"]["criteria"] == dict.fromkeys(opening_action_menu("build"))
    assert "related_page_labels" not in opening["state"]["interaction"]
    assert case.turn.graph_context_receipt.native_query.schema_ == "dmb_native_build_request_query_v1"
    assert case.turn.completion.collaboration.kind == "questions"
    assert not any(event.kind == "native_build_query_settled_v1"
                   for event in case.turn.graph_context_execution.events)


def test_deferred_image_advice_clarifies_before_graph_preparation(lane, tmp_path, monkeypatch):
    from apps.live_control_server.services.agent_turn_service import _PolicyExecutionAdapter

    def inspect(adapter, provider):
        assert provider == "typesafe"
        assert callable(adapter.prepare_deferred_build_query)

    def unexpected_graph_settlement(*args):
        raise AssertionError("Source-scope clarification must precede Graph settlement")

    monkeypatch.setattr(_PolicyExecutionAdapter, "settle_deferred_build_query", unexpected_graph_settlement)

    _fresh_case(
        lane, tmp_path, monkeypatch, "discussion_source_tie", False, False, False,
        message="How would the Harbour map look in the slot to its right?",
        requested_work="discuss", image_move="other_discussion", before_provider=inspect,
    )


def test_graph_nomination_preparation_uses_the_admitted_build_capture(lane, tmp_path, monkeypatch):
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services import build_graph_reference

    message = "After the orchid paragraph in East, add a line about a copper lamp."
    prepared = []

    def inspect(adapter, provider):
        if provider != "typesafe" or prepared:
            return
        execution = adapter.fence.turn.graph_context_execution
        principal = adapter.native_query_context.principal
        selected = build_graph_reference.captured_build_graph_reference(execution)
        assert selected is not None

        def admitted_candidates(world_id, caller):
            assert world_id == lane.world.world_id
            assert caller is principal
            return (build_graph_reference.BuildGraphReferenceCandidate(reference=selected, entity_kind="threat"),)

        monkeypatch.setattr(build_graph_reference, "read_build_graph_reference_candidates", admitted_candidates)
        decision = build_graph_reference.prepare_build_graph_reference_decision(
            execution, principal, title="Edge", dialogue=(),
        )
        assert decision.question == message
        assert decision.basis == execution.policy.action.write_capability.basis
        assert decision.author_selected == selected
        state = decision.request().state
        assert state["author_selected_object"] == "object1"
        assert state["graph_objects"]["object1"]["name"] == selected.label
        assert selected.node_id not in decision.request().model_dump_json()
        with monkeypatch.context() as patch:
            changed = selected.model_copy(update={"graph_revision": "changed"})
            candidate = build_graph_reference.BuildGraphReferenceCandidate(reference=changed, entity_kind="threat")
            patch.setattr(build_graph_reference, "read_build_graph_reference_candidates", lambda *_: (candidate,))
            with pytest.raises(ApplicationStateConflictError, match="identity changed"):
                build_graph_reference.prepare_build_graph_reference_decision(
                    execution, principal, title="Edge", dialogue=(),
                )
        prepared.append(decision)

    _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True,
                contextual="unique", message=message, before_provider=inspect)
    assert len(prepared) == 1


@pytest.mark.parametrize("reference_image", ["saved", "unbound", "wrong_same_page", "saved_large"])
def test_build_selected_revision_uses_only_the_bound_saved_image(lane, tmp_path, monkeypatch, reference_image):
    _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True, reference_image=reference_image)


def test_image_grounded_revision_continues_with_its_original_image(lane, tmp_path, monkeypatch):
    _fresh_case(lane, tmp_path, monkeypatch, "target_unavailable", True, False, True,
        reference_image="saved")


def _fresh_case(lane,tmp_path,monkeypatch,failure,with_draft,saved,proposal,*,recovery_dsn=None,recovery_mutation=None,retry_mutation=None,connected_review=None,native_body=None,authored_source=None,historical_query_versions=None,direct_source=False,native_source_text=None,before_provider=None,message=None,capture_write=False,selection_probabilities=None,reference_image=None,saved_statblock=False,proposal_markdown=None,requested_work=None,dispatch=None,source_need="source_lookup",read_optional_page=False,variant_validation="valid",lore_limitation=False,contextual=False,graph_reference=None,image_move=None,capture_pending=False,cite_optional_page=False,finish_after_reads=False,stafl_target=None,native_corpus_sources=(),extra_optional_pages=(),include_keyword_hint=False,real_world_binding=False,anchored_bound_only=False,source_only_graph_available=False,typed_heading=False):
    from apps.live_control_server.routes import agent
    from apps.live_control_server.services import native_graph_reads as native, managed_world_graph_projection as managed
    from apps.live_control_server.services import build_jev_runtime as factory
    if historical_query_versions is not None:
        from dataclasses import replace
        from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV3
        prepare_current = native.prepare_query
        def prepare_historical_first(*args, **kwargs):
            context, query = prepare_current(*args, **kwargs)
            if not historical_query_versions:
                raw = query.model_dump(mode='json', by_alias=True, exclude={'object_matches'})
                query = NativeGraphQueryV3.model_validate(raw | {'schema':'dmb_native_graph_query_v3'})
                context = replace(context, query=query)
            historical_query_versions.append(query.schema_)
            return context, query
        monkeypatch.setattr(native, 'prepare_query', prepare_historical_first)
    publish(lane, qualified=True)
    world = lane.world.world_id
    if saved_statblock:
        from apps.live_control_server.services import statblock_saved_revision
        from application_state.world_mechanics.types import MechanicsLocator

        locator = MechanicsLocator(provider="dungeonmind", statblock_id="sb_meatmind",
            revision_id="rev_meatmind", contract="dungeonmind.dungeonbuddy-statblocks",
            contract_version="1.0.0", definition_digest="sha256:" + "a" * 64)
        draft_id = str(uuid4())
        definition = {"identity": {"name": "Meat Mind"}, "vitality": {"hit_points": 41}}
        if dispatch or requested_work == "draft_in_conversation":
            from tests.test_statblock_acceptance_reconciliation import _definition

            definition = _definition().model_dump(mode="json")
        monkeypatch.setattr(statblock_saved_revision, "iter_saved_mechanics",
            lambda root, *, world_id, optional_lookup: [("Meat Mind", draft_id, locator)] if world_id == world else [])
        def reject_pdf_read(*args, **kwargs):
            pytest.fail("Ordinary Build tried to read the original PDF")

        monkeypatch.setattr(type(lane.repo), "get_native_pdf_source", reject_pdf_read, raising=False)
        pdf_support = {"scope": {"managed_world_id": world, "native_world_id": world,
                                 "binding_version": 1, "revision_id": lane.repo.get_head(world).head_revision_id,
                                 "scope_mode": "world", "campaign_id": None},
                       "support": [{"assertion_id": "assertion:fixture", "evidence_ref_id": STORED_STATBLOCK_EVIDENCE_ID,
                                    "text": "Hit Points 41"}]}
        if saved_statblock in {"associated", "by-name"}:
            from apps.live_control_server.integrations.dungeonmind import native_registry_source
            from apps.live_control_server.services import native_graph_inspection, native_pdf_evidence
            monkeypatch.setattr(native_registry_source, "read_repository", lambda: lane.repo)
            monkeypatch.setattr(native_pdf_evidence, "reviewed_pdf_regions", lambda *args, **kwargs: ("crop",))
            monkeypatch.setattr(native_graph_inspection, "statblock_pdf_support",
                                lambda ref, *_, **__: pdf_support | {"scope": pdf_support["scope"] | {"revision_id": ref.graph_revision}})

        def open_statblock(root, *, world_id, draft_id, revision_id):
            assert world_id == world and revision_id == locator.revision_id
            return {"world_id": world_id, "draft_id": draft_id,
                    "locator": locator.model_dump(mode="json"), "resource": {"definition": definition}}
        monkeypatch.setattr(statblock_saved_revision, "open_version", open_statblock)
    original_revision = lane.repo.get_head(world).head_revision_id
    page = create_page_fixture(tmp_path, world_id=world, campaign_id=world, title='Working page',
        kind='worldbuilding_source', source_domain='worldbuilding', document_class='lore',
        authority_state='draft', visibility_state='internal')
    image_markdown = ''
    if reference_image:
        from io import BytesIO
        from PIL import Image
        from application_state import media

        original = BytesIO()
        if reference_image == "saved_large":
            from random import Random

            fixture = Image.frombytes("RGB", (1024, 1024), Random(7).randbytes(1024 * 1024 * 3))
            fixture.paste((217, 22, 67), (0, 0, 64, 64))
        else:
            fixture = Image.new("RGB", (64, 48), (217, 22, 67))
        fixture.save(original, format="PNG")
        asset = media.stage_image(original.getvalue(), "local_operator", {"fixture": "bath house map"})
        wrong = media.stage_image(original.getvalue(), "local_operator", {"fixture": "unrelated artwork"})
        image_markdown = (f"![Other artwork](dmb-media:{wrong['asset_id']})\n\n"
            + "Unrelated introduction.\n\n"
            + f"![Bath house map](dmb-media:{asset['asset_id']})\n\n")
    save_page(tmp_path, page.document_id, '# Working page\n\n'
        + (image_markdown if reference_image in {"saved", "wrong_same_page", "saved_large"} else '')
        + 'A proposed conversation.\n'
        + ('\n[Earlier source](/api/live/agent/worlds/private-anchor-world/conversation/turns/'
           'dce12f18-57c9-4a88-9a8d-b88bab785978/native-body-excerpts/0)\n\n'
           '![Orchard map](dmb-media:private-anchor-image)\n' if failure == 'anchored_discussion' else ''))
    if image_move:
        from io import BytesIO
        from PIL import Image
        from application_state import media
        from application_state.content import pages
        from application_state.content.markdown_source_blocks import source_block_spans
        from application_state.content.page_presentation import BlockBinding, PagePresentation, Row, Slot

        picture = BytesIO()
        Image.new("RGB", (30, 20), (48, 75, 65)).save(picture, "PNG")
        asset_id = str(media.stage_image(picture.getvalue(), "local_operator", {"fixture": "Harbour map"})["asset_id"])
        media_markdown = f"![Harbour map](dmb-media:{asset_id})"
        rows = [("harbour-row", "left-slot", "right-slot", [("map-block", media_markdown)])]
        if image_move == "duplicate_context":
            rows[0][3].insert(0, ("when-block", "Leave after sunset and the third bell."))
            rows.append(("inn-row", "inn-left", "inn-right", [
                ("coat-block", "Borrow a dry coat from the innkeeper."),
                ("repeat-map", media_markdown),
            ]))
        markdown = "\n\n".join(text for _, _, _, row in rows for _, text in row) + "\n"
        raw = markdown.encode()
        bindings = {
            block_id: BlockBinding(id=block_id, byte_start=start, byte_end=end, sha256=sha256(raw[start:end]).hexdigest())
            for block_id, (start, end) in zip(
                (block_id for _, _, _, row in rows for block_id, _ in row), source_block_spans(markdown), strict=True,
            )
        }
        layout = PagePresentation(markdown_sha256=sha256(raw).hexdigest(), items=[
            Row(id=row_id, min_height=16, line_mode="border", slots=[
                Slot(id=left_id, width=7, blocks=[bindings[key] for key, _ in row]),
                Slot(id=right_id, width=5, blocks=[]),
            ]) for row_id, left_id, right_id, row in rows
        ])
        saved_basis = pages.committed_page(page.document_id, world_id=world)
        pages.commit_page(page.document_id, markdown, world_id=world,
                          expected_revision=saved_basis.page.object_revision,
                          expected_working_copy_revision=saved_basis.working_copy_revision,
                          page_presentation=layout)
        image_editor = json.dumps({"type": "doc", "content": [{
            "type": "pageRow", "attrs": {"id": row_id, "min_height": 16, "line_mode": "border"},
            "content": [
                {"type": "pageSlot", "attrs": {"id": left_id, "width": 7}, "content": [{
                    "type": "paragraph", "attrs": {"pageBlockId": key}, "content": [
                        {"type": "mediaImage", "attrs": {"assetId": asset_id, "alt": "Harbour map"}}
                        if text == media_markdown else {"type": "text", "text": text},
                    ],
                } for key, text in row]},
                {"type": "pageSlot", "attrs": {"id": right_id, "width": 5}},
            ],
        } for row_id, left_id, right_id, row in rows]})
    source = get_workspace_document_snapshot(tmp_path, page.document_id)
    draft = None
    editor_json = None
    if with_draft:
        from application_state.agent_conversation.build_draft_context import BuildDraftSnapshotV1, BuildDraftContextRequestV1
        from tests.application_state.test_agent_conversation_postgres import _new
        service = AgentConversationService()
        conversation = _new(service,world)
        pointer = service.get_world_pointer(world)
        text = image_markdown + 'An unsaved orchid possibility. Never a played fact. 🌸'
        if contextual:
            def block(kind, content, **attrs):
                node = {"type": kind, "content": [{"type": "text", "text": content}]}
                return node | ({"attrs": attrs} if attrs else {})

            protected = []
            protected_markdown = ""
            if contextual in {"mixed", "caret"}:
                protected = [{
                    "type": "callout", "attrs": {"kind": "gm-note", "label": "Keep hidden"},
                    "content": [block("paragraph", "Do not reveal the orchid.")],
                }]
                protected_markdown = "> [!GM-NOTE] Keep hidden\n> Do not reveal the orchid.\n\n"
            editor_json = json.dumps({"type": "doc", "content": [
                block("heading", "West", level=2), block("paragraph", text),
                *protected, block("heading", "East", level=2), block("paragraph", text),
            ]}, ensure_ascii=False)
            text = f"## West\n\n{text}\n\n{protected_markdown}## East\n\n{text}\n"
            if stafl_target:
                editor_json = json.dumps({"type": "doc", "content": [
                    node for level, heading, paragraph in STAFL_EDITOR
                    for node in (block("heading", heading, level=level), block("paragraph", paragraph))
                ]}, ensure_ascii=False)
                text = "\n".join(f"{'#' * level} {heading}\n\n{paragraph}\n"
                    for level, heading, paragraph in STAFL_EDITOR)
        snapshot = BuildDraftSnapshotV1(world_id=world,document_id=page.document_id,
            registry_revision=source.loaded_revision,content_sha256=source.content_sha256,visibility='internal',
            draft_markdown=text,draft_sha256=sha256(text.encode()).hexdigest(),
            editor_sha256=sha256(editor_json.encode()).hexdigest() if editor_json else 'c'*64,draft_generation=3)
        draft = BuildDraftContextRequestV1(snapshot=snapshot,conversation_id=conversation.conversation_id,
            expected_pointer_revision=pointer.revision)
    selected = AuthoredGraphReferencesV1(references=(AuthoredGraphReferenceV1(managed_world_id=world,
        native_world_id=world, binding_version=1, graph_revision=original_revision,
        node_id=lane.ids['B'], label='DISPLAY ONLY: never evidence'),))
    if saved_statblock in {"associated", "by-name"}:
        from apps.live_control_server.services import statblock_definition_validation
        from apps.live_control_server.integrations.dungeonmind_statblocks.definition_digest import compute_definition_digest
        from apps.live_control_server.integrations.dungeonmind_statblocks.generated import ValidationReceiptV1

        def validate_variant(*, definition, client=None):
            if variant_validation is None:
                return SimpleNamespace(validation_receipt=None, failure_category=None)
            if variant_validation == "malformed":
                raise ValueError("validation digest mismatch between response and receipt")
            digest = "sha256:" + "0" * 64 if variant_validation == "mismatched" else compute_definition_digest(definition)
            status = "valid" if variant_validation == "mismatched" else variant_validation
            receipt = ValidationReceiptV1.model_validate(dict(definition_digest=digest,
                status=status, issues=[], mode="editor_preview",
                canonicalizer_version="statblock-canonicalizer-v1",
                validator_version="statblock-validator-v1.2", validated_at="2026-01-01T00:00:00Z"))
            return SimpleNamespace(definition_digest=digest, validation_receipt=receipt)

        monkeypatch.setattr(statblock_definition_validation, "validate_definition", validate_variant)
        from application_state.world_mechanics import service as associations
        from application_state.world_mechanics.types import WorldMechanicsTarget
        from apps.live_control_server.services import world_creature_selection

        target = WorldMechanicsTarget(
            managed_world_id=world, native_world_id=world, binding_version=1,
            graph_revision_id=original_revision, node_id=lane.ids["B"],
            label="Meat Mind", kind="creature", role="", campaign_scope=None,
        )
        record = SimpleNamespace(
            association_id=uuid4(),
            request=SimpleNamespace(target=target, draft_id=draft_id),
            proof=SimpleNamespace(locator=locator),
        )
        monkeypatch.setattr(associations, "list_current", lambda **kwargs: [record])
        monkeypatch.setattr(world_creature_selection, "catalog", lambda *args, **kwargs: SimpleNamespace(
            managed_world_id=world, native_world_id=world, binding_version=1, revision_id=kwargs["revision_id"], head_revision_id=lane.repo.get_head(world).head_revision_id if saved_statblock == "by-name" or (dispatch and kwargs["revision_id"] != original_revision) else original_revision, targets=(target,),
        ))
        monkeypatch.setattr(statblock_saved_revision, "iter_saved_mechanics", lambda *args, **kwargs: [
            *([("Meat Mind", str(uuid4()), locator.model_copy(update={"revision_id": "rev_wrong"}))] if saved_statblock == "associated" else []),
            ("Meat Mind", draft_id, locator),
        ])
    if failure in {'revision','node','reference_world'}:
        field,value = {'revision':('graph_revision','rev:missing'), 'node':('node_id','ent:missing'),
            'reference_world':('managed_world_id','foreign-world')}[failure]
        selected = selected.model_copy(update={'references':(selected.references[0].model_copy(update={field:value}),)})
    quoted_offer = failure in {"quoted_native_offer", "quoted_competing"}
    if failure == "current_page_passages":
        native_source_text = source.markdown
    if stafl_target:
        _publish_timeline_recaps(lane, world, monkeypatch,
            [(sha256(native_source_text.encode()).hexdigest(), native_source_text), *native_corpus_sources])
    elif authored_source or direct_source in {'covered-batch', 'lexical-then-page-and-passage'} or native_source_text is not None:
        from dungeonmind.application.vnext import publish_native_text_source_evidence, list_admitted_native_text_sources
        from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
        from graph_memory.vnext.domain_runtime import dungeonbuddy_world_domain_contract, dungeonbuddy_dnd5e_custom_predicate_profile
        from tests.test_native_plan_assertions import NOW, GM
        from apps.live_control_server.integrations.dungeonmind.native_corpus_source import prepare_native_source_context
        from application_state.agent_conversation.authored_graph_references import AuthoredSourceReferenceV1, AuthoredReferencesV2
        from application_state.agent_conversation.native_source_catalog import section_catalog
        human_text=native_source_text or '# Opening\nA proposed note.\n# Episode\nThe source describes a source-local episode. 🌿\n'
        raw=human_text.encode()
        published = authored_source == 'published_recap'
        start = raw.index(b'# Episode') if published else 0
        span = dict(client_ref='opening', evidence_role='context', start_byte=start,
            end_byte=len(raw), expected_slice_sha256=sha256(raw[start:]).hexdigest())
        spans = [span]
        if published:
            from apps.live_control_server.integrations.dungeonmind.native_recap_source_admission import _recap_source_spans

            span['domain_metadata'] = [dict(schema_term='dungeonbuddy.domain_metadata:world_context_v1',
                payload={'context_type': 'recap_passage', 'planned': False})]
            spans.append(_recap_source_spans(human_text, raw, sha256(raw).hexdigest())[0])
        classification = ('dungeonbuddy.source:session_recap' if published or not authored_source
                          and direct_source not in {"ordinary-passages", "lexical-then-page-and-passage", "covered-batch", "lexical-world"}
                          else 'dungeonbuddy.source:worldbuilding')
        native_origin = None
        if failure in {"native_offer", "native_competing"} or quoted_offer:
            original = create_page_fixture(tmp_path, world_id=world, campaign_id=world, title="Episode original",
                kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
                authority_state="draft", visibility_state="internal")
            original = save_page(tmp_path, original.document_id, human_text)
            native_origin = dict(namespace="dungeonbuddy.workspace-document-registry",
                object_id=original.document_id, revision_id=f"registry-revision:{original.revision}")
        if failure == "current_page_passages":
            from application_state.content import pages
            from apps.live_control_server.services.saved_page_passages import support_spans
            current_page = pages.committed_page(page.document_id, world_id=world)
            native_origin = dict(namespace="dungeonbuddy.workspace-document-registry",
                object_id=page.document_id, revision_id=f"registry-revision:{current_page.page.object_revision}")
            spans = list(support_spans(raw))
        if direct_source in {'ordinary-passages', 'covered-batch'}:
            from apps.live_control_server.services.saved_page_passages import support_spans
            spans.extend(support_spans(raw))
        def publish_selected_text(request):
            return publish_native_text_source_evidence(repository=lane.repo,
                domain_contract=dungeonbuddy_world_domain_contract(),
                semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(),request=request)
        admission_key = 'human-selected-source'
        if native_origin and failure == "quoted_native_offer":
            from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import (
                workspace_admission_id, WHOLE_DOCUMENT_SPAN_REF)
            span["client_ref"] = WHOLE_DOCUMENT_SPAN_REF
            admission_key = workspace_admission_id(SimpleNamespace(native_world_id=world, binding_version=1),
                world, original.document_id, original.revision, sha256(raw).hexdigest())
        primary = NativeTextSourceAdmissionV1(
                space_id=world,admission_id=admission_key,origin=native_origin,expected_parent_revision_id=lane.repo.get_head(world).head_revision_id,
                created_at=NOW,body_text=human_text,expected_body_sha256=sha256(raw).hexdigest(),source_classification=classification,authority='primary',
                visibility={'kind':'labels_any','labels':['dungeonbuddy.visibility:gm']},spans=spans)
        admission = publish_selected_text(primary)
        # Additional documents have independent bodies and no primary page origin.
        # The calling fixture supplies any registered recap spans at publication.
        for digest, text in native_corpus_sources:
            assert sha256(text.encode()).hexdigest() == digest
            publish_selected_text(NativeTextSourceAdmissionV1(
                space_id=world, admission_id=digest,
                expected_parent_revision_id=lane.repo.get_head(world).head_revision_id,
                created_at=NOW, body_text=text, expected_body_sha256=digest,
                source_classification='dungeonbuddy.source:session_recap',
                authority=primary.authority, visibility=primary.visibility,
                spans=[dict(client_ref='opening', evidence_role='context', start_byte=0,
                            end_byte=len(text.encode()), expected_slice_sha256=digest)],
            ))
        if failure == "quoted_competing":
            other = create_page_fixture(tmp_path, world_id=world, campaign_id=world, title="Episode alternate",
                kind="worldbuilding_source", source_domain="worldbuilding", document_class="lore",
                authority_state="draft", visibility_state="internal")
            alternate = human_text + "\nA separate telling."
            other = save_page(tmp_path, other.document_id, alternate)
            digest = sha256(alternate.encode()).hexdigest()
            second = publish_selected_text(NativeTextSourceAdmissionV1.model_validate(primary.model_dump() | dict(
                admission_id="alternate", origin=dict(native_origin, object_id=other.document_id,
                    revision_id=f"registry-revision:{other.revision}"),
                expected_parent_revision_id=lane.repo.get_head(world).head_revision_id,
                body_text=alternate, expected_body_sha256=digest,
                spans=[dict(span, end_byte=len(alternate.encode()), expected_slice_sha256=digest)])))
        if authored_source:
            context=prepare_native_source_context(managed_world_id=world,principal=GM,repository=lane.repo,
                resolve_identity=lambda _:SimpleNamespace(managed_world_id=world,native_world_id=world,binding_version=1,provisioning_id=None))
            meta=next(row for row in list_admitted_native_text_sources(context.access).sources if row.source_artifact.source_artifact_id==admission.source_artifact_id)
            sections=section_catalog(human_text,source_artifact_id=admission.source_artifact_id,native_source_revision_id=admission.source_revision_id,content_sha256=sha256(raw).hexdigest())
            section_id = None if authored_source == 'full_document' else sections[1].section_id
            if published:
                from apps.live_control_server.integrations.dungeonmind.native_corpus_source import _recap_span_pin
                from application_state.agent_conversation.native_corpus import published_recap_section_id
                from tests.test_native_direct_source_selection import install_recap_passage_reader

                view = context.access.source_view
                proof = context.access.parsed.get_evidence(admission.bindings[0].evidence_ref_id)
                stored = view.get_native_text_source(source_artifact_id=admission.source_artifact_id,
                    source_revision_id=admission.source_revision_id, span_id=proof.source_span_ref_id)
                section_id = published_recap_section_id(_recap_span_pin(meta.source_artifact,
                    meta.source_revision, stored.span_proof))
                install_recap_passage_reader(monkeypatch, type(view), [])
            source_ref=AuthoredSourceReferenceV1(managed_world_id=world,native_world_id=world,binding_version=1,knowledge_revision=context.authority.revision_id,
                source_artifact_id=admission.source_artifact_id,source_revision_id=admission.source_revision_id,evidence_ref_id=admission.bindings[0].evidence_ref_id,content_sha256=sha256(raw).hexdigest(),
                selection_kind='full_document' if authored_source=='full_document' else 'section',section_id=section_id,label='DISPLAY ONLY source label')
            if failure == "quoted_competing":
                other_ref = source_ref.model_copy(update=dict(source_artifact_id=second.source_artifact_id,
                    source_revision_id=second.source_revision_id, evidence_ref_id=second.bindings[0].evidence_ref_id,
                    content_sha256=digest))
                selected=AuthoredReferencesV2(references=selected.references + (source_ref, other_ref))
            else:
                selected=AuthoredReferencesV2(references=(() if authored_source=='source_only' else selected.references)+(source_ref,))
    admit_unrelated(lane, 'after-human-pick-before-http')
    current_revision = lane.repo.get_head(world).head_revision_id
    assert current_revision != original_revision
    if graph_reference:
        from apps.live_control_server.services import build_graph_reference, build_related_pages

        def unexpected_related_page_read(*_args, **_kwargs):
            pytest.fail("Graph-reference review opened an unrelated authoring page")

        monkeypatch.setattr(build_related_pages, "materialize", unexpected_related_page_read)
        def unexpected_page_discovery(*_args, **_kwargs):
            pytest.fail("Graph-reference review discovered unrelated authoring pages")

        monkeypatch.setattr(build_related_pages, "discover", unexpected_page_discovery)
        reference = selected.references[0].model_copy(update={"graph_revision": current_revision})
        selected = selected.model_copy(update={"references": (reference,)})
        identities = [{"node_id": reference.node_id, "label": reference.label, "kind": "threat", "selectable": True}]
        if graph_reference == "remapped_inventory":
            from dataclasses import replace

            identities.append({"node_id": "fixture-other", "label": "Other threat", "kind": "threat", "selectable": True})
            original_complete = AgentConversationService.complete_build_graph_reference_turn

            def complete_with_remap(service, *, decision, **kwargs):
                first, second = decision.candidates
                remapped = second.model_copy(update={"reference": second.reference.model_copy(update={"node_id": "fixture-remapped"})})
                altered = replace(decision, candidates=(first, remapped))
                assert altered.request() == decision.request()
                return original_complete(service, decision=altered, **kwargs)

            monkeypatch.setattr(AgentConversationService, "complete_build_graph_reference_turn", complete_with_remap)
        def read_reference_inventory(scope, principal):
            ballots = [json.loads(call.content)["questions"] for call in decisions.calls]
            assert len(ballots) >= 2
            assert set(ballots[0]) == {"requested_work", "source_need"}
            assert "typed_graph_reference" in ballots[1]
            return {
                "scope": {"managed_world_id": world, "native_world_id": world, "binding_version": 1,
                          "revision_id": current_revision, "scope_mode": "world", "campaign_id": None},
                "identities": identities,
            }

        monkeypatch.setattr(build_graph_reference, "authoring_identities", read_reference_inventory)

        prepare_query = native.prepare_query

        def prepare_after_ballot(*args, **kwargs):
            ballots = [json.loads(call.content)["questions"] for call in decisions.calls]
            assert len(ballots) == 2
            assert set(ballots[0]) == {"requested_work", "source_need"}
            assert "typed_graph_reference" in ballots[1]
            return prepare_query(*args, **kwargs)

        monkeypatch.setattr(native, "prepare_query", prepare_after_ballot)
    binding = SimpleNamespace(managed_world_id=world, native_world_id=world, binding_version=1, provisioning_id=None)
    if not real_world_binding:
        # Import before replacing the resolver so later Worlds cannot inherit
        # this case's binding through the publication module's imported alias.
        from apps.live_control_server.services import document_search_publication
        monkeypatch.setattr(document_search_publication, 'resolve_managed_source_identity', lambda _: binding)
        monkeypatch.setattr(managed, 'resolve_managed_source_identity', lambda _: binding)
        monkeypatch.setattr(native, 'resolve_managed_world_binding', lambda _: binding)
    if authored_source=='source_only' and not source_only_graph_available:
        from apps.live_control_server.services.world_graph_projection import WorldGraphProjectionServiceError
        def no_object_binding(_):
            raise WorldGraphProjectionServiceError('No active object Graph',code='native_graph_binding_missing',status_code=409)
        monkeypatch.setattr(native,'resolve_managed_world_binding',no_object_binding)
    monkeypatch.setattr(agent, 'repo_root', lambda: tmp_path)
    monkeypatch.setattr(agent, 'session_dir', lambda: tmp_path / 'sessions')
    monkeypatch.setattr(agent, '_managed_world_root', lambda: tmp_path)
    monkeypatch.setattr('apps.live_control_server.services.build_document_proposal.managed_world_data_root',lambda:tmp_path)
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_MODE', 'local_operator')
    monkeypatch.setenv('DMB_AGENT_GRAPH_AUTH_ENVIRONMENT', 'local')
    token = 'synthetic-native-build-test-token-1234567890'
    monkeypatch.setenv('DMB_AGENT_GRAPH_LOCAL_OPERATOR_TOKEN', token)
    monkeypatch.setenv('TYPESAFE_JEV_API_KEY', 'synthetic-only')
    monkeypatch.setenv('OPENAI_API_KEY', 'synthetic-only')
    monkeypatch.setattr('apps.live_control_server.services.agent_graph_policy.resolve_agent_graph_openai_inference',
        lambda **_: ('openai-api', 'gpt-6.1-sol', 'https://api.openai.com/v1'))
    classic_calls = []
    def classic(*_args, **_kwargs):
        classic_calls.append('classic_graph_services')
        raise AssertionError('Fresh Build used classic Graph broker instead of shared native access')
    monkeypatch.setattr('apps.live_control_server.integrations.dungeonmind.world_graph_reads.direct_services_from_config', classic)

    optional_contents = {}
    if read_optional_page:
        monkeypatch.setattr("apps.live_control_server.services.build_related_pages.root", lambda: tmp_path)
        optional_contents = {"Optional lore": "The linen inventory lists six towels."
                             if cite_optional_page else "This unrelated lore should remain unread.",
                             **dict(extra_optional_pages)}
        for title, markdown in optional_contents.items():
            optional_page = create_page_fixture(tmp_path, world_id=world, campaign_id=world,
                title=title, kind="worldbuilding_source", source_domain="worldbuilding",
                document_class="lore", authority_state="draft", visibility_state="internal")
            save_page(tmp_path, optional_page.document_id, markdown)

    class Decisions(httpx2.AsyncBaseTransport):
        def __init__(self):
            self.calls = []
            self.deny_routing=False
        async def handle_async_request(self, req):
            self.calls.append(req)
            if failure == 'split_question_retry' and len(self.calls) == 1:
                return httpx2.Response(400, request=req, json={'error': {'message': 'Synthetic rejected decision request'}})
            if before_provider is not None:
                before_provider(writer.adapter, 'typesafe')
            body = json.loads(req.content)
            answers = {}
            candidates=body.get('state',{}).get('candidates',[])
            selected={i for i,c in enumerate(candidates) if (saved and c['kind'].startswith('Saved authored page block'))
                or (saved_statblock == "associated" and c["kind"] == "Saved statblock; bound World reference")
                or (saved_statblock and saved_statblock != "associated" and c["kind"].startswith("Saved statblock"))
                or ((failure=='used_rules' or failure=='mixed_questions' and writer.review is not None) and c['kind']=='public_rules_lookup')
                or (native_body and c['kind'] in ({'Bounded Core source passage; metadata choice, not evidence', 'Bounded recap read; metadata choice, not evidence'} | ({'Source lexical navigation; not evidence or semantic completeness'} if direct_source=='mixed' else set()) if direct_source else {'Source lexical navigation; not evidence or semantic completeness','Explicit full-document read'} | ({'Bounded Core source passage; metadata choice, not evidence'} if any(c['kind'].startswith('Navigation scan:') for c in body['state'].get('examined_subjects',[])) else set())))}
            if direct_source == "search-only":
                selected.update(i for i, c in enumerate(candidates)
                    if c["kind"] == "Source lexical navigation; not evidence or semantic completeness")
            if read_optional_page:
                selected.update(i for i, candidate in enumerate(candidates)
                    if candidate['kind'] == 'Saved authored Worldbuilding page'
                    and candidate['label'] in optional_contents)
            if stafl_target and candidates:
                sections = {i for i, c in enumerate(candidates)
                    if c["kind"] in {"Exact source section", "Select passage from inspected source"}
                    and ("stafl" in c["label"].casefold() or "Event:" in c["label"])}
                navigation = {i for i, c in enumerate(candidates)
                    if c["kind"] == "Source lexical navigation; not evidence or semantic completeness"}
                selected = sections or navigation
            if failure == "deferred_graph_citation":
                objects = {i for i, c in enumerate(candidates) if "Native Graph object;" in c["kind"]}
                selected = objects | selected if direct_source == 'mixed' else objects
            if direct_source in {'lexical-sections', 'lexical-world'}:
                selected = {i for i, c in enumerate(candidates)
                    if c['kind'] in {'Source lexical navigation; not evidence or semantic completeness',
                                     'Exact source section'}}
            if direct_source == 'lexical-then-page-and-passage':
                sections = {i for i, c in enumerate(candidates)
                            if c['kind'] == 'Exact source section' and 'Episode' in c['label']}
                selected = ({i for i, c in enumerate(candidates)
                             if c['kind'] == 'Source lexical navigation; not evidence or semantic completeness'}
                            if not sections else sections | {i for i, c in enumerate(candidates)
                             if c['kind'] == 'Saved authored Worldbuilding page' and c['label'] in optional_contents})
                if sections and failure == 'deferred_graph_citation':
                    selected.update(objects)
            if direct_source in {'lexical-then-direct', 'lexical-then-direct-with-body'}:
                from application_state.agent_conversation.jev_retrieval_contract import DIRECT_RECAP_PASSAGE_KIND

                scanned = any(c['kind'].startswith('Navigation scan:')
                              for c in body['state'].get('examined_subjects', []))
                if scanned:
                    selected = {i for i, c in enumerate(candidates) if c['kind'] == DIRECT_RECAP_PASSAGE_KIND
                                and 'Session 9 recap' in c['label']}
                    if direct_source == 'lexical-then-direct-with-body':
                        selected.update(i for i, c in enumerate(candidates) if c['kind'] == 'Exact source section')
                else:
                    selected = {i for i, c in enumerate(candidates)
                                if c['kind'] == 'Source lexical navigation; not evidence or semantic completeness'}
            if direct_source == 'full-document':
                selected = {i for i, candidate in enumerate(candidates)
                    if candidate['kind'] == 'Bounded Core source passage; metadata choice, not evidence'
                    or (read_optional_page and candidate['kind'] == 'Saved authored Worldbuilding page'
                        and candidate['label'] in optional_contents)}
            if direct_source in {'session-9-recap', 'session-9-and-10-recaps', 'session-9-through-11-recaps'}:
                from application_state.agent_conversation.jev_retrieval_contract import DIRECT_RECAP_PASSAGE_KIND

                labels = {
                    'session-9-recap': ('Session 9 recap',),
                    'session-9-and-10-recaps': ('Session 9 recap', 'Session 10 recap'),
                    'session-9-through-11-recaps': ('Session 9 recap', 'Session 10 recap', 'Session 11 recap'),
                }[direct_source]
                selected = {i for i, candidate in enumerate(candidates)
                    if candidate['kind'] == DIRECT_RECAP_PASSAGE_KIND
                    and any(label in candidate['label'] for label in labels)}
            if direct_source == 'direct-then-passages':
                passages = {i for i, c in enumerate(candidates)
                    if c['kind'] == 'Exact source section' and 'Session 9 recap' in c['label']}
                selected = passages | {i for i, c in enumerate(candidates) if c['kind'] == (
                    'Bounded Core source passage; metadata choice, not evidence' if passages
                    else 'Source lexical navigation; not evidence or semantic completeness')}
            if direct_source == 'covered-batch' and candidates:
                scanned = any(c['kind'].startswith('Navigation scan:')
                    for c in body['state'].get('examined_subjects', []))
                kinds = ({'Bounded Core source passage; metadata choice, not evidence', 'Exact source section'}
                    if scanned else {'Source lexical navigation; not evidence or semantic completeness'})
                selected = {i for i,c in enumerate(candidates) if c['kind'] in kinds}
            if include_keyword_hint and selected:
                from application_state.agent_conversation.native_source_keywords import KEYWORD_KIND

                hint = next((i for i, candidate in enumerate(candidates) if candidate['kind'] == KEYWORD_KIND), None)
                if hint is not None:
                    selected.add(hint)
            if saved_statblock and "operation" in body["questions"]:
                from application_state.agent_conversation.build_saved_statblock import BuildSavedStatblockReadV1
                events = writer.adapter._broker_execution().events
                if any(isinstance(event, BuildSavedStatblockReadV1) for event in events):
                    examined = body["state"]["examined_subjects"]
                    assert any(row["kind"] == "Saved statblock: acquired exact mechanics in this turn"
                               and row["label"] == "Meat Mind" for row in examined), examined
            current_work = requested_work(writer.adapter.request.message) if callable(requested_work) else requested_work
            if getattr(writer, "revision_relation", None) in ("accept", "page_title", "passage", "redirect", "repeat"):
                current_work = "write_current_page"  # Conflicting work must not redirect a source acceptance.
            for name, question in body['questions'].items():
                if self.deny_routing and name=='requested_work':
                    raise AssertionError('The reviewed operation must not be reselected by a model')
                choices = question['criteria']
                if name == "intended_passage":
                    assert "earlier_account" not in body["state"]
                    query = body["state"].get("destination_answer") or "dusk" in body["state"].get(
                        "latest_author_reply", "")
                    choice = "unresolved"
                    if query or failure == "native_offer":
                        detail = "at dusk" if query else "source-local episode"
                        choice = next(k for k,v in body["state"]["passages"].items() if detail in v["text"])
                    answers[name] = dict(type="choice", choice=choice, confidence=1,
                        probabilities={key: float(key == choice) for key in choices})
                    continue
                if name.startswith("passage") and "author_correction" in body["state"]:
                    assert set(body["state"]["passages"][name]) == {"title", "text"}
                    answer = body["state"].get("destination_answer")
                    choice = "original" if not answer or body["state"]["passages"][name]["title"] in answer else "mention"
                    if getattr(writer, "mistaken_first", False):
                        choice = "original" if "at dawn" in body["state"]["passages"][name]["text"] else "mention"
                    if "dusk" in body["state"].get("latest_author_reply", "") or getattr(writer, "revision_relation", None) == "passage":
                        choice = "original" if "at dusk" in body["state"]["passages"][name]["text"] else "mention"
                    if failure == "native_offer":
                        choice = "original" if "source-local episode" in body["state"]["passages"][name]["text"] else "mention"
                    answers[name] = dict(type="choice", choice=choice, confidence=1,
                        probabilities={key: float(key == choice) for key in choices})
                    continue
                if name in {"revision_reply", "revision_source"}:
                    chosen = writer.revision_relation if name == "revision_reply" else getattr(
                        writer, "revision_source", "other_or_unclear")
                    if name == "revision_reply" and getattr(writer, "tie_reply", False):
                        answers[name] = dict(type="choice", choice="accept", confidence=0.5,
                            probabilities={key: 0.5 if key in {"accept", "cancel"} else 0.0 for key in choices})
                        continue
                    if chosen == "tie":
                        answers[name] = dict(type="choice", choice="original_account", confidence=0.5,
                                             probabilities={key: 0.5 for key in choices})
                        continue
                    answers[name] = dict(type="choice", choice=chosen, confidence=1,
                        probabilities={key: float(key == chosen) for key in choices})
                    continue
                if cite_optional_page and name.startswith("related_page_"):
                    chosen = "read" if "Optional lore" in question["instructions"] else "skip"
                    answers[name] = dict(type="choice", choice=chosen, confidence=1,
                        probabilities={key: float(key == chosen) for key in choices})
                    continue
                if name == "source_need" and failure == "discussion_source_tie":
                    answers[name] = dict(type="choice", choice="source_lookup", confidence=0,
                                         probabilities={key: .5 if key in {"anchored", "source_lookup"} else 0 for key in choices})
                    continue
                if name.startswith("image_move_"):
                    assert image_move and "Harbour map" in str(body["state"]["interaction"]["image_move"])
                    assert asset_id not in json.dumps(body)
                    assert all(value not in json.dumps(body) for value in ("map-block", "harbour-row", "left-slot"))
                    advice = image_move in {"other_discussion", "other_discussion_tied_work"}
                    chosen = {"image_move_intent": "other" if advice else "move_existing",
                              "image_move_destination": "same_row_right", "image_move_occurrence": "image1",
                              "image_move_affirmation": "description_or_discussion" if advice or image_move == "discussion"
                                  else "author_requests_move", "image_move_contextual_identity": "image1"}[name]
                    answers[name] = dict(type="choice", choice=chosen, confidence=1,
                                         probabilities={key: float(key == chosen) for key in choices})
                    continue
                if name == "requested_work" and image_move in {"tied_menu", "other_discussion_tied_work"}:
                    voting = {"discuss": .4, "clarify_request": .4, "other_creation": .2}
                    answers[name] = dict(type="choice", choice="other_creation", confidence=.2,
                                         probabilities={key: voting.get(key, 0) for key in choices})
                    continue
                if name == "typed_graph_reference":
                    chosen = "place_existing_reference" if graph_reference else "other_work"
                    answers[name] = dict(type="choice", choice=chosen, confidence=1,
                                         probabilities={key: float(key == chosen) for key in choices})
                    continue
                if "reference_intent" in body["questions"]:
                    chosen = {"work": "place_paragraph", "destination": "current_page", "relation": "after",
                              "anchor_occurrence": "passage2",
                              "reference_nomination": "object1",
                              "scope": "named", "text0": "include", "scope0": "exclude", "scope1": "include",
                              "reference_intent": "different_page" if graph_reference == "different_page" else "place_existing",
                              "object1": "include", "object2": "exclude",
                              "reference_kind_constraint": "requires_or_excludes_type",
                              "reference_kind": "other_kind" if graph_reference == "wrong_kind" else "class1"}[name]
                    answers[name] = dict(type="choice", choice=chosen, confidence=1,
                                         probabilities={key: float(key == chosen) for key in choices})
                    continue
                placement_scope = contextual
                if contextual == "ambiguous" and name.startswith("paragraph_"):
                    state = body["state"]
                    history = state["interaction"]["history"]
                    if (history and history[-1]["user"] == message
                            and history[-1].get("proposed_work", {}).get("kind") == "questions"
                            and state["user_question"] in ("East", "Use the East section.", "Fill the page",
                                                          "Insert after the paragraph in The place.")):
                        placement_scope = "unique"
                if stafl_target and name.startswith(("paragraph_text", "paragraph_scope")) and set(choices) == {"include", "exclude"}:
                    included = stafl_target == "prose_target" and placement_scope == "unique" and name in {
                        "paragraph_text1", "paragraph_scope1",
                    }
                    chosen = "include" if included else "exclude"
                    answers[name] = dict(type="choice", choice=chosen, confidence=1,
                        probabilities={key: float(key == chosen) for key in choices})
                    continue
                chosen = ((current_work or ('review_connected_page' if connected_review else 'prepare_image' if proposal=='image' else 'write_current_page' if proposal else 'discuss')) if name=='requested_work' else (source_need(writer.adapter.request.message) if callable(source_need) else source_need) if name=='source_need'
                    else ('select_candidates' if selected and 'select_candidates' in choices else 'finish_retrieval') if name=='operation'
                    else ('include' if int(name.split('_')[-1]) in selected else 'exclude') if name.startswith('candidate_')
                    else 'finish_if_selected_reads_succeed' if name == 'post_read_plan' and finish_after_reads else 'review_after_reads' if name == 'post_read_plan'
                    else "read" if read_optional_page and name.startswith("related_page_")
                    else {"paragraph_work": "explicit_page_body" if stafl_target == "page_body" and placement_scope == "unique"
                            else f"explicit_{contextual}" if contextual in {"page_end", "page_body"} else "place_paragraph",
                          "paragraph_destination": "different_page" if contextual == "different" else "current_page",
                          "paragraph_insertion_location": "existing_location" if typed_heading else "unstated",
                          "paragraph_relation": "unresolved" if contextual == "caret" else "after",
                          "paragraph_scope": "unscoped" if placement_scope in {"ambiguous", "caret"} else "named",
                          "paragraph_text0": "exclude" if contextual == "caret" else "include", "paragraph_scope0": "exclude",
                          "paragraph_scope1": "include" if placement_scope in {"unique", "mixed", "different"} else "exclude"}[name]
                    if name.startswith("paragraph_")
                    else (native_body if native_body and body['state']['sources'][list(body['state']['sources'])[int(name[1:])]]['kind']=='native_body' else 'direct_support') if name.startswith('s') and name[1:].isdigit() else 'skip')
                assert chosen in choices, (name, choices)
                probabilities = {key: float(key == chosen) for key in choices}
                if name == 'requested_work' and selection_probabilities is not None:
                    # Preserve the witnessed nonzero scores while accounting for
                    # newly offered choices with zero probability.
                    assert all(key in choices for key, value in selection_probabilities.items() if value)
                    probabilities = {key: selection_probabilities.get(key, 0.0) for key in choices}
                answers[name] = dict(type='choice', choice=chosen, confidence=1,
                    probabilities=probabilities)
            return httpx2.Response(200, request=req, json=dict(model='jev-1.14.0', answers=answers,
                usage=dict(input_tokens=37, output_tokens=9)))

    class Writer(httpx.AsyncBaseTransport):
        def __init__(self):
            from threading import local
            self.calls = []
            self._execution = local()
            self._last_adapter = None
            self.mode = proposal
            self.review = None
        @property
        def adapter(self):
            return getattr(self._execution, 'adapter', self._last_adapter)
        @adapter.setter
        def adapter(self, value):
            # The fake transport is shared by concurrent HTTP requests. Its
            # provider assertions must inspect that request's own execution.
            self._execution.adapter = value
            self._last_adapter = value
        async def handle_async_request(self,req):
            try:
                return await self._handle(req)
            except Exception as exc:
                import traceback
                traceback.print_exception(exc)
                raise
        async def _handle(self, req):
            mode=self.mode
            self.calls.append(req)
            if before_provider is not None:
                before_provider(self.adapter, 'openai')
            if failure=='retry_unknown':
                raise httpx.ReadTimeout('synthetic unknown writer outcome',request=req)
            body = json.loads(req.content)
            if body.get("text", {}).get("format", {}).get("name") == "revise_paragraph":
                revision, rules = [json.loads(row["content"]) for row in body["input"]]
                assert set(revision) - {"prior_author_replies"} == {"original_paragraph", "author_correction", "accepted_offer", "latest_author_reply"}
                assert revision["latest_author_reply"] == self.adapter.turn.user_text
                assert not rules["lookups"]
                self.revision_input = revision
                replacement = getattr(self, "replacement", None)
                result = dict(replacement=replacement)
                if "outcome" in body["text"]["format"]["schema"]["properties"]:
                    result["outcome"] = "needs_detail" if replacement is None else "revised"
                return self.output_response(req, body, result)
            placement_question = contextual in {"ambiguous", "missing"} and self.adapter.request.message == message
            if placement_question or requested_work == "clarify_request":
                mode = False
            assert body['model'] == self.adapter._broker_execution().policy.provider_roles.writer.model
            current_work = requested_work(self.adapter.request.message) if callable(requested_work) else requested_work
            from application_state.agent_conversation.writer_evidence_selection import native_conversation_terminal

            using_prior_citations = native_conversation_terminal(self.adapter.turn) is not None
            admitted_discussion = failure != 'used_rules' and any(
                isinstance(event, t.BuildRequestedWorkResolutionV1)
                and event.requested_work == 'discuss' and event.operation == 'answer_from_sources'
                and 'barrier' in event.resolution and event.resolution['barrier'] is None
                for event in self.adapter._broker_execution().events
            )
            if using_prior_citations and current_work == 'review_lore_page_from_conversation':
                expected_effort = 'none'
            else:
                expected_effort = 'medium' if (admitted_discussion or
                    current_work == 'draft_in_conversation' and saved_statblock == 'associated') else 'low'
            if body.get('reasoning', {}).get('effort') != expected_effort:
                return httpx.Response(400, request=req, json={'error': {
                    'message': 'Unsupported reasoning effort for configured writer',
                    'type': 'invalid_request_error', 'param': 'reasoning.effort',
                    'code': 'unsupported_value'}})
            if reference_image in {'saved', 'saved_large'}:
                from base64 import b64decode
                from io import BytesIO
                from PIL import Image

                assert len(body['input']) == 1 and body['input'][0]['role'] == 'user'
                packet, image = body['input'][0]['content']
                assert packet['type'] == 'input_text'
                assert image['type'] == 'input_image' and image['detail'] == 'high'
                assert 'attached page image' in body['instructions']
                prefix, encoded = image['image_url'].split(',', 1)
                assert prefix == 'data:image/jpeg;base64'
                expected_size = (1024, 1024) if reference_image == "saved_large" else (64, 48)
                if reference_image == "saved_large":
                    assert len(req.content) > 262144
                with Image.open(BytesIO(b64decode(encoded))) as pixels:
                    assert pixels.size == expected_size
                    assert all(abs(a-b) < 5 for a,b in zip(pixels.getpixel((20, 20)), (217, 22, 67)))
                # Only the outgoing transport contains pixels. The unchanged
                # semantic packet is validated below as for a text-only proposal.
                body['input'] = packet['text']
            inputs = [json.loads(body['input'])] if isinstance(body['input'], str) else [json.loads(row['content']) for row in body['input'] if row['content'].lstrip().startswith('{')]
            if mode:
                inputs=[inputs[0]['native_evidence'],inputs[0]['surface_work']]
            frame = next(row for row in inputs if set(row)=={'input_status','user_question','native_body_evidence','native_statements','native_assertions'})
            self.evidence_status = frame["input_status"]
            work = next(row['build_work'] for row in inputs if 'build_work' in row)
            if not mode:
                if requested_work == "review_lore_page" and self.adapter.turn.sequence == 2:
                    assert len(inputs) == 5
                    previous, = self.adapter.build_frozen_history
                    assert inputs[:2] == [{"conversation": message}, {"conversation": "",
                        "proposed_work": {"kind": "lore_page",
                            "title": previous["collaboration"]["destination"]["title"]}}]
                    assert inputs[-1] == frame
                else:
                    from application_state.agent_conversation.retained_conversation import dialogue_messages
                    expected = dialogue_messages(self.adapter.turn.graph_context_execution)
                    if expected is None:
                        from application_state.agent_conversation.dialogue_projection import semantic_pair
                        expected = []
                        for frozen in getattr(self.adapter, "build_frozen_history", ()):
                            pair = semantic_pair(frozen)
                            for role in ("user", "assistant"):
                                payload = {"conversation": pair[role]}
                                if role == "assistant" and "proposed_work" in pair:
                                    payload["proposed_work"] = pair["proposed_work"]
                                expected.append(dict(role=role, content=json.dumps(payload)))
                    assert isinstance(body['input'], list)
                    assert len(body['input']) == len(expected) + 3
                    for row, wanted in zip(body['input'][:len(expected)], expected, strict=True):
                        assert row['role'] == wanted['role']
                        assert json.loads(row['content']) == json.loads(wanted['content'])
                    assert len(inputs) == len(expected) + 3
                    assert inputs[:len(expected)] == [json.loads(row['content']) for row in expected]
                    assert all(row['role'] == 'user' for row in body['input'][len(expected):])
                    assert inputs[-3] == {"build_work": work}
                    assert set(inputs[-2]) == {'lookups', 'ruleset', 'supports'}
                    assert inputs[-1] == frame
            if self.adapter.submitted_intent.reviewed_step is not None:
                from application_state.agent_conversation.reviewed_action import writer_scope,SCOPE_KEY
                scope=writer_scope(self.adapter._broker_execution())
                projected = work.get('reviewed_task')
                assert (projected is not None) == (scope is not None)
                if scope is not None:
                    assert projected['task']['text'] == scope['scope']['task']['text']
                    assert projected['objective'] == scope['scope']['objective_context']
                    assert projected['siblings'][0]['selected'] == scope['scope']['sibling_context'][0]['selected']
                if scope is not None:
                    assert scope['scope']['task']['text'] == ('Can I end my move in an occupied space?' if failure == 'mixed_questions' else 'Discuss where the lamp belongs.')
                    assert scope['scope']['sibling_context'][0]['selected'] is False
            if with_draft and "passages" in work['current_draft']:
                from application_state.agent_conversation.native_build_work_view import variant_draft_passages

                assert work['current_draft']['passages'] == variant_draft_passages({
                    "working_draft_context": {"draft_markdown": draft.snapshot.draft_markdown},
                })
            elif with_draft:
                expected_draft = draft.snapshot.draft_markdown
                if reference_image:
                    expected_draft = expected_draft.replace(
                        f"![Other artwork](dmb-media:{wrong['asset_id']})", "[Image: Other artwork]",
                    ).replace(
                        f"![Bath house map](dmb-media:{asset['asset_id']})", "[Image: Bath house map]",
                    )
                    assert all(str(row['asset_id']) not in req.content.decode() for row in (asset, wrong))
                assert work['current_draft']['markdown'] == expected_draft
                if mode:
                    assert body['input'].count(json.dumps(expected_draft, ensure_ascii=False)[1:-1]) == 1
                else:
                    draft_in_input = json.dumps(expected_draft, ensure_ascii=False)[1:-1]
                    assert sum(draft_in_input in row['content'] for row in body['input']) == 1
            handles = [row['assertion_handle'] for row in frame['native_assertions']['assertions']] if frame['native_assertions'] else []
            assert (handles or getattr(self.adapter._broker_execution().policy.action.intent, "authored_references", None) is None
                    or saved_statblock in {"associated", "by-name"}
                    or authored_source == 'source_only'
                    or image_move == "other_discussion"
                    or current_work in {"review_lore_page", "review_lore_page_from_conversation"})
            assert 'DISPLAY ONLY' not in str(frame)
            if anchored_bound_only:
                assert not work.get("saved_statblocks")
            elif saved_statblock:
                from application_state.agent_conversation.response_prompt import VARIANT_BASE

                assert (VARIANT_BASE.text in body["instructions"]) == (current_work == "draft_in_conversation")
                expected = {"mechanics": definition if current_work == "draft_in_conversation"
                            else {key: value for key, value in definition.items() if key != "ruleset"}}
                if saved_statblock in {"associated", "by-name"}:
                    expected["reviewed_pdf_excerpts"] = [{"source": "pdf0:0", "text": "Hit Points 41"}]
                if current_work == "draft_in_conversation":
                    expected["variant_source"] = "statblock0"
                    assert work.get("requested_work", {}).get("requested_work") == "draft_in_conversation", work.get("requested_work")
                    assert "statblock_variant" in body["text"]["format"]["schema"]["properties"], (work["requested_work"], [list(row) for row in work["saved_statblocks"]])
                assert work["saved_statblocks"] == [expected]
                assert locator.revision_id not in req.content.decode()
            sections = work['saved_sections']
            def source_text(row):
                if 'text' in row:
                    return row['text']
                assert row['body_ref'] == 'current_draft'
                return work['current_draft']['markdown']
            if failure == "saved_offer":
                sections = [row for row in sections if "A proposed conversation." in source_text(row)]
            read_ids=[row['selection'] for row in sections]
            if saved:
                assert (read_ids or using_prior_citations) and 'A proposed conversation.' in str(work)
            if mode:
                target = stafl_target or (contextual if contextual in {"page_end", "page_body"} else "prose_target" if contextual else "captured")
                candidate=dict(destination='current_page',target=target,replacement_markdown=proposal_markdown or 'A proposed copper lamp.',
                    summary='Proposed detail.',assumptions=[] if stafl_target else ['The lamp is invented.'])
                properties = body["text"]["format"]["schema"]["properties"]
                if "citations" in properties:
                    candidate["citations"] = []
                    if stafl_target:
                        from application_state.build_proposal.citations import recap_excerpt_rows
                        quote = "Before heading to sleep Stafl asks"
                        offered = recap_excerpt_rows(json.loads(body["input"]))
                        handle = next(row["excerpt_handle"] for row in offered if quote in row["text"])
                        assert handle in properties["citations"]["items"]["properties"]["source"]["enum"]
                        candidate["citations"].append({"source": handle,
                            "quote": quote,
                            "supports": proposal_markdown.split("\n\n")[-1]})
                    if cite_optional_page:
                        handle, = properties["citations"]["items"]["properties"]["source"]["enum"]
                        candidate["citations"].append({"source": handle,
                            "quote": ("A fabricated quotation." if failure == "retry_invalid_citation" and len(self.calls) == 1
                                      else "The linen inventory lists six towels."),
                            "supports": proposal_markdown if contextual else "| towels | 6 |"})
                if failure == 'target_unavailable' and len(self.calls) == 1:
                    candidate.update(target='unavailable', replacement_markdown='', summary='Untrusted provider summary.')
                if mode=='image':
                    candidate=dict(prompt='https://not-an-image.test/directive' if failure=='unsafe_direction' else 'A proposed copper lamp beside an orchid.',alt='Proposed copper lamp illustration',purpose='illustration')
                text=json.dumps(candidate)
                response=dict(id='resp_native_build_proposal',object='response',created_at=1,status='completed',
                    model='foreign-model' if failure=='sdk_model' else body['model'],output=[dict(type='message',id='msg_native_build_proposal',role='assistant',
                        status='completed',content=[dict(type='output_text',text=text,annotations=[])])],
                    usage=dict(input_tokens=100,output_tokens=40,total_tokens=140))
                if mode=='image':
                    return httpx.Response(200,request=req,json=response)
                events=[dict(type='response.output_text.delta',sequence_number=1,item_id='msg_native_build_proposal',
                    output_index=0,content_index=0,delta=text),dict(type='response.completed',sequence_number=2,response=response)]
                return httpx.Response(200,request=req,headers={'content-type':'text/event-stream'},
                    content=''.join('data: '+json.dumps(e)+'\n\n' for e in events).encode())
            candidate = dict(schema=NATIVE_ANSWER_POLICY,
                answer_segments=([dict(kind='native_assertion_claim', text='The Graph retains the qualified description.', assertion_handles=handles)] if handles else [])+([dict(kind='saved_source_claim',text='The saved page proposes a conversation.',section_read_ids=read_ids)] if saved else []),
                limitations=getattr(self, "limitations", []),
                requested_detail_gaps=getattr(self, "detail_gaps", []), collaboration=self.review)
            if failure == "current_page_passages":
                exposed = frame["native_body_evidence"]["excerpts"]
                assert len(exposed) == 1 and "proposed conversation" in exposed[0]["text"]
                candidate["answer_segments"] = [dict(kind="native_body_claim",
                    text="The saved page proposes a conversation.", excerpt_handles=[exposed[0]["excerpt_handle"]])]
            if failure == "corpus_gap":
                assert not work.get("related_pages")
                candidate["answer_segments"] = [dict(kind="discussion", text="I cannot confirm that from the available evidence.")]
            if cite_optional_page and (current_work == 'discuss'
                    or (current_work == 'write_current_page' and self.adapter.request.build_write_capability is None)):
                assert len(work['related_pages']) == len(optional_contents)
                candidate['answer_segments'] = [dict(kind='related_page_claim',
                    text='The saved source contains the relevant note.',
                    passage_id=next(iter(related['passages']))) for related in work['related_pages']]
            if current_work == "draft_in_conversation" and not saved_statblock and not candidate["answer_segments"]:
                candidate["answer_segments"] = [dict(kind="proposal", label="invented_idea", text="Only the novices remain indoors.")]
            if getattr(self, "saved_offer", None):
                candidate["answer_segments"].append(self.saved_offer)
            if current_work == "clarify_request":
                candidate.update(answer_segments=[], collaboration={
                    "kind": "questions", "questions": [{"text": "What should I change?",
                        "options": ["Origin", "Return"] if failure == "options_only" else None}],
                })
            if failure == "anchored_discussion" and not (handles and getattr(self, "revision_relation", None)):
                assert not candidate["answer_segments"]
                assert not frame["native_body_evidence"]["excerpts"]
                candidate["answer_segments"] = [getattr(self, "discussion_segment",
                    dict(kind="discussion", text="We could develop the premise in this draft."))]
            if placement_question:
                assert "preserve any anchor, section, or before/after direction" in body["instructions"]
                question = {
                    "ambiguous": "That passage appears more than once. Which section should I use?",
                    "missing": "I couldn't find that passage in the requested section. Which existing passage should I use?",
                }[contextual]
                if stafl_target:
                    question = STAFL_QUESTION
                candidate.update(answer_segments=[], collaboration={
                    "kind": "questions", "questions": [{"text": question, "options": None}],
                })
            if image_move in {"discussion", "other_discussion"}:
                candidate["answer_segments"] = [
                    dict(kind="discussion", text="The image would sit to the right of the nearby material."),
                ]
            if saved_statblock in {"associated", "by-name"} and not anchored_bound_only:
                from application_state.agent_conversation.evidence_selection import indexed_build
                candidate["answer_segments"] = [dict(kind="statblock_pdf_claim", source="pdf0:0",
                    **({} if indexed_build({"build_work": work}) else {"quote": "Hit Points 41"}))]
            if saved_statblock and current_work == "draft_in_conversation":
                new_rule = definition["rule_elements"][0] | {"key": "truce", "name": "Terms of Truce", "costs": None}
                variant_schema = body["text"]["format"]["schema"]["properties"]["statblock_variant"]
                fields = next(option["properties"] for option in variant_schema.get("anyOf", [variant_schema])
                              if "properties" in option)
                rule_fields = fields["add_rules"]["items"]["properties"]
                if "authored_quotes" in rule_fields:
                    new_rule = {"rule": new_rule, "authored_quotes": []}
                if "authored_passages" in rule_fields:
                    new_rule = {"rule": new_rule, "authored_passages": []}
                if "carried_condition" in rule_fields:
                    new_rule["carried_condition"] = None
                candidate["statblock_variant"] = {
                    "source": "statblock0",
                    "add_rules": [new_rule],
                    "replace_rules": [],
                }
                if "passage_review" in fields:
                    passages = work["current_draft"]["passages"]
                    review = fields["passage_review"]
                    assert list(passages) == list(review["properties"]) == review["required"]
                    assert "markdown" not in work["current_draft"]
                    candidate["statblock_variant"]["passage_review"] = dict.fromkeys(passages, "omit")
                    if "authored_passages" in rule_fields:
                        offered = rule_fields["authored_passages"]["items"]["enum"]
                        assert offered == list(passages)
                        handle = offered[0]
                        candidate["statblock_variant"]["passage_review"][handle] = "retain"
                        new_rule["authored_passages"] = [handle]
            if native_body and current_work == "clarify_request":
                from application_state.agent_conversation import native_corpus as corpus
                assert not corpus.acquired_body_reads(self.adapter._broker_execution())
            elif (native_body or authored_source) and not using_prior_citations and not placement_question:
                from application_state.agent_conversation import native_corpus as corpus
                acquired = corpus.acquired_body_reads(self.adapter._broker_execution())
                assert acquired
                exposed = frame['native_body_evidence']['excerpts']
                if stafl_target:
                    assert "Before heading to sleep Stafl asks" in json.dumps(exposed)
                supports_answer = bool(authored_source) or native_body != 'irrelevant'
                if exposed and supports_answer and not mode and not quoted_offer:
                    if failure == "native_offer":
                        exposed = [row for row in exposed if "The source describes a source-local episode." in row["text"]]
                    candidate['answer_segments'].append(dict(kind='native_body_claim',
                        text=("This source-local episode appears in the account."
                              if failure == "native_offer" and "A different account." in human_text
                              else "The source describes a source-local episode."),
                        excerpt_handles=[r['excerpt_handle'] for r in exposed]))
                elif not supports_answer:
                    if current_work == 'write_current_page' and not self.adapter.submitted_intent.build_write_capability_sha256:
                        candidate['answer_segments'].append(dict(kind='discussion',
                            text='The retrieved sources do not support a summary, and nothing was written to the page.'))
            if (failure in {"native_offer", "native_competing"} or quoted_offer) and not getattr(self, "revision_relation", None):
                candidate["answer_segments"].append(dict(kind="revision_offer",
                    text="Replace the episode with a flood?", author_quote="a flood",
                    basis_quote="The source describes a source-local episode." if quoted_offer
                    else "source-local episode"))
            if using_prior_citations and failure != "anchored_discussion":
                exposed = frame["native_body_evidence"]["excerpts"]
                assert exposed
                retained = next((event for event in self.adapter.turn.graph_context_execution.events
                    if isinstance(event, t.BuildPriorBodyEvidenceAdmittedV2)), None)
                if retained is None:
                    assert all(row["prior_claim"] == "The source describes a source-local episode."
                        for row in exposed)
                else:
                    assert retained.native_context
                    assert all("prior_claim" not in row for row in exposed)
                candidate["answer_segments"] = [dict(kind="native_body_claim",
                    text="The source describes a source-local episode.",
                    excerpt_handles=[row["excerpt_handle"] for row in exposed])]
            if current_work in {"review_lore_page", "review_lore_page_from_conversation"}:
                from apps.live_control_server.services.plan_jev_writer import LORE_PROPOSAL_GUIDANCE

                author_text = self.adapter.turn.user_text
                assert (LORE_PROPOSAL_GUIDANCE in body["instructions"]) == ("blank page" not in author_text)
                candidate["answer_segments"] = [
                    segment for segment in candidate["answer_segments"]
                    if segment["kind"] == "native_body_claim"
                ]
                if "blank page" in author_text:
                    candidate["answer_segments"] = []
                if lore_limitation and candidate["answer_segments"]:
                    candidate["limitations"] = ["missing_requested_details"]
                candidate["collaboration"] = {
                    "kind": "lore_page",
                    "destination": {"instruction": author_text, "title": "Glass Regent"},
                }
                if current_work == "review_lore_page_from_conversation":
                    candidate["collaboration"]["open_questions"] = ["Why did the Regent leave?"]
            if connected_review:
                section=next(row for row in sections if 'A proposed conversation.' in source_text(row))
                candidate['answer_segments']=([dict(kind='proposal',label='invented_idea',
                    text='# A neighboring workshop\n\n' + '| 1 | An errand awaits. |\n' * 260)]
                    if connected_review=='full_page' else [])
                candidate['collaboration']={'kind':'connected_page','title':'A proposed neighboring workshop',
                    'passage_id': 'unavailable' if connected_review=='foreign_read' else next(
                        key for key, text in work['review_origins'].items()
                        if key.startswith(section['selection']+'/') and text=='A proposed conversation.'),
                    'person_label':None,'relationships':[],'instructions':'Prepare a separate page for author review.'}
                if connected_review=='foreign_quote':
                    candidate['collaboration']['quote']='A phrase absent from the source.'
            if failure == "mixed_questions" and self.review:
                candidate["answer_segments"] = [
                    dict(kind="discussion", text="We can discuss the route before choosing.")
                ]
                candidate = dict(
                    kind="rules_answer", base_output=candidate,
                    rules_segments=[dict(kind="rules_context", category="gap",
                                         text="No additional applicable rule is established.")],
                    ordered_refs=[dict(domain="base", segment_index=None),
                                  dict(domain="rules", segment_index=0)],
                )
            if body["text"]["format"]["name"] == "surface_native_evidence_selectors_v7":
                candidate["answer_segments"] = [
                    dict(kind="discussion", text="We can explore a truce for this creature.")
                ]
            return self.output_response(req, body, candidate)

        def output_response(self, req, body, candidate):
            self.actual_output=json.dumps(candidate)
            return httpx.Response(200, request=req, json=dict(id='resp_native_build', object='response',
                created_at=1, status='incomplete' if failure in {'writer_incomplete_limit','writer_incomplete_filter','writer_incomplete_unknown'} else 'completed', model=body['model'], output=[dict(type='message', id='msg_native_build',
                    role='assistant', status='completed', content=[dict(type='output_text', text=self.actual_output, annotations=[])])],
                usage=dict(input_tokens=100, output_tokens=40, total_tokens=140),
                **({'incomplete_details':{'reason':'max_output_tokens' if failure=='writer_incomplete_limit' else 'content_filter'}}
                    if failure in {'writer_incomplete_limit','writer_incomplete_filter'} else {})))
    decisions, writer = Decisions(), Writer()
    if failure in {"related_offer", "quoted_related_offer"}:
        writer.saved_offer = dict(kind="revision_offer", text="Shall I revise the note?",
            author_quote="needs a correction", basis_quote=("The linen inventory lists six towels."
                if failure == "quoted_related_offer" else "contains the relevant note"))
    if failure == "saved_offer":
        writer.saved_offer = dict(kind="revision_offer", text="Replace the conversation with a duel?",
            author_quote="a duel", basis_quote="proposes a conversation")
    if proposal and failure in {'native_work','rules_frame'}:
        from apps.live_control_server.services import build_document_proposal as proposal_owner,build_image_writer
        selected_owner=build_image_writer if proposal=='image' else proposal_owner
        method='writer_request' if proposal=='image' else '_writer_request'
        original_request=getattr(selected_owner,method)
        def changed_request(*args,**kwargs):
            prepared=original_request(*args,**kwargs)
            packet=json.loads(prepared['input'])
            if failure=='native_work':
                packet['surface_work']['build_work']['current_draft']['markdown']='Changed captured draft'
            else:
                packet['rules_evidence']['ruleset']='foreign-rules'
            prepared['input']=json.dumps(packet,ensure_ascii=False,separators=(',',':'))
            return prepared
        monkeypatch.setattr(selected_owner,method,changed_request)
    if proposal and failure=='attempt_count':
        from generationengine import GenerationClient,TextCompleted
        from dataclasses import replace
        original_stream=GenerationClient.stream_text
        async def changed_stream(self,*args,**kwargs):
            async for event in original_stream(self,*args,**kwargs):
                if isinstance(event,TextCompleted):
                    event=replace(event,observation=event.observation.model_copy(update={'provider_attempt_count':2}))
                yield event
        if proposal=='image':
            original_generate=GenerationClient.generate_structured
            async def changed_generate(self,*args,**kwargs):
                result=await original_generate(self,*args,**kwargs)
                return result.model_copy(update={'observation':result.observation.model_copy(update={'provider_attempt_count':2})})
            monkeypatch.setattr(GenerationClient,'generate_structured',changed_generate)
        else:
            monkeypatch.setattr(GenerationClient,'stream_text',changed_stream)
    if proposal and failure=='stale_rules':
        original_complete=AgentConversationService.complete_native_base_turn
        def stale_complete(self,*args,**kwargs):
            return original_complete(self,*args,**{**kwargs,'expected_rules_revision':kwargs['expected_rules_revision']+1})
        monkeypatch.setattr(AgentConversationService,'complete_native_base_turn',stale_complete)
    rules_reads=[]
    if proposal and failure=='used_rules':
        from apps.live_control_server.services import rules_lookup_broker
        read_rules=rules_lookup_broker.prepare_plan_lookup
        def completed_rules(*args,**kwargs):
            result=read_rules(*args,**kwargs)
            rules_reads.append(result)
            return result
        monkeypatch.setattr(rules_lookup_broker,'prepare_plan_lookup',completed_rules)
    actual_harness = factory.BuildJevHarness
    if failure == 'writer_bytes':
        for name in ('authorize_pending_build_writer', 'authorize_native_writer'):
            original_admit = getattr(AgentConversationService, name)

            def changed_wire(self, *args, prepared_request_json, _admit=original_admit, **kwargs):
                return _admit(self, *args, prepared_request_json=prepared_request_json + ' ', **kwargs)

            monkeypatch.setattr(AgentConversationService, name, changed_wire)
    class Harness(actual_harness):
        def _capture_failure(self, adapter, exc):
            import traceback
            traceback.print_exception(exc)
            super()._capture_failure(adapter, exc)
        def __init__(self, **values):
            super().__init__(decision_transport=decisions, writer_transport=writer, **values)
        def execute(self, adapter):
            writer.adapter = adapter
            if failure=='section_scope':
                original_read=adapter.read_build_section
                adapter.read_build_section=lambda **args:original_read(line_start=args['line_start']+999,line_end=args['line_end']+999)
            return super().execute(adapter)
    monkeypatch.setattr(factory, 'BuildJevHarness', Harness)
    app = FastAPI()
    app.include_router(agent.router, prefix='/api/live')
    from apps.live_control_server.routes.conversation_library import router as conversations_router
    app.include_router(conversations_router)
    app.state.build_jev_runtime_factory = factory.PreparedBuildJevRuntime(accounting=counter())
    client = TestClient(app, client=('127.0.0.1', 42000), headers={'Authorization': 'Bearer ' + token})
    body = dict(schema='dmb_agent_turn_request_v1', client_thread_id=str(uuid4()), turn_id=str(uuid4()),
        surface=dict(surface_id='build', instance_id=page.document_id), owner_scope=dict(kind='world', world_id=world),
        primary_work=dict(kind='build', object_id=page.document_id, expected_revision=source.loaded_revision,
            expected_content_sha256=source.content_sha256), client_work_state='saved_clean',
        graph_request=dict(mode='world', world_id=world, campaign_id=None, revision_pin=None,
            focus=dict(kind='none', session_id=None, campaign_id=None)), graph_selection=None,
        build_authored_references=None if saved_statblock == 'by-name' or failure == 'deferred_graph_citation' else selected.model_dump(mode='json', by_alias=True), message=message or ('Describe the selected object and source-local episode.' if native_body else 'Describe the object I selected.'))
    if image_move:
        from application_state.build_proposal.image_move_decision import BuildImageMoveCapture
        from tests.application_state.test_agent_conversation_postgres import _new

        service = AgentConversationService()
        conversa = _new(service, world)
        pointer = service.get_world_pointer(world)
        capture = BuildImageMoveCapture(
            basis=dict(world_id=world, document_id=page.document_id, registry_revision=source.loaded_revision,
                       content_sha256=source.content_sha256, draft_sha256=source.content_sha256,
                       editor_sha256=sha256(image_editor.encode()).hexdigest(), visibility="internal",
                       draft_generation=0, selection_generation=0, caret=1),
            editor_json=image_editor, conversation_id=conversa.conversation_id, expected_pointer_revision=pointer.revision,
        )
        body["build_image_move_capture"] = capture.model_dump(mode="json")
        if image_move == "foreign_capture":
            body["build_image_move_capture"]["basis"]["world_id"] = "foreign-world"
        elif image_move == "forged_editor":
            edited = image_editor.replace("Harbour map", "Forged map")
            body["build_image_move_capture"]["editor_json"] = edited
            body["build_image_move_capture"]["basis"]["editor_sha256"] = sha256(edited.encode()).hexdigest()
        body["build_authored_references"] = None
    if draft is not None:
        body['build_draft_context']=draft.model_dump(mode='json',by_alias=True)
        body['client_work_state']='saved_dirty'
    if proposal or capture_write:
        from application_state.build_proposal.types import BuildWriteCapability
        offers = {}
        caret = 1
        if contextual == "caret" or typed_heading:
            from application_state.agent_conversation.plan_slot_layout import prose_editor_node_size

            before_caret = json.loads(editor_json)["content"][:2]
            caret = sum(prose_editor_node_size(node) for node in before_caret) - 1
        if contextual in {"page_body", "page_end"} or stafl_target:
            from application_state.agent_conversation.plan_slot_layout import prose_editor_node_size

            end = sum(prose_editor_node_size(node) for node in json.loads(editor_json)["content"])
            offers = {"page_end_offer": {"end": end}, "page_body_offer": {"end": end}}
        cap=BuildWriteCapability(idempotency_key=uuid4(),conversation_id=draft.conversation_id,
            expected_pointer_revision=draft.expected_pointer_revision,draft_markdown=draft.snapshot.draft_markdown,
            boundary_editor_json=editor_json,
            basis=dict(**{k:getattr(draft.snapshot,k) for k in ('world_id','document_id','registry_revision',
                'content_sha256','visibility','draft_sha256','editor_sha256','draft_generation')},
                caret=caret,selection_generation=0), **offers)
        body['build_write_capability']=cap.model_dump(mode='json')
        if reference_image:
            body['build_write_capability']['reference_image_id'] = str((wrong if reference_image == 'wrong_same_page' else asset)['asset_id'])
            body['build_write_capability']['basis']['selection'] = {'end': 3, 'text': 'An'}
        if proposal:
            body['message']=message or ('Add a scene about this: Can I end my move in an occupied space?'
                if failure=='used_rules' else 'Prepare an illustration of a copper lamp beside the orchid.'
                if proposal=='image' else 'Add a proposed copper lamp to this page.')
    if connected_review:
        body['message']='Prepare a separate connected page from the saved proposal.'
    pointer = AgentConversationService().get_world_pointer(world)
    body["conversation_baseline"] = dict(
        expected_active_conversation_id=str(pointer.active_conversation_id) if pointer.active_conversation_id else None,
        expected_pointer_revision=pointer.revision, observed_reply_id=None)
    def current_creative():
        if proposal=='image':
            from uuid import uuid5
            from application_state.build_proposal.images import BuildImageService
            return BuildImageService().get(uuid5(cap.idempotency_key,'image'),writer.adapter.build_image_owner)
        from application_state.build_proposal.service import BuildProposalService
        return BuildProposalService().get(world,cap.idempotency_key)
    if failure=='retry_authoring_selection':
        from copy import deepcopy
        from apps.live_control_server.services.build_jev_driver import BuildJevDriver
        original_accept=BuildJevDriver.accept_decision
        def fail_selection(self,*args,**kwargs):
            raise ValueError('synthetic failure before authoring resolution')
        monkeypatch.setattr(BuildJevDriver,'accept_decision',fail_selection)
        refused=client.post('/api/live/agent/turn',json=body)
        assert refused.status_code==503 and not writer.calls,refused.text
        monkeypatch.setattr(BuildJevDriver,'accept_decision',original_accept)
        service=AgentConversationService();failed=service.inspect_turn(world_id=world,turn_id=writer.adapter.turn.turn_id)
        assert failed.status=='interrupted'
        assert not any(isinstance(e,t.BuildRequestedWorkResolutionV1) for e in failed.graph_context_execution.events)
        prefix=f'/api/live/agent/worlds/{world}/conversations/{failed.conversation_id}'
        eligibility=client.get(prefix+'/retry-context',params={'turn_ids':str(failed.turn_id)})
        assert eligibility.status_code==200 and eligibility.json()['turns'][0]['context']['eligible']
        retained=client.get(prefix+f'/turns/{failed.turn_id}/discussion-retry-input',params={'revision':failed.revision})
        assert retained.status_code==409 and retained.json()['detail']['code']=='build_authoring_retry_required',retained.text
        retry=deepcopy(body);retry['turn_id']=str(uuid4())
        retry['retry_of']={'turn_id':str(failed.turn_id),'revision':failed.revision}
        pointer=service.get_world_pointer(world)
        retry['build_draft_context']['expected_pointer_revision']=pointer.revision
        retry['build_write_capability'].update(idempotency_key=str(uuid4()),expected_pointer_revision=pointer.revision)
        if retry_mutation=='capability':retry['build_write_capability']=body['build_write_capability']
        elif retry_mutation=='question':retry['message']+=' Changed.'
        elif retry_mutation=='reference':retry['build_authored_references']=None
        elif retry_mutation=='revision':retry['retry_of']['revision']+=1
        before=len(decisions.calls),len(writer.calls)
        response=client.post('/api/live/agent/turn',json=retry)
        if retry_mutation:
            assert response.status_code==409,response.text
            assert (len(decisions.calls),len(writer.calls))==before
        else:
            assert response.status_code==200,response.text
            assert len(writer.calls)==1
            context=client.get(prefix+'/retry-context',params={'turn_ids':str(failed.turn_id)})
            assert context.json()['turns'][0]['context']['successor_id']==str(writer.adapter.turn.turn_id)
            replay=client.post('/api/live/agent/turn',json=retry)
            assert replay.status_code==200 and replay.json()['knowledge_context']['delivery_replay'] is True
            assert len(writer.calls)==1
        assert service.inspect_turn(world_id=world,turn_id=failed.turn_id)==failed
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==source
        assert lane.repo.get_head(world).head_revision_id==current_revision
        return
    if failure in {'crash_live','crash_expired','crash_interrupted'}:
        from application_state.agent_conversation import types as ledger
        from uuid import uuid5
        import psycopg
        original_complete=AgentConversationService.complete_native_base_turn
        def crash_after_persistence(*args,**kwargs):
            raise SystemExit('synthetic crash after native object persistence')
        monkeypatch.setattr(AgentConversationService,'complete_native_base_turn',crash_after_persistence)
        with pytest.raises(SystemExit,match='synthetic crash'):
            client.post('/api/live/agent/turn',json=body)
        monkeypatch.setattr(AgentConversationService,'complete_native_base_turn',original_complete)
        prior=writer.adapter.service.inspect_turn(world_id=world,turn_id=writer.adapter.turn.turn_id)
        assert prior.status=='running'
        if failure=='crash_expired':
            import psycopg
            with psycopg.connect(recovery_dsn) as conn:
                conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 minute' WHERE turn_id=%s",(prior.turn_id,))
        elif failure=='crash_interrupted':
            writer.adapter.service.fail_turn(ledger.TurnFailure(world_id=world,conversation_id=prior.conversation_id,
                turn_id=prior.turn_id,expected_revision=prior.revision,failure_code='synthetic_persistence_interrupt'),interrupted=True)
        save_page(tmp_path,page.document_id,'A newer author page must survive recovery.')
        newer=get_workspace_document_snapshot(tmp_path,page.document_id)
        assert newer.content_sha256!=source.content_sha256
        from apps.live_control_server.services import plan_source_turn
        def forbid_fresh_source(*args,**kwargs):
            raise AssertionError('Prepared recovery must not reacquire current source authority')
        monkeypatch.setattr(plan_source_turn,'prepare',forbid_fresh_source)
        if recovery_mutation is not None:
            import psycopg
            from psycopg.types.json import Jsonb
            with psycopg.connect(recovery_dsn) as conn:
                if recovery_mutation=='raw':
                    key=uuid5(cap.idempotency_key,'image') if proposal=='image' else cap.idempotency_key
                    obj=conn.execute('SELECT payload FROM agent.build_proposal WHERE world_id=%s AND action_id=%s',(world,key)).fetchone()[0]
                    if proposal=='image':
                        obj['writer_proof']['raw_response']='{}'
                    else:
                        obj['raw_response']='{}'
                    conn.execute('UPDATE agent.build_proposal SET payload=%s WHERE world_id=%s AND action_id=%s',(Jsonb(obj),world,key))
                elif recovery_mutation in {'seal','scope','unknown'}:
                    row=conn.execute('SELECT payload FROM agent.turn_rules_execution WHERE turn_id=%s AND product_attempt=%s',(prior.turn_id,prior.attempt)).fetchone()[0]
                    sealed=next(e for e in row['events'] if e['kind']=='native_provider_outcome')
                    if recovery_mutation=='scope':
                        row['scope']['conversation_id']=str(uuid4())
                    elif recovery_mutation=='unknown':
                        sealed['status']='unknown'
                    else:
                        sealed['output_sha256']='0'*64
                    conn.execute('UPDATE agent.turn_rules_execution SET payload=%s WHERE turn_id=%s AND product_attempt=%s',(Jsonb(row),prior.turn_id,prior.attempt))
                elif recovery_mutation=='trace':
                    row=conn.execute('SELECT payload FROM agent.turn_context_trace WHERE turn_id=%s AND attempt=%s',(prior.turn_id,prior.attempt)).fetchone()[0]
                    for observation in row['observations']:
                        if observation.get('kind')=='context_snapshot' and observation.get('stage')=='after':
                            observation['materials']=[m for m in observation['materials'] if not m.get('item_id','').startswith('unvalidated-provider-answer:')]
                    conn.execute('UPDATE agent.turn_context_trace SET payload=%s WHERE turn_id=%s AND attempt=%s',(Jsonb(row),prior.turn_id,prior.attempt))
                else:
                    raise AssertionError(recovery_mutation)
        calls_before_recovery=len(decisions.calls),len(writer.calls)
        if failure == 'crash_expired':
            body = dict(body, continuation=dict(conversation_id=str(prior.conversation_id),
                                                turn_id=str(prior.turn_id), revision=prior.revision))
            complete = AgentConversationService.recover_prepared_build_turn
            observer = AgentConversationService()

            def switch_before_completion(scoped, *args, **kwargs):
                pointer = observer.get_world_pointer(world)
                observer.new_conversation(ledger.ConversationCommand(
                    world_id=world, command_id=uuid4(), expected_pointer_revision=pointer.revision,
                    expected_active_conversation_id=prior.conversation_id,
                ))
                return complete(scoped, *args, **kwargs)

            with monkeypatch.context() as patch:
                patch.setattr(AgentConversationService, 'recover_prepared_build_turn', switch_before_completion)
                blocked = client.post('/api/live/agent/turn', json=body)
                assert blocked.status_code == 409, blocked.text[:250]
                assert blocked.json()['detail']['code'] == 'build_prepared_recovery_invalid'
                assert observer.inspect_turn(world_id=world, turn_id=prior.turn_id).status == 'running'
            pointer = observer.get_world_pointer(world)
            observer.reopen_conversation(ledger.ReopenCommand(
                world_id=world, command_id=uuid4(), expected_pointer_revision=pointer.revision,
                expected_active_conversation_id=pointer.active_conversation_id, conversation_id=prior.conversation_id,
            ))
        response=client.post('/api/live/agent/turn',json=body)
        if recovery_mutation is not None:
            assert response.status_code==409,response.text
            assert response.json()['detail']['code']=='build_prepared_recovery_invalid'
            assert (len(decisions.calls),len(writer.calls))==calls_before_recovery
            assert get_workspace_document_snapshot(tmp_path,page.document_id)==newer
            return
        assert response.status_code==200,response.text
        assert response.json()['knowledge_context']['delivery_replay'] is True
        assert (len(decisions.calls),len(writer.calls))==calls_before_recovery
        after=writer.adapter.service.inspect_turn(world_id=world,turn_id=prior.turn_id)
        assert after.status=='completed' and after.attempt==prior.attempt
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==newer
        with psycopg.connect(recovery_dsn) as conn:
            state=conn.execute("SELECT payload->>'state' FROM agent.turn_rules_execution WHERE turn_id=%s AND product_attempt=%s",(prior.turn_id,prior.attempt)).fetchone()[0]
        assert state==('failed' if failure=='crash_interrupted' else 'unused')
        return
    if failure in {'retry_discussion','retry_unknown'}:
        original_complete=AgentConversationService.complete_native_base_turn
        def interrupted_delivery(*args,**kwargs):
            raise RuntimeError('synthetic delivery interruption after writer response')
        monkeypatch.setattr(AgentConversationService,'complete_native_base_turn',interrupted_delivery)
        refused=client.post('/api/live/agent/turn',json=body)
        assert refused.status_code==503,refused.text
        monkeypatch.setattr(AgentConversationService,'complete_native_base_turn',original_complete)
        failed=writer.adapter.service.inspect_turn(world_id=world,turn_id=writer.adapter.turn.turn_id)
        assert failed.status=='interrupted'
        prefix=f'/api/live/agent/worlds/{world}/conversations/{failed.conversation_id}'
        eligible=client.get(prefix+'/retry-context',params={'turn_ids':str(failed.turn_id)})
        assert eligible.status_code==200,eligible.text
        eligibility=eligible.json()['turns'][0]['context']
        if failure=='retry_unknown':
            assert eligibility['eligible'] is False and eligibility['reason']=='unknown_outcome',eligible.text
            blocked=client.get(prefix+f'/turns/{failed.turn_id}/discussion-retry-input',params={'revision':failed.revision})
            assert blocked.status_code==409,blocked.text
            assert len(writer.calls)==1
            return
        assert eligibility['eligible'] is True,eligible.text
        retained=client.get(prefix+f'/turns/{failed.turn_id}/discussion-retry-input',params={'revision':failed.revision})
        assert retained.status_code==200,retained.text
        assert retained.json()['snapshot']==draft.snapshot.model_dump(mode='json',by_alias=True)
        assert retained.json()['authored_references']==selected.model_dump(mode='json',by_alias=True)
        assert retained.json()['message']==body['message']
        retry={**body,'turn_id':str(uuid4()),'retry_of':{'turn_id':str(failed.turn_id),'revision':failed.revision,
            'retained_snapshot_sha256':draft.snapshot.snapshot_sha256}}
        retry.pop('build_write_capability',None)
        if capture_write:
            from application_state.agent_conversation.build_draft_context import native_build_action
            original_action=native_build_action(failed.graph_context_execution)
            assert original_action.write_capability is not None
            resolution,=[e for e in failed.graph_context_execution.events if type(e) is t.BuildRequestedWorkResolutionV1]
            assert resolution.requested_work=='review_connected_page' and resolution.operation=='answer_from_sources'
        expected_page=source
        if retry_mutation=='write_capability':
            retry['build_write_capability']=body['build_write_capability']
        elif retry_mutation=='newer_page':
            save_page(tmp_path,page.document_id,'A newer saved author page must survive explicit Retry.')
            expected_page=get_workspace_document_snapshot(tmp_path,page.document_id)
        elif retry_mutation=='question':
            retry['message']+=' Change the original question.'
        elif retry_mutation=='reference':
            retry['build_authored_references']=None
        elif retry_mutation=='revision':
            retry['retry_of']={**retry['retry_of'],'revision':failed.revision+1}
        count=len(writer.calls)
        all_calls=len(decisions.calls),len(writer.calls)
        if retry_mutation=='race':
            from concurrent.futures import ThreadPoolExecutor
            candidates=[retry,{**retry,'turn_id':str(uuid4())}]
            with ThreadPoolExecutor(max_workers=2) as pool:
                responses=list(pool.map(lambda candidate:client.post('/api/live/agent/turn',json=candidate),candidates))
            assert sorted(r.status_code for r in responses)==[200,409],[r.text for r in responses]
            winner=next(i for i,r in enumerate(responses) if r.status_code==200)
            retry,answer=candidates[winner],responses[winner]
            import psycopg
            with psycopg.connect(recovery_dsn) as conn:
                edges=conn.execute('SELECT ordinal FROM agent.turn_retry WHERE predecessor_id=%s',(failed.turn_id,)).fetchall()
            assert edges==[(1,)]
        else:
            answer=client.post('/api/live/agent/turn',json=retry)
        if retry_mutation in {'question','reference','revision','newer_page','write_capability'}:
            assert answer.status_code==409,answer.text
            assert (len(decisions.calls),len(writer.calls))==all_calls
            assert get_workspace_document_snapshot(tmp_path,page.document_id)==expected_page
            return
        assert answer.status_code==200,answer.text
        assert len(writer.calls)==count+1
        assert answer.json()['knowledge_context']['delivery_replay'] is False
        replay=client.post('/api/live/agent/turn',json=retry)
        assert replay.status_code==200 and replay.json()['knowledge_context']['delivery_replay'] is True,replay.text
        assert len(writer.calls)==count+1
        again=client.post('/api/live/agent/turn',json={**retry,'turn_id':str(uuid4())})
        assert again.status_code==409,again.text
        assert len(writer.calls)==count+1
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==expected_page
        after=client.get(prefix+'/retry-context',params={'turn_ids':str(failed.turn_id)})
        assert after.status_code==200 and after.json()['turns'][0]['context']['reason']=='retried',after.text
        if capture_write:
            successor_id=UUID(after.json()['turns'][0]['context']['successor_id'])
            successor=AgentConversationService().inspect_turn(world_id=world,turn_id=successor_id)
            action=native_build_action(successor.graph_context_execution)
            assert action.write_capability is None and action.intent.build_write_capability_sha256 is None
            assert successor.completion.collaboration.kind=='connected_page'
        original=writer.adapter.service.inspect_turn(world_id=world,turn_id=failed.turn_id)
        assert original==failed
        assert lane.repo.get_head(world).head_revision_id==current_revision
        return
    if contextual == "stale":
        save_page(tmp_path, page.document_id, source.markdown + "\nA newer saved paragraph.\n")
    elif contextual == "foreign":
        body["build_write_capability"]["basis"]["world_id"] = "foreign-world"
    response = (dispatch(client, world, body, decisions) if dispatch and capture_pending
                else dispatch(client, world, body) if dispatch
                else client.post('/api/live/agent/turn', json=body))
    if capture_pending:
        turn = AgentConversationService().inspect_turn(world_id=world, turn_id=writer.adapter.turn.turn_id)
        assert not classic_calls
        assert lane.repo.get_head(world).head_revision_id == current_revision
        assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
        return SimpleNamespace(client=client, world=world, response=response, turn=turn,
            writer=writer, decisions=decisions, request=body)
    if image_move and failure != "discussion_source_tie":
        from application_state.build_proposal.image_move_review import BuildImageMoveReviewService
        from application_state.errors import ApplicationStateNotFoundError

        if image_move in {"tied_menu", "other_discussion_tied_work"}:
            assert response.status_code == 503, response.text
            assert len(decisions.calls) == 1 and not writer.calls
            with pytest.raises(ApplicationStateNotFoundError):
                BuildImageMoveReviewService().get(world, writer.adapter.turn.turn_id)
            return
        if image_move in {"discussion", "other_discussion"}:
            assert response.status_code == 200, response.text
            context = response.json()["knowledge_context"]
            assert context["completion"]["schema"] != "dmb_build_image_move_completion_v1"
            assert "The image would sit to the right" in str(context["completion"])
            assert len(writer.calls) == 1
            ballots = [set(json.loads(call.content)["questions"]) for call in decisions.calls]
            assert ballots[0] == {"requested_work"}
            assert not any(name.startswith("image_move_") for ballot in ballots for name in ballot)
            with pytest.raises(ApplicationStateNotFoundError):
                BuildImageMoveReviewService().get(world, writer.adapter.turn.turn_id)
            counts = len(decisions.calls), len(writer.calls)
            replay = client.post("/api/live/agent/turn", json=body)
            assert replay.status_code == 200 and replay.json()["knowledge_context"]["delivery_replay"] is True
            assert (len(decisions.calls), len(writer.calls)) == counts
            assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
            assert lane.repo.get_head(world).head_revision_id == current_revision
            return
        if image_move in {"foreign_capture", "forged_editor"}:
            assert response.status_code == (422 if image_move == "foreign_capture" else 409), response.text
            assert not decisions.calls and not writer.calls
            assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
            return
        assert response.status_code == 200, response.text
        completion = response.json()["knowledge_context"]["completion"]
        expected = {"tied_menu": "ready", "duplicate_context": "ready",
                    "other_discussion_tied_work": "discussion"}.get(image_move, image_move)
        assert completion["disposition"] == expected
        opening = json.loads(decisions.calls[0].content)
        assert opening["state"]["interaction"]["surface"] == "build"
        assert set(opening["questions"]) == {"requested_work"}
        assert "image_move" not in opening["state"]["interaction"]
        assert "current-page edit" in opening["state"]["interaction"]["image_editor"]["available_work"]
        if expected in {"ready", "different_row"}:
            followup = json.loads(decisions.calls[1].content)
            assert "image_move_occurrence" in followup["questions"]
            assert "requested_work" not in followup["questions"]
        turn_id = writer.adapter.turn.turn_id
        if expected == "ready":
            assert not any(event.kind == "native_build_query_settled_v1"
                           for event in writer.adapter.turn.graph_context_execution.events)
            review = BuildImageMoveReviewService().get(world, turn_id)
            assert completion["action_id"] == str(turn_id) and review.state == "editing"
            assert review.placement.image_block_id == "map-block"
            assert review.placement.destination_slot_id == "right-slot"
            feed = client.get(f"/api/live/agent/worlds/{world}/conversations/active/messages")
            assert feed.status_code == 200, feed.text
            row = next(row for row in feed.json()["messages"] if row["turn_id"] == str(turn_id))
            assert row["reply_object"] == {
                "kind": "build_image_move", "placement_sha256": completion["placement_sha256"],
                "source": {"world_id": world, "conversation_id": str(review.conversation_id),
                           "document_id": page.document_id, "turn_id": str(turn_id), "surface_id": "build"},
            }
            endpoint = f"/api/live/agent/worlds/{world}/build-image-moves/{turn_id}/review"
            fetched = client.get(endpoint)
            assert fetched.status_code == 200 and fetched.json() == {
                "review": review.model_dump(mode="json"), "issued": False,
            }
            modified = json.loads(image_editor)
            left, right = modified["content"][0]["content"]
            right["content"] = [left["content"].pop()]
            if not left["content"]:
                del left["content"]
            claim = {"operation": "claim", "expected_revision": review.revision, "claim_id": str(uuid4()),
                     "editor_json": image_editor, "after_editor_json": json.dumps(modified)}
            invalid = client.post(endpoint, json={**claim, "after_editor_json": image_editor})
            assert invalid.status_code == 409, invalid.text
            claimed = client.post(endpoint, json=claim)
            assert claimed.status_code == 200 and claimed.json()["issued"], claimed.text
            duplicate = client.post(endpoint, json=claim)
            assert duplicate.status_code == 200 and duplicate.json() == claimed.json() | {"issued": False}, duplicate.text
            premature = client.post(endpoint, json={"operation": "confirm", "claim_id": claim["claim_id"]})
            assert premature.status_code == 409, premature.text
        else:
            assert completion["action_id"] is None
            with pytest.raises(ApplicationStateNotFoundError):
                BuildImageMoveReviewService().get(world, turn_id)
        replay = client.post("/api/live/agent/turn", json=body)
        assert replay.status_code == 200, replay.text
        assert replay.json()["knowledge_context"]["completion"] == completion
        assert replay.json()["knowledge_context"]["delivery_replay"] and len(decisions.calls) == 2
        assert not writer.calls
        assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
        return
    if graph_reference:
        from application_state.build_proposal.graph_reference_review import BuildGraphReferenceReviewService
        from application_state.errors import ApplicationStateNotFoundError

        store = BuildGraphReferenceReviewService()
        if graph_reference == "remapped_inventory":
            assert response.status_code == 503, response.text
            assert len(decisions.calls) == 3 and not writer.calls
            with pytest.raises(ApplicationStateNotFoundError):
                store.get(world, writer.adapter.turn.turn_id)
            assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
            return
        assert response.status_code == 200, response.text
        completion = response.json()["knowledge_context"]["completion"]
        assert completion["disposition"] == graph_reference
        assert len(decisions.calls) == 3 and not writer.calls
        opening, followup, nomination = [json.loads(call.content) for call in decisions.calls]
        assert opening["state"]["interaction"]["surface"] == "build"
        assert set(opening["questions"]) == {"requested_work", "source_need"}
        assert "related_page_labels" not in opening["state"]["interaction"]
        assert "typed_graph_reference" in followup["questions"]
        assert not any(name.startswith("related_page_") for name in followup["questions"])
        assert "reference_nomination" in nomination["questions"]
        turn = writer.adapter.turn
        assert turn.status == "completed"
        assert not any(isinstance(event, (t.RelatedPagesSelection, t.RelatedPageRead))
                       for event in turn.graph_context_execution.events)
        selection, = [event for event in turn.graph_context_execution.events
                      if type(event) is t.BuildRequestedWorkResolutionV1]
        assert selection.typed_graph_reference == "place_existing_reference"
        assert selection.paragraph_placement is None
        if graph_reference == "ready":
            review = store.get(world, turn.turn_id)
            assert completion["action_id"] == str(review.action_id)
            assert review.state == "editing" and review.placement.reference == selected.references[0]
        else:
            assert completion["action_id"] is None
            with pytest.raises(ApplicationStateNotFoundError):
                store.get(world, turn.turn_id)
        messages = client.get(f"/api/live/agent/worlds/{world}/conversations/active/messages")
        assert messages.status_code == 200, messages.text
        saved = next(row for row in messages.json()["messages"] if row["turn_id"] == str(turn.turn_id))
        if graph_reference == "ready":
            assert saved["reply_object"] == {
                "kind": "build_graph_reference", "placement_sha256": completion["placement_sha256"],
                "source": {"world_id": world, "conversation_id": str(turn.conversation_id),
                           "document_id": page.document_id, "turn_id": str(turn.turn_id), "surface_id": "build"},
            }
        else:
            assert saved["reply_object"] is None
        assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
        replay = client.post('/api/live/agent/turn', json=body)
        assert replay.status_code == 200, replay.text
        assert replay.json()["knowledge_context"]["completion"] == completion
        assert replay.json()["knowledge_context"]["delivery_replay"] and len(decisions.calls) == 3
        return
    if contextual in {"stale", "foreign"}:
        from application_state.build_proposal.service import BuildProposalService

        assert response.status_code == (409 if contextual == "stale" else 422), response.text
        assert not decisions.calls and not writer.calls
        assert BuildProposalService().list(world, cap.conversation_id) == []
        committed = get_workspace_document_snapshot(tmp_path, page.document_id)
        assert committed.markdown == (source.markdown + "\nA newer saved paragraph.\n"
                                      if contextual == "stale" else source.markdown)
        return
    if failure in {"deferred_settlement_drift", "deferred_provider_failure"}:
        from application_state.agent_conversation.native_execution import NativeBuildQuerySettledV1
        assert response.status_code == 503, response.text
        assert len(decisions.calls) == 1 and not writer.calls
        turn = writer.adapter.service.inspect_turn(world_id=world, turn_id=writer.adapter.turn.turn_id)
        assert turn.status == "interrupted"
        assert not any(isinstance(e, NativeBuildQuerySettledV1)
                       for e in turn.graph_context_execution.events)
        assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
        return
    if failure=='initial_context':
        assert response.status_code in {502,503},response.text
        assert not decisions.calls and not writer.calls
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==source
        assert lane.repo.get_head(world).head_revision_id==current_revision
        return SimpleNamespace(response=response,decisions=decisions,writer=writer)
    if connected_review:
        if connected_review not in {'valid','full_page'}:
            assert response.status_code==503,response.text
            assert len(writer.calls)==1
            assert get_workspace_document_snapshot(tmp_path,page.document_id)==source
            assert lane.repo.get_head(world).head_revision_id==current_revision
            return
        assert response.status_code==200,response.text
        completion=response.json()['knowledge_context']['completion']
        assert completion['collaboration']['kind']=='connected_page'
        if connected_review=='full_page':
            assert len(completion['answer_segments'][0]['text']) > 5737
            assert completion['answer_segments'][0]['text']==json.loads(writer.actual_output)['answer_segments'][0]['text']
        else:
            assert completion['answer_segments']==[]
        current=writer.adapter.service.inspect_turn(world_id=world,turn_id=writer.adapter.turn.turn_id)
        assert current.status=='completed'
        from apps.live_control_server.services.agent_connected_page_origin import open_origin
        direct_origin=open_origin(writer.adapter.service,world,current.turn_id)
        origin_url=f'/api/live/agent/worlds/{world}/conversation/turns/{current.turn_id}/connected-page-origin'
        opened=client.get(origin_url)
        assert opened.status_code==200,opened.text
        assert opened.json()==direct_origin
        origin=opened.json()['origin']
        assert origin['document_id']==page.document_id and origin['content_sha256']==source.content_sha256
        assert 'A proposed conversation.' in origin['selected_text']
        assert opened.json()['read_id']==completion['collaboration']['read_id']
        save_page(tmp_path,page.document_id,'A newer page must not replace the reviewed origin.')
        newer=get_workspace_document_snapshot(tmp_path,page.document_id)
        again=client.get(origin_url)
        assert again.status_code==200 and again.json()==opened.json(),again.text
        before=len(decisions.calls),len(writer.calls)
        history=client.get(f'/api/live/agent/worlds/{world}/conversation',params={'include_turn_correlation':'true'})
        assert history.status_code==200,history.text
        assert history.json()['turns'][0]['knowledge_context']['completion']==completion
        replay=client.post('/api/live/agent/turn',json=body)
        assert replay.status_code==200 and replay.json()['knowledge_context']['delivery_replay'] is True,replay.text
        assert (len(decisions.calls),len(writer.calls))==before
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==newer
        assert lane.repo.get_head(world).head_revision_id==current_revision
        return
    if failure in {'writer_incomplete_limit','writer_incomplete_filter','writer_incomplete_unknown'}:
        assert response.status_code==503,response.text
        limited=failure=='writer_incomplete_limit'
        expected='provider_output_limit_exceeded' if limited else 'plan_context_delivery_failure'
        assert response.json()['detail']['code']==('provider_output_limit_exceeded' if limited else 'build_jev_delivery_failure')
        service=AgentConversationService()
        turn=service.inspect_turn(world_id=world,turn_id=writer.adapter.turn.turn_id)
        assert turn.status=='interrupted' and turn.failure_code==expected and turn.completion is None
        trace=service.list_context_trace_attempts(world_id=world,turn_id=turn.turn_id)[-1]
        failures=[row for row in trace.observations if row.kind=='failure']
        snapshots=[row for row in trace.observations if row.kind=='context_snapshot' and row.snapshot_kind=='provider_response']
        drafts=[material.text for row in snapshots for material in row.materials
            if material.item_id.startswith('unvalidated-provider-answer:')]
        assert drafts==[writer.actual_output] and turn.assistant_text is None
        assert not any(row.code=='plan_writer_draft_rejected' for row in failures)
        from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES
        writer_attempt=next(e.provider_attempt_id for e in turn.graph_context_execution.events if type(e) in NATIVE_WRITER_TYPES)
        assert not any(e.kind=='provider_outcome' and e.provider_attempt_id==writer_attempt and e.outcome=='response_received'
            for e in turn.graph_context_execution.events)
        assert failures[-1].stage=='writer_generation'
        assert failures[-1].phase=='provider'
        assert failures[-1].code==('provider_output_limit_exceeded' if limited else 'build_execution_exception')
        assert any(row.kind=='prompt_reference' and row.provider=='openai' for row in trace.observations)
        assert any(row.kind=='provider_call' and row.input_tokens==100 and row.output_tokens==40 for row in trace.observations)
        assert len(writer.calls)==1 and not classic_calls
        replay=client.post('/api/live/agent/turn',json=body)
        assert replay.status_code in {409,503} and len(writer.calls)==1
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==source
        assert lane.repo.get_head(world).head_revision_id==current_revision
        return
    if failure in {'revision','node','reference_world'}:
        assert response.status_code == (422 if failure=='reference_world' else 409), response.text
        if failure!='reference_world':
            assert response.json()['detail']['code']=='native_graph_query_rejected'
        assert len(decisions.calls) == (1 if with_draft and failure != 'reference_world' else 0)
        assert not writer.calls and not classic_calls
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==source
        assert lane.repo.get_head(world).head_revision_id==current_revision
        return
    if failure == "discussion_source_tie":
        assert response.status_code == 409, response.text
        assert response.json()["detail"] == {
            "code": "build_discussion_source_uncertain",
            "message": "Should I answer from this Page alone, or look for other sources?",
        }
        assert len(decisions.calls) == (2 if image_move else 1) and not writer.calls and not classic_calls
        assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
        assert lane.repo.get_head(world).head_revision_id == current_revision
        return
    if failure in {'section_scope', 'writer_bytes', 'writer_capacity'}:
        assert response.status_code == 503, response.text
        assert not writer.calls and not classic_calls
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==source
        assert lane.repo.get_head(world).head_revision_id==current_revision
        return SimpleNamespace(response=response, writer=writer, decisions=decisions,
            turn=writer.adapter.service.inspect_turn(world_id=world, turn_id=writer.adapter.turn.turn_id))
    if proposal and failure is not None:
        from application_state.build_proposal.service import BuildProposalService
        if failure == 'target_unavailable':
            assert response.status_code == 409, response.text
            assert response.json()['detail'] == {
                'code': 'build_compose_target_unavailable',
                'message': 'Buddy couldn’t identify the passage. Retry or describe which passage to revise.',
            }
            root = f'/api/live/agent/worlds/{world}/conversations'
            messages = client.get(root + '/active/messages')
            assert messages.status_code == 200, messages.text
            row = messages.json()['messages'][-1]
            assert row['status'] == 'interrupted'
            assert row['author_interaction'] == 'select_passage'
            retry = client.get(root + f"/{messages.json()['conversation_id']}/retry-context",
                               params={'turn_ids': row['turn_id']})
            assert retry.status_code == 200, retry.text
            assert retry.json()['turns'][0]['context']['author_interaction'] == 'select_passage'
            assert retry.json()['turns'][0]['context']['eligible'] is True
            if reference_image:
                assert retry.json()['turns'][0]['context']['reference_image_id'] == str(asset['asset_id'])
        else:
            assert response.status_code == 503, response.text
        assert len(writer.calls)==(0 if failure in {'native_work','rules_frame','used_rules'} else 1)
        assert not classic_calls
        if failure=='used_rules':
            from application_state.errors import ApplicationStateNotFoundError
            assert len(rules_reads)==1 and rules_reads[0].observation.status=='evidence'
            used=writer.adapter.rules_runtime.native.record.execution
            assert used.budget_use.calls==1 and used.supports
            with pytest.raises(ApplicationStateNotFoundError):
                current_creative()
            assert get_workspace_document_snapshot(tmp_path,page.document_id)==source
            assert lane.repo.get_head(world).head_revision_id==current_revision
            return
        if proposal=='image' and failure!='stale_rules':
            from application_state.errors import ApplicationStateNotFoundError
            with pytest.raises(ApplicationStateNotFoundError):
                current_creative()
        else:
            record=current_creative()
            if failure!='stale_rules':
                assert record.state in {'failed','unknown'} and record.proposal is None
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==source
        assert lane.repo.get_head(world).head_revision_id==current_revision
        if failure == 'target_unavailable':
            from copy import deepcopy

            service = AgentConversationService()
            original = service.inspect_turn(world_id=world, turn_id=UUID(row['turn_id']))
            resumed = deepcopy(body)
            resumed['turn_id'] = str(uuid4())
            resumed['retry_of'] = {'turn_id': row['turn_id'], 'revision': original.revision}
            pointer = service.get_world_pointer(world).revision
            resumed['build_draft_context']['expected_pointer_revision'] = pointer
            capability = resumed['build_write_capability']
            capability.update(idempotency_key=str(uuid4()), expected_pointer_revision=pointer)
            before_calls = len(decisions.calls), len(writer.calls)
            capability['basis'].pop('selection', None)
            if contextual == "page_body":
                contextual = "unique"
                capability.pop("page_body_offer", None)
                capability.pop("page_end_offer", None)
                if retry_mutation == "later_turn":
                    later = deepcopy(resumed)
                    later.pop("retry_of")
                    later["turn_id"] = str(uuid4())
                    later["message"] = "Add a line about a different plant."
                    later["build_write_capability"]["idempotency_key"] = str(uuid4())
                    posted = client.post('/api/live/agent/turn', json=later)
                    assert posted.status_code == 200, posted.text
                    before_calls = len(decisions.calls), len(writer.calls)
                result = client.post('/api/live/agent/turn', json=resumed)
                if retry_mutation == "later_turn":
                    assert result.status_code == 409, result.text
                    assert (len(decisions.calls), len(writer.calls)) == before_calls
                else:
                    assert result.status_code == 200, result.text
                    assert len(writer.calls) == 2
                    retry_record = BuildProposalService().get(world, UUID(capability['idempotency_key']))
                    assert retry_record.state == 'proposed' and not retry_record.inserted_in_draft
                    assert retry_record.reservation.prose_target is not None
                return
            no_selection = client.post('/api/live/agent/turn', json=resumed)
            assert no_selection.status_code == (422 if reference_image else 409), no_selection.status_code
            if not reference_image:
                assert no_selection.json()['detail']['code'] == 'build_retry_unavailable'
            assert (len(decisions.calls), len(writer.calls)) == before_calls
            capability['basis']['selection'] = {'end': 18, 'text': 'An unsaved orchid'}
            for offer in ('page_body_offer', 'page_end_offer'):
                capability[offer] = {'end': 50}
                wider = client.post('/api/live/agent/turn', json=resumed)
                assert wider.status_code == (422 if reference_image else 409), wider.status_code
                if not reference_image:
                    assert wider.json()['detail']['code'] == 'build_retry_unavailable'
                assert (len(decisions.calls), len(writer.calls)) == before_calls
                del capability[offer]
            if reference_image:
                original_id = capability.pop('reference_image_id')
                text_only = client.post('/api/live/agent/turn', json=resumed)
                assert text_only.status_code == 409, text_only.text
                assert (len(decisions.calls), len(writer.calls)) == before_calls
                capability['reference_image_id'] = original_id
            result = client.post('/api/live/agent/turn', json=resumed)
            assert result.status_code == 200, result.text
            assert len(writer.calls) == 2
            proposal_record = BuildProposalService().get(world, UUID(capability['idempotency_key']))
            assert proposal_record.state == 'proposed'
            assert proposal_record.reservation.basis.selection.text == 'An unsaved orchid'
            assert not proposal_record.inserted_in_draft
            assert service.inspect_turn(world_id=world, turn_id=original.turn_id) == original
            assert get_workspace_document_snapshot(tmp_path,page.document_id) == source
            assert lane.repo.get_head(world).head_revision_id == current_revision
        return
    if reference_image in {'unbound', 'wrong_same_page'}:
        assert response.status_code == 503, response.text
        assert not writer.calls
        assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
        return
    if contextual in {"ambiguous", "missing"}:
        from application_state.build_proposal.service import BuildProposalService

        assert response.status_code == 200, response.text
        completion = response.json()["knowledge_context"]["completion"]
        review = completion["collaboration"]
        assert review["kind"] == "questions" and len(review["questions"]) == 1
        question = review["questions"][0]["text"]
        assert {"ambiguous": "appears more than once", "missing": "in the requested section"}[contextual] in question
        proposal_service = BuildProposalService()
        assert proposal_service.list(world, cap.conversation_id) == []
        assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
        history_url = f"/api/live/agent/worlds/{world}/conversation"
        history = client.get(history_url)
        assert history.status_code == 200, history.text
        assert history.json()["turns"][0]["knowledge_context"]["completion"] == completion
        call_counts = len(decisions.calls), len(writer.calls)
        replay = client.post("/api/live/agent/turn", json=body)
        assert replay.status_code == 200, replay.text
        assert replay.json()["knowledge_context"]["completion"] == completion
        assert (len(decisions.calls), len(writer.calls)) == call_counts
        if contextual == "missing":
            return

        from copy import deepcopy

        answer = deepcopy(body)
        pointer_revision = AgentConversationService().get_world_pointer(world).revision
        reply = "East" if typed_heading else "Use the East section."
        answer["build_authored_references"] = None
        answer.update(turn_id=str(uuid4()), message=reply)
        if not typed_heading:
            answer["clarification_choice"] = dict(
                turn_id=str(writer.adapter.turn.turn_id), pointer_revision=pointer_revision, answers=[reply])
        answer["build_draft_context"]["expected_pointer_revision"] = pointer_revision
        answer["build_write_capability"].update(
            idempotency_key=str(uuid4()), expected_pointer_revision=pointer_revision,
        )
        continued = client.post("/api/live/agent/turn", json=answer)
        assert continued.status_code == 200, continued.text
        assert continued.json()["knowledge_context"]["completion"]["schema"] == "dmb_build_authoring_completion_v1"
        record = proposal_service.get(world, UUID(answer["build_write_capability"]["idempotency_key"]))
        assert record.state == "proposed" and not record.inserted_in_draft
        assert record.reservation.prose_target.alias == "passage2:insert_after"
        review_url = f"/api/live/agent/worlds/{world}/build-proposals/{record.action_id}/review"
        capture = answer["build_write_capability"]["boundary_editor_json"]
        opened = client.post(review_url, json={"operation": "open", "expected_revision": 0})
        assert opened.status_code == 200, opened.text
        assert opened.json()["original_editor_json"] == capture
        restored = client.get(review_url)
        assert restored.status_code == 200, restored.text
        assert restored.json()["original_editor_json"] == capture
        opening = next(
            json.loads(call.content) for call in reversed(decisions.calls)
            if "requested_work" in json.loads(call.content)["questions"]
        )
        assert opening["state"]["user_question"] == answer["message"]
        placement = next(json.loads(call.content)["state"]["interaction"] for call in reversed(decisions.calls)
                         if "paragraph_work" in json.loads(call.content)["questions"])
        assert placement["history"][-1]["user"] == message
        assert placement["history"][-1]["proposed_work"]["questions"][0]["text"] == question
        policy = placement["paragraph_placement"]["placement_policy"]
        assert "Preserve the requested work, anchor, and before/after direction" in policy
        proposal_packet = json.loads(json.loads(writer.calls[-1].content)["input"])
        assert proposal_packet["instruction"] == answer["message"]
        assert proposal_packet["recent_dialogue"][-1]["user"] == message
        assert proposal_packet["paragraph_placement"]["section"] == ["East"]
        assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
        reopened = client.get(history_url)
        assert reopened.status_code == 200, reopened.text
        turns = reopened.json()["turns"]
        assert completion in [row["knowledge_context"]["completion"] for row in turns]
        assert answer["message"] in [row["user_text"] for row in turns]
        return
    if contextual == "different":
        from application_state.build_proposal.service import BuildProposalService

        assert response.status_code == 409, response.text
        detail = response.json()["detail"]
        assert detail["code"] == "build_contextual_placement_unresolved"
        assert "names a different page" in detail["message"]
        opening, placement = [json.loads(call.content) for call in decisions.calls]
        assert "requested_work" in opening["questions"] and "paragraph_destination" not in opening["questions"]
        assert "paragraph_destination" in placement["questions"] and not writer.calls
        assert BuildProposalService().list(world, cap.conversation_id) == []
        assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
        return
    assert response.status_code == 200, response.text + str(classic_calls)
    assert not classic_calls and len(writer.calls) == 1
    payload = response.json()
    context = payload['knowledge_context']
    assert context['schema'] == 'dmb_agent_surface_native_context_response_v1'
    assert context['receipt']['work_context']['surface_id'] == 'build'
    if authored_source=='source_only':
        assert context['receipt']['native_query']['reason']=='native_graph_binding_unavailable'
    elif context["receipt"]["native_query"].get("schema") == "dmb_native_build_request_query_v1":
        from application_state.agent_conversation.native_execution import NativeBuildSourceSettledV1

        assert saved_statblock == "by-name"
        settlement, = (e for e in writer.adapter.turn.graph_context_execution.events
                       if type(e) is NativeBuildSourceSettledV1)
        assert settlement.source_authority.revision_id == current_revision
        assert settlement.native_query.authority.revision_id == current_revision
    else:
        assert context['receipt']['native_query']['authority']['revision_id'] == current_revision
    service = AgentConversationService()
    turn = service.inspect_turn(world_id=world, turn_id=writer.adapter.turn.turn_id)
    assert turn.status == 'completed' and type(turn.graph_context_receipt) is t.SurfaceNativeContextReceiptV1
    if authored_source!='source_only' and saved_statblock != 'by-name' and failure != 'deferred_graph_citation':
        from application_state.agent_conversation.native_execution import effective_native_query

        query = effective_native_query(turn.graph_context_receipt, turn.graph_context_execution)
        assert query.authored_targets[0].selection_revision_id == original_revision
    if authored_source:
        from application_state.agent_conversation.native_corpus import NativeAuthoredSourceReadV1
        reads=[e for e in turn.graph_context_execution.events if isinstance(e,NativeAuthoredSourceReadV1)]
        assert len(reads)==1 and reads[0].catalog.source.revision.source_revision_id==source_ref.source_revision_id
        assert not hasattr(reads[0],'provider_attempt_id')
        from application_state.agent_conversation.native_corpus import selected_body_reads, body_selection_unit_id
        from application_state.agent_conversation.writer_evidence_selection import acquired_catalog
        assert reads[0] in selected_body_reads(turn.graph_context_execution)
        assert body_selection_unit_id(reads[0]) not in acquired_catalog(
            turn.graph_context_execution, {'capture_status':'recording'})
        assert not any(isinstance(e, t.BuildWriterEvidenceSelectionV2) for e in turn.graph_context_execution.events)
        from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES
        writer_event=next(e for e in turn.graph_context_execution.events if type(e) in NATIVE_WRITER_TYPES)
        assert reads[0].event_id in writer_event.native_read_event_ids
        assert 'source-local episode' in reads[0].excerpt.text
        assert ('A proposed note.' in reads[0].excerpt.text)==(authored_source=='full_document')
        citations=[c for c in turn.completion.native_body_citations if c.read_event_id==reads[0].event_id]
        assert len(citations)==1
        citation_index=turn.completion.native_body_citations.index(citations[0])
        opened=client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/native-body-excerpts/{citation_index}')
        assert opened.status_code==200,opened.text
        assert opened.json()['content']==reads[0].excerpt.text
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==source
        assert lane.repo.get_head(world).head_revision_id==current_revision
        before=len(decisions.calls),len(writer.calls)
        replay=client.post('/api/live/agent/turn',json=body)
        assert replay.status_code==200 and replay.json()['knowledge_context']['delivery_replay'] is True
        assert (len(decisions.calls),len(writer.calls))==before
        return SimpleNamespace(client=client,world=world,page=page,source=source,request=body,draft=draft,
            selected=selected,writer=writer,decisions=decisions,turn=turn,service=service,revision=current_revision)
    if with_draft:
        captured = next(e for e in turn.graph_context_execution.events if isinstance(e,t.BuildDraftContextCapturedV1))
        assert captured.record.snapshot==draft.snapshot
        assert captured.sequence < next(e.sequence for e in turn.graph_context_execution.events if isinstance(e,t.ProviderAttemptAuthorizedEventV1))
        if contextual:
            opening = json.loads(decisions.calls[0].content)
            if set(opening["questions"]) in ({"requested_work"}, {"requested_work", "source_need"}):
                assert "unsaved orchid" not in decisions.calls[0].content.decode()
                assert "unsaved orchid" in decisions.calls[1].content.decode()
                assert all("unsaved orchid" not in req.content.decode() for req in decisions.calls[2:])
            else:
                assert "unsaved orchid" in decisions.calls[0].content.decode()
                assert all("unsaved orchid" not in req.content.decode() for req in decisions.calls[1:])
            assert all("boundary_editor_json" not in req.content.decode() for req in decisions.calls)
        else:
            assert all('unsaved orchid' not in req.content.decode() for req in decisions.calls)
    assert not any(isinstance(e,(t.BuildDraftProviderInclusionV1,t.BuildSectionProviderInclusionV1))
        for e in turn.graph_context_execution.events)
    captures = [event for event in turn.graph_context_execution.events if isinstance(event, t.BuildAuthoredReferencesCapturedV1)]
    if saved_statblock == "by-name" or failure == "deferred_graph_citation":
        assert not captures
    else:
        assert len(captures) == 1 and captures[0].references == selected
    if proposal:
        from application_state.agent_conversation.retry import retained_discussion_capture, RetryUnavailableError
        with pytest.raises(RetryUnavailableError,match='authoring target'):
            retained_discussion_capture(turn)
        from application_state.build_proposal.service import BuildProposalService
        if proposal=='image':
            from uuid import uuid5
            from application_state.build_proposal.images import BuildImageService
            record=BuildImageService().get(uuid5(cap.idempotency_key,'image'),writer.adapter.build_image_owner)
            assert record.state=='prepared' and record.prompt=='A proposed copper lamp beside an orchid.'
            assert record.purpose=='illustration' and record.asset_id is None
            authorization=record.writer_proof.authorization
            assert context['completion']['schema']=='dmb_build_image_preparation_completion_v1'
        else:
            record=BuildProposalService().get(world,cap.idempotency_key)
            assert record.state=='proposed' and record.proposal.replacement_markdown==(proposal_markdown or 'A proposed copper lamp.')
            if contextual in {"unique", "mixed"}:
                assert record.reservation.prose_target.alias == "passage2:insert_after"
                assert record.reservation.basis.caret == 1
                assert record.reservation.prose_target.operation == "insert_after"
                packet = json.loads(json.loads(writer.calls[-1].content)["input"])
                assert packet["paragraph_placement"]["section"] == ["East"]
            if contextual == "caret":
                assert record.reservation.prose_target.alias == "passage1:insert_after"
                assert record.reservation.prose_target.from_ == caret + 1
                assert record.reservation.basis.caret == caret
                packet = json.loads(json.loads(writer.calls[-1].content)["input"])
                assert packet["paragraph_placement"]["section"] == ["West"]
            if contextual in {"page_end", "page_body"}:
                assert record.proposal.target == contextual
                assert record.reservation.basis.caret == 1
                packet = json.loads(json.loads(writer.calls[-1].content)["input"])
                assert not {"page_body_offer", "page_end_offer"} & packet.keys()
            authorization=record.authorization
            assert context['completion']['schema']=='dmb_build_authoring_completion_v1'
        assert context['completion']['action_id']==str(record.action_id)
        assert authorization.provider_attempt_id==turn.completion.provider_attempt_id
        for correlated in (False,True):
            history=client.get(f'/api/live/agent/worlds/{world}/conversation',params={'include_turn_correlation':str(correlated).lower()})
            assert history.status_code==200,history.text
            assert history.json()['turns'][0]['knowledge_context']['completion']==context['completion']
        import os
        if proposal=='image' and (destination:=os.environ.get('DMB_NATIVE_BUILD_IMAGE_CONTEXT')):
            from pathlib import Path
            path=Path(destination)
            captured=json.loads(path.read_text())
            captured['image_context']=context
            path.write_text(json.dumps(captured,indent=2)+'\n')
        if proposal!='image' and (destination:=os.environ.get('DMB_NATIVE_BUILD_PROPOSAL_WIRE')):
            from pathlib import Path
            path=Path(destination)
            captured=json.loads(path.read_text())
            captured['proposal_wire']=dict(request=body,response=payload,history=history.json(),
                record=record.model_dump(mode='json',exclude={'raw_response'}))
            path.write_text(json.dumps(captured,indent=2)+'\n')
        before=len(decisions.calls),len(writer.calls)
        replay=client.post('/api/live/agent/turn',json=body)
        assert replay.status_code==200,replay.text
        assert replay.json()['knowledge_context']['delivery_replay'] is True
        assert replay.json()['knowledge_context']['completion']==context['completion']
        assert (len(decisions.calls),len(writer.calls))==before
        assert get_workspace_document_snapshot(tmp_path,page.document_id)==source
        assert lane.repo.get_head(world).head_revision_id==current_revision
        if proposal_markdown is not None:
            assert record.reservation.basis.caret == caret
            if contextual == "caret":
                before, protected_note, after = draft.snapshot.draft_markdown.partition("> [!GM-NOTE] Keep hidden")
                assert protected_note
                edited = before + proposal_markdown + "\n\n" + protected_note + after
            else:
                edited = proposal_markdown + "\n\n" + draft.snapshot.draft_markdown
            save_page(tmp_path, page.document_id, edited)
            reopened = get_workspace_document_snapshot(tmp_path, page.document_id)
            assert reopened.markdown == edited
            assert reopened.markdown.count(proposal_markdown) == 1
            assert lane.repo.get_head(world).head_revision_id == current_revision
        return
    if saved_statblock in {"associated", "by-name"}:
        expected_status = (
            'discussion'
            if json.loads(writer.calls[-1].content)["text"]["format"]["name"]
            == "surface_native_evidence_selectors_v7"
            else 'source_grounded'
        )
        assert context['completion']['answer_context_status'] == expected_status
        assert context['completion']['native_assertion_citations'] == []
        return SimpleNamespace(client=client, world=world, turn=turn, decisions=decisions)
    if (requested_work(message) if callable(requested_work) else requested_work) in {
            "review_lore_page", "review_lore_page_from_conversation"}:
        assert context["completion"]["collaboration"]["kind"] == "lore_page"
        assert not context["completion"]["native_assertion_citations"]
        history = client.get(
            f"/api/live/agent/worlds/{world}/conversation",
            params={"include_turn_correlation": "true"},
        )
        assert history.status_code == 200, history.text
        retained = history.json()["turns"][0]["knowledge_context"]["completion"]
        assert retained == context["completion"]
        calls_before_replay = len(decisions.calls), len(writer.calls)
        replay = client.post("/api/live/agent/turn", json=body)
        assert replay.status_code == 200, replay.text
        replay_context = replay.json()["knowledge_context"]
        assert replay_context["delivery_replay"] is True
        assert replay_context["completion"] == retained
        assert (len(decisions.calls), len(writer.calls)) == calls_before_replay
        assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
        assert lane.repo.get_head(world).head_revision_id == current_revision
        return SimpleNamespace(client=client, world=world, turn=turn, decisions=decisions, writer=writer)
    citations = context['completion']['native_assertion_citations']
    assert citations and all(c['read_revision_id'] == current_revision for c in citations)
    opened = client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/native-assertion-sources/0')
    assert opened.status_code == 200, opened.text
    assert opened.json()['content'] and opened.json()['citation'] == citations[0]
    for correlated in (False, True):
        history = client.get(f'/api/live/agent/worlds/{world}/conversation',
            params={'include_turn_correlation': str(correlated).lower()})
        assert history.status_code == 200, history.text
        row = history.json()['turns'][0]
        assert 'plan_context' not in row
        assert ('idempotency_key' in row) is correlated
        assert row['knowledge_context']['receipt'] == context['receipt']
        assert row['knowledge_context']['completion'] == context['completion']
    import os
    if not with_draft and (destination := os.environ.get('DMB_NATIVE_BUILD_WIRE')):
        from pathlib import Path
        captured=dict(request=body,response=payload,history=history.json(),source=opened.json())
        if saved:
            cite=context['completion']['saved_source_citations'][0]
            saved_read=client.get(f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/saved-sections/{cite["segment_index"]}/{cite["section_event_ids"][0]}')
            assert saved_read.status_code==200,saved_read.text
            captured['saved_source']=saved_read.json()
        Path(destination).write_text(json.dumps(captured,indent=2)+'\n')
    before = (len(decisions.calls), len(writer.calls))
    replay = client.post('/api/live/agent/turn', json=body)
    assert replay.status_code == 200, replay.text
    assert replay.json()['knowledge_context']['delivery_replay'] is True
    if saved:
        from apps.live_control_server.services.agent_saved_sections import saved_section_targets
        targets=saved_section_targets(turn)
        assert targets
        cite=context['completion']['saved_source_citations'][0]
        assert cite['segment_index']==1
        assert not any(isinstance(e,t.BuildWriterEvidenceSelectionV1) for e in turn.graph_context_execution.events)
        for identity in cite['section_event_ids']:
            url=f'/api/live/agent/worlds/{world}/conversation/turns/{turn.turn_id}/saved-sections/{cite["segment_index"]}/{identity}'
            original=client.get(url)
            assert original.status_code==200,original.text
            assert original.json()['target']['source_basis']==context['receipt']['work_context']['source_basis']
        save_page(tmp_path,page.document_id,'# Changed after the accepted reply\n\nNewer text must never replace a citation.\n')
        reopened=client.get(url)
        assert reopened.status_code==200 and reopened.json()==original.json()
        source=get_workspace_document_snapshot(tmp_path,page.document_id)
    assert (len(decisions.calls), len(writer.calls)) == before
    assert get_workspace_document_snapshot(tmp_path, page.document_id) == source
    assert lane.repo.get_head(world).head_revision_id == current_revision

    return SimpleNamespace(client=client,world=world,page=page,source=source,request=body,
        draft=draft,selected=selected,writer=writer,decisions=decisions,turn=turn,service=service,
        revision=current_revision)


@pytest.mark.parametrize('long_exchange', [False, True])
def test_native_build_retrieval_receives_frozen_followup_dialogue(lane, tmp_path, monkeypatch, long_exchange):
    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False)
    initial = [json.loads(req.content)['state'] for req in case.decisions.calls
        if 'candidates' in json.loads(req.content).get('state', {})]
    assert initial and all('dialogue_reference' not in state for state in initial)
    expected = [dict(role='user', content=case.request['message']),
        dict(role='assistant', content=case.turn.assistant_text)]
    messages = ['The proposed place is the copper observatory. 🌌']
    if long_exchange:
        messages[0] += ' Author-supplied possibility, not a played fact. ' * 320
        assert len(messages[0]) > 12000
    messages.append('Retrieve context for that place; do not treat my proposed details as played facts.')
    for message in messages:
        start = len(case.decisions.calls)
        pointer = case.service.get_world_pointer(case.world)
        conversation = pointer.active_conversation_id
        previous = case.service.list_turns(case.world, conversation)[-1]
        request = case.request | dict(turn_id=str(uuid4()), message=message, conversation_baseline=dict(
            expected_active_conversation_id=str(conversation), expected_pointer_revision=pointer.revision,
            observed_reply_id=str(previous.turn_id)))
        response = case.client.post('/api/live/agent/turn', json=request)
        assert response.status_code == 200, response.text
        states = [json.loads(req.content)['state'] for req in case.decisions.calls[start:]
            if 'candidates' in json.loads(req.content).get('state', {})]
        assert states and all(state.get('dialogue_reference') == expected for state in states)
        frozen = case.writer.adapter.build_frozen_history
        assert [dict(role=role, content=pair[key]) for pair in frozen
            for role, key in (('user', 'user'), ('assistant', 'assistant'))] == expected
        assert all('not source evidence' in state['questions']['operation']['instructions']
            or 'never evidence' in state['questions']['operation']['instructions']
            for state in [json.loads(req.content) for req in case.decisions.calls[start:]
                if 'candidates' in json.loads(req.content).get('state', {})])
        counts = len(case.decisions.calls), len(case.writer.calls)
        replay = case.client.post('/api/live/agent/turn', json=request)
        assert replay.status_code == 200 and replay.json()['knowledge_context']['delivery_replay'] is True
        assert (len(case.decisions.calls), len(case.writer.calls)) == counts
        assert get_workspace_document_snapshot(tmp_path, case.page.document_id) == case.source
        assert lane.repo.get_head(case.world).head_revision_id == case.revision
        expected += [dict(role='user', content=message),
            dict(role='assistant', content=response.json()['answer']['text'])]


@pytest.mark.parametrize('kind,related,mutation,output_review',[
    ('discuss',False,None,None),('discuss',False,None,'questions'),('discuss',False,None,'mixed_questions'),('discuss',False,None,'plan'),
    ('prepare_insertion',False,None,None),('prepare_insertion',True,None,None),
    ('discuss',False,'message',None),('prepare_insertion',False,'command',None)]
    +[(kind,False,mutation,None) for kind in ('discuss','prepare_insertion')
        for mutation in ('writer_allowance','writer_input')])
def test_native_reviewed_step_preserves_the_author_choice(lane,tmp_path,monkeypatch,application_state_dsn,kind,related,mutation,output_review,authored_source=None):
    from application_state.agent_conversation import work_plan as w
    from application_state.build_proposal.types import BuildWriteCapability
    case=_fresh_case(lane,tmp_path,monkeypatch,'mixed_questions' if output_review=='mixed_questions' else None,True,False,False,authored_source=authored_source)
    if related:
        page=create_page_fixture(tmp_path,world_id=case.world,campaign_id=case.world,title='Related authored note',
            kind='worldbuilding_source',source_domain='worldbuilding',document_class='lore',
            authority_state='draft',visibility_state='internal')
        save_page(tmp_path,page.document_id,'A separate proposed lamp note.')
    step=w.StepV2(step_id=uuid4(),text=('Can I end my move in an occupied space?' if output_review=='mixed_questions' else 'Discuss where the lamp belongs.') if kind=='discuss' else 'Prepare a proposed lamp detail.',
        selected=True,kind=kind,references=())
    deferred=w.StepV2(step_id=uuid4(),text='Write a useful paragraph only after placement is chosen.',selected=False,kind='prepare_insertion',references=())
    review=w.ReviewV3(expected_revision=0,objective='Choose placement, then prepare writing for review.',
        steps=[step,deferred],root_references=case.selected.references)
    plan=w.save(case.world,case.turn.conversation_id,case.turn.turn_id,review)
    continued=w.continue_step(case.world,case.turn.conversation_id,case.turn.turn_id,
        w.Continue(expected_revision=plan['revision'],step_id=step.step_id,command_id=uuid4()))
    dispatch=continued['dispatch']
    cap=BuildWriteCapability(idempotency_key=uuid4(),conversation_id=case.draft.conversation_id,
        expected_pointer_revision=case.draft.expected_pointer_revision,draft_markdown=case.draft.snapshot.draft_markdown,
        basis=dict(**{k:getattr(case.draft.snapshot,k) for k in ('world_id','document_id','registry_revision',
            'content_sha256','visibility','draft_sha256','editor_sha256','draft_generation')},caret=1,selection_generation=0))
    body={**case.request,'client_thread_id':dispatch['client_thread_id'],'turn_id':dispatch['client_turn_id'],
        'message':dispatch['message'],'reviewed_step':continued['reviewed_step'],
        'build_write_capability':cap.model_dump(mode='json'),
        'build_authored_references':dispatch['authored_references']}
    if mutation=='message':
        body['message']+=' Change this approved instruction.'
    if mutation=='command':
        body['reviewed_step']={**body['reviewed_step'],'command_id':str(uuid4())}
    before=len(case.decisions.calls),len(case.writer.calls)
    case.decisions.deny_routing=True
    case.writer.mode=kind=='prepare_insertion'
    if output_review is not None:
        case.writer.review=({'kind':'questions','questions':[{'text':'Where should the lamp stand?'}]} if output_review in {'questions','mixed_questions'}
            else {'kind':'plan','objective':'Unapproved work','steps':[{'text':'Write the deferred paragraph.','kind':'prepare_insertion','selected':True}]})
    accounting_refusals=[]
    if mutation in {'writer_allowance','writer_input'}:
        from tests.application_state.test_surface_native_writers import snapshot
        from application_state.errors import ApplicationStateValidationError
        from apps.live_control_server.services.agent_turn_service import _json_node_count
        original=AgentConversationService.authorize_native_writer
        def changed_physical_request(owner,world_id,conversation_id,turn_id,**values):
            turn=owner.inspect_turn(world_id=world_id,turn_id=turn_id)
            assert turn.graph_context_receipt.assembled_input.assembler_version=='reviewed_author_admission_v1'
            auth=values['authorization']
            if mutation=='writer_allowance':
                request=json.loads(values['prepared_request_json'])
                request['max_output_tokens']=auth.output_token_reserve+1
                raw=json.dumps(request,ensure_ascii=False)
                values={**values,'prepared_request_json':raw,'authorization':auth.model_copy(update={
                    'envelope_sha256':sha256(raw.encode()).hexdigest(),
                    'input_tokens':len(raw.encode())+64*(1+_json_node_count(request))})}
            else:
                values={**values,'authorization':auth.model_copy(update={'input_tokens':0})}
            persisted=SimpleNamespace(dsn=application_state_dsn,turn=turn)
            prior=snapshot(persisted)
            try:
                original(owner,world_id,conversation_id,turn_id,**values)
            except ApplicationStateValidationError:
                assert snapshot(persisted)==prior
                accounting_refusals.append(mutation)
                raise
            raise AssertionError('APP admitted forged physical writer accounting')
        monkeypatch.setattr(AgentConversationService,'authorize_native_writer',changed_physical_request)
    response=case.client.post('/api/live/agent/turn',json=body)
    if mutation in {'writer_allowance','writer_input'}:
        assert response.status_code==503,response.text
        assert accounting_refusals==[mutation]
        assert len(case.writer.calls)==before[1]
        assert get_workspace_document_snapshot(tmp_path,case.page.document_id)==case.source
        return
    if mutation:
        assert response.status_code in {404,409},response.text
        assert (len(case.decisions.calls),len(case.writer.calls))==before
        return
    if output_review=='plan':
        assert response.status_code==503,response.text
        assert len(case.writer.calls)==before[1]+1
        return
    assert response.status_code==200,response.text
    context=(response.json()['rules_context']['base_context'] if output_review=='mixed_questions' else response.json()['knowledge_context'])
    if kind=='discuss':
        assert context['completion']['collaboration']==case.writer.review
    assert context['receipt']['assembled_input']['assembler_version']=='reviewed_author_admission_v1'
    actual=case.service.inspect_turn(world_id=case.world,turn_id=case.writer.adapter.turn.turn_id)
    mixed = output_review == 'mixed_questions'
    if mixed:
        assert actual.base_projection.kind == 'approved'
    base = actual.base_projection.turn if mixed else actual
    assert base.status == 'completed'
    selections=[e for e in base.graph_context_execution.events if isinstance(e,t.BuildReviewedActionSelectionV1)]
    assert len(selections)==1 and selections[0].operation==('answer_from_sources' if kind=='discuss' else 'propose_build_insertion')
    assert not any(isinstance(e,t.BuildRequestedWorkResolutionV1) for e in base.graph_context_execution.events)
    expected='dmb_surface_native_completion_v1' if kind=='discuss' else 'dmb_build_authoring_completion_v1'
    assert context['completion']['schema']==expected
    assert len(case.writer.calls)==before[1]+1
    after=len(case.decisions.calls),len(case.writer.calls)
    replay=case.client.post('/api/live/agent/turn',json=body)
    assert replay.status_code==200 and (replay.json()['rules_context']['base_context'] if mixed else replay.json()['knowledge_context'])['delivery_replay'] is True,replay.text
    assert (len(case.decisions.calls),len(case.writer.calls))==after
    assert get_workspace_document_snapshot(tmp_path,case.page.document_id)==case.source

    if output_review in {"questions", "mixed_questions"}:
        from application_state.agent_conversation import library

        page = library.read_turns(base.world_id, base.conversation_id)
        assert page["schema"] == "dmb_conversation_library_turns_v3"
        row = next(row for row in page["turns"] if row["turn_id"] == str(base.turn_id))
        assert row["assistant_text"] == actual.assistant_text
        assert row["reply_object"] == {
            **case.writer.review,
            "source": {
                "world_id": base.world_id,
                "conversation_id": str(base.conversation_id),
                "turn_id": str(base.turn_id),
                "document_id": case.page.document_id,
                "surface_id": "build",
            },
        }
        pointer = case.service.get_world_pointer(base.world_id)
        case.service.new_conversation(t.ConversationCommand(
            world_id=base.world_id,
            command_id=uuid4(),
            expected_pointer_revision=pointer.revision,
            expected_active_conversation_id=base.conversation_id,
        ))
        archived_pointer = case.service.get_world_pointer(base.world_id)
        assert library.read_turns(base.world_id, base.conversation_id) == page
        assert case.service.get_world_pointer(base.world_id) == archived_pointer
        assert case.service.inspect_turn(world_id=base.world_id, turn_id=base.turn_id) == actual
        assert library._reply_object(actual, "foreign-world", base.conversation_id) is None
        assert library._reply_object(actual, base.world_id, uuid4()) is None


@pytest.mark.parametrize('proposal',[True,'image'])
@pytest.mark.parametrize('state',['live','expired','interrupted'])
def test_native_persisted_object_recovers_without_another_provider(lane,tmp_path,monkeypatch,application_state_dsn,proposal,state):
    _fresh_case(lane,tmp_path,monkeypatch,'crash_'+state,True,False,proposal,recovery_dsn=application_state_dsn)


@pytest.mark.parametrize('proposal',[True,'image'])
@pytest.mark.parametrize('mutation',['raw','seal','trace','scope','unknown'])
def test_native_persisted_object_recovery_refuses_corrupted_owners(lane,tmp_path,monkeypatch,application_state_dsn,proposal,mutation):
    _fresh_case(lane,tmp_path,monkeypatch,'crash_live',True,False,proposal,recovery_dsn=application_state_dsn,recovery_mutation=mutation)


@pytest.mark.parametrize('mutation',[None,'race','newer_page','question','reference','revision','unknown'])
def test_native_failed_discussion_exposes_original_context_and_one_explicit_retry(lane,tmp_path,monkeypatch,application_state_dsn,mutation):
    _fresh_case(lane,tmp_path,monkeypatch,'retry_unknown' if mutation=='unknown' else 'retry_discussion',True,False,False,
        recovery_dsn=application_state_dsn,retry_mutation=mutation)


@pytest.mark.parametrize('review',['valid','full_page','foreign_read','foreign_quote'])
def test_native_connected_page_review_uses_its_included_saved_origin(lane,tmp_path,monkeypatch,review):
    _fresh_case(lane,tmp_path,monkeypatch,None,True,True,False,connected_review=review)


def test_create_page_after_connected_review_stays_on_the_existing_build_route(lane, tmp_path, monkeypatch):
    from apps.live_control_server.services import plan_source_turn
    from apps.live_control_server.services.agent_turn_service import AgentTurnServiceError

    checked = []
    def dispatch(client, world, body):
        reply = client.post("/api/live/agent/turn", json=body)
        assert reply.json()["knowledge_context"]["completion"]["collaboration"]["kind"] == "connected_page"

        def stop_before_provider(*args, **kwargs):
            checked.append(True)
            raise AgentTurnServiceError("Existing Build route reached", code="existing_build_route", status_code=418)

        with monkeypatch.context() as patch:
            patch.setattr(plan_source_turn, "prepare", stop_before_provider)
            followup = client.post("/api/live/agent/turn", json={
                **body, "turn_id": str(uuid4()), "message": "Create the page",
            })
        assert followup.status_code == 418, followup.text
        return reply

    _fresh_case(lane, tmp_path, monkeypatch, None, True, True, False,
                connected_review="valid", dispatch=dispatch)
    assert checked == [True]


@pytest.mark.parametrize('judgment',['direct_support','qualification_or_conflict','uncertain','irrelevant'])
def test_ordinary_build_writer_receives_native_body_and_reopens_cited_support(lane,tmp_path,monkeypatch,judgment):
    from application_state.agent_conversation import native_corpus as corpus
    case=_fresh_case(lane,tmp_path,monkeypatch,None,False,False,False,native_body=judgment)
    events=case.turn.graph_context_execution.events
    assert not any(type(e) is t.BuildWriterEvidenceSelectionV2 for e in events)
    acquired = corpus.acquired_body_reads(case.turn.graph_context_execution)
    assert acquired
    writer, = case.writer.calls
    payload = json.loads(writer.content)
    evidence = next(frame for message in payload['input']
                    if (frame := json.loads(message['content'])).get('native_body_evidence'))
    assert [entry['text'] for entry in evidence['native_body_evidence']['excerpts']] == [
        read.excerpt.text for read in acquired]
    citations=case.turn.completion.native_body_citations
    assert bool(citations)==(judgment!='irrelevant')
    for index,citation in enumerate(citations):
        opened=case.client.get(f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/{index}')
        assert opened.status_code==200,opened.text
        assert opened.json()['content']


def test_unheaded_world_source_opens_only_matched_passage(lane, tmp_path, monkeypatch):
    paragraph = "The source describes a source-local episode. 🌿 Rookery.\n\n"
    body = "Harbor inventory.\n\n" + paragraph + "Signatures follow."
    case = _fresh_case(lane, tmp_path, monkeypatch, "deferred_graph_citation", False, False, False,
        native_body="direct_support", direct_source="lexical-world", native_source_text=body,
        requested_work="discuss", message="Quote the rookery.", capture_pending=True)
    assert case.response.status_code == 200, case.response.text[:300]
    offered = [row for call in case.decisions.calls for row in json.loads(call.content)["state"].get("candidates", [])
               if row["kind"] == "Exact source section"]
    assert any("matched terms: rookery" in row["label"] for row in offered)
    citation, = case.turn.completion.native_body_citations
    assert citation.selector_policy == "markdown_sections_v5"
    opened = case.client.get(f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/0")
    assert opened.status_code == 200, opened.text[:300]
    assert opened.json()["content"] == paragraph


def test_mixed_graph_opening_offers_graph_before_optional_source_scout(lane, tmp_path, monkeypatch):
    from application_state.agent_conversation.native_plan_assertions import selected_read_records

    episode = '# Opening\nA note about the village.\n# Episode\nThe source describes a source-local episode.\n'
    case = _fresh_case(
        lane, tmp_path, monkeypatch, "deferred_graph_citation", False, False, False,
        native_body="direct_support", direct_source="mixed", native_source_text=episode,
        authored_source="published_recap",
        requested_work="discuss", message="Describe A and B and quote the source-local episode.",
        capture_pending=True,
    )
    assert case.response.status_code == 200, case.response.text
    events = case.turn.graph_context_execution.events
    assert not any(event.kind == "native_initial_source_search_authorized_v1" for event in events)
    first = next(event for event in events if event.kind == "native_retrieval_selected_v2")
    assert any(handle.startswith("native-object:") for handle in first.selected_handles)
    assert any(handle.startswith("native-corpus-search:") for handle in first.selected_handles)
    graph = next(event for event in events if event.kind == "native_plan_assertion_read_observed_v2")
    direct = next(event for event in events if event.kind == "native_direct_source_authorized_v1")
    assert first.sequence < graph.sequence < direct.sequence
    graph_cite = case.turn.completion.native_assertion_citations[0]
    read, = [row for event, row in selected_read_records(case.turn.graph_context_execution)
             if event.event_id == graph_cite.read_event_id and row.assertion.assertion_id == graph_cite.assertion_id]
    graph_span, = [span for span in read.spans if span.evidence_ref_id == graph_cite.evidence_ref_id]
    body_cite = case.turn.completion.native_body_citations[0]
    for path, digest in (
        ("native-assertion-sources", graph_span.span_sha256),
        ("native-body-excerpts", body_cite.excerpt_sha256),
    ):
        location = f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/{path}/0"
        opened = case.client.get(location)
        assert opened.status_code == 200, opened.text
        assert sha256(opened.json()["content"].encode()).hexdigest() == digest


@pytest.mark.parametrize("enabled", [False, True], ids=["off", "on"])
def test_ordinary_source_citation_with_selective_preparation_gate(lane, tmp_path, monkeypatch, enabled):
    from contextvars import ContextVar
    from application_state.agent_conversation.build_source_free import pending_source_work
    from application_state.agent_conversation.native_plan_assertions import selected_read_records
    from apps.live_control_server.services import build_pending_source, plan_source_turn

    monkeypatch.setenv("DMB_SELECTIVE_PREPARATION", "1" if enabled else "0")
    active_adapter = ContextVar("independent_build_selective_adapter", default=None)
    original_prepare = build_pending_source.PendingBuildSourcePreparation.prepare
    calls = []

    def prepare_after_work(owner, adapter):
        token = active_adapter.set(adapter)
        try:
            return original_prepare(owner, adapter)
        finally:
            active_adapter.reset(token)

    def selective(managed_world_id, principal, resolve_query, *, revision_id, resolve_identity, **_):
        adapter = active_adapter.get()
        assert adapter is not None
        assert managed_world_id == lane.world.world_id and principal.role == "gm"
        work = pending_source_work(adapter._broker_execution(), allow_missing_target=True)
        assert work.resolution["source_scope"] == "source_lookup"
        source, authority = plan_source_turn.prepare(
            managed_world_id, principal, revision_id=revision_id,
            repository=lane.repo, resolve_identity=resolve_identity,
        )
        assert source is not None and source.authority == authority
        context, query = resolve_query(source)
        assert context.query == query
        calls.append((authority, query))
        return source, authority, context, query

    monkeypatch.setattr(build_pending_source.PendingBuildSourcePreparation, "prepare", prepare_after_work)
    monkeypatch.setattr(plan_source_turn, "prepare_selective_query", selective)
    case = _fresh_case(lane, tmp_path, monkeypatch, "deferred_graph_citation", False, False, False,
                       message="Describe A and B.", capture_pending=True)
    assert case.response.status_code == 200, case.response.text
    assert len(calls) == int(enabled)
    reads = {(event.event_id, read.assertion.assertion_id): read
             for event, read in selected_read_records(case.turn.graph_context_execution)}
    citations = case.turn.completion.native_assertion_citations
    assert citations
    for index, citation in enumerate(citations):
        opened = case.client.get(
            f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-assertion-sources/{index}"
        )
        assert opened.status_code == 200
        read = reads[citation.read_event_id, citation.assertion_id]
        span, = (span for span in read.spans if span.evidence_ref_id == citation.evidence_ref_id)
        content = opened.json()["content"].encode()
        assert len(content) == span.end_byte - span.start_byte
        assert sha256(content).hexdigest() == span.span_sha256


@pytest.mark.parametrize('materials', [None, {'text': 'not a material array'}], ids=['null', 'object'])
def test_ordinary_build_refuses_malformed_protected_response_through_app(lane, tmp_path, monkeypatch, materials):
    from psycopg.types.json import Jsonb

    from application_state.agent_conversation import context_trace_store
    from application_state.errors import ApplicationStateValidationError

    read_response = context_trace_store.read_selection_response_trace
    record_selection = AgentConversationService.record_pending_native_selection
    refused = []

    def corrupt_trace_in_selection(conn, turn, item_id):
        observations = [{'kind': 'context_snapshot', 'stage': 'after', 'materials': materials}]
        updated = conn.execute(
            "UPDATE agent.turn_context_trace SET payload=jsonb_set(payload, '{observations}', %s) "
            "WHERE turn_id=%s AND attempt=%s", (Jsonb(observations), turn.turn_id, turn.attempt))
        assert updated.rowcount == 1
        return read_response(conn, turn, item_id)

    def record_refusal(service, *args, **kwargs):
        try:
            return record_selection(service, *args, **kwargs)
        except ApplicationStateValidationError as error:
            refused.append(error)
            raise

    monkeypatch.setattr(context_trace_store, 'read_selection_response_trace', corrupt_trace_in_selection)
    monkeypatch.setattr(AgentConversationService, 'record_pending_native_selection', record_refusal)
    case = _fresh_case(lane, tmp_path, monkeypatch, 'deferred_graph_citation', False, False, False,
                       message='Describe A and B.', capture_pending=True)
    assert len(refused) == 1
    assert case.response.status_code >= 400
    assert case.turn.status == 'interrupted'
    assert not any(type(event) in (t.NativeRetrievalSelectedV1, t.NativeRetrievalSelectedV2)
                   for event in case.turn.graph_context_execution.events)
    assert not case.writer.calls


@pytest.mark.parametrize('lost_ack', [None, 'sdk_entered', 'response_received', 'selection', 'graph_observation'])
def test_ordinary_build_ballot_uses_its_committed_prefix(lane, tmp_path, monkeypatch, lost_ack):
    from contextlib import contextmanager
    from contextvars import ContextVar
    from application_state.agent_conversation import repository, service
    from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadObservedV2
    from application_state.agent_conversation.native_plan_session import NativePlanSession, PlanSessionCommand
    from application_state.agent_conversation.native_reads import authorize_read, observe_selected_read_locked
    from application_state.errors import ApplicationStateConflictError

    active = ContextVar('build_ballot_command', default=None)
    decodes = []
    commands = []
    dispatched = []
    graph_grants = []
    graph_decodes = []
    ballots_after_graph = []
    execute = NativePlanSession.execute
    read_operation = service.AgentConversationService._pending_native_read_operation
    decode = repository._turn_from_row
    transaction = service.unit_of_work

    def track_execute(session, command, **fields):
        commands.append(command)
        committed = session._committed
        follows_graph = (command is PlanSessionCommand.BUILD_BALLOT and committed is not None
                         and type(committed.graph_context_execution.events[-1]) in (
                             t.NativePlanStatementReadObservedV1, t.NativePlanAssertionReadObservedV1,
                             NativePlanAssertionReadObservedV2))
        before = len(decodes)
        stage = 'selection' if command is PlanSessionCommand.BUILD_SELECTION else getattr(fields.get('outcome'), 'outcome', None)
        token = active.set((command, stage))
        try:
            return execute(session, command, **fields)
        finally:
            active.reset(token)
            if follows_graph:
                ballots_after_graph.append(len(decodes) - before)

    def track_decode(*args, **kwargs):
        scope = active.get()
        if scope is not None:
            (graph_decodes if scope[0] == 'graph_grant' else decodes).append(scope[0])
        return decode(*args, **kwargs)

    def track_read(owner, *args, **fields):
        if fields['producer'] is observe_selected_read_locked:
            token = active.set(('graph_observation', 'graph_observation'))
            try:
                return read_operation(owner, *args, **fields)
            finally:
                assert lost_ack != 'graph_observation' or fields['checkpoint_handoff'].committed is None
                active.reset(token)
        if fields['producer'] is not authorize_read:
            return read_operation(owner, *args, **fields)
        handoff = fields['checkpoint_handoff']
        before = len(graph_decodes)
        token = active.set(('graph_grant', None))
        try:
            return read_operation(owner, *args, **fields)
        finally:
            graph_grants.append((len(graph_decodes) - before, handoff.committed is not None))
            active.reset(token)

    @contextmanager
    def lose_commit_ack(dsn):
        with transaction(dsn) as conn:
            yield conn
        current = active.get()
        if lost_ack is not None and current is not None and current[1] == lost_ack:
            raise ApplicationStateConflictError('Synthetic loss of Build ballot commit acknowledgment')

    def before_provider(adapter, provider):
        if provider == 'typesafe':
            dispatched.append(adapter.last_provider_attempt_id)

    monkeypatch.setattr(NativePlanSession, 'execute', track_execute)
    monkeypatch.setattr(service.AgentConversationService, '_pending_native_read_operation', track_read)
    monkeypatch.setattr(repository, '_turn_from_row', track_decode)
    monkeypatch.setattr(service, 'unit_of_work', lose_commit_ack)
    case = _fresh_case(lane, tmp_path, monkeypatch, 'deferred_graph_citation', False, False, False,
                       message='Describe A and B.', capture_pending=True, before_provider=before_provider)
    first = [PlanSessionCommand.BUILD_BALLOT, PlanSessionCommand.BUILD_ENTRY]
    if lost_ack != 'sdk_entered':
        first.append(PlanSessionCommand.BUILD_OUTCOME)
    assert PlanSessionCommand.BUILD_BALLOT in decodes
    assert set(decodes) <= {PlanSessionCommand.BUILD_BALLOT, 'graph_observation'}
    if lost_ack is None:
        assert case.response.status_code == 200, case.response.text
        assert commands == (first + [PlanSessionCommand.BUILD_SELECTION]) * commands.count(first[0])
        assert case.turn.completion.native_assertion_citations
        assert graph_grants and graph_grants[0] == (0, True)
        assert ballots_after_graph == [0]
        return

    assert case.response.status_code >= 400 and not case.writer.calls
    if lost_ack in ('selection', 'graph_observation'):
        first.append(PlanSessionCommand.BUILD_SELECTION)
    assert commands == first
    events = case.turn.graph_context_execution.events
    ballot, = [event for event in events if type(event) is t.NativeRetrievalAuthorizedV1]
    assert dispatched.count(ballot.provider_attempt_id) == int(lost_ack != 'sdk_entered')
    observed = [event.outcome for event in events if type(event) is t.ProviderOutcomeEventV1
                and event.provider_attempt_id == ballot.provider_attempt_id]
    assert observed == (['sdk_entered'] if lost_ack == 'sdk_entered' else ['sdk_entered', 'response_received'])
    selections = [event for event in events if type(event) in (t.NativeRetrievalSelectedV1, t.NativeRetrievalSelectedV2)]
    assert len(selections) == int(lost_ack in ('selection', 'graph_observation'))
    assert bool(graph_grants) == (lost_ack == 'graph_observation')
    assert any(isinstance(event, (t.NativePlanStatementReadObservedV1, t.NativePlanAssertionReadObservedV1))
               for event in events) == (lost_ack == 'graph_observation')


@pytest.mark.parametrize('lost_ack', [False, True])
def test_ordinary_graph_checkpoint_survives_lease_renewal(lane, tmp_path, monkeypatch, lost_ack):
    from contextlib import contextmanager

    from application_state.agent_conversation import service as app
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services import agent_turn_trace
    from apps.live_control_server.services.agent_turn_service import _ClaimFence

    traces, observed = [], []
    commit = _ClaimFence._commit
    transaction = app.unit_of_work

    @contextmanager
    def lose_ack(dsn):
        with transaction(dsn) as conn:
            yield conn
        raise ApplicationStateConflictError('Synthetic lost claim renewal acknowledgement')

    def renew_after_observation(fence, method_name, **fields):
        result = commit(fence, method_name, **fields)
        if method_name != 'observe_pending_native_read':
            return result
        with fence.renewer._lock:
            before = fence.turn
            private, _ = fence._checkpoint_handoff.committed
            assert private == before and private is not before
            if lost_ack:
                with monkeypatch.context() as failure:
                    failure.setattr(app, 'unit_of_work', lose_ack)
                    with pytest.raises(ApplicationStateConflictError, match='lost claim renewal') as raised:
                        fence.renewer._renew_locked()
                assert fence.turn is before and fence._checkpoint_handoff.committed is None
            else:
                fence.renewer._renew_locked()
                resumed, _ = fence._checkpoint_handoff.committed
                assert resumed.graph_context_execution is private.graph_context_execution
                assert fence.turn.graph_context_execution is before.graph_context_execution
            stored = fence.service.inspect_turn(world_id=before.world_id, turn_id=before.turn_id)
            assert stored.revision == before.revision + 1
            assert stored.graph_context_execution == before.graph_context_execution
            observed.append(stored.graph_context_execution.events[-1])
            if lost_ack:
                raise raised.value
            assert stored == fence.turn
        return result

    monkeypatch.setattr(_ClaimFence, '_commit', renew_after_observation)
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
        lambda trace: traces.append(agent_turn_trace.retained_trace_payload(trace)))
    case = _fresh_case(lane, tmp_path, monkeypatch, 'deferred_graph_citation', False, False, False,
                       message='Describe A and B.', capture_pending=True)
    observation, = observed
    assert observation in case.turn.graph_context_execution.events
    events = case.turn.graph_context_execution.events
    later_ballots = [event for event in events[observation.sequence + 1:]
                     if type(event) is t.NativeRetrievalAuthorizedV1]
    if lost_ack:
        assert case.response.status_code >= 400 and not later_ballots and not case.writer.calls
        return

    assert case.response.status_code == 200 and later_ballots and case.turn.completion.native_assertion_citations
    trace = next(row for row in traces if (row.get('writer_timing') or {}).get('ready_offset_ms') is not None)
    renewal, = [row for row in trace['app_storage'] if row['operation'] == 'turn_claim_renewal_lock_hold']
    ballot = next(row for row in trace['app_storage'] if row['operation'] == 'authorize_pending_native_retrieval'
                  and row['start_offset_ms'] >= renewal['end_offset_ms'])
    assert all('turn_decode_validation' not in row['metrics'] for row in (renewal, ballot))
    assert all(row['metrics']['commit']['count'] == 1 for row in (renewal, ballot))


def _anchored_proposal(lane, tmp_path, monkeypatch, message, *, dispatch=None):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from apps.live_control_server.services import build_related_pages, native_graph_reads, plan_source_turn

    def forbidden(*args, **kwargs):
        pytest.fail("Anchored proposal attempted a new source or Graph read")

    monkeypatch.setattr(native_corpus_source, "prepare_native_source_context", forbidden)
    monkeypatch.setattr(plan_source_turn, "prepare_native_source_context", forbidden)
    monkeypatch.setattr(native_graph_reads, "prepare_query", forbidden)
    monkeypatch.setattr(build_related_pages, "discover", forbidden)
    monkeypatch.setattr(native_corpus_source, "turn_source_repository", lambda **kwargs: lane.repo)

    def send(client, world, body, decisions):
        body["build_authored_references"] = None
        if dispatch is not None:
            return dispatch(client, world, body, decisions)
        return client.post("/api/live/agent/turn", json=body)

    return _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True, capture_pending=True,
                       requested_work="write_current_page", source_need="anchored", message=message, dispatch=send)


@pytest.mark.parametrize("long_instruction", [False, True])
def test_ordinary_selected_proposal_is_persisted_in_same_conversation(lane, monkeypatch, tmp_path, long_instruction):
    from application_state.build_proposal.service import BuildProposalService

    message = "Add a copper lamp here for review."
    if long_instruction:
        message *= 140
        assert len(message) > 4000
    case = _anchored_proposal(lane, tmp_path, monkeypatch, message)
    assert case.response.status_code == 200, case.response.text
    assert case.turn.assistant_text == t.BUILD_PROPOSAL_READY_TEXT
    assert len(case.writer.calls) == 1
    ballots = [set(json.loads(call.content)["questions"]) for call in case.decisions.calls]
    assert ballots == [{"requested_work", "source_need"}, {"source_need"}]
    completion = case.turn.completion
    assert isinstance(completion, t.BuildAuthoringCompletionV1)
    action, = BuildProposalService().list(case.world, case.turn.conversation_id)
    assert action.action_id == completion.action_id
    assert action.state == "proposed" and not action.inserted_in_draft
    assert action.reservation.instruction == message
    assert action.proposal.assumptions == ["The lamp is invented."]
    assert action.authorization.provider_attempt_id == completion.provider_attempt_id

    root = f"/api/live/agent/worlds/{case.world}"
    url = root + "/conversations/active/messages"
    row, = case.client.get(url, params={"retry_lineage": "true"}).json()["messages"]
    assert row["build_suggestion_id"] == str(action.action_id)
    assert "build_suggestion_id" not in case.client.get(url).json()["messages"][0]
    assert action.proposal.replacement_markdown not in str(row)
    path = root + f"/build-proposals/{action.action_id}"
    params = dict(conversation_id=str(case.turn.conversation_id), turn_id=row["turn_id"], revision=row["revision"],
                  document_id=action.reservation.basis.document_id,
                  pointer_revision=action.reservation.expected_pointer_revision)
    opened = case.client.get(path + "/suggestion", params=params)
    assert opened.status_code == 200, opened.text
    assert opened.headers["cache-control"] == "no-store"
    assert opened.json() == {"review_state": None, "record": action.model_dump(
        mode="json", exclude={"raw_response", "observation"})}
    for change in (dict(conversation_id=str(uuid4())), dict(turn_id=str(uuid4())), dict(revision=row["revision"]+1),
                   dict(document_id="another"), dict(pointer_revision=params["pointer_revision"]+1)):
        denied = case.client.get(path + "/suggestion", params=params | change)
        assert denied.status_code in (404, 409) and "record" not in denied.json()
    assert case.client.get(root + f"/build-proposals/{uuid4()}/suggestion", params=params).status_code == 409
    assert case.client.get(path + "/suggestion", params=params).json()["review_state"] is None
    assert case.client.post(path + "/review", json={"operation":"open","expected_revision":0}).status_code == 200
    assert case.client.get(path + "/suggestion", params=params).json()["review_state"] == "editing"

    # Resuming the same conversation cannot refresh the original page grant.
    from application_state.agent_conversation.service import AgentConversationService
    observer = AgentConversationService()
    observer.new_conversation(t.ConversationCommand(
        world_id=case.world, command_id=uuid4(), expected_pointer_revision=params["pointer_revision"],
        expected_active_conversation_id=case.turn.conversation_id,
    ))
    other = observer.get_world_pointer(case.world)
    observer.reopen_conversation(t.ReopenCommand(
        world_id=case.world, command_id=uuid4(), expected_pointer_revision=other.revision,
        expected_active_conversation_id=other.active_conversation_id, conversation_id=case.turn.conversation_id,
    ))
    resumed = observer.get_world_pointer(case.world)
    assert resumed.active_conversation_id == case.turn.conversation_id and resumed.revision > other.revision
    stale = case.client.get(path + "/suggestion", params=params | {"pointer_revision": resumed.revision})
    assert stale.status_code == 409 and action.proposal.replacement_markdown not in stale.text
    assert len(case.writer.calls) == 1


@pytest.mark.parametrize("recovery_state", ["live", "expired", "interrupted"])
def test_ordinary_retry_recovers_persisted_proposal_without_model_replay(
        lane, monkeypatch, tmp_path, application_state_dsn, recovery_state):
    _forbid_unused_build_assembly(monkeypatch)
    from application_state.build_proposal.service import BuildProposalService

    def recover(client, world, body, decisions):
        from application_state.errors import ApplicationStateConflictError
        import psycopg

        service = AgentConversationService()
        captured = []
        complete = AgentConversationService.complete_pending_native_base_turn

        def crash(owner, result, **fields):
            captured.append((result, fields))
            raise SystemExit("after proposal persistence")

        with monkeypatch.context() as patch:
            patch.setattr(AgentConversationService, "complete_pending_native_base_turn", crash)
            with pytest.raises(SystemExit, match="after proposal persistence"):
                client.post("/api/live/agent/turn", json=body)

        (result, fields), = captured
        prior = service.inspect_turn(world_id=world, turn_id=result.turn_id)
        assert prior.status == "running"
        proposals = BuildProposalService()
        stored, = proposals.list(world, prior.conversation_id)
        assert stored.action_id == result.completion.action_id
        if recovery_state == "expired":
            with psycopg.connect(application_state_dsn) as conn:
                conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 minute' "
                             "WHERE turn_id=%s", (prior.turn_id,))
            with pytest.raises(ApplicationStateConflictError, match="expired"):
                complete(service, result, **fields)
            body["continuation"] = dict(conversation_id=str(prior.conversation_id),
                                        turn_id=str(prior.turn_id), revision=prior.revision)
        elif recovery_state == "interrupted":
            service.fail_turn(t.TurnFailure(world_id=world, conversation_id=prior.conversation_id,
                turn_id=prior.turn_id, expected_revision=prior.revision,
                failure_code="synthetic_transport_interrupt"), interrupted=True)
        count = len(decisions.calls)
        response = client.post("/api/live/agent/turn", json=body)
        assert response.status_code == 200, response.text
        assert response.json()["knowledge_context"]["delivery_replay"] is True
        assert len(decisions.calls) == count
        assert service.inspect_turn(world_id=world, turn_id=prior.turn_id).attempt == prior.attempt
        assert proposals.list(world, prior.conversation_id) == [stored]
        return response

    case = _anchored_proposal(lane, tmp_path, monkeypatch, "Add a copper lamp here for review.", dispatch=recover)
    assert case.turn.assistant_text == t.BUILD_PROPOSAL_READY_TEXT
    assert len(case.writer.calls) == 1


@pytest.mark.parametrize("mutation", ["caret", "instruction"])
def test_changed_selected_instruction_or_capability_refuses_before_writer(lane, monkeypatch, tmp_path, mutation):
    from apps.live_control_server.services.build_jev_harness import BuildJevHarness

    proposal = BuildJevHarness._proposal
    refusals = []

    async def change_selected(self, adapter, driver, **fields):
        assert fields["native_rules"] is not None
        if mutation == "caret":
            cap = adapter.request.build_write_capability
            basis = cap.basis.model_copy(update={"caret": cap.basis.caret + 1})
            update = {"build_write_capability": cap.model_copy(update={"basis": basis})}
        else:
            update = {"message": "A different instruction"}
        adapter.request = adapter.request.model_copy(update=update)
        try:
            return await proposal(self, adapter, driver, **fields)
        except ValueError as exc:
            refusals.append(str(exc))
            raise

    monkeypatch.setattr(BuildJevHarness, "_proposal", change_selected)
    case = _anchored_proposal(lane, tmp_path, monkeypatch, "Add a copper lamp here for review.")
    assert refusals == ["Captured capability or selected tool instruction changed"]
    assert case.response.status_code == 503 and case.turn.completion is None
    ballots = [set(json.loads(call.content)["questions"]) for call in case.decisions.calls]
    assert ballots == [{"requested_work", "source_need"}, {"source_need"}]
    assert not case.writer.calls


def _lose_pi_after_commit(monkeypatch, world, body, lost):
    from application_state.agent_conversation import library
    from apps.live_control_server.services import pi_world_loop as pi

    reply = pi._Worker.reply

    def lose_terminal(worker, result, *args):
        if result == "written":
            assert library.read_turn_status(world, body["turn_id"])["status"] == "completed"
            worker.process.kill()
            worker.process.wait(timeout=3)
            lost.append(worker.sequence)
        return reply(worker, result, *args)
    monkeypatch.setattr(pi._Worker, "reply", lose_terminal)


@pytest.mark.parametrize("proposal", [True, "image"])
def test_build_pi_terminal_loss_replays_the_same_authoring_result(lane, tmp_path, monkeypatch, proposal):
    lost = []

    def send(client, world, body):
        _lose_pi_after_commit(monkeypatch, world, body, lost)
        return client.post("/api/live/agent/turn", json=body)

    # The native case reopens the saved owner record and replays the original
    # request, checking identical completion, no new calls and unchanged text.
    _fresh_case(lane, tmp_path, monkeypatch, None, True, False, proposal, dispatch=send)
    assert len(lost) == 1


@pytest.mark.parametrize("draft", [False, True])
def test_build_pi_loss_after_commit_returns_one_reply(lane, tmp_path, monkeypatch, draft):
    lost = []

    def send(client, world, body, decisions):
        body["build_authored_references"] = None
        _lose_pi_after_commit(monkeypatch, world, body, lost)
        response = client.post("/api/live/agent/turn", json=body)
        assert response.status_code == 200, response.text
        assert len(lost) == 1
        count = len(decisions.calls)
        replay = client.post("/api/live/agent/turn", json=body)
        assert replay.status_code == 200 and replay.json()["knowledge_context"]["delivery_replay"] is True
        assert len(decisions.calls) == count and len(lost) == 1
        return response

    case = _fresh_case(lane, tmp_path, monkeypatch, "anchored_discussion", draft, False, False,
        message="Brainstorm with me from this page alone.", requested_work="discuss",
        source_need="anchored", dispatch=send, capture_pending=True)
    assert len(case.writer.calls) == 1


def test_ordinary_build_reaches_shared_writer_without_an_evidence_ballot(lane, tmp_path, monkeypatch):
    from tests.test_agent_turn_trace import (
        assert_app_base_reply_acceptance, assert_writer_completion_trace, assert_writer_post_app_authorization_trace,
    )
    from tests.test_plan_jev_dispatch import (
        assert_controller_response_trace, assert_controller_sdk_trace, assert_retrieval_driver_entry_trace,
    )
    from apps.live_control_server.services import agent_turn_trace

    logs = []
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
                        lambda trace: logs.append(agent_turn_trace.retained_trace_payload(trace)))
    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False, native_body='direct_support')
    assert case.turn.status == 'completed' and case.turn.completion.native_body_citations
    assert not any(type(event) is t.ProviderAttemptAuthorizedEventV5 and event.context_phase == 'writer_selection'
                   for event in case.turn.graph_context_execution.events)
    trace, = [log for log in logs if log.get('correlation', {}).get('durable_turn_id') == str(case.turn.turn_id)
        and log.get('writer_timing')]
    rows = trace['retrieval_work']
    assert not any(row['operation'].startswith('build_writer_selection_') for row in rows)
    assert_controller_sdk_trace(rows)
    assert_retrieval_driver_entry_trace(rows, next_operation='writer_packet_composition')
    shared_ids = {str(event.provider_attempt_id) for event in case.turn.graph_context_execution.events
                  if event.kind == 'native_retrieval_authorized_v1'}
    assert_controller_response_trace(trace, attempt_ids=shared_ids)
    direct = [row for row in trace['jev_transport'] if row['provider_attempt_id'] not in shared_ids]
    usage = [row for row in trace['app_storage'] if row['operation'] == 'build_controller_usage']
    encodes = [row for row in rows if row['operation'] == 'build_controller_response_serialization']
    captures = [row for row in trace['app_storage'] if row['operation'] == 'build_controller_response_capture']
    for transport, stats, encode, capture in zip(direct, usage, encodes, captures, strict=True):
        assert not any(row['failed'] for row in (stats, encode, capture))
        assert stats['metrics']['sql_select']['count'] > 0
        assert capture['metrics']['sql_select']['count'] > 0
        assert (transport['response_body_offset_ms'] <= transport['sdk_result_offset_ms']
                <= stats['start_offset_ms'] <= stats['end_offset_ms']
                <= encode['start_offset_ms'] <= encode['end_offset_ms']
                <= capture['start_offset_ms'] <= capture['end_offset_ms'])
    admission, = [row for row in rows if row['operation'] == 'turn_admission_receipt_preparation']
    acceptance, = [row for row in trace['app_storage'] if row['operation'] == 'durable_turn_accept']
    assert admission['end_offset_ms'] <= acceptance['start_offset_ms']
    assert acceptance['end_offset_ms'] <= trace['jev_transport'][0]['dispatch_offset_ms']
    previous_end = max(row['sdk_result_offset_ms'] for row in trace['jev_transport'])
    for operation in ('writer_packet_composition', 'writer_client_setup', 'writer_sdk_preparation',
                      'writer_wire_validation', 'writer_pre_app_authorization'):
        interval, = [row for row in rows if row['operation'] == operation]
        assert not interval['failed']
        assert previous_end <= interval['start_offset_ms'] <= interval['end_offset_ms']
        previous_end = interval['end_offset_ms']
    writer_app, = [row for row in trace['app_storage']
                   if row['operation'] in {'authorize_pending_build_writer', 'authorize_native_writer'}]
    assert previous_end <= round(writer_app['start_offset_ms'], 1) <= round(writer_app['end_offset_ms'], 1)
    writer = trace['writer_timing']
    assert writer_app['end_offset_ms'] <= writer['ready_offset_ms'] <= writer['dispatch_offset_ms']
    assert_writer_post_app_authorization_trace(trace)
    assert_writer_completion_trace(trace)
    assert_app_base_reply_acceptance(trace)
    intervals = {row['operation']:row for row in rows}
    for child, parent in [('writer_evidence_frame', 'writer_packet_composition'),
                          ('writer_work_frame', 'writer_packet_composition'),
                          ('writer_output_schema', 'writer_packet_composition'),
                          ('writer_input_accounting', 'writer_pre_app_authorization')]:
        assert intervals[parent]['start_offset_ms'] <= intervals[child]['start_offset_ms']
        assert intervals[child]['end_offset_ms'] <= intervals[parent]['end_offset_ms']
    assert len(case.writer.calls) == 1


def test_pending_build_retains_opening_capture_when_source_scope_transport_times_out(lane, tmp_path, monkeypatch):
    from apps.live_control_server.services import agent_turn_trace

    logs = []
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
                        lambda trace: logs.append(agent_turn_trace.retained_trace_payload(trace)))
    entered = []

    def before_provider(_adapter, provider):
        entered.append(provider)
        if len(entered) == 2:
            raise httpx2.ReadTimeout('synthetic source-scope timeout')

    def send(client, world, body, _decisions):
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
        requested_work='write_current_page', dispatch=send, capture_pending=True, before_provider=before_provider)
    assert case.response.status_code >= 400 and case.turn.status == 'interrupted'
    assert entered == ['typesafe', 'typesafe'] and not case.writer.calls
    trace, = [row for row in logs if row.get('correlation', {}).get('durable_turn_id') == str(case.turn.turn_id)]
    accepted, interrupted = trace['jev_transport']
    assert 'transport_interrupted_offset_ms' in interrupted and 'sdk_result_offset_ms' not in interrupted
    usage, = [row for row in trace['app_storage'] if row['operation'] == 'build_controller_usage']
    capture, = [row for row in trace['app_storage'] if row['operation'] == 'build_controller_response_capture']
    opening, = [row for row in trace['app_storage'] if row['operation'] == 'record_pending_build_opening_intent']
    assert (accepted['sdk_result_offset_ms'] <= usage['start_offset_ms'] <= usage['end_offset_ms']
            <= capture['start_offset_ms'] <= capture['end_offset_ms'] <= opening['start_offset_ms']
            <= opening['end_offset_ms'] <= interrupted['dispatch_offset_ms'])


@pytest.mark.parametrize("interrupt_after,finish_after_reads", [
    (None, False), (None, True), ("grant", True), ("observation", True), ("ballot_response", True),
    ("writer_authorization", True), ("writer_authorization_ack", True), ("source_grant_rollback", True),
    ("source_grant_ack", True), ("writer_checkpoint", True),
    ("source_preparation_checkpoint", True), ("source_preparation_callback", True),
    ("rules_open_ack", True), ("catalog_checkpoint", True), ("catalog_callback", True), ("work_ack", True),
])
def test_pending_build_checkpoints_native_sources_and_settles_before_writer(
        lane, tmp_path, monkeypatch, application_state_dsn, interrupt_after, finish_after_reads):
    from contextvars import ContextVar

    import psycopg
    from application_state.agent_conversation import build_pending_native, repository
    from application_state.agent_conversation.build_source_free import BuildAppPageCatalogObservedV1
    from application_state.agent_conversation.native_execution import NativeBuildSourceSettledV1
    from application_state.agent_conversation.native_corpus import acquired_body_reads
    from application_state.agent_conversation.native_retrieval import NativeReadBatchConcludedV1
    from application_state.errors import ApplicationStateConflictError, ApplicationStateIntegrityError
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from apps.live_control_server.services import agent_turn_trace, plan_source_turn
    from apps.live_control_server.services.build_pending_source import PendingBuildSourcePreparation
    from tests.test_agent_turn_trace import assert_direct_source_app_timing
    from tests.test_plan_jev_dispatch import assert_retrieval_driver_entry_trace

    logs = []
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log',
                        lambda trace: logs.append(agent_turn_trace.retained_trace_payload(trace)))
    locked_admissions, locked_source_observations = [], []
    projecting = ContextVar("source_navigation_projection", default=False)
    native_owner = build_pending_native.pending_native_owner

    def compare_locked_ballot_binding(turn, *, reuse_locked_turn=False, allow_saved_page_ballot=False):
        binding = native_owner(turn, reuse_locked_turn=reuse_locked_turn,
                               allow_saved_page_ballot=allow_saved_page_ballot)
        if reuse_locked_turn and not projecting.get():
            assert binding[0] is turn.graph_context_receipt
            assert binding[1] is turn.graph_context_execution
            assert binding == native_owner(turn, allow_saved_page_ballot=allow_saved_page_ballot)
            if type(turn.graph_context_execution.events[-1]) is t.NativeDirectSourceAuthorizedV1:
                locked_source_observations.append(turn.revision)
            else:
                locked_admissions.append(turn.revision)
        return binding

    monkeypatch.setattr(build_pending_native, 'pending_native_owner', compare_locked_ballot_binding)
    monkeypatch.setattr(native_corpus_source, "turn_source_repository", lambda **kwargs: lane.repo)
    monkeypatch.setattr(plan_source_turn, "turn_source_repository", lambda **kwargs: lane.repo)
    adapters, physical_reads = [], []
    reader = native_corpus_source.DirectNativeSourceBatch.read
    offer_checks_before_read = []
    from apps.live_control_server.services import corpus_source_navigation

    project = corpus_source_navigation._navigation_view
    projections = []

    def track_projection(turn, *, fence=None):
        active = projecting.set(True)
        try:
            view = project(turn, fence=fence)
        finally:
            projecting.reset(active)
        projections.append(view)
        return view

    monkeypatch.setattr(corpus_source_navigation, '_navigation_view', track_projection)
    if interrupt_after is None and finish_after_reads:
        from apps.live_control_server.services.plan_jev_driver import PlanJevDriver

        pass_arguments = PlanJevDriver._advance_settled_build
        offered = corpus_source_navigation.NativeBodyNavigation.offered
        discover = corpus_source_navigation.NativeBodyNavigation.discover_initial
        initial_views = []

        def check_discovery_entry(navigation):
            initial_views.append(tuple(projections))
            return discover(navigation)

        monkeypatch.setattr(corpus_source_navigation.NativeBodyNavigation, "discover_initial", check_discovery_entry)

        def retain_first_projection(driver, previous, *, source_view=None):
            before = len(projections)
            result = pass_arguments(driver, previous, source_view=source_view)
            if previous is None:
                assert source_view is not None
                assert source_view is projections[before - 1]
                assert source_view.admitted_execution is source_view.turn.graph_context_execution
                # Initial discovery now commits a grant and observation before
                # the ballot. Check preflight reuse up to discovery, then
                # require the new projection to own the updated turn.
                assert initial_views == [tuple(projections[:before])]
                assert projections[-1].turn is driver.adapter.fence.turn
                assert projections[-1].turn.revision > source_view.turn.revision
            return result

        monkeypatch.setattr(PlanJevDriver, '_advance_settled_build', retain_first_projection)

        def track_selected_offer(navigation, **kwargs):
            events = navigation.adapter.fence.turn.graph_context_execution.events
            selection = next((event for event in reversed(events)
                              if event.kind == "native_retrieval_selected_v2"), None)
            if selection is not None and selection.operation == "select_candidates" and not physical_reads:
                offer_checks_before_read.append(selection.event_id)
            return offered(navigation, **kwargs)

        monkeypatch.setattr(corpus_source_navigation.NativeBodyNavigation, "offered", track_selected_offer)

    def read_without_app_lock(*args, **kwargs):
        claim = adapters[-1].fence.renewer._claim
        with psycopg.connect(application_state_dsn) as independent:
            assert independent.execute(
                "SELECT turn_id FROM agent.turn WHERE world_id=%s AND turn_id=%s FOR UPDATE NOWAIT",
                (claim.world_id, claim.turn_id),
            ).fetchone() == (claim.turn_id,)
        physical_reads.append(claim.turn_id)
        return reader(*args, **kwargs)

    monkeypatch.setattr(native_corpus_source.DirectNativeSourceBatch, "read", read_without_app_lock)
    from application_state.agent_conversation import native_execution, native_plan_statements

    validate_suffix = native_execution._append_owned_native_events
    compared_suffixes = []

    def compare_with_original_codec(turn, events):
        graph_folds = []
        fold = native_plan_statements.validate_selected_record_events

        def record_fold(query, execution):
            graph_folds.append(True)
            return fold(query, execution)

        with monkeypatch.context() as patch:
            patch.setattr(native_plan_statements, "validate_selected_record_events", record_fold)
            candidate = validate_suffix(turn, events)
        source_only = all(event.kind.startswith(
            ("native_direct_source_", "native_body_search_", "native_body_read_")) for event in events)
        if source_only:
            assert graph_folds == []
        prior = turn.graph_context_execution
        assert all(a is b for a, b in zip(prior.events, candidate.events))
        assert candidate.events[len(prior.events):] == list(events)
        complete = type(prior).model_validate_json(candidate.model_dump_json(by_alias=True))
        assert native_execution.validate_context_binding(turn.graph_context_receipt, complete) == candidate
        changed = events[0].model_copy(update={"sequence": len(prior.events) - 1})
        with pytest.raises(ValueError):
            validate_suffix(turn, (changed, *events[1:]))
        compared_suffixes.extend(event.kind for event in events)
        return candidate

    monkeypatch.setattr(native_execution, "_append_owned_native_events", compare_with_original_codec)

    appended = []
    guarded_selections, guarded_sources, guarded_dispatch = [], [], []
    refused_writer_prefixes = []
    guarded_app_catalogs = []
    guarded_source_preparations = []
    work_prefix = None
    preparation_prefix = None
    guard_checkpoint = repository.guard_retrieval_checkpoint
    observe_catalog = AgentConversationService.observe_pending_build_app_catalog
    record_work = AgentConversationService.record_build_requested_work_resolution

    def retain_work_checkpoint(service, *args, **kwargs):
        nonlocal work_prefix
        exposed, fresh = record_work(service, *args, **kwargs)
        work_prefix, _ = kwargs['checkpoint_handoff'].committed
        assert fresh and exposed == work_prefix and exposed is not work_prefix
        event = exposed.graph_context_execution.events[-1]
        assert type(event) is t.BuildRequestedWorkResolutionV1
        assert event is not work_prefix.graph_context_execution.events[-1]
        assert all(a is b for a, b in zip(exposed.graph_context_execution.events[:-1],
                                         kwargs['runtime_view'].graph_context_execution.events, strict=True))
        return exposed, fresh

    monkeypatch.setattr(AgentConversationService, "record_build_requested_work_resolution", retain_work_checkpoint)

    if interrupt_after == "work_ack":
        from contextlib import contextmanager
        from application_state.agent_conversation import service as conversation_service

        original_transaction = conversation_service._execution_append_transaction
        append_checkpoint = repository.append_retrieval_checkpoint_with_image
        staged = []

        def stage_work_append(conn, turn, execution, **kwargs):
            result = append_checkpoint(conn, turn, execution, **kwargs)
            if type(execution.events[-1]) is t.BuildRequestedWorkResolutionV1 and kwargs.get('guarded_image') is not None:
                staged.append((conn, result[0]))
            return result

        @contextmanager
        def lose_work_ack(*args, **kwargs):
            with original_transaction(*args, **kwargs) as conn:
                yield conn
            if staged and staged[-1][0] is conn:
                raise ApplicationStateConflictError('Lost work resolution acknowledgement')

        def check_work_ack(service, *args, **kwargs):
            with pytest.raises(ApplicationStateConflictError, match='Lost work resolution acknowledgement'):
                record_work(service, *args, **kwargs)
            assert kwargs['checkpoint_handoff'].committed is None
            _, saved = staged[-1]
            with psycopg.connect(application_state_dsn) as conn:
                assert repository.get_turn(conn, saved.world_id, saved.turn_id) == saved
            raise ApplicationStateConflictError('Lost work resolution acknowledgement')

        monkeypatch.setattr(repository, 'append_retrieval_checkpoint_with_image', stage_work_append)
        monkeypatch.setattr(conversation_service, '_execution_append_transaction', lose_work_ack)
        monkeypatch.setattr(AgentConversationService, 'record_build_requested_work_resolution', check_work_ack)

    def retain_catalog_checkpoint(service, *args, **kwargs):
        nonlocal preparation_prefix
        if interrupt_after == "catalog_callback":
            discover = kwargs['discover_pages']

            def change_discovery_view(turn):
                assert turn is kwargs['runtime_view']
                pages = discover(turn)
                turn.user_text = 'Changed by App discovery'
                return pages

            kwargs['discover_pages'] = change_discovery_view
        try:
            exposed, fresh = observe_catalog(service, *args, **kwargs)
        except (ApplicationStateConflictError, ApplicationStateIntegrityError):
            assert kwargs['checkpoint_handoff'].committed is None
            raise
        preparation_prefix, _ = kwargs['checkpoint_handoff'].committed
        assert fresh and exposed == preparation_prefix and exposed is not preparation_prefix
        assert type(exposed.graph_context_execution.events[-1]) is BuildAppPageCatalogObservedV1
        assert exposed.graph_context_execution.events[-1] is not preparation_prefix.graph_context_execution.events[-1]
        assert all(a is b for a, b in zip(exposed.graph_context_execution.events[:-1],
                                         kwargs['runtime_view'].graph_context_execution.events, strict=True))
        return exposed, fresh

    monkeypatch.setattr(AgentConversationService, "observe_pending_build_app_catalog", retain_catalog_checkpoint)
    capture_rules = repository.capture_retrieval_checkpoint_after_rules_open

    if interrupt_after in {None, "rules_open_ack"}:
        from contextlib import contextmanager
        from application_state.agent_conversation import service as conversation_service

        reopened = []
        original_uow = conversation_service._execution_append_transaction
        original_begin_rules = AgentConversationService.begin_pending_rules_execution

        def compare_rules_checkpoint(conn, turn, checkpoint, opened):
            if interrupt_after is None:
                with conn.transaction(force_rollback=True):
                    assert conn.execute("UPDATE agent.plan_execution_checkpoint SET event_count=event_count "
                        "WHERE turn_id=%s", (turn.turn_id,)).rowcount == 1
                    with pytest.raises(ApplicationStateIntegrityError, match="changed its guarded retrieval prefix"):
                        capture_rules(conn, turn, checkpoint, opened)
            refreshed = capture_rules(conn, turn, checkpoint, opened)
            reopened.append((conn, turn.turn_id, opened))
            return refreshed

        @contextmanager
        def lose_rules_ack(*args, **kwargs):
            before = len(reopened)
            with original_uow(*args, **kwargs) as conn:
                yield conn
            if len(reopened) > before and reopened[-1][0] is conn:
                raise RuntimeError("lost Rules open acknowledgement")

        def check_rules_ack(service, scope, **kwargs):
            with pytest.raises(RuntimeError, match="lost Rules open acknowledgement"):
                original_begin_rules(service, scope, **kwargs)
            assert kwargs["checkpoint_handoff"].committed is None
            _, turn_id, opened = reopened[-1]
            with psycopg.connect(application_state_dsn) as conn:
                stored = conn.execute("SELECT revision, payload FROM agent.turn_rules_execution "
                    "WHERE turn_id=%s AND product_attempt=%s", (turn_id, scope.product_attempt)).fetchone()
            assert stored == (opened.revision, opened.execution.model_dump(mode="json", by_alias=True))
            recovered = original_begin_rules(service, scope.model_copy(update={"execution_id": uuid4()}), **kwargs)
            assert recovered == opened and kwargs["checkpoint_handoff"].committed is None
            raise ApplicationStateConflictError("Rules open acknowledgement was lost")

        def check_guarded_rules_reopen(service, scope, **kwargs):
            opened = original_begin_rules(service, scope, **kwargs)
            handoff = kwargs["checkpoint_handoff"]
            before = handoff.committed
            assert before is not None and before[1].storage[2] is not None
            recovered = original_begin_rules(service, scope.model_copy(update={"execution_id": uuid4()}), **kwargs)
            assert recovered == opened and handoff.committed == before
            return recovered

        monkeypatch.setattr(repository, "capture_retrieval_checkpoint_after_rules_open", compare_rules_checkpoint)
        if interrupt_after == "rules_open_ack":
            monkeypatch.setattr(conversation_service, "_execution_append_transaction", lose_rules_ack)
            monkeypatch.setattr(AgentConversationService, "begin_pending_rules_execution", check_rules_ack)
        else:
            monkeypatch.setattr(AgentConversationService, "begin_pending_rules_execution", check_guarded_rules_reopen)
    if interrupt_after == "source_preparation_callback":
        authorize_preparation = PendingBuildSourcePreparation._authorize

        def change_host_view(owner, conn, turn, prepared):
            allowed = authorize_preparation(owner, conn, turn, prepared)
            if prepared is not None:
                assert turn is not preparation_prefix and turn == preparation_prefix
                turn.user_text = "Changed by the host callback"
            return allowed

        monkeypatch.setattr(PendingBuildSourcePreparation, "_authorize", change_host_view)

    def track_guard(conn, turn, checkpoint):
        if turn.provenance.surface_id == "build":
            events = turn.graph_context_execution.events
            if not events:  # The opening authorization guards the empty prefix.
                return guard_checkpoint(conn, turn, checkpoint)
            last = events[-1]
            if turn is work_prefix:
                guarded_app_catalogs.append(turn.turn_id)
                if interrupt_after == "catalog_checkpoint" and len(guarded_app_catalogs) == 2:
                    with conn.transaction(force_rollback=True):
                        assert conn.execute("UPDATE agent.plan_execution_checkpoint SET event_count=event_count "
                            "WHERE turn_id=%s", (turn.turn_id,)).rowcount == 1
                        return guard_checkpoint(conn, turn, checkpoint)
            if turn is preparation_prefix:
                guarded_source_preparations.append(turn.turn_id)
                if interrupt_after == "source_preparation_checkpoint" and len(guarded_source_preparations) == 2:
                    with conn.transaction(force_rollback=True):
                        assert conn.execute(
                            "UPDATE agent.plan_execution_checkpoint SET event_count=event_count "
                            "WHERE turn_id=%s", (turn.turn_id,),
                        ).rowcount == 1
                        return guard_checkpoint(conn, turn, checkpoint)
            if interrupt_after == "writer_checkpoint" and type(last) is NativeReadBatchConcludedV1:
                refused_writer_prefixes.append(last.event_id)
                with conn.transaction(force_rollback=True):
                    assert conn.execute(
                        "UPDATE agent.plan_execution_checkpoint SET event_count=event_count+1 WHERE turn_id=%s",
                        (turn.turn_id,),
                    ).rowcount == 1
                    return guard_checkpoint(conn, turn, checkpoint)
            if type(last) is t.NativeDirectSourceAuthorizedV1:
                guarded = guarded_sources
            elif (type(last) is t.ProviderOutcomeEventV1 and last.outcome == 'response_received'
                    and type(events[-3]) is t.NativeRetrievalAuthorizedV1):
                guarded = guarded_selections
            else:
                guarded = guarded_dispatch
            if not guarded and interrupt_after is None:
                with conn.transaction(force_rollback=True):
                    conn.execute("UPDATE agent.turn SET request_fingerprint=repeat('a',64) WHERE turn_id=%s",
                                 (turn.turn_id,))
                    with pytest.raises(ApplicationStateIntegrityError, match="current locked storage"):
                        guard_checkpoint(conn, turn, checkpoint)
                with conn.transaction(force_rollback=True):
                    conn.execute("UPDATE agent.plan_execution_checkpoint SET event_count=event_count+1 WHERE turn_id=%s",
                                 (turn.turn_id,))
                    with pytest.raises(ApplicationStateIntegrityError, match="current event checkpoint"):
                        guard_checkpoint(conn, turn, checkpoint)
                with conn.transaction(force_rollback=True):
                    conn.execute("UPDATE agent.plan_execution_checkpoint SET event_count=event_count WHERE turn_id=%s",
                                 (turn.turn_id,))
                    with pytest.raises(ApplicationStateIntegrityError, match="current event checkpoint"):
                        guard_checkpoint(conn, turn, checkpoint)
                with conn.transaction(force_rollback=True):
                    sequence = len(turn.graph_context_execution.events) + 1
                    conn.execute(
                        "INSERT INTO agent.plan_execution_event(turn_id,sequence,payload) "
                        "VALUES (%s,%s,jsonb_build_object('sequence',%s::integer))",
                        (turn.turn_id, sequence, sequence),
                    )
                    with pytest.raises(ApplicationStateIntegrityError, match="current event checkpoint"):
                        guard_checkpoint(conn, turn, checkpoint)
            guarded.append(last)
        return guard_checkpoint(conn, turn, checkpoint)

    monkeypatch.setattr(repository, "guard_retrieval_checkpoint", track_guard)
    append = repository._append_plan_session_events

    def record(conn, **kwargs):
        checkpoint = append(conn, **kwargs)
        if checkpoint is not None:
            assert dict(checkpoint.storage[0])["graph_context_execution"] == dict(kwargs["before"][0])["graph_context_execution"]
            appended.extend(event.kind for event in kwargs["execution"].events[kwargs["prior_count"]:])
        return checkpoint

    monkeypatch.setattr(repository, "_append_plan_session_events", record)

    inline_writer_events = []
    settle_writer = repository._persist_plan_writer_frontier

    def compare_writer_settlement(conn, turn, execution, image, *, guarded_checkpoint=None):
        nonlocal acknowledged_connection
        # Exercise the old full-write storage path with the same validated
        # writer event and exact prepared request identity in a rollback scope.
        from contextvars import Context

        def compare_inline():
            with conn.transaction(force_rollback=True):
                row = {"world_id": turn.world_id, "turn_id": turn.turn_id,
                       "revision": turn.revision, "attempt": turn.attempt}
                repository._settle_plan_checkpoint(
                    conn, row, prior_revision=turn.revision, prior_attempt=turn.attempt,
                )
                return repository.update_graph_execution(
                    conn, world_id=turn.world_id, turn_id=turn.turn_id,
                    expected_revision=turn.revision, execution=execution,
                )

        # Keep the deliberately expensive reference decode out of the
        # measured production operation.
        inline = Context().run(compare_inline)
        assert guarded_checkpoint is not None and guarded_checkpoint.marker_version is not None
        with monkeypatch.context() as patch:
            def reject_full_dump(*args, **kwargs):
                pytest.fail("Writer settlement serialized the committed execution again")

            patch.setattr(type(execution), "model_dump", reject_full_dump)
            if interrupt_after is None:
                with conn.transaction(force_rollback=True):
                    assert conn.execute(
                        "UPDATE agent.plan_execution_checkpoint SET event_count=event_count "
                        "WHERE turn_id=%s", (turn.turn_id,),
                    ).rowcount == 1
                    assert settle_writer(conn, turn, execution, image,
                                         guarded_checkpoint=guarded_checkpoint) is None
            settled = settle_writer(conn, turn, execution, image, guarded_checkpoint=guarded_checkpoint)
        assert inline.graph_context_execution == settled.graph_context_execution
        # Writer authorization settles the checkpoint directly, outside
        # _append_plan_session_events.
        appended.append(settled.graph_context_execution.events[-1].kind)
        inline_writer_events.append(inline.graph_context_execution.events[-1])
        if interrupt_after in {"writer_authorization", "writer_authorization_ack"}:
            staged_handoffs.append(inline_writer_events[-1].event_id)
            if interrupt_after == "writer_authorization":
                raise ApplicationStateConflictError("Injected rollback after staging writer authorization")
            acknowledged_connection = conn
        return settled

    monkeypatch.setattr(repository, "_persist_plan_writer_frontier", compare_writer_settlement)

    committed, staged_handoffs = [], []
    if interrupt_after in {
        "ballot_response", "writer_authorization", "writer_authorization_ack", "source_grant_rollback", "source_grant_ack",
    }:
        append_suffix = AgentConversationService._append_pending_retrieval_suffix
        interrupt_type = {
            "ballot_response": t.ProviderOutcomeEventV1,
            "source_grant_rollback": t.NativeDirectSourceAuthorizedV1,
            "source_grant_ack": t.NativeDirectSourceAuthorizedV1,
        }.get(interrupt_after)
        lose_commit_ack = interrupt_after.endswith("_ack")
        acknowledged_connection = None

        def interrupt_staging(service, conn, turn, events, **kwargs):
            nonlocal acknowledged_connection
            result = append_suffix(service, conn, turn, events, **kwargs)
            if kwargs.get("retain_checkpoint") and type(events[0]) is interrupt_type:
                saved, _, (owned, _) = result
                assert owned == saved and owned.graph_context_execution is not saved.graph_context_execution
                staged_handoffs.append(events[0].event_id)
                if lose_commit_ack:
                    acknowledged_connection = conn
                else:
                    raise ApplicationStateConflictError("Injected rollback after staging a checkpoint handoff")
            return result

        monkeypatch.setattr(AgentConversationService, "_append_pending_retrieval_suffix", interrupt_staging)
        if interrupt_after == "ballot_response":
            from application_state.agent_conversation.native_plan_session import _SessionAdmission

            append_ballot = _SessionAdmission._append_pending_retrieval_suffix

            def interrupt_ballot(service, conn, turn, events, **kwargs):
                result = append_ballot(service, conn, turn, events, **kwargs)
                if type(events[0]) is t.ProviderOutcomeEventV1 and events[0].outcome == 'response_received':
                    staged_handoffs.append(events[0].event_id)
                    raise ApplicationStateConflictError("Injected rollback after staging the ballot outcome")
                return result

            monkeypatch.setattr(_SessionAdmission, "_append_pending_retrieval_suffix", interrupt_ballot)
        if lose_commit_ack:
            from contextlib import contextmanager
            from application_state.agent_conversation import service as service_module

            original_uow = service_module._execution_append_transaction

            @contextmanager
            def lose_ack(*args, **kwargs):
                with original_uow(*args, **kwargs) as conn:
                    yield conn
                if conn is acknowledged_connection:
                    raise ApplicationStateConflictError("Injected lost acknowledgement after checkpoint commit")

            monkeypatch.setattr(service_module, "_execution_append_transaction", lose_ack)
    elif interrupt_after in {"grant", "observation"}:
        original = AgentConversationService._pending_native_read_operation
        producers = {
            "grant": {"authorize_body_reads_locked", "authorize_direct_sources_locked"},
            "observation": {"observe_body_reads_locked", "observe_direct_sources_locked"},
        }[interrupt_after]

        def interrupt(service, *args, producer, **kwargs):
            turn, fresh = original(service, *args, producer=producer, **kwargs)
            if producer.__name__ not in producers:
                return turn, fresh
            assert fresh and not committed
            with psycopg.connect(application_state_dsn) as conn:
                recovered = repository.get_turn(conn, turn.world_id, turn.turn_id)
                assert recovered.graph_context_execution == turn.graph_context_execution
                assert conn.execute(
                    "SELECT count(*) FROM agent.plan_execution_checkpoint WHERE turn_id=%s", (turn.turn_id,),
                ).fetchone() == (1,)
            retry_service = AgentConversationService()
            replay_fields = dict(kwargs)
            reads_before_replay = len(physical_reads)
            with pytest.raises(ApplicationStateConflictError):
                original(retry_service, *args, producer=producer, **replay_fields)
            replay_fields["expected_revision"] = recovered.revision
            replayed, appended = original(retry_service, *args, producer=producer, **replay_fields)
            assert not appended
            assert replayed.revision == recovered.revision
            assert len(physical_reads) == reads_before_replay
            assert replayed.graph_context_execution == recovered.graph_context_execution
            committed.append(replayed.graph_context_execution.events)
            raise ApplicationStateConflictError("Injected worker stop after durable source commit")

        monkeypatch.setattr(AgentConversationService, "_pending_native_read_operation", interrupt)

    def send(client, world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    def before_provider(adapter, provider):
        if not adapters:
            assert provider == "typesafe"
            turn = adapter.fence.turn
            with psycopg.connect(application_state_dsn) as conn:
                marker = conn.execute(
                    "SELECT base_count, event_count FROM agent.plan_execution_checkpoint WHERE turn_id=%s",
                    (turn.turn_id,),
                ).fetchone()
                assert marker is not None
                base_count, event_count = marker
                assert event_count == len(turn.graph_context_execution.events)
                opening, entered = turn.graph_context_execution.events[base_count:]
                assert opening.context_phase == "select" and entered.outcome == "sdk_entered"
                assert opening.provider_attempt_id == entered.provider_attempt_id
                assert repository.get_turn(conn, turn.world_id, turn.turn_id) == turn
        adapters.append(adapter)

    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
        native_body="direct_support", dispatch=send, capture_pending=True, finish_after_reads=finish_after_reads,
        direct_source="full-document", before_provider=before_provider)
    monkeypatch.setattr(native_corpus_source.DirectNativeSourceBatch, "read", reader)
    if interrupt_after == "work_ack":
        assert len(staged) == 1 and not guarded_app_catalogs
        assert case.response.status_code >= 400 and not case.writer.calls and not physical_reads
        assert sum(type(e) is t.BuildRequestedWorkResolutionV1 for e in case.turn.graph_context_execution.events) == 1
        assert not any(type(e) is BuildAppPageCatalogObservedV1 for e in case.turn.graph_context_execution.events)
        return
    if interrupt_after in {"catalog_checkpoint", "catalog_callback"}:
        assert guarded_app_catalogs == [case.turn.turn_id] * (2 if interrupt_after == "catalog_checkpoint" else 1)
        assert guarded_source_preparations == []
        assert case.response.status_code >= 400 and not case.writer.calls and not physical_reads
        assert not any(type(e) in (BuildAppPageCatalogObservedV1, NativeBuildSourceSettledV1)
                       for e in case.turn.graph_context_execution.events)
        return
    if interrupt_after == "rules_open_ack":
        assert len(reopened) == 1
        assert case.response.status_code >= 400 and not case.writer.calls and not physical_reads
        assert all("operation" not in json.loads(call.content)["questions"] for call in case.decisions.calls)
        return
    if interrupt_after in {"source_preparation_checkpoint", "source_preparation_callback"}:
        assert guarded_app_catalogs == [case.turn.turn_id] * 2
        assert guarded_source_preparations == [case.turn.turn_id] * 2
        assert case.response.status_code >= 400 and not case.writer.calls and not physical_reads
        assert all("operation" not in json.loads(call.content)["questions"] for call in case.decisions.calls)
        assert not any(type(e) is NativeBuildSourceSettledV1 for e in case.turn.graph_context_execution.events)
        return
    if interrupt_after == "writer_checkpoint":
        assert case.response.status_code >= 400 and not case.writer.calls
        conclusion, = refused_writer_prefixes
        assert any(e.event_id == conclusion for e in case.turn.graph_context_execution.events)
        assert not inline_writer_events
        return
    if interrupt_after in {
        "ballot_response", "writer_authorization", "writer_authorization_ack", "source_grant_rollback", "source_grant_ack",
    }:
        assert case.response.status_code >= 400, case.response.text
        staged, = staged_handoffs
        if interrupt_after == "ballot_response":
            assert not guarded_selections and not physical_reads
        elif interrupt_after.startswith("source_grant_"):
            assert guarded_selections and not guarded_sources and not physical_reads
        else:
            assert guarded_selections and guarded_sources and physical_reads
        assert all(adapter.fence._checkpoint_handoff.committed is None for adapter in adapters)
        assert sum(event.event_id == staged for event in case.turn.graph_context_execution.events) == int(lose_commit_ack)
        assert not case.writer.calls
        return
    if interrupt_after is not None:
        assert bool(physical_reads) == (interrupt_after == "observation")
        assert case.response.status_code >= 400, case.response.text
        events, = committed
        assert compared_suffixes[-1].endswith(
            ("_authorized_v1",) if interrupt_after == "grant" else ("_observed_v1",))
        assert tuple(case.turn.graph_context_execution.events[:len(events)]) == tuple(events)
        assert len({event.event_id for event in events}) == len(events)
        assert not case.writer.calls
        halted = case.turn
        if halted.status == "running":
            halted = AgentConversationService().fail_turn(t.TurnFailure(
                world_id=halted.world_id, conversation_id=halted.conversation_id,
                turn_id=halted.turn_id, expected_revision=halted.revision,
                failure_code="synthetic_checkpoint_interrupt",
            ), interrupted=True)
        assert halted.status in {"failed", "interrupted"}
        assert tuple(halted.graph_context_execution.events[:len(events)]) == tuple(events)
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute(
                "SELECT count(*) FROM agent.plan_execution_checkpoint WHERE turn_id=%s", (halted.turn_id,),
            ).fetchone() == (0,)
        return
    assert case.response.status_code == 200, case.response.text
    trace, = [row for row in logs if row.get('jev_transport')]
    assert_direct_source_app_timing(trace, pending_build=True)
    admission_operations = {
        'authorize_pending_native_retrieval', 'record_pending_native_selection', 'authorize_native_direct_sources',
        "conclude_native_read_batch", "authorize_initial_native_source_search", "observe_native_body_search",
    }
    assert len(locked_admissions) == sum(row['operation'] in admission_operations for row in trace['app_storage'])
    assert locked_admissions
    rows = trace['retrieval_work']
    selections = [row for row in trace['app_storage'] if row['operation'] == 'record_pending_native_selection']
    assert len(guarded_selections) == len(selections)
    assert all(event.outcome == "response_received" for event in guarded_selections)
    storage = trace['app_storage']
    [app_catalog] = [row for row in storage if row['operation'] == 'observe_pending_build_app_catalog']
    assert 'turn_decode_validation' not in app_catalog['metrics']
    assert app_catalog['metrics']['execution_validation']['count'] == 1
    [prepared_source] = [row for row in storage if row['operation'] == 'settle_pending_build_source']
    assert 'turn_decode_validation' not in prepared_source['metrics']
    [opened_rules] = [row for row in storage if row['operation'] == 'begin_pending_rules_execution']
    assert 'connection' not in opened_rules['metrics']
    assert opened_rules['metrics']['commit']['count'] == 2  # Open and deliberate recovery above.
    first_ballot = next(row for row in storage if row['operation'] == 'authorize_pending_native_retrieval')
    assert all('turn_decode_validation' not in row['metrics'] for row in (opened_rules, first_ballot))
    assert guarded_app_catalogs == [case.turn.turn_id] * 2
    assert guarded_source_preparations == [case.turn.turn_id] * 2
    writer_start, = [i for i, row in enumerate(storage) if row['operation'] == 'authorize_pending_build_writer']
    [entry] = [row for row in storage[writer_start+1:] if row['operation'] == 'record_pending_build_writer_lifecycle']
    assert storage[writer_start]['end_offset_ms'] <= entry['start_offset_ms']
    assert storage[writer_start]['metrics']['commit']['count'] == entry['metrics']['commit']['count'] == 1
    assert all('connection' not in row['metrics'] for row in (storage[writer_start], entry))
    assert 'turn_decode_validation' not in storage[writer_start]['metrics']
    for method in ('enter_pending_app_page_sdk', 'record_pending_app_controller_outcome'):
        ballot_rows = [row for row in storage[:writer_start] if row['operation'] == method]
        assert sum('turn_decode_validation' not in row['metrics'] for row in ballot_rows) == len(selections) + 1
    for method in ('record_pending_build_opening_intent', 'record_build_requested_work_resolution'):
        [step] = [row for row in storage[:writer_start] if row['operation'] == method]
        assert 'turn_decode_validation' not in step['metrics']
        assert step['metrics']['commit']['count'] == 1
    assert len(guarded_sources) == len(locked_source_observations) == 1
    [direct_observation] = [row for row in trace['app_storage'] if row['operation'] == 'observe_native_direct_sources']
    assert 'turn_decode_validation' not in direct_observation['metrics']
    assert all('turn_decode_validation' not in row['metrics'] for row in selections)
    post_append = [row for row in rows if row['operation'] == 'controller_selection_post_append']
    usage = [row for row in rows if row['operation'] == 'controller_usage_capture']
    completions = [row for row in rows if row['operation'] == 'retrieval_round_completion']
    next_passes = [row for row in rows if row['operation'] == 'settled_retrieval_pass'][1:]
    assert selections
    for selection, post, capture, completion, next_pass in zip(
            selections, post_append, usage, completions, next_passes, strict=True):
        assert not any(row['failed'] for row in (post, capture, completion))
        assert (selection['end_offset_ms'] <= post['start_offset_ms'] <= post['end_offset_ms']
                <= capture['start_offset_ms'] <= capture['end_offset_ms']
                <= completion['start_offset_ms'] <= completion['end_offset_ms'] <= next_pass['start_offset_ms'])
    preflight = assert_retrieval_driver_entry_trace(rows, next_operation='settled_retrieval_pass')
    snapshot, = [row for row in rows if row['operation'] == 'retrieval_pending_owner_snapshot']
    validated, = [row for row in rows if row['operation'] == 'retrieval_pending_owner_validation']
    assert not snapshot['failed'] and not validated['failed']
    assert (preflight['start_offset_ms'] <= snapshot['start_offset_ms'] <= snapshot['end_offset_ms']
            <= validated['start_offset_ms'] <= validated['end_offset_ms'] <= preflight['end_offset_ms'])
    assert acquired_body_reads(case.turn.graph_context_execution)
    assert physical_reads and set(physical_reads) == {case.turn.turn_id}
    events = case.turn.graph_context_execution.events
    conclusions = [event for event in events if event.kind == "native_read_batch_concluded_v1"]
    settlements = [row for row in trace['app_storage'] if row['operation'] == 'conclude_native_read_batch']
    snapshots = [row for row in rows if row['operation'] == 'native_batch_closure_snapshot']
    proofs = [row for row in rows if row['operation'] == 'native_batch_closure_proof']
    assert proofs
    for snapshot, proof in zip(snapshots, proofs, strict=True):
        assert not snapshot['failed'] and not proof['failed']
        assert snapshot['end_offset_ms'] <= proof['start_offset_ms'] <= proof['end_offset_ms']
    last_selection = next(event for event in reversed(events) if event.kind == "native_retrieval_selected_v2")
    if finish_after_reads:
        settlement, = settlements
        assert 'turn_decode_validation' not in settlement['metrics']
        # Retrieval-work rows retain tenths of a millisecond.
        assert proofs[-1]['end_offset_ms'] <= round(settlement['start_offset_ms'], 1)
        conclusion, = conclusions
        assert last_selection.event_id == conclusion.selection_event_id
        assert last_selection.operation == "select_candidates"
        assert not offer_checks_before_read
    else:
        assert not conclusions and not settlements
        assert last_selection.operation == "finish_retrieval"
    writer_event, = inline_writer_events
    sent, = case.writer.calls
    assert writer_event.kind == "native_build_writer_authorized_v2"
    assert writer_event in events
    assert sha256(sent.content).hexdigest() == writer_event.envelope_sha256
    assert any("read_authorized" in kind or "source_authorized" in kind for kind in appended)
    assert any("read_observed" in kind or "source_observed" in kind for kind in appended)
    assert "native_retrieval_authorized_v1" in compared_suffixes
    assert "native_retrieval_selected_v2" in compared_suffixes
    writer_outcomes = [e.outcome for e in events if type(e) is t.ProviderOutcomeEventV1
                       and e.provider_attempt_id == writer_event.provider_attempt_id]
    assert writer_outcomes == ["sdk_entered", "response_received"]
    for index, kind in enumerate(compared_suffixes):
        if kind == "native_retrieval_authorized_v1":
            assert compared_suffixes[index + 1:index + 4] == [
                "provider_outcome", "provider_outcome", "native_retrieval_selected_v2"
            ]
    assert not set(compared_suffixes).difference(appended)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute(
            "SELECT count(*) FROM agent.plan_execution_checkpoint WHERE turn_id=%s", (case.turn.turn_id,),
        ).fetchone() == (0,)
    assert case.turn.completion.native_body_citations
    for index, citation in enumerate(case.turn.completion.native_body_citations):
        opened = case.client.get(
            f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/{index}")
        assert opened.status_code == 200, opened.text
        assert sha256(opened.json()["content"].encode()).hexdigest() == citation.excerpt_sha256


def test_shared_build_writer_refuses_changed_protected_request_before_dispatch(lane, tmp_path, monkeypatch):
    _fresh_case(lane, tmp_path, monkeypatch, 'writer_bytes', False, False, False, native_body='direct_support')


@pytest.mark.parametrize('selection',['section','full_document','source_only','published_recap'])
def test_ordinary_build_human_source_reaches_writer_and_reopens_exact_citation(lane,tmp_path,monkeypatch,selection):
    _fresh_case(lane,tmp_path,monkeypatch,None,False,False,False,authored_source=selection)


def _capture_opening_wire(case, label):
    import os
    from pathlib import Path

    if destination := os.environ.get("DMB_BUILD_OPENING_WIRE_DIR"):
        Path(destination, f"build-{label}-opening.json").write_bytes(case.decisions.calls[0].content)


def test_ordinary_build_source_status_guidance_reaches_the_provider(lane, tmp_path, monkeypatch):
    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
                       authored_source="full_document")
    from application_state.agent_conversation.build_intentional_response import (
        MENU_DIGEST, SCOPED_BUILD_MENU_DIGEST, opening_work_question,
    )
    from application_state.agent_conversation.surface_action_catalog import opening_action_menu

    _capture_opening_wire(case, "attached-source")
    opening = json.loads(case.decisions.calls[0].content)["questions"]["requested_work"]
    assert opening == opening_work_question(SCOPED_BUILD_MENU_DIGEST)
    assert tuple(opening["criteria"]) == tuple(opening_action_menu("build"))
    assert "build_encounter" not in opening["criteria"]
    assert "build_encounter" in opening_work_question(MENU_DIGEST)["criteria"]
    assert len(case.writer.calls) == 1
    request = json.loads(case.writer.calls[0].content)
    assert "cite the offered saved page evidence" in request["instructions"]
    assert "next-session pickup or resume instruction" in request["instructions"]
    assert "Report supported completed events as completed" in request["instructions"].replace("\n", " ")
    assert case.turn.completion is not None


def test_ordinary_build_projects_managed_images_in_both_sdk_requests(lane, tmp_path, monkeypatch):
    asset = "5086d264-54f6-4411-846b-a59cbf0abcde"
    image = f"![Harbor survey](dmb-media:{asset})"
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        native_body="direct_support",
        native_source_text=f"# Opening\nA proposed note.\n# Episode\nThe source describes a source-local episode.\n{image}\n",
    )
    decisions = [request.content.decode() for request in case.decisions.calls]
    writers = [request.content.decode() for request in case.writer.calls]
    assert any("[Image: Harbor survey]" in request for request in decisions)
    assert len(writers) == 1 and "[Image: Harbor survey]" in writers[0]
    assert all(asset not in request for request in decisions + writers)
    from application_state.agent_conversation.native_corpus import acquired_body_reads
    reads = acquired_body_reads(case.turn.graph_context_execution)
    assert any(image in read.excerpt.text for read in reads)
    assert case.turn.completion.native_body_citations


def test_build_dialogue_cache_checks_same_revision_storage_drift(lane, tmp_path, monkeypatch):
    from application_state.agent_conversation import repository
    from application_state.errors import ApplicationStateIntegrityError, ApplicationStateNotFoundError
    from application_state.unit_of_work import unit_of_work

    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
                       authored_source="section")
    world, conversation = case.world, case.turn.conversation_id
    turn_id = case.turn.turn_id
    before = case.service.list_turns(world, conversation, limit=6)
    expected = [item for turn in before if (item := repository._build_dialogue_item(turn)) is not None]
    hydrated = []
    decode = repository._turn_from_row

    def count(conn, row, **fields):
        hydrated.append(row["turn_id"])
        return decode(conn, row, **fields)

    monkeypatch.setattr(repository, "_turn_from_row", count)
    projected = case.service.list_build_dialogue(world, conversation)
    assert projected == expected and hydrated.count(turn_id) == 1
    projected[-1]["assistant"] = "Caller mutation"
    assert case.service.list_build_dialogue(world, conversation) == expected
    assert hydrated.count(turn_id) == 1
    with pytest.raises(ApplicationStateNotFoundError):
        case.service.list_build_dialogue("foreign-world", conversation)

    with unit_of_work() as conn:
        conn.execute("UPDATE agent.turn SET assistant_text=%s WHERE turn_id=%s",
                     ("Changed outside the normal storage owner", turn_id))
    with pytest.raises(ApplicationStateIntegrityError, match="producing output"):
        case.service.list_build_dialogue(world, conversation)
    assert hydrated.count(turn_id) == 2


def test_human_source_is_required_even_when_optional_bodies_are_irrelevant(lane,tmp_path,monkeypatch):
    _fresh_case(lane,tmp_path,monkeypatch,None,False,False,False,
        native_body='irrelevant',authored_source='section')


def test_human_source_survives_reviewed_work_plan_continuation(lane,tmp_path,monkeypatch,application_state_dsn):
    test_native_reviewed_step_preserves_the_author_choice(lane,tmp_path,monkeypatch,application_state_dsn,
        'discuss',False,None,None,authored_source='section')


@pytest.mark.parametrize('change',[None,'newer_page'])
def test_human_source_survives_explicit_retry_without_replacing_draft(lane,tmp_path,monkeypatch,application_state_dsn,change):
    _fresh_case(lane,tmp_path,monkeypatch,'retry_discussion',True,False,False,
        recovery_dsn=application_state_dsn,retry_mutation=change,authored_source='section')


def test_ordinary_human_source_refusal_keeps_request_and_never_dispatches_writer(lane,tmp_path,monkeypatch):
    case=_fresh_case(lane,tmp_path,monkeypatch,None,False,False,False,authored_source='section')
    import copy
    body=copy.deepcopy(case.request)
    body['turn_id']=str(uuid4())
    body['client_thread_id']=str(uuid4())
    body['build_authored_references']['references'][-1]['content_sha256']='f'*64
    before=len(case.writer.calls)
    response=case.client.post('/api/live/agent/turn',json=body)
    assert response.status_code==409,response.text
    assert response.json()['detail']['code']=='authored_source_unavailable'
    assert len(case.writer.calls)==before
    retained=case.service.inspect_turn(world_id=case.world,turn_id=case.writer.adapter.turn.turn_id)
    assert retained.graph_context_execution.policy.action.intent.authored_references.model_dump(mode='json',by_alias=True)==body['build_authored_references']
    from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES
    assert not any(type(e) in NATIVE_WRITER_TYPES for e in retained.graph_context_execution.events)
    assert get_workspace_document_snapshot(tmp_path,case.page.document_id)==case.source


def test_saved_v3_human_source_request_retries_with_current_object_navigation(
        lane,tmp_path,monkeypatch,application_state_dsn):
    versions=[]
    _fresh_case(lane,tmp_path,monkeypatch,'retry_discussion',True,False,False,
        recovery_dsn=application_state_dsn,authored_source='section',
        historical_query_versions=versions)
    assert versions[0] == 'dmb_native_graph_query_v3'
    assert len(versions) >= 2 and set(versions[1:]) == {'dmb_native_graph_query_v4'}


@pytest.mark.parametrize('failure',['writer_incomplete_limit','writer_incomplete_filter','writer_incomplete_unknown'])
def test_native_build_reports_actual_incomplete_writer_reason_without_acceptance_or_retry(lane,tmp_path,monkeypatch,failure):
    _fresh_case(lane,tmp_path,monkeypatch,failure,True,False,False)


@pytest.mark.parametrize('failure', [None, 'writer_incomplete_filter'])
@pytest.mark.parametrize('prompt_capture', [False, True])
def test_native_authorization_is_visible_before_actual_provider_transport(lane,tmp_path,monkeypatch,failure,prompt_capture):
    if prompt_capture:
        monkeypatch.setenv('DMB_AGENT_PROMPT_CAPTURE','1')
    else:
        monkeypatch.delenv('DMB_AGENT_PROMPT_CAPTURE',raising=False)
    observed=[]
    def inspect_before_response(adapter,provider):
        capture=adapter.context_capture
        attempt=adapter.last_provider_attempt_id
        trace=capture.trace
        assert trace.turn_id==adapter.fence.turn.turn_id
        assert trace.conversation_id==adapter.fence.turn.conversation_id
        assert trace.attempt==adapter.fence.turn.attempt
        prompts=[o for o in trace.observations if o.kind=='prompt_reference' and o.provider_attempt_id==attempt]
        grants=[o for o in trace.observations if o.kind=='provider_call' and o.provider_attempt_id==attempt and o.outcome=='authorized']
        assert len(prompts)==len(grants)==1, 'Actual native provider entry lacks one recorded authorization'
        assert grants[0].provider==prompts[0].provider==provider
        assert grants[0].model==prompts[0].model
        assert grants[0].sequence>prompts[0].sequence
        assert not any(o.kind=='provider_call' and o.provider_attempt_id==attempt and o.outcome=='response_received'
            for o in trace.observations)
        if provider == 'openai':
            timing = adapter.trace._writer_timing
            assert timing['provider_attempt_id'] == str(attempt)
            assert timing['ready_offset_ms'] <= timing['dispatch_offset_ms']
            assert 'response_headers_offset_ms' not in timing
            if prompt_capture and failure is None:
                from application_state.errors import ApplicationStateConflictError
                from application_state.storage_observation import observe_storage

                prompt, = prompts
                grant, = grants
                assert grant.sequence == prompt.sequence + 1
                identity = capture._binding()
                with observe_storage() as replay_work:
                    replay = adapter.service.append_context_trace(**identity,
                        observation=prompt, following_authorization=grant)
                assert replay == trace
                assert replay_work["connection"].count == 1
                assert "context_trace_payload_projection" not in replay_work
                with pytest.raises(ApplicationStateConflictError, match="differs from the recorded"):
                    adapter.service.append_context_trace(**identity, observation=prompt,
                        following_authorization=grant.model_copy(update={"elapsed_ms": grant.elapsed_ms + 1}))
                with pytest.raises(ApplicationStateConflictError, match="stale or expired claim"):
                    adapter.service.append_context_trace(**(identity | {"expected_revision": identity["expected_revision"] - 1}),
                        observation=prompt, following_authorization=grant)
        observed.append((adapter,attempt,provider))
    _fresh_case(lane,tmp_path,monkeypatch,failure,False,False,False,before_provider=inspect_before_response)
    assert {provider for _,_,provider in observed}=={'typesafe','openai'}
    assert len({attempt for _,attempt,_ in observed})==len(observed)
    adapter=observed[-1][0]
    trace=adapter.service.list_context_trace_attempts(world_id=adapter.turn.world_id,turn_id=adapter.turn.turn_id)[-1]
    for _,attempt,_ in observed:
        assert sum(o.kind=='provider_call' and o.provider_attempt_id==attempt and o.outcome=='authorized'
            for o in trace.observations)==1
    assert trace.terminal_status==('interrupted' if failure else 'completed')
    timing = adapter.trace._writer_timing
    assert timing['streaming'] is False
    assert 'first_preview_offset_ms' not in timing
    assert timing['dispatch_offset_ms'] <= timing['response_headers_offset_ms']
    if failure:
        assert any(o.kind=='failure' and o.stage=='writer_generation' for o in trace.observations)
        assert timing['response_headers_offset_ms'] <= timing['failed_offset_ms']
        assert 'reply_captured_offset_ms' not in timing and 'completion_offset_ms' not in timing
    else:
        offsets = [timing[f'{mark}_offset_ms'] for mark in
                   ('response_headers', 'sdk_result', 'reply_captured', 'completion')]
        assert offsets == sorted(offsets)
        assert 'failed_offset_ms' not in timing
        storage = {row['operation']: row for row in adapter.trace._app_storage}
        assert storage['durable_turn_accept']['metrics']['commit']['count'] > 0
        assert storage['durable_turn_claim']['metrics']['commit']['count'] > 0
        for operation in ('writer_reply_capture', 'writer_completion'):
            metrics = storage[operation]['metrics']
            assert metrics['sql_select']['count'] > 0
            assert metrics['sql_mutation']['count'] > 0
            assert metrics['commit']['count'] > 0


@pytest.mark.parametrize('mutation',[None,'race','newer_page','question','reference','revision','unknown','write_capability'])
def test_native_connected_review_retries_retained_context_without_inheriting_write_authority(lane,tmp_path,monkeypatch,application_state_dsn,mutation):
    _fresh_case(lane,tmp_path,monkeypatch,'retry_unknown' if mutation=='unknown' else 'retry_discussion',
        True,True,False,recovery_dsn=application_state_dsn,retry_mutation=mutation,
        connected_review='valid',capture_write=True,authored_source='section')


@pytest.mark.parametrize('draft',[False,True])
def test_fresh_build_initial_sdk_exposes_semantic_context_and_keeps_authority_host_side(lane,tmp_path,monkeypatch,draft):
    case=_fresh_case(lane,tmp_path,monkeypatch,None,draft,False,False,authored_source='section',capture_write=draft)
    first=json.loads(case.decisions.calls[0].content)
    assert set(first['state'])=={'user_question','interaction'}
    context=first['state']['interaction']
    assert context['surface'] == 'build'
    assert set(context)<={'surface','allowed_operations','current_page_title','history','page_target','working_draft_available','author_selected_references','related_page_labels'}
    assert context['working_draft_available'] is draft
    assert all(set(row)<={'kind','label','selection_kind'} for row in context['author_selected_references'])
    assert any(row['kind']=='source' and row['selection_kind']=='section' for row in context['author_selected_references'])
    assert case.turn.graph_context_receipt.assembled_input.assembler_version=='native_build_semantic_initial_v2'
    retained=type(case.turn).model_validate_json(case.turn.model_dump_json(by_alias=True))
    assert retained==case.turn


@pytest.mark.parametrize('mutation',['user','title','operations','target','proposed_work','questions','request_id','codec','capability','destination'])
def test_fresh_build_rejects_changed_initial_parent_before_provider(lane,tmp_path,monkeypatch,mutation):
    from dataclasses import replace
    from apps.live_control_server.services.build_jev_driver import BuildJevDriver,canonical
    original=BuildJevDriver.stage
    def changed(driver):
        plan=original(driver)
        if plan.host_phase!='select':return plan
        state=plan.state()
        updates={}
        if mutation=='user':state['user_question']='A different task'
        elif mutation=='title':state['interaction']['current_page_title']='Wrong destination'
        elif mutation=='operations':state['interaction']['allowed_operations']=['propose_build_insertion']
        elif mutation=='target':state['interaction']['page_target']={'kind':'replace_selection','text':'Uncaptured target'}
        elif mutation=='proposed_work':state['interaction']['history']=[{'user':'Other request','assistant':'','proposed_work':{'kind':'questions','questions':[{'text':'Wrong question'}]}}]
        elif mutation=='questions':updates['questions_json']=canonical({'requested_work':{'type':'choice','instructions':'Changed task','criteria':{'discuss':None}}})
        elif mutation=='request_id':updates['request_id']='select:'+'f'*64
        elif mutation=='codec':updates['host_phase']=None
        elif mutation in {'capability','destination'}:
            host=driver._interaction
            if mutation=='capability':host['capability_sha256']='f'*64
            else:host['current_page']['document_id']='foreign-page'
            updates['host_interaction_json']=canonical(host)
        updates['state_json']=canonical(state)
        driver._pending=replace(plan,**updates)
        return driver._pending
    monkeypatch.setattr(BuildJevDriver,'stage',changed)
    _fresh_case(lane,tmp_path,monkeypatch,'initial_context',False,False,False)


def test_low_score_valid_image_selection_prepares_review_through_ordinary_http(lane,tmp_path,monkeypatch):
    # Captured controller shape: unique maximum .40, no response-contract resolution
    # previously survived the duplicated .90 gate. No image provider is called.
    scores=dict(build_encounter=0.0,change_mechanics=0.0,clarify_creation=.07,clarify_request=.04,
        discuss=0.0,draft_in_conversation=0.0,other_creation=.27,place_map_coordinates=0.0,plan=.02,prepare_image=.40,
        publish_relationships=0.0,review_connected_page=.01,review_relationship=0.0,
        review_variant_approval=0.0,review_lore_page=0.0,save_page=0.0,write_current_page=.19)
    _fresh_case(lane,tmp_path,monkeypatch,None,True,False,'image',selection_probabilities=scores,
        message='Create an interior design detailed enough to generate a map from.')


@pytest.mark.parametrize('mutation',[None,'capability','question','reference','revision'])
def test_native_unresolved_authoring_retry_requires_fresh_capture_and_preserves_failure(lane,tmp_path,monkeypatch,mutation):
    _fresh_case(lane,tmp_path,monkeypatch,'retry_authoring_selection',True,False,True,retry_mutation=mutation)


@pytest.mark.parametrize("mode,committed", [
    pytest.param(True, False, id="True"), pytest.param("associated", False, id="associated"),
    pytest.param("by-name", False, id="by-name"),
    pytest.param("by-name", True, id="by-name-committed"),
])
def test_fresh_build_can_open_saved_statblock(lane, tmp_path, monkeypatch, mode, committed, request):
    from threading import Event
    from application_state.agent_conversation.native_context import NativeBuildRequestQueryV1, NativeBuildQueryPendingV1
    from application_state.agent_conversation.native_execution import NativeBuildQuerySettledV1, NativeBuildSourceSettledV1

    from apps.live_control_server.services import native_graph_reads

    if committed:
        request.getfixturevalue("committed_build_startup")

    first_wire = Event()
    query_calls = []

    def witness(adapter, provider):
        if mode != "by-name" or provider != "typesafe" or first_wire.is_set():
            return
        phase_names = [span["name"] for span in adapter.trace.spans]
        assert phase_names.count("build_first_jev_request_preparation") == 1
        assert phase_names.index("build_first_jev_request_preparation") < phase_names.index(
            "build_first_jev_authorization"
        )
        if committed:
            assert isinstance(adapter.native_query, NativeBuildQueryPendingV1)
        else:
            assert isinstance(adapter.turn.graph_context_receipt.native_query, NativeBuildRequestQueryV1)
            assert adapter.native_query is None
        assert not any(isinstance(event, (NativeBuildQuerySettledV1, NativeBuildSourceSettledV1))
                       for event in adapter.turn.graph_context_execution.events)
        from application_state.agent_conversation.context_trace import TracePromptReference, TraceProviderCall
        from apps.live_control_server.services.agent_prompt_evidence import read_prompt

        turn = adapter.turn
        (trace,) = adapter.service.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id)
        (prompt,) = [item for item in trace.observations if isinstance(item, TracePromptReference)]
        authorized = trace.observations[prompt.sequence + 1]
        assert isinstance(authorized, TraceProviderCall)
        assert authorized.outcome == "authorized"
        assert authorized.provider_attempt_id == prompt.provider_attempt_id
        actual = adapter._prepared_build_decision
        assert read_prompt(prompt).encode("utf-8") == actual.body
        assert prompt.payload_sha256 == actual.body_sha256
        first_wire.set()

    if mode == "by-name":
        prepare = native_graph_reads.prepare_query

        def wait_for_opening(*args, **kwargs):
            assert first_wire.wait(timeout=5), "Graph preparation blocked opening transport"
            query_calls.append(True)
            return prepare(*args, **kwargs)

        monkeypatch.setattr(native_graph_reads, "prepare_query", wait_for_opening)

    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
        message=("How many hit points does the Meat Mind have?" if committed else
                 "This is a challenging question, now we have to design this meat node and it's abilities, see if you can find the statblock for the meat mind."),
        saved_statblock=mode, before_provider=witness)
    if mode == "by-name":
        assert first_wire.is_set() and query_calls == [True]
        (settlement,) = [event for event in case.turn.graph_context_execution.events
                         if isinstance(event, (NativeBuildQuerySettledV1, NativeBuildSourceSettledV1))]
        receipt = case.turn.graph_context_receipt
        if committed:
            assert isinstance(settlement, NativeBuildQuerySettledV1)
            assert settlement.query.authority == receipt.native_query.authority
        else:
            assert isinstance(settlement, NativeBuildSourceSettledV1)
            assert settlement.pending_context_receipt_sha256 == receipt.context_receipt_sha256
            assert settlement.source_authority.managed_world_id == case.world
    root = f"/api/live/agent/worlds/{case.world}/conversations"
    response = case.client.get(root + "/active/messages")
    assert response.status_code == 200, response.text
    references = response.json()["messages"][-1]["saved_statblocks"]
    assert len(references) == 1
    assert references[0]["name"] == "Meat Mind"
    assert references[0]["revision_id"] == "rev_meatmind"
    from application_state.agent_conversation.build_saved_statblock import BuildSavedStatblockReadV1
    read, = [event for event in case.turn.graph_context_execution.events if isinstance(event, BuildSavedStatblockReadV1)]
    assert read.locator.revision_id == "rev_meatmind"
    if mode == "by-name" and not committed:
        events = case.turn.graph_context_execution.events

        def reject(change, reason):
            modified = [read.model_copy(update=change) if e is read else e for e in events]
            execution = case.turn.graph_context_execution.model_copy(update={"events": modified})
            with pytest.raises(ValueError, match=reason):
                type(execution).model_validate_json(execution.model_dump_json(by_alias=True))

        reject({"draft_id": uuid4()}, "catalog entry")
        reject({"locator": read.locator.model_copy(update={"revision_id": "rev_changed"})}, "catalog entry")
        for key, value in [("native_world_id", "other"), ("binding_version", 999), ("revision_id", "other")]:
            wrong = read.pdf_support.scope.model_copy(update={key: value})
            reject({"pdf_support": read.pdf_support.model_copy(update={"scope": wrong})}, "settled Graph pin")
    sources = references[0]["pdf_sources"]
    if mode in {"associated", "by-name"}:
        assert "Hit Points 41" in response.json()["messages"][-1]["assistant_text"]
        assert sources["scope"]["managed_world_id"] == case.world
        assert sources["support"] == [{"assertion_id": "assertion:fixture", "evidence_ref_id": STORED_STATBLOCK_EVIDENCE_ID}]
    else:
        assert sources is None


@pytest.mark.parametrize("scope", ["anchored", "source_lookup"])
def test_draft_lookup_does_not_read_unselected_app_pages(lane, tmp_path, monkeypatch, scope):
    from evals.negative_retrieval.related_page_probe import observe_related_page_owners

    with observe_related_page_owners() as page_operations:
        case = _fresh_case(
            lane, tmp_path, monkeypatch, None, True, False, False,
            message="Draft the variant for this encounter in conversation.",
            requested_work="draft_in_conversation", saved_statblock="associated",
            source_need=scope, read_optional_page=True, capture_pending=True,
        )
    assert case.response.status_code == 200, case.response.text
    requests = [json.loads(call.content) for call in case.decisions.calls]
    assert not any(name.startswith("related_page_") for request in requests for name in request["questions"])
    events = case.turn.graph_context_execution.events
    assert any(isinstance(event, t.BuildDraftContextCapturedV1) for event in events)
    assert any(event.kind == "build_saved_statblock_read_v1" for event in events)
    reads = [event for event in events if isinstance(event, t.RelatedPageRead)]
    observed = [event for event in events if event.kind == "build_app_page_catalog_observed_v1"]
    if scope == "anchored":
        assert not observed and not reads and not page_operations
        return
    assert len(observed) == 1 and observed[0].shared_ballot and not observed[0].pages
    assert not reads and not page_operations


@pytest.fixture
def historical_app_ballot(monkeypatch, request):
    """Create pre-Core receipts for old App citations, interruptions and recovery."""
    from apps.live_control_server.services import plan_source_turn
    from application_state.agent_conversation.native_execution import NativeBuildActionV1

    def historical(**fields):
        return NativeBuildActionV1(core_page_search=getattr(request, "param", None), **fields)

    monkeypatch.setattr(plan_source_turn, "_new_build_action", historical)


@pytest.mark.usefixtures("historical_app_ballot")
def test_explicit_reference_shared_page_citation_reopens_exactly(lane, tmp_path, monkeypatch):
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        requested_work="discuss", source_need="source_lookup", read_optional_page=True,
        cite_optional_page=True, finish_after_reads=True, capture_pending=True,
    )
    assert case.response.status_code == 200, case.response.text
    assert case.request["build_authored_references"]
    read, = (event for event in case.turn.graph_context_execution.events if isinstance(event, t.RelatedPageRead))
    claim, = (segment for segment in case.turn.completion.answer_segments if segment.kind == "related_page_claim")
    assert claim.read_id == read.read_id
    opened = case.client.get(
        f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/related-pages/{claim.read_id}"
    )
    assert opened.status_code == 200, opened.text
    assert opened.json()["page"] == read.page.model_dump(mode="json")
    assert opened.json()["markdown"] == read.markdown == "The linen inventory lists six towels."


@pytest.mark.parametrize("finish_after_reads", [True, False])
@pytest.mark.usefixtures("historical_app_ballot")
def test_shared_schedule_closes_the_last_saved_page_without_another_ballot(
        lane, tmp_path, monkeypatch, finish_after_reads):
    from apps.live_control_server.services import build_related_pages, native_graph_reads, plan_source_turn

    monkeypatch.delenv('DMB_SELECTIVE_PREPARATION', raising=False)
    monkeypatch.setattr(plan_source_turn, "prepare", lambda world_id, *_args, **_kwargs: (
        None, t.NativeCorpusUnavailableV1(managed_world_id=world_id,
            failure_code="native_source_head_unavailable"),
    ))
    monkeypatch.setattr(native_graph_reads, "prepare_query", lambda world_id, *_args, **_kwargs: (
        None, t.NativePlanQueryUnavailableV1(managed_world_id=world_id,
            reason="native_graph_head_unavailable"),
    ))
    discover = build_related_pages.discover
    monkeypatch.setattr(build_related_pages, 'discover', lambda req: [
        page for page in discover(req) if page['title'] == 'Optional lore'])

    def send(client, world, body, _decisions):
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        requested_work="discuss", source_need="source_lookup", read_optional_page=True,
        cite_optional_page=True, finish_after_reads=finish_after_reads, capture_pending=True, dispatch=send,
    )
    assert case.response.status_code == 200, case.response.text
    events = case.turn.graph_context_execution.events
    selected = [event for event in events if type(event) is t.NativeRetrievalSelectedV2]
    assert len(selected) == 1, [json.loads(call.content).get('state', {}).get('candidates')
                                for call in case.decisions.calls if 'operation' in json.loads(call.content)['questions']]
    selection = selected[0]
    read, = (event for event in events if type(event) is t.RelatedPageRead)
    conclusion, = (event for event in events if event.kind == "native_read_batch_concluded_v1")
    assert conclusion.selection_event_id == selection.event_id
    assert conclusion.read_event_ids == (read.event_id,)
    if finish_after_reads:
        assert conclusion.scheduler_stop is None
    else:
        from application_state.agent_conversation.native_batch_completion import selected_read_closure

        assert conclusion.scheduler_stop.reason == 'exhausted'
        stop = conclusion.scheduler_stop
        execution, receipt = case.turn.graph_context_execution, case.turn.graph_context_receipt
        prove = lambda candidate, sequence: selected_read_closure(receipt, execution,
            selection.event_id, scheduler_stop=candidate, before_sequence=sequence)
        assert prove(stop, conclusion.sequence) == (read.event_id,)
        assert prove(stop, read.sequence) is None  # The projection is stale at this prefix.
        assert prove(stop.model_copy(update={'basis_event_id': selection.event_id}), read.sequence) is None
        assert prove(stop.model_copy(update={'eligible_offer_sha256': selection.eligible_offer_sha256}),
                     conclusion.sequence) is None
        assert prove(stop.model_copy(update={'reason': 'no_progress'}), conclusion.sequence) is None
    assert len(case.decisions.calls) == 2  # Work intent and one acquisition ballot.


@pytest.mark.parametrize('editor_bound,recovery', [
    (True, None), (True, 'resume'), (True, 'stale'), (True, 'revoked'), (False, None),
])
@pytest.mark.usefixtures("historical_app_ballot")
def test_explicit_reference_other_source_skips_current_page_offers(lane, tmp_path, monkeypatch, editor_bound, recovery):
    from application_state.agent_conversation import build_section
    from application_state.agent_conversation.build_intentional_response import OTHER_SOURCE_LOOKUP
    from application_state.errors import ApplicationStateConflictError

    def unexpected_catalog(*_args):
        pytest.fail('An acknowledged lookup outside the draft built a current-page section catalog')

    monkeypatch.setattr(build_section, 'saved_section_catalog', unexpected_catalog)
    read = AgentConversationService.read_pending_app_pages
    materialized = []
    replays = []

    def read_with_interruption(service, *args, **kwargs):
        if recovery is None:
            return read(service, *args, **kwargs)
        initial = kwargs['requests']
        materialize = kwargs['materialize_page']

        def open_first_page(page):
            materialized.append(page.document_id)
            if len(materialized) == 2:
                raise RuntimeError('Synthetic interruption after first saved-page read')
            return materialize(page)

        before, fresh, failure = read(service, *args, **(kwargs | {'materialize_page': open_first_page}))
        assert fresh and isinstance(failure, RuntimeError)
        prior, = (event for event in before.graph_context_execution.events if isinstance(event, t.RelatedPageRead))
        assert prior.page.document_id == initial[0][0]
        committed = service.inspect_turn(world_id=before.world_id, turn_id=before.turn_id)
        assert committed.graph_context_execution.events == before.graph_context_execution.events

        def open_remaining(page):
            assert page.document_id != prior.page.document_id
            replays.append(page.document_id)
            return materialize(page)

        resumed = kwargs | {'expected_revision': committed.revision, 'materialize_page': open_remaining}
        if recovery == 'stale':
            resumed['expected_revision'] -= 1
        if recovery == 'revoked':
            resumed['authorize_current_access'] = lambda *_args: False
        if recovery != 'resume':
            with pytest.raises(ApplicationStateConflictError) as rejected:
                read(service, *args, **resumed)
            raise rejected.value
        after, fresh, failure = read(service, *args, **resumed)
        assert fresh and failure is None
        assert prior in after.graph_context_execution.events
        return after, fresh, failure

    monkeypatch.setattr(AgentConversationService, 'read_pending_app_pages', read_with_interruption)
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        message='Use the draft as context. Quote and cite the separate saved Optional lore page.',
        requested_work='discuss', source_need=OTHER_SOURCE_LOOKUP, read_optional_page=True,
        cite_optional_page=True, finish_after_reads=True, capture_pending=True, capture_write=editor_bound,
        contextual='unique' if editor_bound else False,
        extra_optional_pages=(('Optional inventory', 'Two plates.'),) if recovery else (),
    )
    assert (case.request.get('build_write_capability') is not None) == editor_bound
    events = case.turn.graph_context_execution.events
    assert not any(event.kind.startswith(('build_section_read_', 'validated_build_section_')) for event in events)
    reads = [event for event in events if type(event) is t.RelatedPageRead]
    if recovery in {'stale', 'revoked'}:
        assert case.response.status_code >= 400 and not case.writer.calls
        assert len(reads) == 1 and not replays
        return
    assert case.response.status_code == 200, case.response.text
    assert len(reads) == (2 if recovery else 1)
    if recovery:
        assert replays == [materialized[1]]
    claims = [segment for segment in case.turn.completion.answer_segments if segment.kind == 'related_page_claim']
    assert {claim.read_id for claim in claims} == {read.read_id for read in reads}
    assert 'The linen inventory lists six towels.' in {read.markdown for read in reads}
    for cited in reads:
        opened = case.client.get(
            f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/related-pages/{cited.read_id}'
        )
        assert opened.status_code == 200, opened.text
        assert opened.json()['page'] == cited.page.model_dump(mode='json')
        assert opened.json()['markdown'] == cited.markdown


def test_explicit_reference_other_source_lookup_keeps_native_corpus(lane, tmp_path, monkeypatch):
    from application_state.agent_conversation.build_intentional_response import OTHER_SOURCE_LOOKUP

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        message='Check the World source for the source-local episode beyond the current draft.',
        requested_work='discuss', source_need=OTHER_SOURCE_LOOKUP, native_body='direct_support',
        direct_source='full-document', finish_after_reads=True, capture_pending=True,
        capture_write=True, contextual='unique',
    )
    assert case.response.status_code == 200, case.response.text
    kinds = [event.kind for event in case.turn.graph_context_execution.events]
    assert 'native_direct_source_authorized_v1' in kinds and 'native_direct_source_observed_v1' in kinds
    assert 'validated_build_section_read_v1' not in kinds
    citations = case.turn.completion.native_body_citations
    assert citations
    for index, citation in enumerate(citations):
        opened = case.client.get(
            f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/{index}'
        )
        assert opened.status_code == 200, opened.text
        assert sha256(opened.json()['content'].encode()).hexdigest() == citation.excerpt_sha256


@pytest.mark.parametrize("vote", ["source_lookup", "other_source_lookup"])
def test_read_only_reference_lore_review_keeps_source_lookup(lane, tmp_path, monkeypatch, vote):
    from time import monotonic_ns

    from evals.buddy_benchmark.context_capture import ContextCapture

    sink = ContextCapture(tmp_path / "lore-packet", surface_id="build", writer_transport=True)

    def capture(client, _world, body, _decisions):
        with sink.install():
            sink.request_started_monotonic_ns = monotonic_ns()
            return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        message="Prepare a standalone lore page for review using the separate saved Optional lore page.",
        requested_work="review_lore_page", source_need=vote, read_optional_page=True,
        capture_pending=True, finish_after_reads=True, dispatch=capture,
    )
    sink.finalize(case.turn)
    assert case.turn.status == "interrupted" and not case.writer.calls
    assert case.request.get("build_write_capability") is None
    selection, = (event for event in case.turn.graph_context_execution.events
                  if type(event) is t.BuildRequestedWorkResolutionV1)
    assert selection.requested_work == "review_lore_page"
    assert selection.resolution["source_scope"] == "source_lookup"
    assert any(type(event) is t.RelatedPageRead for event in case.turn.graph_context_execution.events)


@pytest.mark.parametrize('editor_bound', [True, False])
def test_explicit_reference_can_cite_distinct_saved_current_page(lane, tmp_path, monkeypatch, editor_bound):
    from application_state.agent_conversation.native_plan_session import NativePlanSession
    from apps.live_control_server.services import pi_world_loop

    transitions = []
    finish_opening = NativePlanSession.finish
    run_retrieval = pi_world_loop.run_conversation

    def finish(session):
        explicit_build_opening = session.explicit_build_opening
        turn = finish_opening(session)
        if explicit_build_opening:
            transitions.append("settled opening")
        return turn

    async def run(driver, *args, **kwargs):
        transitions.append("shared retrieval")
        return await run_retrieval(driver, *args, **kwargs)

    monkeypatch.setattr(NativePlanSession, "finish", finish)
    monkeypatch.setattr(pi_world_loop, "run_conversation", run)
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, True, False,
        message='Quote a passage from the saved current Page and cite its saved revision.',
        requested_work='discuss', source_need='source_lookup', finish_after_reads=True,
        capture_pending=True, capture_write=editor_bound, contextual='unique' if editor_bound else False,
    )
    assert case.response.status_code == 200, case.response.text
    if editor_bound:
        assert transitions == ["settled opening", "shared retrieval"]
    captures = [event.record.snapshot for event in case.turn.graph_context_execution.events
                if isinstance(event, t.BuildDraftContextCapturedV1)]
    snapshot, = captures
    assert snapshot.draft_sha256 != snapshot.content_sha256
    claim = case.turn.completion.saved_source_citations[0]
    identity = claim.section_event_ids[0]
    read, = (event for event in case.turn.graph_context_execution.events
             if isinstance(event, t.ValidatedBuildSectionReadV1) and event.event_id == identity)
    route = (f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}'
             f'/saved-sections/{claim.segment_index}/{identity}')
    opened = case.client.get(route)
    assert opened.status_code == 200, opened.text
    assert opened.json()['target']['source_basis'] == read.source_basis.model_dump(mode='json')
    assert opened.json()['content'] == read.text
    save_page(tmp_path, snapshot.document_id, '# Later revision\n\nDifferent saved bytes.\n')
    reopened = case.client.get(route)
    assert reopened.status_code == 200 and reopened.json() == opened.json()


@pytest.mark.parametrize("attachment,projection", [
    ("object", "current"), ("source", "current"), ("source_with_graph_available", "current"),
    ("object", "unmatched"), ("object", "changed_receipt"), ("object", "changed_execution"),
])
def test_explicit_reference_anchored_discussion_uses_one_jev(
        lane, tmp_path, monkeypatch, attachment, projection):
    import sys

    from application_state.agent_conversation import native_execution, native_retrieval, native_writer
    from application_state.agent_conversation.native_context import NativeBuildQueryPendingV1
    from apps.live_control_server.services import build_related_pages, native_graph_reads
    from apps.live_control_server.services.agent_turn_service import _ClaimFence
    from apps.live_control_server.services.plan_jev_rules_runtime import PlanRulesRuntime
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter

    frame_bindings = []
    rules_opening_validations = []
    verified_sessions = []
    compose = PlanJevWriter._compose_packet
    validate_binding = native_writer._validate_writer_binding
    matches_session = _ClaimFence.matches_verified_plan_execution
    validate_rules_owner = native_retrieval.owner

    def track_rules_opening(turn):
        if sys._getframe(1).f_code is PlanRulesRuntime._initialize.__code__:
            rules_opening_validations.append(turn.turn_id)
        return validate_rules_owner(turn)

    def track_frame_binding(receipt, execution):
        if sys._getframe(1).f_code is compose.__code__:
            frame_bindings.append(len(execution.events))
        return validate_binding(receipt, execution)

    def track_session_match(fence, receipt, execution):
        verified = matches_session(fence, receipt, execution)
        if sys._getframe(1).f_code is compose.__code__:
            verified_sessions.append(verified)
        return verified

    monkeypatch.setattr(native_writer, "_validate_writer_binding", track_frame_binding)
    monkeypatch.setattr(native_retrieval, "owner", track_rules_opening)
    monkeypatch.setattr(_ClaimFence, "matches_verified_plan_execution", track_session_match)
    if projection == "unmatched":
        monkeypatch.setattr(_ClaimFence, "matches_verified_plan_execution", lambda *_: False)
        monkeypatch.setattr(_ClaimFence, "matches_pending_retrieval_checkpoint", lambda *_: False)
    elif projection.startswith("changed_"):
        original_turn = _ClaimFence.turn.fget
        change_receipt = projection == "changed_receipt"
        field = "graph_context_receipt" if change_receipt else "graph_context_execution"
        digest = "context_receipt_sha256" if change_receipt else "execution_policy_sha256"

        def compose_changed(writer, adapter, proof, rules, **kwargs):
            turn = original_turn(adapter.fence)
            changed = getattr(turn, field).model_copy(update={digest: "0" * 64})
            detached = turn.model_copy(update={field: changed})
            with monkeypatch.context() as patch:
                load_frame = rules.frame

                def load_frame_then_change_view():
                    frame = load_frame()
                    patch.setattr(_ClaimFence, "turn", property(
                        lambda fence: detached if fence is adapter.fence else original_turn(fence)))
                    return frame

                patch.setattr(rules, "frame", load_frame_then_change_view)
                return compose(writer, adapter, proof, rules, **kwargs)

        monkeypatch.setattr(PlanJevWriter, "_compose_packet", compose_changed)

    writer_suffixes = []
    append = native_execution._append_owned_native_events

    def verify_writer_suffix(turn, events):
        result = append(turn, events)
        if type(events[-1]) in native_execution.NATIVE_WRITER_TYPES:
            writer, = events
            writer_suffixes.append(writer)
            prior = turn.graph_context_execution
            assert all(saved is admitted for saved, admitted in zip(prior.events, result.events))
            assert native_execution.validate_context_binding(turn.graph_context_receipt, result) == result
            for changes in (
                    {"model": "a-different-writer"},
                    {"event_id": prior.events[-1].event_id},
                    {"native_read_event_ids": (uuid4(),)}):
                with pytest.raises(ValueError):
                    append(turn, (writer.model_copy(update=changes),))
        return result

    monkeypatch.setattr(native_execution, "_append_owned_native_events", verify_writer_suffix)

    def forbidden(*_args, **_kwargs):
        pytest.fail("Anchored Build attempted optional discovery")

    monkeypatch.setattr(build_related_pages, "discover", forbidden)
    monkeypatch.setattr(native_graph_reads.SearchReadService, "search_entities", forbidden)
    checkpoints = []
    claim_shared = AgentConversationService.claim_shared_opening

    def record_shared_claim(service, *args, **kwargs):
        claim, checkpoint = claim_shared(service, *args, **kwargs)
        if checkpoint is not None:
            checkpoints.append(claim.turn.turn_id)
        return claim, checkpoint

    monkeypatch.setattr(AgentConversationService, "claim_shared_opening", record_shared_claim)
    if attachment == "source_with_graph_available":
        monkeypatch.setattr(native_graph_reads, "prepare_query", forbidden)
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        requested_work="discuss", source_need="anchored", capture_pending=True,
        authored_source=None if attachment == "object" else "source_only", capture_write=True,
        source_only_graph_available=attachment == "source_with_graph_available",
        message="Discuss the attached reference using only this draft and the attached evidence.",
    )
    if projection.startswith("changed_"):
        assert case.response.status_code == 503
        assert verified_sessions == [False]
        assert len(frame_bindings) == 1
        assert not case.writer.calls and not writer_suffixes
        return
    assert case.response.status_code == 200, case.response.text
    if attachment in {"object", "source_with_graph_available"}:
        assert checkpoints == [case.turn.turn_id]
        assert len(writer_suffixes) == 1
        assert len(frame_bindings) == int(projection == "unmatched")
        assert rules_opening_validations == ([case.turn.turn_id] if projection == "unmatched" else [])
        if projection == "current":
            assert verified_sessions == [True]
    assert len(case.decisions.calls) == 1
    events = case.turn.graph_context_execution.events
    assert not any(event.kind.startswith(("native_retrieval_", "build_section_read_")) for event in events)
    assert not any(event.kind == "build_app_page_catalog_observed_v1" for event in events)
    settled = [event for event in events if event.kind == "native_build_query_settled_v1"]
    if attachment == "object":
        event, = settled
        assert not event.query.discovered_entity_ids
    else:
        assert not settled
    if attachment == "source_with_graph_available":
        assert type(case.turn.graph_context_receipt.native_query) is NativeBuildQueryPendingV1
    assert len(case.writer.calls) == 1
    assert sum(event.kind == ("build_authored_reference_read_v3" if attachment == "object"
                               else "native_authored_source_read_v1") for event in events) == 1
    citations = getattr(case.turn.completion, "native_assertion_citations" if attachment == "object" else "native_body_citations")
    assert citations
    route = "native-assertion-sources" if attachment == "object" else "native-body-excerpts"
    for index, citation in enumerate(citations):
        opened = case.client.get(f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/{route}/{index}")
        assert opened.status_code == 200, opened.text
        payload = opened.json()
        actual = sha256(payload["content"].encode()).hexdigest()
        if attachment == "object":
            read = next(event for event in events if event.event_id == citation.read_event_id)
            span, = [span for record in read.assertion_reads if record.assertion.assertion_id == citation.assertion_id
                     for span in record.spans if span.evidence_ref_id == citation.evidence_ref_id]
            assert payload["citation"] == citation.model_dump(mode="json")
            assert actual == span.span_sha256
        else:
            assert actual == citation.excerpt_sha256


@pytest.mark.parametrize("failure", ["access_callback", "unsupported_command", "unacknowledged_write"])
def test_explicit_reference_checkpoint_refuses_unguarded_writer(lane, tmp_path, monkeypatch, failure):
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES
    from application_state.agent_conversation.native_plan_session import NativePlanSession, PlanSessionCommand
    from application_state.errors import ApplicationStateConflictError

    execute = NativePlanSession.execute
    persist = repository._persist_plan_writer_frontier
    refused = []

    def execute_writer(session, command, **fields):
        if session.explicit_build_opening and command is PlanSessionCommand.WRITER:
            if failure == "unsupported_command":
                command = PlanSessionCommand.SELECTION
            elif failure == "access_callback":
                fields["anchored_reference_access"] = lambda *_: pytest.fail("open callback saw the private Turn")
        try:
            return execute(session, command, **fields)
        except ApplicationStateConflictError as error:
            refused.append(str(error))
            raise

    def lose_write_acknowledgement(*args, **kwargs):
        assert persist(*args, **kwargs) is not None
        raise ApplicationStateConflictError("fixture lost the writer checkpoint acknowledgement")

    monkeypatch.setattr(NativePlanSession, "execute", execute_writer)
    if failure == "unacknowledged_write":
        monkeypatch.setattr(repository, "_persist_plan_writer_frontier", lose_write_acknowledgement)
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, True, False,
        requested_work="discuss", source_need="anchored", capture_pending=True, capture_write=True,
        message="Discuss the attached reference using only this draft and the attached evidence.",
    )
    assert case.response.status_code == 503
    assert refused == ["fixture lost the writer checkpoint acknowledgement" if failure == "unacknowledged_write"
                       else "Native opening cannot execute this command"]
    assert not case.writer.calls
    assert not any(type(event) in NATIVE_WRITER_TYPES for event in case.turn.graph_context_execution.events)


@pytest.mark.parametrize("attachment", ["object", "source_with_graph_available"])
@pytest.mark.parametrize("outcome", ["resume", "authorized", "revoked", "stale", "ambiguous"])
def test_explicit_reference_anchored_recovery(lane, application_state_dsn, tmp_path, monkeypatch, outcome, attachment):
    import psycopg
    from application_state.agent_conversation.build_app_access import PendingBuildWorldAccess
    from application_state.agent_conversation.writer_evidence_selection import anchored_reference_terminal
    from apps.live_control_server.services import native_authored_references, plan_source_turn
    from apps.live_control_server.services.plan_jev_writer import PlanJevWriter
    retained = []

    class HandoffInterrupted(BaseException):
        pass

    def stop_ambiguous_transport(adapter, provider):
        if outcome == 'ambiguous' and provider == 'openai':
            retained.append(adapter.fence.turn)
            raise HandoffInterrupted()

    def send(client, world, request, decisions):
        with monkeypatch.context() as patch:
            if outcome == 'authorized':
                authorize = PlanJevWriter.authorize
                record = PlanJevWriter.record

                def crash_after_authorization(writer, prepared):
                    assert authorize(writer, prepared)
                    retained.append(writer.adapter.fence.turn)
                    raise HandoffInterrupted()

                def crash_before_sdk_ack(writer, event):
                    if event.outcome == 'known_not_sent':
                        raise HandoffInterrupted()
                    return record(writer, event)

                patch.setattr(PlanJevWriter, "authorize", crash_after_authorization)
                patch.setattr(PlanJevWriter, 'record', crash_before_sdk_ack)
            elif outcome != 'ambiguous':
                def crash_before_writer(writer, adapter, *_args, **_kwargs):
                    assert anchored_reference_terminal(adapter.fence.turn.graph_context_execution)
                    retained.append(adapter.fence.turn)
                    raise HandoffInterrupted()

                patch.setattr(PlanJevWriter, "__init__", crash_before_writer)
            with pytest.RaisesGroup(HandoffInterrupted, allow_unwrapped=True):
                client.post("/api/live/agent/turn", json=request)
        prior, = retained
        assert prior.status == "running"
        with psycopg.connect(application_state_dsn) as conn:
            conn.execute("UPDATE agent.turn SET claim_expires_at=clock_timestamp()-interval '1 minute' WHERE turn_id=%s",
                         (prior.turn_id,))

        def unexpected_read(*_args, **_kwargs):
            pytest.fail("Anchored recovery reread its committed references")

        if outcome != "ambiguous":
            monkeypatch.setattr(native_authored_references, "acquire", unexpected_read)
            monkeypatch.setattr(plan_source_turn, "prepare", unexpected_read)
        if outcome == "revoked":
            monkeypatch.setattr(PendingBuildWorldAccess, "__call__", lambda *_args: False)
        if outcome == "stale":
            authorize = AgentConversationService.authorize_native_writer

            def with_stale_claim(service, *args, **kwargs):
                return authorize(service, *args, **(kwargs | {"expected_revision": prior.revision}))

            monkeypatch.setattr(AgentConversationService, "authorize_native_writer", with_stale_claim)
        return client.post("/api/live/agent/turn", json=request)

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        requested_work="discuss", source_need="anchored", capture_pending=True, dispatch=send,
        authored_source=None if attachment == "object" else "source_only",
        source_only_graph_available=attachment == "source_with_graph_available",
        before_provider=stop_ambiguous_transport,
    )
    prior, = retained
    assert len(case.decisions.calls) == 1
    assert case.turn.attempt == prior.attempt
    assert case.turn.graph_context_execution.events[:len(prior.graph_context_execution.events)] == prior.graph_context_execution.events
    if outcome in {"resume", "authorized"}:
        assert case.response.status_code == 200, case.response.text
        assert case.turn.status == "completed" and len(case.writer.calls) == 1
        from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES

        writers = [event for event in case.turn.graph_context_execution.events if type(event) in NATIVE_WRITER_TYPES]
        assert len(writers) == 1
        if outcome == 'authorized':
            assert writers[0] == prior.graph_context_execution.events[-1]
        replay = case.client.post('/api/live/agent/turn', json=case.request)
        assert replay.status_code == 200 and len(case.writer.calls) == 1
    else:
        assert case.response.status_code >= 400, case.response.text
        assert len(case.writer.calls) == int(outcome == 'ambiguous')


@pytest.mark.parametrize("source_state", [
    "available", "no_corpus_head", "no_graph_head", "resume_app_only", "revoke_app_only",
])
@pytest.mark.usefixtures("historical_app_ballot")
def test_historical_broad_lookup_puts_saved_page_on_shared_ballot(lane, tmp_path, monkeypatch, source_state):
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.build_app_access import PendingBuildWorldAccess
    from application_state.agent_conversation.native_execution import NativeBuildSourceSettledV1
    from apps.live_control_server.services import build_pending_source, native_graph_reads, plan_jev_driver, plan_source_turn
    from apps.live_control_server.services.agent_turn_service import _ClaimFence
    from evals.negative_retrieval.related_page_probe import observe_related_page_owners

    saved_page_guards = []
    reopened = []
    recover = source_state in {"resume_app_only", "revoke_app_only"}
    app_only = recover or source_state == "no_corpus_head"
    read_pages = AgentConversationService.read_pending_app_pages
    guard_checkpoint = repository.guard_retrieval_checkpoint

    class StopAfterPage(Exception):
        pass

    def record_read_guards(service, *args, **kwargs):
        def record_guard(conn, turn, checkpoint):
            saved_page_guards.append(checkpoint)
            return guard_checkpoint(conn, turn, checkpoint)

        with monkeypatch.context() as patch:
            patch.setattr(repository, "guard_retrieval_checkpoint", record_guard)
            if recover and not reopened:
                requests = kwargs.pop("requests")
                assert len(requests) == 2
                update, fresh, error = read_pages(service, *args, requests=requests[:1], **kwargs)
                assert fresh and error is None
                return update, fresh, StopAfterPage()
            return read_pages(service, *args, **kwargs)

    monkeypatch.setattr(AgentConversationService, "read_pending_app_pages", record_read_guards)
    if source_state != "available":
        monkeypatch.delenv("DMB_SELECTIVE_PREPARATION", raising=False)
    if app_only:
        monkeypatch.setattr(plan_source_turn, "prepare", lambda world_id, *_args, **_kwargs: (
            None, t.NativeCorpusUnavailableV1(managed_world_id=world_id,
                failure_code="native_source_head_unavailable"),
        ))
    if source_state == "no_graph_head":
        monkeypatch.setattr(native_graph_reads, "prepare_query", lambda world_id, *_args, **_kwargs: (
            None, t.NativePlanQueryUnavailableV1(managed_world_id=world_id,
                reason="native_graph_head_unavailable"),
        ))
    if recover:
        from apps.live_control_server.services import pi_world_loop
        run = pi_world_loop.run_conversation

        async def run_and_recover(driver, **fields):
            try:
                return await run(driver, **fields)
            except StopAfterPage:
                adapter = driver.adapter
                current, error = adapter.fence.stop()
                assert error is None
                durable = adapter.service.inspect_turn(world_id=current.world_id, turn_id=current.turn_id)
                assert durable.graph_context_execution == current.graph_context_execution
                reopened.extend(durable.graph_context_execution.events)
                if source_state == "revoke_app_only":
                    adapter.pending_build_access = PendingBuildWorldAccess(current.world_id, lambda _: False)
                adapter.fence = _ClaimFence(adapter.service, durable, trace=adapter.trace,
                    pending_build_access=adapter.pending_build_access)
                adapter.context_capture.fence = adapter.fence

                def unexpected(*_args, **_fields):
                    pytest.fail("A committed App-only ballot retried dispatch or attempted Core preparation")

                with monkeypatch.context() as restart:
                    restart.setattr(plan_jev_driver, "PlanJevDispatch", unexpected)
                    restart.setattr(build_pending_source.PendingBuildSourcePreparation, "prepare", unexpected)
                    assert not build_pending_source.prepare_pending_native_source(adapter)
                    fresh = plan_jev_driver.PlanJevDriver(adapter, dialogue=driver.dialogue,
                        rules=driver.rules, settled_build=True)
                    # A recovered worker cannot reuse the stopped worker's document tool.
                    document = fields.pop("document", None)
                    if document is not None:
                        document.worker.close()
                    return await run(fresh, **fields)

        monkeypatch.setattr(pi_world_loop, "run_conversation", run_and_recover)

    def send(client, world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    with observe_related_page_owners() as page_operations:
        case = _fresh_case(
            lane, tmp_path, monkeypatch, None, True, False, False,
            requested_work="discuss", source_need="source_lookup", read_optional_page=True,
            cite_optional_page=True, finish_after_reads=True, capture_pending=True,
            extra_optional_pages=(("Optional inventory", "The supply cupboard lists two plates."),),
            message="Compare this page with the linen inventory and World records.",
            dispatch=send,
        )
    revoked = source_state == "revoke_app_only"
    assert [row["owner"] for row in page_operations] == (
        ["related_catalog_discovery"] + ["related_page_materialization"] * (1 if revoked else 2)
    )
    assert all(row["state"] == "returned" for row in page_operations)
    requests = [json.loads(call.content) for call in case.decisions.calls]
    events = case.turn.graph_context_execution.events
    kinds = {event.kind for event in events}
    observed, = [event for event in events if event.kind == "build_app_page_catalog_observed_v1"]
    assert observed.shared_ballot is True
    assert "current_page_only" in requests[0]["questions"]["source_need"]["criteria"]
    if source_state == "available":
        assert any(type(event) is NativeBuildSourceSettledV1 for event in events)
    assert len(requests) == 2
    assert not kinds & {"build_app_page_selection_authorized_v1",
                        "build_app_coverage_authorized_v1", "build_app_coverage_decided_v1"}
    assert not any("source_requirement" in request["questions"] for request in requests)
    if not recover:
        admitted, settled = saved_page_guards
        assert admitted is settled
    else:
        assert reopened and events[:len(reopened)] == reopened
    ballot = next(request for request in requests if "operation" in request["questions"])
    candidates = ballot["state"]["candidates"]
    assert any(candidate["kind"] == "Saved authored Worldbuilding page"
               and candidate["label"] == "Optional lore" for candidate in candidates)
    if app_only:
        assert all(candidate["kind"] == "Saved authored Worldbuilding page" for candidate in candidates)
        assert not kinds & {"native_build_source_settled_v1", "native_initial_source_search_authorized_v1",
                            "native_direct_source_authorized_v1", "native_body_read_authorized_v1"}
    if source_state == "no_graph_head":
        settlement, = [event for event in events if type(event) is NativeBuildSourceSettledV1]
        assert type(settlement.native_query) is t.NativePlanQueryUnavailableV1
        assert not any(candidate["kind"].startswith("Native Graph object") for candidate in candidates)

    reads = [event for event in events if isinstance(event, t.RelatedPageRead)]
    if revoked:
        assert case.response.status_code >= 400, case.response.text
        assert len(reads) == 1 and not case.writer.calls
        assert "native_read_batch_concluded_v1" not in kinds
        return
    assert case.response.status_code == 200, case.response.text
    assert "native_read_batch_concluded_v1" in kinds
    assert len(reads) == 2 and reads[0].selection_event_id == reads[1].selection_event_id
    assert reads[1].sequence == reads[0].sequence + 1
    claims = [row for row in case.turn.completion.answer_segments if row.kind == "related_page_claim"]
    assert [claim.read_id for claim in claims] == [read.read_id for read in reads]
    for claim, read in zip(claims, reads):
        opened = case.client.get(
            f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/related-pages/{claim.read_id}"
        )
        assert opened.status_code == 200, opened.text
        assert opened.json()["page"] == read.page.model_dump(mode="json")
        assert opened.json()["markdown"] == read.markdown
    assert {read.markdown for read in reads} == {
        "The linen inventory lists six towels.", "The supply cupboard lists two plates.",
    }


@pytest.mark.usefixtures("historical_app_ballot")
def test_saved_page_ballot_keeps_committed_prefix_when_second_read_fails(lane, tmp_path, monkeypatch):
    from apps.live_control_server.services import build_related_pages

    public_materialize = build_related_pages.materialize
    attempted = []

    def materialize(pointer):
        attempted.append(pointer)
        if len(attempted) == 2:
            raise ValueError("The second saved page no longer matches its observed revision")
        return public_materialize(pointer)

    def send(client, world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    monkeypatch.setattr(build_related_pages, "materialize", materialize)
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        requested_work="discuss", source_need="source_lookup", read_optional_page=True,
        finish_after_reads=True, capture_pending=True, dispatch=send,
        extra_optional_pages=(("Optional inventory", "The supply cupboard lists two plates."),),
    )
    assert case.response.status_code == 503, case.response.text
    assert case.turn.status == "interrupted" and not case.writer.calls
    events = case.turn.graph_context_execution.events
    read, = [event for event in events if isinstance(event, t.RelatedPageRead)]
    assert len(attempted) == 2 and read.page.document_id == attempted[0].document_id
    assert not any(event.kind == "native_read_batch_concluded_v1" for event in events)


@pytest.mark.parametrize("replace_checkpoint", [False, True])
@pytest.mark.usefixtures("historical_app_ballot")
def test_saved_page_ballot_guards_the_next_native_grant(
    lane, application_state_dsn, tmp_path, monkeypatch, replace_checkpoint,
):
    import psycopg
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.native_reads import authorize_direct_sources_locked
    from apps.live_control_server.services import agent_turn_trace

    traces, grants, guarded = [], [], []
    monkeypatch.setattr(agent_turn_trace, "emit_baseline_trace_log",
                        lambda trace: traces.append(agent_turn_trace.retained_trace_payload(trace)))
    append = AgentConversationService._pending_native_read_operation
    guard = repository.guard_retrieval_checkpoint

    def track_guard(conn, turn, checkpoint):
        if type(turn.graph_context_execution.events[-1]) is t.RelatedPageRead:
            guarded.append(turn.turn_id)
        return guard(conn, turn, checkpoint)

    def after_page_read(service, world, conversation, turn_id, *, producer, **fields):
        handoff = fields.get("checkpoint_handoff")
        if producer is authorize_direct_sources_locked and handoff is not None and handoff.committed is not None:
            turn, _ = handoff.committed
            if type(turn.graph_context_execution.events[-1]) is t.RelatedPageRead:
                grants.append(turn_id)
                if replace_checkpoint:
                    with psycopg.connect(application_state_dsn, options="-c lock_timeout=1000") as conn:
                        assert conn.execute(
                            "UPDATE agent.plan_execution_checkpoint SET revision=revision "
                            "WHERE turn_id=%s RETURNING turn_id", (turn_id,),
                        ).fetchone() == (turn_id,)
        return append(service, world, conversation, turn_id, producer=producer, **fields)

    def send(client, world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    monkeypatch.setattr(repository, "guard_retrieval_checkpoint", track_guard)
    monkeypatch.setattr(AgentConversationService, "_pending_native_read_operation", after_page_read)
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        native_body="direct_support", direct_source="full-document", requested_work="discuss",
        read_optional_page=True, finish_after_reads=True, capture_pending=True, dispatch=send,
    )
    assert grants == [case.turn.turn_id] and guarded == grants
    grant, = [row for trace in traces for row in trace.get("app_storage", ())
              if row["operation"] == "authorize_native_direct_sources"]
    assert "turn_decode_validation" not in grant["metrics"]
    kinds = [event.kind for event in case.turn.graph_context_execution.events]
    if replace_checkpoint:
        assert case.response.status_code == 503 and not case.writer.calls
        assert "build_related_page_read_v1" in kinds and "native_direct_source_authorized_v1" not in kinds
    else:
        assert case.response.status_code == 200, case.response.text
        assert kinds[kinds.index("build_related_page_read_v1") + 1] == "native_direct_source_authorized_v1"
        assert "native_direct_source_observed_v1" in kinds and len(case.writer.calls) == 1


@pytest.mark.usefixtures("historical_app_ballot")
def test_saved_page_ballot_refuses_replaced_checkpoint_during_io(
    lane, application_state_dsn, tmp_path, monkeypatch,
):
    import psycopg
    from apps.live_control_server.services import build_related_pages

    public_materialize = build_related_pages.materialize
    rewrites = []

    def materialize(pointer):
        snapshot = public_materialize(pointer)
        with psycopg.connect(application_state_dsn, options="-c lock_timeout=1000") as conn:
            rewritten = conn.execute(
                "UPDATE agent.plan_execution_checkpoint c SET revision=c.revision "
                "FROM agent.turn t WHERE c.turn_id=t.turn_id AND t.world_id=%s AND t.status='running' "
                "RETURNING c.turn_id",
                (pointer.world_id,),
            ).fetchone()
            assert rewritten is not None
            rewrites.append(rewritten[0])
        return snapshot

    def send(client, world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    monkeypatch.setattr(build_related_pages, "materialize", materialize)
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        requested_work="discuss", source_need="source_lookup", read_optional_page=True,
        finish_after_reads=True, capture_pending=True, dispatch=send,
    )
    assert rewrites == [case.turn.turn_id]
    assert case.response.status_code == 503 and not case.writer.calls
    assert case.turn.status == "interrupted"
    assert not any(isinstance(event, t.RelatedPageRead) for event in case.turn.graph_context_execution.events)


@pytest.mark.parametrize('outcome', ['complete', 'second-page-unavailable', 'interrupted', 'revoked', 'initial-interrupted'])
@pytest.mark.usefixtures("historical_app_ballot")
def test_saved_pages_and_passage_grants_share_one_commit(lane, application_state_dsn, tmp_path, monkeypatch, outcome):
    import psycopg

    from application_state.agent_conversation.build_app_access import PendingBuildWorldAccess
    from application_state.agent_conversation.native_corpus import (
        NativeBodyReadAuthorizedV1, NativeBodyReadObservedV1, NativeBodySearchObservedV1,
        NativeInitialSourceSearchAuthorizedV1,
    )
    from application_state.agent_conversation.native_retrieval import NativeRetrievalAuthorizedV1
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from apps.live_control_server.services import agent_turn_trace, build_related_pages
    from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

    traces, pages, issued, opened = [], [], [], []
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log', traces.append)
    materialize = build_related_pages.materialize
    select = NativeBodyNavigation.select
    open_body = native_corpus_source.read_native_corpus_member
    access = PendingBuildWorldAccess.__call__
    capture_search = NativeBodyNavigation._capture_search
    initial_reads = []

    def check_initial_grant(navigation, grant, world_id, context):
        current = navigation.adapter.fence.turn
        durable = navigation.adapter.service.inspect_turn(world_id=world_id, turn_id=current.turn_id)
        assert type(grant) is NativeInitialSourceSearchAuthorizedV1
        assert durable.graph_context_execution.events[-1] == grant
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute('SELECT turn_id FROM agent.turn WHERE turn_id=%s FOR UPDATE NOWAIT',
                (current.turn_id,)).fetchone() == (current.turn_id,)
        initial_reads.append(grant.event_id)
        if outcome == 'initial-interrupted':
            raise RuntimeError('Injected stop after the initial discovery grant')
        return capture_search(navigation, grant, world_id, context)

    def read_page(pointer):
        pages.append(pointer.document_id)
        if outcome == 'second-page-unavailable' and len(pages) == 2:
            raise ValueError('Second selected page revision unavailable')
        return materialize(pointer)

    def check_access(owner, conn, turn, selected_pages):
        if outcome == 'revoked' and len(pages) == 2 and selected_pages:
            return False
        return access(owner, conn, turn, selected_pages)

    def check_grants(navigation, handles, *, admitted_passages=(), **fields):
        if handles[0].startswith('native-body:'):
            assert admitted_passages
            current = navigation.adapter.fence.turn
            durable = navigation.adapter.service.inspect_turn(world_id=current.world_id, turn_id=current.turn_id)
            events = durable.graph_context_execution.events
            start = len(events) - len(admitted_passages)
            assert tuple(events[start:]) == admitted_passages
            assert [event.page.document_id for event in events[start-2:start]] == pages
            issued.append(durable.turn_id)
            if outcome == 'interrupted':
                raise RuntimeError('Injected stop after the combined commit')
        if admitted_passages:
            fields['admitted_passages'] = admitted_passages
        return select(navigation, handles, **fields)

    def check_lock_before_core(**fields):
        turn_id, = issued
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute('SELECT turn_id FROM agent.turn WHERE turn_id=%s FOR UPDATE NOWAIT',
                (turn_id,)).fetchone() == (turn_id,)
        opened.append(turn_id)
        return open_body(**fields)

    def send(client, world, body, _decisions):
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)

    monkeypatch.setattr(build_related_pages, 'materialize', read_page)
    monkeypatch.setattr(PendingBuildWorldAccess, '__call__', check_access)
    monkeypatch.setattr(NativeBodyNavigation, '_capture_search', check_initial_grant)
    monkeypatch.setattr(NativeBodyNavigation, 'select', check_grants)
    monkeypatch.setattr(native_corpus_source, 'read_native_corpus_member', check_lock_before_core)
    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
        requested_work='discuss', read_optional_page=True, native_body='direct_support',
        direct_source='lexical-then-page-and-passage', finish_after_reads=True,
        capture_pending=True, cite_optional_page=True, dispatch=send,
        extra_optional_pages=(('Optional inventory', 'Two plates.'),))
    events = case.turn.graph_context_execution.events
    reads = [event for event in events if type(event) is t.RelatedPageRead]
    grants = [event for event in events if type(event) is NativeBodyReadAuthorizedV1]
    observations = [event for event in events if type(event) is NativeBodyReadObservedV1]
    scopes = [row for trace in traces for row in trace.get('app_storage', ())]
    assert all(row['operation'] != 'authorize_native_body_reads' for row in scopes)
    initial, = [event for event in events if type(event) is NativeInitialSourceSearchAuthorizedV1]
    assert initial_reads == [initial.event_id]
    if outcome == 'initial-interrupted':
        assert case.response.status_code == 503 and not case.writer.calls and not reads and not grants
        assert not any(type(event) in (NativeBodySearchObservedV1, NativeRetrievalAuthorizedV1) for event in events)
        before = len(case.decisions.calls)
        assert case.client.post('/api/live/agent/turn', json=case.request).status_code == 409
        assert len(case.decisions.calls) == before and initial_reads == [initial.event_id]
        return
    discovery, = [event for event in events if type(event) is NativeBodySearchObservedV1]
    ballot, = [event for event in events if type(event) is NativeRetrievalAuthorizedV1]
    assert discovery.authorization_event_id == initial.event_id
    assert initial.sequence < discovery.sequence < ballot.sequence
    if outcome == 'complete':
        assert case.response.status_code == 200 and opened == issued == [case.turn.turn_id]
        assert len(reads) == 2 and len(grants) == len(observations) == 1
        from hashlib import sha256

        passage, = observations
        citation_index, = [index for index, citation in enumerate(case.turn.completion.native_body_citations)
                           if citation.read_event_id == passage.event_id]
        prefix = f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}'
        citation = case.client.get(f'{prefix}/native-body-excerpts/{citation_index}')
        assert citation.status_code == 200, citation.text
        assert sha256(citation.json()['content'].encode()).hexdigest() == passage.excerpt.excerpt_sha256
        for page in reads:
            citation = case.client.get(f'{prefix}/related-pages/{page.read_id}')
            assert citation.status_code == 200, citation.text
            assert citation.json()['markdown'] == page.markdown
        return
    assert case.response.status_code == 503 and not case.writer.calls and not opened and not observations
    if outcome == 'interrupted':
        assert len(reads) == 2 and len(grants) == 1 and issued == [case.turn.turn_id]
        before = len(case.decisions.calls)
        retry = case.client.post('/api/live/agent/turn', json=case.request)
        assert retry.status_code == 409 and len(case.decisions.calls) == before
        assert issued == [case.turn.turn_id] and len(pages) == 2
    else:
        assert len(reads) == int(outcome == 'second-page-unavailable') and not grants and not issued


def test_anchored_discussion_skips_discovery_of_linked_saved_mechanics(lane, tmp_path, monkeypatch):
    from apps.live_control_server.services import plan_source_turn

    monkeypatch.setattr(plan_source_turn, "prepare_source_and_graph",
        lambda *_args, **_kwargs: pytest.fail("Anchored Build prepared sources or Graph"))
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        message="Let's brainstorm this creature.", requested_work="discuss",
        saved_statblock="associated", source_need="anchored", read_optional_page=True, capture_pending=True,
        anchored_bound_only=True,
    )
    assert case.response.status_code == 200, case.response.text
    assert len(case.decisions.calls) == 1
    assert not any(event.kind in ("build_saved_statblock_read_v1", "build_related_page_read_v1")
                   for event in case.turn.graph_context_execution.events)


@pytest.mark.parametrize("editor_mounted", [False, True])
def test_benchmark_captures_consecutive_mounted_build_turns(lane, tmp_path, monkeypatch, editor_mounted):
    from evals.buddy_benchmark import workflow

    thread_id = str(uuid4())
    draft_request = "Draft a playable variant in this conversation for review."
    template = {}
    snapshot = None

    def first(client, world, body):
        nonlocal snapshot
        template.update((key, value) for key, value in body.items() if key not in {"message", "conversation_baseline"})
        if editor_mounted:
            from application_state.agent_conversation.build_draft_context import BuildDraftSnapshotV1
            work = body["primary_work"]
            page = get_workspace_document_snapshot(tmp_path, work["object_id"])
            snapshot = BuildDraftSnapshotV1(world_id=world, document_id=work["object_id"],
                registry_revision=page.loaded_revision, content_sha256=page.content_sha256,
                visibility=page.record.visibility_state, draft_markdown=page.markdown,
                draft_sha256=page.content_sha256, editor_sha256="c" * 64, draft_generation=0)
        return workflow.capture_case(client, world, template, {"question": body["message"]},
                                     tmp_path / "first-capture", build_thread_id=thread_id, build_editor_snapshot=snapshot)

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        message="Let's brainstorm a variant of this creature.",
        requested_work=lambda message: "draft_in_conversation" if message == draft_request else "discuss",
        saved_statblock="associated", dispatch=first,
    )
    from unittest.mock import Mock
    from apps.live_control_server.services import native_graph_inspection

    fresh_pdf_reads = Mock(wraps=native_graph_inspection.statblock_pdf_support)
    monkeypatch.setattr(native_graph_inspection, "statblock_pdf_support", fresh_pdf_reads)
    for index, question in enumerate((
        "Could it negotiate?",
        "What choice could I offer the players?",
        "Keep the Dust Walker in conflict with it.",
        draft_request,
    ), start=2):
        response = workflow.capture_case(
            case.client, case.world, template, {"question": question},
            tmp_path / f"capture-{index}", build_thread_id=thread_id,
            expected_conversation_id=str(case.turn.conversation_id), build_editor_snapshot=snapshot,
        )
        assert response.status_code == 200, response.text
    history = case.client.get(f"/api/live/agent/worlds/{case.world}/conversation").json()
    assert len(history["turns"]) == 5
    if editor_mounted:
        for capture in (tmp_path / "first-capture", tmp_path / "capture-5"):
            request = json.loads((capture / "request.json").read_text())
            before_name = "fresh-history" if capture.name == "first-capture" else "history-before"
            before = json.loads((capture / f"{before_name}.json").read_text())["body"]
            assert request["build_draft_context"]["expected_pointer_revision"] == before["pointer_revision"]
            assert request["build_draft_context"]["conversation_id"] == before["active_conversation_id"]
            assert request["build_draft_context"]["snapshot"]["draft_markdown"] == snapshot.draft_markdown
    service = AgentConversationService()
    turns = [service.inspect_turn(world_id=case.world, turn_id=UUID(row["turn_id"])) for row in history["turns"]]
    from application_state.agent_conversation.build_saved_statblock import BuildSavedStatblockReadV1

    reads = [[event for event in turn.graph_context_execution.events
        if isinstance(event, BuildSavedStatblockReadV1)] for turn in turns]
    assert all(len(events) == 1 for events in reads)
    initial_pin = reads[0][0].pdf_support.scope.revision_id
    from application_state.agent_conversation.build_pending_native import read_source_authority
    current_pin = read_source_authority(
        turns[1].graph_context_receipt, turns[1].graph_context_execution,
    ).revision_id
    assert initial_pin != current_pin
    assert fresh_pdf_reads.call_count == 1
    assert fresh_pdf_reads.call_args.args[0].graph_revision == current_pin
    assert reads[1][0].reused_from_turn_id is None
    assert all(events[0].pdf_support.scope.revision_id == current_pin for events in reads[1:])
    assert all(events[0].reused_from_turn_id is not None for events in reads[2:])
    assert all(turn.conversation_id == case.turn.conversation_id for turn in turns)
    assert service.conversation_draft_turn_ids(case.world, case.turn.conversation_id,
        [turn.turn_id for turn in turns]) == {turns[-1].turn_id}
    root = f"/api/live/agent/worlds/{case.world}/conversations/{case.turn.conversation_id}"
    draft_path = f"{root}/drafts/{turns[-1].turn_id}"
    draft = case.client.get(draft_path)
    review_id, = draft.json()["variant_review_ids"]
    review = case.client.get(f"{draft_path}/variant-reviews/{review_id}").json()
    assert review["base_locator"]["revision_id"] == "rev_meatmind"
    from tests.test_statblock_acceptance_reconciliation import _definition

    base = _definition().model_dump(mode="json")
    new_rule = base["rule_elements"][0] | {"key": "truce", "name": "Terms of Truce", "costs": []}
    assert review["definition"] == base | {"rule_elements": [*base["rule_elements"], new_rule]}
    assert review["saved"] is False
    from tests.application_state.test_conversation_drafts import _check_variant_response_loss

    _check_variant_response_loss(
        service, {"world_id": case.world, "conversation_id": case.turn.conversation_id,
                  "turn_id": turns[-1].turn_id}, monkeypatch, case.client.app, draft_path,
        existing_review=UUID(review_id), existing_definition=review["definition"], mounted_client=case.client,
    )
    from apps.live_control_server.services.workspace_document_registry import get_workspace_document
    from tests.test_authored_page_database_cutover import save

    page_id = template["primary_work"]["object_id"]
    page = get_workspace_document(tmp_path, page_id)
    preceding = get_workspace_document_snapshot(tmp_path, page_id)
    assert preceding.content_sha256 == template["primary_work"]["expected_content_sha256"]
    href = (
        f"/statblock?world={case.world}&conversation={case.turn.conversation_id}"
        f"&turn={turns[-1].turn_id}&variantReview={review_id}"
    )
    edited = preceding.markdown.rstrip() + f"\n\n[Open saved statblock variant]({href})\n"
    result, _ = save(tmp_path, page, edited)
    reopened = get_workspace_document_snapshot(tmp_path, page_id)
    assert reopened.loaded_revision == result.committed_record.revision
    assert reopened.markdown == edited
    assert reopened.markdown.count(href) == 1
    saved_variant = case.client.get(f"{draft_path}/variant-reviews/{review_id}/saved")
    assert saved_variant.status_code == 200, saved_variant.text
    assert saved_variant.json()["locator"]["revision_id"] == "rev_variant01"



def test_followup_reoffers_only_the_bound_statblock_on_the_same_page(lane, tmp_path, monkeypatch):
    from application_state.agent_conversation.build_saved_statblock import BuildSavedStatblockReadV1
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        message="Let's brainstorm a variant of this creature.",
        requested_work="discuss", saved_statblock="associated",
    )
    previous = case.turn
    read, = [event for event in previous.graph_context_execution.events
             if isinstance(event, BuildSavedStatblockReadV1)]
    current = previous.model_copy(update={"sequence": previous.sequence + 1})
    driver = object.__new__(PlanJevDriver)
    driver.statblock_world = case.world
    from application_state.agent_conversation.types import BuildAuthoredReferencesCapturedV1
    capture, = [event for event in previous.graph_context_execution.events
                if isinstance(event, BuildAuthoredReferencesCapturedV1)]
    reference, = capture.references.references
    entry = (reference.label, read.draft_id, read.locator, reference)
    calls = []

    def list_turns(world, conversation, **kwargs):
        calls.append((world, conversation, kwargs))
        return [previous]

    driver.adapter = SimpleNamespace(
        fence=SimpleNamespace(turn=current), service=SimpleNamespace(list_turns=list_turns),
    )
    monkeypatch.setattr(driver, "_published_statblock_reference", lambda draft, locator: reference)
    assert driver._prior_bound_statblock() == (entry,)
    assert calls == [(case.world, current.conversation_id, {"limit": 12, "before_sequence": current.sequence})]

    execution = previous.graph_context_execution
    action = execution.policy.action
    unselected_action = action.model_copy(update={
        "intent": action.intent.model_copy(update={"authored_references": None}),
    })
    discussion = previous.model_copy(update={
        "sequence": current.sequence,
        "graph_context_execution": execution.model_copy(update={
            "policy": execution.policy.model_copy(update={"action": unselected_action}),
            "events": tuple(event for event in execution.events
                            if not isinstance(event, (BuildSavedStatblockReadV1, BuildAuthoredReferencesCapturedV1))),
        }),
    })
    driver.adapter.fence.turn = current.model_copy(update={"sequence": current.sequence + 1})
    driver.adapter.service.list_turns = lambda *_args, **_kwargs: [previous, discussion]
    assert driver._prior_bound_statblock() == (entry,)
    assert read.association_anchor is not None
    with monkeypatch.context() as drift:
        drift.setattr(driver, "_current_statblock_anchor", lambda *_: read.association_anchor.model_copy(
            update={"association_id": uuid4()},
        ))
        assert driver._prior_bound_statblock() == ()

    intervening_selection = discussion.model_copy(update={
        "graph_context_execution": discussion.graph_context_execution.model_copy(update={
            "events": (*discussion.graph_context_execution.events, capture),
        }),
    })
    driver.adapter.service.list_turns = lambda *_args, **_kwargs: [previous, intervening_selection]
    assert driver._prior_bound_statblock() == ()

    empty_selection = action.intent.authored_references.model_copy(update={"references": ()})
    empty_action = action.model_copy(update={
        "intent": action.intent.model_copy(update={"authored_references": empty_selection}),
    })
    discussion_execution = discussion.graph_context_execution
    cleared = discussion.model_copy(update={
        "graph_context_execution": discussion_execution.model_copy(update={
            "policy": execution.policy.model_copy(update={"action": empty_action}),
        }),
    })
    driver.adapter.service.list_turns = lambda *_args, **_kwargs: [previous, cleared]
    assert driver._prior_bound_statblock() == ()

    driver.adapter.fence.turn = current
    driver.adapter.service.list_turns = list_turns
    monkeypatch.setattr(driver, "_published_statblock_reference", lambda draft, locator: None)
    assert driver._prior_bound_statblock() == ()

    from application_state.agent_conversation.rules_authority_reads import MixedCompletedTurnV1
    driver.adapter.service.list_turns = lambda *_args, **_kwargs: [MixedCompletedTurnV1.model_construct()]
    assert driver._prior_bound_statblock() == ()
    driver.adapter.service.list_turns = list_turns

    work = current.graph_context_receipt.work_context
    changed_basis = work.source_basis.model_copy(update={"source_revision": 99, "document_id": uuid4()})
    changed_work = work.model_copy(update={"source_basis": changed_basis})
    changed_receipt = current.graph_context_receipt.model_copy(update={"work_context": changed_work})
    driver.adapter.fence.turn = current.model_copy(update={"graph_context_receipt": changed_receipt})
    monkeypatch.setattr(driver, "_published_statblock_reference", lambda *_: pytest.fail("Changed page must not resolve mechanics"))
    assert driver._prior_bound_statblock() == ()


def test_referenced_statblock_excludes_historical_graph_reference(monkeypatch):
    from application_state.world_mechanics import service as associations
    from apps.live_control_server.services import world_creature_selection
    from apps.live_control_server.services.plan_jev_driver import PlanJevDriver

    driver = object.__new__(PlanJevDriver)
    driver.statblock_world = "fixture-world"
    target = SimpleNamespace(node_id="ent:fixture", matches_association_target=lambda _: True)
    record = SimpleNamespace(request=SimpleNamespace(target=target, draft_id="draft"),
                             proof=SimpleNamespace(locator="current mechanics"))
    monkeypatch.setattr(associations, "list_current", lambda **kwargs: [record])
    monkeypatch.setattr(world_creature_selection, "catalog", lambda *args, **kwargs: SimpleNamespace(
        native_world_id="fixture-world", binding_version=1, revision_id="rev:old",
        head_revision_id="rev:current", targets=(target,),
    ))
    reference = AuthoredGraphReferenceV1(
        managed_world_id="fixture-world", native_world_id="fixture-world", binding_version=1,
        graph_revision="rev:old", node_id="ent:fixture", label="Fixture",
    )
    assert driver._referenced_statblocks((reference,)) == []


@pytest.mark.parametrize("variant_validation", ["valid", "warnings", "invalid", None, "malformed", "mismatched"])
def test_ordinary_build_attaches_variant_review_to_conversation_draft(
    lane, tmp_path, monkeypatch, variant_validation, application_state_dsn,
):
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        message="Draft the Meat Mind variant in this conversation for review.",
        requested_work="draft_in_conversation", saved_statblock="associated",
        variant_validation=variant_validation,
    )
    root = f"/api/live/agent/worlds/{case.world}/conversations/{case.turn.conversation_id}"
    draft_path = f"{root}/drafts/{case.turn.turn_id}"
    draft = case.client.get(draft_path)
    assert draft.status_code == 200, draft.text
    messages = case.client.get(f"/api/live/agent/worlds/{case.world}/conversations/active/messages")
    assert messages.status_code == 200, messages.text
    row = messages.json()["messages"][-1]
    assert row["turn_id"] == str(case.turn.turn_id)
    assert row.get("variant_draft_reviewed") is (True if variant_validation in {"valid", "warnings"} else None)
    if variant_validation not in {"valid", "warnings"}:
        assert draft.json()["markdown"]
        assert not draft.json().get("variant_review_ids")
        return
    review_id, = draft.json()["variant_review_ids"]
    reviewed = case.client.get(f"{draft_path}/variant-reviews/{review_id}")
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["base_locator"]["revision_id"] == "rev_meatmind"

    definition = reviewed.json()["definition"]
    markdown = draft.json()["markdown"]
    assert markdown.startswith(f"# {definition['identity']['name']}\n")
    assert all(rule["rules_text"] in markdown for rule in definition["rule_elements"])
    assert markdown != case.turn.assistant_text
    # Editing the draft invalidates the associated review and its chat projection.
    edited = case.client.put(draft_path, json={"expected_revision": 1, "markdown": markdown + "\nEdited."})
    assert edited.status_code == 200, edited.text
    assert "variant_review_ids" not in edited.json()
    reopened = case.client.get(f"/api/live/agent/worlds/{case.world}/conversations/active/messages")
    assert reopened.status_code == 200, reopened.text
    assert "variant_draft_reviewed" not in reopened.json()["messages"][-1]

    # When the newer revision gains its own review, the chat can present it.
    from uuid import uuid4

    import psycopg

    from application_state.agent_conversation.conversation_variant_save import store_review

    with psycopg.connect(application_state_dsn) as conn:
        store_review(
            conn, world_id=case.world, conversation_id=case.turn.conversation_id,
            turn_id=case.turn.turn_id, revision=2, review_id=uuid4(),
            definition=definition, base_locator=reviewed.json()["base_locator"],
        )
    reopened = case.client.get(f"/api/live/agent/worlds/{case.world}/conversations/active/messages")
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["messages"][-1]["variant_draft_reviewed"] is True


def test_requested_chat_draft_is_persisted_by_ordinary_build(lane, tmp_path, monkeypatch):
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        message="Write an editable Markdown draft in chat for review.",
        requested_work="draft_in_conversation",
    )
    light = case.client.get(f"/api/live/agent/worlds/{case.world}/conversations/active/messages")
    assert light.status_code == 200, light.text
    assert light.json()["messages"][-1]["conversation_draft_available"] is True
    assert case.service.conversation_draft_turn_ids(
        case.world, case.turn.conversation_id, [case.turn.turn_id],
    ) == {case.turn.turn_id}, (
        type(case.turn).__name__, type(case.turn.completion).__name__,
        [getattr(event, "requested_work", None) for event in case.turn.graph_context_execution.events
         if hasattr(event, "requested_work")],
    )
    root = f"/api/live/agent/worlds/{case.world}/conversation"
    history = case.client.get(root, params={"include_turn_correlation": True})
    assert history.status_code == 200, history.text
    page = history.json()
    turn = page["turns"][-1]
    assert turn["conversation_draft_available"] is True
    draft = case.client.get(
        f"{root}s/{page['conversation_id']}/drafts/{turn['turn_id']}"
    )
    assert draft.status_code == 200, draft.text
    assert draft.json() == {"revision": 1, "markdown": turn["assistant_text"]}


def test_brainstorm_stays_in_chat_without_creating_a_draft(lane, tmp_path, monkeypatch):
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        message="Let's brainstorm how a clockwork fox could help the Lantern Market.",
        requested_work="discuss",
    )
    light = case.client.get(f"/api/live/agent/worlds/{case.world}/conversations/active/messages")
    assert light.status_code == 200, light.text
    assert "conversation_draft_available" not in light.json()["messages"][-1]
    assert case.service.conversation_draft_turn_ids(
        case.world, case.turn.conversation_id, [case.turn.turn_id],
    ) == set()
    response = case.client.get(
        f"/api/live/agent/worlds/{case.world}/conversation",
        params={"include_turn_correlation": True},
    )
    assert response.status_code == 200, response.text
    reply = response.json()["turns"][-1]
    assert "conversation_draft_available" not in reply
    assert not case.turn.completion.collaboration
    assert not any(
        getattr(event, "operation", None) == "propose_build_insertion"
        for event in case.turn.graph_context_execution.events
    )


def test_selected_mechanics_are_available_without_repeating_the_artifact_name(lane, tmp_path, monkeypatch):
    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
        message="Let's brainstorm why it wants freedom and whether the party could negotiate.",
        saved_statblock="associated")
    response = case.client.get(f"/api/live/agent/worlds/{case.world}/conversations/active/messages")
    assert response.status_code == 200
    references = response.json()["messages"][-1]["saved_statblocks"]
    assert [(ref["name"], ref["revision_id"]) for ref in references] == [("Meat Mind", "rev_meatmind")]


def test_variant_markdown_preserves_cross_references_and_armor_profiles():
    from apps.live_control_server.services.conversation_variant_markdown import render_variant_markdown
    from tests.test_statblock_acceptance_reconciliation import _definition

    base = _definition()
    data = base.model_dump(mode="json")
    data["defenses"]["armor_classes"] = [
        {"key": "base", "default": True, "value": 16},
        {"key": "shell", "default": False, "value": 19, "condition": "While concealed"},
    ]
    data["resources"] = [{"key": "charge_pool", "name": "Charge", "maximum": 2, "refresh": "At dawn"}]
    rule = data["rule_elements"][0]
    rule["usage"] = {"kind": "manual", "resource_key": "charge_pool"}
    markdown = render_variant_markdown(type(base).model_validate(data))

    assert "**Armor class** 16 (default)" in markdown
    assert "**Armor class** 19 (alternate) (While concealed)" in markdown
    assert "**Resources** Key: charge_pool; Maximum: 2; Name: Charge; Refresh: At dawn" in markdown
    assert "**Use** Kind: manual; Resource key: charge_pool" in markdown
    assert f"**Rule reference** `{rule['key']}`" in markdown


@pytest.mark.parametrize("sibling", [False, True])
def test_variant_correction_creates_a_new_review_without_saving(lane, tmp_path, monkeypatch, sibling):
    from copy import deepcopy
    from datetime import datetime, timezone
    from application_state.agent_conversation.conversation_variant_save import approval_handoff
    from application_state.agent_conversation import conversation_drafts
    from application_state.unit_of_work import unit_of_work

    if sibling:
        def with_alternative(conn, *, markdown, **scope):
            return conversation_drafts.create_drafts(conn, **scope, passages=[markdown, "Alternative"])[0]

        monkeypatch.setattr(conversation_drafts, "create_draft", with_alternative)

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        message="Draft the Meat Mind variant in this conversation for review.",
        requested_work="draft_in_conversation", saved_statblock="associated",
    )
    root = f"/api/live/agent/worlds/{case.world}/conversations/{case.turn.conversation_id}"
    draft_path = f"{root}/drafts/{case.turn.turn_id}"
    draft = case.client.get(draft_path).json()
    review_id, = draft["variant_review_ids"]
    prior_path = f"{draft_path}/variant-reviews/{review_id}"
    prior = case.client.get(prior_path).json()
    target = prior["definition"]["rule_elements"][-1]
    revised = target["rules_text"] + " This only happens after the warning."
    correction = {"expected_revision": 1, "replacements": [{
        "rule_key": target["key"], "field": "rules_text",
        "replace_exact": target["rules_text"], "with_text": revised,
    }]}
    original_approval_time = datetime.now(timezone.utc)
    if sibling:
        response = case.client.put(draft_path + "?draft_number=2", json={
            "expected_revision": 2, "markdown": "Alternative changed"})
        assert response.json()["revision"] == 3
        messages = case.client.get(f"/api/live/agent/worlds/{case.world}/conversations/active/messages")
        assert messages.json()["messages"][-1]["variant_draft_reviewed"] is True
        primary = case.turn.provenance.primary_work
        with unit_of_work() as conn:
            approval = approval_handoff(conn, world_id=case.world, conversation_id=case.turn.conversation_id,
                prior_to=case.turn.sequence+1, page_id=primary.object_id, page_kind=primary.kind,
                accepted_at=original_approval_time)
        assert approval["status"] == "ready" and str(approval["review_id"]) == review_id
    result = case.client.put(prior_path, json=correction)
    assert result.status_code == 200, result.text
    successor = result.json()
    assert successor["revision"] == (4 if sibling else 2)
    assert successor["review_id"] != review_id
    assert case.client.get(prior_path).json() == prior
    successor_path = f"{draft_path}/variant-reviews/{successor['review_id']}"
    review = case.client.get(successor_path).json()
    expected = deepcopy(prior)
    expected["revision"] = successor["revision"]
    expected["definition"]["rule_elements"][-1]["rules_text"] = revised
    assert review == expected
    assert case.client.get(successor_path + "/saved").status_code == 404
    assert case.client.post(prior_path + "/confirm").status_code == 409
    assert case.client.put(prior_path, json=correction).status_code == 409
    new_draft = case.client.get(draft_path).json()
    assert new_draft["variant_review_ids"] == [successor["review_id"]]
    assert revised in new_draft["markdown"]
    primary = case.turn.provenance.primary_work
    target_scope = dict(
        world_id=case.world, conversation_id=case.turn.conversation_id,
        prior_to=case.turn.sequence + 1, page_id=primary.object_id, page_kind=primary.kind,
    )
    with unit_of_work() as conn:
        assert approval_handoff(conn, **target_scope, accepted_at=original_approval_time) == {"status": "stale"}
        fresh = approval_handoff(conn, **target_scope, accepted_at=datetime.now(timezone.utc))
    assert fresh["status"] == "ready"
    assert str(fresh["review_id"]) == successor["review_id"]
    edited = case.client.put(draft_path, json={
        "expected_revision": successor["revision"], "markdown": new_draft["markdown"] + "\nUnreviewed edit.",
    })
    assert edited.status_code == 200, edited.text
    with unit_of_work() as conn:
        assert approval_handoff(conn, **target_scope, accepted_at=datetime.now(timezone.utc)) == {"status": "stale"}


def test_variant_exact_correction_rejects_overlapping_matches():
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services.conversation_variant_save import (
        VariantTextReplacement, apply_variant_text_corrections,
    )

    definition = {"rule_elements": [{"key": "fixture", "rules_text": "aaa"}]}
    edit = VariantTextReplacement(rule_key="fixture", field="rules_text", replace_exact="aa", with_text="b")
    with pytest.raises(ApplicationStateConflictError, match="one exact rule passage"):
        apply_variant_text_corrections(definition, [edit])


def test_standalone_page_intent_preserves_the_page_owner_boundary(lane, tmp_path, monkeypatch):
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        message="Create a standalone lore page about the Glass Regent.",
        requested_work="review_lore_page",
        source_need="anchored",
    )
    selection, = [
        event for event in case.turn.graph_context_execution.events
        if isinstance(event, t.BuildRequestedWorkResolutionV1)
    ]
    assert selection.requested_work == "review_lore_page"
    assert selection.resolution["barrier"] is None
    draft = case.turn.completion.collaboration
    assert draft.kind == "lore_page"
    assert draft.destination.title == "Glass Regent"
    assert not case.turn.completion.answer_segments



def test_anchored_lore_label_on_eager_graph_route_preserves_related_context(lane, tmp_path, monkeypatch):
    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        message="Create a page for Glass Regent.",
        requested_work="review_lore_page_from_conversation",
        source_need="anchored",
        read_optional_page=True,
    )
    assert case.turn.completion.collaboration.kind == "lore_page"
    from application_state.agent_conversation import build_related_pages

    execution = case.turn.graph_context_execution
    assert build_related_pages.project(execution) is not None
    assert not any(isinstance(event, t.BuildPriorBodyEvidenceAdmittedV1) for event in execution.events)


@pytest.mark.parametrize("carry,synthesis", [
    (None, "Create a page for Glass Regent."),
    ("anchored", "Create a page for Glass Regent."),
    ("uncertain", "Create a page for Glass Regent."),
    ("anchored", "Create the page about Glass Regent"),
])
def test_ordinary_populated_lore_draft_reopens_its_exact_passages(lane, tmp_path, monkeypatch, carry, synthesis):
    from application_state.agent_conversation.native_corpus import acquired_body_reads

    from evals.buddy_benchmark import workflow

    thread_id, template = str(uuid4()), {}

    def first(client, world, body):
        body["client_thread_id"] = thread_id
        template.update((key, value) for key, value in body.items() if key != "message")
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, False, False, False,
        message="Create a blank page for Glass Regent.",
        requested_work=lambda message: "review_lore_page_from_conversation" if message == synthesis else "review_lore_page",
        native_body="direct_support", dispatch=first, lore_limitation=True,
        source_need=lambda message: carry if message == synthesis else "source_lookup",
    )
    blank = case.turn
    assert not blank.completion.answer_segments
    response = workflow.capture_case(
        case.client, case.world, template,
        {"question": "Create a page for Glass Regent and populate it with what we know."},
        tmp_path / "lore-populate", build_thread_id=thread_id,
        expected_conversation_id=str(blank.conversation_id),
    )
    assert response.status_code == 200, response.text
    from application_state.agent_conversation.service import AgentConversationService
    history = case.client.get(f"/api/live/agent/worlds/{case.world}/conversation")
    assert history.status_code == 200, history.text
    row = max(history.json()["turns"], key=lambda turn: turn["sequence"])
    populated = AgentConversationService().inspect_turn(world_id=case.world, turn_id=UUID(row["turn_id"]))
    from application_state.agent_conversation.lore_page_confirmation import LorePageConfirmation
    from application_state.agent_conversation.rules_authority_types import canonical_sha256
    from application_state.content import pages

    producing = populated
    if carry:
        from application_state.agent_conversation.build_source_free import effective_pending_source
        from application_state.agent_conversation.native_context import BuildPendingContextReceiptV1

        from apps.live_control_server.services import native_graph_reads

        def unexpected_graph_preparation(*args, **kwargs):
            pytest.fail("Conversation-only draft started Graph preparation")

        with monkeypatch.context() as patch:
            patch.setattr(native_graph_reads, "prepare_query", unexpected_graph_preparation)
            response = workflow.capture_case(
                case.client, case.world, template, {"question": synthesis},
                tmp_path / "lore-synthesis", build_thread_id=thread_id,
                expected_conversation_id=str(blank.conversation_id),
            )
        assert response.status_code == 200, response.text
        history = case.client.get(f"/api/live/agent/worlds/{case.world}/conversation")
        row = max(history.json()["turns"], key=lambda turn: turn["sequence"])
        populated = AgentConversationService().inspect_turn(world_id=case.world, turn_id=UUID(row["turn_id"]))
        assert isinstance(populated.graph_context_receipt, BuildPendingContextReceiptV1)
        assert effective_pending_source(populated.graph_context_receipt, populated.graph_context_execution) is None
        from application_state.agent_conversation.writer_evidence_selection import native_conversation_terminal
        assert native_conversation_terminal(populated)["reason"] == (
            "native_lore_page_from_conversation_with_open_questions" if carry == "uncertain"
            else "native_lore_page_from_conversation"
        )
        assert not acquired_body_reads(populated.graph_context_execution)
        assert all(c.prior_reference is None and c.read_event_id in {
            read.event_id for origin in (blank, producing)
            for read in acquired_body_reads(origin.graph_context_execution)
        } for c in populated.completion.native_body_citations)
        for number in range(6 if carry == "anchored" else 0):
            response = workflow.capture_case(
                case.client, case.world, template, {"question": synthesis},
                tmp_path / f"lore-revision-{number}", build_thread_id=thread_id,
                expected_conversation_id=str(blank.conversation_id),
            )
            assert response.status_code == 200, response.text
        history = case.client.get(f"/api/live/agent/worlds/{case.world}/conversation")
        row = max(history.json()["turns"], key=lambda turn: turn["sequence"])
        populated = AgentConversationService().inspect_turn(world_id=case.world, turn_id=UUID(row["turn_id"]))
        if carry == "anchored":
            assert producing.turn_id not in {
                pin.turn_id for pin in populated.graph_context_receipt.assembled_input.included_history
            }
        assert populated.completion.native_body_citations
        assert all(c.prior_reference is None and c.read_event_id in {
            read.event_id for origin in (blank, producing)
            for read in acquired_body_reads(origin.graph_context_execution)
        } for c in populated.completion.native_body_citations)

    completion = populated.completion
    assert completion.collaboration.destination.title == "Glass Regent"
    followup = workflow.capture_case(
        case.client, case.world, template,
        {"question": "Create the page"},
        tmp_path / "lore-create", build_thread_id=thread_id,
        expected_conversation_id=str(populated.conversation_id),
    )
    assert followup.status_code == 200, followup.text
    reference = followup.json()["lore_save_review"]
    assert reference == {
        "schema": "dmb_lore_save_review_reference_v1",
        "conversation_id": str(populated.conversation_id),
        "turn_id": str(populated.turn_id),
        "review_sha256": canonical_sha256(completion),
        "title": "Glass Regent",
    }
    assert followup.json()["answer"]["trace"]["model_calls"] == []
    followup_history = case.client.get(
        f"/api/live/agent/worlds/{case.world}/conversation", params={"include_turn_correlation": "true"},
    ).json()
    assert followup_history["turns"][-1]["lore_save_review"] == reference
    import json
    sent = json.loads((tmp_path / "lore-create" / "request.json").read_text())
    repeated = case.client.post("/api/live/agent/turn", json=sent)
    assert repeated.status_code == 200, repeated.text
    assert repeated.json()["lore_save_review"] == reference
    assert repeated.json()["answer"]["trace"]["model_calls"] == []
    request = LorePageConfirmation(conversation_id=populated.conversation_id,
        turn_id=populated.turn_id, review_sha256=canonical_sha256(completion))
    url = f"/api/live/agent/worlds/{case.world}/conversation/lore-pages/confirm"
    body = request.model_dump(mode="json")
    before = len(pages.list_pages(world_id=case.world))
    stale = case.client.post(url, json={**body, "turn_id": str(blank.turn_id),
        "review_sha256": canonical_sha256(blank.completion)})
    assert stale.status_code == 409 and "superseded" in stale.text, stale.text
    unseen = case.client.post(url, json={**body, "turn_id": str(uuid4())})
    assert unseen.status_code == 404, unseen.text
    rejected = case.client.post(url, json={**body, "review_sha256": "0" * 64})
    assert rejected.status_code == 409, rejected.text
    assert len(pages.list_pages(world_id=case.world)) == before
    unopened = case.client.post(url, json=body)
    assert unopened.status_code == 409 and "Open the exact" in unopened.text, unopened.text
    assert len(pages.list_pages(world_id=case.world)) == before
    shown = case.client.post(url.removesuffix("/confirm") + "/review", json=body)
    assert shown.status_code == 200 and shown.json() == {"review_sha256": body["review_sha256"]}, shown.text
    assert len(pages.list_pages(world_id=case.world)) == before
    from dataclasses import replace
    from dungeonmind.application import vnext
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source

    metadata_checks = []
    read_metadata = vnext.list_admitted_native_text_sources
    deny_source = True

    def exact_access_check(context, *, evidence_ref_ids):
        assert len(evidence_ref_ids) == 1
        metadata_checks.extend(evidence_ref_ids)
        catalog = read_metadata(context, evidence_ref_ids=evidence_ref_ids)
        return replace(catalog, sources=()) if deny_source else catalog

    def unexpected_acquisition(*_args, **_kwargs):
        pytest.fail("Bound confirmation attempted a source search or body read")

    model_calls = len(case.decisions.calls), len(case.writer.calls)
    with monkeypatch.context() as confirming:
        confirming.setattr(vnext, "list_admitted_native_text_sources", exact_access_check)
        confirming.setattr(native_corpus_source, "capture_native_sources", unexpected_acquisition)
        confirming.setattr(native_corpus_source, "open_admitted_native_text", unexpected_acquisition)
        confirming.setattr(native_corpus_source, "read_native_corpus_member", unexpected_acquisition)
        refused = case.client.post(url, json=body)
        assert refused.status_code == 409 and "native_body_access_unavailable" in refused.text
        assert len(pages.list_pages(world_id=case.world)) == before
        deny_source = False
        created = case.client.post(url, json=body)
        assert created.status_code == 200, created.text
        receipt = created.json()
        assert len(metadata_checks) == 1 + len(completion.native_body_citations)
        replay = case.client.post(url, json=body)
        assert replay.status_code == 200 and replay.json() == receipt, replay.text
        assert len(metadata_checks) == 1 + len(completion.native_body_citations)
    assert (len(case.decisions.calls), len(case.writer.calls)) == model_calls
    assert len(pages.list_pages(world_id=case.world)) == before + 1
    reopened = pages.committed_page(receipt["document_id"], world_id=case.world)
    assert reopened.page.title == "Glass Regent"
    assert str(reopened.revision.work_revision_id) == receipt["revision_id"]
    assert completion.answer_segments[0].text in reopened.revision.markdown
    if carry:
        assert completion.collaboration.open_questions == ("Why did the Regent leave?",)
        assert "## Open questions\n\n- Why did the Regent leave?" in reopened.revision.markdown
    assert f"/conversation/turns/{populated.turn_id}/native-body-excerpts/0" in reopened.revision.markdown
    assert {segment.kind for segment in completion.answer_segments} == {"source_passage_claim", "limitation"}
    assert all(segment.text not in reopened.revision.markdown for segment in completion.answer_segments
               if segment.kind == "limitation")
    reads = {
        read.event_id: read.excerpt.text for origin in (blank, producing)
        for read in acquired_body_reads(origin.graph_context_execution)
    }
    assert completion.native_body_citations
    import re
    links = re.findall(r"\[Source \d+\]\((/api/live/agent/[^)]+)\)", reopened.revision.markdown)
    assert len(links) == len(completion.native_body_citations)
    for link, citation in zip(links, completion.native_body_citations, strict=True):
        opened = case.client.get(link)
        assert opened.status_code == 200, opened.text
        assert opened.json()["content"] == reads[citation.read_event_id]


@pytest.mark.parametrize("component,value", [
    ("managed_world_id", "foreign-managed"),
    ("native_world_id", "foreign-native"),
    ("binding_version", 999),
    ("revision_id", "rev:unadmitted"),
])
def test_followup_rejects_inadmissible_fresh_stored_statblock_support(lane, tmp_path, monkeypatch, component, value):
    from evals.buddy_benchmark import workflow
    from apps.live_control_server.services import native_graph_inspection

    template = {}
    thread = str(uuid4())

    def first(client, world, body):
        template.update((key, value) for key, value in body.items() if key not in {"message", "conversation_baseline"})
        return workflow.capture_case(client, world, template, {"question": body["message"]},
            tmp_path / "initial", build_thread_id=thread)

    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
        message="Let's brainstorm a variant of this creature.", requested_work="discuss",
        saved_statblock="associated", dispatch=first)
    original = native_graph_inspection.statblock_pdf_support
    calls = []

    def invalid(reference, *args, **kwargs):
        calls.append(reference)
        support = original(reference, *args, **kwargs)
        return support | {"scope": support["scope"] | {component: value}}

    monkeypatch.setattr(native_graph_inspection, "statblock_pdf_support", invalid)
    head = lane.repo.get_head(case.world)
    response = workflow.capture_case(case.client, case.world, template,
        {"question": "Could it negotiate?"}, tmp_path / "followup", build_thread_id=thread,
        expected_conversation_id=str(case.turn.conversation_id))
    assert response.status_code == 503, response.text
    assert calls
    assert lane.repo.get_head(case.world) == head


@pytest.fixture
def committed_build_startup(monkeypatch):
    from apps.live_control_server.services import agent_turn_service

    # Explicitly exercise the committed driver. Ordinary unbound GM requests
    # otherwise enter the separate pending Build producer.
    monkeypatch.setattr(agent_turn_service, "_pending_build_startup_eligible", lambda *args, **kwargs: False)


@pytest.mark.parametrize("drift", ["source_epoch", "graph_binding"])
def test_deferred_build_rejects_drift_after_graph_preparation(lane, tmp_path, monkeypatch, committed_build_startup, drift):
    from dataclasses import replace
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source
    from apps.live_control_server.services.agent_turn_service import _PolicyExecutionAdapter

    settle = _PolicyExecutionAdapter.settle_deferred_build_query
    refresh = native_corpus_source._refresh_native_context

    def drifted(adapter, context, query):
        with monkeypatch.context() as patch:
            if drift == "source_epoch":
                def refreshed(*args, **kwargs):
                    fresh = refresh(*args, **kwargs)
                    changed = fresh.authority.model_copy(
                        update={"acquisition_epoch": fresh.authority.acquisition_epoch + 1},
                    )
                    return replace(fresh, authority=changed)

                patch.setattr(native_corpus_source, "_refresh_native_context", refreshed)
            else:
                context = replace(context, resolve_binding=lambda _world: None)
            return settle(adapter, context, query)

    monkeypatch.setattr(_PolicyExecutionAdapter, "settle_deferred_build_query", drifted)
    _fresh_case(lane, tmp_path, monkeypatch, "deferred_settlement_drift",
                False, False, False, saved_statblock="by-name")


def test_deferred_build_recovers_same_id_after_accept_before_claim(lane, tmp_path, monkeypatch, committed_build_startup):
    from application_state.agent_conversation.native_context import NativeBuildQueryPendingV1
    from application_state.agent_conversation.native_execution import NativeBuildQuerySettledV1

    def send(client, _world, body):
        def interrupted(*_args, **_kwargs):
            raise RuntimeError("interrupted after durable acceptance")

        with monkeypatch.context() as patch:
            patch.setattr(AgentConversationService, "claim_turn", interrupted)
            first = client.post("/api/live/agent/turn", json=body)
        assert first.status_code == 503, first.text
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
                       saved_statblock="by-name", dispatch=send, message="Find the statblock for the Meat Mind.")
    assert isinstance(case.turn.graph_context_receipt.native_query, NativeBuildQueryPendingV1)
    events = case.turn.graph_context_execution.events
    assert sum(isinstance(event, NativeBuildQuerySettledV1) for event in events) == 1
    assert sum(isinstance(event, t.ProviderAttemptAuthorizedEventV5)
               and event.context_phase == "select" for event in events) == 1


def test_deferred_build_opening_prompt_failure_rolls_back_authorization(
        lane, tmp_path, monkeypatch, application_state_dsn):
    import psycopg
    from application_state.agent_conversation import context_trace_store
    from application_state.agent_conversation.context_trace import TracePromptReference

    save_trace = context_trace_store._save_trace
    attempted = []

    def fail_after_save(conn, trace):
        save_trace(conn, trace)
        if not attempted and any(isinstance(item, TracePromptReference) for item in trace.observations):
            assert conn.execute(
                "SELECT event_count-base_count FROM agent.plan_execution_checkpoint WHERE turn_id=%s",
                (trace.turn_id,),
            ).fetchone() == (1,)
            attempted.append(trace)
            raise RuntimeError("interrupted after writing the opening prompt trace")

    def send(client, world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    monkeypatch.setattr(context_trace_store, "_save_trace", fail_after_save)
    case = _fresh_case(lane, tmp_path, monkeypatch, "initial_context", False, False, False,
        requested_work="discuss", dispatch=send, capture_pending=True)
    assert case.response.status_code in {502, 503}
    assert not case.decisions.calls and not case.writer.calls
    (failed_trace,) = attempted
    app = AgentConversationService()
    turn = app.inspect_turn(world_id=failed_trace.world_id, turn_id=failed_trace.turn_id)
    assert not any(isinstance(item, t.ProviderAttemptAuthorizedEventV5)
                   for item in turn.graph_context_execution.events)
    traces = app.list_context_trace_attempts(world_id=turn.world_id, turn_id=turn.turn_id)
    assert traces
    assert not any(isinstance(item, TracePromptReference)
                   for trace in traces for item in trace.observations)
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute(
            "SELECT count(*) FROM agent.plan_execution_checkpoint WHERE turn_id=%s", (turn.turn_id,),
        ).fetchone() == (0,)
        assert conn.execute(
            "SELECT count(*) FROM agent.plan_execution_event WHERE turn_id=%s", (turn.turn_id,),
        ).fetchone() == (0,)


def test_deferred_build_provider_failure_never_reads_graph(lane, tmp_path, monkeypatch, committed_build_startup):
    from apps.live_control_server.services import agent_turn_trace, build_jev_harness, native_graph_reads

    graph_reads = []
    retained = []

    def unexpected_read(*_args, **_kwargs):
        graph_reads.append("prepare_query")
        raise AssertionError("failed opening cannot authorize Graph preparation")

    def unexpected_submission(*_args, **_kwargs):
        graph_reads.append("submit")
        raise AssertionError("failed opening cannot schedule Graph preparation")

    def fail_at_transport(_adapter, provider):
        assert provider == "typesafe"
        raise RuntimeError("opening transport failed")

    monkeypatch.setattr(build_jev_harness._BUILD_GRAPH_PREPARATION, "submit", unexpected_submission)
    monkeypatch.setattr(native_graph_reads, "prepare_query", unexpected_read)
    monkeypatch.setattr(agent_turn_trace, "emit_baseline_trace_log",
        lambda payload: retained.append(agent_turn_trace.retained_trace_payload(payload)))
    _fresh_case(lane, tmp_path, monkeypatch, "deferred_provider_failure",
                False, False, False, saved_statblock="by-name", before_provider=fail_at_transport)
    assert graph_reads == []
    [trace] = [row for row in retained if row["status"] == "error" and row.get("jev_transport")]
    [diagnostic] = [row["attributes"] for row in trace["spans"] if row["name"] == "build_failure_diagnostic_store"]
    [shutdown] = [row["attributes"] for row in trace["spans"] if row["name"] == "guarded_claim_shutdown"]
    [settlement] = [row for row in trace["app_storage"] if row["operation"] == "interrupt_policy_delivery"]
    assert diagnostic["end_offset_ms"] <= shutdown["start_offset_ms"]
    assert round(shutdown["end_offset_ms"], 1) <= settlement["start_offset_ms"]
    assert not settlement["failed"]
    assert settlement["metrics"]["commit"]["count"] == 1


def test_deferred_build_display_keeps_admission_and_exact_native_citations(
        lane, tmp_path, monkeypatch, committed_build_startup, application_state_dsn):
    import psycopg
    from application_state.agent_conversation import repository
    from apps.live_control_server.services.agent_turn_service import project_plan_turn_context

    appended = []
    append = repository._append_plan_session_events

    def observe_append(conn, **fields):
        result = append(conn, **fields)
        if result is not None:
            assert dict(result.storage[0])["graph_context_execution"] == dict(fields["before"][0])["graph_context_execution"]
            appended.extend(event.kind for event in fields["execution"].events[fields["prior_count"]:])
        return result

    monkeypatch.setattr(repository, "_append_plan_session_events", observe_append)
    case = _fresh_case(lane, tmp_path, monkeypatch, "deferred_graph_citation",
                       False, False, False, message="Describe A and B.")
    assert appended[0] == "native_plan_assertion_read_authorized_v1"
    assert "native_plan_assertion_read_observed_v2" in appended
    with psycopg.connect(application_state_dsn) as conn:
        assert conn.execute(
            "SELECT 1 FROM agent.plan_execution_checkpoint WHERE turn_id=%s", (case.turn.turn_id,),
        ).fetchone() is None
        assert repository.get_turn(conn, case.world, case.turn.turn_id).graph_context_execution == case.turn.graph_context_execution
    for replay in (False, True):
        context = project_plan_turn_context(case.turn, delivery_replay=replay).model_dump(mode="json", by_alias=True)
        receipt = context["receipt"]
        assert receipt == case.turn.graph_context_receipt.model_dump(mode="json", by_alias=True)
        assert receipt["native_query"]["schema"] == "dmb_native_build_query_pending_v1"
        membership = context["deferred_build_citations"]
        assert membership["context_receipt_sha256"] == receipt["context_receipt_sha256"]
        assert membership["producing_provider_attempt_id"] == context["completion"]["producing_provider_attempt_id"]
        assert membership["assertions"] == sorted([list(item) for item in {
            (cite.assertion_id, cite.assertion_sha256) for cite in case.turn.completion.native_assertion_citations
        }])
        assert membership["assertions"]


@pytest.mark.parametrize('renew_during_read', [False, True])
def test_pending_build_shared_object_navigation_settles_graph_support(
    lane, tmp_path, monkeypatch, application_state_dsn, renew_during_read,
):
    from contextvars import ContextVar

    import psycopg
    from application_state.agent_conversation import repository
    from application_state.agent_conversation import build_pending_native
    from application_state.agent_conversation.native_retrieval import current_selection
    from apps.live_control_server.services import agent_turn_trace, native_graph_reads, native_object_navigation, plan_source_turn
    from apps.live_control_server.services.native_object_navigation import read_selected_objects
    from tests.test_agent_turn_trace import assert_app_base_reply_acceptance

    adapters, opened_grants = [], []
    projected_queries = []
    read_selected = native_graph_reads.read_selected
    traced = []
    owner_bindings = {"grant": [], "observation": []}
    active_bindings = ContextVar("graph_read_bindings", default=None)
    bind = build_pending_native.pending_native_owner

    def count_binding(turn, *, reuse_locked_turn=False):
        calls = active_bindings.get()
        if calls is not None:
            calls.append(reuse_locked_turn)
        return bind(turn, reuse_locked_turn=reuse_locked_turn)

    def track_operation(method, phase):
        def tracked(service, *args, **kwargs):
            calls = []
            token = active_bindings.set(calls)
            try:
                return method(service, *args, **kwargs)
            finally:
                active_bindings.reset(token)
                owner_bindings[phase].append(calls)
        return tracked

    monkeypatch.setattr(build_pending_native, "pending_native_owner", count_binding)
    monkeypatch.setattr(AgentConversationService, "authorize_pending_native_read",
        track_operation(AgentConversationService.authorize_pending_native_read, "grant"))
    monkeypatch.setattr(AgentConversationService, "observe_pending_native_read",
        track_operation(AgentConversationService.observe_pending_native_read, "observation"))
    monkeypatch.setattr(agent_turn_trace, "emit_baseline_trace_log",
        lambda trace: traced.append(agent_turn_trace.retained_trace_payload(trace)))

    def read_with_pass_projection(adapter, query, selected_handles, *, catalog, before_first_grant=None):
        assert catalog.query_sha256 == query.sha256
        projected_queries.append(catalog.query_sha256)
        return read_selected_objects(adapter, query, selected_handles, catalog=catalog,
                                     before_first_grant=before_first_grant)

    monkeypatch.setattr(native_object_navigation, "read_selected_objects", read_with_pass_projection)

    def read_without_app_lock(context, grant, principal, **timing):
        fence = adapters[-1].fence
        claim = fence.renewer._claim
        private, _ = fence._checkpoint_handoff.committed
        assert private.graph_context_execution.events[-1] == grant
        assert private.graph_context_execution.events[-1] is not grant
        with psycopg.connect(application_state_dsn) as conn:
            assert conn.execute(
                "SELECT turn_id FROM agent.turn WHERE world_id=%s AND turn_id=%s FOR UPDATE NOWAIT",
                (claim.world_id, claim.turn_id),
            ).fetchone() == (claim.turn_id,)
            stored = repository.get_turn(conn, claim.world_id, claim.turn_id)
            assert stored.graph_context_execution.events[-1] == grant
        captured = AgentConversationService().list_context_trace_attempts(world_id=claim.world_id, turn_id=claim.turn_id)[-1]
        assert any(row.sequence == grant.sequence and row.status == 'granted' and row.current
                   for row in captured.native_graph_read_progress)
        with monkeypatch.context() as resumed:
            resumed.setattr(native_graph_reads, "read_selected",
                lambda *_args, **_kwargs: pytest.fail("An unresolved grant reopened Core"))
            with pytest.raises(ValueError, match="Graph read has an unresolved result"):
                read_selected_objects(adapters[-1], context.query, current_selection(stored).selected_handles,
                    before_first_grant=lambda: pytest.fail("An unresolved Graph grant started a source search"))
        opened_grants.append(grant.event_id)
        results = read_selected(context, grant, principal, **timing)
        if renew_during_read:
            with fence.renewer._lock:
                current = fence.turn
                renewed = fence.service.renew_turn_claim(current.world_id, current.conversation_id, current.turn_id,
                    expected_revision=current.revision)
                assert renewed.revision == current.revision + 1
                fence.renewer._turn = renewed
        return results

    monkeypatch.setattr(native_graph_reads, "read_selected", read_without_app_lock)

    monkeypatch.setattr(plan_source_turn, "turn_source_repository", lambda **kwargs: lane.repo)

    def send(client, world, body, decisions):
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, "deferred_graph_citation", False, False, False,
        message="Describe A and B.", dispatch=send, capture_pending=True, finish_after_reads=True,
        before_provider=lambda adapter, _: adapters.append(adapter))
    monkeypatch.setattr(native_graph_reads, "read_selected", read_selected)
    assert case.response.status_code == 200, case.response.text
    assert case.turn.graph_context_receipt.native_query.schema_ == "dmb_native_build_request_query_v1"
    assert len(projected_queries) == 1
    events = case.turn.graph_context_execution.events
    conclusion, = [event for event in events if event.kind == "native_read_batch_concluded_v1"]
    assert opened_grants and len(opened_grants) == len(set(opened_grants))
    observed_grants = [event.authorization_event_id for event in events if event.event_id in conclusion.read_event_ids]
    assert set(opened_grants) == set(observed_grants)
    [trace] = [row for row in traced if row.get("writer_timing")
               and row["correlation"]["durable_turn_id"] == str(case.turn.turn_id)]
    assert_app_base_reply_acceptance(trace, pending_build=True)
    candidate = next(row for row in trace["retrieval_work"] if row["operation"] == "retrieval_candidate_preparation")
    request = next(row for row in trace["retrieval_work"] if row["operation"] == "plan_jev_request_preparation")
    [setup] = [span for span in trace["spans"] if span["name"] == "jev_client_setup"
               and candidate["end_offset_ms"] <= round(span["attributes"]["start_offset_ms"], 1)
               and round(span["attributes"]["end_offset_ms"], 1) <= request["start_offset_ms"]]
    assert setup["status"] == "ok"
    phases = [s for s in trace["spans"] if s["name"].startswith("native_selected_graph_")]
    names = (
        "native_selected_graph_grant_lookup",
        "native_selected_graph_read_preparation",
        "native_selected_graph_authority_check",
        "native_selected_graph_materialization",
        "native_selected_graph_authority_recheck",
        "native_selected_graph_observation_preparation",
    )
    assert [s["name"] for s in phases] == list(names) * len(opened_grants)
    assert all(s["status"] == "ok" for s in phases)
    materialized = [s["attributes"] for s in phases if s["name"] == "native_selected_graph_materialization"]
    assertion_grants = [row for row in materialized if row["selected_graph_record_family"] == "assertion"]
    assert assertion_grants
    scopes = {s["name"]: s for s in trace["spans"] if s["kind"] == "cumulative"}
    assert scopes["native_graph_assertion_lookup"]["attributes"]["count"] == len(assertion_grants)
    assert scopes["native_graph_assertion_verification"]["attributes"]["count"] == sum(row["count"] for row in assertion_grants)
    assert scopes["native_graph_read_validation"]["status"] == "ok"
    app = trace["app_storage"]
    authorization = [row for row in app if row["operation"] == "authorize_pending_native_read"]
    observation = [row for row in app if row["operation"] == "observe_pending_native_read"]
    assert owner_bindings == {"grant": [[True] for _ in authorization], "observation": [[True] for _ in observation]}
    progress = [row for row in app if row["operation"] == "record_native_graph_progress"]
    first_grant = authorization[0]
    selected_pass = next(row for row in trace["retrieval_work"]
        if row["operation"] == "settled_retrieval_pass"
        and row["start_offset_ms"] <= first_grant["start_offset_ms"] <= row["end_offset_ms"])
    preparation = [row for row in trace["retrieval_work"] if row["operation"].startswith("native_graph_read_")
        and row["start_offset_ms"] >= selected_pass["start_offset_ms"]
        and row["end_offset_ms"] <= first_grant["start_offset_ms"]]
    assert [row["operation"] for row in preparation].count("native_graph_read_catalog") == 1
    assert preparation[0]["operation"] == "native_graph_read_catalog"
    assert preparation[-1]["operation"] == "native_graph_read_grant_binding"
    assert any(row["operation"] == "native_graph_read_state" for row in preparation)
    assert all(not row["failed"] for row in preparation)
    for row in authorization + observation:
        assert row["metrics"]["native_graph_event"]["count"] == 1
        assert row["metrics"]["native_graph_access"]["count"] == 2
        assert row["metrics"]["native_graph_event"]["failures"] == 0
        assert row["metrics"]["native_graph_access"]["failures"] == 0
    assert all(row["metrics"]["native_graph_handoff_view_check"]["count"] == 1 for row in authorization)
    assert all(("turn_decode_validation" in row["metrics"]) is renew_during_read for row in observation)
    assert progress == []
    captured = AgentConversationService().list_context_trace_attempts(world_id=case.world, turn_id=case.turn.turn_id)[-1]
    assert len(captured.native_graph_read_progress) == len(opened_grants)
    assert all(row.status == 'complete' for row in captured.native_graph_read_progress)
    for index, (grant_row, observation_row) in enumerate(zip(authorization, observation, strict=True)):
        grant_lookup, _, check, materialization, _, prepare_observation = (
            s["attributes"] for s in phases[6 * index:6 * (index + 1)]
        )
        ordered = (grant_row["end_offset_ms"], grant_lookup["start_offset_ms"],
                   check["start_offset_ms"], materialization["start_offset_ms"],
                   materialization["end_offset_ms"], prepare_observation["end_offset_ms"],
                   observation_row["start_offset_ms"], observation_row["end_offset_ms"])
        assert all(a <= b + 0.1 for a, b in zip(ordered, ordered[1:]))
    citations = case.turn.completion.native_assertion_citations
    assert citations and {citation.read_event_id for citation in citations} <= set(conclusion.read_event_ids)
    citation = citations[0]
    path = f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-assertion-sources/0"
    opened = case.client.get(path)
    assert opened.status_code == 200, opened.text
    assert opened.json()["citation"] == citation.model_dump(mode="json")
    from application_state.agent_conversation.native_plan_assertions import selected_read_records
    read, = [read for event, read in selected_read_records(case.turn.graph_context_execution)
             if event.event_id == citation.read_event_id and read.assertion.assertion_id == citation.assertion_id]
    span, = [span for span in read.spans if span.evidence_ref_id == citation.evidence_ref_id]
    content = opened.json()["content"]
    assert len(content.encode()) == span.end_byte - span.start_byte
    assert sha256(content.encode()).hexdigest() == span.span_sha256
    from apps.live_control_server.services import hosted_native_graph_access
    with monkeypatch.context() as denied:
        denied.setattr(hosted_native_graph_access, "conversation_graph_principal",
            lambda *args, **kwargs: SimpleNamespace(role="player"))
        refused = case.client.get(path)
        assert refused.status_code == 409, refused.text
    trace, = AgentConversationService().list_context_trace_attempts(world_id=case.world, turn_id=case.turn.turn_id)
    step = next(step for step in trace.native_assertion_steps if citation.assertion_id in step.assertion_ids)
    replay_path = (f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}"
                   f"/context-trace/{trace.trace_id}/native-steps/{step.sequence}/assertion")
    replay = case.client.get(replay_path, params={"assertion_id": citation.assertion_id})
    assert replay.status_code == 200, replay.text
    assert (span.model_dump(mode="json") | {"text": content}) in replay.json()["excerpts"]


@pytest.mark.parametrize('boundary', ['complete', 'partial', 'before-close', 'restart', 'revoked', 'graph-pending'])
@pytest.mark.usefixtures("historical_app_ballot")
def test_mixed_ballot_closes_when_the_passage_settles_after_the_listed_page(lane, tmp_path, monkeypatch, boundary):
    from application_state.agent_conversation.native_batch_completion import selected_read_closure, terminal_passage_closure
    from application_state.agent_conversation.native_corpus import NativeBodyReadObservedV1
    from application_state.agent_conversation.native_execution import NativeBuildWriterAuthorizedV2
    from application_state.agent_conversation.native_retrieval import NativeReadBatchConcludedV1
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services import agent_turn_trace, native_retrieval_runtime, native_source_navigation, plan_jev_driver
    from apps.live_control_server.services.agent_turn_service import _ClaimFence

    traces = []
    monkeypatch.setattr(agent_turn_trace, 'emit_baseline_trace_log', traces.append)
    reopened = []
    refusals = []

    if boundary in {'partial', 'before-close', 'restart'}:
        from apps.live_control_server.services.corpus_source_navigation import NativeBodyNavigation

        class Restart(Exception):
            pass

        conclude = native_retrieval_runtime.conclude_final_batch
        from apps.live_control_server.services import pi_world_loop
        run = pi_world_loop.run_conversation

        def stop_after_commit(adapter, selection_id):
            if not reopened:
                turn = adapter.fence.turn
                execution = turn.graph_context_execution
                if (type(execution.events[-1]) is NativeReadBatchConcludedV1
                        or boundary == 'before-close' and selected_read_closure(
                            turn.graph_context_receipt, execution, selection_id) is not None):
                    raise Restart
            return conclude(adapter, selection_id)

        select = NativeBodyNavigation.select

        def stop_after_page(navigation, handles, **fields):
            if not reopened and handles[0].startswith('native-body:'):
                assert navigation.adapter.fence.turn.graph_context_execution.events[-1].kind == 'build_related_page_read_v1'
                raise Restart
            return select(navigation, handles, **fields)

        async def run_and_resume(driver, **arguments):
            try:
                return await run(driver, **arguments)
            except Restart:
                adapter = driver.adapter
                current, error = adapter.fence.stop()
                assert error is None
                durable = adapter.service.inspect_turn(world_id=current.world_id, turn_id=current.turn_id)
                assert durable.graph_context_execution == current.graph_context_execution
                reopened.extend(durable.graph_context_execution.events)
                adapter.fence = _ClaimFence(adapter.service, durable, trace=adapter.trace,
                    pending_build_access=adapter.pending_build_access)
                adapter.context_capture.fence = adapter.fence
                with monkeypatch.context() as recovered:
                    def unexpected(*args, **kwargs):
                        pytest.fail('Committed closure reopened Core, wrote another closure or called Jev')

                    if boundary in {'before-close', 'restart'}:
                        recovered.setattr(native_source_navigation, 'navigator', unexpected)
                    recovered.setattr(plan_jev_driver, 'PlanJevDispatch', unexpected)
                    if boundary != 'before-close':
                        recovered.setattr(AgentConversationService, 'conclude_native_read_batch', unexpected)
                    fresh = plan_jev_driver.PlanJevDriver(adapter, dialogue=driver.dialogue,
                        rules=driver.rules, settled_build=True)
                    return await run(fresh, **arguments)

        if boundary == 'partial':
            # Exercise recovery from a page-only committed prefix, where the
            # passage grant has not yet been issued.
            read_pages = AgentConversationService.read_pending_app_pages

            def settle_pages_only(service, *args, **fields):
                fields.pop('following_passage_handles', None)
                return read_pages(service, *args, **fields)

            monkeypatch.setattr(AgentConversationService, 'read_pending_app_pages', settle_pages_only)
            monkeypatch.setattr(NativeBodyNavigation, 'select', stop_after_page)
        else:
            if boundary == 'before-close':
                observe = AgentConversationService.observe_native_body_reads

                def settle_without_closure(service, *args, **fields):
                    fields['conclude_if_terminal'] = False
                    return observe(service, *args, **fields)

                monkeypatch.setattr(AgentConversationService, 'observe_native_body_reads', settle_without_closure)
            monkeypatch.setattr(native_retrieval_runtime, 'conclude_final_batch', stop_after_commit)
        monkeypatch.setattr(pi_world_loop, 'run_conversation', run_and_resume)

    if boundary == 'revoked':
        from application_state.agent_conversation.build_app_access import PendingBuildWorldAccess

        authorize = AgentConversationService.authorize_pending_build_writer

        def revoke_after_closure(service, world_id, conversation_id, turn_id, **fields):
            durable = service.inspect_turn(world_id=world_id, turn_id=turn_id)
            closure, = [event for event in durable.graph_context_execution.events
                        if type(event) is NativeReadBatchConcludedV1]
            fields['authorize_current_access'] = PendingBuildWorldAccess(world_id, lambda _: False)
            with pytest.raises(ApplicationStateConflictError, match='Current App access') as denied:
                authorize(service, world_id, conversation_id, turn_id, **fields)
            refusals.append(closure)
            raise denied.value

        monkeypatch.setattr(AgentConversationService, 'authorize_pending_build_writer', revoke_after_closure)

    if boundary == 'graph-pending':
        from apps.live_control_server.services import native_object_navigation

        conclude = native_retrieval_runtime.conclude_final_batch

        def stop_with_open_graph(adapter, selection_id):
            result = conclude(adapter, selection_id)
            if type(adapter.fence.turn.graph_context_execution.events[-1]) is NativeBodyReadObservedV1:
                assert result is False
                raise ValueError('Injected stop with an outstanding Graph grant')
            return result

        monkeypatch.setattr(native_object_navigation, 'observe_graph_read', lambda *_: False)
        monkeypatch.setattr(native_retrieval_runtime, 'conclude_final_batch', stop_with_open_graph)

    def send(client, world, body, _decisions):
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)

    failure = 'deferred_graph_citation' if boundary == 'graph-pending' else None
    case = _fresh_case(lane, tmp_path, monkeypatch, failure, False, False, False,
        requested_work='discuss', read_optional_page=True, native_body='direct_support',
        direct_source='lexical-then-page-and-passage', finish_after_reads=True,
        capture_pending=True, cite_optional_page=True, dispatch=send,
        message='Describe A and B. Quote the source-local episode.' if failure else None)
    execution = case.turn.graph_context_execution
    events = execution.events
    if boundary == 'graph-pending':
        from apps.live_control_server.services.native_object_navigation import object_read_state

        assert case.response.status_code >= 400
        assert case.turn.completion is None and not case.writer.calls
        assert any(grant.event_id not in observed for grants, observed, _, _ in object_read_state(execution).values()
                   for grant in grants)
        assert type(events[-1]) is NativeBodyReadObservedV1
        assert not any(type(event) is NativeReadBatchConcludedV1 for event in events)
        return
    conclusion, = [event for event in events if event.kind == 'native_read_batch_concluded_v1']
    selection, = [event for event in events if event.event_id == conclusion.selection_event_id]
    section, page = selection.selected_handles
    assert section.startswith('native-body:') and page.startswith('saved-authored-page:')
    page_read, = [event for event in events if event.kind == 'build_related_page_read_v1']
    passage, = [event for event in events if type(event) is NativeBodyReadObservedV1]
    assert selection.sequence < page_read.sequence < passage.sequence
    assert conclusion.sequence == passage.sequence + 1
    assert set(conclusion.read_event_ids) == {page_read.event_id, passage.event_id}
    without_page = [event for event in events[:passage.sequence] if event.event_id != page_read.event_id]
    missing_page = execution.model_copy(update={'events': without_page})
    assert terminal_passage_closure(case.turn.graph_context_receipt, missing_page, (passage,)) is None
    scopes = [row for trace in traces for row in trace.get('app_storage', ())]
    assert sum(row['operation'] == 'conclude_native_read_batch' for row in scopes) == int(boundary == 'before-close')
    (settlement,) = [row for row in scopes if row['operation'] == 'observe_native_body_reads']
    assert settlement['metrics']['commit']['count'] == 1
    if boundary == 'revoked':
        assert case.response.status_code >= 400, case.response.text
        assert refusals == [conclusion]
        assert case.turn.completion is None and not case.writer.calls
        assert not any(type(event) is NativeBuildWriterAuthorizedV2 for event in events)
        return
    assert case.response.status_code == 200, case.response.text
    if boundary in {'partial', 'before-close', 'restart'}:
        assert reopened and events[:len(reopened)] == reopened
    if boundary == 'before-close':
        assert reopened[-1] == passage
    citation_index, = [i for i, citation in enumerate(case.turn.completion.native_body_citations)
                       if citation.read_event_id == passage.event_id]
    opened = case.client.get(f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}'
                             f'/native-body-excerpts/{citation_index}')
    assert opened.status_code == 200, opened.text
    assert sha256(opened.json()['content'].encode()).hexdigest() == passage.excerpt.excerpt_sha256


def test_stafl_restarts_after_final_observation_and_reaches_writer(lane, tmp_path, monkeypatch):
    from application_state.agent_conversation.native_batch_completion import selected_read_closure
    from apps.live_control_server.services import (
        native_retrieval_runtime, native_source_navigation,
        plan_jev_driver, pi_world_loop,
    )
    from apps.live_control_server.services.agent_turn_service import _ClaimFence

    class RestartWorker(Exception):
        pass

    run = pi_world_loop.run_conversation
    conclude = native_retrieval_runtime.conclude_final_batch
    recovered = []

    # Ordinary terminal reads now commit observation and closure atomically.
    # Exercise the separate observation boundary supported by recovery.
    observe = AgentConversationService.observe_native_body_reads
    def observe_without_closure(*args, **kwargs):
        return observe(*args, **(kwargs | {"conclude_if_terminal": False}))

    monkeypatch.setattr(AgentConversationService, "observe_native_body_reads", observe_without_closure)

    def stop_after_observation(adapter, selection_id):
        turn = adapter.fence.turn
        if not recovered and selected_read_closure(
                turn.graph_context_receipt, turn.graph_context_execution, selection_id):
            raise RestartWorker
        return conclude(adapter, selection_id)

    async def run_and_resume(driver, **arguments):
        if driver is None:
            # The opening placement question has no retrieval to interrupt.
            return await run(driver, **arguments)
        adapter = driver.adapter
        assert driver.settled_build
        try:
            return await run(driver, **arguments)
        except RestartWorker:
            current, error = adapter.fence.stop()
            assert error is None
            service = AgentConversationService()
            durable = service.inspect_turn(world_id=current.world_id, turn_id=current.turn_id)
            assert durable.graph_context_execution == current.graph_context_execution
            last_sequence = len(durable.graph_context_execution.events) - 1
            assert durable.graph_context_execution.events[-1].kind.endswith("_observed_v1")
            adapter.fence = _ClaimFence(service, durable, trace=adapter.trace,
                pending_build_access=adapter.pending_build_access)
            adapter.context_capture.fence = adapter.fence
            recovered.append((durable.turn_id, last_sequence))

            def forbidden(*args, **kwargs):
                pytest.fail("A settled recovery reopened sources or called Jev")

            with monkeypatch.context() as resumed:
                resumed.setattr(native_source_navigation, "navigator", forbidden)
                resumed.setattr(plan_jev_driver, "PlanJevDispatch", forbidden)
                fresh_driver = plan_jev_driver.PlanJevDriver(
                    adapter, dialogue=driver.dialogue, rules=driver.rules, settled_build=True,
                )
                write = arguments.pop("write")

                async def verify_closure(proof):
                    events = adapter.fence.turn.graph_context_execution.events
                    assert events[:-1] == durable.graph_context_execution.events
                    assert events[-1].kind == "native_read_batch_concluded_v1"
                    assert events[-1].sequence == last_sequence + 1
                    return await write(proof)

                return await run(fresh_driver, write=verify_closure, **arguments)

    monkeypatch.setattr(native_retrieval_runtime, "conclude_final_batch", stop_after_observation)
    monkeypatch.setattr(pi_world_loop, "run_conversation", run_and_resume)
    result = _stafl_placement_replay(lane, tmp_path, monkeypatch, "page_body", finish_after_reads=True)
    assert len(recovered) == 1
    assert len(result.requests) == 2
    assert "Before heading to sleep Stafl asks" in result.source_content


@pytest.mark.parametrize('observed', [False, True])
@pytest.mark.usefixtures("historical_app_ballot")
def test_ordinary_failed_citation_retries_with_fresh_authoring_capability(lane, tmp_path, monkeypatch, application_state_dsn, observed):
    from copy import deepcopy
    from application_state.build_proposal.service import BuildProposalService
    from application_state.agent_conversation.native_context import SurfaceNativeContextReceiptV1

    def dispatch(client, world, body, decisions):
        if observed:
            body['build_authored_references'] = None
        first = client.post('/api/live/agent/turn', json=body)
        assert first.status_code == 503, first.text
        service = AgentConversationService()
        conversation = service.get_active_conversation(world)
        rows = service.list_turns(world, conversation.conversation_id)
        assert len(rows) == 1
        failed = service.inspect_turn(world_id=world, turn_id=rows[0].turn_id)
        assert failed.status == 'interrupted'
        assert type(failed.graph_context_receipt) is SurfaceNativeContextReceiptV1
        from application_state.agent_conversation.native_execution import uses_build_source_observation
        assert uses_build_source_observation(failed.graph_context_execution) is observed
        if observed:
            import psycopg
            from application_state.agent_conversation import retry as retry_owner
            with psycopg.connect(application_state_dsn) as conn:
                assert retry_owner._settled(conn, failed) == 'ready'
                with monkeypatch.context() as prior:
                    prior.setattr(retry_owner, '_settled_observed_build_proposal', lambda *_args, **_kwargs: False)
                    assert retry_owner._settled(conn, failed) == 'unverified'
        failed_key = UUID(body['build_write_capability']['idempotency_key'])
        proposal = BuildProposalService().get(world, failed_key)
        assert proposal.state == 'failed' and 'fabricated quotation' in proposal.raw_response
        prefix = f'/api/live/agent/worlds/{world}/conversations/{conversation.conversation_id}'
        context = client.get(prefix + '/retry-context', params={'turn_ids': str(failed.turn_id)})
        assert context.status_code == 200 and context.json()['turns'][0]['context']['eligible'], context.text
        retained = client.get(prefix + f'/turns/{failed.turn_id}/discussion-retry-input', params={'revision': failed.revision})
        assert retained.status_code == 409 and retained.json()['detail']['code'] == 'build_authoring_retry_required', retained.text
        if observed:
            question = deepcopy(body)
            question['turn_id'] = str(uuid4())
            question['retry_of'] = {'turn_id': str(failed.turn_id), 'revision': failed.revision,
                'question_only': True, 'answer_in_conversation': True}
            question.pop('build_write_capability', None)
            question.pop('build_authored_references', None)
            calls = len(decisions.calls)
            refused = client.post('/api/live/agent/turn', json=question)
            assert refused.status_code == 409 and refused.json()['detail']['code'] == 'build_retry_unavailable', refused.text
            assert len(decisions.calls) == calls
            assert len(service.list_turns(world, conversation.conversation_id)) == 1
        retry = deepcopy(body)
        retry['turn_id'] = str(uuid4())
        retry['retry_of'] = {'turn_id': str(failed.turn_id), 'revision': failed.revision}
        retry['build_write_capability']['idempotency_key'] = str(uuid4())
        result = client.post('/api/live/agent/turn', json=retry)
        assert result.status_code == 200, result.text
        recovered = BuildProposalService().get(world, UUID(retry['build_write_capability']['idempotency_key']))
        assert recovered.state == 'proposed' and not recovered.inserted_in_draft
        citation, = recovered.proposal.citations
        assert citation.quote == 'The linen inventory lists six towels.'
        assert citation.supports == '| towels | 6 |'
        replay = client.post('/api/live/agent/turn', json=retry)
        assert replay.status_code == 200 and replay.json()['knowledge_context']['delivery_replay'] is True, replay.text
        assert service.inspect_turn(world_id=world, turn_id=failed.turn_id) == failed
        assert BuildProposalService().get(world, failed_key) == proposal
        return result

    case = _fresh_case(lane, tmp_path, monkeypatch, 'retry_invalid_citation', True, False, True,
        requested_work='write_current_page', source_need='source_lookup',
        message='Add a supply note using the towel count from Optional lore.',
        proposal_markdown='| towels | 6 |', read_optional_page=True, cite_optional_page=True,
        capture_pending=True, dispatch=dispatch)
    assert case.response.status_code == 200
    assert len(case.writer.calls) == 2
    for provider_request in (*case.decisions.calls, *case.writer.calls):
        packet = provider_request.content.decode("utf-8")
        assert "automatic_retry_grant" not in packet and "recovery_kind" not in packet


@pytest.mark.parametrize('judgment,saved_page', [
    ('direct_support', False), ('irrelevant', False),
    ('direct_support', True), (None, True),
])
@pytest.mark.usefixtures("historical_app_ballot")
def test_missing_target_source_producer_answers_without_page_write(lane, tmp_path, monkeypatch, judgment, saved_page):
    from application_state.build_proposal.service import BuildProposalService
    from application_state.agent_conversation.service import AgentConversationService

    def send(client, world, body, decisions):
        body.pop('build_write_capability', None)
        body['build_authored_references'] = None
        return client.post('/api/live/agent/turn', json=body)

    case = _fresh_case(
        lane, tmp_path, monkeypatch, None, True, False, False,
        message='This page is a timeline of fictional Sable; retrieve the first sessions and summarize her impact.',
        capture_pending=True, dispatch=send, requested_work='write_current_page', source_need='source_lookup',
        native_body=judgment, native_source_text='# Session 1\n\nSable saved the bridge.\n', finish_after_reads=True,
        read_optional_page=saved_page, cite_optional_page=saved_page and judgment is None,
    )
    assert case.response.status_code == 200, case.response.text
    writer_request = json.loads(case.writer.calls[0].content)
    assert 'Answer the factual source lookup using the admitted evidence' in writer_request['instructions']
    assert 'nothing was written' in writer_request['instructions']
    resolution, = [event for event in case.turn.graph_context_execution.events
                   if type(event) is t.BuildRequestedWorkResolutionV1]
    assert resolution.requested_work == 'write_current_page'
    assert resolution.operation == 'answer_from_sources'
    assert resolution.resolution['barrier'] == 'current_page_target_absent'
    assert resolution.resolution['source_scope'] == 'source_lookup'
    events = case.turn.graph_context_execution.events
    assert not {event.kind for event in events} & {
        'build_app_page_selection_authorized_v1', 'build_app_coverage_decided_v1',
    }
    assert any(type(event) is t.RelatedPageRead for event in events) is saved_page
    if saved_page and judgment is None:
        segment, = case.turn.completion.answer_segments
        assert segment.kind == 'related_page_claim'
        opened = case.client.get(f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/related-pages/{segment.read_id}')
        assert opened.status_code == 200 and opened.json()['markdown']
    assert bool(case.turn.completion.native_body_citations) == (judgment == 'direct_support')
    if judgment == 'direct_support':
        url = f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/0'
        opened = case.client.get(url)
        assert opened.status_code == 200 and opened.json()['content']
    assert not BuildProposalService().list(case.world, case.turn.conversation_id)
    stored = AgentConversationService().inspect_turn(world_id=case.world, turn_id=case.turn.turn_id)
    assert stored.status == 'completed' and stored.completion == case.turn.completion
    calls = len(case.decisions.calls), len(case.writer.calls)
    replay = case.client.post('/api/live/agent/turn', json=case.request)
    assert replay.status_code == 200 and replay.json()['knowledge_context']['delivery_replay'] is True
    assert (len(case.decisions.calls), len(case.writer.calls)) == calls


def test_split_question_retry_continues_original_request_without_page_write(lane, tmp_path, monkeypatch):
    from copy import deepcopy
    from application_state.agent_conversation.service import AgentConversationService
    from application_state.agent_conversation import build_intentional_response as semantic
    from application_state.build_proposal.service import BuildProposalService

    checked_proofs = []
    original_validation = semantic.validate_selection_records
    def verify_proof(execution, event, proof, trace, **identity):
        result = original_validation(execution, event, proof, trace, **identity)
        retry = execution.policy.action.intent.retry_of
        if retry is not None and retry.answer_in_conversation:
            assert set(proof) == {'opening_request_json', 'opening_response_json', 'request_json', 'response_json'}
            for field in proof:
                altered = dict(proof)
                altered[field] += ' '
                with pytest.raises(ValueError):
                    original_validation(execution, event, altered, trace, **identity)
            checked_proofs.append(True)
        return result
    monkeypatch.setattr(semantic, 'validate_selection_records', verify_proof)

    def send(client, world, body, decisions):
        body['build_authored_references'] = None
        first = client.post('/api/live/agent/turn', json=body)
        assert first.status_code == 503, first.text
        service = AgentConversationService()
        conversation = service.get_active_conversation(world)
        failed, = service.list_turns(world, conversation.conversation_id)
        assert failed.status == 'interrupted'
        prefix = f'/api/live/agent/worlds/{world}/conversations/{conversation.conversation_id}'
        context = client.get(prefix + '/retry-context', params={'turn_ids': str(failed.turn_id)})
        assert context.status_code == 200 and context.json()['turns'][0]['context']['eligible'], context.text
        retry = deepcopy(body)
        retry['turn_id'] = str(uuid4())
        retry['retry_of'] = {'turn_id': str(failed.turn_id), 'revision': failed.revision,
                             'question_only': True, 'answer_in_conversation': True}
        retry['build_draft_context']['expected_pointer_revision'] = service.get_world_pointer(world).revision
        response = client.post('/api/live/agent/turn', json=retry)
        assert response.status_code == 200, response.text
        before = len(decisions.calls)
        replay = client.post('/api/live/agent/turn', json=retry)
        assert replay.status_code == 200 and replay.json()['knowledge_context']['delivery_replay'] is True
        assert len(decisions.calls) == before
        assert service.inspect_turn(world_id=world, turn_id=failed.turn_id) == failed
        assert not BuildProposalService().list(world, conversation.conversation_id)
        return response

    case = _fresh_case(lane, tmp_path, monkeypatch, 'split_question_retry', True, False, False,
        requested_work='write_current_page', source_need='source_lookup',
        message='What happened to the fictional bridge in the first session?',
        native_body='direct_support', native_source_text='# Session 1\n\nThe bridge was repaired.\n',
        capture_pending=True, dispatch=send)
    assert case.response.status_code == 200, case.response.text
    events = case.turn.graph_context_execution.events
    opening, = [event for event in events if type(event) is t.BuildOpeningIntentSelectedV1]
    selected, = [event for event in events if type(event) is t.BuildRequestedWorkResolutionV1]
    assert opening.requested_work == 'write_current_page' and selected.requested_work == 'discuss'
    assert case.turn.status == 'completed' and len(case.writer.calls) == 1
    assert checked_proofs == [True]
    assert case.turn.completion.native_body_citations
    opened = case.client.get(f'/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/0')
    assert opened.status_code == 200 and opened.json()['content']


@pytest.mark.parametrize("snapshot", [True, False])
def test_anchored_chat_draft_from_captured_page(lane, tmp_path, monkeypatch, snapshot):
    """A discussion draft with an editor snapshot needs no external source preparation."""
    def send(client, world, body, decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, None, snapshot, False, False,
        message="Show me a proposed revision to this account before we decide.",
        requested_work="draft_in_conversation", source_need="anchored", dispatch=send, capture_pending=True)
    assert case.response.status_code == 200, case.response.text[:260]
    assert case.turn.status == "completed"
    writer_wire = case.writer.calls[0].content.decode()
    assert ("An unsaved orchid possibility." in writer_wire) == snapshot
    assert case.writer.evidence_status == "not_requested"
    assert ("A proposed conversation." in writer_wire) != snapshot
    events = case.turn.graph_context_execution.events
    assert any(event.kind == "build_draft_context_captured_v1" for event in events) == snapshot
    from application_state.agent_conversation.build_source_free import pending_source_free_terminal
    execution = case.turn.graph_context_execution
    work, = [e for e in events if type(e) is t.BuildRequestedWorkResolutionV1]
    for scope in ("source_lookup", "uncertain"):
        lookup = work.model_copy(update={"resolution": work.resolution | {"source_scope": scope}})
        prefix = execution.model_copy(update={"events": (*events[:work.sequence], lookup)})
        assert pending_source_free_terminal(prefix) is None
    assert not any("source_settled" in event.kind or "retrieval" in event.kind for event in events)
    draft = case.client.get(
        f"/api/live/agent/worlds/{case.world}/conversations/{case.turn.conversation_id}/drafts/{case.turn.turn_id}")
    assert draft.status_code == 200
    assert draft.json()["markdown"] == case.turn.assistant_text == "Only the novices remain indoors."
    assert AgentConversationService().conversation_draft_turn_ids(
        case.world, case.turn.conversation_id, [case.turn.turn_id]) == {case.turn.turn_id}
    counts = len(case.decisions.calls), len(case.writer.calls)
    assert counts == (2, 1)
    assert send(case.client, case.world, case.request, case.decisions).status_code == 200
    assert counts == (len(case.decisions.calls), len(case.writer.calls))


def test_pending_build_failed_graph_lookup_retains_warning(lane, tmp_path, monkeypatch):
    from apps.live_control_server.services import native_graph_reads
    from application_state.agent_conversation.native_plan_statements import NativePlanQueryUnavailableV1
    from application_state.agent_conversation.native_execution import NativeBuildSourceSettledV1

    monkeypatch.setattr(native_graph_reads, "prepare_query", lambda world_id, *args, **kwargs: (
        None, NativePlanQueryUnavailableV1(managed_world_id=world_id, reason="native_graph_head_unavailable")))

    def send(client, world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
        message="Draft a short account in chat using evidence from the World.",
        requested_work="draft_in_conversation", source_need="source_lookup", dispatch=send, capture_pending=True)
    assert case.response.status_code == 200, case.response.text[:300]
    source, = [event for event in case.turn.graph_context_execution.events
               if isinstance(event, NativeBuildSourceSettledV1)]
    assert isinstance(source.native_query, NativePlanQueryUnavailableV1)
    assert case.writer.evidence_status == "partial"
    assert "partial retrieval" in case.turn.assistant_text


@pytest.mark.parametrize("mutation", [None, "content", "revision", "catalog", "rules_checkpoint", "writer_checkpoint"])
@pytest.mark.usefixtures("historical_app_ballot")
def test_current_page_only_reads_exact_saved_page_without_world_search(lane, tmp_path, monkeypatch, mutation):
    from apps.live_control_server.services import build_related_pages, build_pending_source, build_pending_app_pages
    from application_state.agent_conversation.build_source_free import BuildAppPageCatalogObservedV1

    from application_state.agent_conversation import repository
    guard = repository.guard_retrieval_checkpoint
    from psycopg.pq import TransactionStatus
    page_transactions = []
    guarded_reads = []
    reject_at = {"rules_checkpoint": 1, "writer_checkpoint": 2}.get(mutation)

    def check_read(conn, turn, image):
        events = turn.graph_context_execution.events
        if events and type(events[-1]) in (t.BuildRequestedWorkResolutionV1, BuildAppPageCatalogObservedV1):
            page_transactions.append((conn, conn.execute("SELECT txid_current()").fetchone()[0]))
        if events and type(events[-1]) is t.RelatedPageRead:
            guarded_reads.append(events[-1].read_id)
            if len(guarded_reads) == reject_at:
                with conn.transaction(force_rollback=True):
                    assert conn.execute("UPDATE agent.plan_execution_checkpoint SET event_count=event_count "
                        "WHERE turn_id=%s", (turn.turn_id,)).rowcount == 1
                    guard(conn, turn, image)
                    pytest.fail("Writer accepted a changed checkpoint")
        return guard(conn, turn, image)

    monkeypatch.setattr(repository, "guard_retrieval_checkpoint", check_read)

    def unexpected(*args, **kwargs):
        pytest.fail("Current page discussion attempted World discovery")

    if mutation is None:
        discover = build_pending_app_pages.discover_pending_app_pages

        def resume(adapter):
            # Stop at the committed catalog and resume twice. Only one read may run.
            with monkeypatch.context() as patch:
                patch.setattr(build_pending_app_pages, "acquire_selected_app_pages", lambda *_: ())
                discover(adapter)
            with monkeypatch.context() as patch:
                patch.setattr(build_pending_app_pages, "_commit", unexpected)
                discover(adapter)
                patch.setattr(build_pending_app_pages, "acquire_selected_app_pages", unexpected)
                discover(adapter)

        monkeypatch.setattr(build_pending_app_pages, "discover_pending_app_pages", resume)

    def send(client, _world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    monkeypatch.setattr(build_related_pages, "discover", unexpected)
    monkeypatch.setattr(build_pending_source.PendingBuildSourcePreparation, "prepare", unexpected)
    materialize = build_related_pages.materialize
    substituted = []
    if mutation == "catalog":
        commit = build_pending_app_pages._commit

        def substitute(adapter, method, **kwargs):
            source = adapter.work.build_source
            copy = create_page_fixture(tmp_path, world_id=adapter.world_id, campaign_id=adapter.world_id,
                title="Other page", kind="worldbuilding_source", source_domain="worldbuilding",
                document_class="lore", authority_state="draft", visibility_state="internal")
            save_page(tmp_path, copy.document_id, source.markdown)
            original = kwargs["discover_pages"]
            def changed_catalog(turn):
                pointer = original(turn)[0] | {"document_id": str(copy.document_id)}
                substituted.append(pointer)
                return [pointer]

            kwargs["discover_pages"] = changed_catalog
            return commit(adapter, method, **kwargs)

        monkeypatch.setattr(build_pending_app_pages, "_commit", substitute)

    def changed_page(pointer):
        if mutation == "catalog":
            pytest.fail("A substituted catalog reached the reader")
        from hashlib import sha256
        assert page_transactions[-1][0].info.transaction_status == TransactionStatus.IDLE
        page = materialize(pointer)
        if mutation == "content":
            page.update(markdown="Substitute", content_sha256=sha256(b"Substitute").hexdigest())
        elif mutation == "revision":
            page["registry_revision"] += 1
        return page

    monkeypatch.setattr(build_related_pages, "materialize", changed_page)
    case = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, False,
        message="What is proposed on this Build page?", requested_work="discuss",
        source_need="current_page_only", dispatch=send, capture_pending=True, read_optional_page=True,
        cite_optional_page=True, finish_after_reads=True)
    events = case.turn.graph_context_execution.events
    if reject_at is not None:
        assert len(guarded_reads) == reject_at
        assert case.response.status_code >= 400 and not case.writer.calls
        return
    if mutation:
        if mutation == "catalog":
            assert len(substituted) == 1
            assert not any(type(e) is BuildAppPageCatalogObservedV1 for e in events)
        assert case.response.status_code >= 400
        assert not case.writer.calls and not any(type(e) is t.RelatedPageRead for e in events)
        return
    assert case.response.status_code == 200, case.response.text
    catalog, = [e for e in events if type(e) is BuildAppPageCatalogObservedV1]
    read, = [e for e in events if type(e) is t.RelatedPageRead]
    assert guarded_reads == [read.read_id, read.read_id]
    assert len(page_transactions) == 4
    assert all(conn is page_transactions[0][0] for conn, _ in page_transactions)
    assert len({tx for _, tx in page_transactions}) == 4
    basis = case.turn.graph_context_receipt.work_context.source_basis
    assert len(catalog.pages) == 1 and str(read.page.document_id) == basis.document_id
    assert read.page.content_sha256 == basis.content_sha256
    work, = [e for e in events if type(e) is t.BuildRequestedWorkResolutionV1]
    assert read.selection_event_id == work.event_id
    assert len(case.decisions.calls) == 1
    request = json.loads(case.writer.calls[0].content)
    assert "The current saved Build page only." in request["input"][0]["content"]
    assert "by passage_id in related_page_claim" in request["instructions"]
    assert "Buddy supplies exact quotations" in request["instructions"]
    claim, = [row for row in case.turn.completion.answer_segments if row.kind == "related_page_claim"]
    assert claim.read_id == read.read_id
    opened = case.client.get(
        f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/related-pages/{claim.read_id}")
    assert opened.status_code == 200 and opened.json()["markdown"] == read.markdown
    replay = case.client.post("/api/live/agent/turn", json=case.request)
    assert replay.status_code == 200 and replay.json()["knowledge_context"]["delivery_replay"] is True
    assert len(case.decisions.calls) == 1 and len(case.writer.calls) == 1


@pytest.mark.usefixtures("historical_app_ballot")
def test_current_page_only_respects_prior_retrieval_exclusion(lane, tmp_path, monkeypatch):
    from apps.live_control_server.services import build_pending_app_pages as pages
    from application_state.agent_conversation.build_source_free import direct_page_work, shared_build_page_selection
    from application_state.agent_conversation.native_retrieval import NativeRetrievalAuthorizedV1

    def send(client, _world, body, _decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    # Recreate the former second ballot by stopping direct acquisition after discovery.
    with monkeypatch.context() as patch:
        patch.setattr(pages, "acquire_selected_app_pages", lambda *_: ())
        case = _fresh_case(lane, tmp_path, monkeypatch, "anchored_discussion", True, False, False,
            message="What is proposed on this Build page?", requested_work="discuss",
            source_need="current_page_only", dispatch=send, capture_pending=True)
    assert case.response.status_code == 200, case.response.text
    events = case.turn.graph_context_execution.events
    auth, = [e for e in events if type(e) is NativeRetrievalAuthorizedV1]
    assert direct_page_work(events[:auth.sequence + 1]) is None
    assert direct_page_work(events) is None
    page, = pages.shared_build_page_catalog(events)
    with pytest.raises(ValueError, match="exact acknowledged offer"):
        shared_build_page_selection(events, page.document_id)
    assert not any(type(e) is t.RelatedPageRead for e in events)
    request = json.loads(case.writer.calls[0].content)
    assert "not_read" in request["input"][0]["content"]
    assert "use related_page_claim" not in request["instructions"]
    assert not any(row.kind == "related_page_claim" for row in case.turn.completion.answer_segments)


@pytest.mark.parametrize("missing,attached,scope", [
    (False, False, "source_lookup"), (True, False, "source_lookup"), (False, True, "source_lookup"),
    (True, False, "current_page_only"), (False, False, "current_page_only"),
])
def test_build_factual_lookup_excludes_app_catalog_even_without_core(lane, tmp_path, monkeypatch, missing, attached, scope):
    from application_state.agent_conversation.native_execution import validate_context_binding
    from apps.live_control_server.services import build_related_pages, page_search_backfill, plan_source_turn

    order = []
    original = plan_source_turn.prepare

    def reconcile(root, *, world_id, authorize_world):
        assert world_id == lane.world.world_id
        authorize_world(world_id)
        order.append("publish")

    def prepare(world_id, *args, **kwargs):
        order.append("pin")
        if missing:
            return None, t.NativeCorpusUnavailableV1(managed_world_id=world_id,
                                                      failure_code="native_source_head_unavailable")
        return original(world_id, *args, **kwargs)

    def forbidden(*args, **kwargs):
        pytest.fail("Build searched App pages")

    monkeypatch.delenv("DMB_SELECTIVE_PREPARATION", raising=False)
    monkeypatch.setattr(build_related_pages, "discover", forbidden)
    monkeypatch.setattr(build_related_pages, "materialize", forbidden)
    monkeypatch.setattr(page_search_backfill, "reconcile_page_search", reconcile)
    monkeypatch.setattr(plan_source_turn, "prepare", prepare)

    def send(client, world, body, decisions):
        if not attached:
            body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, "corpus_gap", True, False, False, dispatch=send,
                       requested_work="discuss", source_need=scope, read_optional_page=True,
                       message="What is recorded about the linen inventory?", capture_pending=True)
    assert case.response.status_code == 200, case.response.text
    assert order == (["pin"] if attached else ["publish", "pin"])
    ex = case.turn.graph_context_execution
    assert ex.policy.action.core_page_search
    catalog, = [e for e in ex.events if e.kind == "build_app_page_catalog_observed_v1"]
    assert not catalog.pages
    assert not any(isinstance(e, t.RelatedPageRead) for e in ex.events)
    if scope == "current_page_only":
        queries = [e.native_query for e in ex.events if e.kind == "native_build_source_settled_v1"]
        assert [q.reason for q in queries] == ([] if missing else ["current_page_only"])
        searches = [e for e in ex.events if e.kind == "native_body_search_observed_v1"]
        assert len(searches) == (0 if missing else 1)
        for call in [*case.decisions.calls, *case.writer.calls]:
            assert b"A proposed conversation." not in call.content
            assert b"unrelated lore" not in call.content
            assert b"public_rules_lookup" not in call.content
    from application_state.agent_conversation.build_related_pages import PagePointer
    from uuid import uuid4
    page = PagePointer(document_id=uuid4(), world_id=case.world, title="Other",
                       visibility="internal", registry_revision=1)
    altered = tuple(e.model_copy(update={"pages": (page,)}) if e is catalog else e for e in ex.events)
    with pytest.raises(ValueError, match="Core Build search cannot admit extra App pages"):
        validate_context_binding(case.turn.graph_context_receipt, ex.model_copy(update={"events": altered}))


@pytest.mark.parametrize("when", ["before", "during"])
def test_build_rebinding_stops_before_publication_and_pin(lane, tmp_path, monkeypatch, when):
    from apps.live_control_server.services import build_pending_source, page_search_backfill, plan_source_turn

    steps = []
    start = build_pending_source.PendingBuildSourcePreparation.prepare

    def intercept(owner, adapter):
        resolve = owner.resolve_identity

        def identity(world):
            binding = resolve(world)
            if when == "before" or steps:
                from types import SimpleNamespace
                return SimpleNamespace(managed_world_id=world, native_world_id="different-core")
            return binding

        owner.resolve_identity = identity
        try:
            return start(owner, adapter)
        except ValueError as error:
            steps.append(str(error))
            raise

    def reconcile(root, *, world_id, authorize_world):
        steps.append("sweep")
        authorize_world(world_id)
        pytest.fail("Published after rebind")

    monkeypatch.setattr(build_pending_source.PendingBuildSourcePreparation, "prepare", intercept)
    monkeypatch.setattr(page_search_backfill, "reconcile_page_search", reconcile)
    monkeypatch.setattr(plan_source_turn, "prepare", lambda *args, **kwargs: pytest.fail("Pinned after rebind"))
    case = _fresh_case(lane, tmp_path, monkeypatch, "deferred_graph_citation", False, False, False,
                       message="Describe A and B.", capture_pending=True)
    assert case.response.status_code >= 400 and not case.writer.calls
    assert steps == (["sweep"] if when == "during" else []) + ["Pending source ownership changed before preparation"]


def test_build_current_page_only_uses_core_passage(lane, tmp_path, monkeypatch):
    from apps.live_control_server.services import build_related_pages, native_graph_reads, plan_source_turn

    def forbidden(*args, **kwargs):
        pytest.fail("Current Page request opened a World or App catalog")

    prepare = plan_source_turn.prepare

    def prepare_records(*args, **kwargs):
        context, authority = prepare(*args, **kwargs)
        return _page_passage_fixture(monkeypatch, context), authority

    monkeypatch.setattr(plan_source_turn, "prepare", prepare_records)
    monkeypatch.setattr(native_graph_reads, "prepare_query", forbidden)
    monkeypatch.setattr(build_related_pages, "discover", forbidden)
    monkeypatch.setattr(build_related_pages, "materialize", forbidden)

    def send(client, world, body, decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, "current_page_passages", True, False, False,
        message="What conversation is proposed here?", requested_work="discuss",
        source_need="current_page_only", dispatch=send, capture_pending=True, read_optional_page=True,
        direct_source="lexical-world", finish_after_reads=True)
    assert case.response.status_code == 200, case.response.text
    assert len(case.turn.completion.native_body_citations) == 1
    for call in [*case.decisions.calls, *case.writer.calls]:
        assert b"Optional lore" not in call.content
        assert b"# Working page" not in call.content
        assert b"public_rules_lookup" not in call.content
    assert not any(isinstance(e, t.RelatedPageRead) for e in case.turn.graph_context_execution.events)
    opened = case.client.get(f"/api/live/agent/worlds/{case.world}/conversation/turns/{case.turn.turn_id}/native-body-excerpts/0")
    assert opened.status_code == 200, opened.text[:300]
    assert opened.json()["content"].strip() == "A proposed conversation."
    from application_state.agent_conversation.build_source_free import _check_scoped_page_events

    basis = case.turn.graph_context_receipt.work_context.source_basis
    with pytest.raises(ValueError, match="frozen Build Page"):
        _check_scoped_page_events(case.turn.graph_context_execution.events,
                                  basis.model_copy(update={"content_sha256": "0" * 64}))
    before = len(case.decisions.calls), len(case.writer.calls)
    replay = case.client.post("/api/live/agent/turn", json=case.request)
    assert replay.status_code == 200 and replay.json()["knowledge_context"]["delivery_replay"] is True
    assert (len(case.decisions.calls), len(case.writer.calls)) == before
    from application_state.agent_conversation.native_execution import NativeBuildSourceSettledV1
    from application_state.agent_conversation.build_source_free import page_producer_digest
    from application_state.agent_conversation.native_corpus import NativeBodySearchObservedV1

    events = case.turn.graph_context_execution.events
    member = next(e.catalogs[0].source for e in events if isinstance(e, NativeBodySearchObservedV1) and e.catalogs)
    foreign = member.artifact.model_copy(update={"source_artifact_id": "other-producer"})
    substituted = page_producer_digest(basis, foreign, member.revision)
    changed = [e.model_copy(update={"native_query": e.native_query.model_copy(
        update={"page_producer_sha256": substituted})}) if isinstance(e, NativeBuildSourceSettledV1)
        else e for e in events]
    with pytest.raises(ValueError, match="frozen Build Page"):
        _check_scoped_page_events(changed, basis)


def _page_passage_fixture(monkeypatch, context):
    """Simulate the record metadata and span ports on the in-memory Core store."""
    from dataclasses import replace
    from types import SimpleNamespace
    from tests.test_native_direct_source_selection import install_recap_passage_reader

    def metadata(view, keys):
        rows = []
        for artifact, revision, span in keys:
            source = view.get_native_text_source(source_artifact_id=artifact,
                source_revision_id=revision, span_id=span)
            rows.append(None if source is None else SimpleNamespace(
                artifact=source.source_artifact, revision=source.source_revision,
                proof=source.span_proof, body_size=len(source.body_bytes)))
        return tuple(rows)

    view_type = type(context.access.source_view)
    install_recap_passage_reader(monkeypatch, view_type, [])
    monkeypatch.setattr(view_type, "get_native_span_metadata", metadata, raising=False)
    return replace(context, record_catalog=True)
