"""Read back a committed change using the acknowledged reply decision alone."""
from uuid import uuid4

from .revision_objective import CompletedRevision


ALREADY_SAVED = "That revision was already saved. I made no further changes."


def recalled(event) -> CompletedRevision | None:
    decision = getattr(event, "revision_response", None)
    if decision is not None and decision.relation == "repeat":
        return decision.objective.completed
    return None


def completion_for(context, execution, opening):
    from .build_draft_answer import DraftDiscussionV1
    from .native_completion import SurfaceNativeCompletionV1

    if not recalled(opening):
        raise ValueError("Only a repeated acceptance can recall a saved passage")
    return SurfaceNativeCompletionV1(
        surface_id=execution.policy.action.intent.surface_id, context_receipt_sha256=context.context_receipt_sha256,
        producing_provider_attempt_id=opening.controller_attempt_id, answer_context_status="discussion",
        answer_segments=[DraftDiscussionV1(kind="discussion", text=ALREADY_SAVED)], collaboration=None,
        saved_source_citations=[], native_body_citations=[], native_clause_citations=[], native_assertion_citations=[],
    )


def validate_binding(execution, binding):
    from . import types as t
    from .native_retrieval import native_selection_types

    events = execution.events
    opening = events[-2] if len(events) >= 2 else None
    from .native_plan_opening import NativePlanAuthorScopeObservedV1, anchored_discussion
    surface = execution.policy.action.surface_id
    if surface == "plan" and (opening is None or anchored_discussion(execution, before_sequence=binding.sequence) != opening):
        raise ValueError("Prep recall requires its acknowledged source-free opening")
    expected = {"build": (t.BuildOpeningIntentSelectedV1,), "world": native_selection_types(),
                "plan": (NativePlanAuthorScopeObservedV1,)}.get(surface, ())
    if (type(binding) is not t.CompletionBindingEventV1 or events[-1] != binding
            or type(opening) not in expected or not binding.revision_replay
            or recalled(opening) != binding.revision_replay
            or binding.provider_attempt_id != opening.controller_attempt_id
            or binding.revision_receipt or binding.claim_graph_event_ids
            or getattr(opening, "revision_destination", None) is not None
            or getattr(opening, "requested_work", "discuss") != "discuss"):
        raise ValueError("Repeated acceptance differs from its acknowledged decision")
    return opening


def bind(turn):
    from . import types as t

    execution = turn.graph_context_execution
    opening = execution.events[-1]
    completion = completion_for(turn.graph_context_receipt, execution, opening)
    binding = t.CompletionBindingEventV1(kind="completion_binding", event_id=uuid4(),
        sequence=len(execution.events), provider_attempt_id=opening.controller_attempt_id,
        completion_sha256=t.canonical_sha256(completion), claim_graph_event_ids={}, revision_replay=recalled(opening))
    execution = execution.model_copy(update={"events": [*execution.events, binding]})
    validate_binding(execution, binding)
    return execution, completion


def prep_clarification(execution):
    """Only a tied or unclear reply to a saved revision may ask without a Plan excerpt."""
    from .native_plan_opening import anchored_discussion

    if execution is None or execution.policy.action.surface_id != "plan":
        return False
    decision = getattr(anchored_discussion(execution), "revision_response", None)
    return bool(decision and decision.objective.completed and decision.relation == "unclear")
