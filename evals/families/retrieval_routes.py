"""B03 first-question World API routes for Buddy 674202b. No network or gold."""

from dataclasses import dataclass
from uuid import UUID

from .retrieval_inputs import CASES, DOCUMENTS, digest

WORLD = "elderwyld"
ROUTES = ("saved-build", "world-build", "world-plan", "saved-plan")


def _uuid(value):
    if not isinstance(value, str) or str(UUID(value)) != value:
        raise ValueError("Invalid B03 identity")
    return value


@dataclass(frozen=True)
class Position:
    """Construct from the scheduler and pre-Send observations, never the response."""

    route: str
    case: str
    client: str
    instance: str
    conversation: str
    pointer: int

    @property
    def surface(self):
        if self.route not in ROUTES:
            raise ValueError("Unknown B03 route")
        return self.route.split("-")[1]

    def request(self, cases):
        if digest(cases) != CASES:
            raise ValueError("B03 questions changed")
        questions = {item["id"]: item["question"] for item in cases}
        if (
            self.case not in questions
            or type(self.pointer) is not int
            or self.pointer < 1
        ):
            raise ValueError("Invalid B03 case or pointer")
        if (
            len({_uuid(i) for i in (self.client, self.instance, self.conversation)})
            != 3
        ):
            raise ValueError("Reused B03 identity")
        request = dict(
            schema="dmb_agent_turn_request_v1",
            turn_id=self.client,
            client_thread_id=self.client,
            surface=dict(surface_id=self.surface, instance_id=self.instance),
            owner_scope=dict(kind="world", world_id=WORLD),
            primary_work=None,
            client_work_state="none",
            message=questions[self.case],
            graph_selection=None,
            graph_request=dict(
                mode="world",
                world_id=WORLD,
                campaign_id=None,
                revision_pin=None,
                focus=dict(kind="none", campaign_id=None, session_id=None),
            ),
            conversation_baseline=dict(
                expected_active_conversation_id=self.conversation,
                expected_pointer_revision=self.pointer,
                observed_reply_id=None,
            ),
        )
        if self.route.startswith("saved-"):
            obj, _, rev, n, sha = DOCUMENTS[0 if self.surface == "plan" else 1]
            work = dict(
                kind=self.surface,
                object_id=obj,
                expected_revision=rev,
                expected_content_sha256=sha,
            )
            if self.surface == "plan":
                work["expected_revision_n"] = n
            request["origin_work"] = {"work": work}
        return request

    def validate_send(self, cases, history, raw):
        from apps.live_control_server.models.agent_turn import AgentTurnRequest
        from apps.live_control_server.services.agent_turn_service import (
            _submitted_turn_intent,
        )

        if (
            history["world_id"] != WORLD
            or history["conversation_state"] != "active"
            or history["conversation_id"] != self.conversation
            or history["active_conversation_id"] != self.conversation
            or history.get("next_before_sequence") is not None
            or type(history["pointer_revision"]) is not int
            or history["pointer_revision"] != self.pointer
            or history["turns"] != []
            or digest(raw) != digest(self.request(cases))
        ):
            raise ValueError("B03 Send differs from scheduled fresh conversation")
        parsed = AgentTurnRequest.model_validate(raw)
        if not parsed.world_question:
            raise ValueError("B03 requires World discussion")
        return _submitted_turn_intent(parsed, world_id=WORLD)

    def verify(self, cases, history, raw, ready, prepared, terminal):
        from evals.buddy_benchmark.context_capture import validate_context_packet

        intent = self.validate_send(cases, history, raw)
        packet = validate_context_packet(
            ready, prepared, terminal, writer_transport=True
        )
        return self._bind(intent, packet["turn"], packet["authorization"])

    def _bind(self, intent, turn, authorization):
        from application_state.agent_conversation.types import world_turn_key
        from evals.buddy_benchmark.context_capture import require_route

        execution = turn.graph_context_execution
        work = turn.graph_context_receipt.work_context
        require_route(work, self.surface, True)
        if (
            turn.world_id != WORLD
            or work.world_id != WORLD
            or str(turn.conversation_id) != self.conversation
            or turn.idempotency_key != world_turn_key(WORLD, self.client)
            or turn.sequence != 1
            or turn.attempt != 1
            or turn.user_text != intent.message
            or execution.policy.action.intent != intent
            or execution.policy.action.surface_id != "world"
        ):
            raise ValueError("B03 durable turn differs from original Send")
        saved = authorization.discussion_saved
        if saved is not None and not intent.origin_work:
            raise ValueError("Unexpected B03 saved excerpt")
        if saved is not None and saved != "unavailable":
            saved.require_target(intent)
        return dict(
            route=self.route,
            case=self.case,
            turn_id=str(turn.turn_id),
            origin_attached=intent.origin_work is not None,
            saved_excerpt="none"
            if saved is None
            else "unavailable"
            if saved == "unavailable"
            else "admitted",
            draft_on_authorization=authorization.discussion_draft is not None,
            native_read_event_count=len(authorization.native_read_event_ids),
        )
