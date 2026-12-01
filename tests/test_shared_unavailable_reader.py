"""Reader-only compatibility for real synthetic shared-producer turn records."""
import json
from copy import deepcopy
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg.types.json import Jsonb

from application_state.agent_conversation.service import AgentConversationService
from application_state.agent_conversation.types import Turn

FIXTURES = Path(__file__).parent / 'fixtures'


@pytest.mark.parametrize('kind', ['identity', 'head'])
def test_shared_unavailable_turn_reads_from_postgres(application_state_dsn, kind):
    data = json.loads((FIXTURES / f'shared_unavailable_{kind}_turn.json').read_text())
    original = Turn.model_validate_json(json.dumps(data))
    provenance = data['provenance']
    with psycopg.connect(application_state_dsn) as conn:
        conn.execute('''INSERT INTO agent.conversation
            (conversation_id,world_id,status,revision,next_turn_sequence,created_at,updated_at)
            VALUES (%s,%s,'active',1,2,%s,%s)''',
            (data['conversation_id'], data['world_id'], data['accepted_at'], data['updated_at']))
        conn.execute('''INSERT INTO agent.turn
            (turn_id,conversation_id,world_id,idempotency_key,sequence,revision,status,request_fingerprint,
             idempotency_fingerprint,user_text,assistant_text,failure_code,surface_resolution,surface_id,
             surface_instance_id,submitted_intent_fingerprint_v1,submitted_intent_fingerprint_v2,
             graph_context_receipt,graph_context_execution,completion,attempt,claim_expires_at,
             accepted_at,completed_at,updated_at)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
            (data['turn_id'], data['conversation_id'], data['world_id'], data['idempotency_key'],
             data['sequence'], data['revision'], data['status'], '0' * 64, '1' * 64,
             data['user_text'], data['assistant_text'], data['failure_code'], provenance['surface_resolution'],
             provenance['surface_id'], provenance['surface_instance_id'], data['submitted_intent_fingerprint_v1'],
             data['submitted_intent_fingerprint_v2'], Jsonb(data['graph_context_receipt']),
             Jsonb(data['graph_context_execution']), Jsonb(data['completion']), data['attempt'],
             data['claim_expires_at'], data['accepted_at'], data['completed_at'], data['updated_at']))
        for role, rows in (('primary', [provenance['primary_work']]),
                           ('supporting', provenance['supporting_work']),
                           ('selected', [provenance['selected_object']])):
            for ordinal, ref in enumerate(rows):
                conn.execute('''INSERT INTO agent.turn_reference
                    (turn_id,reference_role,ordinal,resolution,kind,object_id,revision,content_sha256,
                     object_revision,work_revision_id,revision_n)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
                    (data['turn_id'], role, ordinal, ref['resolution'], ref['kind'], ref['object_id'],
                     ref['revision'], ref['content_sha256'], ref['object_revision'],
                     ref['work_revision_id'], ref['revision_n']))
        conn.commit()
    loaded = AgentConversationService().inspect_turn(world_id=data['world_id'], turn_id=original.turn_id)
    assert loaded == original
    assert loaded.graph_context_execution.model_dump(mode='json', by_alias=True) == data['graph_context_execution']
    assert loaded.graph_context_receipt.model_dump(mode='json', by_alias=True) == data['graph_context_receipt']
    assert loaded.completion == original.completion


@pytest.mark.parametrize('kind', ['identity', 'head'])
@pytest.mark.parametrize('forgery', ['work', 'receipt', 'repeated', 'late_acquisition', 'scope'])
def test_shared_unavailable_reader_rejects_forged_history(kind, forgery):
    data = json.loads((FIXTURES / f'shared_unavailable_{kind}_turn.json').read_text())
    execution = data['graph_context_execution']
    events = execution['events']
    index = next(i for i, event in enumerate(events) if event['kind'] == 'native_build_source_unavailable_v1')
    if forgery == 'work':
        events[index]['work_event_id'] = str(uuid4())
    elif forgery == 'receipt':
        events[index]['pending_context_receipt_sha256'] = '0' * 64
    elif forgery in {'repeated', 'late_acquisition'}:
        source = (events[index] if forgery == 'repeated' else next(
            event for event in events if event['kind'] == 'build_app_page_catalog_observed_v1'))
        duplicate = deepcopy(source)
        duplicate['event_id'] = str(uuid4())
        duplicate['sequence'] = events[index]['sequence'] + 1
        execution['events'] = events[:index + 1] + [duplicate]
    else:
        work = next(event for event in events if event['kind'] == 'build_requested_work_resolved_v1')
        work['resolution']['source_scope'] = 'uncertain'
    with pytest.raises(ValueError):
        Turn.model_validate_json(json.dumps(data))


def test_unavailable_event_requires_deferred_source_receipt():
    from application_state.agent_conversation.build_source_free import (
        _join_build_source_observation, build_observations,
    )

    data = (FIXTURES / 'shared_unavailable_identity_turn.json').read_text()
    turn = Turn.model_validate_json(data)
    observed, captured = build_observations(turn.graph_context_receipt)
    wrong_opening = observed.model_copy(update={'resolution_pending': False})
    with pytest.raises(ValueError, match='requires its unresolved opening receipt'):
        _join_build_source_observation(turn.graph_context_receipt, turn.graph_context_execution,
                                       wrong_opening, captured)
