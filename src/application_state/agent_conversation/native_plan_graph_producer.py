"""Plan Graph-need producer helpers; no operation here grants append authority."""
from hashlib import sha256

from generationengine.types import DecisionResult

from .native_plan_graph_need import NativePlanGraphNeedInputV1, NativePlanGraphNeedObservedV1, decode_graph_and_sources
from .native_retrieval import NativePlanGraphNeedAuthorizedV1


def observed_from_sdk_result(context, execution, *, event_id, result):
    """Construct an observation only from a typed SDK result and admitted prefix.

    The transaction owner must call this from its trusted SDK callback; this
    function cannot establish that an arbitrary caller supplied the SDK result.
    """
    from .native_execution import validate_context_binding

    if type(result) is not DecisionResult:
        raise ValueError('Plan Graph-need observation requires its typed SDK result')
    validate_context_binding(context, execution)
    auths = [event for event in execution.events if type(event) is NativePlanGraphNeedAuthorizedV1]
    if len(auths) != 1 or any(type(event) is NativePlanGraphNeedObservedV1 for event in execution.events):
        raise ValueError('Plan Graph-need observation requires one unresolved authorization')
    auth = auths[0]
    parent = NativePlanGraphNeedInputV1.model_validate_json(auth.parent_json)
    choice, kept_seed_aliases = decode_graph_and_sources(parent, result, expected_model=auth.model)
    raw = result.model_dump_json()
    observed = NativePlanGraphNeedObservedV1(event_id=event_id, sequence=len(execution.events),
        controller_attempt_id=auth.provider_attempt_id, decision_request_id=auth.decision_request_id,
        context_receipt_sha256=execution.context_receipt_sha256,
        execution_policy_sha256=execution.execution_policy_sha256, parent=parent,
        envelope_sha256=auth.envelope_sha256, result_json=raw,
        result_sha256=sha256(raw.encode('utf-8')).hexdigest(), choice=choice, kept_seed_aliases=kept_seed_aliases)
    prospective = execution.model_copy(update={'events': [*execution.events, observed]})
    validate_context_binding(context, prospective)
    return observed


def clarification_terminal(context, execution, *, event_id):
    """Derive the fixed host question from the one retained uncertain decision."""
    from . import types as t
    from .native_execution import _join_turn_fields, validate_context_binding
    from .native_plan_graph_need import (
        GRAPH_NEED_CLARIFICATION_QUESTION, NativePlanGraphClarificationCompletionV1,
        NativePlanGraphClarificationEventV1,
    )

    validate_context_binding(context, execution)
    observations = [event for event in execution.events if type(event) is NativePlanGraphNeedObservedV1]
    if len(observations) != 1 or observations[0].choice != 'uncertain':
        raise ValueError('Graph clarification requires one retained uncertain decision')
    completion = NativePlanGraphClarificationCompletionV1(
        context_receipt_sha256=context.context_receipt_sha256, observation_event_id=observations[0].event_id)
    event = NativePlanGraphClarificationEventV1(event_id=event_id, sequence=len(execution.events),
        observation_event_id=observations[0].event_id, completion_sha256=t.canonical_sha256(completion))
    prospective = execution.model_copy(update={'events': [*execution.events, event]})
    validate_context_binding(context, prospective)
    _join_turn_fields(context, prospective, completion, GRAPH_NEED_CLARIFICATION_QUESTION)
    return completion, prospective


def validate_prepared_authorization(context, execution, authorization, raw):
    """Prove a pending Graph decision's exact SDK wire before any dispatch."""
    from . import types as t
    from .native_execution import validate_context_binding
    from .native_context import NativePlayGraphQueryPendingV1
    from .native_plan_graph_need import validate_graph_need_intent_prefix, validate_wire
    from .native_writer import json_container_count
    from .plan_authoring import strict_json

    if type(authorization) is not NativePlanGraphNeedAuthorizedV1 or type(raw) is not bytes:
        raise ValueError('Graph-need authorization requires its exact typed authorization and prepared bytes')
    validate_context_binding(context, execution)
    if type(context.native_query) is not NativePlayGraphQueryPendingV1:
        validate_graph_need_intent_prefix(execution, execution.events)
    if authorization.sequence != len(execution.events):
        raise ValueError('Graph-need authorization sequence is stale')
    parent = NativePlanGraphNeedInputV1.model_validate_json(authorization.parent_json)
    validate_wire(parent, raw, expected_model=authorization.model)
    expected_tokens = len(raw) + 64 * (1 + json_container_count(strict_json(raw.decode('utf-8'))))
    if (authorization.envelope_sha256 != sha256(raw).hexdigest()
            or authorization.input_accounting_kind != 'conservative_upper_bound'
            or authorization.input_estimator != context.assembled_input.tokenizer_name
            or authorization.input_tokens != expected_tokens):
        raise ValueError('Graph-need authorization differs from its exact prepared wire accounting')
    t.validate_provider_envelope_accounting(context.assembled_input, execution, authorization)
    prospective = execution.model_copy(update={'events': [*execution.events, authorization]})
    validate_context_binding(context, prospective)
    return prospective


def settle_ranked_source_capture(events, *, event_id, capture, passages):
    from .native_corpus import NativeCorpusCapture, rank_passage_extents, verify_ranked_passages
    from .native_plan_graph_need import NativePlanSeedReadAuthorizedV1, NativePlanSeedReadSettledV1

    grant = events[-1] if events else None
    if (type(grant) is not NativePlanSeedReadAuthorizedV1 or type(capture) is not NativeCorpusCapture
            or grant.authority != capture.authority):
        raise ValueError('Pre-Graph source settlement requires its exact open grant and authority')
    sources = verify_ranked_passages(capture, passages)
    catalogs, extents = rank_passage_extents(capture, passages, sources)
    return NativePlanSeedReadSettledV1(event_id=event_id, sequence=len(events),
        authorization_event_id=grant.event_id, passages=passages, catalogs=catalogs, extents=extents)


def query_transition(context, execution, *, action, event_id, query=None, reason=None, source_authority=None,
                     seed_capture=None, ranked_passages=()):
    """Derive a single query transition from its already retained predecessor."""
    from . import types as t
    from .native_context import NativePlanGraphQueryPendingV1, NativePlayGraphQueryPendingV1
    from .native_execution import validate_context_binding
    from .native_play_pending import play_source_intent
    from .native_plan_graph_need import (
        NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryStartedV1,
        NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1, NativePlanGraphQueryFailedV1,
        NativePlanSeedReadAuthorizedV1, validate_graph_need_intent_prefix,
    )
    from .native_corpus import NativeCorpusAuthorityV1

    validate_context_binding(context, execution)
    play = type(context.native_query) is NativePlayGraphQueryPendingV1
    if not play and type(context.native_query) is not NativePlanGraphQueryPendingV1:
        raise ValueError('Graph transition requires a pending query owned by the selected action')
    events = execution.events
    needs = [e for e in events if type(e) is NativePlanGraphNeedObservedV1]
    grants = [e for e in events if type(e) is NativePlanGraphQueryAuthorizedV1]
    starts = [e for e in events if type(e) is NativePlanGraphQueryStartedV1]
    sequence = len(events)
    pending_sha = t.canonical_sha256(context.native_query)
    common = dict(event_id=event_id, sequence=sequence)
    if source_authority is not None and action not in {'close', 'settle', 'authorize_seed_read'}:
        raise ValueError('Only source authorization and Graph outcomes can record source authority')
    if (seed_capture is not None or ranked_passages) and action != 'settle_seed_read':
        raise ValueError('Ranked source material requires its exact source settlement')
    if action == 'authorize_seed_read' and type(source_authority) is NativeCorpusAuthorityV1:
        opening = play_source_intent(events) if play else validate_graph_need_intent_prefix(execution, events)
        if opening is None or query is not None or reason is not None:
            raise ValueError('Pre-Graph source acquisition requires its settled intent')
        event = NativePlanSeedReadAuthorizedV1(**common, intent_event_id=opening.event_id,
            pending_query_sha256=pending_sha, authority=source_authority)
    elif action == 'settle_seed_read' and query is None and reason is None:
        event = settle_ranked_source_capture(events, event_id=event_id, capture=seed_capture, passages=ranked_passages)
    elif action == 'authorize' and len(needs) == 1 and query is None and reason is None:
        event = NativePlanGraphQueryAuthorizedV1(**common, need_event_id=needs[0].event_id,
            pending_query_sha256=pending_sha)
    elif action == 'close' and len(needs) == 1 and query is None and reason is None:
        event = NativePlanGraphQueryClosedV1(**common, need_event_id=needs[0].event_id,
            pending_query_sha256=pending_sha, source_authority=source_authority)
    elif action == 'start' and len(grants) == 1 and query is None and reason is None:
        event = NativePlanGraphQueryStartedV1(**common, authorization_event_id=grants[0].event_id)
    elif action == 'settle' and len(starts) == 1 and query is not None and reason is None:
        event = NativePlanGraphQuerySettledV1(**common, started_event_id=starts[0].event_id,
            query=query, source_authority=source_authority)
    elif action == 'fail' and len(starts) == 1 and query is None and reason is not None:
        event = NativePlanGraphQueryFailedV1(**common, started_event_id=starts[0].event_id, reason=reason)
    else:
        raise ValueError('Graph transition requires its exact retained predecessor and typed result')
    prospective = execution.model_copy(update={'events': [*events, event]})
    return event, validate_context_binding(context, prospective)


def safe_reclaimable_graph_need_prefix(turn):
    """Allow only an acknowledged pre-opening Plan prefix to cross claim expiry."""
    from . import types as t
    from .build_related_pages import PlanPageCatalogObservedV1
    from .native_context import NativePlanGraphQueryPendingV1, SurfaceNativeContextReceiptV1
    from .native_execution import SurfaceNativeExecutionV1, validate_context_binding
    from .native_plan_graph_need import (
        NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryStartedV1,
        NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1,
        NativePlanSeedReadAuthorizedV1, NativePlanSeedReadSettledV1, validate_graph_need_intent_prefix,
    )
    from .native_retrieval import NativePlanAuthorScopeAuthorizedV1

    receipt, execution = turn.graph_context_receipt, turn.graph_context_execution
    unavailable_before_start = (turn.status == 'interrupted'
        and turn.failure_code == 'native_graph_query_unavailable')
    if ((turn.status != 'running' and not unavailable_before_start)
            or type(receipt) is not SurfaceNativeContextReceiptV1
            or type(receipt.native_query) is not NativePlanGraphQueryPendingV1
            or type(execution) is not SurfaceNativeExecutionV1):
        return False
    allowed = (NativePlanGraphNeedAuthorizedV1, t.ProviderOutcomeEventV1, NativePlanGraphNeedObservedV1,
        NativePlanGraphQueryAuthorizedV1, NativePlanGraphQueryStartedV1,
        NativePlanGraphQueryClosedV1, NativePlanGraphQuerySettledV1, PlanPageCatalogObservedV1,
        NativePlanSeedReadAuthorizedV1, NativePlanSeedReadSettledV1)
    events = execution.events
    try:
        validate_context_binding(receipt, execution)
        if events and type(events[0]) is NativePlanAuthorScopeAuthorizedV1 and events[0].intent_opening:
            if len(events) < 4:
                return False
            validate_graph_need_intent_prefix(execution, events[:4], require_source_use=False, allow_clarify=True)
            events = events[4:]
            if (not events or (len(events) == 1 and type(events[0]) is PlanPageCatalogObservedV1)
                    or type(events[-1]) is NativePlanSeedReadSettledV1):
                return not unavailable_before_start
    except (ValueError, TypeError, KeyError, AttributeError):
        return False
    if any(type(event) not in allowed for event in events):
        return False
    auths = [event for event in events if isinstance(event, t.ProviderAttemptAuthorizedEventV1)]
    observed = [event for event in events if type(event) is NativePlanGraphNeedObservedV1]
    starts = [event for event in events if type(event) is NativePlanGraphQueryStartedV1]
    settled = [event for event in events if type(event) is NativePlanGraphQuerySettledV1]
    if (len(auths) != 1 or type(auths[0]) is not NativePlanGraphNeedAuthorizedV1
            or len(observed) != 1 or observed[0].choice not in {'no_graph', 'require_graph', 'uncertain'}
            or bool(starts) != bool(settled)):
        return False
    # Only the fully acknowledged decision itself may precede a recovered
    # host clarification. Never repeat a started acquisition or later work.
    if observed[0].choice == 'uncertain' and events[-1] is not observed[0]:
        return False
    if unavailable_before_start:
        return (observed[0].choice == 'require_graph' and not starts
                and type(events[-1]) in (NativePlanGraphNeedObservedV1, NativePlanGraphQueryAuthorizedV1))
    return True
