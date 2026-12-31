"""Project the excerpt the user deliberately attached to a World question."""

def selected_passage(turn):
    from .native_execution import NativeWorldActionV1

    actual = getattr(getattr(turn, "base_projection", None), "turn", turn)
    execution = getattr(actual, "graph_context_execution", None)
    action = getattr(getattr(execution, "policy", None), "action", None)
    if isinstance(action, NativeWorldActionV1):
        working_text = action.intent.working_text
        if working_text and working_text.chat_about_selection:
            return {"title": working_text.title, "text": working_text.selection}
    return None
