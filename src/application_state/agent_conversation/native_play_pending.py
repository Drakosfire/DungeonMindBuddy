"""Play's admission gates for the shared ranked Graph decision."""


def play_source_intent(events):
    from .native_retrieval import NativePlayIntentSelectedV1

    return next((event for event in events if type(event) is NativePlayIntentSelectedV1
                 and event.requested_work == "read_source" and event.operation == "discover_more"), None)


def validate_pending_play_opening(context, execution):
    from .authored_graph_references import native_references
    from .native_execution import NativePlayActionV1
    from .native_retrieval import NativePlayIntentSelectedV1
    from .native_play_opening import play_opening_menu

    query, action = context.native_query, execution.policy.action
    if (type(action) is not NativePlayActionV1 or query.question != action.intent.message
            or action.intent.graph_request.revision_pin not in (None, query.authority.revision_id)
            or native_references(execution)):
        raise ValueError("Pending Play query differs from its ordinary source request")
    intent = next((event for event in execution.events if type(event) is NativePlayIntentSelectedV1), None)
    if intent is not None and (
        intent.requested_work not in play_opening_menu(hybrid=True)
        or intent.operation != ("discover_more" if intent.requested_work in {"read_source", "read_rules"} else "finish_retrieval")
        or intent.selected_handles
    ):
        raise ValueError("Pending Play requires its exact opening action and operation")
    return intent
