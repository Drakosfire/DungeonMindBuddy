"""Shared policy and writer ownership for World and immutable Run discussion."""
import asyncio
import logging

from application_state.agent_conversation.rules_authority_policy import rules_capability
from .agent_runtime import AgentRuntimeDescriptor
from .governed_conversation import GovernedConversationRuntime
from .plan_jev_dispatch import request_budget
from .plan_jev_driver import PlanJevDriver
from .plan_jev_rules_runtime import PlanRulesRuntime
from .plan_jev_writer import PlanJevWriter


class _Discussion(GovernedConversationRuntime):
    hosted_jev_transport = None
    delivery_failure_suffix = "jev_delivery_failure"

    def execute(self, adapter, *, dialogue=(), retained_navigation=()):
        from application_state.agent_conversation.native_writer import recoverable_writer_handoff

        from .pi_world_loop import run_conversation

        from .discussion_draft import draft_sink
        channel = draft_sink.get()
        if (channel is not None and adapter.request.world_question
                and not (adapter.request.conversation_baseline and adapter.request.conversation_baseline.retry_discussion)
                and channel.subject == adapter.native_principal.subject
                and channel.client_turn_id == adapter.request.turn_id):
            adapter.draft_reader = channel

        self.calls = []
        rules = PlanRulesRuntime(adapter, rules_capability(graph=True))
        driver = writer = None
        failed = False

        def invoke(event, *, receipt=False, run_action=None):
            from .conversation_opening import dispatch as dispatch_capability
            return dispatch_capability(adapter, event, dialogue, driver.calls, self.decision_transport,
                                       receipt=receipt, run_action=run_action)

        async def place(proof):
            from .conversation_placement import prepare
            await prepare(adapter, driver, rules, proof, transport=self.decision_transport,
                          api_key=self.decision_api_key)
            return "build_suggestion" in proof or "adventure" in proof

        async def write(proof, *, project=None):
            nonlocal writer
            if driver is None:
                from .plan_source_turn import native_writer_work_proof
                proof = native_writer_work_proof(adapter, dialogue)
                last = adapter.fence.turn.graph_context_execution.events[-1]
                if getattr(last, "build_suggestion", None) is not None:
                    proof["build_suggestion"] = last.build_suggestion.placement
                if getattr(last, "adventure", None) is not None:
                    from application_state.errors import ApplicationStateConflictError
                    turn = adapter.fence.turn
                    _, target = last.adventure.resolve(turn.graph_context_execution)

                    def access(conn, current):
                        check = getattr(adapter, "authorize_saved_context", None)
                        return callable(check) and check(current.world_id) is None

                    action, fresh = adapter.service.reserve_plan_authoring_action(
                        capture=target, turn_id=turn.turn_id, expected_revision=turn.revision,
                        adventure=last.adventure, authorize_current_access=access)
                    if fresh:
                        raise ApplicationStateConflictError("An unstarted writer requires its original reservation")
                    rules.authoring = (action, target)
                    proof["adventure"] = last.adventure
            writer = PlanJevWriter(adapter, proof, rules, pi_project=project)
            result = await writer.deliver(transport=self.writer_transport, api_key=self.writer_api_key)
            from application_state.agent_conversation.first_read import FirstRead
            if isinstance(result, FirstRead) and driver:
                driver.calls.extend(writer.calls)
                writer = None
            return result

        try:
            if adapter.turn is not None and recoverable_writer_handoff(adapter.turn):
                adapter._claim_initial(None, resume_writer_handoff=True)
                rules.restore_committed_lookup()
            else:
                driver = PlanJevDriver(
                    adapter, dialogue=dialogue, rules=rules, retained_navigation=retained_navigation,
                    hosted_jev_transport=self.hosted_jev_transport,
                )
            from .pi_evidence_review import EvidenceReview
            return asyncio.run(run_conversation(
                driver, adapter=adapter, dialogue=dialogue, write=write,
                transport=self.decision_transport, api_key=self.decision_api_key,
                reviewer=EvidenceReview(driver, self.writer_transport, self.writer_api_key)
                if driver and adapter.request.world_question else None,
                place=place if driver and adapter.request.world_question else None, invoke=invoke,
            ))
        except BaseException:
            failed = True
            raise
        finally:
            self.calls = list(driver.calls) if driver is not None else []
            self.calls.extend(getattr(adapter, "revision_calls", ()))
            if writer is not None:
                self.calls.extend(writer.calls)
            self.output_limit_exceeded = writer.output_limit_exceeded if writer is not None else False
            if adapter.fence is not None:
                try:
                    adapter.stop()
                except Exception:
                    if not failed:
                        raise
                    logging.getLogger(__name__).exception("Discussion claim cleanup failed; preserving original failure")


class WorldPiRuntime(_Discussion):
    descriptor = AgentRuntimeDescriptor("buddy-world-pi", "generationengine", "pi-world-one-writer", "graph")

    def configured_budget(self, request):
        if not request.world_question:
            raise ValueError("World discussion requires a question without work")
        return request_budget()


def default_discussion_runtime():
    return WorldPiRuntime()


class PlayPiRuntime(_Discussion):
    descriptor = AgentRuntimeDescriptor("buddy-play-pi", "generationengine", "pi-play-one-writer", "graph")

    def configured_budget(self, request):
        from .agent_turn_service import _governed_graph_turn
        if request.surface.surface_id != "play" or request.world_question or not _governed_graph_turn(request):
            raise ValueError("Play Pi requires the actual governed Run question")
        return request_budget()


def default_play_pi_runtime():
    return PlayPiRuntime()
