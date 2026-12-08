"""Observations for ordinary source and Graph preparation checks."""

from collections import Counter

import pytest


@pytest.fixture
def shared_preparation_work(monkeypatch):
    from application_state.agent_conversation.types import Turn
    from apps.live_control_server.services import plan_source_turn

    prepare = plan_source_turn.prepare_source_and_graph
    publish = plan_source_turn.publish_prepared_source_and_graph
    copy_turn = Turn.__deepcopy__
    preparations, handoffs = [], []
    copies = 0

    def prepare_once(*args, **kwargs):
        result = prepare(*args, **kwargs)
        preparations.append(result)
        return result

    def publish_once(adapter, *, context, query, source, authority):
        pinned_context, pinned_query, pinned_source, pinned_authority = preparations[-1]
        assert (context, query, source, authority) == (pinned_context, pinned_query, pinned_source, pinned_authority)
        result = publish(adapter, context=context, query=query, source=source, authority=authority)
        handoffs.append(adapter.trace)
        return result

    def copied(turn, *args, **kwargs):
        nonlocal copies
        if not handoffs:
            copies += 1
        return copy_turn(turn, *args, **kwargs)

    monkeypatch.setattr(plan_source_turn, 'prepare_source_and_graph', prepare_once)
    monkeypatch.setattr(plan_source_turn, 'publish_prepared_source_and_graph', publish_once)
    monkeypatch.setattr(Turn, '__deepcopy__', copied)

    def verify(scope):
        trace, = handoffs
        assert len(preparations) == 1
        assert copies == 0
        prepared, = [row for row in trace.spans if row['name'] == 'shared_source_graph_preparation']
        assert prepared['status'] == 'ok'
        operations = trace._app_storage
        start, = [i for i, row in enumerate(operations) if row['operation'] == 'durable_turn_claim']
        stop = max(i for i, row in enumerate(operations) if row['operation'] == scope)
        bounded = operations[start:stop + 1]
        counts = Counter()
        for row in bounded:
            assert not row['failed']
            counts.update({name: value['count'] for name, value in row['metrics'].items()})
        elapsed_ms = bounded[-1]['end_offset_ms'] - bounded[0]['start_offset_ms']
        print(f'Claim through preparation settlement: {elapsed_ms:.1f} ms, '
              f'{counts["turn_decode_validation"]} decode, {copies} copies, '
              f'{counts["sql_select"]} SELECT tags, {counts["commit"]} commits')
        assert counts['turn_decode_validation'] == 1, [
            (row['operation'], row['metrics']['turn_decode_validation']['count'])
            for row in bounded if 'turn_decode_validation' in row['metrics']
        ]

    return verify
