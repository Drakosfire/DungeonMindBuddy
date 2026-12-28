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


def test_parent_survives_correction_and_has_no_effect_on_replay(monkeypatch):
    from copy import deepcopy
    from apps.live_control_server.services import combat_time_projection as clock

    obj = SimpleNamespace
    identity = obj(managed_world_id="elderwyld", campaign_scope="second",
                   node_id="pc", label="Caelynn", graph_revision_id="g", **BASE)
    monkeypatch.setattr(clock.creatures, "catalog", lambda _: object())
    monkeypatch.setattr(clock.creatures, "match_target", lambda actor, *_a, **_k: actor)
    monkeypatch.setattr(clock.creatures, "require_binding", lambda _: None)
    draft = obj(title="Old Bath House", effects=None,
                entities=[obj(id="a", world_identity=identity)])
    record = obj(world_id="elderwyld", encounter_id="fight", revision=289, draft=draft)
    choice = Position(**{**WHEN, "session": 32, "relation": "session", "event": None})
    view = {**BASE, **port.catalog(graph())}
    record.placement = port.resolve(choice, view)
    event = clock.project(record)["occurrence"]
    assert event["stream"] is None and event["placement"]["event"] is None
    assert [link["target"] for link in event["links"]] == ["id:second", "location"]
    assert event["links"][0]["temporal_scope"]["payload"] == {"start": {"session": 32}}
    history = obj(stream="same", ticks=[obj(id="t", number=8)],
                  intervals=[obj(source="a", targets=[], began=0, applied=0,
                                 stop_after=None, ended=None, effect="x", name="Held")])
    draft.effects = obj(history=history)
    snapshot = deepcopy(history)
    record.placement = None
    old = clock.project(record)
    assert "occurrence" not in old
    record.placement = port.resolve(Position(**WHEN), view)
    draft.title = "Corrected"
    record.revision += 1
    projected = clock.project(record)
    assert projected["occurrence"]["id"] == event["id"]
    assert projected["occurrence"]["stream"] == history.stream
    assert projected["occurrence"]["placement"]["witness"] == "edge"
    assert projected["edges"][0]["temporal_scope"]["payload"].pop("parent") == event["id"]
    assert projected["edges"] == old["edges"] and history == snapshot
    identity.campaign_scope = "first"
    assert clock.project(record)["local"] == 1
    identity.campaign_scope = None
    identity.binding_version += 1
    assert clock.project(record)["edges"] == []
    record.encounter_id = "another"
    assert clock.project(record)["occurrence"]["id"] != event["id"]
