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
    "services/build_document_proposal._compose": "stream_text GenerationClient",
    "services/build_image_writer.prepare_image": "GenerationClient",
    "services/build_jev_harness.BuildJevHarness._write": "GenerationClient",
    "services/build_jev_harness.BuildJevHarness._stream_plan": "stream_text GenerationClient",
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
# Include calls on existing clients and factory shortcuts.
DISPATCH = {
    "services/build_reply_writer.generate_build_reply": "stream_text",
    "routes/media_images.generate_image_preview": "generate_image",
    "routes/media_images.regenerate_image": "generate_image",
    "services/action_arguments.resolve_arguments": "generate_structured",
    "services/action_arguments.decide_arguments": "decide",
    "services/automatic_visual_reader.read_visual_evidence": "generate_structured",
    "services/build_contextual_reasoning.reason_about_followup": "generate_text",
    "services/build_image_writer.prepare_image": "generate_structured",
    "services/build_jev_harness.BuildJevHarness._decision.decide": "decide",
    "services/build_jev_harness.BuildJevHarness._write": "generate_text",
    "services/build_pdf_capture_review.review_capture": "generate_text",
    "services/build_pdf_statblock_extraction.extract_statblock": "generate_structured",
    "services/conversation_opening.PendingOpening.decide": "decide decide decide",
    "services/direct_passage.compare.project": "decide",
    "services/idle_jev.IdleJev.run": "decide decide decide",
    "services/native_statement_answer_runtime.NativeStatementWriter.run": "generate_structured",
    "services/pi_graph_connect.GraphAction.choose": "decide",
    "services/pi_graph_connect.identity_decision": "decide",
    "services/pi_world_loop.DocumentInvocation.serve_catalog": "decide",
    "services/pi_world_loop.DocumentInvocation.select_material": "decide",
    "services/pi_world_loop.DocumentInvocation.resolve_document_target": "decide",
    "services/plan_document_edit_proposal.propose_plan_document_edit._generate": "generate_structured generate_structured GenerationClient.from_env",
    "services/plan_graph_need_dispatch.PlanGraphNeedDispatch.run": "decide",
    "services/plan_jev_dispatch.PlanJevDispatch.run": "decide",
    "services/plan_jev_harness.PlanJevHarness._run_decision": "decide",
    "services/plan_jev_writer.PlanJevWriter.run": "generate_structured",
    "services/play_scene_edit_proposal.propose_scene_edit": "generate_structured GenerationClient.from_env",
    "services/player_import.extract": "generate_structured",
    "services/revision_selection.compare": "decide",
    "services/source_statement_proposals.produce": "generate_structured",
}
EXPECTED = Counter((owner, call) for owner, calls in BOUNDARIES.items() for call in calls.split())
# Keep retired symbols protected even when the last exception disappears.
EXPECTED.update((owner, call) for owner, calls in DISPATCH.items() for call in calls.split())
TRACKED = {call for owner, call in EXPECTED} | {
    "run_loop", "_opening_decision", "_run_decision", "prepare_rounds",
    "conversation_opening.dispatch", "rounds.decide", "SavedDiscussion",
    "action.invoke", "action.following", "next_step", "rounds.apply",
}


def edges(module, source):
    """Resolve imported entry aliases and count calls inside their lexical owner."""
    tree = ast.parse(source, filename=module)
    scopes = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)

    def local_aliases(scope, inherited):
        aliases = inherited.copy()
        pending = list(ast.iter_child_nodes(scope))
        while pending:
            node = pending.pop()
            if isinstance(node, scopes):
                continue
            if isinstance(node, ast.ImportFrom):
                for item in node.names:
                    qualified = (node.module or "").split(".")[-1] + "." + item.name
                    aliases[item.asname or item.name] = qualified if qualified in TRACKED else item.name
            elif isinstance(node, ast.Import):
                for item in node.names:
                    if item.asname:
                        aliases[item.asname] = item.name.split(".")[-1]
            pending.extend(ast.iter_child_nodes(node))
        return aliases

    def visit(node, owner, aliases):
        if isinstance(node, scopes):
            owner += "." + node.name
            aliases = local_aliases(node, aliases)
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
            yield from visit(child, owner, aliases)

    return Counter(visit(tree, module, local_aliases(tree, {})))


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
            "client.stream_text(req)",
        ):
            with self.subTest(source=source):
                self.assertTrue(edges("services/new_page", source) - EXPECTED)
        factory = edges("extra", "GenerationClient.from_env().generate_structured(req)")
        self.assertEqual(factory, Counter({("extra", "GenerationClient.from_env"): 1,
                                           ("extra", "generate_structured"): 1}))
        self.assertEqual(edges("extra", "client.generate_structured(req)")["extra", "generate_structured"], 1)
        siblings = edges("extra", """
def a():
    from generationengine import GenerationClient as Client
    Client()
def b():
    from elsewhere import Other as Client
    Client()
""")
        self.assertEqual(siblings, Counter({("extra.a", "GenerationClient"): 1}))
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




class ToolArgumentOwnership(unittest.TestCase):
    def test_every_binding_has_a_reviewed_argument_source(self):
        from apps.live_control_server.services.conversation_opening import bindings

        # Review additions against AGENTS.md. Shrink the legacy set as the
        # exceptions in REPORT-typed-arguments.md are migrated.
        typed = {"graph_add", "graph_create_and_connect"}
        structured = {"undo_document", "prepare_combat", "revise_passage"}
        legacy = {"graph_connect", "write_document", "edit_document"}
        self.assertCountEqual([b.capability.key for b in bindings()], [*typed, *structured, *legacy])

    def test_graph_creation_defers_prose_to_the_selected_argument_contract(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from uuid import uuid4

        from apps.live_control_server.services import conversation_graph_write as graph
        from apps.live_control_server.services import pi_graph_connect as tools
        from apps.live_control_server.services.conversation_opening import bindings

        adapter = SimpleNamespace(fence=None, native_principal=None, context_capture=None)
        dialogue = ({"role": "user", "content": "The character is O’Neil Vale."},)
        entries = {b.capability.key: b for b in bindings()}
        for key, request_type, examples in (
            ("graph_add", tools.AddRequest, ("Create Corvin Vale", "Add him")),
            ("graph_create_and_connect", tools.ConnectedRequest,
             ("Create Corvin Vale as Elira’s brother", "Add him as Elira's brother")),
        ):
            for text in examples:
                turn = SimpleNamespace(user_text=text, turn_id=uuid4(), attempt=1)
                with self.subTest(key=key, text=text), patch.object(graph, "complete_claim") as claim:
                    entries[key].execute(adapter, turn, None, None, dialogue, [], None)
                    claim.assert_called_once()
                    command = claim.call_args.args[1]
                    self.assertIsInstance(command, request_type)
                    self.assertEqual(command.dispatch.capability, key)
                    self.assertEqual((command.message, command.dialogue), (text, dialogue))
                    self.assertFalse(command.name)
                    if key == "graph_create_and_connect":
                        self.assertTrue(command.needs_arguments)


if __name__ == "__main__":
    unittest.main()
