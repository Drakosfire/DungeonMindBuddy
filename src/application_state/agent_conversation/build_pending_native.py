"""Exact prepared source ownership for the distinct pending Build protocol.

These are historical identity/binding checks. Actual current principal, claim,
selected read and public Core access checks remain with locked read admission.
"""
from . import types as ledger
from .build_source_free import effective_pending_source
from .native_context import BuildPendingContextReceiptV1


def prepared_pending_source(receipt, execution):
    if type(receipt) is not BuildPendingContextReceiptV1:
        raise ValueError('Prepared pending source requires its actual Build receipt')
    source = effective_pending_source(receipt, execution)
    if source is None:
        raise ValueError('Pending observation has no admitted native source settlement')
    return source


def pending_native_owner(turn):
    """Validate the stored turn and return its already-joined source settlement."""
    from .native_execution import (
        BuildPendingExecutionV1, BuildPendingExecutionPolicyV1, NativeBuildActionV1, NativeBuildSourceSettledV1,
    )
    if (type(turn) is not ledger.Turn or turn.status != 'running'
            or type(turn.graph_context_receipt) is not BuildPendingContextReceiptV1
            or type(turn.graph_context_execution) is not BuildPendingExecutionV1
            or type(turn.graph_context_execution.policy) is not BuildPendingExecutionPolicyV1
            or type(turn.graph_context_execution.policy.action) is not NativeBuildActionV1):
        raise ValueError('Pending native retrieval requires its actual running Build owner')
    current = ledger.Turn.model_validate_json(turn.model_dump_json(by_alias=True))
    receipt, execution = current.graph_context_receipt, current.graph_context_execution
    # The Turn codec already joined the settlement to this receipt and query.
    settlement = next((event for event in execution.events if type(event) is NativeBuildSourceSettledV1), None)
    if settlement is None:
        raise ValueError('Pending observation has no admitted native source settlement')
    return receipt, execution, settlement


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
    from .native_plan_graph_need import effective_plan_source_authority
    return effective_plan_source_authority(receipt, execution.events)


def pending_citation_identity(receipt, execution):
    """Use the admitted query revision for pending Build citations."""
    _, query = prepared_pending_source(receipt, execution)
    authority = getattr(query, 'authority', None)
    if authority is None:
        raise ValueError('Pending native citation has no admitted source identity')
    return authority.managed_world_id, authority.native_world_id, authority.revision_id
