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
    monkeypatch.setattr(inventory.build_related_pages, "discover", lambda request: [dict(world_id="one", title="Available")])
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
    query = InventoryQuery(records="both", terms=["Thrin", "Thrinn"], output="names")
    found = execute("find", query, catalog)
    assert found.results["pages"].names == ("Thrin", "TＨRINN’s map")
    assert found.results["statblocks"].names == ("Thrinn", "Thrinn")
    assert "Unrelated" not in found.model_dump_json() and "Secret" not in found.model_dump_json()
    count = InventoryQuery(records="statblocks", terms=[], output="count")
    assert execute("list", count, catalog).model_dump()["results"] == {
        "statblocks": dict(searched=3, matched=3, names=None)}
    assert execute("find", count, catalog).results == {}
    with pytest.raises(ValueError):
        InventoryQuery(records="both", terms=[" "], output="names")
    missing = catalog.model_copy(update={"pages": None, "statblocks": ()})
    result = execute("find", query, missing)
    assert result.results["pages"] is None and result.results["statblocks"].matched == 0


def test_inventory_reply_uses_only_scoped_counts_and_literal_names():
    from application_state.agent_conversation.native_retrieval import WorldInventory
    from application_state.agent_conversation.inventory_answer import InventoryQuery, render
    from apps.live_control_server.services.world_inventory import execute

    pages = ("[A](url)", "B")
    catalog = WorldInventory(world_id="one", pages=pages, statblocks=())
    count = InventoryQuery(records="pages", terms=[], output="count")
    assert render(execute("list", count, catalog)) == "Saved page titles — 2 of 2."
    listing = InventoryQuery(records="pages", terms=[], output="names")
    assert r"- \[A\]\(url\)" in render(execute("list", listing, catalog))
    missing = InventoryQuery(records="both", terms=["Sparrow"], output="names")
    assert render(execute("find", missing, catalog)) == (
        "I found no matches for “Sparrow” in 2 saved page titles or 0 statblock names.")
    unavailable = catalog.model_copy(update={"statblocks": None})
    assert "couldn’t check saved statblock names" in render(execute("find", missing, unavailable))
    assert render(execute("find", listing, catalog)) == "Which name should I look for?"


def test_inventory_argument_references_and_scope():
    from application_state.agent_conversation.remember_action import ballots, resolve
    state = dict(user_utterance="Find O'Neil’s Tower and Cloud",
                 completed_exchanges=[dict(earlier_request="Ask Robin", earlier_reply="OK")])
    choices = dict(requested_work="find", inventory_records="pages", inventory_scope="named",
                   inventory_output="names", inventory_prior="ref_1", inventory_word_0="skip",
                   inventory_word_1="start", inventory_word_2="join", inventory_word_3="skip",
                   inventory_word_4="start")
    assert all(choices[q.name] in q.options for q in ballots(state))
    assert resolve(state, choices).terms == ("O'Neil’s Tower", "Cloud", "Robin")
    assert resolve(state, dict(choices, inventory_scope="all")) is None
    assert resolve(state, dict(choices, requested_work="list", inventory_scope="all")).terms == ()
    assert resolve(state, dict(choices, requested_work="list", inventory_scope="unclear")) is None


def test_history_options_obey_provider_limit_without_dropping_terms():
    from application_state.agent_conversation.remember_action import ballots, resolve
    state = dict(user_utterance="Where?", completed_exchanges=[
        dict(earlier_request=" ".join(f"name{i}" for i in range(508)), earlier_reply="Last")])
    questions = [q for q in ballots(state) if q.name.startswith("inventory_prior")]
    assert [len(q.options) for q in questions] == [255,255,2]
    choices = dict(requested_work="find", inventory_records="both", inventory_word_0="skip",
                   inventory_scope="named", inventory_output="names", inventory_prior="none",
                   inventory_prior_254="none", inventory_prior_508="ref_508")
    assert resolve(state, choices).terms == ("Last",)
