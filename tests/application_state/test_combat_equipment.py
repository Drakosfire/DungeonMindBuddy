"""A placed GM observation is replaceable evidence, never a client bonus."""

import os
import shutil
from uuid import uuid4
from contextlib import contextmanager
from tests.test_live_combat_encounters import client  # noqa: F401

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from application_state import player_sheets as sheets
from application_state.combat_encounters.placement import Placement
from application_state.combat_encounters.service import create_encounter
from application_state.combat_encounters.types import (
    CreateCombatEncounterRequest,
    PlayerSheetPin,
)
from application_state.unit_of_work import checked_unit_of_work
from apps.live_control_server.services import combat_equipment as equipment, combat_cast
from apps.live_control_server.services.player_inventory import service
from tests.application_state.test_graph_support import _seed_worlds
from tests.test_inventory_references import correction
from tests.test_item_actions import setup
from tests.test_player_inventory import world, assertion


@pytest.fixture
def placed(application_state_dsn, monkeypatch):
    worker = os.environ.get("BUDDY_ATTACK_WORKER") or shutil.which("buddy-attacks")
    if not worker:
        pytest.skip("installed equipment worker")
    monkeypatch.setenv("BUDDY_ATTACK_WORKER", worker)
    _seed_worlds()
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")
    op = uuid4()
    sheets.append(
        scope,
        pc_id="pc",
        expected=0,
        operation_id=op,
        sheet=sheets.Sheet(
            name="Scout", level=1, classes="Fighter 1", extraction="manual", ac=14
        ),
        pdf=b"%PDF-a",
    )
    rows = world()
    term = assertion("type", "timeline", "classification", "campaign", scope="a")
    rows.append(
        term.model_copy(
            update={
                "value": term.value.model_copy(update={"term": "dungeonbuddy:campaign"})
            }
        )
    )

    def graph(*_):
        return "r", rows, ["a"]

    monkeypatch.setattr(service, "admitted", graph)
    monkeypatch.setattr(equipment.inventory, "sheet_facts", graph)
    args = (scope, 3, None, "pc", scope.native_world_id, 3, 1, "a")
    service.read(
        *args,
        correction=correction(
            "magic_cloak_protection",
            native_world_id=scope.native_world_id,
            revision=1,
            graph_revision="r",
        ),
    )
    placement = Placement(
        native_world_id=scope.native_world_id,
        binding_version=3,
        graph_revision="r",
        campaign="a",
        session=7,
        relation="end",
        timeline="timeline",
    )
    saved = create_encounter(
        world_id=scope.world_id,
        request=CreateCombatEncounterRequest(title="Control"),
        placement=placement,
    )
    draft = setup()[0].draft
    draft.entities[0].player_sheet = PlayerSheetPin(
        pc_id="pc",
        native_world_id=scope.native_world_id,
        revision=1,
        operation_id=op,
        initiative_bonus=1,
    )
    with checked_unit_of_work() as conn:
        equipment.ledger.save(conn, saved, draft, lambda: None)

    def load():
        with checked_unit_of_work() as conn:
            return combat_cast._standard(conn, scope.world_id, saved.encounter_id)

    def apply(included=False):
        record = load()
        body = equipment.inventory.Request(
            expected_revision=record.revision, pc_id="pc", revision=1, operation_id=op
        )
        view = equipment.inventory.read(scope, 3, None, record, body)
        copy = next(
            item["reference"]["instance"]
            for item in view["items"]
            if item.get("reference")
        )
        return equipment.Change(
            revision=record.revision,
            actor="a",
            operation=uuid4(),
            equipment="apply",
            observation=dict(
                view=view["active_view"],
                active=[copy],
                instance=copy,
                complete=True,
                benefits=dict(
                    observed={copy: {"worn": True}},
                    included={
                        "armor_class": [copy] if included else [],
                        "saving_throw": [],
                    },
                ),
            ),
        )

    def run(x, auth=lambda: None):
        return equipment.handle(scope, 3, None, saved.encounter_id, x, auth)

    def read(record=None, actor="a"):
        with checked_unit_of_work() as conn:
            return equipment.current(conn, scope, 3, None, record or load(), actor)

    return load, apply, run, read, rows


def test_observation_replay_clear_and_undo(placed):
    load, apply, run, read, rows = placed
    x = apply()

    def revoked():
        if load().revision == x.revision:
            raise PermissionError

    with pytest.raises(PermissionError):
        run(x, revoked)
    result = run(x)
    assert result == run(x)
    assert read()["armor_class"]["value"] == 15
    assert read()["saving_throw"]["value"] == 1
    assert read(actor="b") == {}
    assert load().draft.entities[0].ac == 14
    with pytest.raises(equipment.Conflict):
        run(x.model_copy(update={"actor": "b"}))
    second = apply(True)
    run(second)
    assert read()["armor_class"]["value"] == 14
    undo = equipment.Change(
        actor="a",
        revision=load().revision,
        operation=second.operation,
        equipment="undo",
    )
    assert run(undo) == run(undo)
    assert read()["armor_class"]["value"] == 15
    with pytest.raises(equipment.Conflict):
        run(second)
    clear = equipment.Change(
        actor="a", revision=load().revision, operation=uuid4(), equipment="clear"
    )
    assert run(clear) == run(clear)
    assert read() == {}
    run(
        equipment.Change(
            actor="a",
            revision=load().revision,
            operation=clear.operation,
            equipment="undo",
        )
    )
    assert read()["armor_class"]["value"] == 15
    rows.append(assertion("gone", "other", "holds", "i", 7, "a"))
    with pytest.raises((equipment.Conflict, HTTPException)):
        read()
    run(clear.model_copy(update={"revision": load().revision, "operation": uuid4()}))
    assert read() == {}


def test_no_rebinding_or_incomplete_evidence(placed):
    load, apply, run, read, _ = placed
    x = apply()
    data = x.model_dump(mode="json")
    with pytest.raises(ValidationError):
        equipment.Change.model_validate(data | {"bonus": 1})
    for key, value in [("observed", {}), ("included", {"armor_class": []})]:
        bad = x.model_copy(deep=True)
        setattr(bad.observation.benefits, key, value)
        with pytest.raises(equipment.Conflict):
            run(bad)
    run(x)
    with pytest.raises(HTTPException):
        run(x.model_copy(update={"revision": load().revision, "operation": uuid4()}))
    s = load()
    s.draft.entities[0].ac = 17
    with pytest.raises(equipment.Conflict):
        read(s)
    s = load()
    s.draft.entities[1].player_sheet = s.draft.entities[0].player_sheet
    with pytest.raises(equipment.Conflict):
        read(s)
    s = load()
    s.draft.mechanical_changes[-1].proof = "0" * 64
    with pytest.raises(equipment.Conflict):
        read(s)
    s = load()
    with pytest.raises((HTTPException, equipment.Conflict)):
        read(
            s.model_copy(
                update={"placement": s.placement.model_copy(update={"session": 8})}
            )
        )


def test_equipment_authorization_rechecked_before_return(placed, request, monkeypatch):
    from apps.live_control_server.routes import players

    load, apply, _, read, _ = placed
    http, _ = request.getfixturevalue("client")
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")

    @contextmanager
    def authorized(request, world):
        assert world == scope.world_id
        yield None, scope, 3

    monkeypatch.setattr(players, "authorized", authorized)
    called = []

    def recheck(request, actual, version):
        assert (scope, 3) == (actual, version)
        called.append(1)
        if len(called) == 4:
            raise HTTPException(403, "Revoked")

    monkeypatch.setattr(players, "check", recheck)
    saved = load()
    url = f"/api/live/combat/encounters/{saved.encounter_id}/equipment?world_id=harbor"
    body = apply().model_dump(mode="json")
    assert http.post(url, json=body | {"ac": 32}).status_code == 422
    assert http.post(url, json=body).status_code == 403
    assert load() == saved and read() == {}
    result = http.post(url, json=body)
    assert result.status_code == 200, result.text
    assert result.headers["Cache-Control"] == "no-store"
    assert result.json()["record"]["revision"] == saved.revision + 1
    assert read()["saving_throw"]["value"] == 1


def test_equipment_not_borrowed_at_an_earlier_turn_or_after_new_bond(placed):
    from application_state.combat_encounters.effects import EncounterEffects

    load, apply, run, read, _ = placed
    run(apply())
    saved = load()
    saved.draft.effects = EncounterEffects(
        cursor=0, processed=1, active=[], recent=[], pending=[], review_summons=[]
    )
    with pytest.raises(equipment.Conflict, match="current turn"):
        read(saved)
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")

    def append(expected, **event):
        equipment.db.append(
            scope,
            3,
            "pc",
            "a",
            revision=1,
            graph="r",
            expected=expected,
            operation=uuid4(),
            payload=dict(key="graph:other", observation=dict(session=7), **event),
        )

    append(1, stock_event=dict(units=1, origin=1))
    assert read()["armor_class"]["value"] == 15
    append(2, bond_event=dict(target=1))
    with pytest.raises(equipment.Conflict, match="Equipment changed"):
        read()


def test_armor_consumer_revalidates_before_debit(placed):
    from apps.live_control_server.services import roll_cast

    load, apply, run, _, rows = placed
    run(apply())
    saved = load()
    scope = sheets.Scope(world_id="harbor", native_world_id="native:harbor")
    report = combat_cast.handle(
        scope,
        "owner",
        saved.encounter_id,
        combat_cast.Armor(revision=saved.revision, armor=True),
        lambda: None,
        binding_version=3,
        principal=object(),
    )
    assert report["projections"]["a"]["effective"] == 15
    assert report["equipment"] == {"a": {"armor_class": 1, "saving_throw": 1}}
    contributions = equipment.Contributions(scope, 3, object(), saved)
    assert roll_cast.target_armor(saved, saved.draft.entities[0], contributions) == 15
    rows.append(assertion("gone", "other", "holds", "i", 7, "a"))
    with checked_unit_of_work() as conn:
        with pytest.raises((equipment.Conflict, HTTPException)):
            contributions.before_save(conn)
    assert load() == saved

    with checked_unit_of_work() as conn:
        updated = equipment.Contributions(scope, 3, object(), saved, conn)
        report = equipment.display(saved, updated)
        assert report["equipment"] == {"a": {"stale": True}}
        assert "a" not in report["projections"]
        with pytest.raises((equipment.Conflict, HTTPException)):
            roll_cast.target_armor(saved, saved.draft.entities[0], updated)
