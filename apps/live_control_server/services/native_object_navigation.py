"""Project native Graph object offers and observations across Buddy surfaces."""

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
