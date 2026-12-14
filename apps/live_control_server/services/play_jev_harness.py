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
    delivery_failure_suffix = "jev_delivery_failure"

    def execute(self, adapter, *, dialogue=(), retained_navigation=()):
        from application_state.agent_conversation.native_writer import recoverable_writer_handoff

        self.calls = []
        rules = PlanRulesRuntime(adapter, rules_capability(graph=True))
        driver = writer = None
        failed = False

        async def write(proof=None):
            nonlocal writer
            if driver is None:
                writer = PlanJevWriter.reclaim(adapter, rules, dialogue=dialogue)
            else:
                writer = PlanJevWriter(adapter, proof, rules)
            return await writer.deliver(transport=self.writer_transport, api_key=self.writer_api_key)

        try:
            if adapter.turn is None or not recoverable_writer_handoff(adapter.turn):
                driver = PlanJevDriver(adapter, dialogue=dialogue, rules=rules, retained_navigation=retained_navigation)
            return asyncio.run(self._run(adapter, dialogue, driver, write))
        except BaseException:
            failed = True
            raise
        finally:
            self.calls = list(driver.calls) if driver is not None else []
            if writer is not None and writer.call is not None:
                self.calls.append(writer.call)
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

    async def _run(self, adapter, dialogue, driver, write):
        from .pi_world_loop import run_world

        rounds = driver.prepare_rounds(transport=self.decision_transport, api_key=self.decision_api_key) if driver else None

        async def deliver():
            if rounds is not None:
                await rounds.close()
            return await write(driver.measured_proof() if driver is not None else None)

        try:
            return await run_world(dialogue=dialogue, question=adapter.request.message, rounds=rounds,
                                   write=deliver, trace=getattr(adapter, "trace", None))
        finally:
            if rounds is not None:
                await rounds.close()


def default_discussion_runtime():
    return WorldPiRuntime()


class PlayJevHarness(_Discussion):
    descriptor = AgentRuntimeDescriptor("buddy-play-jev", "generationengine", "play-jev-one-writer", "graph")

    def configured_budget(self, request):
        from .agent_turn_service import _governed_graph_turn
        if request.surface.surface_id != "play" or not _governed_graph_turn(request):
            raise ValueError("Play Jev requires the actual governed Run question")
        return request_budget()

    async def _run(self, adapter, dialogue, driver, write):
        if driver is not None:
            proof = await driver.run(transport=self.decision_transport, api_key=self.decision_api_key)
            return await write(proof)
        return await write()


def default_play_jev_runtime():
    return PlayJevHarness()
