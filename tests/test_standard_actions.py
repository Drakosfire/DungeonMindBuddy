import os
import pytest
from application_state.errors import ApplicationStateConflictError as Conflict
from apps.live_control_server.services import (
    standard_program as standard,
    action_economy,
    activations,
)
from tests.test_item_actions import setup

worker = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)


@worker
def test_installed_menu():
    program = standard.program()
    assert len(program["roots"]) == 12
    assert {
        entry["label"]
        for entry in program["forms"].values()
        if entry["root"] in program["roots"]
    } == set(
        "Attack Dash Disengage Dodge Help Hide Influence Magic Ready Search Study Utilize".split()
    )
    for owner in ("Fighter 1", "Wizard 1"):
        saved, sheet, *_ = setup()
        t = action_economy.Turn(
            saved, "a", vars(sheet.sheet) | dict(classes=owner, level=1), [], "q"
        )
        assert t.summary()["attacks"] == 1
        assert not t.reason("ordinary")
        assert standard.project("extend", dict(speed=30))[0]["value"] == 30


@worker
def test_disengage_identity_and_other_costs():
    (granted,) = [k for k, g in activations.profiles().items() if not g.get("payment")]
    normal, cost = standard.project("ward", {})
    assert cost == "Disengage"
    assert standard.project("ward", {}, grant=granted, verified=[granted]) == (
        normal,
        granted,
    )
    for f in ("extend", "conceal"):
        assert (
            standard.program()["forms"][f]["root"]
            in standard.alternatives([granted])[granted]
        )
    with pytest.raises(Conflict):
        standard.project("ward", {}, grant=granted)
    with pytest.raises(Conflict):
        standard.project(
            "evade",
            dict(speed=30, incapacitated=False),
            grant=granted,
            verified=[granted],
        )
    for k in set(standard.program()["alternatives"]) - {granted}:
        with pytest.raises(Conflict):
            standard.project("ward", {}, grant=k, verified=[k])


@worker
def test_round_trip_impact():
    from apps.live_control_server.services.combat_items import actor

    saved, *_ = setup()
    dest = saved.draft.entities[1]
    target = actor(dest)
    roll = dict(faces=[20], advantage=False, disadvantage=False)
    result, cost = standard.project(
        "strike",
        dict(
            roll=roll,
            ac=15,
            target=dest.id,
            defender=target,
            distance=5,
            strength=3,
            proficiency=2,
        ),
    )
    assert cost == "Attack" and result["impact"]["allocation"]["taken"] == 4
    assert result["impact"]["life"]["hp"] == dest.hp - 4


@worker
def test_conceal_and_find():
    roll = dict(faces=[13], advantage=False, disadvantage=False, modifier=3)
    result, cost = standard.project(
        "conceal", dict(roll=roll, cover="total", unseen=True)
    )
    assert result["value"] == 16 and cost == "Hide"
    outcome, op = standard.project(
        "discover", dict(roll=roll, target="a", hidden_dc=16, skill="Perception")
    )
    assert outcome["kind"] == "found" and op == "ordinary"


@worker
def test_held_and_free_forms(monkeypatch):
    held = dict(choice="ward", triggered=True, active=True)
    assert standard.project("ward", {}, held=held)[1] == "respond"
    with pytest.raises(Conflict):
        standard.project("ward", {}, held=held | dict(triggered=False))
    assert standard.project("release", dict(owns=True))[1] is None
    ok = dict(status="projected", proof=standard.PIN,
              root=standard.program()["forms"]["release"]["root"])
    for partial in (dict(operation=None), dict(result={})):
        monkeypatch.setattr(standard.attack_worker, "ask", lambda *_: ok | partial)
        with pytest.raises(Conflict):
            standard.project("release", dict(owns=True))


def test_timed_proof_rejects_malformed_lifetimes():
    from application_state.combat_encounters.effects import StandardTerm

    held = dict(kind="held", choice="cast", trigger="door opens", until="next_start", spell="a")
    assert StandardTerm(**held).spell == "a"
    for edit in [dict(until="removed"), dict(choice="ward"), dict(spell=None), dict(value=2)]:
        with pytest.raises(ValueError):
            StandardTerm(**(held | edit))
