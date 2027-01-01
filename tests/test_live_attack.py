import os
from types import SimpleNamespace as NS

import pytest

from application_state.combat_encounters.types import CombatEncounterRecord
from application_state.errors import ApplicationStateConflictError
from apps.live_control_server.services import combat_cast as c
from contracts.character_interpretation import Widget
from tests.test_combat_actor_snapshot import UID, active, record


def fixture(blast=True, effects=()):
    saved = CombatEncounterRecord.model_validate(
        record(
            [{"id": i, "ac": 15, "hp": 40, "max_hp": 40} for i in ("a", "b")], effects
        )
    )
    name = "Eldritch Blast" if blast else "Fire Bolt"
    source = "Warlock" if blast else "Eldritch Invocations"
    fields = {
        "ProfBonus": "+3",
        "spellName1": name,
        "spellCastingClass0": "Warlock",
        "spellCastingAbility0": "CHA",
        "spellSource1": source,
        "spellPage1": "PHB-2024 " + ("267" if blast else "274"),
        "spellSaveHit1": "+7",
        "spellAtkBonus0": "+7",
    }
    spans = [
        NS(id=k, page=5, text=v, locator=Widget(field=k, occurrence=1))
        for k, v in fields.items()
    ]
    reading = NS(
        evidence=NS(spans=spans),
        interpretation=NS(
            entries=[], unresolved=[], review="accepted", version="a" * 64
        ),
    )
    pair = NS(original=NS(reading=reading)), reading
    sheet = {
        "classes": "Warlock 6",
        "abilities": {"cha": 18},
        "attacks": name + " · +7 · " + ("1d10+4 Force" if blast else "2d10 Fire"),
    }
    a = c.Attempt(
        revision=1,
        actor="a",
        cast=UID,
        occurrence="spellName1",
        version="a" * 64,
        sequential_srd=True,
    )
    return saved, a, pair, sheet


def test_reading():
    _, a, pair, sheet = fixture()
    assert c.bind(pair, sheet, a)[2]["printed_damage_bonus"] == 4
    a.version = "b" * 64
    with pytest.raises(ApplicationStateConflictError):
        c.bind(pair, sheet, a)


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
@pytest.mark.parametrize("blast", [True, False])
def test_worker(blast):
    saved, a, pair, sheet = fixture(blast, [active("focus", "b", ["b"])])

    def run():
        return c.evaluate(saved, a, c.bind(pair, sheet, a))

    if blast:
        assert run()["status"] == "feature"
        a.selected = True
    assert run()["decision"]["count"] == (2 if blast else 1)
    a.targets = ["b"] * (2 if blast else 1)
    a.rulings = {"b": c.Ruling(scope="character", save=1)}
    a.reviewed = {"focus": "neutral"}
    for _ in range(8):
        r = run()
        if r["status"] != "ask":
            break
        q = r["decision"]
        reply = (
            {"faces": [3] * q["count"], "apply": blast}
            if q["kind"] == "damage"
            else {"d20": [10 if q["kind"] == "attack" else 2], "dice": {}}
        )
        a.answers.append({"request": r["request"], "value": reply})
    assert r["status"] == "proposal" and r["ended"] == ["focus"]
    assert r["events"][-1]["life"]["hp"] == (26 if blast else 34)
    assert run() == r
    from apps.live_control_server.services import cast_commit

    draft = cast_commit.change(saved, a, r)
    assert draft.last_cast.damage == (14 if blast else 6) and not draft.effects.active
    assert [i.model_dump() for i in draft.last_cast.impacts] == [
        dict(index=j, source="a", target="b", taken=n)
        for j,n in enumerate([7,7] if blast else [6])
    ]
    prior = cast_commit.undo(
        saved.model_copy(update={"revision": 2, "draft": draft}), a.cast
    )
    assert (
        prior.effects == saved.draft.effects and prior.entities == saved.draft.entities
    )


def test_dice_conflict():
    _, a, pair, sheet = fixture(False)
    sheet["attacks"] = sheet["attacks"].replace("2d10", "2d6")
    with pytest.raises(ApplicationStateConflictError):
        c.bind(pair, sheet, a)


def test_authority(monkeypatch):
    saved, a, pair, sheet = fixture(False)
    a.sequential_srd = False
    with pytest.raises(ApplicationStateConflictError):
        c.evaluate(saved, a, c.bind(pair, sheet, a))
    a.sequential_srd = True
    with pytest.raises(ApplicationStateConflictError):
        c.evaluate(
            saved,
            a.model_copy(
                update={
                    "reviewed": {"other": "neutral"},
                    "targets": ["b"],
                    "rulings": {"b": c.Ruling(scope="monster")},
                }
            ),
            c.bind(pair, sheet, a),
        )
    monkeypatch.setenv("BUDDY_ATTACK_WORKER", "/invalid/missing-attack-worker")
    c.attack_worker.stop()
    with pytest.raises(ApplicationStateConflictError):
        c.attack_worker.ask({})


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
def test_changed_state():
    saved, a, pair, sheet = fixture(True, [active("focus", "b", ["a"])])
    a.selected = True
    a.targets = ["b", "b"]
    a.rulings = {"b": c.Ruling(scope="character", save=1)}
    a.reviewed = {"focus": "spell_bless"}

    def run():
        return c.evaluate(saved, a, c.bind(pair, sheet, a))

    first = run()
    assert first["decision"]["dice"] == {"focus": 4}
    for value in [
        {"d20": [7], "dice": {"focus": 2}},
        {"faces": [5], "apply": True},
        {"d20": [2], "dice": {}},
    ]:
        a.answers.append({"request": run()["request"], "value": value})
    assert run()["decision"]["dice"] == {}
    pair[1].interpretation.version = a.version = "b" * 64
    assert run()["status"] == "invalid"


@pytest.mark.parametrize("legacy", [True, False])
def test_atomic_undo(legacy):
    from apps.live_control_server.services import cast_commit
    from tests.test_combat_interactions import with_history

    effects = [
        active("root", "b", ["a"]),
        dict(active("child", "b", ["a"]), owner_id="root", concentration=False),
    ]
    saved, a, _, _ = fixture(True, effects)
    raw = saved.model_dump(mode="json", by_alias=True)
    with_history(raw, {})
    if legacy:
        raw["draft"]["effects"]["history"]["intervals"].pop(0)
    saved = CombatEncounterRecord.model_validate(raw)
    a.targets = ["b", "b"]
    result = {
        "cast": str(a.cast),
        "ended": ["root"],
        "receipt": "d" * 64,
        "artifact": "b" * 64,
        "events": [
            {
                "target": "b",
                "hit": True,
                "allocation": {"taken": 7},
                "life": {
                    "hp": hp,
                    "temporary": 0,
                    "dead": False,
                    "incapacitated": False,
                    "prone": False,
                },
            }
            for hp in (33, 26)
        ],
    }
    draft = cast_commit.change(saved, a, result)
    assert draft.entities[1].hp == 26 and not draft.effects.active
    after = saved.model_copy(update={"revision": 2, "draft": draft})
    original = cast_commit.undo(after, a.cast)
    assert (
        original.entities == saved.draft.entities
        and original.effects == saved.draft.effects
    )
    with pytest.raises(ApplicationStateConflictError):
        cast_commit.undo(after.model_copy(update={"revision": 3}), a.cast)


def test_handler(monkeypatch):
    from contextlib import nullcontext

    if not os.getenv("BUDDY_ATTACK_WORKER"):
        def quote(data):
            cost=data["economy"]
            return dict(status="quoted", balances={"slot":{"left":1}},
                choices={"Magic":[{"receipts":[dict(actor="a", pool="action", units=1,
                window=cost["windows"]["own"],event=cost["event"])]}]})
        monkeypatch.setattr(c.attack_worker,"ask",quote)
    saved, a, pair, sheet = fixture(False)
    pin = {
        "pc_id": "hero",
        "native_world_id": "native",
        "revision": 1,
        "operation_id": UID,
        "initiative_bonus": None,
    }
    raw = saved.model_dump(mode="json", by_alias=True)
    raw["draft"]["active_turn_entity_id"] = "a"
    raw["draft"]["entities"][0]["player_sheet"] = pin
    saved = CombatEncounterRecord.model_validate(raw)
    a.commit = True
    a.targets = ["b"]
    current = [saved]

    def write(conn, **kw):
        assert kw["expected_revision"] == current[0].revision
        current[0] = CombatEncounterRecord.model_validate(
            {**raw, "draft": kw["draft"], "revision": current[0].revision + 1}
        )
        return current[0]

    def query(sql, params):
        return NS(fetchone=lambda: (sheet,) if "SELECT sheet" in sql else None)

    scope = NS(
        world_id=saved.world_id,
        native_world_id="native",
        model_dump=lambda: {"world_id": saved.world_id, "native_world_id": "native"},
    )
    monkeypatch.setattr(
        c, "checked_unit_of_work", lambda: nullcontext(NS(execute=query))
    )
    monkeypatch.setattr(c.access, "guard", lambda *a, **k: None)
    monkeypatch.setattr(c.repo, "get_encounter", lambda *a, **k: current[0])
    monkeypatch.setattr(c.repo, "cas_replace_draft", write)
    monkeypatch.setattr(c.storage, "_history", lambda *a: pair)
    monkeypatch.setattr(
        c,
        "evaluate",
        lambda *args, equipment: {
            "status": "proposal",
            "cast": UID,
            "ended": [],
            "receipt": "c" * 64,
            "artifact": "d" * 64,
            "events": [{"target": "b", "hit": False}],
        },
    )

    def run(body, auth=lambda: None):
        return c.handle(scope, "owner", saved.encounter_id, body, auth)

    def deny():
        raise PermissionError

    with pytest.raises(PermissionError):
        run(a, deny)
    assert current[0].revision == 1
    with pytest.raises(ApplicationStateConflictError):
        run(a.model_copy(update={"revision": 2}))
    scope.native_world_id = "foreign"
    with pytest.raises(ApplicationStateConflictError):
        run(a)
    scope.native_world_id = "native"
    monkeypatch.setattr(c.repo, "cas_replace_draft", lambda *args, **kw: None)
    with pytest.raises(ApplicationStateConflictError):
        run(a)
    monkeypatch.setattr(c.repo, "cas_replace_draft", write)
    assert run(a) == run(a) and current[0].revision == 2
    with pytest.raises(ApplicationStateConflictError):
        run(a.model_copy(update={"selected": True}))
    undo = c.Undo(undo=a.cast, revision=2)
    assert run(undo) == run(undo) and current[0].revision == 3
    with pytest.raises(ApplicationStateConflictError):
        run(a)


def test_cast_ends_linked_summon():
    from apps.live_control_server.services import cast_commit

    effect = active("summon", "a", ["b"])
    effect["summon_ids"] = ["b"]
    saved, a, _, _ = fixture(False, [effect])
    raw = saved.model_dump(mode="json", by_alias=True)
    raw["draft"]["entities"][1].update(
        companion={"controller_id": "a", "initiative": "after"},
        companion_card={
            "kind": "Spirit",
            "source": "Magic",
            "definition": "a" * 64,
            "version": "b" * 64,
            "effect_id": "summon",
            "lines": [{"label": "AC", "text": "15"}],
        },
    )
    saved = CombatEncounterRecord.model_validate(raw)
    a.targets = ["b"]
    draft = cast_commit.change(
        saved,
        a,
        {
            "cast": UID,
            "ended": [],
            "receipt": "a" * 64,
            "artifact": "b" * 64,
            "events": [
                {
                    "hit": True,
                    "allocation": {"taken": 40},
                    "target": "b",
                    "life": {
                        "hp": 0,
                        "temporary": 0,
                        "dead": True,
                        "incapacitated": False,
                        "prone": False,
                    },
                }
            ],
        },
    )
    assert not draft.effects.active and draft.effects.review_summons == ["b"]
    assert (
        cast_commit.undo(
            saved.model_copy(update={"revision": 2, "draft": draft}), a.cast
        ).effects
        == saved.draft.effects
    )


def test_reader_cannot_partially_undo_paid_cast():
    from apps.live_control_server.services import cast_commit

    saved, attempt, _, _ = fixture()
    payment = {
        "native": "world",
        "pc": "pc",
        "actor": "a",
        "pool": "slot:2",
        "reading": attempt.version,
        "sequence": 1,
        "starting": 1,
        "remaining": 0,
        "operation": "cast",
        "spent_turn": attempt.version,
    }
    raw = saved.model_dump(mode="json", by_alias=True)
    raw["draft"]["last_cast"] = {
        "payment": payment,
        "cast": str(attempt.cast),
        "revision": 1,
        "request": attempt.version,
        "receipt": attempt.version,
        "artifact": attempt.version,
        "before": {},
        "effects": None,
        "undone": False,
        "hits": 0,
        "damage": 0,
    }
    with pytest.raises(ApplicationStateConflictError, match="Paid undo"):
        cast_commit.undo(CombatEncounterRecord.model_validate(raw), attempt.cast)


def test_legacy_resource_write_cannot_supply_turn():
    from apps.live_control_server.services.live_pool import validate_change

    with pytest.raises(ApplicationStateConflictError, match="Turn evidence"):
        validate_change(None, NS(spent_turn="a" * 64))


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
@pytest.mark.parametrize("focus", [False, True])
@pytest.mark.parametrize("boosted", [False, True])
def test_area_cantrip(focus, boosted):
    saved, a, pair, sheet = fixture(
        False, [active("focus", "b", ["b"])] if focus else []
    )
    fields = {
        "spellCastingClass0": "Wizard",
        "spellSource1": "Wizard",
        "spellCastingAbility0": "INT",
        "spellName1": "Acid Splash",
        "spellPage1": "PHB-2024 239",
        "spellSaveDC0": "15",
    }
    for span in pair[1].evidence.spans:
        if span.id == "spellAtkBonus0":
            span.locator = Widget(field="spellSaveDC0", occurrence=1)
        span.text = fields.get(span.locator.field, span.text)
    sheet.update(classes="Wizard 6", abilities={"int": 18}, attacks="")

    def bonus(actor, prop):
        assert prop == "saving_throw"
        if actor == ("b" if focus else "a"):
            return {"base": 0, "value": 1}

    def run():
        return c.evaluate(
            saved, a, c.bind(pair, sheet, a), equipment=bonus if boosted else None
        )

    assert run()["decision"]["area"]
    a.targets = ["b", "a"]
    a.rulings = {k: c.Ruling(scope="character", modifier=0) for k in a.targets}
    a.rulings["b"].cover = "half"
    with pytest.raises(c.Conflict, match="Unexpected cover"):
        run()
    a.rulings["b"].cover = None
    if focus:
        a.reviewed = {"focus": "neutral"}
        a.rulings["b"].save = 1
    r = run()
    assert r["decision"]["shared"] is True
    a.targets.pop()
    other = a.rulings.pop("a")
    individual = run()["decision"]
    assert not individual["shared"] and individual["target"] == "b"
    a.targets.append("a")
    a.rulings["a"] = other
    assert r["decision"]["count"] == 2
    a.answers.append({"request": r["request"], "value": {"faces": [5, 6]}})
    for _ in range(2):
        r = run()
        assert r["decision"]["kind"] == "save"
        a.answers.append(
            {
                "request": r["request"],
                "value": {
                    "d20": [
                        14
                        if boosted and not focus
                        else (20 if r["decision"]["target"] == "a" else 1)
                    ],
                    "dice": {},
                },
            }
        )
    r = run()
    if focus:
        assert r["decision"]["kind"] == "concentration"
        a.answers.append(
            {
                "request": r["request"],
                "value": {"d20": [8 if boosted else 1], "dice": {}},
            }
        )
        r = run()
        assert r["ended"] == ([] if boosted else ["focus"])
        assert a.rulings["b"].save == 1
    assert all(ruling.modifier == 0 for ruling in a.rulings.values())
    assert [e["life"]["hp"] for e in r["events"]] == [29, 40]
    from apps.live_control_server.services import cast_commit

    draft = cast_commit.change(saved, a, r)
    assert draft.last_cast.damage == 11
    copy = type(draft).model_validate_json(draft.model_dump_json(by_alias=True))
    assert (
        cast_commit.undo(
            saved.model_copy(update={"revision": 2, "draft": copy}), a.cast
        ).entities
        == saved.draft.entities
    )
    a.targets = ["b", "b"]
    with pytest.raises(ApplicationStateConflictError):
        run()


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
@pytest.mark.parametrize("cover", ["none", "half", "three_quarters"])
@pytest.mark.parametrize("roll,expected", [(12, 29), (13, 40)])
def test_direct_save(cover, roll, expected):
    saved, a, pair, sheet = fixture(False, [armed()])
    fields = {
        "spellCastingClass0": "Cleric",
        "spellSource1": "Cleric",
        "spellCastingAbility0": "WIS",
        "spellName1": "Sacred Flame",
        "spellPage1": "SRD 5.2.1 159",
        "spellSaveDC0": "15",
    }
    for span in pair[1].evidence.spans:
        if span.id == "spellAtkBonus0":
            span.locator = Widget(field="spellSaveDC0", occurrence=1)
        span.text = fields.get(span.locator.field, span.text)
    sheet.update(classes="Cleric 6", abilities={"wis": 18}, attacks="")

    def run():
        return c.evaluate(saved, a, c.bind(pair, sheet, a))

    q = run()["decision"]
    assert q["direct"]["visible"] and q["count"] == 1
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character", modifier=2, cover=cover)}
    with pytest.raises(c.Conflict):
        run()
    a.requirements_checked = True
    for bad in [None, "total"]:
        a.rulings["b"].cover = bad
        with pytest.raises(c.Conflict):
            run()
    a.rulings["b"].cover = cover
    r = run()
    assert r["decision"]["count"] == 2
    assert r["decision"]["target"] == "b" and not r["decision"]["shared"]
    a.answers.append({"request": r["request"], "value": {"faces": [5, 6]}})
    r = run()
    assert r["decision"]["bonus"] == 2
    a.answers.append({"request": r["request"], "value": {"d20": [roll], "dice": {}}})
    assert run()["events"][0]["life"]["hp"] == expected
    a.rulings["b"].cover = "none" if cover != "none" else "half"
    with pytest.raises(c.Conflict):
        run()


def armed(incoming=True, target="b"):
    effect = active("armed", "a", [target])
    if incoming:
        row = next(
            i
            for i in c._attack_catalog()["rows"]
            if i.get("on_hit", {}).get("kind") == "next_attack"
        )
        term = row["on_hit"]
    else:
        row = next(
            i
            for i in c.save_cast.catalog()
            if i.get("save", {}).get("on_failure", {}).get("kind") == "next_attack"
        )
        term = row["save"]["on_failure"]
    effect.update(
        concentration=False,
        next_attack=dict(
            term, action=row["action"], program=c.digest(term), turn_started=False
        ),
    )
    return effect


@pytest.mark.parametrize("incoming", [True, False])
@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
def test_next_roll_miss(incoming, monkeypatch):
    effect = armed(incoming, "b" if incoming else "a")
    saved, a, pair, sheet = fixture(False, [effect])
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character")}

    def run():
        return c.evaluate(saved, a, c.bind(pair, sheet, a))

    q = run()
    assert q["decision"]["mode"] == effect["next_attack"]["mode"]
    a.answers.append(dict(request=q["request"], value=dict(d20=[1, 1], dice={})))
    (event,) = run()["events"]
    assert not event["hit"] and event["consumed"] == ["armed"]
    from apps.live_control_server.services import cast_commit

    result = run()
    draft = cast_commit.change(saved, a, result)
    assert not draft.effects.active
    assert (
        cast_commit.undo(
            saved.model_copy(update={"revision": 2, "draft": draft}), a.cast
        ).effects
        == saved.draft.effects
    )
    ask = c.attack_worker.ask

    def omit(data):
        reply = ask(data)
        if reply.get("events"):
            reply["events"][0].pop("consumed")
        return reply

    monkeypatch.setattr(c.attack_worker, "ask", omit)
    with pytest.raises(c.Conflict, match="attack modifiers"):
        run()
    saved.draft.effects.active[0].next_attack.program = "c" * 64
    with pytest.raises(ApplicationStateConflictError, match="next attack"):
        c.evaluate(saved, a, c.bind(pair, sheet, a))


@pytest.mark.skipif(
    not os.environ.get("BUDDY_ATTACK_WORKER"), reason="release worker integration"
)
def test_unrelated_attack_keeps_modifier():
    saved, a, pair, sheet = fixture(False, [armed(False, "b")])
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character")}
    result = c.evaluate(saved, a, c.bind(pair, sheet, a))
    assert result["decision"]["mode"] == "normal"
    assert saved.draft.effects.active[0].next_attack


def test_reader_undo_first_next_roll_effect():
    from apps.live_control_server.services import cast_commit

    saved, attempt, _, _ = fixture(False, [armed()])
    raw = saved.model_dump(mode="json", by_alias=True)
    raw["draft"]["effects"]["active"][0]["id"] = "hit:" + str(attempt.cast)
    raw["draft"]["last_cast"] = {
        "cast": str(attempt.cast),
        "revision": saved.revision,
        "request": attempt.version,
        "receipt": attempt.version,
        "artifact": attempt.version,
        "before": {},
        "effects": None,
        "undone": False,
        "hits": 0,
        "damage": 0,
    }
    restored = cast_commit.undo(CombatEncounterRecord.model_validate(raw), attempt.cast)
    assert restored.effects is None and restored.last_cast.undone


def test_active_later_roll_reserves_cast_identity():
    from apps.live_control_server.services import cast_commit

    saved, attempt, _, _ = fixture(False, [armed()])
    raw = saved.model_dump(mode="json", by_alias=True)
    key = "a" * 64
    effect = active("later:" + key, "a", ["b"])
    effect.update(
        concentration=False,
        delayed=dict(
            id=key,
            cast=str(attempt.cast),
            source="a",
            target="b",
            action="opaque",
            slot=2,
            program="b" * 64,
            critical=False,
            count=2,
            sides=4,
            damage_type="Acid",
            when="end_target_next_turn",
            turn_started=False,
        ),
        instructions=[
            dict(
                action="reminder",
                timing="end",
                whose="target",
                instruction="Later",
                amount="2d4",
                dc=None,
                ends_on_success=False,
            )
        ],
    )
    raw["draft"]["effects"]["active"].append(effect)
    saved = CombatEncounterRecord.model_validate(raw)
    attempt.targets = ["b"]
    with pytest.raises(c.Conflict, match="owns this cast"):
        cast_commit.change(
            saved, attempt, {"cast": str(attempt.cast), "events": [{"target": "b"}]}
        )
    assert len(saved.draft.effects.active) == 2


def test_damage_occurrences_survive_roster_edits_but_not_undo():
    from application_state.combat_encounters.types import CastReceipt

    receipt = dict(
        cast=UID,
        revision=2,
        request="1" * 64,
        receipt="2" * 64,
        artifact="3" * 64,
        before={"old": dict(hp=15, temp_hp=1, conditions=[], defeated=False)},
        effects=None,
        undone=False,
        hits=2,
        damage=9,
    )
    assert "impacts" not in CastReceipt.model_validate(receipt).model_dump(mode="json")
    a = dict(source="caster", target="old", index=0, taken=4)
    b = dict(a, index=2, taken=5)
    parse = CastReceipt.model_validate
    assert parse(dict(receipt, impacts=[a, b])).model_dump(mode="json")["impacts"] == [
        a,
        b,
    ]
    for patch in (
        dict(index=0),
        dict(index=7),
        dict(source="other"),
        dict(target="missing"),
        dict(taken=4),
        dict(taken=True),
        dict(index=False),
    ):
        with pytest.raises(ValueError):
            parse(dict(receipt, impacts=[a, {**b, **patch}]))
    with pytest.raises(ValueError):
        parse(dict(receipt, impacts=[b, a]))
    with pytest.raises(ValueError):
        parse(dict(receipt, impacts=[a, b], undone=True))


def test_rollback_reader_can_undo_a_future_damage_receipt():
    from application_state.combat_encounters.types import CastReceipt
    from apps.live_control_server.services import cast_commit

    saved, attempt, _, _ = fixture()
    saved.draft.last_cast = CastReceipt(
        cast=attempt.cast,
        revision=saved.revision,
        request="1" * 64,
        receipt="2" * 64,
        artifact="3" * 64,
        before={"b": {"hp": 40, "temp_hp": 7, "conditions": [], "defeated": False}},
        effects=None,
        undone=False,
        hits=1,
        damage=7,
        impacts=[{"source": "a", "target": "b", "index": 0, "taken": 7}],
    )
    draft = cast_commit.undo(saved, attempt.cast)
    assert draft.last_cast.undone and not draft.last_cast.impacts
    assert draft.entities[1].temp_hp == 7


@pytest.mark.parametrize(
    "defense,expected", [("normal", 6), ("immunity", 0), ("resistance", 3)]
)
def test_absorption_and_immunity_use_taken(defense, expected):
    from apps.live_control_server.services import cast_commit

    saved, a, pair, sheet = fixture(False)
    saved.draft.entities[1].temp_hp = 12
    a.targets = ["b"]
    a.rulings = {"b": c.Ruling(scope="character", defense=defense)}
    for _ in range(3):
        result = c.evaluate(saved, a, c.bind(pair, sheet, a))
        if result["status"] == "proposal":
            break
        q = result["decision"]
        value = (
            {"d20": [15], "dice": {}}
            if q["kind"] == "attack"
            else {"faces": [3] * q["count"], "apply": False}
        )
        a.answers.append({"request": result["request"], "value": value})
    draft = cast_commit.change(saved, a, result)
    assert draft.entities[1].hp == 40
    assert draft.entities[1].temp_hp == 12 - expected
    assert draft.last_cast.damage == expected
    assert [i.taken for i in draft.last_cast.impacts] == (
        [expected] if expected else []
    )
    wire = draft.model_dump(mode="json", by_alias=True)
    assert ("impacts" in wire["last_cast"]) == bool(expected)
    after = CombatEncounterRecord.model_validate(
        {
            **saved.model_dump(mode="json", by_alias=True),
            "revision": saved.revision + 1,
            "draft": wire,
        }
    )
    assert after.draft.last_cast.impacts == draft.last_cast.impacts
    undone = cast_commit.undo(after, a.cast)
    assert not undone.last_cast.impacts and undone.entities[1].temp_hp == 12
    result["events"][0]["allocation"]["taken"] = True
    with pytest.raises(c.Conflict):
        cast_commit.change(saved, a, result)
