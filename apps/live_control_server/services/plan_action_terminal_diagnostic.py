"""Read retained diagnostics under the historical action owner."""
from application_state.plan_action_dialogue.service import PlanActionDialogueService


def terminal_diagnostic(world_id, action_id):
    action = PlanActionDialogueService().read_prompt_action(world_id=world_id, action_id=action_id)
    diagnostic = getattr(action.consultation, "terminal_diagnostic", None)
    return {"schema": "dmb_plan_action_terminal_diagnostic_read_v1", "world_id": world_id,
            "action_id": str(action_id), "status": action.status,
            "diagnostic": None if diagnostic is None else diagnostic.model_dump(
                mode="json", exclude={"dispatch_fence"}),
            "availability": "unavailable" if diagnostic is None else diagnostic.availability}
