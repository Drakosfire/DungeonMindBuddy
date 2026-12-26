import json
import pytest
from application_state.agent_conversation import hybrid_action as hybrid


def menu(domain="remember"):
    return dict(
        state={"surface": "world", "user_utterance": "Look for a name."},
        questions={
            "requested_work": dict(
                instructions=f"Requested help: {domain.title()}. Choose.",
                criteria=dict(
                    discuss="Chat", read_source="Read", find="Find", list="List"
                ),
            )
        },
    )


def test_no_write_and_no_fabricated_side_votes():
    request = menu()
    transport, payload = hybrid.compile_action("remember", request)
    assert transport == "openrouter" and payload["provider"]["allow_fallbacks"] is False
    assert json.loads(payload["messages"][1]["content"]) == request["state"]
    assert (
        hybrid.resolve(request, '{"selection":{"action":"read_source"}}').action
        == "read_source"
    )
    assert hybrid.resolve(
        request, '{"selection":{"action":"search_inventory","clarify":true}}'
    ).clarify
    request["questions"]["requested_work"]["criteria"]["write_document"] = "Write"
    with pytest.raises(ValueError):
        hybrid.compile_action("remember", request)


@pytest.mark.parametrize(
    "fields",
    [
        '"action":"read_source","terms":[]',
        '"action":"search_inventory","clarify":1',
        '"action":"discuss","action":"read_source"',
        '"action":"write_document"',
        '"action":"search_inventory","terms":[" "],"records":"both"',
    ],
)
def test_invalid(fields):
    with pytest.raises(ValueError):
        hybrid.resolve(menu(), '{"selection":{' + fields + "}}")


@pytest.mark.parametrize("domain", "make run decide imagine understand change".split())
def test_preserve_other_domains(domain):
    request = menu(domain)
    assert hybrid.compile_action(domain, request) == ("typesafe", request)


def test_no_gated_work_on_unscored_menu():
    request = menu()
    request["questions"]["requested_work"]["criteria"]["loose_end_opportunities"] = (
        "Review"
    )
    assert "loose_end_opportunities" not in json.dumps(
        hybrid.compile_action("remember", request)
    )
    with pytest.raises(ValueError):
        hybrid.resolve(request, '{"selection":{"action":"loose_end_opportunities"}}')


def test_clarification_cannot_become_a_search():
    from types import SimpleNamespace
    from application_state.agent_conversation.inventory_answer import completion_for
    from application_state.agent_conversation.native_retrieval import (
        NativeRetrievalSelectedV1,
    )

    opening = NativeRetrievalSelectedV1.model_construct(
        world_action="find", inventory="local_v1", inventory_query="clarify"
    )
    execution = SimpleNamespace(
        policy=SimpleNamespace(
            action=SimpleNamespace(
                surface_id="world", intent=SimpleNamespace(world_id="w")
            )
        )
    )
    result = SimpleNamespace(world_id="w", results={"pages": None})
    with pytest.raises(ValueError, match="clarification"):
        completion_for(None, execution, opening, result)
