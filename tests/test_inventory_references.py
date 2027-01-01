from types import SimpleNamespace as Row
from contextlib import nullcontext
from uuid import uuid4

import pytest
from fastapi import HTTPException
from application_state.player_sheets import Scope
from apps.live_control_server.routes import players
from apps.live_control_server.services import combat_inventory
from apps.live_control_server.services.player_inventory import (
    references,
    projection,
    service,
)
from tests.test_player_inventory import assertion, world
from fastapi import FastAPI
from fastapi.testclient import TestClient

scope = Scope(world_id="w", native_world_id="native")
sheet = Row(pc_id="pc", digest="abc", revision=2, sheet=Row(inventory=""))
key = "graph:i"


def correction(source, **changes):
    return service.Correction.model_validate(
        dict(
            pc_id="pc",
            native_world_id="native",
            binding_version=3,
            revision=2,
            campaign="a",
            graph_revision="revision",
            expected=0,
            operation_id=uuid4(),
            key=key,
            reference=dict(
                source=source, evidence=references.choices()[source]["evidence"]
            ),
            observation=dict(
                quantity=1, state="carried", session=6, note="Reviewed one copy"
            ),
        )
        | changes
    )


def test_frozen_choice_population_and_fail_closed():
    item = projection.project(world(), "pc", "a", 6, sheet, [])[0]
    assert len(references.choices()) == 258
    for source, choice in references.choices().items():
        c = correction(source)
        result = references.record(c, item, sheet)
        assert result["reference"]["evidence"] == choice["evidence"]
        assert c.observation.binding is None
        c.reference.evidence = "0" * 64
        with pytest.raises(HTTPException, match="reference changed"):
            references.record(c, item, sheet)
    assert (
        references.record(c.model_copy(update=dict(reference=None)), item, sheet) == {}
    )


def test_refuse_uncertain_custody_and_nonindividual():
    c = correction("magic_amulet_health")
    item = projection.project(world(), "pc", "a", 6, sheet, [])[0]
    for other in (
        item | dict(available=False),
        item | dict(source="sheet"),
        item | dict(source="gm"),
        item | dict(history=[]),
    ):
        with pytest.raises(HTTPException, match="held World"):
            references.record(c, other, sheet)
    for when in (None, 5, 7):
        rows = world() + [assertion("give", "next", "holds", "i", when, "a")]
        with pytest.raises(HTTPException, match="held World"):
            references.record(
                c, projection.project(rows, "pc", "a", None, sheet, [])[0], sheet
            )
    for count in [None, 2]:
        c.observation.quantity = count
        with pytest.raises(HTTPException, match="held World"):
            references.record(c, item, sheet)


def test_route_and_placement(monkeypatch):
    rows = world()
    decisions = []

    def save(*args, payload, revision, **kwargs):
        decisions.append(dict(**payload, sheet_revision=revision, version=1))

    monkeypatch.setattr(players, "authorized", lambda *_: nullcontext((None, scope, 3)))
    monkeypatch.setattr(service, "admitted", lambda *_: ("revision", rows, ["a"]))
    monkeypatch.setattr(service.db, "campaigns", lambda *_: set())
    monkeypatch.setattr(service.db, "history", lambda *_: decisions)
    monkeypatch.setattr(service.db, "append", save)
    monkeypatch.setattr(service.sheets, "history", lambda *_: [sheet])
    app = FastAPI()
    app.include_router(players.router)
    http = TestClient(app)
    path = "/api/live/worlds/w/players/inventory"
    options = http.get(path + "/references")
    assert options.status_code == 200, options.text
    assert options.headers["cache-control"] == "no-store"
    assert options.json() == references.choices()
    c = correction("magic_amulet_health")
    result = http.post(path, json=c.model_dump(mode="json"))
    assert result.status_code == 200, result.text
    assert http.post(path, json=c.model_dump(mode="json")).status_code == 409
    assert len(decisions) == 1

    def at(at, relation="end", s=sheet):
        p = Row(campaign="a", relation=relation, session=at, prior=None)
        items = combat_inventory.items_at(rows, "pc", p, (decisions, []), s)
        references.project(items, scope, 3, s)
        return items[0]

    assert "reference" not in at(5)
    assert at(6, "session")["reference_changed"]
    current = at(6)
    assert current["reference"]["title"] == "Amulet of Health"
    assert at(6, s=Row(**(vars(sheet) | dict(digest="changed"))))["reference_changed"]
    assert at(6, s=Row(**(vars(sheet) | dict(revision=3))))["reference_changed"]
    items = projection.project(rows, "pc", "a", None, sheet, decisions)
    references.project(items, scope, 3, sheet)
    assert current["reference"] == items[0]["reference"]
    other = projection.project(rows, "pc", "a", None, sheet, decisions)
    references.project(other, scope, 4, sheet)
    assert current["reference"]["instance"] != other[0]["reference"]["instance"]
    rows.append(assertion("pass", "next", "holds", "i", 8, "a"))
    assert at(8)["reference_changed"]
    assert at(8, "start") == current
    decisions[-1]["reference"]["evidence"] = "0" * 64
    assert at(6)["reference_changed"]
