"""Bind a World query to its actual opening or receipted first tool call."""
from hashlib import sha256
from uuid import uuid5

from .native_corpus import NativeCorpusAuthorityV1, RankedWorldPassageV1
from .native_play_source_settlement import NativePlaySourceSettledV1, NativePlaySourceStartedV1


def request(execution, offset):
    if execution.policy.action.surface_id != 'world' or offset < 2:
        return None
    events = execution.events
    settled = events[offset - 1]
    if type(settled) is not NativePlaySourceSettledV1 or not isinstance(settled.authority, NativeCorpusAuthorityV1):
        return None
    start = next((e for e in events[:offset] if type(e) is NativePlaySourceStartedV1), None)
    if start is None:
        return None
    opening = next((e for e in events[:start.sequence] if e.event_id == start.intent_event_id), None)
    from .native_retrieval import NativeRetrievalSelectedV1
    if not isinstance(opening, NativeRetrievalSelectedV1):
        return None
    if (settled.started_event_id != start.event_id or opening.world_action or opening.core_focus
            or opening.revision_response or opening.saved_origin or opening.draft_origin
            or execution.policy.action.intent.reference_kinds):
        return None
    if start.first_read:
        from .first_read import witness
        if witness(execution) != start.first_read:
            raise ValueError('World research changed the writer call')
        query = start.first_read.detail
    elif opening.operation == 'discover_more' and opening.selected_read == 'read_source':
        target = opening.evidence_target
        query = ('\n'.join(filter(None, (target.document_title, target.subject, target.question)))
                 if target else execution.policy.action.intent.message)
    else:
        return None
    return settled, query


def validate(execution, offset):
    binding = request(execution, offset)
    if binding is None:
        raise ValueError('No authorized ranked World request')
    settled, query = binding
    events = execution.events
    first = events[offset]
    count = max(1, first.total)
    group = events[offset:offset+count]
    if len(group) != count:
        raise ValueError('Incomplete ranked result')
    seen = set()
    for rank, event in enumerate(group, 1):
        if (type(event) is not RankedWorldPassageV1 or event.rank != rank or event.total != first.total
                or event.incomplete != first.incomplete or event.settlement_id != settled.event_id or event.query_sha256 != sha256(query.encode()).hexdigest()):
            raise ValueError('Ranked World result changed its search or order')
        if event.catalog:
            key = event.catalog.source.evidence_ref_id
            if key in seen or event.catalog.authority != settled.authority:
                raise ValueError('Repeated or foreign Core result')
            seen.add(key)


def produce(turn, *, event_id, materialize):
    from .native_reads import _owner
    _, execution = _owner(turn, require_source=True)
    offset = len(execution.events)
    binding = request(execution, offset)
    if binding is None:
        raise ValueError("World search requires the locked request")
    settled, query = binding
    hits, incomplete = materialize(query, settled.authority.model_copy(deep=True))
    return tuple(RankedWorldPassageV1(
        event_id=event_id if i == 0 else uuid5(event_id, str(i)), sequence=offset+i,
        settlement_id=settled.event_id, query_sha256=sha256(query.encode()).hexdigest(),
        rank=i+1, total=len(hits), incomplete=incomplete, catalog=catalog, excerpt=excerpt)
        for i,(catalog,excerpt) in enumerate(hits or ((None,None),)))
