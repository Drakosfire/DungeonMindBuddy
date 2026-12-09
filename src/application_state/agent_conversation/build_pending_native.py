"""Exact prepared source ownership for the distinct pending Build protocol.

These are historical identity/binding checks. Actual current principal, claim,
selected read and public Core access checks remain with locked read admission.
"""
from . import types as ledger
from .build_source_free import effective_pending_source
from .native_context import BuildPendingContextReceiptV1


def observed_build_source(receipt, execution):
    """Recover settled observation-based Build authority without new reads."""
    from .native_context import NativeBuildRequestQueryV1, SurfaceNativeContextReceiptV1
    from .native_execution import NativeBuildSourceSettledV1, validate_context_binding

    if type(receipt) is BuildPendingContextReceiptV1:
        return effective_pending_source(receipt, execution)
    if (type(receipt) is not SurfaceNativeContextReceiptV1
            or type(receipt.native_query) is not NativeBuildRequestQueryV1):
        raise ValueError('Observed Build source requires its actual Build receipt')
    execution = validate_context_binding(receipt, execution)
    settlement = next((event for event in execution.events if type(event) is NativeBuildSourceSettledV1), None)
    return (settlement.source_authority, settlement.native_query) if settlement is not None else None


def prepared_pending_source(receipt, execution):
    if type(receipt) is not BuildPendingContextReceiptV1:
        raise ValueError('Prepared pending source requires its actual Build receipt')
    source = effective_pending_source(receipt, execution)
    if source is None:
        raise ValueError('Pending observation has no admitted native source settlement')
    return source


def pending_native_owner(turn, *, reuse_locked_turn=False, allow_saved_page_ballot=False):
    """Resolve the running owner. Core readers always require a source settlement."""
    from .native_execution import NativeBuildSourceSettledV1, uses_build_source_observation

    if (type(turn) is not ledger.Turn or turn.status != 'running'
            or not uses_build_source_observation(turn.graph_context_execution)):
        raise ValueError('Pending native retrieval requires its actual running Build owner')
    # The App caller can reuse its freshly decoded locked Turn when it has
    # kept the Turn private from callbacks.
    current = turn if reuse_locked_turn else ledger.Turn.model_validate_json(turn.model_dump_json(by_alias=True))
    receipt, execution = current.graph_context_receipt, current.graph_context_execution
    # The Turn codec already joined the settlement to this receipt and query.
    settlement = next((event for event in execution.events if type(event) is NativeBuildSourceSettledV1), None)
    from .build_source_free import shared_build_page_catalog

    if settlement is None and not (
            allow_saved_page_ballot and shared_build_page_catalog(execution.events) is not None):
        raise ValueError('Pending observation has no admitted native source settlement')
    return receipt, execution, settlement


def read_selection(turn):
    """Use the actual pending controller; preserve existing legacy delegates."""
    from .native_execution import uses_build_source_observation
    if uses_build_source_observation(turn.graph_context_execution):
        from .native_retrieval import current_selection
    else:
        from .plan_jev_decision import current_selection
    return current_selection(turn)


def read_source_authority(receipt, execution):
    """Resolve the prepared pending source; legacy owners keep their own fields."""
    from .native_execution import uses_build_source_observation
    if uses_build_source_observation(execution):
        source = observed_build_source(receipt, execution)
        if source is None:
            raise ValueError('Build acquisition has no admitted source settlement')
        return source[0]
    from .native_plan_graph_need import effective_plan_source_authority
    return effective_plan_source_authority(receipt, execution.events)
