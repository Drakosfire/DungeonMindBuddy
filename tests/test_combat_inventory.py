"""A disposable Old Bath House shaped encounter. No campaign data required."""

from contextlib import contextmanager
from types import SimpleNamespace as Row
from uuid import uuid4

import pytest

from application_state.combat_encounters.placement import Position
from apps.live_control_server.services import combat_inventory as port
from tests.test_combat_placement import BASE, WHEN, graph
from tests.test_player_inventory import assertion, linked
from tests.test_live_combat_encounters import client  # noqa: F401


@pytest.fixture
def bath():
    rows = graph() + [assertion("pc", "pc", "classification", "player_character")]
    for campaign in ("first", "second"):
        person = assertion(
            campaign, "recap", "classification", "character", 5, campaign
        )
        person.value.term = "dungeonbuddy:character"
        rows += [person, linked(campaign=campaign)]
    rows += [
        assertion("item", "i", "classification", "item", 5, "first"),
        assertion("name", "i", "name", "glowing mushrooms", 5, "first"),
        assertion("report", "recap", "possesses", "i", 5, "first"),
    ]
    choice = Position(**{**WHEN, "session": 32, "relation": "session", "event": None})
    p = port.combat_placement.resolve(
        choice, {**BASE, **port.combat_placement.catalog(rows)}
    )
    token = uuid4()
    sheet = Row(
        pc_id="pc",
        revision=2,
        operation_id=token,
        digest="sheet",
        sheet=Row(inventory="Dagger\nDagger"),
    )
    return p, rows, sheet


def test_continuity_is_explicit_and_limited(bath):
    p, rows, sheet = bath

    def at(**change):
        return port.items_at(rows, "pc", p.model_copy(update=change), ([], []))

    assert not at(prior=None)
    assert not at(prior=p.prior.model_copy(update={"through": 4}))
    (item,) = at()
    assert item["name"] == "glowing mushrooms" and item["state"] == "possessed"
    assert not item["light"] and item["history"][0]["session"] == 5
    rows.append(assertion("transfer", "x", "holds", "i", 33, "second"))
    assert at() == [item]
    rows.append(assertion("handoff", "x", "holds", "i", 32, "second"))
    assert at()[0]["uncertain"]
    assert at(relation="start") == [item]
    rows.append(linked(who="other", campaign="second"))
    assert not at()


def test_current_review_and_boundary_take_priority(bath):
    p, rows, sheet = bath
    decision = dict(
        key="graph:i",
        name="mushrooms",
        version=1,
        basis="old",
        observation=dict(session=32, state="consumed"),
    )

    def view(relation):
        return port.items_at(
            rows, "pc", p.model_copy(update={"relation": relation}), ([decision], [])
        )[0]

    assert view("session")["uncertain"]
    assert view("start")["state"] == "possessed"
    assert view("end")["stale"] and not view("end").get("continued_from")


def test_scoped_read_rechecks_the_played_encounter(client, monkeypatch, bath):
    from apps.live_control_server.routes import combat_encounters as route, players

    p, rows, sheet = bath
    scope = Row(world_id="elderwyld", native_world_id=BASE["native_world_id"])

    @contextmanager
    def owner(*args):
        yield None, scope, 3

    pin = Row(
        pc_id="pc",
        revision=2,
        operation_id=sheet.operation_id,
        native_world_id=scope.native_world_id,
    )
    draft = Row(
        title="Old Bath House",
        round=8,
        entities=[Row(player_sheet=pin)] + [Row(player_sheet=None) for _ in range(24)],
    )
    saved = Row(
        encounter_id=uuid4(),
        world_id="elderwyld",
        revision=289,
        draft=draft,
        placement=p,
    )
    monkeypatch.setattr(players, "authorized", owner)
    monkeypatch.setattr(
        route.combat_encounters, "get_world_combat_encounter", lambda **kw: saved
    )
    monkeypatch.setattr(port.service, "admitted", lambda *_: ("rev:2", rows, []))
    monkeypatch.setattr(port.service.sheets, "history", lambda *_: [sheet])
    monkeypatch.setattr(port.service.db, "history", lambda *_: [])
    http, _ = client
    url = (
        f"/api/live/combat/encounters/{saved.encounter_id}/inventory?world_id=elderwyld"
    )
    body = dict(
        expected_revision=289,
        pc_id="pc",
        revision=2,
        operation_id=str(sheet.operation_id),
    )

    def read(**change):
        return http.post(url, json={**body, **change})

    result = read()
    assert result.status_code == 200, result.text
    assert [item["name"] for item in result.json()["items"]] == [
        "Dagger",
        "Dagger",
        "glowing mushrooms",
    ]
    assert result.json()["session"] == 32 and not result.json()["can_review"]
    assert read(pc_id="other").status_code == 409
    assert read(operation_id=str(uuid4())).status_code == 409
    assert read(expected_revision=288).status_code == 409
    assert read(campaign="first").status_code == 422
    saved.placement = None
    assert read().status_code == 409
    saved.placement = p
    rows.pop(0)
    assert read().status_code == 409
