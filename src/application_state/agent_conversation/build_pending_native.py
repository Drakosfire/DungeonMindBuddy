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


def pending_native_owner(turn):
    """Reconstruct actual stored work before returning its prepared source owner."""
    from .native_execution import BuildPendingExecutionV1, BuildPendingExecutionPolicyV1, NativeBuildActionV1
    if (type(turn) is not ledger.Turn or turn.status != 'running'
            or type(turn.graph_context_receipt) is not BuildPendingContextReceiptV1
            or type(turn.graph_context_execution) is not BuildPendingExecutionV1
            or type(turn.graph_context_execution.policy) is not BuildPendingExecutionPolicyV1
            or type(turn.graph_context_execution.policy.action) is not NativeBuildActionV1):
        raise ValueError('Pending native retrieval requires its actual running Build owner')
    current = ledger.Turn.model_validate_json(turn.model_dump_json(by_alias=True))
    receipt, execution = current.graph_context_receipt, current.graph_context_execution
    prepared_pending_source(receipt, execution)
    return receipt, execution


def read_selection(turn):
    """Use the actual pending controller; preserve existing legacy delegates."""
    if type(turn.graph_context_receipt) is BuildPendingContextReceiptV1:
        from .native_retrieval import current_selection
    else:
        from .plan_jev_decision import current_selection
    return current_selection(turn)


def read_source_authority(receipt, execution):
    """Resolve the prepared pending source; legacy owners keep their own fields."""
    if type(receipt) is BuildPendingContextReceiptV1:
        return prepared_pending_source(receipt, execution)[0]
    return receipt.source_authority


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
