"""Exact prepared source ownership for the distinct pending Build protocol.

These are historical identity/binding checks. Actual current principal, claim,
selected read and public Core access checks remain with locked read admission.
"""
from contextlib import contextmanager
from contextvars import ContextVar

from . import types as ledger
from .build_source_free import effective_pending_source
from .native_context import BuildPendingContextReceiptV1


_guarded_build_turn = ContextVar("_guarded_build_turn", default=None)


@contextmanager
def _guarded_pending_native_prefix(turn):
    """Expose identity reuse only to closed verifiers of the guarded prefix."""
    token = _guarded_build_turn.set(turn)
    try:
        yield
    finally:
        _guarded_build_turn.reset(token)


def observed_build_source(receipt, execution):
    """Recover settled observation-based Build authority without new reads."""
    from .native_context import NativeBuildRequestQueryV1, SurfaceNativeContextReceiptV1
    from .native_execution import NativeBuildSourceSettledV1, validate_context_binding

    guarded = _guarded_build_turn.get()
    guarded_pair = (guarded is not None and receipt is guarded.graph_context_receipt
                    and execution is guarded.graph_context_execution)
    if type(receipt) is BuildPendingContextReceiptV1:
        if guarded_pair:
            from .build_source_free import _join_pending_source

            return _join_pending_source(receipt, execution)
        return effective_pending_source(receipt, execution)
    if (type(receipt) is not SurfaceNativeContextReceiptV1
            or type(receipt.native_query) is not NativeBuildRequestQueryV1):
        raise ValueError('Observed Build source requires its actual Build receipt')
    if not guarded_pair:
        execution = validate_context_binding(receipt, execution)
    settlement = next((event for event in execution.events if type(event) is NativeBuildSourceSettledV1), None)
    return (settlement.source_authority, settlement.native_query) if settlement is not None else None


def prepared_pending_source(receipt, execution):
    source = observed_build_source(receipt, execution)
    if source is None:
        raise ValueError('Pending observation has no admitted native source settlement')
    return source


def pending_native_source_owner(turn):
    """Reconstruct actual stored work before returning its prepared source owner."""
    from .native_execution import uses_build_source_observation

    if (type(turn) is not ledger.Turn or turn.status != 'running'
            or not uses_build_source_observation(turn.graph_context_execution)):
        raise ValueError('Pending native retrieval requires its actual running Build owner')
    current = turn if turn is _guarded_build_turn.get() else ledger.Turn.model_validate_json(
        turn.model_dump_json(by_alias=True))
    receipt, execution = current.graph_context_receipt, current.graph_context_execution
    with _guarded_pending_native_prefix(current):
        source = prepared_pending_source(receipt, execution)
    return receipt, execution, source


def pending_native_owner(turn):
    receipt, execution, _ = pending_native_source_owner(turn)
    return receipt, execution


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
        return prepared_pending_source(receipt, execution)[0]
    from .native_plan_graph_need import effective_plan_source_authority
    return effective_plan_source_authority(receipt, execution.events)


def pending_citation_identity(receipt):
    """Citation identity only; included-read/settlement owners prove evidence.

    This tuple grants no IO and is not a substitute query/source authority.
    Pending execution binding independently requires actual settlement at these
    original captured pins before native Graph supports can reach a writer.
    """
    from .native_context import BuildPendingContextReceiptV1
    if type(receipt) is not BuildPendingContextReceiptV1:
        raise ValueError('Pending citation identity requires its actual receipt')
    observed = receipt.source_observation
    if observed.binding is None or observed.requested_or_observed_revision is None:
        raise ValueError('Pending native citation has no captured source identity')
    return observed.managed_world_id, observed.binding.native_world_id, observed.requested_or_observed_revision
