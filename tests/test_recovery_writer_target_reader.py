"""Real Build admission/readback with a test-only future writer projection."""

import json

import pytest

from application_state.agent_conversation import native_writer
from application_state.agent_conversation.native_build_work_view import semantic_frame
from tests.test_native_plan_assertions import lane as lane
from tests.test_surface_native_build_ordinary import _fresh_case


@pytest.mark.parametrize('semantic,selection', [(False, False), (True, False), (True, True)],
                         ids=['historical', 'future-insertion', 'future-selection'])
def test_captured_target_writer_admission_and_readback(lane, tmp_path, monkeypatch, semantic, selection):
    original = native_writer.authoring_input
    contexts = []

    def test_only_producer(native_context, capability, instruction, operation):
        contexts.append(native_context)
        material = original(native_context, capability, instruction, operation)
        if semantic:
            receipt, execution, work = native_context
            host = native_writer.model_work_frame(receipt, execution, **work)
            material['surface_work'] = semantic_frame(host, execution, semantic_edit_target=True)
        return material

    monkeypatch.setattr(native_writer, 'authoring_input', test_only_producer)

    def send(client, _world, body, _decisions):
        if selection:
            body['build_write_capability']['basis']['selection'] = {'end': 3, 'text': 'An'}
        return client.post('/api/live/agent/turn', json=body)

    run = _fresh_case(lane, tmp_path, monkeypatch, None, True, False, True,
        requested_work='write_current_page', message='Add a short entry to this page.', capture_pending=True,
        dispatch=send)
    assert run.response.status_code == 200, run.response.text
    assert run.turn.status == 'completed'
    packet = json.loads(json.loads(run.writer.calls[-1].content)['input'])
    target = packet['surface_work']['build_work']['edit_target']
    expected = ({'kind': 'replace_selection', 'text': 'An'} if selection else
                {'kind': 'insert_at_caret'} if semantic else {'caret': 1})
    assert target == expected
    assert packet.get('page_body_offer') is None and packet.get('page_end_offer') is None
    if semantic:
        def keys(value):
            if isinstance(value, dict):
                return set(value) | set().union(*(keys(item) for item in value.values()))
            if isinstance(value, list):
                return set().union(*(keys(item) for item in value))
            return set()

        assert not {'caret', 'world_id', 'document_id', 'content_sha256', 'draft_sha256',
                    'editor_sha256', 'idempotency_key', 'conversation_id'} & keys(packet)
        # A rollback reader with only the old projection must not silently
        # accept this stored future record.
        from application_state.agent_conversation import native_build_work_view
        from application_state.agent_conversation.native_execution import NATIVE_WRITER_TYPES

        execution = run.turn.graph_context_execution
        authorization, = [event for event in execution.events if type(event) in NATIVE_WRITER_TYPES]
        receipt, _, work = contexts[-1]
        raw = run.writer.calls[-1].content.decode()
        native_writer.verify_input_records(receipt, execution, authorization, raw, **work, retained_build_proof=True)
        interrupted_prefix = type(execution).model_validate_json(execution.model_copy(
            update={'events': execution.events[:authorization.sequence + 1]}).model_dump_json(by_alias=True))
        native_writer.verify_input_records(receipt, interrupted_prefix, authorization, raw, **work,
                                           retained_build_proof=True)

        with monkeypatch.context() as old_reader:
            old_reader.setattr(native_build_work_view, 'has_semantic_edit_target', lambda _frame: False)
            with pytest.raises(ValueError):
                native_writer.verify_input_records(receipt, execution, authorization, raw, **work, retained_build_proof=True)
            with pytest.raises(ValueError):
                native_writer.verify_input_records(receipt, interrupted_prefix, authorization, raw, **work,
                                                   retained_build_proof=True)
