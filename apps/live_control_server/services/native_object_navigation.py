"""Project native Graph object offers and observations across Buddy surfaces."""

from contextlib import nullcontext

def object_read_state(execution):
    from application_state.agent_conversation.native_plan_statements import NativePlanStatementReadAuthorizedV1, NativePlanStatementReadObservedV1
    from application_state.agent_conversation.native_plan_assertions import NativePlanAssertionReadAuthorizedV1, NativePlanAssertionReadObservedV1
    result = {}
    for family, grant_type, observed_type, field in (
            ('statement', NativePlanStatementReadAuthorizedV1, NativePlanStatementReadObservedV1, 'statement_ids'),
            ('assertion', NativePlanAssertionReadAuthorizedV1, NativePlanAssertionReadObservedV1, 'assertion_ids')):
        grants = [e for e in execution.events if isinstance(e, grant_type)]
        observed = {e.authorization_event_id: e for e in execution.events if isinstance(e, observed_type)}
        attempted = {identity for e in grants for identity in getattr(e, field)}
        opened = {r.support.statement_id if family == 'statement' else r.assertion.assertion_id
                  for e in observed.values() for r in e.reads}
        result[family] = grants, observed, attempted, opened
    return result


def object_candidate_partition(catalog, *, statement_attempts, assertion_attempts, opened=()):
    """Offer or describe native objects from the same frozen catalog and read state."""
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate

    opened = set(opened)
    offered, examined = [], []
    for unit in catalog.units:
        if not unit.statement_ids and not unit.assertion_ids:
            continue
        remaining = (set(unit.statement_ids) - statement_attempts
                     or set(unit.assertion_ids) - assertion_attempts)
        if not remaining:
            keys = {(False, identity) for identity in unit.statement_ids}
            keys.update((True, identity) for identity in unit.assertion_ids)
            status = 'opened' if keys <= opened else 'partial' if keys & opened else 'unavailable'
            kind = f'Previously selected native object: {status}; not an answer-sufficiency verdict'
        else:
            kind = 'Native Graph object; open its complete admitted statement and assertion support'
        (offered if remaining else examined).append(
            RetrievalCandidate(handle=unit.handle, label=unit.label, kind=kind))
    return tuple(offered), tuple(examined)

def read_selected_objects(adapter, query, catalog, selection):
    """Apply selected Graph support through the surface's existing claim fence."""
    from application_state.agent_conversation.native_execution import uses_build_source_observation

    execution = adapter._broker_execution()
    resumable = uses_build_source_observation(execution)
    work = []
    for family, (grants, observed, attempted, _) in object_read_state(execution).items():
        pending = [grant for grant in grants if grant.event_id not in observed]
        if pending and (not resumable or any(
                grant.provider_attempt_id != selection.controller_attempt_id for grant in pending)):
            raise ValueError('Native Graph read has an unresolved result from an ineligible attempt')
        ids = catalog.record_ids(selection.selected_handles, assertion=family == 'assertion', attempted=attempted)
        if pending or ids:
            work.append((family, pending, ids))
    if not work:
        return ()

    results = []
    batch_session = getattr(adapter.fence, "build_source_batch_session", nullcontext)
    with batch_session() if resumable else nullcontext():
        for family, pending, ids in work:
            if ids:
                pending.append(authorize_graph_read(adapter, family, ids))
            for grant in pending:
                unavailable = observe_graph_read(adapter, query, family, grant)
                record_ids = grant.statement_ids if family == 'statement' else grant.assertion_ids
                results.append((family, record_ids, unavailable))
    if resumable:
        adapter.turn = adapter.fence.turn
    return tuple(results)


def authorize_graph_read(adapter, record_kind, identities):
    """Commit a selected Graph grant before any Core read can run."""
    from uuid import uuid4
    from application_state.agent_conversation.native_execution import uses_build_source_observation
    from .agent_turn_service import _require_fresh_execution_append

    event_id = uuid4()
    fields = dict(record_kind=record_kind, record_ids=tuple(identities))
    if uses_build_source_observation(adapter.fence.turn.graph_context_execution):
        fields.update(event_id=event_id, authorize_current_access=adapter.pending_build_access)
        method = "authorize_pending_native_read"
        export = getattr(adapter.fence, "commit_session_source_events", None)
        committed = export(method, **fields) if export is not None else None
        if committed is not None:
            grant, = committed
            return grant
        result = adapter.fence.commit(method, **fields)
    else:
        result = adapter.fence.append("authorize_native_read", "event_id", event_id, **fields)
    adapter.turn = _require_fresh_execution_append(result)
    return next(event for event in adapter.fence.turn.graph_context_execution.events if event.event_id == event_id)


def observe_graph_read(adapter, query, record_kind, grant):
    """Materialize the exact granted records and commit the observation separately."""
    from uuid import uuid4
    from application_state.agent_conversation.native_execution import uses_build_source_observation
    from .agent_turn_service import _require_fresh_execution_append
    from .native_graph_reads import read_selected
    from .native_retrieval_activity import observe_native_retrieval

    context = adapter.native_query_context
    if context is None or context.query != query:
        raise ValueError("Native Graph reads require the original public query context")

    event_id = uuid4()
    target = f"native-{record_kind}-read:{grant.event_id}"
    observe_native_retrieval(adapter, record_kind + "_read", target)
    reads, unavailable = read_selected(context, grant, context.principal)
    fields = dict(authorization_event_id=grant.event_id, reads=reads, unavailable_ids=unavailable)
    if uses_build_source_observation(adapter.fence.turn.graph_context_execution):
        fields.update(event_id=event_id, authorize_current_access=adapter.pending_build_access)
        method = "observe_pending_native_read"
        export = getattr(adapter.fence, "commit_session_source_events", None)
        committed = export(method, **fields) if export is not None else None
        if committed is not None:
            observed, = committed
            unavailable = observed.status != "complete"
            observe_native_retrieval(adapter, record_kind + "_read", target, completed=True, unavailable=unavailable)
            return unavailable
        result = adapter.fence.commit(method, **fields)
    else:
        result = adapter.fence.append("observe_native_read", "event_id", event_id, **fields)
    adapter.turn = _require_fresh_execution_append(result)
    observed = next(event for event in adapter.fence.turn.graph_context_execution.events if event.event_id == event_id)
    unavailable = observed.status != "complete"
    observe_native_retrieval(adapter, record_kind + "_read", target, completed=True, unavailable=unavailable)
    return unavailable
