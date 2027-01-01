"""Recipient evidence must come from the same actor and reviewed inventory."""

import os
from types import SimpleNamespace as Row
from uuid import uuid4

import pytest
from fastapi import HTTPException

from apps.live_control_server.services.player_inventory import (
    active_items,
    earned,
    recipient,
    references,
)
from tests.test_inventory_references import scope, _begin


worker = pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="installed release"
)


def actor(track="Druid", level=1, branches=None):
    return Row(
        pc_id="hero",
        revision=2,
        digest="revision",
        operation_id=uuid4(),
        sheet=Row(
            extraction="manual",
            classes=f"{track} {level}",
            level=level,
            subclasses=branches,
        ),
    )


def inspect(saved, source):
    return recipient.compare(
        scope, None, saved, source, references.choices()[source]["evidence"]
    )


@worker
def test_fixed_spells_qualify_only_when_earned():
    sources = [
        k
        for k, rule in earned._routes().items()
        if any(s["kind"] == "spell_source" for s in rule["selectors"])
    ]
    assert len(sources) == 7
    for key in sources:
        assert inspect(actor(), key)["witness"]["spell"] == "Speak with Animals"
        assert inspect(actor("Cleric", 3), key)["missing"] == ["spell_source"]
        assert (
            inspect(actor("Cleric", 3, {"cleric": "life_domain"}), key)["witness"][
                "feature"
            ]
            == "Life Domain Spells"
        )
        assert inspect(actor("Cleric", 2, {"cleric": "life_domain"}), key)[
            "missing"
        ] == ["spell_source"]
        assert inspect(actor("Wizard"), key)["missing"] == ["spell_source"]
    assert inspect(actor("Paladin", 1), sources[0])["missing"] == ["spell_source"]


def compare(saved, sources, ids, intent=None):
    items = [
        dict(
            reference=dict(
                references.choices()[source], source=source, instance=str(i) * 64
            ),
            reviews=[dict(version=1)],
            basis=str(i),
        )
        for i, source in enumerate(sources)
    ]
    args = dict(
        scope=scope,
        principal=None,
        version=3,
        saved=saved,
        items=items,
        campaign="a",
        session=8,
        position=["placed", "e", 3],
    )
    view = active_items.compare(**args)["active_view"]
    query = active_items.Observation.model_validate(
        dict(
            view=view,
            instance="0" * 64,
            active=[str(i) * 64 for i in ids],
            complete=True,
            check=intent,
        )
    )
    return active_items.compare(**args, observation=query)


@worker
def test_custody_is_not_an_active_bond():
    items = ["magic_dwarven_thrower", "magic_belt_dwarvenkind", "magic_amulet_health"]
    hero = actor("Rogue")
    for inactive in ([], [2]):
        answer = compare(hero, items, inactive, _begin())
        assert answer["check"] == dict(outcome="unknown", reason="recipient")
        assert "witness" not in answer
    assert "witness" not in compare(hero, items, [0])
    assert compare(hero, items, [1], _begin())["witness"] == dict(
        bond="Belt of Dwarvenkind"
    )
    assert compare(hero, items, [1], _begin())["check"]["outcome"] == "begin"
    assert (
        compare(hero, items, [0, 1], dict(intent="observe", dead=True))["check"][
            "outcome"
        ]
        == "end"
    )
    assert inspect(hero, items[0])["missing"]
    assert (
        compare(actor(), ["magic_pearl_power"], [], _begin())["check"]["outcome"]
        == "begin"
    )


def test_draft_branches_cannot_stand_in_for_printed_evidence(monkeypatch):
    sheet = actor("Cleric", 3, {"cleric": "life_domain"}).sheet
    sheet.extraction = "pdf"

    def observed(keys, total, profile):
        assert profile.subclasses is None
        raise earned.progression._Unsupported

    monkeypatch.setattr(earned.progression, "_observed", observed)
    assert earned._grant({"cleric": 3}, sheet) is None


@pytest.mark.parametrize("kind", ["pdf", "manual"])
def test_slot_request_uses_only_observed_branches(monkeypatch, kind):
    hero = actor("Rogue", 13, {"rogue": "thief"})
    hero.sheet.extraction = kind
    monkeypatch.setattr(recipient, "_printed", lambda *_: {"rogue": 13})

    class Captured(Exception):
        pass

    def capture(packet):
        snapshot = packet["instance_limits"]
        assert snapshot["ranks"] == [("rogue", 13)]
        expected = [("rogue", "thief")] if kind == "manual" else []
        assert snapshot["branches"] == expected
        raise Captured

    monkeypatch.setattr(active_items.attack_worker, "ask", capture)
    with pytest.raises(Captured):
        compare(hero, ["magic_amulet_health"], [])


def test_reject_unobserved_provider():
    key = "magic_dwarven_thrower"
    selector = next(
        s for s in earned._routes()[key]["selectors"] if s["kind"] == "active_bond"
    )
    match = dict(
        role="active_bond",
        value=selector["provider"],
        rule=selector["rule"],
        provider=selector["provider"],
    )
    answer = dict(source=key, decision="applies", matches=[match])
    with pytest.raises(HTTPException):
        earned.witness(answer, {}, {"rogue": 1})
    labels = {("active_bond", match["value"]): dict(bond="title")}
    assert earned.witness(answer, labels, {"rogue": 1}) == dict(
        witness=dict(bond="title")
    )
    match["provider"] = "other"
    with pytest.raises(HTTPException):
        earned.witness(answer, labels, {"rogue": 1})
