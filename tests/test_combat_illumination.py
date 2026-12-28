"""Synthetic campaign, reviewed stack and lantern. Never use a player's actual inventory."""

import os
from types import SimpleNamespace as Row

import pytest
from pydantic import ValidationError
from apps.live_control_server.services import combat_illumination as port
from apps.live_control_server.services.player_inventory.projection import Observation
from tests.test_player_inventory import assertion, linked, read, world


@pytest.fixture
def scene(monkeypatch):
    scope = port.service.sheets.Scope(world_id="test", native_world_id="native")
    sheet = Row(pc_id="pc", revision=2, operation_id="sheet", native_world_id="native")
    actor = Row(id="actor", player_sheet=sheet, waiting_to_enter=False)
    friend = Row(id="friend", player_sheet=None, waiting_to_enter=False)
    draft = Row(entities=[actor, friend], effects=None)
    saved = Row(
        revision=7,
        campaign_id="a",
        session=6,
        encounter_id="test",
        world_id="test",
        draft=draft,
    )
    person = assertion("person", "recap", "classification", "character", scope="a")
    person.value.term = "dungeonbuddy:character"
    rows = world()[:2] + [
        person,
        linked(),
        assertion("report", "recap", "possesses", "i", 5, "a"),
        assertion("name", "i", "name", "glowing mushrooms"),
        assertion("b", "b", "classification", "item"),
        assertion("bottle", "recap", "holds", "b", 5, "a"),
        assertion("inside", "b", "contains", "sprite", 5, "a"),
    ]
    from application_state.combat_encounters.placement import Placement
    role = assertion("timelinea", "a", "classification", "campaign", scope="a")
    role.value.term = "dungeonbuddy:campaign"
    rows.append(role)
    saved.placement = Placement(native_world_id="native", binding_version=1, graph_revision="head",
        timeline="a", campaign="a", session=6, relation="end")
    (item,) = [x for x in read(rows) if x["key"] == "graph:i"]
    reviews = [
        dict(
            version=1,
            sheet_revision=2,
            basis=item["basis"],
            key=item["key"],
            name=item["name"],
            observation=Observation(
                session=6,
                state="carried",
                note="test only",
                light=dict(feet=5, magical=False, exposure="exposed", band="dim"),
            ).model_dump(),
        )
    ]
    monkeypatch.setattr(port.service.db, "history", lambda *_: list(reviews))
    monkeypatch.setattr(port.service.db, "campaigns", lambda *_: {"a"})
    monkeypatch.setattr(port.service.sheets, "history", lambda *_: [sheet])
    monkeypatch.setattr(port.service, "admitted", lambda *_: ("head", rows, ["a"]))
    monkeypatch.setattr(
        port.service.inspection.native,
        "read_repository",
        lambda: Row(
            open_native_source_view=lambda _: Row(epoch=2),
            get_head=lambda _: Row(head_revision_id="head"),
        ),
    )

    def run(**kw):
        query = port.LightQuery(revision=7, illumination=True, **kw)
        return port.observe(scope, 1, None, saved, query)

    return saved, reviews, rows, run


def test_identity_session_and_witness(scene):
    saved, reviews, rows, run = scene
    assert len(run()["lights"]) == 1
    with pytest.raises(port.Conflict):
        run(campaign="b")
    with pytest.raises(port.Conflict):
        run(session=7)
    with pytest.raises(ValidationError):
        run(lights=[])
    placed = saved.placement
    saved.placement = placed.model_copy(update={"session": 5})
    assert not run()["lights"]
    saved.placement = None
    assert not run()["lights"] and run()["session"] is None
    with pytest.raises(port.Conflict):
        run(campaign="a", session=6)
    saved.placement = placed
    reviews[0]["sheet_revision"] = 1
    assert not run()["lights"]
    reviews[0]["sheet_revision"] = 2
    rows.pop(3)
    assert not run()["lights"]


def test_no_review_avoids_graph_or_inferred_source(scene, monkeypatch):
    _, reviews, _, run = scene
    reviews.clear()
    monkeypatch.setattr(port.service, "admitted", lambda *_: pytest.fail("cold graph"))
    assert not run()["lights"]


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release worker")
def test_sight_and_transfer(scene):
    saved, reviews, rows, run = scene
    view = run()

    def check(distance, snapshot=None):
        snapshot = snapshot or view
        (light,) = snapshot["lights"]
        return run(
            sample=dict(
                observer="friend",
                distance=10,
                ambient="Darkness",
                magical_darkness=False,
                basis=snapshot["basis"],
                distances={light["id"]: distance},
            )
        )["result"]

    assert check(5)["perception"]["penalty"] == "Disadvantage"
    assert check(6)["ambient"] == check(None)["ambient"] == "Darkness"
    assert check(0)["ambient"] == "Dim Light"
    reviews[0]["observation"]["state"] = "stored"
    with pytest.raises(port.Conflict):
        check(0)
    reviews[0]["observation"]["state"] = "carried"
    rows[5].value.value = "Hooded Lantern"
    reviews[0].update(
        version=2, basis=next(x["basis"] for x in read(rows) if x["key"] == "graph:i")
    )
    reviews[0]["observation"]["light"].update(feet=30, band="bright", additional_dim=30)
    lamp = run()
    assert [check(d, lamp)["ambient"] for d in (30, 31, 60, 61)] == [
        "Bright Light",
        "Dim Light",
        "Dim Light",
        "Darkness",
    ]


def test_revalidate_saved_and_permission(scene, monkeypatch):
    from contextlib import nullcontext
    from apps.live_control_server.services import combat_cast as cast

    saved, _, _, run = scene
    scope = port.service.sheets.Scope(world_id="test", native_world_id="native")
    monkeypatch.setattr(cast, "checked_unit_of_work", nullcontext)
    monkeypatch.setattr(cast, "_standard", lambda *_: saved)

    def deny():
        raise port.Conflict("Denied")

    def changed():
        monkeypatch.setattr(cast, "_standard", lambda *_: None)

    for callback, reason in [(deny, "Denied"), (changed, "Encounter changed")]:
        with pytest.raises(port.Conflict, match=reason):
            cast.saved_light(
                scope,
                1,
                None,
                "test",
                port.LightQuery(revision=7, illumination=True),
                callback,
            )


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release worker")
def test_ordinary_or_active_grant(scene):
    saved, _, _, run = scene
    view = run()

    def check(d):
        return run(
            sample=dict(
                observer="actor",
                distance=d,
                ambient="Dim Light",
                magical_darkness=False,
                basis=view["basis"],
                distances={view["lights"][0]["id"]: None},
            )
        )["result"]

    assert check(1)["perception"]
    import json

    routes = json.loads((port.attack_worker.BUNDLE / "factory.json").read_bytes())[
        "decision"
    ]["routes"]
    action, step = next(
        (route["id"], s)
        for route in routes
        for s in route["steps"]
        if s["op"] == "timed_touch"
        and "light_perception" in s["change"].get("capabilities", {})
    )
    sense = Row(
        action=action,
        program=step["program"],
        remaining_cycles=1,
        feet=step["change"]["feet"],
    )
    saved.draft.effects = Row(
        active=[Row(id="grant", sense=sense, target_ids=["actor"])]
    )
    assert check(sense.feet)["perceived"] == "Bright Light"
    assert check(sense.feet + 1)["perception"]
    sense.feet += 1
    with pytest.raises(port.Conflict, match="saved range"):
        check(1)


def test_same_head_withdrawal(scene, monkeypatch):
    _, _, _, run = scene
    epochs = iter([2, 3])
    monkeypatch.setattr(
        port.service.inspection.native,
        "read_repository",
        lambda: Row(
            open_native_source_view=lambda _: Row(epoch=next(epochs)),
            get_head=lambda _: Row(head_revision_id="head"),
        ),
    )
    with pytest.raises(port.Conflict, match="World or sheet"):
        run()


def test_unlit_competing_holder(scene, monkeypatch):
    saved, _, _, run = scene
    first, second = saved.draft.entities
    second.player_sheet = Row(**{**vars(first.player_sheet), "pc_id": "another"})
    monkeypatch.setattr(port, "_current", lambda *_: {"actor", "friend"})
    original = port.combat_inventory.items_at

    def competing(rows, pc, *args):
        items = original(rows, "pc", *args)
        if pc == "another":
            for item in items:
                item["light"] = None
        return items

    monkeypatch.setattr(port.combat_inventory, "items_at", competing)
    with pytest.raises(port.Conflict, match="competing"):
        run()


def test_continuation_resolves_same_clock_for_sight(scene, monkeypatch):
    from application_state.combat_encounters.placement import Placement
    saved, reviews, rows, run = scene
    for campaign in ("b",):
        role = assertion("timeline"+campaign, campaign, "classification", "campaign", scope=campaign)
        role.value.term = "dungeonbuddy:campaign"
        rows.append(role)
    person = assertion("person2", "recap", "classification", "character", scope="b")
    person.value.term = "dungeonbuddy:character"
    rows.extend([person, linked(campaign="b")])
    saved.placement = Placement(native_world_id="native", binding_version=1, graph_revision="head",
        timeline="b", campaign="b", session=32, relation="session",
        prior={"campaign":"a", "through":17}, prior_timeline="a")
    saved.campaign_id, saved.session = "b", 32
    monkeypatch.setattr(port.service.db, "history", lambda *args: reviews if args[-1]=="a" else [])
    assert run()["lights"][0]["name"]=="glowing mushrooms"
    with pytest.raises(port.Conflict):
        run(campaign="a")
    rows.append(assertion("handoff", "someone", "holds", "i", 32, "b"))
    assert not run()["lights"]
    saved.placement = saved.placement.model_copy(update={"relation":"start"})
    assert run()["lights"]
    saved.placement = saved.placement.model_copy(update={"prior":None,"prior_timeline":None})
    assert not run()["lights"]
