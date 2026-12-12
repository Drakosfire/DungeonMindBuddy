"""Shared discussion loop for World questions and immutable Run work."""
import asyncio
import logging

from application_state.agent_conversation.rules_authority_policy import rules_capability
from .agent_runtime import AgentRuntimeDescriptor
from .plan_jev_harness import PlanJevHarness
from .plan_jev_dispatch import request_budget
from .plan_jev_driver import PlanJevDriver
from .plan_jev_rules_runtime import PlanRulesRuntime
from .plan_jev_writer import PlanJevWriter


class DiscussionJevHarness(PlanJevHarness):
    descriptor = AgentRuntimeDescriptor("buddy-world-jev", "generationengine", "world-jev-one-writer", "graph")

    def configured_budget(self, request):
        if not request.world_question:
            raise ValueError("World discussion requires a question without work")
        return request_budget()

    def execute(self,adapter,*,dialogue=(),retained_navigation=()):
        self.calls=[]
        rules=PlanRulesRuntime(adapter,rules_capability(graph=True))
        driver=writer=None
        failed=False
        try:
            from application_state.agent_conversation.native_writer import recoverable_writer_handoff

            if adapter.turn is not None and recoverable_writer_handoff(adapter.turn):
                writer = PlanJevWriter.reclaim(adapter, rules, dialogue=dialogue)
                return asyncio.run(writer.deliver(transport=self.writer_transport, api_key=self.writer_api_key))
            driver=PlanJevDriver(adapter,dialogue=dialogue,rules=rules,retained_navigation=retained_navigation)
            proof=asyncio.run(driver.run(transport=self.decision_transport,api_key=self.decision_api_key))
            writer=PlanJevWriter(adapter,proof,rules)
            return asyncio.run(writer.deliver(transport=self.writer_transport, api_key=self.writer_api_key))
        except BaseException:
            failed=True
            raise
        finally:
            self.calls=(driver.calls if driver is not None else [])+([writer.call] if writer is not None and writer.call is not None else [])
            self.output_limit_exceeded=writer.output_limit_exceeded if writer is not None else False
            if adapter.fence is not None:
                try:adapter.stop()
                except Exception:
                    if not failed:raise
                    logging.getLogger(__name__).exception('Discussion claim cleanup failed; preserving original failure')


def default_discussion_runtime():
    return DiscussionJevHarness()


class PlayJevHarness(DiscussionJevHarness):
    descriptor=AgentRuntimeDescriptor('buddy-play-jev','generationengine','play-jev-one-writer','graph')

    def configured_budget(self,request):
        from .agent_turn_service import _governed_graph_turn
        if request.surface.surface_id!='play' or not _governed_graph_turn(request):
            raise ValueError('Play Jev requires the actual governed Run question')
        return request_budget()


def default_play_jev_runtime():
    return PlayJevHarness()
