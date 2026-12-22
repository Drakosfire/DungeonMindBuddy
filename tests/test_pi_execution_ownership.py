"""Static entry inventory. Runtime tests and the per-attempt observer prove actual counts."""

import ast
import unittest
from collections import Counter
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1] / "apps/live_control_server"

# One row per call site. Removing a migrated path also removes its exception.
BOUNDARIES = {
    "routes/agent._execute_turn_in_session": "execute_agent_turn",
    "services/agent_turn_service.execute_agent_turn": "_select_turn_runtime execute_response execute_response",
    "services/agent_turn_service._select_turn_runtime": (
        "default_discussion_runtime default_plan_jev_runtime default_play_pi_runtime "
        "SavedDiscussion"
    ),
    "services/pi_world_loop._lease": "_Worker _Worker",
    "services/pi_world_loop.prestart_worker": "_lease",
    "services/pi_world_loop.run_conversation": "prepare_rounds _world_opening run_loop",
    "services/pi_world_loop._world_opening": "_lease rounds.decide _serve_reads rounds.apply _serve_reads",
    "services/pi_evidence_review.EvidenceReview.start": "authorize_saved_context prepare_rounds",
    "services/pi_world_loop._serve_reads": "rounds.decide reviewer.decide rounds.apply rounds.apply",
    "services/conversation_opening.dispatch": "_claim_and_dispatch",
    "services/conversation_opening._claim_and_dispatch": "binding.execute",
    "services/play_jev_harness._Discussion.execute": "run_conversation",
    "services/play_jev_harness._Discussion.execute.invoke": "conversation_opening.dispatch",
    # Bound document tools. See DESIGN-pi-execution-ownership.md.
    "services/build_jev_harness.BuildJevHarness._execute": "_opening_decision document_invocation document.serve_catalog document.select_material",
    "services/build_jev_harness.BuildJevHarness._execute.invoke": "conversation_opening.dispatch",
    "services/build_jev_harness.BuildJevHarness._native_completion": "run_conversation",
    "services/plan_jev_harness.PlanJevHarness._execute": "requested_work requested_work _run_decision document_invocation resolve_document_target",
    "services/plan_jev_harness.PlanJevHarness._execute.invoke": "conversation_opening.dispatch",
    "services/plan_jev_harness.PlanJevHarness._observe_author_scope": "_run_decision",
    "services/plan_jev_harness.PlanJevHarness._execute.run": "run_conversation",
    "services/plan_jev_driver.PlanJevDriver.run": "prepare_rounds run_loop",
    "services/pi_graph_connect.execute": "run_loop",
    "services/pi_world_loop.run_loop": "_lease _serve_offers",
    "services/pi_world_loop._settle_action.run_action": "_serve_offers",
    "services/pi_world_loop.document_invocation": "_lease",
    "services/pi_world_loop.DocumentInvocation.serve_catalog": "_catalog_grant",
    "services/pi_world_loop.DocumentInvocation.select_material": "_catalog_grant",
    "services/pi_world_loop._serve_resume": "rounds.decide rounds.apply",
    "services/pi_world_loop._serve_offers": "action.choose action.invoke action.following",
    # Provider construction, World evidence export and authorization sites.
    # This inventory catches structural drift. Mounted tests verify actual requests.
    "routes/media_images._image_client": "GenerationClient",
    "services/action_arguments.resolve_arguments": "generate_tool_turn GenerationClient",
    "services/automatic_visual_reader.read_visual_evidence": "GenerationClient",
    "services/build_contextual_reasoning.reason_about_followup": "GenerationClient",
    "services/build_document_proposal._compose": "GenerationClient",
    "services/build_image_writer.prepare_image": "GenerationClient",
    "services/build_jev_harness.BuildJevHarness._write": "GenerationClient",
    "services/build_jev_harness.BuildJevHarness._stream_plan": "GenerationClient",
    "services/build_pdf_capture_review.review_capture": "GenerationClient",
    "services/build_pdf_statblock_extraction.extract_statblock": "GenerationClient",
    "services/build_related_pages.acquire_plan_page.snapshot": "authorize_saved_context",
    "services/conversation_passage._authorize": "authorize_saved_context",
    "services/conversation_placement._basis": "authorize_saved_context authorize_saved_context authorize_saved_context",
    "services/conversation_placement.prepare.access": "authorize_saved_context",
    "services/conversation_roster_action._authorize": "authorize_saved_context",
    "services/discussion_origin_read.saved_context": "authorize_saved_context authorize_saved_context authorize_saved_context",
    "services/native_statement_answer_runtime.NativeStatementWriter.run": "GenerationClient",
    "services/pi_evidence_review.EvidenceReview.renew": "authorize_saved_context",
    "services/pi_evidence_review.EvidenceReview.admit": "provider",
    "services/plan_jev_dispatch.decision_client": "GenerationClient",
    "services/plan_jev_dispatch.PlanJevDispatch.authorize": "provider",
    "services/plan_jev_writer.PlanJevWriter._pi_answer": "generate_tool_turn",
    "services/plan_jev_writer.PlanJevWriter.authorize": "provider",
    "services/plan_jev_writer.PlanJevWriter.run": "GenerationClient",
    "services/player_import.extract": "GenerationClient",
    "services/rules_lawyer.write": "GenerationClient",
    "services/source_statement_proposals.produce": "GenerationClient",
    # Separate legacy agent integration. Never an alternative World entry.
    "services/hermes_graph_agent_host.hermes_graph_agent_worker_main": "run_hermes_graph_agent_turn",
    "services/hermes_graph_agent.run_hermes_graph_agent_turn": "run_conversation",
    "services/hermes_product_prompt.buddy_agent_class.BuddyAgent.run_conversation": "run_conversation",
}
EXPECTED = Counter((owner, call) for owner, calls in BOUNDARIES.items() for call in calls.split())
# Keep retired symbols protected even when the last exception disappears.
TRACKED = {call for owner, call in EXPECTED} | {
    "run_loop", "_opening_decision", "_run_decision", "prepare_rounds",
    "conversation_opening.dispatch", "rounds.decide", "SavedDiscussion",
    "action.invoke", "action.following", "next_step", "rounds.apply",
}


def edges(module, source):
    """Resolve imported entry aliases and count calls inside their lexical owner."""
    tree = ast.parse(source, filename=module)
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for item in node.names:
                module_name = (node.module or "").split(".")[-1]
                qualified = f"{module_name}.{item.name}"
                aliases[item.asname or item.name] = qualified if qualified in TRACKED else item.name
        elif isinstance(node, ast.Import):
            for item in node.names:
                if item.asname:
                    aliases[item.asname] = item.name.split(".")[-1]

    def visit(node, owner):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            owner += "." + node.name
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                call = aliases.get(node.func.id, node.func.id)
            elif isinstance(node.func, ast.Attribute):
                receiver = node.func.value
                name = receiver.id if isinstance(receiver, ast.Name) else getattr(receiver, "attr", "")
                dotted = aliases.get(name, name) + "." + node.func.attr
                call = dotted if dotted in TRACKED else node.func.attr
            else:
                call = None
            if call in TRACKED:
                yield owner, call
        for child in ast.iter_child_nodes(node):
            yield from visit(child, owner)

    return Counter(visit(tree, module))


class ExecutionOwnership(unittest.TestCase):
    def test_server_boundaries(self):
        actual = Counter()
        for path in SERVER.rglob("*.py"):
            actual.update(edges(path.relative_to(SERVER).with_suffix("").as_posix(), path.read_bytes()))
        self.assertEqual((actual - EXPECTED, EXPECTED - actual), (Counter(), Counter()),
                         "Unexpected and stale execution entries. Check the inventory before changing owners.")

    def test_build_cannot_schedule_its_own_catalog(self):
        source = (SERVER / "services/build_jev_harness.py").read_text()
        execute = next(node for node in ast.walk(ast.parse(source))
                       if isinstance(node, ast.FunctionDef) and node.name == "_execute")
        self.assertFalse(any(isinstance(node, ast.While) for node in ast.walk(execute)))

    def test_provider_and_permission_drift(self):
        for source in (
            "from generationengine import GenerationClient as Other; Other()",
            "from generationengine.tool_turn import generate_tool_turn as invoke_elsewhere; invoke_elsewhere()",
            "import generationengine as sdk; sdk.GenerationClient()",
        ):
            with self.subTest(source=source):
                self.assertTrue(edges("services/new_page", source) - EXPECTED)
        for call in ("provider", "authorize_saved_context"):
            self.assertTrue(any(name == call for _, name in EXPECTED))

    def test_injected_entries(self):
        for call, expected in [
            ("from .pi_world_loop import run_loop as start\nstart()", "run_loop"),
            ("from .conversation_opening import dispatch as act\nact()", "conversation_opening.dispatch"),
            ("from .conversation_opening import _claim_and_dispatch as claim\nclaim()", "_claim_and_dispatch"),
            ("worker.run_conversation()", "run_conversation"),
            ("rounds.decide()", "rounds.decide"),
            ("run_hermes_graph_agent_turn()", "run_hermes_graph_agent_turn"),
            ("adapter.execute_response()", "execute_response"),
        ]:
            with self.subTest(call=call):
                added = edges("services/extra", call)
                self.assertEqual(added - EXPECTED, {("services/extra", expected): 1})

    def test_duplicate_specialist_calls(self):
        for module, owner, target in [
            ("services/pi_world_loop", "_serve_offers", "action.invoke"),
            ("services/pi_world_loop", "_serve_resume", "rounds.apply"),
            ("services/conversation_opening", "_claim_and_dispatch", "binding.execute"),
        ]:
            key = (f"{module}.{owner}", target)
            with self.subTest(target=target):
                self.assertGreater(EXPECTED[key], 0)
                body = f"    {target}()\n" * (EXPECTED[key] + 1)
                self.assertEqual(edges(module, f"def {owner}():\n{body}") - EXPECTED, {key: 1})

    def test_duplicate_opening_in_permitted_caller(self):
        modified = edges("services/pi_world_loop", """
async def _world_opening():
    await rounds.decide()
    await rounds.decide()
""")
        self.assertEqual(modified - EXPECTED, {("services/pi_world_loop._world_opening", "rounds.decide"): 1})


if __name__ == "__main__":
    unittest.main()
