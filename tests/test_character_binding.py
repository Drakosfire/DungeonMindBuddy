from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest
from pypdf.generic import NameObject

from apps.live_control_server.services import character_binding as b
from apps.live_control_server.services.character_evidence import extract_evidence
from apps.live_control_server.services.character_review import (
    Correction,
    History,
    Original,
    Rename,
    accept,
)
from apps.live_control_server.services.character_structure import interpret
from tests.test_character_evidence import pin, sheet, widget


def accepted(pdf):
    source = pin(pdf)
    original = Original.from_draft(interpret(extract_evidence(pdf, source)))
    history, reading = accept(
        History(original=original),
        author="owner",
        when=datetime.now(timezone.utc),
        expected=None,
        base=original.base,
        changes=(),
    )
    return history, source, reading.interpretation.version


def test_private(monkeypatch):
    if not os.getenv("RB_SHEET"):
        pytest.skip("private sheet")
    h, source, version = accepted(Path(os.environ["RB_SHEET"]).read_bytes())
    from apps.live_control_server.services.live_pool import bind as offer
    assert offer((h, b.replay(h)))["dc"] == 15
    p = b.character_storage.Pin(
        world_id="m", native_world_id="w", pc_id="p", revision=1, owner_id="owner"
    )

    def load(request):
        assert request == p
        return h, b.replay(h)

    monkeypatch.setattr(b.character_storage, "load", load)
    result = b.load_binding(p, source=source, version=version)
    assert result.gaps == {}
    assert (
        result.definition
        == "8ade26784334f405f04b7a4a19ba6cbe6d7ba2e39f7030e0b0f897d6369543ab"
    )
    assert {k: v.value for k, v in result.inputs.items()} == dict(
        attack=7, dc=15, proficiency=3, slot=3
    )
    assert result.choices == {"mood": ("fuming", "mirthful", "tricksy")}
    assert len(result.inputs["slot"].spans) == 4
    assert len(result.identity) == 4


DATA = json.dumps(
    dict(
        schema="sheet-binding.v1",
        definition="1" * 64,
        ability="fabricate",
        book="workshop",
        page=9,
        row=dict(
            name_prefix="Task",
            name="Build drone",
            reference_prefix="Manual",
            reference="Workshop 9",
            context_prefix="Bay",
            context_field="Site",
        ),
        numbers=dict(power=dict(field="Power", scope="page", minimum=1, maximum=10)),
        supported=dict(
            key="grade", value=2, context="Shop", requires={"Rack": "Tier II"}
        ),
        choice="mode",
        variants=["scan", "lift"],
    )
).encode()
PIN = sha256(DATA).hexdigest()


def example(extra=(), **changes):
    fields = dict(
        Task7="Build drone",
        Manual7="Workshop 9",
        Bay7="Shop",
        Site="Shop",
        Power="+4",
        Rack="Tier II",
    )
    fields.update(changes)
    pdf, _ = sheet(
        [
            widget(k, v, FT=NameObject("/Tx"))
            for k, v in [*fields.items(), *extra]
            if v is not None
        ],
        [widget("Power", "9", FT=NameObject("/Tx"))],
    )
    return accepted(pdf)


def bind(args):
    return b.project(*args, DATA, trusted_digest=PIN)


def test_unrelated():
    result = bind(example())
    assert not result.gaps
    assert result.inputs["power"].value == 4
    assert result.inputs["grade"].value == 2
    assert result.choices == {"mode": ("scan", "lift")}


@pytest.mark.parametrize(
    "changes,key",
    [
        (dict(Manual7="Other 9"), "identity"),
        (dict(Bay7="Other"), "identity"),
        (dict(extra=[("Task8", "Build drone")]), "identity"),
        (dict(extra=[("Power", "4")]), "power"),
        (dict(Power=None), "power"),
        (dict(Power="11"), "power"),
        (dict(Power=""), "power"),
        (dict(Rack="Tier III"), "grade"),
    ],
)
def test_gap(changes, key):
    result = bind(example(**changes))
    assert key in result.gaps and key not in result.inputs
    if key == "identity":
        assert not result.inputs and not result.choices


def test_stale_and_correction():
    h, s, v = example()
    for k, x in dict(
        managed_world="other",
        native_world="other",
        pc="other",
        revision=2,
        sha256="2" * 64,
    ).items():
        with pytest.raises(ValueError, match="pinned"):
            bind((h, s.model_copy(update={k: x}), v))
    with pytest.raises(ValueError, match="pinned"):
        bind((History(original=h.original), s, v))
    with pytest.raises(ValueError, match="Profile"):
        b.project(h, s, v, DATA + b" ", trusted_digest=PIN)
    entry = next(
        e for e in h.original.reading.interpretation.entries if e.label == "Power"
    )
    new, reading = accept(
        h,
        author="owner",
        when=datetime.now(timezone.utc),
        expected=v,
        base=h.original.base,
        changes=(
            Correction(
                change=Rename(kind="label", target=entry.id, replacement="Reserve"),
                assertion="Different measurement",
            ),
        ),
    )
    with pytest.raises(ValueError, match="pinned"):
        bind((new, s, v))
    assert bind((new, s, reading.interpretation.version)).gaps == {"power": "review"}


def test_catalog_binding(monkeypatch):
    fields = dict(
        spellName2="Summon Fey",
        spellPage2="PHB-2024 326",
        spellSource2="Warlock",
        spellCastingClass0="Warlock",
        spellHeader3="=== 3rd LEVEL ===",
        spellSlotHeader3="2 Pact OO",
        spellAtkBonus0="+6",
        spellSaveDC0="14",
    )
    pdf, _ = sheet(
        [widget("ProfBonus", "+2", FT=NameObject("/Tx"))],
        [widget(k, v, FT=NameObject("/Tx")) for k, v in fields.items()],
    )
    h, s, v = accepted(pdf)
    p = b.character_storage.Pin(
        world_id="m", native_world_id="w", pc_id="p", revision=1, owner_id="owner"
    )
    calls = []

    def load(key):
        calls.append(key)
        if key != p:
            return None
        return h, b.replay(h)

    monkeypatch.setattr(b.character_storage, "load", load)
    with pytest.raises(ValueError, match="pin mismatch"):
        b.load_binding(p.model_copy(update={"pc_id": "other"}), source=s, version=v)
    assert not calls
    with pytest.raises(ValueError, match="No accepted"):
        b.load_binding(p.model_copy(update={"owner_id": "other"}), source=s, version=v)
    result = b.load_binding(p, source=s, version=v)
    assert not result.gaps
    assert {k: i.value for k, i in result.inputs.items()} == dict(
        attack=6, dc=14, slot=3, proficiency=2
    )


def test_provider_and_operation_boundary(monkeypatch):
    from uuid import uuid4
    from types import SimpleNamespace
    from contextlib import nullcontext
    from fastapi import Response, HTTPException
    from apps.live_control_server.routes import players
    from apps.live_control_server.services import companion_provider as provider

    fields = dict(
        spellName7="Summon Fey",
        spellPage7="PHB-2024 326",
        spellSource7="Warlock",
        spellCastingClass0="Warlock",
        spellHeader3="=== 3rd LEVEL ===",
        spellSlotHeader3="2 Pact OO",
        spellAtkBonus0="+7",
        spellSaveDC0="15",
        ProfBonus="+3",
    )
    pdf, _ = sheet([widget(k, v, FT=NameObject("/Tx")) for k, v in fields.items()])
    h, s, v = accepted(pdf)
    op = uuid4()
    scope = players.store.Scope(world_id="m", native_world_id="w")
    monkeypatch.setattr(
        players,
        "authorized",
        lambda *_: nullcontext((SimpleNamespace(subject="owner"), scope, 1)),
    )
    monkeypatch.setattr(
        players.store,
        "history",
        lambda *_: [SimpleNamespace(revision=1, operation_id=op, digest=s.sha256)],
    )
    monkeypatch.setattr(players.readings, "load", lambda pin: (h, b.replay(h)))

    def fetch(operation=op, expected=None):
        return players.reading(
            None,
            Response(),
            "m",
            "p",
            1,
            "w",
            1,
            companion_operation=operation,
            expected_reading=expected,
        )

    card = fetch()
    assert card == fetch(expected=v)
    assert card["version"] == v and card["occurrence"]
    assert (card["hp"], card["ac"], card["rounds"]) == (30, 15, 600)
    assert len(card["variants"]) == 3
    assert "DC 15" in card["variants"][1]["text"]
    assert any("+7" in line["text"] for line in card["lines"])
    assert "spans" not in json.dumps(card)
    for kwargs in ({"operation": uuid4()}, {"expected": "0" * 64}):
        with pytest.raises(HTTPException) as caught:
            fetch(**kwargs)
        assert caught.value.status_code == 409
    monkeypatch.setattr(provider, "PIN", "0" * 64)
    with pytest.raises(HTTPException):
        fetch()


def test_pool_binding_and_stale_expenditure():
    from apps.live_control_server.services.live_pool import bind as offer, validate_change, Conflict
    from application_state.combat_encounters.types import PoolReceipt

    fields = dict(spellName1="Sleep", spellSource1="Archfey Spells (Always Prepared)",
                  spellPage1="PHB-2024 317", spellCastingClass0="Warlock",
                  spellSaveDC0="15", spellHeader3="=== 3rd LEVEL ===", spellSlotHeader3="2 Pact OO")
    def build():
        pdf, _ = sheet([widget(k, v, FT=NameObject("/Tx")) for k, v in fields.items()])
        h, _, _ = accepted(pdf)
        return offer((h, b.replay(h)))
    card = build()
    assert card["dc"] == 15 and card["pool"]["level"] == 3
    fields["spellPage1"] = "Other 317"
    assert build() is None
    change = PoolReceipt(native="w", pc="p", pool="pact", actor="a", reading=card["version"],
                         sequence=1, starting=2, remaining=1, operation="cast")
    validate_change(dict(**card, sequence=0, remaining=None), change)
    live = dict(**card, sequence=1, remaining=1)
    with pytest.raises(Conflict):
        validate_change(live, change)
    with pytest.raises(Conflict):
        validate_change(live, change.model_copy(update=dict(sequence=2)))
    validate_change(live, change.model_copy(update=dict(sequence=2, starting=1, remaining=2, operation="rest")))
