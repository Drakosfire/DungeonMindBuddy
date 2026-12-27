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
        hybrid.resolve(request, '{"selection":{"action":"retrieve_corpus_evidence"}}').action
        == "read_source"
    )
    assert hybrid.resolve(
        request, '{"selection":{"action":"search_corpus_catalog","clarify":true}}'
    ).clarify
    request["questions"]["requested_work"]["criteria"]["write_document"] = "Write"
    with pytest.raises(ValueError):
        hybrid.compile_action("remember", request)


@pytest.mark.parametrize(
    "fields",
    [
        '"action":"retrieve_corpus_evidence","terms":[]',
        '"action":"search_corpus_catalog","clarify":1',
        '"action":"discuss","action":"retrieve_corpus_evidence"',
        '"action":"write_document"',
        '"action":"search_corpus_catalog","terms":[" "],"records":"both"',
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


def test_explicit_menu_keeps_original_scope_and_history():
    request = menu()
    request["state"]["user_utterance"] = "What did read_source mean?"
    work = request["questions"]["requested_work"]
    work["criteria"]["discuss"] = "For a named page choose read_source."
    for name in hybrid.ACTION_NAMES:
        if name != "search_inventory":
            work["criteria"][name] = "Read only if authorized"
    _, wire = hybrid.compile_action("remember", request)
    prompt, state = wire["messages"]
    assert json.loads(state["content"]) == request["state"]
    schema = wire["response_format"]["json_schema"]
    assert schema["name"] == "resolve_remember_action_v2"
    branches = schema["schema"]["properties"]["selection"]["anyOf"]
    options = [b["properties"]["action"]["enum"] for b in branches]
    assert options[1:] == [["search_corpus_catalog"], ["search_corpus_catalog"]]
    assert "prepared encounter rosters" in prompt["content"]
    assert "For a named page choose retrieve_corpus_evidence." in prompt["content"]
    for old, label in hybrid.ACTION_NAMES.items():
        assert old not in prompt["content"] and label in prompt["content"]
        if label != hybrid.CATALOG:
            assert label in options[0]
            result = hybrid.resolve(request, json.dumps({"selection": {"action": label}}))
            assert result.action == old
            with pytest.raises(ValueError):
                hybrid.resolve(request, json.dumps({"selection": {"action": old}}))
    with pytest.raises(ValueError):
        hybrid.resolve(menu(), '{"selection":{"action":"read_current_unsaved_draft"}}')


def test_historical_flash_request_and_current_schema_are_not_interchangeable():
    from hashlib import sha256
    from types import SimpleNamespace

    req = menu()
    work = req["questions"]["requested_work"]
    offered = SimpleNamespace(state=req["state"], questions=[SimpleNamespace(
        name="requested_work", question=work["instructions"],
        options=tuple(work["criteria"]), option_descriptions=work["criteria"],
    )])
    old = hybrid.body(offered, legacy=True)
    assert sha256(old).hexdigest() == "0ee64d123927e4f5b4dc8f8d813fb04c14bb05e3c7fbc256c9b0b0a3be4cfce9"
    new = hybrid.body(offered)
    assert old != new
    with pytest.raises(ValueError):
        hybrid.legacy_wire(offered, old + b" ")
    for action, original, other in [("search_inventory", old, new), (hybrid.CATALOG, new, old)]:
        raw = json.dumps(dict(selection=dict(action=action, records="pages", terms=["Thrinn"])))
        chunk = dict(model=hybrid.MODEL, provider="DeepInfra",
                     choices=[dict(index=0, delta=dict(content=raw), finish_reason="stop")],
                     usage=dict(prompt_tokens=90, completion_tokens=8))
        result = hybrid.decode("data: " + json.dumps(chunk) + "\n\ndata: [DONE]\n")
        result.validate_menu(offered, captured=original)
        assert result.choice.query.terms == ("Thrinn",)
        assert result.answers["requested_work"].selected == "find"
        with pytest.raises(ValueError):
            result.validate_menu(offered, captured=other)
        if original == old:
            with pytest.raises(ValueError):
                result.validate_menu(offered)
