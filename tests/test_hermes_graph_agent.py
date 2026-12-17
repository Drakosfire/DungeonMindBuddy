"""Portable graph policy, telemetry and request-budget checks."""

from __future__ import annotations

import ast
import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml

import apps.live_control_server.services.hermes_graph_agent as hermes_graph_agent_mod
from apps.live_control_server.services.hermes_graph_agent import (
    HermesGraphAgentTurnRequest,
    _ApiObserverCollector,
    _GraphOperationReservation,
    _derive_answer_scope,
    _request_budget_guard,
    _summarize_tool_result,
)
from apps.live_control_server.services.hermes_graph_agent_contract import (
    HermesGraphToolEvent,
    deserialize_hermes_graph_agent_turn_result,
    serialize_hermes_graph_agent_turn_result,
)
from apps.live_control_server.services.hermes_graph_interaction_tools import (
    DECLARE_CONVERSATION_CONTEXT_ACK_SCHEMA,
    DECLARE_CONVERSATION_CONTEXT_TOOL_NAME,
    execute_hermes_graph_interaction_tool_json,
    hermes_model_visible_tool_definitions,
)
from graph_memory.hermes_graph_plugin import (
    ORDERED_GRAPH_TOOL_NAMES,
    ORDERED_MODEL_VISIBLE_TOOL_NAMES,
    TOOLSET_NAME,
    HermesCapabilityPolicy,
    HermesGraphScope,
    HermesPluginActivation,
    HermesToolCapabilityRule,
    apply_capability_policy_to_arguments,
    default_conversation_only_capability_policy,
    default_graph_only_capability_policy,
    reset_active_capability_policy,
    set_active_capability_policy,
    set_active_retrieval_session_id,
)
import graph_memory.hermes_graph_plugin as graph_plugin
from graph_memory.retrieval.models import (
    WorldGraphRetrievalRelationship,
    WorldGraphRetrievalResult,
    WorldGraphSourceAnchor,
    WorldGraphSourceAnchorReadResult,
)

PLUGIN_MODULE = (
    Path(__file__).resolve().parents[1]
    / "src"
    / "graph_memory"
    / "hermes_graph_plugin.py"
)
AGENT_MODULE = (
    Path(__file__).resolve().parents[1]
    / "apps"
    / "live_control_server"
    / "services"
    / "hermes_graph_agent.py"
)

ORDERED_TOOL_NAMES = ORDERED_GRAPH_TOOL_NAMES

LEGACY_TOOL_NAMES = (
    "dungeon_context_lookup",
    "dungeon_manifest_index",
    "dungeon_get_document",
    "dungeon_search",
    "dungeon_check_continuity",
)

FORBIDDEN_IMPORT_TOKENS = (
    "integrations.hermes.plugins.dungeonbuddy",
    "live_agent_loop",
    "manifest_context_query",
    "live_query_context",
    "subprocess",
)


def _collect_imports(path: Path) -> set[str]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            imported.add(module)
            for alias in node.names:
                imported.add(f"{module}.{alias.name}" if module else alias.name)
    return imported


def _default_scope(**overrides: Any) -> HermesGraphScope:
    payload = {
        "world_id": "world:eldyrwild",
        "campaign_id": "campaign:c1",
        "focus": {"kind": "none", "sessionId": None},
        "admissibility": "gm",
        "revision_pin": None,
    }
    payload.update(overrides)
    return HermesGraphScope(**payload)


def _graph_plugin_activation() -> HermesPluginActivation:
    return HermesPluginActivation(
        plugin_id=TOOLSET_NAME,
        toolsets=(TOOLSET_NAME,),
    )


def test_capability_policy_rejects_unlisted_tool() -> None:
    policy = HermesCapabilityPolicy(
        enabled_toolsets=(TOOLSET_NAME,),
        enabled_tool_names=("expand_graph_retrieval",),
        graph_scope=_default_scope(),
        plugin_activations=(_graph_plugin_activation(),),
        tool_rules=(
            HermesToolCapabilityRule(
                tool_name="expand_graph_retrieval",
                require_graph_scope=False,
                allowed_effects=frozenset({"read"}),
            ),
        ),
    )
    payload, denied = apply_capability_policy_to_arguments(
        "read_graph_source",
        {
            "schema": "dmb_read_graph_source_request_v1",
            "retrievalSessionId": "sess:1",
            "anchorIds": ["source-anchor:v1:example"],
        },
        policy=policy,
    )
    assert payload is None
    assert denied is not None
    assert json.loads(denied)["code"] == "hermes_tool_not_permitted"


def test_isolated_home_config_pins_openai_not_anthropic(tmp_path: Path) -> None:
    from apps.live_control_server.services.hermes_graph_agent import (
        _prepare_isolated_hermes_home,
    )

    home = tmp_path / "isolated"
    _prepare_isolated_hermes_home(
        home,
        enabled_plugin_ids=["dungeonbuddy_graph"],
        model="gpt-5.4-mini",
        provider="openai-api",
        base_url="https://api.openai.com/v1",
    )
    raw = yaml.safe_load((home / "config.yaml").read_text(encoding="utf-8"))
    assert raw["model"]["provider"] == "openai-api"
    assert raw["model"]["default"] == "gpt-5.4-mini"
    assert "anthropic" not in json.dumps(raw).lower()
    assert "openrouter" not in json.dumps(raw).lower()


def test_summarize_uses_pr010a_edge_id_and_top_level_anchor_id() -> None:
    retrieval = WorldGraphRetrievalResult(
        operation="neighborhood",
        outcome="enough",
        matched_node_ids=["node:a"],
        relationships=[
            WorldGraphRetrievalRelationship(
                edge_id="edge:real-1",
                source_node_id="node:a",
                target_node_id="node:b",
                predicate="related_to",
                label="related",
            )
        ],
        source_anchors=[
            WorldGraphSourceAnchor(
                anchor_id="source-anchor:v1:from-list",
                revision_id="rev:1",
                evidence_ref_id="ev:1",
                source_artifact_id="art:1",
                source_domain="recap",
                readable=True,
                locator_kind="heading",
            )
        ],
    )
    summary = _summarize_tool_result(retrieval.model_dump_json(by_alias=True))
    assert summary["relationship_ids"] == ["edge:real-1"]
    assert summary["source_anchor_ids"] == ["source-anchor:v1:from-list"]
    assert summary["is_error"] is False

    anchor_read = WorldGraphSourceAnchorReadResult(
        outcome="enough",
        anchor_id="source-anchor:v1:top-level",
        content="/secret/body must not be retained by summarizer consumers",
    )
    wire = json.loads(anchor_read.model_dump_json(by_alias=True))
    assert "sourceAnchors" not in wire or wire.get("sourceAnchors") in (None, [])
    assert wire["anchorId"] == "source-anchor:v1:top-level"
    anchor_summary = _summarize_tool_result(json.dumps(wire))
    assert anchor_summary["source_anchor_ids"] == ["source-anchor:v1:top-level"]
    assert anchor_summary["retrieval_schema"] == "dmb_world_graph_source_anchor_read_v1"


def test_no_subprocess_or_direct_openai_loop_in_production_modules() -> None:
    for path in (PLUGIN_MODULE, AGENT_MODULE):
        imported = _collect_imports(path)
        source = path.read_text(encoding="utf-8")
        for token in FORBIDDEN_IMPORT_TOKENS:
            assert token not in imported
            assert not any(
                token == name or name.startswith(f"{token}.") for name in imported
            )
        assert "openai" not in imported
        assert "OpenAI(" not in source
        assert "import subprocess" not in source
        assert "from subprocess" not in source
        assert "Popen(" not in source
        assert "--oneshot" not in source


def test_policy_structure_requires_one_rule_per_enabled_tool() -> None:
    from graph_memory.hermes_graph_plugin import validate_capability_policy_structure

    bad = HermesCapabilityPolicy(
        enabled_toolsets=(TOOLSET_NAME,),
        enabled_tool_names=("expand_graph_retrieval", "read_graph_source"),
        graph_scope=_default_scope(),
        plugin_activations=(_graph_plugin_activation(),),
        tool_rules=(
            HermesToolCapabilityRule(
                tool_name="expand_graph_retrieval",
                require_graph_scope=False,
                allowed_effects=frozenset({"read"}),
            ),
        ),
    )
    assert validate_capability_policy_structure(bad) == (
        "hermes_capability_policy_rule_name_mismatch"
    )


def test_conversation_only_policy_is_toolless_and_graph_policy_still_requires_scope() -> (
    None
):
    from dataclasses import replace

    from graph_memory.hermes_graph_plugin import validate_capability_policy_structure

    conversation = default_conversation_only_capability_policy()
    assert validate_capability_policy_structure(conversation) is None
    assert (
        validate_capability_policy_structure(
            replace(conversation, enabled_tool_names=("expand_graph_retrieval",))
        )
        == "hermes_conversation_policy_has_capabilities"
    )
    graph = default_graph_only_capability_policy(_default_scope())
    assert validate_capability_policy_structure(replace(graph, graph_scope=None)) == (
        "hermes_capability_policy_graph_scope_required"
    )


SYNTH_PLUGIN_KEY = "campaign-utilities/probe"
SYNTH_MANIFEST_NAME = "campaign_utilities"
SYNTH_TOOLSET = "campaign_weather"
SYNTH_TOOL_NAME = "synth_weather_ping"


def test_policy_rule_toolset_must_be_enabled() -> None:
    from graph_memory.hermes_graph_plugin import validate_capability_policy_structure

    bad = HermesCapabilityPolicy(
        enabled_toolsets=(TOOLSET_NAME,),
        enabled_tool_names=("expand_graph_retrieval",),
        graph_scope=_default_scope(),
        plugin_activations=(_graph_plugin_activation(),),
        tool_rules=(
            HermesToolCapabilityRule(
                tool_name="expand_graph_retrieval",
                toolset="other_plugin",
                require_graph_scope=False,
                allowed_effects=frozenset({"read"}),
            ),
        ),
    )
    assert validate_capability_policy_structure(bad) == (
        "hermes_capability_policy_rule_toolset_mismatch"
    )


def test_policy_plugin_activations_must_cover_enabled_toolsets() -> None:
    from graph_memory.hermes_graph_plugin import validate_capability_policy_structure

    bad = HermesCapabilityPolicy(
        enabled_toolsets=(TOOLSET_NAME, "campaign_weather"),
        enabled_tool_names=("expand_graph_retrieval",),
        graph_scope=_default_scope(),
        plugin_activations=(_graph_plugin_activation(),),
        tool_rules=(
            HermesToolCapabilityRule(
                tool_name="expand_graph_retrieval",
                toolset=TOOLSET_NAME,
                require_graph_scope=False,
                allowed_effects=frozenset({"read"}),
            ),
        ),
    )
    assert validate_capability_policy_structure(bad) == (
        "hermes_capability_policy_plugin_toolset_mismatch"
    )


def test_default_policy_exposes_declare_conversation_context_tool() -> None:
    policy = default_graph_only_capability_policy(_default_scope())
    assert DECLARE_CONVERSATION_CONTEXT_TOOL_NAME in policy.enabled_tool_names
    assert policy.rule_for(DECLARE_CONVERSATION_CONTEXT_TOOL_NAME) is not None
    assert (
        policy.rule_for(DECLARE_CONVERSATION_CONTEXT_TOOL_NAME).require_graph_scope
        is False
    )


def test_declare_conversation_context_tool_returns_bounded_ack() -> None:
    payload = json.loads(
        execute_hermes_graph_interaction_tool_json(
            DECLARE_CONVERSATION_CONTEXT_TOOL_NAME,
            {},
        )
    )
    assert payload == {
        "schema": DECLARE_CONVERSATION_CONTEXT_ACK_SCHEMA,
        "scope": "conversation_context",
    }


def test_derive_answer_scope_requires_declare_without_graph_tools() -> None:
    declare_only = [
        HermesGraphToolEvent(
            tool_name=DECLARE_CONVERSATION_CONTEXT_TOOL_NAME,
            state="completion",
        )
    ]
    assert _derive_answer_scope(declare_only) == "conversation_context"

    with_graph = [
        HermesGraphToolEvent(tool_name="expand_graph_retrieval", state="completion"),
        HermesGraphToolEvent(
            tool_name=DECLARE_CONVERSATION_CONTEXT_TOOL_NAME,
            state="completion",
        ),
    ]
    assert _derive_answer_scope(with_graph) == "graph"

    no_tools: list[HermesGraphToolEvent] = []
    assert _derive_answer_scope(no_tools) is None


def test_turn_result_wire_round_trips_answer_scope() -> None:
    from apps.live_control_server.services.hermes_graph_agent_contract import (
        HermesGraphAgentTurnResult,
    )

    result = HermesGraphAgentTurnResult(
        status="ok",
        final_response="Summary of this chat.",
        messages=[],
        hermes_session_id="sess-1",
        tool_events=[],
        answer_scope="conversation_context",
    )
    wire = serialize_hermes_graph_agent_turn_result(result)
    assert wire["answerScope"] == "conversation_context"
    restored = deserialize_hermes_graph_agent_turn_result(wire)
    assert restored.answer_scope == "conversation_context"


def test_query_threat_mechanics_hydration_tool_is_registered_and_scoped(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from apps.live_control_server.services.hermes_graph_interaction_tools import (
        QUERY_THREAT_MECHANICS_HYDRATION_TOOL_NAME,
    )
    from graph_memory.hermes_graph_plugin import (
        apply_capability_policy_to_arguments,
        default_graph_only_capability_policy,
        set_active_capability_policy,
        reset_active_capability_policy,
    )

    names = [
        item["function"]["name"] for item in hermes_model_visible_tool_definitions()
    ]
    assert QUERY_THREAT_MECHANICS_HYDRATION_TOOL_NAME in names
    assert names == list(ORDERED_MODEL_VISIBLE_TOOL_NAMES)

    scope = HermesGraphScope(
        world_id="world_eldyrwild",
        campaign_id="campaign_eldyrwild",
        focus={"kind": "none"},
        admissibility="gm",
        revision_pin="rev_graph_pin_001",
    )
    policy = default_graph_only_capability_policy(scope)
    token = set_active_capability_policy(policy)
    try:
        payload, denied = apply_capability_policy_to_arguments(
            QUERY_THREAT_MECHANICS_HYDRATION_TOOL_NAME,
            {"queryText": "Float Goat"},
        )
        assert denied is None
        assert payload is not None
        assert payload["worldId"] == "world_eldyrwild"
        assert payload["campaignId"] == "campaign_eldyrwild"
        assert payload["scopeMode"] == "campaign"
        assert payload["revisionPin"] == "rev_graph_pin_001"
        assert payload["queryText"] == "Float Goat"
    finally:
        reset_active_capability_policy(token)


def test_graph_tool_scope_rejects_model_supplied_world_and_campaign() -> None:
    from apps.live_control_server.services.hermes_graph_interaction_tools import (
        QUERY_THREAT_MECHANICS_HYDRATION_TOOL_NAME,
    )

    scope = HermesGraphScope(
        world_id="of-conks-j1-fresh-rehearsal",
        campaign_id="",
        focus={"kind": "none"},
        admissibility="gm",
        revision_pin="rev:22ef509825ee1048efc73a1a1aa4a60c",
        scope_mode="world",
    )
    payload, denied = apply_capability_policy_to_arguments(
        QUERY_THREAT_MECHANICS_HYDRATION_TOOL_NAME,
        {
            "queryText": "Hempholm",
            "worldId": "world:foreign",
            "campaignId": "campaign:foreign",
            "scopeMode": "campaign",
            "revisionPin": "revision:foreign",
        },
        policy=default_graph_only_capability_policy(scope),
    )
    assert denied is None
    assert payload is not None
    assert payload["worldId"] == scope.world_id
    assert payload["campaignId"] == ""
    assert payload["scopeMode"] == "world"
    assert payload["revisionPin"] == scope.revision_pin


HERMES_OBSERVER_PRIVACY_SENTINEL = "HERMES-OBSERVER-SECRET-BODY-7a1e"


def test_request_budget_guard_bounds_full_openai_request_and_output_reserve():
    payload = {
        "model": "synthetic-model",
        "messages": [
            {"role": "system", "content": "instruction"},
            {"role": "user", "content": "question"},
        ],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "expand_graph",
                    "parameters": {
                        "type": "object",
                        "properties": {"depth": {"type": "integer"}},
                    },
                },
            }
        ],
        "max_completion_tokens": 2048,
    }
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )

    def count_nodes(value: Any) -> int:
        if isinstance(value, dict):
            return 1 + sum(count_nodes(child) for child in value.values())
        if isinstance(value, list):
            return 1 + sum(count_nodes(child) for child in value)
        return 0

    request_bytes = len(encoded.encode("utf-8"))
    input_upper_bound = request_bytes + 64 * (1 + count_nodes(payload))
    policy = {
        "provider": "openai-api",
        "model": "synthetic-model",
        "apiMode": "chat_completions",
        "estimator": "utf8_json_bytes_plus_64_per_node_v1",
        "contextLimitTokens": input_upper_bound + 2048,
        "outputReserveTokens": 2048,
    }
    view = SimpleNamespace(
        provider="openai-api",
        model="synthetic-model",
        api_mode="chat_completions",
        payload_json=encoded,
        payload_utf8_bytes=request_bytes,
    )
    guard = _request_budget_guard(policy)
    assert guard(view) is True

    policy["contextLimitTokens"] -= 1
    assert _request_budget_guard(policy)(view) is False


def test_request_budget_guard_requires_parent_authorization_after_budget_check():
    payload = {
        "model": "synthetic-model",
        "messages": [{"role": "user", "content": "question"}],
        "max_completion_tokens": 16,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    input_upper = len(encoded.encode()) + 64 * 4
    policy = {
        "provider": "openai-api",
        "model": "synthetic-model",
        "apiMode": "chat_completions",
        "estimator": "utf8_json_bytes_plus_64_per_node_v1",
        "contextLimitTokens": input_upper + 16,
        "outputReserveTokens": 16,
    }
    view = SimpleNamespace(
        provider="openai-api",
        model="synthetic-model",
        api_mode="chat_completions",
        payload_json=encoded,
        payload_utf8_bytes=len(encoded.encode()),
    )
    authorized: list[Any] = []
    guard = _request_budget_guard(
        policy,
        on_provider_authorization=lambda actual: authorized.append(actual) or True,
    )
    assert guard(view) is True
    assert authorized == [view]

    policy["contextLimitTokens"] = input_upper + 15
    assert (
        _request_budget_guard(
            policy,
            on_provider_authorization=lambda _actual: pytest.fail(
                "over-budget request reached parent authorization"
            ),
        )(view)
        is False
    )


def test_native_capture_binds_authorized_request_before_sdk_dispatch():
    from apps.live_control_server.services.native_rules_capture import (
        NativeReplyCapture,
    )

    payload = {
        "model": "synthetic-model",
        "messages": [{"role": "user", "content": "question"}],
        "max_completion_tokens": 16,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    digest = __import__("hashlib").sha256(encoded.encode()).hexdigest()
    view = SimpleNamespace(
        provider="openai-api",
        model="synthetic-model",
        api_mode="chat_completions",
        payload_json=encoded,
        payload_utf8_bytes=len(encoded.encode()),
        payload_sha256=digest,
    )
    input_upper = len(encoded.encode()) + 64 * 4
    policy = {
        "provider": "openai-api",
        "model": "synthetic-model",
        "apiMode": "chat_completions",
        "estimator": "utf8_json_bytes_plus_64_per_node_v1",
        "contextLimitTokens": input_upper + 16,
        "outputReserveTokens": 16,
    }
    capture = NativeReplyCapture(lambda _reply: True)
    assert capture.register(SimpleNamespace(_hooks={}))

    def authorize(_view):
        return True

    authorize.last_authorization_id = "turn:1"
    agent = SimpleNamespace(_current_api_request_id="turn:api:1")
    guard = _request_budget_guard(
        policy, on_provider_authorization=authorize, native_capture=capture
    )
    guard.bind_agent.append(agent)

    assert guard(view) is True
    assert capture.pending == (
        "turn:1",
        "turn:api:1",
        "openai-api",
        "synthetic-model",
        "chat_completions",
        digest,
    )

    capture.close()


def test_native_capture_failure_vetoes_followup_provider_request():
    from apps.live_control_server.services.native_rules_capture import (
        NativeReplyCapture,
    )

    capture = NativeReplyCapture(lambda _reply: True)
    assert capture.register(SimpleNamespace(_hooks={}))
    assert capture.bind(
        SimpleNamespace(
            provider="openai-api",
            model="synthetic-model",
            api_mode="chat_completions",
            payload_sha256="a" * 64,
        ),
        authorization_id="turn:1",
        api_request_id="turn:api:1",
    )
    assert capture.on_post_api_request(
        api_request_id="turn:api:1",
        model="synthetic-model",
        api_mode="chat_completions",
        finish_reason="length",
        assistant_message=SimpleNamespace(
            role="assistant", content="partial", tool_calls=None
        ),
    )
    assert capture.failure == "provider_output_incomplete"
    payload = {
        "model": "synthetic-model",
        "messages": [{"role": "user", "content": "question"}],
        "max_completion_tokens": 16,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    input_upper = len(encoded.encode()) + 64 * 4
    policy = {
        "provider": "openai-api",
        "model": "synthetic-model",
        "apiMode": "chat_completions",
        "estimator": "utf8_json_bytes_plus_64_per_node_v1",
        "contextLimitTokens": input_upper + 16,
        "outputReserveTokens": 16,
    }
    view = SimpleNamespace(
        provider="openai-api",
        model="synthetic-model",
        api_mode="chat_completions",
        payload_json=encoded,
        payload_utf8_bytes=len(encoded.encode()),
        payload_sha256="b" * 64,
    )
    guard = _request_budget_guard(
        policy,
        on_provider_authorization=lambda _view: pytest.fail(
            "failed capture reached parent"
        ),
        native_capture=capture,
    )
    assert guard(view) is False
    assert guard.guard_state["last_rejection_reason"] == "native_reply_capture_failed"
    capture.close()


def test_parent_graph_broker_blocks_child_fallback_and_returns_parent_packet(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, dict[str, Any]]] = []
    packet = {"retrieval_session_id": "parent-session", "candidates": []}
    broker_token = graph_plugin.set_parent_graph_broker(
        lambda name, args: (
            calls.append((name, dict(args))) or '{"status":"ok"}',
            packet,
        ),
        required=True,
    )
    policy_token = set_active_capability_policy(
        default_graph_only_capability_policy(
            HermesGraphScope(
                world_id="native-world-1",
                campaign_id="",
                focus={"kind": "none", "sessionId": None},
                admissibility="gm",
                revision_pin="revision-1",
                scope_mode="world",
            )
        )
    )
    monkeypatch.setattr(
        graph_plugin,
        "execute_hermes_graph_interaction_tool_json",
        lambda *_args, **_kwargs: pytest.fail(
            "parent-required mode used child-local Graph"
        ),
    )
    try:
        expand = graph_plugin._handler_for("expand_graph_retrieval")
        result = expand({"query": "find the gate"})
        assert result == '{"status":"ok"}'
        assert calls and calls[0][0] == "expand_graph_retrieval"
        assert graph_plugin.get_parent_retrieval_session_packet() == packet

        read_source = graph_plugin._handler_for("read_graph_source")
        assert read_source({"sourceAnchorId": "anchor-1"}) == '{"status":"ok"}'
        assert calls[-1][0] == "read_graph_source"
        assert graph_plugin.get_parent_retrieval_session_packet() == packet
    finally:
        reset_active_capability_policy(policy_token)
        graph_plugin.reset_parent_graph_broker(broker_token)


def test_related_recap_tool_is_registered_only_with_parent_read_policy() -> None:
    definitions = hermes_model_visible_tool_definitions()
    recap = next(
        item
        for item in definitions
        if item["function"]["name"] == "read_related_recap_context"
    )
    assert set(recap["function"]["parameters"]["required"]) >= {
        "targetKind",
        "targetId",
        "evidenceRefIds",
    }
    base = default_graph_only_capability_policy(_default_scope())
    assert "read_related_recap_context" not in base.enabled_tool_names
    rule = HermesToolCapabilityRule(
        tool_name="read_related_recap_context",
        toolset=TOOLSET_NAME,
        require_graph_scope=False,
        allowed_effects=frozenset({"read"}),
    )
    parent = replace(
        base,
        enabled_tool_names=(*base.enabled_tool_names, "read_related_recap_context"),
        tool_rules=(*base.tool_rules, rule),
    )
    called: list[tuple[str, dict[str, Any]]] = []
    broker_token = graph_plugin.set_parent_graph_broker(
        lambda name, args: (
            called.append((name, dict(args)))
            or '{"schema":"dmb_related_recap_context_read_v2"}',
            None,
        ),
        required=True,
    )
    policy_token = set_active_capability_policy(parent)
    session_token = set_active_retrieval_session_id("session:one")
    try:
        response = graph_plugin._handler_for("read_related_recap_context")(
            {
                "targetKind": "assertion",
                "targetId": "assertion:one",
                "evidenceRefIds": ["evidence:one"],
            }
        )
        assert json.loads(response)["schema"] == "dmb_related_recap_context_read_v2"
        assert called[0][0] == "read_related_recap_context"
        assert called[0][1]["retrievalSessionId"] == "session:one"
    finally:
        graph_plugin.reset_active_retrieval_session_id(session_token)
        reset_active_capability_policy(policy_token)
        graph_plugin.reset_parent_graph_broker(broker_token)


def test_request_budget_guard_accepts_codex_responses_envelope():
    payload = {
        "model": "synthetic-model",
        "instructions": "Use the available graph tools.",
        "input": [
            {
                "type": "message",
                "role": "user",
                "content": [{"type": "input_text", "text": "question"}],
            }
        ],
        "tools": [
            {
                "type": "function",
                "name": "expand_graph",
                "parameters": {"type": "object"},
            }
        ],
        "max_output_tokens": 100,
    }
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    view = SimpleNamespace(
        provider="openai-api",
        model="synthetic-model",
        api_mode="codex_responses",
        payload_json=encoded,
        payload_utf8_bytes=len(encoded.encode("utf-8")),
    )
    policy = {
        "provider": "openai-api",
        "model": "synthetic-model",
        "apiMode": "codex_responses",
        "estimator": "utf8_json_bytes_plus_64_per_node_v1",
        "contextLimitTokens": 32768,
        "outputReserveTokens": 100,
    }
    assert _request_budget_guard(policy)(view) is True


def test_request_budget_guard_reserves_fourth_attempt_for_toolless_final():
    policy = {
        "provider": "openai-api",
        "model": "synthetic-model",
        "apiMode": "codex_responses",
        "estimator": "utf8_json_bytes_plus_64_per_node_v1",
        "contextLimitTokens": 32768,
        "outputReserveTokens": 100,
        "maxProviderAttempts": 4,
        "maxToolCapableAttempts": 3,
        "maxGraphOperations": 8,
    }
    tool = {
        "type": "function",
        "name": "expand_graph",
        "parameters": {"type": "object"},
    }

    def view(tools: list[dict[str, Any]]) -> Any:
        payload = {
            "model": "synthetic-model",
            "input": [{"role": "user", "content": "question"}],
            "tools": tools,
            "max_output_tokens": 100,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return SimpleNamespace(
            provider="openai-api",
            model="synthetic-model",
            api_mode="codex_responses",
            payload_json=encoded,
            payload_utf8_bytes=len(encoded.encode()),
        )

    authorized: list[Any] = []
    guard = _request_budget_guard(
        policy,
        on_provider_authorization=lambda item: authorized.append(item) or True,
        on_provider_lifecycle=lambda _event: True,
    )
    agent = SimpleNamespace(tools=[tool])
    guard.bind_agent.append(agent)
    for sequence in range(1, 4):
        assert guard(view([tool])) is True
        assert guard.provider_lifecycle({"transition": "response_received"}) is True
        assert agent.tools == ([] if sequence == 3 else [tool])
    assert guard(view([tool])) is False
    assert (
        guard.guard_state["last_rejection_reason"] == "final_answer_requires_no_tools"
    )
    assert len(authorized) == 3
    assert guard(view([])) is True
    assert guard(view([])) is False
    assert (
        guard.guard_state["last_rejection_reason"] == "provider_attempt_limit_exhausted"
    )
    assert len(authorized) == 4


def test_full_saved_plan_and_source_excerpt_fit_reserved_final_envelope() -> None:
    from apps.live_control_server.services.agent_turn_service import _json_node_count

    policy = {
        "provider": "openai-api",
        "model": "gpt-6-luna",
        "apiMode": "codex_responses",
        "estimator": "utf8_json_bytes_plus_64_per_node_v1",
        "contextLimitTokens": 1_050_000,
        "outputReserveTokens": 2048,
        "maxProviderAttempts": 4,
        "maxToolCapableAttempts": 3,
        "maxGraphOperations": 8,
    }
    plan = "# Committed Plan\n" + "P" * 50_000
    source_excerpt = "S" * 12_000
    read_tool = {
        "type": "function",
        "name": "read_graph_source",
        "parameters": {"type": "object"},
    }
    input_items = [
        {"role": "user", "content": plan},
        {
            "type": "function_call",
            "call_id": "read-1",
            "name": "read_graph_source",
            "arguments": '{"anchorIds":["anchor:one"]}',
        },
        {"type": "function_call_output", "call_id": "read-1", "output": source_excerpt},
    ]

    def view(tools: list[dict[str, Any]]) -> Any:
        payload = {
            "model": "gpt-6-luna",
            "input": input_items,
            "tools": tools,
            "max_output_tokens": 2048,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return SimpleNamespace(
            provider="openai-api",
            model="gpt-6-luna",
            api_mode="codex_responses",
            payload_json=encoded,
            payload_utf8_bytes=len(encoded.encode()),
        )

    authorized: list[Any] = []
    guard = _request_budget_guard(
        policy,
        on_provider_authorization=lambda item: authorized.append(item) or True,
        on_provider_lifecycle=lambda _event: True,
    )
    agent = SimpleNamespace(tools=[read_tool])
    guard.bind_agent.append(agent)
    for _ in range(3):
        assert guard(view([read_tool])) is True
        assert guard.provider_lifecycle({"transition": "response_received"}) is True
    assert agent.tools == []
    assert guard(view([])) is True
    assert len(authorized) == 4
    assert all(
        item.payload_utf8_bytes
        + 64 * (1 + _json_node_count(json.loads(item.payload_json)))
        + policy["outputReserveTokens"]
        <= policy["contextLimitTokens"]
        for item in authorized
    )


def test_graph_operation_reservation_preflights_remaining_budget():
    broker_calls: list[str] = []

    def broker(name: str, _arguments: Any) -> tuple[str, None]:
        broker_calls.append(name)
        if len(broker_calls) == 1:
            return (
                '{"schema":"dmb_world_graph_retrieval_error_v1",'
                '"code":"graph_revision_conflict","statusCode":409}',
                None,
            )
        return '{"schema":"dmb_world_graph_retrieval_result_v1"}', None

    reservation = _GraphOperationReservation(2, broker)
    agent = SimpleNamespace(tools=[{"name": "expand_graph_retrieval"}])
    reservation.agents.append(agent)
    assert json.loads(reservation("expand_graph_retrieval", {})[0])["schema"] == (
        "dmb_world_graph_retrieval_error_v1"
    )
    assert reservation.count == 0
    assert agent.tools
    reservation("expand_graph_retrieval", {})
    assert reservation.count == 1
    reservation("expand_graph_retrieval", {})
    assert reservation.count == 2
    assert agent.tools == []
    denied = json.loads(reservation("expand_graph_retrieval", {})[0])
    assert denied["code"] == "graph_operation_over_budget"
    assert len(broker_calls) == 3

    normalized_calls: list[str] = []

    def normalized_uncertainty(name: str, _arguments: Any) -> tuple[str, None]:
        normalized_calls.append(name)
        # Exact safe envelope emitted by SERVER.broker_graph_operation when
        # an admission/persistence exception is caught and normalized.
        return (
            '{"schema":"dmb_world_graph_retrieval_error_v1",'
            '"code":"graph_operation_unavailable",'
            '"message":"Parent Graph expansion could not be admitted.",'
            '"statusCode":503,"diagnostics":[]}',
            None,
        )

    normalized = _GraphOperationReservation(8, normalized_uncertainty)
    normalized_agent = SimpleNamespace(tools=[{"name": "expand_graph_retrieval"}])
    normalized.agents.append(normalized_agent)
    returned = json.loads(normalized("expand_graph_retrieval", {})[0])
    assert returned["code"] == "graph_operation_unavailable"
    assert normalized.indeterminate is True
    assert normalized_agent.tools == []

    context_calls: list[str] = []
    context = _GraphOperationReservation(
        1,
        lambda name, _arguments: (
            context_calls.append(name)
            or '{"schema":"dmb_related_recap_context_read_v2","outcome":"enough"}',
            None,
        ),
        context_limit=1,
    )
    context("read_related_recap_context", {})
    assert context.context_count == 1
    blocked = json.loads(context("read_related_recap_context", {})[0])
    assert blocked["code"] == "graph_operation_over_budget"
    assert context_calls == ["read_related_recap_context"]
    authorized: list[Any] = []
    guard = _request_budget_guard(
        {
            "provider": "openai-api",
            "model": "synthetic-model",
            "apiMode": "chat_completions",
            "estimator": "utf8_json_bytes_plus_64_per_node_v1",
            "contextLimitTokens": 32768,
            "outputReserveTokens": 100,
            "maxProviderAttempts": 4,
            "maxToolCapableAttempts": 3,
            "maxGraphOperations": 8,
        },
        on_provider_authorization=lambda view: authorized.append(view) or True,
        graph_outcome_indeterminate=lambda: normalized.indeterminate,
    )
    payload = json.dumps(
        {
            "model": "synthetic-model",
            "messages": [{"role": "user", "content": "final answer"}],
            "max_completion_tokens": 100,
        }
    )
    view = SimpleNamespace(
        provider="openai-api",
        model="synthetic-model",
        api_mode="chat_completions",
        payload_json=payload,
        payload_utf8_bytes=len(payload.encode()),
    )
    assert guard(view) is False
    assert guard.guard_state["last_rejection_reason"] == "graph_operation_indeterminate"
    assert authorized == []
    assert json.loads(normalized("expand_graph_retrieval", {})[0])["code"] == (
        "graph_operation_indeterminate"
    )
    assert normalized_calls == ["expand_graph_retrieval"]

    uncertain_agent = SimpleNamespace(tools=[{"name": "expand_graph_retrieval"}])

    def uncertain_broker(_name: str, _arguments: Any) -> tuple[str, None]:
        raise RuntimeError("parent admission outcome unknown")

    uncertain = _GraphOperationReservation(2, uncertain_broker)
    uncertain.agents.append(uncertain_agent)
    with pytest.raises(RuntimeError, match="outcome unknown"):
        uncertain("expand_graph_retrieval", {})
    assert uncertain_agent.tools == []
    assert json.loads(uncertain("expand_graph_retrieval", {})[0])["code"] == (
        "graph_operation_indeterminate"
    )


@pytest.mark.parametrize(
    "change",
    [
        {"include": ["reasoning.encrypted_content"]},
        {"input": [{"type": "reasoning", "encrypted_content": "opaque"}]},
        {
            "input": [
                {
                    "type": "message",
                    "role": "assistant",
                    "status": {"unknown": "value"},
                    "content": [{"type": "output_text", "text": "answer"}],
                }
            ]
        },
        {
            "input": [
                {
                    "type": "message",
                    "role": "assistant",
                    "id": {"unknown": "value"},
                    "content": [{"type": "output_text", "text": "answer"}],
                }
            ]
        },
        {
            "input": [
                {
                    "type": "message",
                    "role": "assistant",
                    "phase": {"unknown": "value"},
                    "content": [{"type": "output_text", "text": "answer"}],
                }
            ]
        },
        {
            "input": [
                {
                    "type": "message",
                    "role": "assistant",
                    "phase": "notification",
                    "content": [{"type": "output_text", "text": "answer"}],
                }
            ]
        },
        {
            "input": [
                {
                    "type": "function_call",
                    "call_id": "call-1",
                    "name": "expand_graph",
                    "arguments": "{}",
                    "status": {"unknown": "value"},
                }
            ]
        },
        {"reasoning": {"effort": {"unknown": "value"}}},
        {"reasoning": {"summary": {"unknown": "value"}}},
    ],
)
def test_request_budget_guard_rejects_opaque_reasoning_and_malformed_responses_fields(
    change: dict[str, Any],
):
    payload = {
        "model": "synthetic-model",
        "instructions": "Use graph tools.",
        "input": [
            {
                "type": "message",
                "role": "assistant",
                "id": "msg_assistant_1",
                "phase": "commentary",
                "status": "completed",
                "content": [{"type": "output_text", "text": "visible"}],
            }
        ],
        "tools": [],
        "max_output_tokens": 100,
    }
    payload.update(change)
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    view = SimpleNamespace(
        provider="openai-api",
        model="synthetic-model",
        api_mode="codex_responses",
        payload_json=encoded,
        payload_utf8_bytes=len(encoded.encode("utf-8")),
    )
    assert (
        _request_budget_guard(
            {
                "provider": "openai-api",
                "model": "synthetic-model",
                "apiMode": "codex_responses",
                "estimator": "utf8_json_bytes_plus_64_per_node_v1",
                "contextLimitTokens": 100_000,
                "outputReserveTokens": 100,
            }
        )(view)
        is False
    )


@pytest.mark.parametrize(
    ("policy_change", "payload_change"),
    [
        ({"provider": "other"}, {}),
        ({"apiMode": "unknown"}, {}),
        (
            {},
            {
                "messages": [
                    {
                        "role": "user",
                        "content": [{"type": "input_image", "image_url": "x"}],
                    }
                ]
            },
        ),
        (
            {},
            {
                "messages": [
                    {
                        "role": "user",
                        "content": [{"type": "input_file", "file_id": "file-x"}],
                    }
                ]
            },
        ),
        (
            {},
            {
                "messages": [
                    {"role": "user", "content": [{"type": "text_blob", "text": "x"}]}
                ]
            },
        ),
        ({}, {"previous_response_id": "resp_remote"}),
        ({}, {"tools": [{"type": "web_search_preview"}]}),
        ({}, {"unknown_extension": True}),
        ({}, {"max_completion_tokens": True}),
        (
            {},
            {
                "messages": [
                    {
                        "role": "user",
                        "name": {"unknown": "value"},
                        "content": "question",
                    }
                ]
            },
        ),
        (
            {},
            {
                "messages": [
                    {
                        "role": "assistant",
                        "refusal": {"unknown": "value"},
                        "content": "answer",
                    }
                ]
            },
        ),
        ({}, {"reasoning_effort": {"unknown": "value"}}),
        (
            {},
            {
                "tool_choice": {
                    "type": "function",
                    "function": {"name": {"unknown": "value"}},
                }
            },
        ),
    ],
)
def test_request_budget_guard_fails_closed_for_unknown_accounting(
    policy_change: dict[str, Any], payload_change: dict[str, Any]
):
    payload = {
        "model": "synthetic-model",
        "messages": [{"role": "user", "content": "question"}],
        "tools": [],
        "max_completion_tokens": 100,
    }
    payload.update(payload_change)
    encoded = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    view = SimpleNamespace(
        provider="openai-api",
        model="synthetic-model",
        api_mode="chat_completions",
        payload_json=encoded,
        payload_utf8_bytes=len(encoded.encode("utf-8")),
    )
    policy: dict[str, Any] = {
        "provider": "openai-api",
        "model": "synthetic-model",
        "apiMode": "chat_completions",
        "estimator": "utf8_json_bytes_plus_64_per_node_v1",
        "contextLimitTokens": 32768,
        "outputReserveTokens": 100,
    }
    policy.update(policy_change)
    assert _request_budget_guard(policy)(view) is False


def test_pre_dispatch_veto_is_not_reported_as_a_provider_inference_call():
    observer = _ApiObserverCollector()
    observer.on_pre_api_request(api_request_id="turn:api:1", model="synthetic-model")
    observer.discard_pre_dispatch_veto("turn:api:1")

    calls, warnings = observer.finish()
    assert calls == []
    assert warnings == []


@pytest.mark.parametrize("value", [None, False, 1, {}, [], "build", " governed_build"])
def test_graph_read_profile_rejects_invalid_internal_and_ipc_values(value):
    from apps.live_control_server.services.hermes_graph_agent_contract import (
        serialize_hermes_graph_agent_turn_request,
        deserialize_hermes_graph_agent_turn_request,
    )

    with pytest.raises(ValueError):
        HermesGraphAgentTurnRequest(
            question="Hello",
            world_id="world",
            campaign_id="c",
            graph_read_profile=value,
        )
    request = HermesGraphAgentTurnRequest(
        question="Hello", world_id="world", campaign_id="c"
    )
    wire = serialize_hermes_graph_agent_turn_request(request)
    with pytest.raises(ValueError):
        deserialize_hermes_graph_agent_turn_request({**wire, "graphReadProfile": value})


def test_native_rules_prompt_defines_both_unused_and_used_output_contracts():
    from application_state.agent_conversation.rules_authority_policy import rules_capability
    from graph_memory.hermes_graph_plugin import rules_capability_policy
    policy = rules_capability_policy(rules_capability(graph=False))
    request = SimpleNamespace(parent_graph_broker_required=False, request_budget=None,
                              surface_context_block=None)
    prompt = hermes_graph_agent_mod._build_ephemeral_system_prompt(
        policy, request, retrieval_session_packet=None)
    assert "If you do not call lookup_rules, use the ordinary native answer JSON" in prompt
    assert "After any lookup_rules call, including no_evidence, unavailable, denied or over_budget" in prompt
    assert "dmb_rules_mixed_answer_v1" in prompt
    assert "base_output is null for a rules-only answer" in prompt
    assert "support_capsules excerpts are actually in this producing input" in prompt
    assert "category:interpretation|gap|connective" in prompt
    assert "omit support_ids entirely, even when empty" in prompt
    from application_state.agent_conversation.rules_authority_output import parse_answer
    example = prompt.split("A rules-only evidence-gap answer has this exact shape: ", 1)[1].split(". A missing/partial", 1)[0]
    assert parse_answer(example).rules_segments[0].category == "gap"
    assert "domain:base,segment_index:null" in prompt


def test_compact_scope_preserves_exact_initial_packet_and_parent_admission():
    from types import SimpleNamespace
    from apps.live_control_server.services.hermes_graph_agent import _scope_block
    from apps.live_control_server.services.agent_turn_service import _initial_claim_packet_from_view
    policy = default_graph_only_capability_policy(_default_scope())
    session = {
        "candidates": [{"id": "subject:é", "label": "Swamp 中文", "qualifier": "quoted\nprose"}],
        "claim_ledger": [{"claim_id": "claim:1", "text": "Attributed observation", "evidence_ref_ids": ["evidence:" + "a" * 200]}],
        "intent_hint": {"kind": "navigation_only"}, "available_expansions": ["object", "search"],
        "latest_recap_change": {"source_revision": "rev:1", "admitted_recap_excerpt": "Exact café source"},
    }
    rendered = _scope_block(policy, retrieval_session_id="session", retrieval_session=session)
    raw = rendered.split("\n", 1)[1]
    payload = json.loads(raw)
    assert set(payload) == {"worldId", "campaignId", "scopeMode", "focus", "admissibility",
                            "revisionPin", "retrievalSessionId", "initialClaimPacket"}
    assert payload["worldId"] == policy.graph_scope.world_id
    assert payload["revisionPin"] == policy.graph_scope.revision_pin
    assert payload["retrievalSessionId"] == "session"
    assert "\n" not in raw
    assert len(raw.encode()) < len(json.dumps(payload, ensure_ascii=False, indent=2).encode())
    assert payload["initialClaimPacket"]["candidates"] == session["candidates"]
    assert payload["initialClaimPacket"]["claimLedger"] == session["claim_ledger"]
    assert "admittedRecapExcerpt" not in payload["initialClaimPacket"]
    assert "latestRecapChange" not in payload["initialClaimPacket"]
    bootstrap = SimpleNamespace(retrieval_session=SimpleNamespace(project_for_hermes=lambda: session))
    view = SimpleNamespace(api_mode="codex_responses", payload_json=json.dumps({"instructions": rendered}))
    assert _initial_claim_packet_from_view(view, bootstrap) == payload["initialClaimPacket"]


@pytest.mark.parametrize("broker", [False, True])
def test_source_bundle_advertisement_follows_actual_broker(broker):
    from apps.live_control_server.services.hermes_graph_interaction_tools import (
        hermes_graph_interaction_tool_definitions, project_graph_read_tools,
    )
    original = hermes_graph_interaction_tool_definitions()
    projected = project_graph_read_tools(original, "world_graph", parent_broker_available=broker)
    expand = next(d["function"] for d in projected if d["function"]["name"] == "expand_graph_retrieval")
    assert ("includeSources" in expand["parameters"]["properties"]) == broker
    assert ("prefer includeSources=true" in expand["description"]) == broker
    assert ("use object expansion then read_graph_source" in expand["description"]) != broker
    catalog_expand = next(d["function"] for d in original if d["function"]["name"] == "expand_graph_retrieval")
    assert "includeSources" in catalog_expand["parameters"]["properties"]


def test_q01_overview_and_batch_source_read_trace_normalization():
    from apps.live_control_server.services.hermes_graph_agent import _summarize_tool_result
    overview = _summarize_tool_result(json.dumps({
        "schema": "dmb_graph_tool_overview_v1", "outcome": "enough",
        "view": {"nodes": [{"nodeId": "item:sample"}],
                 "relationships": [{"edgeId": "edge:one"}],
                 "sourceAnchors": [{"anchorId": "anchor:one"}]},
    }))
    # These trace summaries are intentionally not the recovery/grounding owner.
    assert overview["outcome"] == "enough"
    assert overview["matched_node_ids"] == []
    assert overview["relationship_ids"] == []
    assert overview["source_anchor_ids"] == []
    read = _summarize_tool_result(json.dumps({
        "schema": "dmb_read_graph_source_batch_v1", "reads": [{
            "schema": "dmb_world_graph_source_anchor_read_v1", "anchorId": "anchor:one",
            "outcome": "enough", "content": "Synthetic source passage.",
            "snapshot": {"revisionId": "rev:exact"},
        }],
    }))
    # Batch status belongs to individual reads; do not fabricate a top-level verdict.
    assert read["outcome"] is None
    assert read["source_anchor_ids"] == ["anchor:one"]
    receipt = read["source_read_metadata"]["sourceRead0"]
    assert receipt["opened"] == "true"
    assert receipt["graph_revision"] == "rev:exact"


@pytest.mark.parametrize("api_mode,cap_key",[("chat_completions","max_completion_tokens"),("codex_responses","max_output_tokens")])
def test_request_budget_guard_allows_omitted_cap_but_rejects_reintroduced_ceiling(api_mode,cap_key):
    from types import SimpleNamespace
    policy=dict(schema='dmb_agent_request_budget_uncapped_v1',provider='openai-api',
        model='synthetic-model',apiMode=api_mode,estimator='utf8_json_bytes_plus_64_per_node_v1',
        contextLimitTokens=None,outputReserveTokens=0,maxProviderAttempts=None,
        maxToolCapableAttempts=None,maxGraphOperations=None)
    payload={'model':'synthetic-model','tools':[]}
    payload.update({'messages':[{'role':'user','content':'Question'}]} if api_mode=='chat_completions'
        else {'input':[{'role':'user','content':'Question'}]})
    def view(value):
        raw=json.dumps(value)
        return SimpleNamespace(provider='openai-api',model='synthetic-model',api_mode=api_mode,
            payload_json=raw,payload_utf8_bytes=len(raw.encode()))
    assert _request_budget_guard(policy)(view(payload)) is True
    assert _request_budget_guard(policy)(view(payload | {cap_key:4096})) is False


def test_locked_buddy_does_not_register_or_require_an_agent_plugin():
    from importlib.metadata import entry_points
    import tomllib

    project = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text())["project"]
    assert not any(item.startswith("hermes-agent") for item in project["dependencies"])
    assert not entry_points(group="hermes_agent.plugins", name="dungeonbuddy_graph")


def test_direct_discussion_cannot_read_graph_or_follow_a_foreign_tool(monkeypatch):
    import httpx
    from apps.live_control_server.services.agent_context_assembler import assemble_agent_conversation_context
    from apps.live_control_server.services.saved_discussion import SavedDiscussion

    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    calls = []

    def reply(request):
        body = json.loads(request.content)
        assert "tools" not in body
        calls.append(body["input"])
        return httpx.Response(200, json={"status": "completed", "output": [
            {"type": "function_call", "name": "expand_graph_retrieval", "arguments": "{}"}]})

    runtime = SavedDiscussion(transport=httpx.MockTransport(reply))
    result = runtime.run(assemble_agent_conversation_context(question="Hello").invocation)
    assert result.status == "error"
    assert calls == [[{"role": "user", "content": "Hello"}]]


def test_production_imports_without_retired_worker():
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    excluded = (root / ".dockerignore").read_text().splitlines()
    modules = [path.removeprefix("src/").removesuffix(".py").replace("/", ".")
               for path in excluded if "/hermes_" in path]
    assert "graph_memory.hermes_graph_plugin" in modules
    assert "apps.live_control_server.services.hermes_graph_agent" in modules
    subprocess.run([sys.executable, "-c", """
import sys
sys.path.insert(0, 'src')
for module in sys.argv[1:]:
    sys.modules[module] = None
from apps.live_control_server.services import pydantic_ai_agent_runtime
from apps.live_control_server.main import app
assert app.routes
""", *modules], cwd=root, check=True, timeout=60)
