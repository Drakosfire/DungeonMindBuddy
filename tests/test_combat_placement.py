from contextlib import contextmanager
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from application_state.combat_encounters.placement import Position
from apps.live_control_server.services import combat_placement as port
from tests.test_live_combat_encounters import client  # noqa: F401
from tests.test_player_inventory import assertion

BASE = dict(
    native_world_id="native-elderwyld", binding_version=3, graph_revision="rev:1"
)
WHEN = dict(
    **BASE,
    campaign="second",
    session=31,
    relation="after",
    event="event",
    location="location",
    prior={"campaign": "first", "through": 17},
)


def graph():
    rows = []
    for campaign in ("first", "second"):
        term = assertion(
            "type:" + campaign,
            "id:" + campaign,
            "classification",
            "campaign",
            scope=campaign,
        )
        rows.append(
            term.model_copy(
                update={
                    "value": term.value.model_copy(
                        update={"term": "dungeonbuddy:campaign"}
                    )
                }
            )
        )
    for node, label in [("event", "Revelation"), ("location", "Old Bath House")]:
        rows += [
            assertion("type:" + node, node, "classification", node, scope="second"),
            assertion("name:" + node, node, "name", label, scope="second"),
        ]
    rows.append(
        assertion(
            "edge", "event", "placement", "id:second", 31, scope="second"
        ).model_copy(update={"predicate": port.TIMELINE})
    )
    return rows


def test_exact_event_and_timeline():
    rows = graph()
    view = {**BASE, **port.catalog(rows)}
    with pytest.raises(HTTPException):
        port.resolve(
            Position(**WHEN),
            {**view, "timelines": {"first": "shared", "second": "shared"}},
        )
    saved = port.resolve(Position(**WHEN), view)
    assert saved.label == "Revelation" and saved.place == "Old Bath House"
    assert saved.witness == "edge" and saved.prior_timeline == "id:first"
    assert (
        port.resolve(saved, {**view, "graph_revision": "rev:2"}, reread=True) == saved
    )
    for change in [
        dict(campaign="elsewhere"),
        dict(native_world_id="foreign"),
        dict(session=30),
        dict(event="location"),
        dict(location="event"),
        dict(binding_version=4),
        dict(graph_revision="rev:0"),
    ]:
        with pytest.raises(HTTPException):
            port.resolve(Position(**{**WHEN, **change}), view)
    with pytest.raises(ValidationError):
        Position(**{**WHEN, "prior": {"campaign": "second", "through": 3}})
    for wrong in [
        rows[:-1],
        rows + [rows[-1].model_copy(update={"assertion_id": "other"})],
        rows + [rows[1].model_copy(update={"subject_entity_id": "other"})],
    ]:
        with pytest.raises(HTTPException):
            port.resolve(saved, {**BASE, **port.catalog(wrong)}, reread=True)
    fresh = port.resolve(Position(**{**WHEN, "event": None, "relation": "start"}), view)
    assert fresh.timeline == "id:second" and fresh.witness is None


def test_save_reopen_and_protect_position(client, monkeypatch):
    from apps.live_control_server.routes import players

    @contextmanager
    def authorized(*args):
        yield None, SimpleNamespace(native_world_id=BASE["native_world_id"]), 3

    monkeypatch.setattr(players, "authorized", authorized)
    monkeypatch.setattr(players, "check", lambda *args: None)
    monkeypatch.setattr(port.service, "admitted", lambda *args: ("rev:1", graph(), []))
    http, _ = client
    url = "/api/live/combat/encounters"
    params = {"world_id": "elderwyld"}
    assert (
        http.get(url + "/placements", params=params).json()["events"][0]["id"]
        == "event"
    )

    def revoke(*args):
        raise HTTPException(403, "Revoked")

    with monkeypatch.context() as revoked:
        revoked.setattr(players, "check", revoke)
        assert http.post(url, params=params, json={"position": WHEN}).status_code == 403
    assert http.get(url, params=params).json() == []
    placed = http.post(
        url, params=params, json={"title": "Old Bath House", "position": WHEN}
    )
    assert placed.status_code == 200, placed.text
    assert placed.json()["placement"]["witness"] == "edge"
    assert placed.json()["session"] == 31
    legacy = http.post(url, params=params, json={"title": "Old Bath House"}).json()
    base = url + "/" + legacy["encounter_id"]
    intent = {"expected_revision": 1, "position": WHEN}
    result = http.post(base + "/placement", params=params, json=intent)
    assert result.status_code == 200, result.text
    assert result.json()["draft"] == legacy["draft"]
    assert http.post(base + "/placement", params=params, json=intent).status_code == 409
    assert (
        http.put(
            base,
            params=params,
            json={
                "expected_revision": 2,
                "draft": {**legacy["draft"], "encounter_event": {}},
            },
        ).status_code
        == 422
    )
    assert (
        http.put(
            base,
            params=params,
            json={
                "expected_revision": 2,
                "draft": {**legacy["draft"], "title": "Renamed"},
            },
        ).status_code
        == 200
    )
    saved = http.get(base, params=params).json()
    assert saved["revision"] == 3 and saved["placement"] == placed.json()["placement"]
    assert saved["campaign_id"] == "second"
