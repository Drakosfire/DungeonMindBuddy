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


def object_candidates(catalog, *, statement_attempts, assertion_attempts, examined=False, opened=()):
    """Offer or describe native objects from the same frozen catalog and read state."""
    from application_state.agent_conversation.jev_retrieval_contract import RetrievalCandidate

    opened = set(opened)
    candidates = []
    for unit in catalog.units:
        if not unit.statement_ids and not unit.assertion_ids:
            continue
        remaining = (set(unit.statement_ids) - statement_attempts
                     or set(unit.assertion_ids) - assertion_attempts)
        if bool(remaining) == examined:
            continue
        if examined:
            keys = {(False, identity) for identity in unit.statement_ids}
            keys.update((True, identity) for identity in unit.assertion_ids)
            status = 'opened' if keys <= opened else 'partial' if keys & opened else 'unavailable'
            kind = f'Previously selected native object: {status}; not an answer-sufficiency verdict'
        else:
            kind = 'Native Graph object; open its complete admitted statement and assertion support'
        candidates.append(RetrievalCandidate(handle=unit.handle, label=unit.label, kind=kind))
    return tuple(candidates)

def read_selected_objects(adapter, query, selected_handles, *, catalog=None, before_first_grant=None):
    """Acquire missing support, optionally reusing this pass's exact query projection."""
    from application_state.agent_conversation.native_plan_assertions import NativeGraphQueryV4, object_record_catalog

    if not isinstance(query, NativeGraphQueryV4):
        return ()
    measure = getattr(getattr(adapter, "trace", None), "measure_retrieval_interval", nullcontext)
    with measure("native_graph_read_state"):
        state = object_read_state(adapter._broker_execution())
        if any(grant.event_id not in observed for grants, observed, _, _ in state.values() for grant in grants):
            raise ValueError('Native Graph read has an unresolved result')
    if not any(handle.startswith("native-object:") for handle in selected_handles):
        return ()
    if catalog is None:
        with measure("native_graph_read_catalog"):
            catalog = object_record_catalog(query)
    results = []
    for family, (_, _, attempted, _) in state.items():
        with measure("native_graph_read_record_ids"):
            ids = catalog.record_ids(selected_handles, assertion=family == 'assertion', attempted=attempted)
        if ids:
            if before_first_grant is not None:
                before_first_grant()
                before_first_grant = None
            grant = authorize_graph_read(adapter, family, ids)
            results.append((family, ids, observe_graph_read(adapter, query, family, grant)))
    return tuple(results)


def authorize_graph_read(adapter, record_kind, identities):
    """Commit a selected Graph grant before any Core read can run."""
    from uuid import uuid4
    from application_state.agent_conversation.native_execution import uses_build_source_observation
    from .agent_turn_service import _require_fresh_execution_append

    trace = getattr(adapter, "trace", None)
    measure = getattr(trace, "measure_retrieval_interval", nullcontext)
    with measure("native_graph_read_grant_binding"):
        event_id = uuid4()
        fields = dict(record_kind=record_kind, record_ids=tuple(identities))
        pending_build = uses_build_source_observation(adapter.fence.turn.graph_context_execution)
    if pending_build:
        result = adapter.fence.commit("authorize_pending_native_read",
            event_id=event_id, authorize_current_access=adapter.pending_build_access, **fields)
    else:
        result = adapter.fence.append("authorize_native_read", "event_id", event_id, **fields)
    phase = getattr(trace, "phase", nullcontext)
    with phase("native_selected_graph_grant_lookup"):
        adapter.turn = _require_fresh_execution_append(result)
        return next(event for event in adapter.fence.turn.graph_context_execution.events if event.event_id == event_id)


def observe_graph_read(adapter, query, record_kind, grant):
    """Materialize the exact granted records and commit the observation separately."""
    from uuid import uuid4
    from application_state.agent_conversation.native_execution import uses_build_source_observation
    from .agent_turn_service import _require_fresh_execution_append
    from .native_graph_reads import read_selected
    from .native_retrieval_activity import observe_native_retrieval

    trace = getattr(adapter, "trace", None)
    phase = getattr(trace, "phase", nullcontext)
    with phase("native_selected_graph_read_preparation"):
        context = adapter.native_query_context
        if context is None or context.query != query:
            raise ValueError("Native Graph reads require the original public query context")
        event_id = uuid4()
        target = f"native-{record_kind}-read:{grant.event_id}"
    observe_native_retrieval(adapter, record_kind + "_read", target)
    reads, unavailable = read_selected(context, grant, context.principal,
        measure_work=getattr(trace, "phase", None), measure_detail=getattr(trace, "measure_host_work", nullcontext),
        reserve_transfer=getattr(adapter, 'reserve_recap_transfer', None))
    with phase("native_selected_graph_observation_preparation"):
        fields = dict(authorization_event_id=grant.event_id, reads=reads, unavailable_ids=unavailable)
        pending_build = uses_build_source_observation(adapter.fence.turn.graph_context_execution)
    if pending_build:
        result = adapter.fence.commit("observe_pending_native_read",
            event_id=event_id, authorize_current_access=adapter.pending_build_access, **fields)
    else:
        result = adapter.fence.append("observe_native_read", "event_id", event_id, **fields)
    adapter.turn = _require_fresh_execution_append(result)
    observed = next(event for event in adapter.fence.turn.graph_context_execution.events if event.event_id == event_id)
    unavailable = observed.status != "complete"
    observe_native_retrieval(adapter, record_kind + "_read", target, completed=True, unavailable=unavailable)
    return unavailable
