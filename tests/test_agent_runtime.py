"""A2 AgentRuntime boundary: product consumes the port, not Hermes host types."""

from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

from apps.live_control_server.services.agent_runtime import (
    HERMES_RUNTIME_DESCRIPTOR,
    UNSUPPORTED_CAPABILITY_POLICY,
    WORLD_GRAPH_READ_POLICY,
    WORLD_GRAPH_READ_POLICY_ID,
    AgentCapabilityPolicy,
    AgentContextPacket,
    AgentRetrievalSession,
    AgentRunOptions,
    AgentRuntimeDescriptor,
    AgentRuntimeInvocation,
    AgentWorldScope,
    descriptor_for_runtime,
)
ROOT = Path(__file__).resolve().parents[1]
SERVICES = ROOT / "apps/live_control_server/services"

_FORBIDDEN_HERMES_NAMES = frozenset(
    {
        "hermes_graph_agent_contract",
        "hermes_graph_agent_host",
        "hermes_graph_agent",
        "hermes_graph_plugin",
        "HermesGraphAgentHost",
        "HermesGraphAgentTurnRequest",
        "HermesGraphAgentTurnResult",
        "HermesGraphToolEvent",
        "NousResearch",
    }
)


CHALLENGER_RUNTIME_DESCRIPTOR = AgentRuntimeDescriptor(
    runtime_id="challenger",
    trace_backend="pydantic_ai",
    trace_runtime="in_process",
    trace_mode="challenger_graph_agent",
)


def _imported_names(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names.add(alias.name.split(".")[0])
                names.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            names.add(module)
            names.add(module.split(".")[-1] if module else "")
            for alias in node.names:
                names.add(alias.name)
    return names


def test_agent_runtime_module_imports_no_hermes() -> None:
    names = _imported_names(SERVICES / "agent_runtime.py")
    assert not (names & _FORBIDDEN_HERMES_NAMES)


def test_product_modules_import_no_hermes_host_or_wire_types() -> None:
    for filename in ("agent_turn_service.py", "live_agent_loop.py"):
        names = _imported_names(SERVICES / filename)
        leaked = names & {
            "hermes_graph_agent_contract",
            "hermes_graph_agent_host",
            "HermesGraphAgentHost",
            "HermesGraphAgentTurnRequest",
            "HermesGraphAgentTurnResult",
            "HermesGraphToolEvent",
        }
        assert not leaked, f"{filename} imported {sorted(leaked)}"


def test_descriptor_for_runtime_preserves_default_and_injected_identity() -> None:
    assert descriptor_for_runtime(None) == HERMES_RUNTIME_DESCRIPTOR
    for descriptor in (CHALLENGER_RUNTIME_DESCRIPTOR, HERMES_RUNTIME_DESCRIPTOR):
        runtime = SimpleNamespace(descriptor=descriptor)
        assert descriptor_for_runtime(runtime) == descriptor


def test_world_graph_read_policy_identity_is_stable() -> None:
    assert WORLD_GRAPH_READ_POLICY.policy_id == "world_graph_read_v1"
    assert AgentCapabilityPolicy(policy_id="nope").policy_id != WORLD_GRAPH_READ_POLICY_ID
    assert UNSUPPORTED_CAPABILITY_POLICY == "unsupported_capability_policy"


def test_context_packet_is_world_scope_plus_retrieval_session() -> None:
    packet = AgentContextPacket(
        world_scope=AgentWorldScope(
            world_id="world:eldyrwild",
            campaign_id="campaign:c1",
            focus={"kind": "none"},
            admissibility="gm",
            revision_id="revision:1",
        ),
        retrieval_session=AgentRetrievalSession(session_id="sess", packet={"k": "v"}),
    )
    invocation = AgentRuntimeInvocation(
        thread_id="t",
        turn_id="u",
        message="q",
        conversation_history=None,
        context_packet=packet,
        capability_policy=WORLD_GRAPH_READ_POLICY,
        run_options=AgentRunOptions(),
    )
    assert invocation.context_packet.world_scope.world_id == "world:eldyrwild"
    assert invocation.context_packet.retrieval_session is not None
    assert invocation.context_packet.retrieval_session.session_id == "sess"
    assert invocation.context_packet.surface_context is None


def test_context_packet_carries_optional_surface_context() -> None:
    from apps.live_control_server.services.agent_runtime import (
        AgentCurrentWorkContext,
        AgentSurfaceContext,
    )

    surface = AgentSurfaceContext(
        surface_id="plan",
        current_work=AgentCurrentWorkContext(
            kind="plan",
            work_object_id="doc-1",
            title="Prep",
            object_revision=1,
            target_session=27,
        ),
    )
    packet = AgentContextPacket(
        world_scope=AgentWorldScope(
            world_id="world:eldyrwild",
            campaign_id="campaign:c1",
            focus={"kind": "none"},
            admissibility="gm",
            revision_id="revision:1",
        ),
        surface_context=surface,
    )
    assert packet.surface_context is surface
    assert packet.retrieval_session is None
