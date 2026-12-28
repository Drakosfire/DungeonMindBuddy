"""Host side of the governed World, Prep and Run execution port."""

from abc import ABC, abstractmethod
import json
import logging
import re
from typing import TYPE_CHECKING

from generationengine import GenerationEngineError
from generationengine.failures import FailureCode

from .agent_runtime import AgentRuntimeDescriptor

if TYPE_CHECKING:
    from .agent_turn_service import _PolicyExecutionAdapter


class GovernedConversationRuntime(ABC):
    """One invocation. Budget admission and terminal delivery belong to the host.

    Only trusted adapters receive the policy owner. Its callbacks authorize
    provider dispatch, append observations and fence the definitive completion.
    Worker transports must keep that owner and its private identifiers local.
    """

    descriptor: AgentRuntimeDescriptor
    delivery_failure_suffix = "runtime_delivery_failure"
    calls: list[dict]
    output_limit_exceeded: bool = False

    def __init__(self, *, decision_transport=None, writer_transport=None, decision_api_key=None, writer_api_key=None):
        self.decision_transport, self.writer_transport = decision_transport, writer_transport
        self.decision_api_key, self.writer_api_key = decision_api_key, writer_api_key
        self.calls = []
        self.output_limit_exceeded = False

    @abstractmethod
    def configured_budget(self, request) -> dict:
        """Validate the route and return the budget before any provider work."""

    @abstractmethod
    def execute(
        self, adapter: "_PolicyExecutionAdapter", *, dialogue, retained_navigation
    ):
        """Return the committed turn, preserving attempt evidence on failure."""

    def execute_response(
        self, adapter, *, owner, trace, dialogue=(), retained_navigation=()
    ):
        from .agent_turn_http_timing import reply_projection_phase
        from .agent_turn_service import (
            AgentTurnServiceError,
            SettledAccessDenial,
            _completed_turn_replay,
            _interrupt_policy_delivery,
        )

        # A worker can fail before it emits its first provider observation.
        self.calls = []
        self.output_limit_exceeded = False
        span = trace.start_phase("runtime_dispatch")
        try:
            completed = self.execute(
                adapter, dialogue=dialogue, retained_navigation=retained_navigation
            )
        except BaseException as exc:
            # Observe before fail_turn closes the attempt capture. This is a
            # diagnostic, never completion/evidence or permission to retry.
            surface = adapter.request.surface.surface_id
            failure_code = f"{surface}_{self.delivery_failure_suffix}"
            malformed = (isinstance(exc, GenerationEngineError)
                         and exc.failure.code == FailureCode.MALFORMED_PROVIDER_RESPONSE)
            if malformed:
                failure_code = "malformed_provider_response"
            code = exc.code if isinstance(exc, AgentTurnServiceError) else failure_code
            if (
                not isinstance(code, str)
                or re.fullmatch(r"[a-z][a-z0-9_]{0,63}", code) is None
            ):
                code = failure_code
            if adapter.context_capture is not None and not isinstance(exc, SettledAccessDenial):
                try:
                    with trace.measure_app_storage("record_guarded_delivery_failure"):
                        adapter.context_capture.observe(
                            dict(kind="failure", phase="delivery", code=code)
                        )
                except Exception:
                    logging.getLogger(__name__).exception(
                        "Conversation failure observation could not be recorded"
                    )
            trace.complete_phase(span, status="error")
            try:
                if adapter.fence is not None:
                    current = adapter.fence.turn
                    if current.status == "running":
                        _interrupt_policy_delivery(
                            adapter.service,
                            current,
                            trace=trace,
                            output_limit_exceeded=self.output_limit_exceeded,
                            failure_code_override=failure_code if malformed else exc.code
                            if isinstance(exc, AgentTurnServiceError)
                            and exc.code
                            in {
                                "plan_authoring_target_unavailable",
                                "plan_authoring_target_changed",
                                "plan_authoring_destination_unavailable",
                                "authored_source_unavailable",
                            }
                            else None,
                        )
            finally:
                trace.finalize_and_log(
                    status="error",
                    model_calls=self.calls,
                    observed_model_call_count=len(self.calls),
                )
            if isinstance(exc, AgentTurnServiceError):
                raise
            if malformed:
                raise AgentTurnServiceError(
                    "The model returned an invalid response. Buddy stopped without replaying the request.",
                    code=failure_code, status_code=502,
                ) from exc
            raise AgentTurnServiceError(
                f"The {surface.title()} reply could not complete safely. No request was replayed.",
                code=failure_code,
                status_code=503,
            ) from exc
        trace.complete_phase(span)
        final = trace.finalize_and_log(
            status="ok",
            model_calls=self.calls,
            observed_model_call_count=len(self.calls),
            hermes_fields={"conversation_context": "structured"},
        )
        with reply_projection_phase("fresh_reply_receipt_projection"):
            response = _completed_turn_replay(
                adapter.request, owner=owner, turn=completed
            )
        with reply_projection_phase("fresh_reply_response_dump"):
            payload = response.model_dump(mode="json", by_alias=True)
        payload["answer"]["trace"] = final
        # The durable projection deliberately omits live work on a replay. A
        # fresh response must carry the committed basis resolved for this turn.
        if (
            adapter.request.surface.surface_id == "plan"
            and adapter.request.primary_work is not None
        ):
            payload["primary_work"]["content_basis"] = (
                adapter.work.content_basis.model_dump(mode="json")
            )
        for key in ("plan_context", "play_context", "play_source_context"):
            if payload.get(key) is not None:
                payload[key]["delivery_replay"] = False
        if payload.get("rules_context") is not None:
            for key in ("base_context", "unclaimed_context"):
                if payload["rules_context"].get(key) is not None:
                    payload["rules_context"][key]["delivery_replay"] = False
        with reply_projection_phase("fresh_reply_response_validation"):
            return type(response).model_validate_json(json.dumps(payload))
