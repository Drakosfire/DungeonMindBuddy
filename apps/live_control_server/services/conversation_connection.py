"""Select the hosted idle session for one synchronous conversation boundary."""
from fastapi import Request

from application_state.agent_conversation.service import reuse_turn_connection


def turn_connection(request: Request, *, history=False):
    app = request.scope.get("app") if isinstance(request, Request) else getattr(request, "app", None)
    slot = "idle_history_connection" if history else "idle_turn_connection"
    return reuse_turn_connection(idle=getattr(getattr(app, "state", None), slot, None))
