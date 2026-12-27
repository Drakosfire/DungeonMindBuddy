"""The retained closure has no recent-turn cutoff or fresh source acquisition."""
from hashlib import sha256
import json
from types import SimpleNamespace as NS
from uuid import uuid4

import pytest

from application_state.agent_conversation import types as t
from application_state.agent_conversation import retained_conversation as retained


def _followup(case, previous, message):
    from application_state.agent_conversation.service import AgentConversationService

    pointer = AgentConversationService().get_world_pointer(case.world)
    assert pointer.active_conversation_id == previous.conversation_id
    return case.request | dict(turn_id=str(uuid4()), message=message, conversation_baseline=dict(
        expected_active_conversation_id=str(previous.conversation_id),
        expected_pointer_revision=pointer.revision, observed_reply_id=str(previous.turn_id)))


def fixture_closure(count=60):
    world, chat = 'retained-world', uuid4()
    basis = t.BuildSourceContextBasisV1(world_id=world, document_id=str(uuid4()),
        registry_revision=1, content_sha256='a' * 64, visibility='internal')
    text = 'Ashbell has three bridges; this is authored setting, not a played event.'
    turns = []
    for i in range(count):
        event = t.ValidatedBuildSectionReadV1(kind='validated_build_section_read_v1',
            event_id=uuid4(), sequence=0, read_id=uuid4(), source_basis=basis,
            source_class='saved_authored_source_not_played_truth', line_start=1, line_end=1,
            text=text, excerpt_sha256=sha256(text.encode()).hexdigest())
        turns.append(NS(world_id=world, conversation_id=chat, turn_id=uuid4(),
            sequence=i + 1, attempt=1, status='completed', user_text=f'Constraint {i}',
            assistant_text=f'Answer {i}', completion=None,
            graph_context_execution=NS(events=(event,) if i in (0, 12) else ())))
    turns[-1].user_text = 'Correction: the fare is a memory, not coins. Keep identity unresolved.'
    current = NS(world_id=world, conversation_id=chat, turn_id=uuid4(), sequence=count + 1,
        attempt=2, graph_context_execution=NS(events=()))
    return current, turns


def capture(current, turns, authorize=lambda basis: None, seed=None):
    return retained.capture(current, turns, event_id=uuid4(), work_event_id=uuid4(),
        pointer_revision=7, authorize_authored=authorize, seed=seed)


def test_complete_history_and_deduplicated_occurrences_survive_more_than_fifty_turns():
    current, turns = fixture_closure()
    checked = []
    value = capture(current, turns, checked.append)
    assert len(value.history) == 60
    assert len(value.authored_context) == 1
    assert len(value.authored_context[0].occurrences) == 2
    assert len(checked) == 2
    execution = NS(events=(value,))
    messages = retained.dialogue_messages(execution)
    assert len(messages) == 120
    assert json.loads(messages[0]['content'])['conversation'] == turns[0].user_text
    assert 'Correction:' in messages[-2]['content']
    frame = retained.authored_frame(execution)
    assert frame[0]['from_turns'] == ['turn0', 'turn12']
    assert frame[0]['role'] == 'saved_authored_historical_not_played_truth'
    wire = json.dumps([messages, frame])
    for host_identity in (str(current.conversation_id), str(turns[0].turn_id),
                          value.authored_context[0].source_basis.document_id, 'a' * 64):
        assert host_identity not in wire
    restored = t.BuildPriorBodyEvidenceAdmittedV2.model_validate_json(value.model_dump_json())
    assert restored == value


@pytest.mark.parametrize('mutation', ['omitted', 'changed', 'extra'])
def test_producing_request_rejects_missing_changed_and_unadmitted_dialogue(mutation):
    current, turns = fixture_closure()
    execution = NS(events=(capture(current, turns),))
    messages = retained.dialogue_messages(execution)
    retained.validate_dialogue_request(execution, {'input': messages})
    if mutation == 'omitted':
        messages = messages[2:]
    elif mutation == 'changed':
        messages[0] = dict(role='user', content='changed')
    else:
        messages.append(dict(role='user', content='{"conversation":"unadmitted"}'))
    with pytest.raises(ValueError):
        retained.validate_dialogue_request(execution, {'input': messages})


@pytest.mark.parametrize('status', ['failed', 'interrupted'])
def test_failed_turn_preserves_user_constraints_without_assistant_or_read_evidence(status):
    current, turns = fixture_closure(2)
    turns[0].status = status
    value = capture(current, turns)
    assert value.history[0].user_text == turns[0].user_text
    assert value.history[0].assistant_text is None
    assert not value.authored_context
    assert all(row['role'] != 'assistant' or 'Answer 0' not in row['content']
               for row in retained.dialogue_messages(NS(events=(value,))))


@pytest.mark.parametrize('field', ['world_id', 'conversation_id', 'turn_id', 'sequence'])
def test_foreign_or_current_turn_cannot_enter_frozen_closure(field):
    current, turns = fixture_closure(2)
    setattr(turns[0], field, getattr(current, field) if field in ('turn_id', 'sequence')
            else ('foreign' if field == 'world_id' else uuid4()))
    with pytest.raises(ValueError, match='scope'):
        capture(current, turns)


def test_current_access_denial_is_not_replaced_with_a_search_or_omission():
    current, turns = fixture_closure(2)
    def deny(basis):
        raise ValueError('page no longer available')
    with pytest.raises(ValueError, match='no longer available'):
        capture(current, turns, deny)


def test_legacy_admission_does_not_change_historical_dialogue_codec():
    legacy = t.BuildPriorBodyEvidenceAdmittedV1(event_id=uuid4(), sequence=0,
        work_event_id=uuid4(), supports=())
    assert retained.dialogue_messages(NS(events=(legacy,))) is None
    retained.validate_dialogue_request(NS(events=(legacy,)), {'input': 'historical'})


from tests.test_native_plan_assertions import lane as lane


@pytest.mark.parametrize('turn_count,discussion', [(8, False), (60, False), (8, True)])
def test_ordinary_http_retains_early_uncited_reads_after_sixty_turns_without_editor_or_new_search(
        lane, tmp_path, monkeypatch, turn_count, discussion):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.native_corpus import acquired_body_reads
    from application_state.agent_conversation.service import AgentConversationService
    from application_state.agent_conversation.native_execution import NativeBuildQuerySettledV1

    synthesis = ('Recap everything we discussed, including the earlier saved notes. Do not search again.' if discussion
                 else 'Create a new page titled "Glass Regent" from the context we discussed. Do not search again.')
    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, True, False,
        native_body='irrelevant',
        requested_work=lambda message: ('discuss' if discussion else 'review_lore_page_from_conversation') if message == synthesis else 'discuss',
        source_need=lambda message: 'anchored' if message == synthesis else 'source_lookup')
    original = case.turn
    # The initial explicit source selection supplied the early read. Follow-ups
    # request reuse, not another author-selected source acquisition.
    case.request['build_authored_references'] = None
    from tests.page_fixtures import save_page
    from apps.live_control_server.services.workspace_document_registry import get_workspace_document_snapshot
    save_page(tmp_path, case.page.document_id, '# Changed revision\n\nA proposed conversation.\n\nAn added context note.\n')
    changed = get_workspace_document_snapshot(tmp_path, case.page.document_id)
    case.request['primary_work'].update(expected_revision=changed.loaded_revision,
        expected_content_sha256=changed.content_sha256)
    assert acquired_body_reads(original.graph_context_execution)
    assert not original.completion.native_body_citations
    assert any(isinstance(event, t.ValidatedBuildSectionReadV1)
               for event in original.graph_context_execution.events)
    # These are ordinary terminal turns, not synthetic database inserts or a
    # preconstructed writer request. They remain outside the final six-row view.
    for index in range(turn_count - 1):
        response = case.client.post('/api/live/agent/turn', json=case.request | {
            'turn_id': str(uuid4()), 'message': f'Author constraint {index}: retain the blue lantern as a proposal.'})
        assert response.status_code == 200, response.text
    from tests.page_fixtures import save_page
    from apps.live_control_server.services.workspace_document_registry import get_workspace_document_snapshot
    save_page(tmp_path, case.page.document_id, '# A newer saved revision\n\nA proposed conversation.\n\nA different current setting.\n')
    current = get_workspace_document_snapshot(tmp_path, case.page.document_id)
    case.request['primary_work'].update(expected_revision=current.loaded_revision,
        expected_content_sha256=current.content_sha256)
    from application_state.errors import (ApplicationStateConflictError,
        ApplicationStateNotFoundError, ApplicationStateValidationError)
    original_admit = AgentConversationService.admit_build_prior_body_evidence
    from time import perf_counter
    admission_times = []
    from application_state.agent_conversation import repository
    original_rows = repository.list_retained_build_turns
    decoded_rows = []
    def measured_rows(conn, current):
        result = original_rows(conn, current)
        decoded_rows.append({'rows': len(result[0]), 'exact_prefix_reused': result[1] is not None})
        return result
    monkeypatch.setattr(repository, 'list_retained_build_turns', measured_rows)
    fenced = []
    def checked_admit(owner, world, conversation, turn_id, **values):
        prior = owner.inspect_turn(world_id=world, turn_id=turn_id)
        for change in ({'expected_revision': values['expected_revision'] - 1},
                       {'expected_attempt': values['expected_attempt'] + 1}):
            with pytest.raises(ApplicationStateConflictError):
                original_admit(owner, world, conversation, turn_id, **(values | change))
            assert owner.inspect_turn(world_id=world, turn_id=turn_id) == prior
            fenced.append(change)
        with pytest.raises((ApplicationStateConflictError, ApplicationStateNotFoundError)):
            original_admit(owner, world, uuid4(), turn_id, **values)
        started = perf_counter()
        result = original_admit(owner, world, conversation, turn_id, **values)
        admission_times.append((perf_counter() - started) * 1000)
        return result
    monkeypatch.setattr(AgentConversationService, 'admit_build_prior_body_evidence', checked_admit)

    original_authorize = AgentConversationService.authorize_native_writer
    tampered = []
    stale_pointer_rejections = []
    def checked_authorize(owner, world, conversation, turn_id, **values):
        from apps.live_control_server.services.agent_turn_service import _json_node_count
        prior = owner.inspect_turn(world_id=world, turn_id=turn_id)
        admission = retained.admission(prior.graph_context_execution)
        if isinstance(admission, t.BuildPriorBodyEvidenceAdmittedV3):
            lock_world_state = repository.lock_world_state

            def lock_stale_pointer(conn, world_id):
                pointer = lock_world_state(conn, world_id)
                return pointer.model_copy(update={'revision': pointer.revision + 1})

            with monkeypatch.context() as stale:
                stale.setattr(repository, 'lock_world_state', lock_stale_pointer)
                with pytest.raises(ApplicationStateConflictError, match='lost its active conversation fence'):
                    original_authorize(owner, world, conversation, turn_id, **values)
            assert owner.inspect_turn(world_id=world, turn_id=turn_id) == prior
            stale_pointer_rejections.append(turn_id)
        if admission is not None:
            for mutation in ('omit', 'change'):
                request = json.loads(values['prepared_request_json'])
                if mutation == 'omit':
                    request['input'] = request['input'][2:]
                else:
                    request['input'][0]['content'] = '{"conversation":"changed older context"}'
                raw = json.dumps(request, ensure_ascii=False)
                auth = values['authorization'].model_copy(update={
                    'envelope_sha256': sha256(raw.encode()).hexdigest(),
                    'input_tokens': len(raw.encode()) + 64 * (1 + _json_node_count(request))})
                with pytest.raises(ApplicationStateValidationError):
                    original_authorize(owner, world, conversation, turn_id,
                        **(values | {'prepared_request_json': raw, 'authorization': auth}))
                assert owner.inspect_turn(world_id=world, turn_id=turn_id) == prior
                tampered.append(mutation)
        return original_authorize(owner, world, conversation, turn_id, **values)
    monkeypatch.setattr(AgentConversationService, 'authorize_native_writer', checked_authorize)
    if discussion:
        from apps.live_control_server.services import native_graph_reads, build_related_pages
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source
        def forbidden(*args, **kwargs):
            raise AssertionError('Anchored discussion attempted new source acquisition')
        monkeypatch.setattr(native_graph_reads, 'prepare_query', forbidden)
        monkeypatch.setattr(build_related_pages, 'acquire_selected_pages', forbidden)
        monkeypatch.setattr(native_corpus_source, 'open_native_corpus_member', forbidden)
        monkeypatch.setattr(native_corpus_source, 'read_native_corpus_member', forbidden)
    before = len(case.writer.calls)
    response = case.client.post('/api/live/agent/turn', json=case.request | {
        'turn_id': str(uuid4()), 'message': synthesis})
    assert response.status_code == 200, response.text
    owner = AgentConversationService()
    turn = max(owner.list_turns(case.world, original.conversation_id), key=lambda row: row.sequence)
    value = retained.admission(turn.graph_context_execution)
    assert value is not None
    assert type(value) is (t.BuildPriorBodyEvidenceAdmittedV3 if discussion else t.BuildPriorBodyEvidenceAdmittedV2)
    if discussion:
        raw = turn.graph_context_execution.model_dump(mode='python', by_alias=True)
        for event in raw['events']:
            if event['kind'] == value.kind:
                event['kind'] = 'build_prior_body_evidence_admitted_v2'
        with pytest.raises(ValueError, match='unique producing Build work decision'):
            type(turn.graph_context_execution).model_validate(raw)
    assert len(fenced) == 2 and tampered == ['omit', 'change']
    assert len(value.history) == turn_count
    assert value.history[0].turn_id == original.turn_id
    assert original.turn_id not in {pin.turn_id for pin in turn.graph_context_receipt.assembled_input.included_history}
    assert value.authored_context and value.native_context
    assert not acquired_body_reads(turn.graph_context_execution)
    assert not any(isinstance(event, NativeBuildQuerySettledV1) for event in turn.graph_context_execution.events)
    assert len(case.writer.calls) == before + 1
    request = json.loads(case.writer.calls[-1].content)
    assert request['input'][:turn_count * 2] == retained.dialogue_messages(turn.graph_context_execution)
    assert 'build_draft_context' not in case.request
    loaded = AgentConversationService().inspect_turn(world_id=case.world, turn_id=turn.turn_id)
    assert retained.admission(loaded.graph_context_execution) == value
    for citation in loaded.completion.native_body_citations:
        from application_state.agent_conversation.native_corpus import resolve_retained_body_citation
        _, _, text = resolve_retained_body_citation(loaded.graph_context_execution, citation)
        assert text
    for index in range(3):
        response = case.client.post('/api/live/agent/turn', json=case.request | {
            'turn_id': str(uuid4()), 'message': synthesis})
        assert response.status_code == 200, response.text
    assert len(stale_pointer_rejections) == (4 if discussion else 0)
    assert decoded_rows[0] == {'rows': turn_count, 'exact_prefix_reused': False}
    assert decoded_rows[1:] == [{'rows': 1, 'exact_prefix_reused': True}] * 3
    (tmp_path / 'retained-performance.json').write_text(json.dumps({
        'prior_turns': turn_count, 'admission_ms': admission_times,
        'decoded_rows': decoded_rows}, indent=2) + '\n')


def test_old_reader_refuses_retained_context_database_before_decoding(application_state_dsn, monkeypatch):
    from importlib import import_module
    from application_state import cli
    from application_state.errors import ApplicationStateMigrationError
    fence = import_module(
        'application_state.migrations.versions.20261127_0200_build_retained_context_fence'
    )
    assert fence.down_revision == '20261126_0199'
    cli.assert_at_head(dsn=application_state_dsn)
    with monkeypatch.context() as old:
        old.setattr(cli, '_alembic_head', lambda: fence.down_revision)
        with pytest.raises(ApplicationStateMigrationError):
            cli.assert_at_head(dsn=application_state_dsn)
    with pytest.raises(RuntimeError, match='forward recovery'):
        fence.downgrade()


def test_repeated_synthesis_reuses_exact_prior_closure_without_recursive_history_decoding():
    current, turns = fixture_closure()
    first = capture(current, turns)
    completed = NS(**{key: getattr(current, key) for key in (
        'world_id', 'conversation_id', 'turn_id', 'sequence', 'attempt')},
        status='completed', user_text='Create the page from all this context.',
        assistant_text='A proposed page, not a completed save.', completion=None,
        graph_context_execution=NS(events=(first,)))
    successor = NS(world_id=current.world_id, conversation_id=current.conversation_id,
        turn_id=uuid4(), sequence=current.sequence + 1, attempt=1,
        graph_context_execution=NS(events=()))
    second = capture(successor, (completed,), seed=first)
    assert second.history[:-1] == first.history
    assert second.history[-1].turn_id == completed.turn_id
    assert second.authored_context == first.authored_context
    assert second.native_context == first.native_context
    assert len(retained.dialogue_messages(NS(events=(second,)))) == 122


def test_late_prior_completion_is_not_hidden_by_a_newer_retained_prefix(lane, tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from tests.test_surface_native_build_ordinary import _fresh_case
    from tests.page_fixtures import save_page
    from apps.live_control_server.services.workspace_document_registry import get_workspace_document_snapshot
    from application_state.agent_conversation import AgentConversationService, repository

    entered, release = Event(), Event()
    stalled = 'Retain this late-completing earlier constraint: the lantern rings only for lies.'
    synthesis = 'Create a page titled "Glass Regent" from our conversation.'
    def before_provider(adapter, provider):
        if adapter.request.message == stalled and provider == 'typesafe' and not entered.is_set():
            entered.set()
            assert release.wait(60), 'overlapping-turn fixture did not release its provider'
    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, True, False,
        native_body='irrelevant', before_provider=before_provider,
        requested_work=lambda message: 'review_lore_page_from_conversation' if message == synthesis else 'discuss',
        source_need=lambda message: 'anchored' if message == synthesis else 'source_lookup')
    case.request['build_authored_references'] = None
    save_page(tmp_path, case.page.document_id, '# Retained notes\n\nA proposed conversation.\n')
    current = get_workspace_document_snapshot(tmp_path, case.page.document_id)
    case.request['primary_work'].update(expected_revision=current.loaded_revision,
        expected_content_sha256=current.content_sha256)
    selections = []
    original_rows = repository.list_retained_build_turns
    def observe_rows(conn, current):
        rows, seed = original_rows(conn, current)
        selections.append((tuple(row.sequence for row in rows), seed is not None))
        return rows, seed
    monkeypatch.setattr(repository, 'list_retained_build_turns', observe_rows)
    owner = AgentConversationService()
    def submit(message):
        return case.client.post('/api/live/agent/turn', json=case.request | {
            'turn_id': str(uuid4()), 'message': message})
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(submit, stalled)
        try:
            assert entered.wait(10)
            first = submit(synthesis)
            assert first.status_code == 200, first.text
            seed_owner = max(owner.list_turns(case.world, case.turn.conversation_id), key=lambda row: row.sequence)
            first_closure = retained.admission(seed_owner.graph_context_execution)
            assert first_closure is not None
            assert stalled not in [row.user_text for row in first_closure.history]
        finally:
            release.set()
        completed = pending.result(timeout=30)
        assert completed.status_code == 200, completed.text
    last = submit(synthesis)
    assert last.status_code == 200, last.text
    final = max(owner.list_turns(case.world, case.turn.conversation_id), key=lambda row: row.sequence)
    closure = retained.admission(final.graph_context_execution)
    assert closure is not None
    assert any(row.user_text == stalled and row.assistant_text is not None for row in closure.history)
    assert selections == [((1,), False), ((1, 2, 3), False)]


@pytest.mark.parametrize('boundary', ['admission', 'writer'])
def test_reset_fences_retained_capture_and_physical_writer_dispatch(lane, tmp_path, monkeypatch, boundary):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation import AgentConversationService
    synthesis = 'Create a page titled "Glass Regent" from our conversation.'
    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
        native_body='irrelevant',
        requested_work=lambda message: 'review_lore_page_from_conversation' if message == synthesis else 'discuss',
        source_need=lambda message: 'anchored' if message == synthesis else 'source_lookup')
    case.request['build_authored_references'] = None
    method = 'admit_build_prior_body_evidence' if boundary == 'admission' else 'authorize_native_writer'
    original = getattr(AgentConversationService, method)
    resets = []
    def reset_first(owner, world, conversation, turn_id, **values):
        current = owner.inspect_turn(world_id=world, turn_id=turn_id)
        if current.user_text == synthesis:
            pointer = owner.get_world_pointer(world)
            receipt = owner.new_conversation(t.ConversationCommand(world_id=world,
                command_id=uuid4(), expected_pointer_revision=pointer.revision,
                expected_active_conversation_id=conversation))
            resets.append(receipt)
        return original(owner, world, conversation, turn_id, **values)
    monkeypatch.setattr(AgentConversationService, method, reset_first)
    before = len(case.writer.calls)
    response = case.client.post('/api/live/agent/turn', json=case.request | {
        'turn_id': str(uuid4()), 'message': synthesis})
    assert response.status_code in (409, 503), response.text
    assert len(resets) == 1
    assert len(case.writer.calls) == before
    assert AgentConversationService().get_world_pointer(case.world).active_conversation_id != case.turn.conversation_id


def test_actual_mixed_unclaimed_completion_retains_approved_rules_dialogue_without_base_evidence(application_state_dsn):
    from tests.application_state.test_agent_conversation_postgres import _accepted_execution_turn
    from tests.application_state.test_rules_authority_completion import ready_rules, join_graph_provider
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.rules_authority_completion import MixedTurnResultV1
    owner = AgentConversationService()
    _, _, _, turn = _accepted_execution_turn(owner, 'retained-unclaimed-world')
    turn, result = ready_rules(application_state_dsn, turn)
    turn = join_graph_provider(application_state_dsn, owner, turn, result)
    fields = result.model_dump(mode='json', by_alias=True)
    fields['expected_turn_revision'] = turn.revision
    fields['composition']['base_disposition'] = 'unclaimed'
    completed = owner.complete_mixed_turn(MixedTurnResultV1.model_validate_json(json.dumps(fields)))
    assert completed.base_projection.kind == 'unclaimed'
    current = NS(world_id=turn.world_id, conversation_id=turn.conversation_id,
        turn_id=uuid4(), sequence=turn.sequence + 1, attempt=1, graph_context_execution=NS(events=()))
    value = capture(current, (completed,))
    assert value.history[0].user_text == turn.user_text
    assert value.history[0].assistant_text == completed.assistant_text
    assert not value.history[0].base_approved
    assert value.history[0].proposed_work is None and not value.history[0].proposal_context
    assert not value.authored_context and not value.native_context


def test_actual_approved_mixed_http_reply_retains_visible_questions(lane, tmp_path, monkeypatch):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.rules_authority_reads import MixedCompletedTurnV1
    from application_state.agent_conversation import work_plan as w
    from application_state.build_proposal.types import BuildWriteCapability
    case = _fresh_case(lane, tmp_path, monkeypatch, 'mixed_questions', True, False, False)
    step = w.StepV2(step_id=uuid4(), text='Can I end my move in an occupied space?',
        selected=True, kind='discuss', references=())
    deferred = w.StepV2(step_id=uuid4(), text='Write a paragraph only after placement is chosen.',
        selected=False, kind='prepare_insertion', references=())
    plan = w.save(case.world, case.turn.conversation_id, case.turn.turn_id,
        w.ReviewV3(expected_revision=0, objective='Choose placement before writing.',
                   steps=[step, deferred], root_references=case.selected.references))
    continued = w.continue_step(case.world, case.turn.conversation_id, case.turn.turn_id,
        w.Continue(expected_revision=plan['revision'], step_id=step.step_id, command_id=uuid4()))
    dispatch = continued['dispatch']
    snapshot = case.draft.snapshot
    cap = BuildWriteCapability(idempotency_key=uuid4(), conversation_id=case.draft.conversation_id,
        expected_pointer_revision=case.draft.expected_pointer_revision,
        draft_markdown=snapshot.draft_markdown,
        basis=dict(**{key: getattr(snapshot, key) for key in ('world_id', 'document_id',
            'registry_revision', 'content_sha256', 'visibility', 'draft_sha256', 'editor_sha256',
            'draft_generation')}, caret=1, selection_generation=0))
    case.writer.review = {'kind': 'questions', 'questions': [{'text': 'Where should the lamp stand?', 'options': None}]}
    response = case.client.post('/api/live/agent/turn', json=case.request | {
        'client_thread_id': dispatch['client_thread_id'], 'turn_id': dispatch['client_turn_id'],
        'message': dispatch['message'], 'reviewed_step': continued['reviewed_step'],
        'build_write_capability': cap.model_dump(mode='json'),
        'build_authored_references': dispatch['authored_references']})
    assert response.status_code == 200, response.text
    owner = AgentConversationService()
    completed = max(owner.list_turns(case.world, case.turn.conversation_id), key=lambda row: row.envelope.sequence
                    if isinstance(row, MixedCompletedTurnV1) else row.sequence)
    assert isinstance(completed, MixedCompletedTurnV1)
    assert completed.base_projection.kind == 'approved'
    envelope = completed.envelope
    current = NS(world_id=envelope.world_id, conversation_id=envelope.conversation_id,
        turn_id=uuid4(), sequence=envelope.sequence + 1, attempt=1, graph_context_execution=NS(events=()))
    value = capture(current, (completed,))
    assert value.history[0].assistant_text == completed.assistant_text
    visible = {'kind': 'questions', 'questions': [{'text': 'Where should the lamp stand?'}]}
    assert value.history[0].proposed_work.model_dump(mode='json') == visible
    from application_state.agent_conversation.repository import _build_dialogue_item
    assert _build_dialogue_item(completed)['collaboration'] == visible
    wire = json.dumps(retained.dialogue_messages(NS(events=(value,))))
    assert str(envelope.turn_id) not in wire
    assert str(completed.accepted_binding_sha256) not in wire


def test_discussion_reuse_is_versioned_and_fresh_lookup_keeps_acquisition():
    from application_state.agent_conversation.native_corpus import is_prior_conversation_work
    assert not is_prior_conversation_work('discuss', 'anchored')
    assert is_prior_conversation_work('discuss', 'anchored', allow_discussion=True)
    for scope in ('source_lookup', 'uncertain'):
        assert not is_prior_conversation_work('discuss', scope, allow_discussion=True)
    current, turns = fixture_closure(8)
    value = retained.capture(current, turns, event_id=uuid4(), work_event_id=uuid4(),
        pointer_revision=7, authorize_authored=lambda basis: None, discussion=True)
    assert type(value) is t.BuildPriorBodyEvidenceAdmittedV3
    assert t.BuildPriorBodyEvidenceAdmittedV3.model_validate_json(value.model_dump_json()) == value
    assert len(retained.dialogue_messages(NS(events=(value,)))) == 16


def test_question_with_options_survives_frozen_and_retained_history():
    from application_state.agent_conversation.collaboration import ProposedQuestions
    from application_state.agent_conversation import dialogue_projection as projection
    from application_state.agent_conversation.repository import _build_dialogue_item

    current, turns = fixture_closure(2)
    card = {"kind": "questions", "questions": [{"text": "Which section?", "options": ["Origin", "Return"]}]}
    turns[0].assistant_text = '{"proposed_work":{"kind":"questions"}}'
    turns[1].assistant_text = ""
    turns[1].completion = NS(collaboration=ProposedQuestions.model_validate(card))
    frozen = [_build_dialogue_item(turn) for turn in turns]
    assert frozen[1]["assistant_sha256"] == sha256(b"").hexdigest()
    assert projection.semantic_pairs(frozen)[1]["proposed_work"] == card
    assert "proposed_work" not in projection.semantic_pairs(frozen)[0]
    scope = dict(world_id=current.world_id, conversation_id=current.conversation_id)
    messages = projection.completed_dialogue(turns, **scope)
    assert messages == list(projection.dialogue_messages(frozen))
    assert messages[1]["content"] == turns[0].assistant_text
    assert json.loads(messages[-1]["content"]) == {"conversation": "", "proposed_work": card}
    saved = capture(current, turns)
    reopened = type(saved).model_validate_json(saved.model_dump_json(by_alias=True))
    writer = retained.dialogue_messages(NS(events=(reopened,)))
    assert json.loads(writer[-1]["content"])["proposed_work"] == card
    for field in scope:
        with pytest.raises(ValueError, match="authorized conversation"):
            projection.completed_dialogue(turns, **(scope | {field: uuid4()}))
    turns[1].status = 'interrupted'
    assert projection.completed_dialogue(turns, **scope) == messages[:2]
    assert _build_dialogue_item(turns[1]) is None


def test_empty_prose_question_reopens_in_actual_build_decision_and_writer(lane, tmp_path, monkeypatch):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.dialogue_projection import completed_dialogue

    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
        message="Can you do that to the picture?", requested_work="clarify_request",
        image_move="clarification", capture_pending=True)
    assert case.response.status_code == 200, case.response.text
    chat = case.turn.conversation_id
    turns = AgentConversationService().list_turns(case.world, chat)
    question, = turns
    assert question.assistant_text == ""
    card = question.completion.collaboration.model_dump(mode="json")
    assert card["kind"] == "questions"
    governed = completed_dialogue(turns, world_id=case.world, conversation_id=chat)
    assert json.loads(governed[1]["content"])["proposed_work"] == card
    response = case.client.post('/api/live/agent/turn', json=case.request | {
        'turn_id': str(uuid4()), 'message': 'Can you explain what you meant?'})
    assert response.status_code == 200, response.text
    opening = json.loads(case.decisions.calls[-1].content)["state"]["interaction"]
    assert opening["history"] == [{"user": question.user_text, "assistant": "", "proposed_work": card}]
    writer = json.loads(case.writer.calls[-1].content)["input"]
    assert json.loads(writer[1]["content"]) == json.loads(governed[1]["content"])


def test_retained_proposal_preserves_selection_and_never_exposes_a_read_handle():
    from application_state.agent_conversation.collaboration import ProposedPlanV3, ProposedConnectedPage
    from application_state.agent_conversation.dialogue_projection import completed_dialogue
    current, turns = fixture_closure(2)
    turns[0].completion = NS(collaboration=ProposedPlanV3.model_validate(dict(
        kind="plan", objective="Investigate", steps=[
            dict(kind="discuss", text="Check the date", selected=True),
            dict(kind="prepare_insertion", text="Revise", selected=False)])))
    handle = str(uuid4())
    turns[1].completion = NS(collaboration=ProposedConnectedPage.model_validate(dict(
        kind="connected_page", title="The mill", read_id=handle, quote="The old mill",
        person_label=None, relationships=[], instructions="Describe the mill.")))
    governed = completed_dialogue(turns, world_id=current.world_id, conversation_id=current.conversation_id)
    saved = capture(current, turns)
    reopened = type(saved).model_validate_json(saved.model_dump_json(by_alias=True))
    writer = retained.dialogue_messages(NS(events=(reopened,)))
    assert handle not in json.dumps([writer, governed])
    for index in (1, 3):
        assert json.loads(writer[index]["content"])["proposed_work"] == json.loads(governed[index]["content"])["proposed_work"]
    plan = json.loads(writer[1]["content"])["proposed_work"]
    assert [s["selected"] for s in plan["steps"]] == [True, False]


def test_flat_retained_question_is_reopened_from_original_turn(application_state_dsn):
    import psycopg
    from psycopg.types.json import Jsonb
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.collaboration import ProposedQuestions

    current, turns = fixture_closure(1)
    turns[0].assistant_text = ""
    turns[0].completion = NS(collaboration=ProposedQuestions.model_validate({
        "kind": "questions", "questions": [{"text": "Where?", "options": ["Here", "There"]}]}))
    typed = capture(current, turns)
    legacy = typed.model_copy(update={"history": (typed.history[0].model_copy(update={
        "proposed_work": None, "proposal_context": ("Proposed questions", "Where?")}),)})
    with psycopg.connect(application_state_dsn) as conn:
        for event, lossy in ((legacy, True), (typed, False)):
            execution = Jsonb({"events": [event.model_dump(mode="json", by_alias=True)]})
            assert conn.execute("SELECT %s @? %s::jsonpath", (execution, repository._FLAT_REVIEW_PATH)).fetchone() == (lossy,)
    producing = NS(**vars(current))
    producing.status, producing.user_text, producing.assistant_text = "completed", "Explain", "Choose a section."
    producing.graph_context_execution = NS(events=(legacy,))
    old = retained.dialogue_messages(producing.graph_context_execution)
    assert json.loads(old[-1]["content"])["proposed_review_context"] == ["Proposed questions", "Where?"]
    successor = NS(**(vars(current) | {"sequence": 3, "turn_id": uuid4()}))
    reopened = capture(successor, (*turns, producing))
    assert reopened.history[0].proposed_work.questions[0].options == ("Here", "There")


@pytest.mark.parametrize("offer,reverse,message", [
    (False, False, "The second"), (False, True, "The second"),
    (True, False, "The second"), (True, True, "The second"),
    (False, False, "Before deciding what to write, could you remind me what you meant by the second possibility you offered?"),
])
def test_short_turn_authorizes_only_the_saved_option_order_or_offer_support(lane, tmp_path, monkeypatch, offer, reverse, message):
    import httpx
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation import contextual_followup

    first = "Where should this go?"
    def send(client, world, body, decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, "options_only", False, False, False,
        message=first, requested_work=lambda message: "clarify_request" if message == first else "resolve_from_dialogue",
        dispatch=send, capture_pending=True)
    assert case.response.status_code == 200, case.response.text
    assert case.turn.assistant_text == ""
    if offer:
        from application_state.agent_conversation import repository
        from application_state.agent_conversation.native_statement_input import digest
        load = repository.list_build_dialogue
        def with_offer(*args, **kwargs):
            loaded = load(*args, **kwargs)
            rows = loaded[0] if kwargs.get("with_objective") else loaded
            card = dict(kind="revision_offer", text="Change the fare?", author_quote=first,
                        basis_quote="the bridge", account_support="multiple cited source revisions")
            rows[0].update(collaboration=card, collaboration_sha256=digest(card))
            return loaded
        monkeypatch.setattr(repository, "list_build_dialogue", with_offer)
    original = contextual_followup.build_followup_input
    captures = []
    def capture(**kwargs):
        if reverse:
            from copy import deepcopy
            kwargs["history"] = deepcopy(kwargs["history"])
            card = kwargs["history"][0]["collaboration"]
            if offer:
                card["account_support"] = "one cited source revision"
            else:
                card["questions"][0]["options"].reverse()
        captured = original(**kwargs)
        captures.append(captured)
        return captured

    dispatched = []
    async def respond(request):
        dispatched.append(json.loads(json.loads(request.content)["input"].split("\n", 1)[1]))
        return httpx.Response(200, request=request, json={
            "id": "resp_choice", "object": "response", "created_at": 1,
            "model": "gpt-6-luna", "status": "completed", "output": [{
                "type": "message", "id": "choice", "role": "assistant", "status": "completed",
                "content": [{"type": "output_text", "annotations": [], "text": json.dumps(
                    {"route": "reply_user", "reply": "We can discuss the return."})}],
            }],
        })
    monkeypatch.setattr(contextual_followup, "build_followup_input", capture)
    monkeypatch.setattr(case.writer, "handle_async_request", respond)
    response = case.client.post("/api/live/agent/turn", json=_followup(case, case.turn, message) | {
        "build_authored_references": None})
    assert len(captures) == 1, response.text
    opening = json.loads(case.decisions.calls[-1].content)
    assert set(opening["questions"]) == {"requested_work", "source_need"}
    assert opening["state"]["user_question"] == message
    if reverse:
        assert response.status_code in (409, 503) and not dispatched
    else:
        assert response.status_code == 200, response.text
        assert dispatched[0][1]["text"] == ""
        if offer:
            assert dispatched[0][1]["proposed_work"]["account_support"] == "multiple cited source revisions"
        else:
            assert dispatched[0][1]["proposed_work"]["questions"][0]["options"] == ["Origin", "Return"]


@pytest.mark.parametrize('mode', ['amend', 'excerpt', 'topic', 'clipped', 'competing', 'different_world', 'redirected_detail'])
def test_amending_the_pending_question_keeps_its_cited_account(mode):
    from application_state.agent_conversation.dialogue_projection import opening_dialogue
    from application_state.agent_conversation.revision_objective import RevisionResponse
    from application_state.agent_conversation.revision_offer import RevisionOffer

    current, (answer, offer, amendment) = fixture_closure(3)
    scope = dict(world_id=current.world_id, conversation_id=current.conversation_id)
    answer.assistant_text = "The couriers paid the toll in silver."
    answer.completion = NS(answer_segments=[NS(kind="native_assertion_claim", text=answer.assistant_text)],
        native_assertion_citations=[NS(segment_index=0, source_artifact_id="private-artifact",
                                       source_revision_id="private-revision")])
    offer.user_text = "Actually one courier paid in pearls."
    offer.assistant_text = "Change the toll to pearls for one courier?"
    offer.completion = NS(revision_offer=RevisionOffer(kind="revision_offer", text=offer.assistant_text,
        author_quote="one courier paid in pearls", basis_quote="paid the toll in silver"))
    _, parent = opening_dialogue([answer, offer], **scope)
    assert len(parent.citations) == 1
    if mode == 'different_world':
        parent = parent.model_copy(update={"world_id": "foreign"})
    if mode == 'competing':
        parent = parent.model_copy(update={"awaiting_source": "cited"})
    if mode == "redirected_detail":
        from application_state.agent_conversation.revision_destination import CitedParagraph
        target = CitedParagraph(document_id=uuid4(), object_revision=1, work_revision_id=uuid4(),
            working_copy_revision=1, content_sha256="a"*64, start_byte=0, end_byte=24, paragraph_sha256="b"*64)
        parent = parent.model_copy(update={"target": target, "detail_replies": ("Use the ledger instead.",)})
    amendment.user_text = "Make that two couriers."
    amendment.assistant_text = "Change the toll to pearls for two couriers?"
    quote = offer.assistant_text[:-1] if mode == 'excerpt' else offer.assistant_text
    amendment.completion = NS(revision_offer=RevisionOffer(kind="revision_offer", text=amendment.assistant_text,
        author_quote="two couriers", basis_quote=quote))
    decision = RevisionResponse(objective=parent, relation="new_topic" if mode == 'topic' else "amend")
    amendment.graph_context_execution = NS(events=[NS(revision_response=decision)])
    turns = [amendment] if mode == 'clipped' else [answer, offer, amendment]
    if mode == 'different_world':
        with pytest.raises(ValueError, match="authorized history"):
            opening_dialogue(turns, **scope)
        return
    pairs, objective = opening_dialogue(turns, **scope)
    assert objective.offer_turn_id == amendment.turn_id
    assert objective.proposal.text == amendment.assistant_text
    assert objective.correction == amendment.user_text
    assert amendment.completion.revision_offer.basis_quote == quote
    assert "private-" not in json.dumps(pairs)
    if mode == 'amend':
        from application_state.agent_conversation.revision_objective import retry_offer
        old = objective.model_copy(update=dict(citations=(), proposal=objective.proposal.model_copy(
            update=dict(basis_quote=quote, account_support="conversation only"))))
        event = NS(revision_response=RevisionResponse(objective=old, relation="accept"),
                   revision_destination="discovery_limit")
        accepted = NS(**scope, sequence=4, status="completed", graph_context_execution=NS(events=[event]))
        failed = NS(**scope, sequence=5, turn_id=uuid4(), status="interrupted",
                    failure_code="build_compose_target_unavailable")
        history = [amendment, accepted, failed]
        assert retry_offer(history, failed.turn_id, **scope) == objective
        assert retry_offer(history, uuid4(), **scope) is None
        assert retry_offer(history + [amendment], failed.turn_id, **scope) is None
        event.revision_receipt = object()
        assert retry_offer(history, failed.turn_id, **scope) is None
        event.revision_receipt = None
        event.revision_destination = "competing"
        assert retry_offer(history, failed.turn_id, **scope) is None
    if mode == "redirected_detail":
        assert not objective.detail_replies and not objective.citations
        assert objective.target == target and objective.pending_prompt() == amendment.assistant_text
        assert opening_dialogue([amendment], **scope)[1] == objective
        assert RevisionResponse(objective=objective, relation="accept").objective.target == target
    if mode in ('amend', 'clipped'):
        assert objective.citations == parent.citations
        assert objective.proposal.basis_quote == parent.proposal.basis_quote
    else:
        assert not objective.citations


def test_offer_lineage_preserves_distinct_sources_and_excludes_future_or_unclaimed_support(monkeypatch):
    from application_state.agent_conversation.dialogue_projection import completed_dialogue
    from application_state.agent_conversation.offer_lineage import offered_revisions
    from application_state.agent_conversation.revision_offer import RevisionOffer

    current, turns = fixture_closure(7)
    scope = dict(world_id=current.world_id, conversation_id=current.conversation_id)
    claim = "The bridge toll was paid in coins."
    offer = RevisionOffer(kind="revision_offer", text="Replace coins with memories?",
                          author_quote="a memory", basis_quote="paid in coins")
    for turn in turns[1::2]:
        turn.user_text = "Actually, a memory, not money."
        turn.assistant_text = offer.text
        turn.completion = NS(revision_offer=offer)
    for turn in turns[::2]:
        turn.assistant_text = claim
        turn.completion = NS(answer_segments=[NS(kind="source_passage_claim", text=claim)])
    # Same assertion cited twice, then a conflicting revision of that same artifact.
    ref = NS(segment_index=0, source_artifact_id="private-artifact", source_revision_id="private-first")
    turns[2].completion.native_assertion_citations = [ref, ref]
    turns[4].completion.native_clause_citations = [NS(**(vars(ref) | {"source_revision_id": "private-other"}))]
    turns[6].completion.native_body_citations = [
        NS(segment_index=0, source_artifact_id="future", native_source_revision_id="later")]
    revisions = list(offered_revisions(turns, **scope).values())
    assert [r.correction for r in revisions] == [turn.user_text for turn in turns[1::2]]
    assert [r.account_support for r in revisions] == [
        "conversation only", "one cited source revision", "multiple cited source revisions"]
    assert [[c.turn_id for c in r.evidence] for r in revisions] == [
        [], [turns[2].turn_id], [turns[2].turn_id, turns[4].turn_id]]
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.revision_objective import active_objective, verify_focus_locked
    prior = turns[:6]
    focus = active_objective(prior, **scope, revisions=offered_revisions(prior, **scope))
    monkeypatch.setattr(repository, "list_turn_page", lambda conn, **kw: (prior, False))
    verify_focus_locked(None, turns[6], focus)
    subset = focus.model_copy(update={"citations": focus.citations[:1], "proposal":
        focus.proposal.model_copy(update={"account_support": "one cited source revision"})})
    with pytest.raises(ValueError, match="supporting claims"):
        verify_focus_locked(None, turns[6], subset)
    messages = completed_dialogue(turns, **scope)
    assert "private-" not in json.dumps(messages)
    assert [json.loads(row["content"])["proposed_work"]["account_support"]
            for row in messages[3::4]] == [r.account_support for r in revisions]
    with pytest.raises(ValueError, match="order"):
        offered_revisions(reversed(turns), **scope)
    with pytest.raises(ValueError, match="authorized"):
        offered_revisions(turns, **(scope | {"conversation_id": uuid4()}))
    turns[2].status = "interrupted"
    assert not offered_revisions(turns, **scope)[turns[3].turn_id].evidence


@pytest.mark.parametrize("window,related", [(n, related) for n in (6, 50, 51, 102) for related in (False, True)])
def test_offer_keeps_competing_sources_when_first_claim_leaves_window(application_state_dsn, window, related, monkeypatch):
    import psycopg
    from psycopg.types.json import Jsonb
    from application_state.agent_conversation import repository
    from application_state.agent_conversation.dialogue_projection import project_opening, semantic_pairs
    from application_state.agent_conversation.revision_offer import RevisionOffer

    current, turns = fixture_closure(window + 1)
    scope = dict(world_id=current.world_id, conversation_id=current.conversation_id)
    quote = "The bridge toll was paid in coins."
    for position in (0, 1):
        turn = turns[position]
        turn.assistant_text = quote
        turn.completion = NS(answer_segments=[NS(kind="source_passage_claim", text=quote)],
            native_body_citations=[NS(segment_index=0, source_artifact_id=str(position),
                                      native_source_revision_id="edition")])
    offer = RevisionOffer(kind="revision_offer", text="Replace coins with memories?",
                          author_quote="a memory", basis_quote="paid in coins")
    turns[-1].assistant_text = offer.text
    turns[-1].completion = NS(revision_offer=offer)
    def dbrow(turn, completion):
        return dict(sequence=turn.sequence, status=turn.status, assistant_text=turn.assistant_text,
                    world_id=turn.world_id, conversation_id=str(turn.conversation_id), completion=completion)
    page = [dbrow(turn, None) for turn in reversed(turns[1:])]
    page[0]["completion"] = dict(answer_segments=[offer.model_dump()])
    clipped = dbrow(turns[0], dict(native_body_citations=[{}]))
    if related:
        segment = t.RelatedPageClaim(kind="related_page_claim", text=quote, read_id=uuid4(),
            page=dict(world_id=current.world_id, document_id=uuid4(), registry_revision=3,
                      title="Private toll ledger", content_sha256="b"*64, visibility="internal"))
        turns[0].completion = NS(answer_segments=[segment])
        clipped = dbrow(turns[0], dict(answer_segments=[segment.model_dump(mode="json")]))
    elif window == 6:
        basis = NS(world_id=current.world_id, document_id="first", registry_revision=1, content_sha256="a"*64)
        turns[0].graph_context_receipt = NS(work_context=NS(source_basis=basis))
        turns[0].completion = NS(saved_source_citations=[NS(segment_index=0)],
            answer_segments=[NS(kind="saved_source_claim", text=quote, content_sha256=basis.content_sha256)])
        clipped = dbrow(turns[0], dict(saved_source_citations=[{}]))
    with psycopg.connect(application_state_dsn) as conn:
        class Cursor:
            def __init__(self, **kwargs):
                self.cur = conn.cursor(**kwargs)
            def __enter__(self):
                return self
            def __exit__(self, *args):
                self.cur.close()
            def execute(self, sql, params):
                fixture = """WITH candidates AS (
                    SELECT * FROM jsonb_to_recordset(%s::jsonb)
                    AS c(sequence int, status text, assistant_text text, world_id text, conversation_id uuid, completion jsonb)
                ) """
                data = [clipped, clipped | {"world_id": "other"}, clipped | {"conversation_id": str(uuid4())},
                        clipped | {"status": "interrupted"}, clipped | {"completion": {}},
                        clipped | {"assistant_text": "An unrelated claim."}, clipped | {"sequence": 2}]
                self.cur.execute(fixture + sql.replace(f"SELECT {repository._TURN_READ_COLS} FROM agent.turn",
                                                       "SELECT * FROM candidates"),
                                 (Jsonb(data), *params))
            def fetchall(self):
                return self.cur.fetchall()
        rows = repository._include_offer_accounts(NS(cursor=Cursor), current.world_id, current.conversation_id, page)
    assert [row["sequence"] for row in reversed(rows)] == list(range(1, window + 2))
    reopened = [turns[row["sequence"] - 1] for row in reversed(rows)]
    opened = project_opening(reopened, **scope, limit=window, project=repository._build_dialogue_item)
    assert len(opened) == window
    assert opened[0]["turn_id"] == str(turns[1].turn_id)
    assert semantic_pairs(opened)[-1]["proposed_work"]["account_support"] == "multiple cited source revisions"
    assert repository._include_offer_accounts(None, current.world_id, current.conversation_id, page[1:]) == page[1:]

    if window > 50 and not related:
        from application_state.agent_conversation.dialogue_projection import opening_dialogue
        from application_state.agent_conversation.revision_objective import verify_focus_locked

        # Only the oldest answer supports this offer. A changed revision at
        # lock time must still invalidate the objective admitted at opening.
        turns[1].completion = None
        _, focus = opening_dialogue(turns, **scope, complete_history=True)
        assert [ref.turn_id for ref in focus.citations] == [turns[0].turn_id]
        locked = [reopened[0], reopened[-1]]
        monkeypatch.setattr(repository, "list_turn_page", lambda conn, **kw: (locked, False))
        verify_focus_locked(None, current, focus)
        locked[0].completion.native_body_citations[0].native_source_revision_id = "different"
        with pytest.raises(ValueError, match="supporting claims"):
            verify_focus_locked(None, current, focus)


@pytest.mark.parametrize("relation,remains_open", [
    ("accept", False), ("cancel", False), ("redirect", False), ("amend", False),
    ("new_topic", False), ("explain", True), ("preview", True), ("unclear", True),
])
def test_revision_objective_reopens_only_from_last_validated_decision(relation, remains_open):
    from application_state.agent_conversation.dialogue_projection import opening_dialogue
    from application_state.agent_conversation.revision_offer import RevisionOffer, enabled
    from application_state.agent_conversation.revision_objective import RevisionResponse, RevisionObjective

    current, turns = fixture_closure(54)
    scope = dict(world_id=current.world_id, conversation_id=current.conversation_id)
    first = turns[0]
    first.user_text = "That should be a memory, not a coin."
    first.assistant_text = "Change the price to a memory?"
    first.completion = NS(revision_offer=RevisionOffer(kind="revision_offer",
        text=first.assistant_text, author_quote="a memory", basis_quote="a coin"))
    _, objective = opening_dialogue([first], **scope)
    assert objective.offer_turn_id == first.turn_id
    choice = RevisionResponse(objective=objective, relation=relation)
    decision = NS(revision_response=RevisionResponse.model_validate_json(choice.model_dump_json()))
    turns[-1].graph_context_execution = NS(events=(decision,))
    dialogue, focus = opening_dialogue(turns[1:], **scope)
    assert (focus == objective) is remains_open
    assert (first.user_text in str(dialogue)) is remains_open
    assert str(first.turn_id) not in str(dialogue)
    assert enabled({"schema":"dmb_world_discussion_v1", "dialogue_reference": dialogue},
        NS(lookups=[]), {}, turns[-1].graph_context_execution) == (relation in {"amend", "new_topic"})
    if relation == "redirect":
        from application_state.agent_conversation.revision_objective import response_guidance
        for failure in ("unavailable", "competing"):
            decision.revision_destination = failure
            assert opening_dialogue(turns[1:], **scope)[1] is None
            assert "Do not ask a follow-up" in response_guidance(turns[-1].graph_context_execution)
    turns[-1].status = "interrupted"
    assert opening_dialogue(turns, **scope)[1] is None
    with pytest.raises(ValueError, match="authorized history"):
        objective.require_scope(current.world_id, uuid4(), current.sequence)
    with pytest.raises(ValueError, match="authorized history"):
        objective.require_scope(current.world_id, current.conversation_id, first.sequence)
    with pytest.raises(ValueError, match="summary"):
        RevisionObjective.model_validate(objective.model_dump() | {
            "proposal": objective.proposal.model_dump() | {"account_support": "one cited source revision"}})


@pytest.mark.parametrize("relation", ["unclear", "page_title"])
def test_revision_objective_title_question_only_survives_competition(relation):
    from application_state.agent_conversation.dialogue_projection import opening_dialogue
    from application_state.agent_conversation.revision_offer import RevisionOffer
    from application_state.agent_conversation.revision_objective import RevisionResponse

    current, turns = fixture_closure(4)
    scope = dict(world_id=current.world_id, conversation_id=current.conversation_id)
    first = turns[0]
    first.user_text = "That should be a memory, not a coin."
    first.assistant_text = "Change the price to a memory?"
    first.completion = NS(revision_offer=RevisionOffer(kind="revision_offer",
        text=first.assistant_text, author_quote="a memory", basis_quote="a coin"))
    _, objective = opening_dialogue([first], **scope)
    waiting = objective.model_copy(update={"awaiting_source": "cited"})
    reply = RevisionResponse(objective=waiting, relation=relation)
    for outcome in ("competing", "stale", "dirty", "unavailable", "unsupported", "passage_required", "discovery_limit"):
        event = NS(revision_response=reply, revision_destination=outcome)
        turns[-1].graph_context_execution = NS(events=(event,))
        _, focus = opening_dialogue(turns[1:], **scope)
        assert focus == (waiting if outcome == "competing" else None), outcome


@pytest.mark.parametrize("closing,relation_at_close,attach,originals,title_answer", [
    ("Apply the revision to Treaty 1 instead.", "redirect", False, 2, None),
    ("No, leave it.", "cancel", False, 1, None), ("Do it", "accept", False, 0, None),
    ("Do it", "accept", True, 0, None), ("Do it", "accept", False, 1, None),
    ("Do it", "accept", False, 2, ("Use Treaty 1.", "page_title")),
    ("Do it", "accept", False, 2, ("Treaty 1", "unclear"))])
def test_saved_build_revision_objective(lane, tmp_path, monkeypatch, closing, relation_at_close, attach, originals,
                                        title_answer):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.service import AgentConversationService
    from application_state.agent_conversation.revision_selection import RevisionSelection
    from application_state.content import pages
    from tests.page_fixtures import create_page_fixture, save_page

    attachment = []
    def send(client, world, body, decisions):
        if not attachment:
            attachment.append(body.get("build_authored_references"))
        body["build_authored_references"] = attachment[0] if attach and body["message"] == "Which change?" else None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, "anchored_discussion", False, False, False,
        message="Brainstorm with me from this page alone.", requested_work="discuss",
        source_need="anchored", dispatch=send, capture_pending=True)
    assert case.response.status_code == 200, case.response.text[:300]
    history = [case.turn]
    documents = []
    originals_text = ("The truce was sealed by an oath.", "The truce was sealed by an oath at dusk.")
    for i in range(originals):
        doc = create_page_fixture(tmp_path, world_id=case.world, campaign_id=case.world,
            title=f"Treaty {i}", kind="worldbuilding_source", source_domain="worldbuilding",
            document_class="lore", authority_state="draft", visibility_state="internal")
        save_page(tmp_path, doc.document_id, f"Unrelated. 🌿\n\n{originals_text[i]}\n\nFin.")
        documents.append(doc.document_id)
    searches = []
    search = pages.search_saved_prose
    def observe(*args, **kwargs):
        searches.append(args[1])
        rows = search(*args, **kwargs)
        # Make the named page the second alias regardless of generated UUIDs.
        return sorted(rows, key=lambda row: row[1].title)
    monkeypatch.setattr(pages, "search_saved_prose", observe)
    proposal = "Replace the truce with a broken oath and keep the ending?"
    case.writer.discussion_segment = dict(kind="revision_offer", text=proposal,
        author_quote="broken oath", basis_quote=case.turn.assistant_text)
    replay = None
    for message, relation in (("Actually use a broken oath and keep the ending.", None),
                              ("Which change?", "explain"), (closing, relation_at_close),
                              *([title_answer] if title_answer else []),
                              ("What did we just decide?", None)):
        after_save = replay is not None
        after_empty = message == "What did we just decide?" and relation_at_close == "accept" and originals == 1
        case.writer.revision_relation = "explain" if after_empty else "new_topic" if after_save else relation
        case.writer.limitations = (["partial_retrieval", "unresolved_conflict"]
                                   if relation == "explain" and not attach else [])
        data = _followup(case, history[-1], message)
        calls = len(case.decisions.calls), len(case.writer.calls)
        case.writer.detail_gaps = []
        clarified = (message, relation) == title_answer
        if clarified or relation == "redirect":
            case.writer.replacement = "The truce ended with a broken oath at dusk."
        if attach and message == "Which change?":
            assert attachment[0] and not data.get("build_write_capability")
        result = send(case.client, case.world, data, case.decisions)
        assert result.status_code == 200, (message, result.text[:300])
        after = len(case.decisions.calls), len(case.writer.calls)
        if relation != "accept" and not clarified and message != "What did we just decide?":
            assert not searches
        acquired = len(searches)
        assert send(case.client, case.world, data, case.decisions).status_code == 200
        assert len(searches) == acquired
        assert (len(case.decisions.calls), len(case.writer.calls)) == after
        # The single original fixture returns no wording on either assessment.
        empty = relation == "accept" and originals == 1
        assert after[1] == calls[1] + (2 if empty else 1)
        if empty:
            assert "Nothing was saved" in result.text
            assert pages.committed_page(documents[0], world_id=case.world).revision.markdown == (
                f"Unrelated. 🌿\n\n{originals_text[0]}\n\nFin.")
        if not data["build_authored_references"]:
            assert after[0] == calls[0] + 1 + int((relation in ("accept", "redirect") or clarified) and bool(originals))
        wire = json.loads(case.decisions.calls[calls[0]].content)
        pending = wire["state"]["interaction"].get("pending_revision")
        if clarified:
            assert pending == dict(offer=proposal, correction="Actually use a broken oath and keep the ending.",
                                   awaiting="original_page_or_passage")
            assert "revision_source" not in wire["questions"]
        else:
            if after_empty:
                assert pending == dict(offer=proposal, correction="Actually use a broken oath and keep the ending.",
                                       awaiting="wording_detail", prior_author_replies=[closing])
                assert pages.committed_page(documents[0], world_id=case.world).revision.markdown == (
                    f"Unrelated. 🌿\n\n{originals_text[0]}\n\nFin.")
            elif after_save:
                assert pending["status"] == "saved"
            else:
                assert pending == (proposal if relation else None)
        if relation:
            from application_state.agent_conversation.revision_objective import QUESTION, ACCOUNT_TEMPLATE
            assert wire["state"]["user_question"] == message
            expected = ACCOUNT_TEMPLATE.format(field="user_question in Build, question in World") if clarified else QUESTION
            assert wire["questions"]["revision_reply"]["instructions"] == expected
            assert "user_question" in QUESTION and "pending_revision" in QUESTION
        turn = AgentConversationService().inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)
        opening, = [e for e in turn.graph_context_execution.events if isinstance(e, t.BuildOpeningIntentSelectedV1)]
        if relation:
            assert opening.requested_work == "discuss"
            assert opening.revision_response.relation == relation
            if relation == "redirect":
                assert not searches
                lead, = opening.revision_destination.passages
                assert str(lead.document_id) == documents[1]
                settled, = [e for e in turn.graph_context_execution.events if type(e) is RevisionSelection]
                assert settled.destination == lead
                request = json.loads(case.decisions.calls[-1].content)["state"]
                assert request["destination_answer"] == closing
                assert [p["title"] for p in request["passages"].values()] == ["Treaty 1"]
            elif (relation == "accept" or clarified) and originals:
                leads = opening.revision_destination.passages
                assert sorted(str(p.document_id) for p in leads) == sorted(documents)
                assert searches == [case.world] * (2 if clarified else 1)
                settled, = [e for e in turn.graph_context_execution.events if type(e) is RevisionSelection]
                if clarified:
                    assert str(settled.destination.document_id) == documents[1]
                    assert not any(s.kind == "limitation" for s in turn.completion.answer_segments)
                    assert "exact title" not in turn.assistant_text
                    from application_state.agent_conversation.revision_selection import (
                        RevisionBallot, validate_selection_history,
                    )
                    execution = turn.graph_context_execution
                    ballot, = [e for e in execution.events if type(e) is RevisionBallot]
                    assert ballot.named_document_id == settled.destination.document_id
                    other, = [ref for ref in leads if ref.document_id != ballot.named_document_id]
                    for pin in (ballot.named_document_id, None):
                        events = list(execution.events)
                        events[ballot.sequence] = ballot.model_copy(update={"named_document_id": pin})
                        events[settled.sequence] = settled.model_copy(update={"destination": other})
                        with pytest.raises(ValueError, match="matching lead"):
                            validate_selection_history(execution.model_copy(update={"events": events}))
                    events[settled.sequence] = settled.model_copy(update={"destination": "competing"})
                    validate_selection_history(execution.model_copy(update={"events": events}))
                else:
                    assert settled.destination == (leads[0] if originals == 1 else "competing")
                    if originals == 2:
                        from application_state.agent_conversation.revision_objective import response_guidance
                        assert "distinguishing detail" in response_guidance(turn.graph_context_execution)
                request = json.loads(case.decisions.calls[-1].content)["state"]
                assert {p["text"] for p in request["passages"].values()} == (
                    {originals_text[1]} if clarified else set(originals_text[:originals]))
                if clarified:
                    assert request["passages"] == {"passage2": dict(title="Treaty 1", text=originals_text[1])}
            else:
                assert opening.revision_destination == ("discovery_required" if relation == "accept" else None)
            if clarified or relation == "redirect":
                from application_state.agent_conversation.revision_commit import receipt
                url = f"/api/live/agent/worlds/{case.world}/conversation/turns"
                path = f"{url}/{turn.turn_id}/saved-passage"
                feed = case.client.get(f"/api/live/agent/worlds/{case.world}/conversations/active/messages")
                assert feed.status_code == 200, feed.text[:300]
                assert feed.json()["messages"][-1]["saved_passage"] == {
                    "turn_id": str(turn.turn_id), "document_id": str(documents[1]), "title": "Treaty 1",
                }
                full = case.client.get(f"/api/live/agent/worlds/{case.world}/conversation",
                                       params={"include_turn_correlation": "true"})
                assert full.status_code == 200, full.text[:300]
                assert full.json()["turns"][-1]["saved_passage"] == feed.json()["messages"][-1]["saved_passage"]
                location = case.client.get(path)
                assert location.status_code == 200, location.text
                assert location.json() == {
                    "turn_id": str(turn.turn_id), "document_id": str(documents[1]),
                    "content_sha256": receipt(turn).after.content_sha256,
                    "start_line": 3, "end_line": 3,
                }
                assert case.client.get(f"{url}/{offered}/saved-passage").status_code == 404
                assert case.client.get(path + "?start_line=1").status_code == 422
                assert receipt(turn).before == settled.destination
                assert case.writer.revision_input["original_paragraph"] == originals_text[1]
                assert pages.snapshot_page(documents[1], world_id=case.world).markdown == (
                    f"Unrelated. 🌿\n\n{case.writer.replacement}\n\nFin.")
                assert pages.snapshot_page(documents[0], world_id=case.world).markdown == (
                    f"Unrelated. 🌿\n\n{originals_text[0]}\n\nFin.")
                case.writer.revision_relation = "repeat"
                repeated = _followup(case, turn, "Yes, please go ahead.")
                from application_state.errors import ApplicationStateConflictError
                complete = AgentConversationService.complete_revision_replay
                denials = []

                def check_access(service, world_id, conversation_id, turn_id, **fields):
                    with pytest.raises(ApplicationStateConflictError, match="Current access"):
                        complete(service, world_id, conversation_id, turn_id,
                            **(fields | {"authorize_current_access": lambda *args: False}))
                    pending = service.inspect_turn(world_id=world_id, turn_id=turn_id)
                    assert pending.status == "running"
                    assert not any(getattr(event, "revision_replay", None)
                                   for event in pending.graph_context_execution.events)
                    denials.append(turn_id)
                    return complete(service, world_id, conversation_id, turn_id, **fields)

                with monkeypatch.context() as patch:
                    patch.setattr(AgentConversationService, "complete_revision_replay", check_access)
                    response = send(case.client, case.world, repeated, case.decisions)
                assert response.status_code == 200, response.text[:400]
                assert send(case.client, case.world, repeated, case.decisions).status_code == 200
                assert (len(case.decisions.calls), len(case.writer.calls)) == (after[0]+1, after[1])
                replay = AgentConversationService().list_turns(case.world, turn.conversation_id)[-1]
                assert denials == [replay.turn_id]
                assert replay.assistant_text.startswith("That revision was already saved.")
                assert replay.graph_context_execution.events[-1].revision_replay.accepting_turn_id == turn.turn_id
                assert receipt(replay) is None
                original_link = feed.json()["messages"][-1]["saved_passage"]
                for previous, key in ((feed, "messages"), (full, "turns")):
                    recent = case.client.get(str(previous.request.url)).json()[key][-1]
                    assert recent["turn_id"] == str(replay.turn_id)
                    assert recent["saved_passage"] == original_link
                save_page(tmp_path, documents[1], "Another revision.")
                assert case.client.get(path).status_code == 409
            assert opening.revision_response.objective.offer_turn_id == offered
            if not data["build_authored_references"]:
                assert "partial retrieval" not in turn.assistant_text
                if relation == "explain":
                    assert [s.code for s in turn.completion.answer_segments if s.kind == "limitation"] == [
                        "unresolved_conflict"]
            assert str(offered) not in json.dumps(wire)
        else:
            if after_empty:
                assert opening.revision_response.relation == "explain"
            elif after_save:
                assert opening.revision_response.relation == "new_topic"
            else:
                assert opening.revision_response is None
        history.append(turn)
        if replay and not after_save:
            history.append(replay)
        if turn.completion.revision_offer:
            offered = turn.turn_id
        case.writer.discussion_segment = dict(kind="discussion", text="The correction was a broken oath.")
    current = NS(world_id=turn.world_id, conversation_id=turn.conversation_id, turn_id=uuid4(),
                 sequence=turn.sequence+1, attempt=1, graph_context_execution=NS(events=()))
    closure = capture(current, history)
    messages = retained.dialogue_messages(NS(events=[closure]))
    replies = [json.loads(row["content"]) for row in messages if row["role"] == "user"]
    expected = ["explain", relation_at_close]
    if title_answer:
        expected.append(title_answer[1])
    if after_empty:
        expected.append("explain")
    if replay:
        expected.extend(("repeat", "new_topic"))
    assert [(row["revision_reply"], row["responding_to"]) for row in replies if "revision_reply" in row] == [
        (relation, proposal) for relation in expected]
    assert str(offered) not in json.dumps(messages)


def test_saved_build_offer_support_in_same_and_previous_answer(lane, tmp_path, monkeypatch):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.service import AgentConversationService
    from application_state.agent_conversation.offer_lineage import offered_revisions

    def send(client, world, body, decisions):
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, True, False,
        message="What is proposed in this page?", requested_work="discuss",
        source_need="source_lookup", dispatch=send, capture_pending=True)
    assert case.response.status_code == 200, case.response.text[:200]
    assert case.turn.completion.saved_source_citations
    case.writer.saved_offer = dict(kind="revision_offer", text="Replace the conversation with a duel?",
        author_quote="a duel", basis_quote="proposes a conversation")
    response = send(case.client, case.world, _followup(
        case, case.turn, "It should be a duel. Check what the page currently says."), case.decisions)
    assert response.status_code == 200, response.text[:200]
    owner = AgentConversationService()
    turn = owner.inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)
    scope = dict(world_id=case.world, conversation_id=turn.conversation_id)
    offer = offered_revisions([case.turn, turn], **scope)[turn.turn_id]
    assert [ref.turn_id for ref in offer.evidence] == [case.turn.turn_id, turn.turn_id]
    assert offer.account_support == "one cited source revision"
    basis = turn.graph_context_receipt.work_context.source_basis
    assert offer.evidence[0].artifact == f"page:{basis.document_id}"
    assert offer.evidence[0].revision == f"{basis.registry_revision}:{basis.content_sha256}"
    _, focus = owner.list_build_dialogue(**scope, with_objective=True)
    assert focus.citations == offer.evidence
    from application_state.content import pages
    from application_state.agent_conversation.revision_destination import resolve_cited_page
    current = NS(**scope, sequence=turn.sequence + 1)
    with pages.page_read_snapshot() as conn:
        target = resolve_cited_page(conn, current, focus, {})
    # The writer cited the heading and paragraph together.
    assert target == "unsupported"



def test_first_saved_offer_support_without_history(lane, tmp_path, monkeypatch):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation.offer_lineage import offered_revisions
    from application_state.agent_conversation.revision_offer import enabled
    from application_state.agent_conversation.build_primary_context import NATIVE_WORK_SCHEMA

    frame = dict(native_body_evidence={"excerpts":[]}, native_statements={"statements":[]}, native_assertions=None)
    work = dict(schema=NATIVE_WORK_SCHEMA, response_contract=dict(purpose="fulfill", requested_work="discuss",
                operation="answer_from_sources"), artifact_under_edit={"sections":[]})
    assert not enabled(work, NS(lookups=[]), frame)
    work["artifact_under_edit"]["sections"].append({"text":"The saved page proposes a conversation."})
    assert enabled(work, NS(lookups=[]), frame)
    case = _fresh_case(lane, tmp_path, monkeypatch, "saved_offer", False, True, False,
        message="It should be a duel. Check what the page currently says.", requested_work="discuss",
        source_need="source_lookup", capture_pending=True)
    assert case.response.status_code == 200, case.response.text[:200]
    turn = case.turn
    assert not turn.graph_context_receipt.assembled_input.included_history
    offer = offered_revisions([turn], world_id=turn.world_id, conversation_id=turn.conversation_id)[turn.turn_id]
    assert len(offer.evidence) == 1 and offer.evidence[0].turn_id == turn.turn_id
    assert offer.evidence[0].artifact.startswith("page:")
    from application_state.agent_conversation import AgentConversationService
    from application_state.content import pages
    from application_state.agent_conversation.revision_destination import resolve_cited_page
    scope = dict(world_id=case.world, conversation_id=turn.conversation_id)
    _, focus = AgentConversationService().list_build_dialogue(**scope, with_objective=True)
    basis = turn.graph_context_receipt.work_context.source_basis
    current = NS(**scope, sequence=turn.sequence + 1)
    with pages.page_read_snapshot() as conn:
        target = resolve_cited_page(conn, current, focus, {turn.turn_id: turn})
        from dataclasses import replace
        citation, = focus.citations
        for invalid in (replace(citation, attempt=citation.attempt+1), replace(citation, segment_index=99)):
            forged = focus.model_copy(update={"citations": (invalid,)})
            assert resolve_cited_page(conn, current, forged, {turn.turn_id: turn}) == "unavailable"
        competing = focus.model_copy(update={"citations": (citation, replace(citation, artifact="another"))})
        assert resolve_cited_page(conn, current, competing, {turn.turn_id: turn}) == "competing"
        foreign = NS(**vars(current))
        foreign.conversation_id = uuid4()
        with pytest.raises(ValueError, match="escaped"):
            resolve_cited_page(conn, foreign, focus, {turn.turn_id: turn})
        monkeypatch.setattr(pages, "saved_prose_snapshot", lambda *args, **kwargs: None)
        assert resolve_cited_page(conn, current, focus, {turn.turn_id: turn}) == "unavailable"
    assert str(target.document_id) == basis.document_id
    source = pages.committed_page(basis.document_id, world_id=case.world).revision
    assert source.markdown.encode()[target.start_byte:target.end_byte] == b"A proposed conversation."


@pytest.mark.parametrize("written", [False, True])
def test_bound_option_replays_once_with_original_question(lane, tmp_path, monkeypatch, written):
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation import AgentConversationService

    first = "As of session 7, what happened to the tidekeepers?"

    def send(client, world, body, decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, "options_only", True, False, False,
        message=first, requested_work=lambda message: "clarify_request" if message == first else "draft_in_conversation",
        dispatch=send, capture_pending=True, native_body="irrelevant")
    assert case.response.status_code == 200, case.response.text
    service = AgentConversationService()
    pointer = service.get_world_pointer(case.world)
    choice = dict(turn_id=str(case.turn.turn_id), pointer_revision=pointer.revision)
    answer = "As of session 4, in the harbor." if written else "Return"
    choice.update({"answers": [answer]} if written else {"option_index": 1})
    body = case.request | dict(turn_id=str(uuid4()), message=answer, clarification_choice=choice,
        build_authored_references=None, build_draft_context=case.request["build_draft_context"] |
        dict(expected_pointer_revision=pointer.revision))
    prior_decisions = len(case.decisions.calls)
    response = case.client.post("/api/live/agent/turn", json=body)
    assert response.status_code == 200, response.text
    opening = json.loads(case.decisions.calls[prior_decisions].content)["state"]["interaction"]
    assert opening["history"][0]["user"] == first
    assert opening["history"][0]["proposed_work"]["questions"][0]["options"] == ["Origin", "Return"]
    from application_state.agent_conversation.native_corpus import lexical_query_text, lexical_session_cutoff
    from application_state.agent_conversation.native_source_keywords import keyword_catalog_for_turn
    turn = service.inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)
    assert turn.user_text == answer
    execution = turn.graph_context_execution
    assert lexical_query_text(execution, answer) == first + "\n" + answer
    from hashlib import sha256
    grants = [event for event in execution.events if event.kind == "native_body_search_authorized_v1"]
    assert [event.query_sha256 for event in grants] == [sha256((first + "\n" + answer).encode()).hexdigest()]
    assert "tidekeepers" in keyword_catalog_for_turn(turn, "scope").values()
    assert lexical_session_cutoff(execution, answer) == (4 if written else 7)
    with pytest.raises(ValueError, match="Conflicting search inputs"):
        lexical_query_text(execution, "Other answer")
    calls = len(case.decisions.calls), len(case.writer.calls)
    assert case.client.post("/api/live/agent/turn", json=body).status_code == 200
    stale = case.client.post("/api/live/agent/turn", json=body | dict(turn_id=str(uuid4())))
    assert stale.status_code == 409, stale.text
    assert stale.json()["detail"]["code"] == "build_choice_unavailable"
    assert calls == (len(case.decisions.calls), len(case.writer.calls))
    assert len(service.list_turns(case.world, case.turn.conversation_id)) == 2


def test_second_clarification_and_explicit_retry_retain_search(lane, tmp_path, monkeypatch):
    import httpx
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.native_corpus import lexical_session_cutoff
    from tests.test_surface_native_build_ordinary import _fresh_case

    original = "As of session 7, tell me about the tidekeepers."
    district = "As of session 4, at the harbor."
    route = "/api/live/agent/turn"
    service = AgentConversationService()

    def send(client, world, body, decisions):
        body["build_authored_references"] = None
        return client.post(route, json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, "options_only", True, False, False,
        message=original, requested_work=lambda message: (
            "clarify_request" if message in (original, district) else "discuss"),
        dispatch=send, capture_pending=True, native_body="direct_support",
        native_source_text="# Session 3\n\nThe tidekeepers patrol the east harbor.\n")
    assert case.response.status_code == 200, case.response.text

    def follow(message, parent, *, retry=False):
        pointer = service.get_world_pointer(case.world)
        data = case.request | dict(turn_id=str(uuid4()), message=message,
            build_authored_references=None, build_draft_context=case.request["build_draft_context"] |
            dict(expected_pointer_revision=pointer.revision))
        if retry:
            data["retry_of"] = dict(turn_id=str(parent.turn_id), revision=parent.revision,
                                    question_only=True, answer_in_conversation=True)
        else:
            data["clarification_choice"] = dict(turn_id=str(parent.turn_id), pointer_revision=pointer.revision,
                                                 answers=[message])
        return data

    second = case.client.post(route, json=follow(district, case.turn))
    assert second.status_code == 200, second.text
    question = service.inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)
    assert question.completion.collaboration.kind == "questions"

    async def fail_once(req):
        return httpx.Response(400, request=req, json={"error": {"message": "Rejected test request"}})

    with monkeypatch.context() as patch:
        patch.setattr(case.decisions, "handle_async_request", fail_once)
        interrupted = case.client.post(route, json=follow("East", question))
        assert interrupted.status_code == 503, interrupted.text
    turns = service.list_turns(case.world, case.turn.conversation_id)
    failed, = [turn for turn in turns if turn.status == "interrupted"]
    retry = follow("East", failed, retry=True)
    recovered = case.client.post(route, json=retry)
    assert recovered.status_code == 200, recovered.text
    successor = service.inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)
    assert successor.turn_id != failed.turn_id and successor.user_text == "East"
    execution = successor.graph_context_execution
    assert lexical_session_cutoff(execution, "East") == 4
    grants = [event for event in execution.events if event.kind in {
        "native_body_search_authorized_v1", "native_initial_source_search_authorized_v1"}]
    assert [grant.query_sha256 for grant in grants] == [sha256("\n".join((original, district, "East")).encode()).hexdigest()]
    calls = len(case.decisions.calls), len(case.writer.calls)
    assert case.client.post(route, json=retry).status_code == 200
    assert calls == (len(case.decisions.calls), len(case.writer.calls))
    assert len(service.list_turns(case.world, case.turn.conversation_id)) == 4


@pytest.mark.parametrize("change", [None, "dirty", "stale", "same_text", "other_section", "missing_choice"])
def test_related_offer_reopens_only_its_cited_page(lane, tmp_path, monkeypatch, change):
    from application_state.content import pages
    from tests.page_fixtures import save_page
    from application_state.agent_conversation import AgentConversationService
    from tests.test_surface_native_build_ordinary import _fresh_case
    from application_state.agent_conversation import offer_lineage
    from application_state.agent_conversation.dialogue_projection import semantic_pairs

    missing = change == "missing_choice"
    mode = "quoted_related_offer" if change in {"same_text", "other_section"} else "related_offer"
    case = _fresh_case(lane, tmp_path, monkeypatch, mode, True, False, False,
        message="The note needs a correction. Check the optional page and offer to revise it.",
        requested_work="discuss", source_need="source_lookup", read_optional_page=True,
        extra_optional_pages={"Optional lore": "At dawn the linen inventory lists six towels."} if missing else {},
        cite_optional_page=True, finish_after_reads=True, capture_pending=True)
    assert case.response.status_code == 200, case.response.text[:300]
    turn = case.turn
    claim, = [s for s in turn.completion.answer_segments if isinstance(s, t.RelatedPageClaim)]
    read, = [e for e in turn.graph_context_execution.events if isinstance(e, t.RelatedPageRead)]
    passage, = claim.passages
    assert read.page == claim.page
    if mode == "quoted_related_offer":
        offer = turn.completion.revision_offer
        assert offer.basis_quote == read.markdown and offer.basis_quote not in claim.text
        for other in ("six towels.", "The linen inventory lists ten towels."):
            assert list(claim.account_texts(offer.model_copy(update={"basis_quote": other}))) == [claim.text]
    assert read.markdown.encode()[passage.start_byte:passage.end_byte] == read.markdown.encode()
    scope = dict(world_id=case.world, conversation_id=turn.conversation_id)
    history, focus = AgentConversationService().list_build_dialogue(**scope, with_objective=True)
    ref, = focus.citations
    if mode == "quoted_related_offer":
        fragment = "six towels"
        assert not offer_lineage.matches_account(turn, claim.text, ref, fragment)
        second = claim.model_copy(update={"text": "The other page mentions six towels.",
            "page": claim.page.model_copy(update={"document_id": uuid4()}), "passages": []})
        later_offer = offer.model_copy(update={"basis_quote": fragment})
        later = turn.model_copy(update={"turn_id": uuid4(), "sequence": turn.sequence + 1,
            "assistant_text": second.text + " " + later_offer.text,
            "completion": turn.completion.model_copy(update={"answer_segments": [second, later_offer]})})
        later_ref, = offer_lineage.offered_revisions([turn, later], **scope)[later.turn_id].evidence
        assert later_ref.turn_id == later.turn_id and later_ref.artifact != ref.artifact
        # Repeating the exact quote behind a paraphrase must give the same
        # focus with full history and with only the locked opening row.
        repeated = turn.model_copy(update={"turn_id": uuid4(), "sequence": turn.sequence + 1})
        full = offer_lineage.offered_revisions([turn, repeated], **scope)[repeated.turn_id]
        assert full == offer_lineage.offered_revisions([repeated], **scope)[repeated.turn_id]
        repeated_ref, = full.evidence
        assert repeated_ref.turn_id == repeated.turn_id
    assert ref.turn_id == turn.turn_id and ref.attempt == turn.attempt
    assert turn.completion.answer_segments[ref.segment_index] == claim
    assert ref.artifact == f"page:{claim.page.document_id}"
    assert ref.revision == f"{claim.page.registry_revision}:{claim.page.content_sha256}"
    pair, = semantic_pairs(history)
    assert pair["proposed_work"]["account_support"] == "one cited source revision"
    for private in (claim.page.content_sha256, claim.page.document_id, claim.read_id, turn.turn_id):
        assert str(private) not in json.dumps(pair)
    assert not list(offer_lineage.cited_claims(turn.model_copy(update={"assistant_text": "Unrelated."})))
    with pytest.raises(ValueError, match="escaped"):
        list(offer_lineage.cited_claims(turn.model_copy(update={"world_id": "other"})))

    document_id = str(claim.page.document_id)
    snapshot = pages.snapshot_page(document_id, world_id=case.world)
    if change == "stale":
        save_page(tmp_path, document_id, "A later correction.")
    elif change == "other_section":
        save_page(tmp_path, document_id, snapshot.markdown + "\n\n## Other\n\nNew note.")
    elif change in {"dirty", "same_text"}:
        pages.save_draft(document_id, "A newer draft." if change == "dirty" else snapshot.markdown, world_id=case.world,
            expected_revision=snapshot.page.object_revision,
            expected_working_copy_revision=snapshot.working_copy_revision)
    before = pages.snapshot_page(document_id, world_id=case.world)
    case.writer.revision_relation = "accept"
    case.writer.saved_offer = None
    if change in {"same_text", "other_section"}:
        case.writer.replacement = "The linen inventory lists seven towels."
    replies = []
    respond = case.writer.output_response

    def record_reply(req, body, candidate):
        if "replacement" in candidate:
            assert candidate["replacement"] == getattr(case.writer, "replacement", None)
            replies.append(case.writer.revision_input["latest_author_reply"])
        return respond(req, body, candidate)

    monkeypatch.setattr(case.writer, "output_response", record_reply)
    request = case.request | dict(turn_id=str(uuid4()), message="Do it, the one at dusk." if missing else "Do it.")
    result = case.client.post("/api/live/agent/turn", json=request)
    assert result.status_code == 200, result.text[:300]
    accepted = AgentConversationService().inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)
    opening, = [e for e in accepted.graph_context_execution.events if isinstance(e, t.BuildOpeningIntentSelectedV1)]
    after = pages.snapshot_page(document_id, world_id=case.world)
    target = opening.revision_destination
    assert opening.requested_work == "discuss"
    if change in {"same_text", "other_section"}:
        from application_state.agent_conversation.revision_commit import receipt
        assert before.page.object_revision > claim.page.registry_revision
        assert target.object_revision == before.page.object_revision
        assert target.working_copy_revision == before.working_copy_revision
        assert receipt(accepted).before == target
        assert target.work_revision_id == before.committed_revision.work_revision_id
        assert target.content_sha256 == sha256(before.markdown.encode()).hexdigest()
        assert after.markdown == before.markdown.replace(read.markdown.rstrip(), case.writer.replacement)
        assert after.page.object_revision == before.page.object_revision + 1
        assert case.client.post("/api/live/agent/turn", json=request).status_code == 200
        assert pages.snapshot_page(document_id, world_id=case.world) == after
        assert replies == [request["message"]]
        return
    assert after == before
    if change and not missing:
        assert target == change
        return
    assert replies == [request["message"]] * 2
    assert target.work_revision_id == before.committed_revision.work_revision_id
    assert target.working_copy_revision == before.working_copy_revision
    assert target.document_id == claim.page.document_id
    assert target.object_revision == claim.page.registry_revision
    assert target.content_sha256 == claim.page.content_sha256
    assert target.start_byte == 0 and target.end_byte == len(read.markdown.rstrip().encode())
    from application_state.agent_conversation.revision_commit import receipt, writer_input
    from application_state.errors import ApplicationStateConflictError
    from apps.live_control_server.services.native_statement_clause_reads import revision_readers

    readers = revision_readers(case.writer.adapter.native_principal)
    assert receipt(accepted) is None and "Nothing was saved" in accepted.assistant_text
    with pages.page_read_snapshot() as conn:
        prepared = writer_input(conn, accepted, readers)
    assert prepared.target == target
    assert prepared.prompt() == dict(original_paragraph=read.markdown.rstrip(),
        author_correction=turn.user_text, accepted_offer=focus.proposal.text, latest_author_reply=accepted.user_text)
    # Even a clean counter advance after preparation cannot move the locked target.
    pages.save_draft(document_id, before.markdown, world_id=case.world,
        expected_revision=before.page.object_revision,
        expected_working_copy_revision=before.working_copy_revision)
    with pages.page_read_snapshot() as conn, pytest.raises(ApplicationStateConflictError, match="cited passage changed"):
        writer_input(conn, accepted, readers)
    assert receipt(accepted) is None
    save_page(tmp_path, document_id, "Subsequent edit.")
    with pages.page_read_snapshot() as conn, pytest.raises(ApplicationStateConflictError):
        writer_input(conn, accepted, readers)


@pytest.mark.parametrize("block", ["# Heading", "> Quote", "- A list", "![alt](art.png)",
    "[link](https://example.org)", "::: note\nprivate\n:::", "| A |\n|---|\n| B |", "```\ncode\n```"])
def test_cited_paragraph_protects_structured_markdown(block):
    from application_state.agent_conversation.revision_destination import paragraph_span
    assert paragraph_span(block, [(0, len(block.encode()))]) == "unsupported"


def test_cited_paragraph_requires_one_exact_block():
    from hashlib import sha256
    from application_state.agent_conversation.revision_destination import paragraph_span
    before = "# Préface\r\n\r\nSame café.\r\n\r\n"
    text = "Same café."
    source = before + text + "\r\n"
    start = len(before.encode())
    end = start + len(text.encode())
    assert paragraph_span(source, [(start, start+4), (start+5, end)]) == (
        start, end, sha256(text.encode()).hexdigest())
    assert paragraph_span(source, []) == "passage_required"
    assert paragraph_span(source, [(start-8, start-5), (start, end)]) == "unsupported"


def test_cited_paragraph_respects_document_reference_definitions():
    from application_state.agent_conversation.revision_destination import paragraph_span
    linked = "Visit [city][ref]."
    prose = "More prose."
    source = linked + "\n\n" + prose + "\n\n[ref]: https://example.org\n"
    assert paragraph_span(source, [(0, len(linked))]) == "unsupported"
    start = source.index(prose)
    end = start + len(prose)
    assert paragraph_span(source, [(start, end + 2)]) == (start, end, sha256(prose.encode()).hexdigest())
    assert paragraph_span(source, [(start, len(source))]) == "unsupported"


def test_cited_paragraph_separates_only_standalone_context():
    from application_state.agent_conversation.revision_destination import paragraph_span
    tag = "[Île](#dmb-ref:graph-node:ent:island)"
    prose = "Cross the bay."
    for before, after in [("", "Relevant: " + tag), (tag + "\r\n\r\n", tag)]:
        source = (before + prose + "\r\n\r\n" + after).encode()
        start = len(before.encode())
        assert paragraph_span(source.decode(), [(0, len(source))]) == (
            start, start + len(prose), sha256(prose.encode()).hexdigest())
        for ranges in [
            [(0, len(source) - 1)],
            [(0, len(source)), (0, len(source) - 1)],
            [(0, len(source)), (len(source)-len(tag.encode()), len(source))],
        ]:
            assert paragraph_span(source.decode(), ranges) == "unsupported"
    cited = prose + "\n\n[Isle][ref]"
    linked = cited + "\n\n[ref]: #dmb-ref:graph-node:ent:isle\n"
    assert paragraph_span(linked, [(0, len(cited))]) == "unsupported"
    for other in [
        prose, "<dmb-node:ent:isle>", "Captain: " + tag, tag + " speaks.", "[Other](https://example.org)", "# Heading",
        tag.replace("]", r"\]"), tag.replace("Île", "**Île**"), tag.replace("Île", " "),
    ]:
        source = (prose + "\n\n" + other).encode()
        assert paragraph_span(source.decode(), [(0, len(source))]) == "unsupported"


def test_broad_citation_requires_a_unique_complete_statement_in_plain_prose():
    from application_state.agent_conversation.revision_destination import paragraph_span

    statement = "The courier carries a blue ledger."
    prefix = "# Île\r\n\r\nThe court is quiet.\r\n\r\n"
    paragraph = "Aster arrives. The courier carries\r\na blue ledger. Nobody notices."
    full = prefix + paragraph + "\r\n\r\nThe gate closes."
    def locate(body, claim=statement, ranges=None):
        return paragraph_span(body, ranges or [(0, len(body.encode()))], claim=claim)
    start = len(prefix.encode())
    end = start + len(paragraph.encode())
    expected = start, end, sha256(paragraph.encode()).hexdigest()
    assert locate(full) == expected
    spaced = "  Aster arrives.\u00a0" + statement + "\u202fNobody notices.  "
    assert locate(prefix + spaced) == (start, start + len(spaced.encode()), sha256(spaced.encode()).hexdigest())
    assert locate("  " + statement + "  \n\nOther prose.") == (
        0, len(statement.encode()) + 4, sha256(("  " + statement + "  ").encode()).hexdigest())
    assert locate(full, ranges=[(0, len(full.encode())), (0, start-2)]) == "unsupported"
    assert locate(full, ranges=[(0, end-1)]) == "unsupported"
    tagged = full + "\n\nRelevant: [Gate](#dmb-ref:graph-node:ent:gate)"
    assert locate(tagged, ranges=[(0, len(tagged.encode())-1)]) == "unsupported"
    assert locate(tagged) == expected
    assert locate(full + "\n\n" + statement) == "unsupported"
    assert locate(full, "Aster arrives.") == "unsupported"
    assert locate(full, "courier carries a blue ledger.") == "unsupported"
    assert locate(full, "The courier carries a blue") == "unsupported"
    assert locate(full, "The courier carries a red ledger.") == "unsupported"
    for block in ("# {}", "> {}", "- {}", "```\n{}\n```", "::: note\n\n{}\n\n:::", "**{}**"):
        assert locate(prefix + block.format(statement)) == "unsupported"


@pytest.mark.parametrize("competing,tagged,broad,quoted", [
    (False, False, False, False), (True, False, False, False), (False, True, False, False),
    (False, False, True, False), (False, False, True, True), (True, False, False, True)])
def test_native_offer_uses_verified_workspace_origin(lane, tmp_path, monkeypatch, competing, tagged, broad, quoted):
    from apps.live_control_server.services import plan_source_turn
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as native
    from application_state.agent_conversation import AgentConversationService
    from application_state.content import pages
    from tests.test_surface_native_build_ordinary import _fresh_case

    monkeypatch.setattr(native, "turn_source_repository", lambda **kwargs: lane.repo)
    monkeypatch.setattr(plan_source_turn, "turn_source_repository", lambda **kwargs: lane.repo)
    episode = "The source describes a source-local episode. 🌿\n"
    body = "A different account.\n\n" + episode + "\nThe party sleeps." if broad else episode
    mode = "quoted_native_offer" if quoted else "native_competing" if competing else "native_offer"
    if competing and quoted:
        mode = "quoted_competing"
    case = _fresh_case(lane, tmp_path, monkeypatch, mode, False, False, False,
        native_body="direct_support", authored_source="full_document", native_source_text=body + ("\nRelevant: [Isle](#dmb-ref:graph-node:ent:isle)\n" if tagged else ""),
        message="Check the source-local episode. It should be a flood. Offer to correct the account.",
        requested_work="discuss", source_need="source_lookup", capture_pending=True)
    assert case.response.status_code == 200, case.response.text[:300]
    assert case.turn.completion.native_body_citations
    if competing and quoted:
        revisions = {(c.source_artifact_id, c.native_source_revision_id)
                     for c in case.turn.completion.native_body_citations}
        assert len(revisions) == 2
        replay = case.client.post("/api/live/agent/turn", json=case.request)
        assert replay.status_code == 200, replay.text[:300]
        retained = AgentConversationService().inspect_turn(world_id=case.world, turn_id=case.turn.turn_id)
        assert retained.completion.native_body_citations == case.turn.completion.native_body_citations
    original, = [s.page for s in pages.list_pages(world_id=case.world) if s.page.title == "Episode original"]
    case.writer.revision_relation = "accept"
    request = _followup(case, case.turn, "Do it.")
    result = case.client.post("/api/live/agent/turn", json=request)
    assert result.status_code == 200, result.text[:300]
    turn = AgentConversationService().inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)
    opening, = [e for e in turn.graph_context_execution.events if isinstance(e, t.BuildOpeningIntentSelectedV1)]
    target = opening.revision_destination
    if competing:
        assert len(opening.revision_response.objective.citations) > 1
        if quoted:
            assert {(c.artifact, c.revision) for c in opening.revision_response.objective.citations} == revisions
        assert target == "competing"
        if quoted:
            from application_state.agent_conversation.revision_selection import RevisionSelection
            case.writer.revision_relation = "page_title"
            request = _followup(case, turn, "Use Episode original.")
            result = case.client.post("/api/live/agent/turn", json=request)
            assert result.status_code == 200, result.text[:300]
            saved = AgentConversationService().inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)
            selected, = [e for e in saved.graph_context_execution.events if isinstance(e, RevisionSelection)]
            assert selected.destination.document_id == original.work_object_id
        return
    if broad and not quoted:
        from application_state.agent_conversation.revision_selection import RevisionSelection
        from application_state.agent_conversation.revision_destination import RevisionLeads
        assert isinstance(target, RevisionLeads)
        selected, = [e for e in turn.graph_context_execution.events if isinstance(e, RevisionSelection)]
        assert selected.destination in target.passages
        target = selected.destination
    assert not isinstance(target, str), target
    assert target.document_id == original.work_object_id
    assert target.paragraph_sha256 == sha256(episode.strip().encode()).hexdigest()

    from application_state.agent_conversation.revision_destination import resolve_cited_page
    from tests.test_native_plan_assertions import GM
    objective = opening.revision_response.objective
    citation, = case.turn.completion.native_body_citations
    if broad:
        from application_state.agent_conversation.native_corpus import resolve_retained_body_citation
        _, section, text = resolve_retained_body_citation(case.turn.graph_context_execution, citation)
        assert text == body and (section.byte_start, section.byte_end) == (0, len(body.encode()))
        assert target.start_byte == body.encode().index(episode.encode())
        assert target.end_byte == target.start_byte + len(episode.strip().encode())
    def resolve(principal):
        with pages.page_read_snapshot() as conn:
            return resolve_cited_page(conn, turn, objective, {case.turn.turn_id: case.turn},
                native_origin=lambda world, catalog: native.cited_workspace_origin(world, principal, catalog))
    assert resolve(GM) == opening.revision_destination
    assert resolve(NS(role="player")) == "unavailable"
    lane.repo.withdraw_native_source(space_id=case.world, source_artifact_id=citation.source_artifact_id,
        source_revision_id=citation.native_source_revision_id)
    assert resolve(GM) == "unavailable"


def _resolve_only_recap(turn, artifact, principal):
    from apps.live_control_server.services.native_statement_clause_reads import revision_readers
    from application_state.agent_conversation.offer_lineage import HistoricalOffer, cited_claims
    from application_state.agent_conversation.revision_destination import resolve_cited_page
    from application_state.agent_conversation.revision_objective import RevisionObjective

    text, ref = next((text, ref) for text, ref in cited_claims(turn) if ref.artifact == artifact)
    objective = RevisionObjective(world_id=turn.world_id, conversation_id=turn.conversation_id,
        offer_turn_id=uuid4(), offer_sequence=turn.sequence+1, correction="The courier stayed.",
        proposal=HistoricalOffer(kind="revision_offer", text="Correct the account?",
            author_quote="The courier stayed.", basis_quote=text[:100], account_support="one cited source revision"),
        citations=(ref,))
    accepted = NS(world_id=turn.world_id, conversation_id=turn.conversation_id, sequence=turn.sequence+2)
    readers = revision_readers(principal)
    return resolve_cited_page(None, accepted, objective, {turn.turn_id: turn},
                              native_origin=readers.native_origin, graph_claim=readers.graph_claim)


def test_native_recap_origin_requires_current_access(lane, tmp_path, monkeypatch):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as native
    from application_state.agent_conversation.revision_destination import _native_body_claim
    from tests.test_native_plan_assertions import GM
    from tests.test_surface_native_build_ordinary import _fresh_case

    monkeypatch.setattr(native, "turn_source_repository", lambda **kwargs: lane.repo)
    case = _fresh_case(lane, tmp_path, monkeypatch, None, False, False, False,
                       native_body="direct_support", authored_source="published_recap")
    citation = case.turn.completion.native_body_citations[0]
    ref = NS(segment_index=citation.segment_index, artifact=citation.source_artifact_id,
             revision=citation.native_source_revision_id)
    def resolve():
        return _native_body_claim(case.turn, ref,
            lambda world, catalog: native.cited_workspace_origin(world, GM, catalog), {})
    assert resolve() == "recap"
    assert _resolve_only_recap(case.turn, ref.artifact, GM) == "discovery_required"
    lane.repo.withdraw_native_source(space_id=case.world, source_artifact_id=ref.artifact,
                                     source_revision_id=ref.revision)
    assert resolve() == "unavailable"
    assert _resolve_only_recap(case.turn, ref.artifact, GM) == "unavailable"


@pytest.mark.parametrize("role", [None, "amended", "other_or_unclear", "tie", "reply_tie", "original_account", "sole_recap", "discover",
                                  "dirty_preparation", "withdraw_at_entry", "stale_response"])
def test_graph_offer_reopens_original_passage(application_state_dsn, tmp_path, monkeypatch, role):
    from apps.live_control_server.services.native_statement_clause_reads import graph_workspace_claim
    from application_state.agent_conversation import AgentConversationService
    from application_state.content import pages
    from tests.test_source_statements import make_lane, GM, BODY
    from tests.test_surface_native_build_ordinary import _fresh_case

    discover = role in {"discover", "dirty_preparation", "withdraw_at_entry", "stale_response"}
    sole_recap = role == "sole_recap" or discover
    graph = make_lane(tmp_path, monkeypatch, narrow=True, workspace_origin=True,
                      recap_session=8 if sole_recap else None)
    mixed = role not in (None, "amended") and not sole_recap
    if sole_recap:
        from apps.live_control_server.integrations.dungeonmind import native_corpus_source as native
        from apps.live_control_server.services import plan_source_turn
        monkeypatch.setattr(native, "turn_source_repository", lambda **kwargs: graph.repo)
        monkeypatch.setattr(plan_source_turn, "turn_source_repository", lambda **kwargs: graph.repo)
    if discover:
        from tests.test_demo_j1_native_world_source_admission import _committed_source, _admit
        paragraph = "B left the city aboard a ferry."
        body = "The bell rang. 🌿\n\n" + paragraph + "\n\nThe gate closed."
        _, record = _committed_source(tmp_path, markdown=body, world=graph.world, provisioned=True)
        _admit(tmp_path, record.document_id)
    if mixed:
        from dataclasses import replace
        from tests.test_native_plan_assertions import admit_unrelated
        from tests.test_native_direct_source_selection import install_recap_passage_reader
        recap = admit_unrelated(graph, "later-retelling", evidence_role="support",
            passage=BODY.splitlines()[0], rest="\nThe rest of the party reached the harbor later that evening.")
        install_recap_passage_reader(monkeypatch, type(graph.repo.open_native_source_view(graph.world.world_id)), [])
        context = next(b.evidence_ref_id for b in recap.bindings if b.client_ref == "context")
        graph.meta = replace(graph.meta, evidence_ref_ids=(*graph.meta.evidence_ref_ids, context))
    case = _fresh_case(graph, tmp_path, monkeypatch, None, False, False, False,
        direct_source="search-only" if discover else False,
        message="What do we know about B?", requested_work="discuss", capture_pending=True)
    assert case.response.status_code == 200, case.response.text[:300]
    citations = case.turn.completion.native_assertion_citations
    assert citations
    if mixed:
        history = [c for c in citations if c.source_artifact_id == recap.source_artifact_id]
        assert history and graph_workspace_claim(case.turn, history, GM) == "recap"
        citations = [c for c in citations if c.source_artifact_id != recap.source_artifact_id]
    original, = [s.page for s in pages.list_pages(world_id=case.world) if s.page.title == "Test Source"
                 and (not discover or str(s.page.work_object_id) != record.document_id)]
    claim = graph_workspace_claim(case.turn, citations, GM)
    assert not isinstance(claim, str), claim
    assert str(original.work_object_id) == claim[0].document_id
    assert graph_workspace_claim(case.turn, citations, NS(role="player")) == "unavailable"
    for changes in ({"span_sha256": "0" * 64}, {"managed_world_id": "another-world"}, {"start_byte": 1}):
        forged = citations[0].model_copy(update=changes)
        assert graph_workspace_claim(case.turn, [citations[0], forged], GM) == "unavailable"
    before = pages.snapshot_page(str(original.work_object_id), world_id=case.world)
    case.writer.saved_offer = dict(kind="revision_offer", text="Change the original to say B stayed?",
        author_quote="B stayed", basis_quote="retains the qualified description")

    service = AgentConversationService()
    previous = case.turn

    def followup(message):
        pointer = service.get_world_pointer(case.world)
        assert pointer.active_conversation_id == previous.conversation_id
        return case.request | dict(turn_id=str(uuid4()), message=message, conversation_baseline=dict(
            expected_active_conversation_id=str(previous.conversation_id), expected_pointer_revision=pointer.revision,
            observed_reply_id=str(previous.turn_id)))

    def send(message):
        nonlocal previous
        result = case.client.post("/api/live/agent/turn", json=followup(message))
        assert result.status_code == 200, result.text[:300]
        previous = service.inspect_turn(world_id=case.world, turn_id=case.writer.adapter.turn.turn_id)
        return previous

    send("B stayed. Offer to correct the original account.")
    if role == "amended":
        case.writer.revision_relation = "amend"
        case.writer.saved_offer = dict(kind="revision_offer", text="Change the original to say B stayed until dusk?",
            author_quote="until dusk", basis_quote=case.writer.saved_offer["text"])
        send("Actually, B stayed until dusk.")
    case.writer.saved_offer = None
    case.writer.revision_relation = "accept"
    if mixed:
        case.writer.tie_reply = role == "reply_tie"
        case.writer.revision_source = "original_account" if case.writer.tie_reply else role
    from application_state.agent_conversation import revision_selection as comparison
    from apps.live_control_server.services.revision_selection import pending
    def sent_comparisons():
        return [req for req in case.decisions.calls if b'"author_correction"' in req.content]

    if discover and role != "discover":
        checks = []
        verify = comparison.verified_request
        def changed(*args):
            checks.append(True)
            if role == "dirty_preparation":
                return "dirty"
            if role == "withdraw_at_entry" and len(checks) == 3:
                return "unavailable"
            if role == "stale_response" and len(checks) == 4:
                return "stale"
            return verify(*args)
        monkeypatch.setattr(comparison, "verified_request", changed)
    if role == "withdraw_at_entry":
        result = case.client.post("/api/live/agent/turn", json=followup("Do it."))
        assert result.status_code != 200
        assert len(checks) == 3 and not sent_comparisons()
        assert pages.snapshot_page(str(original.work_object_id), world_id=case.world) == before
        return
    turn = send("Do it.")
    opening, = [e for e in turn.graph_context_execution.events if isinstance(e, t.BuildOpeningIntentSelectedV1)]
    target = opening.revision_destination
    if sole_recap:
        assert opening.revision_response.relation == "accept"
        assert not opening.revision_response.objective.multiple_sources
        if discover:
            from application_state.agent_conversation.revision_destination import RevisionLeads
            assert isinstance(target, RevisionLeads), (target, [e.kind for e in turn.graph_context_execution.events])
            lead, = target.passages
            expected = {"dirty_preparation": "dirty", "stale_response": "stale"}.get(role, lead)
            assert [e.destination for e in turn.graph_context_execution.events
                    if type(e) in (comparison.RevisionInvalidated, comparison.RevisionSelection)] == [expected]
            assert len(sent_comparisons()) == (0 if role == "dirty_preparation" else 1)
            assert pending(case.writer.adapter) is None
            assert str(lead.document_id) == record.document_id
            assert body.encode()[lead.start_byte:lead.end_byte].decode() == paragraph
        else:
            assert target == "discovery_required"
        assert pages.snapshot_page(str(original.work_object_id), world_id=case.world) == before
        return
    if mixed:
        assert opening.revision_response.objective.proposal.account_support == "multiple cited source revisions"
        if role == "reply_tie":
            assert opening.revision_response.relation == "unclear"
            assert opening.revision_response.original_account is None and target is None
            return
        if role in {"other_or_unclear", "tie"}:
            assert opening.revision_response.original_account is None
            assert target == "competing"
            return
        assert opening.revision_response.original_account is True
    assert not isinstance(target, str), target
    assert target.document_id == original.work_object_id
    assert target.paragraph_sha256 == sha256(BODY.strip().encode()).hexdigest()
    assert pages.snapshot_page(str(original.work_object_id), world_id=case.world) == before
    if mixed:
        assert _resolve_only_recap(case.turn, recap.source_artifact_id, GM) == "discovery_required"
        graph.repo.withdraw_native_source(space_id=case.world, source_artifact_id=recap.source_artifact_id,
            source_revision_id=history[0].source_revision_id)
        assert _resolve_only_recap(case.turn, recap.source_artifact_id, GM) == "unavailable"
        return
    graph.repo.withdraw_native_source(space_id=case.world, source_artifact_id=citations[0].source_artifact_id,
        source_revision_id=citations[0].source_revision_id)
    assert graph_workspace_claim(case.turn, citations, GM) == "unavailable"


def test_original_account_requires_one_current_nonrecap_page(monkeypatch):
    from application_state.agent_conversation.revision_destination import NativePageBasis, _current_paragraph
    from application_state.content import pages

    original, second = uuid4(), uuid4()
    text = "The courier carries a ledger."
    digest = sha256(text.encode()).hexdigest()
    saved = {key: NS(visibility_state="internal", title="Same title", object_revision=2, work_revision_id=uuid4(),
                     working_copy_revision=1, dirty=False, content_sha256=digest, markdown=text, recap_session=None)
             for key in (original, second)}
    monkeypatch.setattr(pages, "saved_prose_snapshot", lambda conn, key, **kw: saved.get(key))
    claims = [(NativePageBasis(str(key), 2, digest), [(0, len(text))]) for key in (second, original)]
    def resolve():
        return _current_paragraph(None, "world", claims, original_account=True)
    assert resolve() == "competing"
    saved[second].recap_session = 3
    assert _current_paragraph(None, "world", claims[:1], original_account=False) == "discovery_required"
    assert _current_paragraph(None, "world", claims, original_account=False) == "competing"
    assert _current_paragraph(None, "world", claims[1:], original_account=False).document_id == original
    assert resolve().document_id == original
    saved[original].dirty = True
    assert resolve() == "dirty"
    saved[original].dirty = False
    saved[original].recap_session = 4
    assert resolve() == "discovery_required"
    saved[original].object_revision += 1
    assert resolve() == "stale"
    del saved[second]
    assert resolve() == "unavailable"


def _commit_without_ack(result, fields):
    import os
    import signal
    from application_state.agent_conversation.service import AgentConversationService
    from apps.live_control_server.services.tiptap_markdown_write import commit_verified_paragraph
    AgentConversationService().complete_revision_turn(result,
        authorize_current_access=lambda *args: True, authorize_write=lambda *args: True,
        readers=NS(may_search_pages=lambda scope: scope == result.world_id, graph_claim=None, native_origin=None),
        write_paragraph=commit_verified_paragraph, **fields)
    os.kill(os.getpid(), signal.SIGKILL)


@pytest.mark.parametrize("lost_ack", [False, True])
def test_atomic_revision_receipt(lane, tmp_path, monkeypatch, lost_ack):
    """Use the ordinary writer and fail only at the completion boundary."""
    from application_state.agent_conversation import repository, revision_commit
    from application_state.agent_conversation.service import AgentConversationService
    from application_state.content import pages
    from application_state.errors import ApplicationStateConflictError, ApplicationStateValidationError
    from tests.page_fixtures import create_page_fixture, save_page
    from tests.test_surface_native_build_ordinary import _fresh_case

    def send(client, world, body, decisions):
        body["build_authored_references"] = None
        return client.post("/api/live/agent/turn", json=body)

    case = _fresh_case(lane, tmp_path, monkeypatch, "anchored_discussion", False, False, False,
        message="Brainstorm with me from this page alone.", requested_work="discuss",
        source_need="anchored", dispatch=send, capture_pending=True)
    doc = create_page_fixture(tmp_path, world_id=case.world, campaign_id=case.world,
        title="Treaty", kind="worldbuilding_source", source_domain="worldbuilding",
        document_class="lore", authority_state="draft", visibility_state="internal")
    text = "Unrelated. 🌿\n\nThe truce was sealed by an oath.\n\nFin."
    save_page(tmp_path, doc.document_id, text)
    def snapshot():
        return pages.committed_page(doc.document_id, world_id=case.world)
    before = snapshot()
    case.writer.discussion_segment = dict(kind="revision_offer",
        text="Replace the truce with a broken oath and keep the ending?",
        author_quote="broken oath", basis_quote=case.turn.assistant_text)
    def followup(message):
        service = AgentConversationService()
        pointer = service.get_world_pointer(case.world)
        previous = service.list_turns(case.world, pointer.active_conversation_id)[-1]
        return case.request | dict(turn_id=str(uuid4()), message=message, conversation_baseline=dict(
            expected_active_conversation_id=str(previous.conversation_id), expected_pointer_revision=pointer.revision,
            observed_reply_id=str(previous.turn_id)))

    request = followup("Actually use a broken oath and keep the ending.")
    offered = send(case.client, case.world, request, case.decisions)
    assert offered.status_code == 200, offered.text[:320]
    case.writer.discussion_segment = dict(kind="discussion", text="The correction was a broken oath.")
    case.writer.revision_relation = "accept"
    case.writer.replacement = "The oath was broken."
    complete = AgentConversationService.complete_revision_turn
    commits = []

    def finish(service, result, **fields):
        from application_state.agent_conversation.revision_output import verify_messages

        assert case.writer.revision_input == dict(original_paragraph="The truce was sealed by an oath.",
            author_correction=request["message"], latest_author_reply=data["message"],
            accepted_offer="Replace the truce with a broken oath and keep the ending?")
        actual = json.loads(fields["output_proof"].prepared_request_json)
        execution = service.inspect_turn(world_id=case.world, turn_id=result.turn_id).graph_context_execution
        assert verify_messages(execution, actual) == case.writer.revision_input
        for key in ("original_paragraph", "author_correction", "accepted_offer", "latest_author_reply", "document_id"):
            forged = case.writer.revision_input | {key: "Another source"}
            row = dict(role="user", content=json.dumps(forged, sort_keys=True, separators=(",", ":")))
            with pytest.raises(ValueError, match="selected passage"):
                verify_messages(execution, actual | {"input": [row, actual["input"][1]]})
        with pytest.raises(ApplicationStateValidationError, match="authorized completion"):
            service.complete_pending_native_base_turn(result, expected_rules_revision=fields["expected_rules_revision"],
                work_proof=fields["work_proof"], output_proof=fields["output_proof"],
                authorize_current_access=fields["authorize_current_access"])
        with pytest.raises(ApplicationStateConflictError, match="lost World access"):
            complete(service, result, **(fields | dict(authorize_current_access=lambda *args: False)))
        with pytest.raises(ApplicationStateConflictError, match="current write authority"):
            complete(service, result, **(fields | dict(authorize_write=lambda *args: False)))
        with pytest.raises(ApplicationStateValidationError):
            forged = fields["output_proof"].model_copy(update={"raw_output_json": '{"replacement":"Another source."}'})
            complete(service, result, **(fields | dict(output_proof=forged)))
        with pytest.raises(ApplicationStateValidationError):
            complete(service, result.model_copy(update={"assistant_text": "Something else"}), **fields)
        with monkeypatch.context() as patch:
            patch.setattr(repository, "complete_claimed_turn", lambda *args, **kwargs: None)
            with pytest.raises(ApplicationStateConflictError, match="claim expired"):
                complete(service, result, **fields)
        assert snapshot() == before
        if lost_ack:
            import multiprocessing
            import signal
            proofs = {key: fields[key] for key in ("output_proof", "expected_rules_revision", "work_proof")}
            worker = multiprocessing.get_context("spawn").Process(target=_commit_without_ack, args=(result, proofs))
            worker.start()
            worker.join(timeout=25)
            if worker.is_alive():
                worker.terminate()
                worker.join(timeout=5)
                pytest.fail("Commit worker timed out")
            assert worker.exitcode == -signal.SIGKILL
            saved = service.inspect_turn(world_id=case.world, turn_id=result.turn_id)
        else:
            saved = complete(service, result, **fields)
        assert saved.status == "completed"
        commits.append(revision_commit.receipt(saved))
        return saved

    monkeypatch.setattr(AgentConversationService, "complete_revision_turn", finish)
    data = followup("Do it.")
    response = send(case.client, case.world, data, case.decisions)
    assert response.status_code == 200, response.text[:320]
    receipt, = commits
    dispatched = len(case.writer.calls), len(case.decisions.calls)
    after = snapshot()
    assert after.revision.markdown == "Unrelated. 🌿\n\nThe oath was broken.\n\nFin."
    assert receipt.after.work_revision_id == after.revision.work_revision_id
    assert after.page.object_revision == before.page.object_revision + 1
    path = f"/api/live/agent/worlds/{case.world}/conversation/turns/{receipt.accepting_turn_id}/saved-passage"
    # An edit outside the passage's section changes the document digest, not the link's identity.
    save_page(tmp_path, doc.document_id, after.revision.markdown + "\n\n## Other business\n\nA different treaty.")
    elsewhere = snapshot()
    location = case.client.get(path)
    assert location.status_code == 200, location.text
    assert location.json() == dict(turn_id=str(receipt.accepting_turn_id), document_id=str(doc.document_id),
        content_sha256=elsewhere.revision.content_sha256, start_line=3, end_line=3)
    assert snapshot() == elsewhere
    save_page(tmp_path, doc.document_id, "A later change.")
    assert case.client.get(path).status_code == 409
    later = snapshot()
    assert send(case.client, case.world, data, case.decisions).status_code == 200
    assert dispatched == (len(case.writer.calls), len(case.decisions.calls))
    saved = AgentConversationService().inspect_turn(world_id=case.world, turn_id=receipt.accepting_turn_id)
    assert saved.assistant_text == "Saved the revised passage.\n\nThe oath was broken."
    assert revision_commit.receipt(saved) == receipt
    stripped = saved.model_dump(mode="json", by_alias=True)
    del stripped["graph_context_execution"]["events"][-1]["revision_receipt"]
    with pytest.raises(ValueError, match="Saved revision lost its receipt"):
        type(saved).model_validate_json(json.dumps(stripped))
    with pytest.raises(ValueError, match="Receipt differs"):
        revision_commit.receipt(saved.model_copy(update={"assistant_text": "Saved the revised passage.\n\nAnother."}))
    alterations = (dict(document_id=uuid4()), dict(work_revision_id=uuid4()),
                   dict(end_byte=receipt.after.end_byte + 1), dict(content_sha256="f" * 64))
    for change in (dict(offer_turn_id=uuid4()), dict(receipt_sha256="a" * 64), dict(document_title="Other"),
                   *(dict(after=receipt.after.model_copy(update=fields)) for fields in alterations)):
        execution = saved.graph_context_execution
        forged = execution.events[-1].model_copy(update={"revision_receipt": receipt.model_copy(update=change)})
        with pytest.raises(ValueError, match="Receipt differs"):
            revision_commit.receipt(saved.model_copy(update={"graph_context_execution":
                execution.model_copy(update={"events": [*execution.events[:-1], forged]})}))
    assert len(commits) == 1 and snapshot() == later
    with pages.page_read_snapshot() as conn:
        assert conn.execute("SELECT count(*) FROM ingest.document_revision_work WHERE source_id=%s AND revision_id=%s",
            (receipt.after.document_id, receipt.after.work_revision_id)).fetchone() == (1,)



def test_saved_passage_line_uses_markdown_breaks_and_utf8_bytes():
    from application_state.agent_conversation.revision_commit import _source_line

    prefix = "Unrelated. 🌿\r\n\r".encode()
    assert _source_line(prefix + b"Revised.\n", len(prefix)) == 3


def test_paragraph_retry_needs_the_original_editor_and_new_operation():
    from application_state.agent_conversation.retry import _same_prose_retry
    from application_state.build_proposal.types import BuildProposalBasis

    basis = BuildProposalBasis(world_id="world", document_id="page", registry_revision=2,
        content_sha256="1"*64, visibility="internal", draft_sha256="2"*64, editor_sha256="3"*64,
        caret=1, draft_generation=1, selection_generation=2)
    original = NS(basis=basis, boundary_editor_json="{}", reference_image_id=None,
                  conversation_id=uuid4(), idempotency_key=uuid4())
    fresh = NS(**(vars(original) | dict(idempotency_key=uuid4())))
    assert not _same_prose_retry(original, original)
    assert _same_prose_retry(original, fresh)
    for change in [dict(registry_revision=3), dict(editor_sha256="4"*64), dict(draft_sha256="5"*64),
                   dict(document_id="other"), dict(selection=object())]:
        fresh.basis = basis.model_copy(update=change)
        assert not _same_prose_retry(original, fresh)
    fresh.basis = basis
    fresh.boundary_editor_json = None
    assert not _same_prose_retry(original, fresh)


@pytest.mark.parametrize("completed", [False, True])
def test_glenmoor_native_successor(lane, tmp_path, monkeypatch, completed):
    from apps.live_control_server.integrations.dungeonmind import native_corpus_source as native
    from apps.live_control_server.integrations.dungeonmind.native_world_source_admission import (
        workspace_admission_id, WHOLE_DOCUMENT_SPAN_REF, ORIGIN_NAMESPACE)
    from application_state.agent_conversation.build_related_pages import PageReference, RelatedPageRead
    from application_state.agent_conversation.native_corpus import resolve_retained_body_citation
    from application_state.agent_conversation import AgentConversationService
    from application_state.agent_conversation.revision_destination import resolve_cited_page
    from application_state.content import pages
    from dungeonmind.application.vnext import publish_native_text_source_evidence
    from dungeonmind.contracts.vnext.native_source import NativeTextSourceAdmissionV1
    from graph_memory.vnext.domain_runtime import dungeonbuddy_world_domain_contract, dungeonbuddy_dnd5e_custom_predicate_profile
    from tests.page_fixtures import save_page
    from tests.test_native_plan_assertions import NOW, GM
    from tests.test_surface_native_build_ordinary import _fresh_case

    from apps.live_control_server.services import plan_source_turn
    monkeypatch.setattr(plan_source_turn, "turn_source_repository", lambda **kwargs: lane.repo)
    monkeypatch.setattr(native, "turn_source_repository", lambda **kwargs: lane.repo)
    line = "The source describes a source-local episode."
    body = "## Garden\n\nMint.\n\n## Inventory\n\n" + line + "\n"
    case = _fresh_case(lane, tmp_path, monkeypatch, "quoted_native_offer", False, False, False,
        native_body="direct_support", authored_source="full_document", native_source_text=body,
        message="Check the source-local episode. It should be a flood. Offer to correct the account.",
        requested_work="discuss", source_need="source_lookup", capture_pending=True)
    turn = case.turn
    citation, = turn.completion.native_body_citations
    _, objective = AgentConversationService().list_build_dialogue(world_id=case.world,
        conversation_id=turn.conversation_id, with_objective=True)
    acceptance = NS(world_id=case.world, conversation_id=turn.conversation_id, sequence=turn.sequence + 1)
    execution = turn.graph_context_execution
    catalog, _, _ = resolve_retained_body_citation(execution, citation)
    page, = [s.page for s in pages.list_pages(world_id=case.world) if s.page.title == "Episode original"]
    basis = PageReference(world_id=case.world, document_id=page.work_object_id, registry_revision=page.object_revision,
                          content_sha256=sha256(body.encode()).hexdigest(), title=page.title, visibility="internal")
    read = RelatedPageRead(page=basis, read_id=uuid4(), event_id=uuid4(), selection_event_id=uuid4(),
                           sequence=1, markdown=body)
    updated = body.replace("Mint.", "Mint and sage.")
    current = save_page(tmp_path, str(page.work_object_id), updated)
    raw = updated.encode()
    digest = sha256(raw).hexdigest()
    key = workspace_admission_id(catalog.authority, case.world, page.work_object_id, current.revision, digest)
    request = NativeTextSourceAdmissionV1(space_id=case.world, admission_id=key,
        origin=dict(namespace=ORIGIN_NAMESPACE, object_id=str(page.work_object_id),
                    revision_id=f"registry-revision:{current.revision}"),
        expected_parent_revision_id=lane.repo.get_head(case.world).head_revision_id, created_at=NOW,
        body_text=updated, expected_body_sha256=digest, source_classification="dungeonbuddy.source:worldbuilding",
        authority="primary", visibility=dict(kind="labels_any", labels=["dungeonbuddy.visibility:gm"]),
        spans=[dict(client_ref=WHOLE_DOCUMENT_SPAN_REF, evidence_role="context", start_byte=0,
                    end_byte=len(raw), expected_slice_sha256=digest)])
    def resolve(*reads, principal=GM, wording=None):
        prior = turn.model_copy(update=dict(graph_context_execution=execution.model_copy(
            update=dict(events=[*execution.events, *reads]))))
        if wording:
            segments = list(turn.completion.answer_segments)
            original = segments[citation.segment_index]
            segments[citation.segment_index] = original.model_copy(update=dict(text=wording))
            prior = prior.model_copy(update=dict(assistant_text=turn.assistant_text.replace(original.text, wording),
                completion=turn.completion.model_copy(update=dict(answer_segments=segments))))
        with pages.page_read_snapshot() as conn:
            return resolve_cited_page(conn, acceptance, objective, {turn.turn_id: prior},
                native_origin=lambda *_: None,
                verify_successor=lambda *args: native.verified_page_successor(principal, *args))

    assert resolve(read).content_sha256 == digest
    wrapped = resolve(read, wording=f'The current sentence on “{page.title}” reads: “{line}”')
    assert not isinstance(wrapped, str), wrapped
    assert wrapped.content_sha256 == digest
    assert resolve(read, wording=f'Here’s the text: “{line}”') == wrapped
    for wording in (f'One says “Mint.” Another says “{line}”', f'One says “{line}” Another says “Mint.”',
                    f"One says 'Mint.' Another says “{line}”"):
        assert resolve(read, wording=wording) == "stale"
    assert resolve(read, principal=NS(role="player")) == "unavailable"
    from application_state.ingest import document_work
    from dataclasses import replace
    work = document_work.current_markdown_reader_work(case.world, page.work_object_id)
    for invalid in (None, replace(work, completed=True), replace(work, authored_markdown=False),
                    replace(work, revision_id=uuid4()), replace(work, content_sha256="f"*64)):
        with monkeypatch.context() as patch:
            patch.setattr(document_work, "current_markdown_reader_work", lambda *_: invalid)
            assert resolve(read) == "unavailable"
    published = []
    def publish_during_lookup(*_):
        published.append(publish_native_text_source_evidence(repository=lane.repo,
            domain_contract=dungeonbuddy_world_domain_contract(),
            semantic_profile=dungeonbuddy_dnd5e_custom_predicate_profile(), request=request))
        return replace(work, completed=completed)

    with monkeypatch.context() as patch:
        patch.setattr(document_work, "current_markdown_reader_work", publish_during_lookup)
        assert resolve(read).content_sha256 == digest
    receipt, = published
    assert resolve(read, principal=NS(role="player")) == "unavailable"
    assert resolve(read, read) == "unavailable"
    wrong = basis.model_copy(update={"registry_revision": basis.registry_revision - 1})
    assert resolve(read.model_copy(update={"page": wrong})) == "unavailable"
    result = resolve(read)
    assert result.content_sha256 == digest
    assert result.start_byte == raw.index(line.encode())
    with pages.page_read_snapshot() as conn:
        snapshot = pages.saved_prose_snapshot(conn, page.work_object_id, world_id=case.world)
    extension = catalog.model_copy(update={"source": catalog.source.model_copy(update={"evidence_ref_id": "extension"})})
    assert native.verified_page_successor(GM, extension, basis, snapshot)
    future = catalog.authority.model_copy(update={"acquisition_epoch": 2**50})
    assert not native.verified_page_successor(GM, catalog.model_copy(update={"authority": future}), basis, snapshot)
    with monkeypatch.context() as patch:
        original = lane.repo.get_native_source_admission_receipt
        def other_receipt(space, admission_id):
            row = original(space, admission_id)
            return row if admission_id == key else row.model_copy(update={"source_artifact_id": "other"})
        patch.setattr(lane.repo, "get_native_source_admission_receipt", other_receipt)
        assert resolve(read) == "unavailable"
    lane.repo.withdraw_native_source(space_id=case.world, source_artifact_id=receipt.source_artifact_id,
                                    source_revision_id=receipt.source_revision_id)
    assert resolve(read) == "unavailable"
