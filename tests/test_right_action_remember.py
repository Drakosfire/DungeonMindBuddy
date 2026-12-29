import pytest

from application_state.agent_conversation.jev_retrieval_contract import (
    ChoiceDecisionQuestion, DecisionRequest,
)
from evals.right_action_intent.remember import remember


def test_catalog_changes_only_remember_work():
    work = ChoiceDecisionQuestion(name="requested_work", question="Requested help: Remember. Choose.",
                                  options=("discuss", "read_source"),
                                  option_descriptions={"discuss": "Talk", "read_source": "Read"})
    scope = work.model_copy(update={"name": "source_scope"})
    action = DecisionRequest(state={"surface": "world"}, questions=(work, scope),
                             model="jev-1.14.0", provider="typesafe", max_transport_retries=0, deadline_ms=30000)
    assert remember(action, "make") is action
    expanded = remember(action, "remember")
    assert expanded.questions[0].options == (*work.options, "find", "list")
    assert expanded.questions[1] == scope
    assert action.questions[0].options == ("discuss", "read_source")
    with pytest.raises(ValueError):
        remember(expanded, "remember")


def test_runtime_inventory_matches_measured_descriptions():
    from application_state.agent_conversation.remember_action import CHOICES
    from evals.right_action_intent.remember import CHOICES as measured

    assert CHOICES == measured


def test_inventory_checks_world_and_distinguishes_unavailable(monkeypatch):
    from types import SimpleNamespace as NS
    from fastapi import HTTPException
    from apps.live_control_server.services import world_inventory as inventory

    adapter = NS(request=NS(owner_scope=NS(kind="world", world_id="one"), graph_request=NS(world_id="one")),
                 native_principal=NS(role="gm", auth_method="hosted_owner", managed_world_id="two"),
                 authorize_saved_context=lambda _: None, root=None)
    with pytest.raises(HTTPException):
        inventory.snapshot(adapter)
    adapter.native_principal.managed_world_id = "one"
    adapter.native_principal.auth_method = "hosted_guest"
    assert not inventory.available(adapter)
    adapter.native_principal.auth_method = "hosted_owner"
    monkeypatch.setattr(inventory, "current_titles", lambda *args: ("Available",))
    monkeypatch.setattr(inventory, "statblock_data_root", lambda root: root)

    def unavailable(*args, **kwargs):
        from apps.live_control_server.services.statblock_acceptance_reconciliation import AcceptanceReconciliationError
        assert kwargs == {"world_id": "one", "optional_lookup": True}
        raise AcceptanceReconciliationError("busy", status_code=500)

    monkeypatch.setattr(inventory.statblock_saved_revision, "iter_saved_mechanics", unavailable)
    snapshot = inventory.snapshot(adapter)
    assert snapshot.pages == ("Available",) and snapshot.statblocks is None


def test_inventory_local_matching_and_counts():
    from application_state.agent_conversation.native_retrieval import WorldInventory
    from application_state.agent_conversation.inventory_answer import InventoryQuery
    from apps.live_control_server.services.world_inventory import execute

    catalog = WorldInventory(world_id="one", pages=("TＨRINN’s map", "Unrelated", "Thrin"),
                             statblocks=("Thrinn", "Thrinn", "Secret"))
    query = InventoryQuery(records="both", terms=["Thrin", "Thrinn"])
    found = execute("find", query, catalog)
    assert found.results["pages"].names == ("Thrin", "TＨRINN’s map")
    assert found.results["statblocks"].names == ("Thrinn", "Thrinn")
    assert "Unrelated" not in found.model_dump_json() and "Secret" not in found.model_dump_json()
    count = InventoryQuery(records="statblocks", terms=[])
    assert execute("list", count, catalog).model_dump()["results"] == {
        "statblocks": dict(searched=3, matched=3, names=("Secret", "Thrinn", "Thrinn"))}
    assert execute("find", count, catalog).results == {}
    for invalid in ([""], [" "], ["valid", "\t"]):
        with pytest.raises(ValueError):
            InventoryQuery(records="both", terms=invalid)
    missing = catalog.model_copy(update={"pages": None, "statblocks": ()})
    result = execute("find", query, missing)
    assert result.results["pages"] is None and result.results["statblocks"].matched == 0


def test_inventory_reply_uses_only_scoped_counts_and_literal_names():
    from application_state.agent_conversation.native_retrieval import WorldInventory
    from application_state.agent_conversation.inventory_answer import InventoryQuery, render
    from apps.live_control_server.services.world_inventory import execute

    pages = ("[A](url)", "B")
    catalog = WorldInventory(world_id="one", pages=pages, statblocks=())
    listing = InventoryQuery(records="pages", terms=[])
    assert render(execute("list", listing, catalog)).startswith("Saved page titles — 2 of 2.")
    assert r"- \[A\]\(url\)" in render(execute("list", listing, catalog))
    missing = InventoryQuery(records="both", terms=["Sparrow"])
    assert render(execute("find", missing, catalog)) == (
        "I found no matches for “Sparrow” in 2 saved page titles or 0 statblock names.")
    unavailable = catalog.model_copy(update={"statblocks": None})
    assert "couldn’t check saved statblock names" in render(execute("find", missing, unavailable))
    assert render(execute("find", listing, catalog)) == "Which name should I look for?"


def test_catalog_binding_keeps_history_and_rechecks_access(monkeypatch):
    import asyncio
    from types import SimpleNamespace as NS
    from fastapi import HTTPException
    from apps.live_control_server.services import world_inventory as inventory

    adapter = NS(request=NS(owner_scope=NS(kind="world", world_id="one"), graph_request=NS(world_id="one"),
                            message="And the pages for her?"),
                 native_principal=NS(role="gm", auth_method="hosted_owner", managed_world_id="one"),
                 authorize_saved_context=lambda _: None, root=None, fence=NS(trace=None), context_capture=None,
                 budget={"providerRoles": {"writer": {"model": "admitted"}}})
    dialogue = [dict(role=role, content=content) for i in range(6)
                for role, content in (("user", "Thrinn" if i == 0 else str(i)), ("assistant", "Done"))]

    async def resolve(action, state, **options):
        assert state["action"] == "find" and state["user_utterance"] == adapter.request.message
        assert len(state["completed_exchanges"]) == 6
        assert state["completed_exchanges"][0]["earlier_request"] == "Thrinn"
        assert options["document_writer"] == adapter.budget["providerRoles"]["writer"]
        adapter.authorize_saved_context = lambda _: False
        return options["validate"](dict(target="one", query=dict(records="pages", terms=["Thrinn"])))[0]

    monkeypatch.setattr(inventory, "resolve_arguments", resolve)
    monkeypatch.setattr(inventory, "_pages", lambda *_: pytest.fail("Read after access loss"))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(inventory.lookup(adapter, dialogue, "find", []))
    assert exc.value.status_code == 403


@pytest.mark.parametrize("action,question,earlier,terms", [
    ("find", "Is there a page for Thrinn?", False, ["Thrinn"]),
    ("find", "Find Thrinn in my page titles.", False, ["Thrinn"]),
    ("find", "Is there a page for her?", True, ["Thrinn"]),
    ("find", "Find the traveler or the guide, I forget which one.", True, []),
    ("find", "Find Thrinn and the guide.", False, ["Thrinn", "guide"]),
    ("find", "Find Thrin or Thrinn, same traveler.", False, ["Thrin", "Thrinn"]),
    ("find", "I meant Thrinn, not the guide.", True, ["Thrinn"]),
    ("list", "List all saved page titles.", False, []),
])
def test_catalog_argument_transport(monkeypatch, action, question, earlier, terms):
    import asyncio
    import json
    from types import SimpleNamespace as NS
    import httpx
    from apps.live_control_server.services import world_inventory as inventory

    writer = dict(provider="openai", api_mode="responses", model="gpt-6-luna")
    adapter = NS(request=NS(owner_scope=NS(kind="world", world_id="one"), graph_request=NS(world_id="one"),
                            message=question),
                 native_principal=NS(role="gm", auth_method="hosted_owner", managed_world_id="one"),
                 authorize_saved_context=lambda _: None, root=None, context_capture=None,
                 fence=NS(trace=None, renewer=NS(renew_now=lambda: None)), budget={"providerRoles": {"writer": writer}})
    dialogue = [dict(role="user", content="Who is Thrinn?"), dict(role="assistant", content="A traveler.")] if earlier else []
    calls = []

    async def answer(self, req):
        body = json.loads(req.content)
        state = json.loads(body["input"][0]["content"])
        assert state == dict(action=action, user_utterance=question, completed_exchanges=[
            dict(earlier_request="Who is Thrinn?", earlier_reply="A traveler.")] if earlier else [])
        assert body["model"] == writer["model"] and b"Unrelated" not in req.content
        assert ("Do not combine guesses" in body["instructions"]) == (action == "find")
        # Check the actual strict provider envelope for both Find and List.
        fmt = body["text"]["format"]
        assert fmt["strict"] and fmt["name"] == "search_corpus_catalog"
        schema = fmt["schema"]
        args = dict(records="pages", terms=terms)
        if action == "find":
            assert schema["properties"]["target"]["enum"] == ["unresolved", "one", "explicit_set"]
            assert set(schema["required"]) == {"target", "query"}
            schema = schema["$defs"]["InventoryQuery"]
            target = "explicit_set" if "guide" in terms else "one" if terms else "unresolved"
            if target == "unresolved":
                args["terms"] = ["traveler", "guide"]  # Alternatives must never trigger a read.
            args = dict(target=target, query=args)
        else:
            assert set(schema["properties"]) == {"records", "terms"}
        terms_schema = schema["properties"]["terms"]
        assert terms_schema["items"] == {"type": "string", "pattern": r"\S"}
        assert "minItems" not in terms_schema
        args = json.dumps(args)
        return httpx.Response(200, request=req, json=dict(
            id="resp_arguments", object="response", created_at=1, status="completed",
            model=body["model"], service_tier="fast",
            output=[dict(type="message", id="msg_arguments", role="assistant", status="completed",
                         content=[dict(type="output_text", text=args, annotations=[])])],
            usage=dict(input_tokens=120, output_tokens=12, total_tokens=132)))

    monkeypatch.setenv("OPENAI_API_KEY", "synthetic")
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", answer)
    monkeypatch.setattr(inventory, "_pages", lambda *_: ("Thrinn", "Unrelated"))
    monkeypatch.setattr(inventory, "_sheets", lambda *_: pytest.fail("Unrequested read"))
    clarify = action == "find" and not terms
    if clarify:
        monkeypatch.setattr(inventory, "snapshot", lambda *_: pytest.fail("Read before clarification"))
    result = asyncio.run(inventory.lookup(adapter, dialogue, action, calls))
    assert result.query.terms == tuple(terms)
    assert len(calls) == 1 and calls[0]["status"] == "ok"
    if clarify:
        from application_state.agent_conversation.inventory_answer import render
        assert not result.results and render(result) == "Which name should I look for?"
    else:
        assert result.results["pages"].names == (("Thrinn",) if terms else ("Thrinn", "Unrelated"))


def test_cancelled_catalog_stops_before_next_publication(monkeypatch):
    import asyncio
    from threading import Event
    from types import SimpleNamespace as NS
    from apps.live_control_server.services import world_inventory as inventory

    started, release, stopped = Event(), Event(), Event()
    adapter = NS(request=NS(owner_scope=NS(kind="world", world_id="one"), graph_request=NS(world_id="one")),
                 native_principal=NS(role="gm", auth_method="local_operator"),
                 authorize_saved_context=lambda _: None, root=None)

    def publish(root, world, principal, authorize):
        authorize(world)
        started.set()
        assert release.wait(5)
        try:
            authorize(world)
        except PermissionError:
            stopped.set()
            raise

    async def run():
        task = asyncio.create_task(inventory.typed_lookup(adapter, "list", NS(records="pages")))
        assert await asyncio.to_thread(started.wait, 5)
        task.cancel()
        try:
            with pytest.raises(asyncio.CancelledError):
                await task
        finally:
            release.set()
        assert await asyncio.to_thread(stopped.wait, 5)

    monkeypatch.setattr(inventory, "current_titles", publish)
    asyncio.run(run())
