"""World direct search must keep the actual query, scope and order."""
from hashlib import sha256
from types import SimpleNamespace as NS
from uuid import uuid4

import pytest
from application_state.agent_conversation import ranked_world as rw
from application_state.agent_conversation.native_corpus import body_input_partial, acquired_body_reads


def empty():
    return rw.RankedWorldPassageV1(event_id=uuid4(), sequence=2, rank=1, total=0,
        settlement_id=uuid4(), query_sha256=sha256(b"search").hexdigest(), incomplete=False,
        catalog=None, excerpt=None)


def test_empty_search_is_partial_and_has_no_evidence():
    execution = NS(events=[empty()])
    assert not acquired_body_reads(execution)
    assert body_input_partial(execution)
    assert rw.RankedWorldPassageV1.model_validate_json(empty().model_dump_json()).total == 0


@pytest.mark.parametrize('change', [dict(rank=2), dict(total=2), dict(query_sha256='a'*64), dict(settlement_id=uuid4())])
def test_unbound_batch(monkeypatch, change):
    event = empty()
    monkeypatch.setattr(rw, 'request', lambda e, offset: (NS(event_id=event.settlement_id), 'search'))
    execution = NS(events=[None, None, event])
    rw.validate(execution, 2)
    execution.events[-1] = event.model_copy(update=change)
    with pytest.raises(ValueError):
        rw.validate(execution, 2)


def test_no_access_after_world_change(monkeypatch):
    from apps.live_control_server.services import world_ranked
    turn = NS(graph_context_execution=NS(events=[]), world_id='w', user_text='message')
    monkeypatch.setattr(world_ranked, 'request', lambda *args: True)
    monkeypatch.setattr(world_ranked, 'lexical_session_cutoff', lambda *args: None)
    def append(*args, materialize):
        materialize("search", "other")
    adapter = NS(fence=NS(turn=turn, append=append), native_corpus_context=NS(authority='world'))
    with pytest.raises(PermissionError):
        world_ranked.search(adapter)
