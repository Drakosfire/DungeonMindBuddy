import os
from uuid import uuid4

import pytest
from application_state.combat_encounters.types import PlayerSheetPin
from application_state.combat_encounters.placement import Placement
from application_state.errors import ApplicationStateConflictError as Conflict
from apps.live_control_server.services import funding as f
from tests.test_item_actions import setup

pytestmark = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)


def fixture(job="Druid", species="Forest Gnome", left=2):
    saved = setup()[0]
    placement = Placement(
        native_world_id="n",
        binding_version=1,
        graph_revision="g",
        campaign="c",
        session=2,
        relation="session",
        timeline="t",
    )
    saved = saved.model_copy(update=dict(placement=placement, encounter_id=uuid4()))
    row = saved.draft.entities[0]
    row.player_sheet = PlayerSheetPin(
        native_world_id="n",
        pc_id="pc",
        revision=1,
        operation_id=uuid4(),
        initiative_bonus=0,
    )
    stats = dict(classes=job + " 1", level=1, species=species)
    grants = f.sources(stats)
    state = (
        grants,
        "a" * 64,
        {k: (1, left) for v in grants.values() for k in v["accounts"]},
    )
    return saved, stats, state


def apply(saved, stats, state, *, pool=False, equipment=None, **opts):
    view = f.project(*state)
    if pool is not False:
        opts["choice"] = next(c["key"] for c in view["routes"] if c["pool"] == pool)
    token = opts.pop("token", view["token"])
    x = f.Use(
        actor="a",
        revision=saved.revision,
        cast=uuid4(),
        funding=token,
        commit=True,
        **opts,
    )
    turn = f.action_economy.Turn(saved, "a", stats, [], x.cast)
    draft = f.settle(
        saved, saved.draft.entities[0], x, turn, state, equipment=equipment
    )
    return saved.model_copy(update=dict(draft=draft, revision=saved.revision + 1))


def test_dual_grants_preserve_witnesses():
    saved, stats, state = fixture()
    routes = f.project(*state)["routes"]
    assert (
        len(routes) == 3
        and len(next(r for r in routes if r["pool"] == "slot:1")["sources"]) == 2
    )
    for p in ["slot:1", "gnome_forest", None]:
        after = apply(saved, stats, state, pool=p, elapsed=100 if not p else None)
        assert [(r.pool, r.remaining) for r in after.draft.pools] == (
            [(p, 1)] if p else []
        )
        (effect,) = after.draft.effects.active
        assert effect.rounds_left == 100 and "24 hours" in effect.notes
        assert {e.pool for e in after.draft.expenditures} == (
            {"action", "slot"} if p == "slot:1" else {"action"}
        )
    with pytest.raises(Conflict):
        apply(saved, stats, state, pool=None)
    assert {c["pool"] for c in f.project(*fixture("Fighter")[2])["routes"]} == {
        None,
        "gnome_forest",
        "fighter_second_wind_uses",
    }
    assert not f.sources(dict(classes="Druid 2", level=2, species="Forest Gnome"))


def test_recovery_stale_quote_and_undo(monkeypatch):
    saved, stats, state = fixture("Fighter", "Human")
    key = "fighter_second_wind_uses"
    with pytest.raises(Conflict):
        apply(saved, stats, state, pool=key, face=11)
    after = apply(saved, stats, state, pool=key, face=10)
    assert after.draft.entities[0].hp == 22 and after.draft.pools[0].remaining == 1
    with pytest.raises(Conflict):
        apply(after, stats, state, pool=key, face=5)

    class Connection:
        def execute(self, *_):
            pass

    conn = Connection()
    last = after.draft.last_cast
    draft = f.cast_commit.undo(after, last.cast)
    assert draft.entities[0].hp == 12 and all(e.voided for e in draft.expenditures)
    monkeypatch.setattr(f.paid_slots, "latest_balance", lambda *a: (3, 0))
    with pytest.raises(Conflict):
        f.undo(conn, after, last.cast, draft)
    monkeypatch.setattr(f.paid_slots, "latest_balance", lambda *a: (2, 1))
    f.undo(conn, after, last.cast, draft)
    assert draft.pools[0].remaining == 2 and draft.funding_history[-1].undone
    next_saved, _, empty = fixture("Fighter", "Human", 0)
    assert next_saved.encounter_id != saved.encounter_id
    with pytest.raises(Conflict):
        apply(
            next_saved, stats, empty, pool=key, face=1, token=f.project(*state)["token"]
        )
    for occ, n in [("finish_short_rest", 1), ("finish_long_rest", 2)]:
        rest = apply(next_saved, stats, empty, occurrence=occ)
        assert rest.draft.pools[0].remaining == n and not rest.draft.expenditures
    assert (
        apply(next_saved, stats, empty, correct=key, remaining=1)
        .draft.pools[0]
        .remaining
        == 1
    )
    with pytest.raises(Conflict):
        apply(next_saved, stats, empty, correct=key, remaining=3)


def test_unknown_and_transfer():
    s, stats, state = fixture(left=None)
    with pytest.raises(Conflict):
        apply(s, stats, state, pool="slot:1")
    rest = apply(s, stats, state, occurrence="finish_long_rest")
    assert len(rest.draft.pools) == 2 and all(
        p.remaining == 2 for p in rest.draft.pools
    )
    args = fixture("Barbarian", "Human")
    with pytest.raises(Conflict):
        apply(*args, pool="rage_uses")
    after = apply(*args, pool="rage_uses", clear=True)
    assert "manually" in after.draft.effects.active[0].notes
    assert after.draft.pools[0].remaining == 1


def test_revised_capacity_refuses_spend_but_allows_correction():
    saved, stats, state = fixture()
    state[2]["slot:1"] = (9, 4)
    view = f.project(*state)
    assert view["accounts"]["slot:1"]["left"] is None
    with pytest.raises(Conflict):
        apply(saved, stats, state, pool="slot:1")
    fixed = apply(saved, stats, state, correct="slot:1", remaining=2)
    (receipt,) = fixed.draft.pools
    assert (receipt.sequence, receipt.starting, receipt.remaining) == (10, 4, 2)
    later = fixed.model_copy(update=dict(revision=fixed.revision + 1))
    f.undo(None, later, fixed.draft.last_cast.cast, later.draft)
    assert not later.draft.funding_history[-1].undone


def test_speech_ends_hidden_and_undo_restores():
    from tests.test_standard_actions import act, die

    s, stats, state = fixture()
    hidden = act(s, "conceal", unseen=True, cover="total", roll=die(15))
    hidden.draft.expenditures = []
    cast = apply(hidden, stats, state, pool=None, elapsed=100)
    assert [e.name for e in cast.draft.effects.active] == ["Speak with Animals"]
    assert (
        f.cast_commit.undo(cast, cast.draft.last_cast.cast).effects
        == hidden.draft.effects
    )


def test_handler_rechecks_authority_and_exact_replay(monkeypatch):
    from contextlib import nullcontext
    from types import SimpleNamespace as NS
    from application_state.player_sheets import Scope
    from apps.live_control_server.services import immediate as i, combat_cast as c

    s, stats, state = fixture()
    row = s.draft.entities[0]
    p = row.player_sheet
    scope = Scope(world_id=s.world_id, native_world_id="n")
    sheet = NS(
        pc_id=p.pc_id,
        revision=p.revision,
        operation_id=p.operation_id,
        sheet=NS(**stats),
    )
    monkeypatch.setattr(i.player_sheets, "history", lambda *_: [sheet])
    monkeypatch.setattr(i, "checked_unit_of_work", lambda: nullcontext(None))

    class Conn:
        def execute(self, *a):
            return self

        def fetchone(self):
            return (p.revision, p.operation_id)

    monkeypatch.setattr(f, "checked_unit_of_work", lambda: nullcontext(Conn()))
    monkeypatch.setattr(c, "_standard", lambda *_: s)
    monkeypatch.setattr(f.character_storage, "_history", lambda *_: None)
    x = f.Use(
        revision=s.revision,
        cast=uuid4(),
        actor="a",
        funding=f.project(*state)["token"],
        commit=True,
        occurrence="finish_long_rest",
    )
    auth = []

    def handle():
        return i.handle(
            scope, 1, s.encounter_id, x, lambda: auth.append(True), NS(subject="owner")
        )

    with pytest.raises(Conflict, match="Accept"):
        handle()
    from apps.live_control_server.services.player_inventory import stock

    with monkeypatch.context() as m:
        m.setattr(f, "bind", lambda *_: state)
        m.setattr(stock.db, "history", lambda *args, **kwargs: [])
        m.setattr(f, "settle", lambda *_, equipment: dict(status="ask"))

        def revoke():
            raise Conflict("revoked")

        with pytest.raises(Conflict, match="revoked"):
            i.handle(scope, 1, s.encounter_id, x, revoke, NS(subject="owner"))
    sheet.revision += 1
    with pytest.raises(Conflict):
        handle()
    assert not auth
    s = apply(s, stats, state, occurrence="finish_long_rest")
    s.draft.last_cast.cast = x.cast
    s.draft.last_cast.request = f.digest(x.model_dump(mode="json"))
    assert handle()["status"] == "saved" and auth == [True]
    x = x.model_copy(update=dict(occurrence="finish_short_rest"))
    with pytest.raises(Conflict):
        handle()


def test_linked_costs_and_resume():
    for pool in ("ranger_favored_enemy", "slot:1"):
        saved, stats, state = fixture("Ranger", "Human")
        route = next(r for r in f.project(*state)["routes"] if r["pool"] == pool)
        facts = dict(target="b", distance=30, visible=True)
        with pytest.raises(Conflict):
            apply(saved, stats, state, pool=pool, facts=dict(facts, visible=False))
        with pytest.raises(Conflict):
            apply(saved, stats, state, pool=pool, facts=dict(facts, target="a"))
        after = apply(saved, stats, state, pool=pool, facts=facts)
        (e,) = after.draft.effects.active
        assert e.rounds_left == 600 and e.concentration and e.target_ids == ["b"]
        assert [(a.pool, a.remaining) for a in after.draft.pools] == [(pool, 1)]
        assert {a.pool for a in after.draft.expenditures} == (
            {"bonus", "slot"} if pool == "slot:1" else {"bonus"}
        )
        check = dict(link=e.id, skill="Wisdom (Survival)", modifier=3, dice=[14, 5])
        observed = apply(after, stats, state, choice=route["key"], facts=check)
        assert "17" in observed.draft.last_cast.ability

        def equipment(actor, prop):
            assert (actor, prop) == ("a", "ability_check")
            return {"base": 0, "value": 1}

        boosted = apply(
            after, stats, state, choice=route["key"], facts=check, equipment=equipment
        )
        assert "18" in boosted.draft.last_cast.ability
        assert not boosted.draft.funding_history[-1].receipts
        assert boosted.draft.pools == after.draft.pools
        assert not observed.draft.funding_history[-1].receipts
        from tests.test_item_actions import setup, c

        _, sheet, x, items = setup()
        sheet.sheet.classes = "Ranger 1"
        x = x.model_copy(update=dict(revision=after.revision))
        sheet.sheet.level = 1
        sheet.sheet.proficiency = 2
        items[0]["reviews"][0]["observation"]["binding"].pop("rider")
        for v in [[16], [1], [2]]:
            q = c.resolve(after, sheet, x, items, [])
            assert q["status"] == "ask"
            if q["decision"]["kind"] == e.name:
                x = x.model_copy(update=dict(contribution=v))
                continue
            x.answers.append(c.Answer(request=q["request"], value=v))
        changed = c.resolve(after, sheet, x, items, [])[0]
        assert changed.entities[1].hp == 5


def test_transfer_requires_drop_retains_deadline_and_undo():
    saved, stats, state = fixture("Ranger", "Human")
    stats.update(abilities={"str": 14}, proficiency=2)
    saved.draft.entities.append(
        saved.draft.entities[1].model_copy(update={"id": "c", "order": 3})
    )
    marked = apply(
        saved,
        stats,
        state,
        pool="ranger_favored_enemy",
        facts=dict(target="b", visible=True, distance=5),
    )
    e = marked.draft.effects.active[0]
    move = dict(
        choice=e.capability.choice,
        facts=dict(target="c", visible=True, distance=20, link=e.id),
    )
    with pytest.raises(Conflict):
        apply(marked, stats, state, **move)
    from apps.live_control_server.services import standard_actions

    strike = standard_actions.Use(
        actor="a",
        target="b",
        cast=uuid4(),
        form="strike",
        facts=dict(distance=5, roll=dict(faces=[20])),
        commit=True,
        revision=marked.revision,
    )
    question = standard_actions.settle(marked, strike, stats, [])
    assert question["decision"]["count"] == 2
    hit = standard_actions.settle(
        marked, strike.model_copy(update=dict(contribution=[5, 5])), stats, []
    )
    assert hit.entities[1].hp == 0
    marked.draft.round += 1
    marked.draft.expenditures = []
    e.rounds_left -= 1
    with pytest.raises(Conflict):
        apply(marked, stats, state, **move)
    marked.draft.entities[1].hp = 0
    after = apply(marked, stats, state, **move)
    assert after.draft.pools == marked.draft.pools
    assert after.draft.effects.active[0].rounds_left == 599
    assert after.draft.effects.active[0].target_ids == ["c"]
    assert [r.pool for r in after.draft.expenditures] == ["bonus"]
    undo = f.cast_commit.undo(after, after.draft.last_cast.cast)
    assert undo.effects.active == marked.draft.effects.active
    marked.draft.effects.active = []
    with pytest.raises(Conflict):
        apply(marked, stats, state, **move)


def test_owned_temporary_points_expire_once_and_undo():
    before, stats, state = fixture("Ranger", "Human")
    actor = before.draft.entities[0]
    actor.temp_hp = 1
    actor.temp_expires = "finish_long_rest"
    restored = apply(before, stats, state, occurrence="finish_long_rest")
    assert not restored.draft.entities[0].temp_hp
    undone = f.cast_commit.undo(restored, restored.draft.last_cast.cast)
    assert (
        undone.entities[0].temp_hp == 1
        and undone.entities[0].temp_expires == "finish_long_rest"
    )
    actor.temp_expires = None
    assert (
        apply(before, stats, state, occurrence="finish_long_rest")
        .draft.entities[0]
        .temp_hp
        == 1
    )


def ranked(classes, level, origin="Human", left=1):
    saved, stats, state = fixture("Fighter", origin, left=left)
    stats.update(classes=classes, level=level, speed="30 ft.")
    grants = f.sources(stats)
    stock = {k: (7, left) for grant in grants.values() for k in grant["accounts"]}
    return saved, stats, (grants, state[1], stock)


def test_local_level_and_aggregate_cannot_cross_pay_or_share_effect_values():
    save, stats, state = ranked("Wizard 10 / Fighter 4", 14, "Orc")
    heal = "fighter_second_wind_uses"
    rush = "orc_adrenaline_rush"
    view = f.project(*state)
    assert set(view["accounts"]) == {heal, rush}
    assert view["accounts"][heal]["capacity"] == 3
    assert view["accounts"][rush]["capacity"] == 5
    routes = {r["pool"]: r["effect"] for r in view["routes"]}
    assert routes[heal]["add"] == 4
    assert (
        next(e for e in routes[rush]["effects"] if e["kind"] == "temporary")["amount"]
        == 5
    )
    after = apply(save, stats, state, pool=heal, face=2)
    assert after.draft.entities[0].hp == 18
    assert [(r.pool, r.starting, r.remaining) for r in after.draft.pools] == [
        (heal, 1, 0)
    ]
    assert f.cast_commit.undo(after, after.draft.last_cast.cast).entities[0].hp == 12
    after = apply(save, stats, state, pool=rush, facts={})
    assert after.draft.entities[0].temp_hp == 5
    assert [(r.pool, r.remaining) for r in after.draft.pools] == [(rush, 0)]
    low = f.project(*fixture("Fighter", "Orc")[2])
    assert next(r for r in low["routes"] if r["pool"] == heal)["effect"]["add"] == 1
    assert low["accounts"][rush]["capacity"] == 2


def test_higher_rank_recovery_and_revision_change():
    pool = "orc_adrenaline_rush"
    saved, stats, state = ranked("Rogue 17", 17, "Orc", left=6)
    view = f.project(*state)
    assert view["accounts"][pool]["left"] == 6
    lower = ranked("Rogue 9", 9, "Orc", left=6)[2]
    updated = f.project(*lower)
    assert updated["accounts"][pool]["left"] is None
    assert updated["accounts"][pool]["capacity"] == 4
    assert not updated["routes"][0]["ready"]
    assert view["token"] != updated["token"]
    with pytest.raises(Conflict):
        apply(
            saved, stats, state, token=updated["token"], occurrence="finish_long_rest"
        )
    rest = apply(
        saved, stats, (*state[:2], {pool: (8, 0)}), occurrence="finish_short_rest"
    )
    assert rest.draft.pools[0].remaining == 6


def test_activation_dependencies_and_unknown_balances():
    pool = "fighter_second_wind_uses"
    saved, stats, state = ranked("Fighter 4", 4, left=None)
    assert f.project(*state)["accounts"][pool]["left"] is None
    with pytest.raises(Conflict):
        apply(saved, stats, state, pool=pool, face=1)
    with pytest.raises(Conflict):
        apply(saved, stats, state, occurrence="finish_short_rest")
    assert (
        apply(saved, stats, state, occurrence="finish_long_rest")
        .draft.pools[0]
        .remaining
        == 3
    )
    assert not ranked("Fighter 5", 5)[2][0]
    assert not ranked("Fighter 4", 5)[2][0]
    assert not ranked("Ranger 5", 5)[2][0]
    assert not ranked("Barbarian 5", 5)[2][0]
    assert not ranked("Unknown 8", 8, "Orc")[2][0]
    assert not ranked("Rogue 2", 2, "Half-Orc")[2][0]
    assert set(ranked("Fighter 5", 5, "Orc")[2][0]) == {"orc_adrenaline_rush"}


@pytest.mark.parametrize(
    "classes,origin,pools",
    [
        ("Artificer 1", "Orc", set()),
        ("Unknown 1", "Forest Gnome", set()),
        ("Fighter 4", "Human", {"fighter_second_wind_uses"}),
        ("Rogue 1", "Orc", {"orc_adrenaline_rush"}),
        ("Warlock 5", "Human", {"pact_magic:3"}),
        ("Bard 4 / Warlock 1", "Human", {"pact_magic:1"}),
        (
            "Warlock 3 / Fighter 2",
            "Human",
            {"pact_magic:2", "fighter_second_wind_uses"},
        ),
    ],
)
def test_unrecognized_track_preserves_both_sheet_surfaces(
    monkeypatch, classes, origin, pools
):
    from contextlib import nullcontext
    from datetime import datetime, timezone
    from types import SimpleNamespace as NS
    from application_state import player_sheets as sheets
    from apps.live_control_server.services import immediate as i
    from apps.live_control_server.services.player_inventory import (
        display,
        service as inv,
    )

    saved = fixture()[0]
    row = saved.draft.entities[0]
    scope = sheets.Scope(world_id=saved.world_id, native_world_id="n")
    principal = NS(subject="owner")
    sheet = sheets.Snapshot(
        pc_id="pc",
        revision=1,
        operation_id=row.player_sheet.operation_id,
        digest="b" * 64,
        created_at=datetime.now(timezone.utc),
        sheet=sheets.Sheet(
            name="Actor",
            classes=classes,
            level=sum(int(k.split()[-1]) for k in classes.split("/")),
            species=origin,
            inventory="Dagger",
            extraction="manual",
            speed="30 ft.",
        ),
    )
    reading = NS(
        interpretation=NS(
            review="accepted", version="a" * 64, entries=[], unresolved=[]
        ),
        evidence=NS(spans=[]),
    )
    if "/" in classes:
        from contracts.character_interpretation import Widget

        reading.evidence.spans.append(
            NS(
                id="classes",
                page=1,
                text=classes,
                locator=Widget(field="CLASS  LEVEL", occurrence=1),
            )
        )
    pair = NS(original=NS(reading=reading)), reading
    monkeypatch.setattr(f, "checked_unit_of_work", lambda: nullcontext(None))
    monkeypatch.setattr(f.character_storage, "_history", lambda *_: pair)
    monkeypatch.setattr(f.live_pool, "latest_balance", lambda *_: (1, 1))
    monkeypatch.setattr(sheets, "history", lambda *_: [sheet])
    monkeypatch.setattr(display, "sheet_facts", lambda *_: ("g", [], ["c"]))
    monkeypatch.setattr(inv.db, "campaigns", lambda *_: set())
    monkeypatch.setattr(inv.db, "history", lambda *_: [])
    monkeypatch.setattr(i, "_features", lambda *_: ([], None, None, []))
    monkeypatch.setattr(i.activations, "printed", lambda *_: [])
    monkeypatch.setattr(i.combat_inventory, "reviews", lambda *_: ([], None))

    players = inv.read(scope, 1, principal, "pc", "n", 1, 1, "c")
    combat = i._player_options(scope, 1, saved, row, principal)
    assert players["items"] and combat["menu"]["status"] == "standard"
    for view in (players, combat):
        if pools:
            assert set(view["funding"]["accounts"]) == pools
        else:
            assert view["funding"] is None

    if "/" in classes:
        reading.evidence.spans[0].text = "Warlock 5"
        state = f.bind(None, scope, sheet, principal.subject)
        assert not state or state[3] is None
        if "fighter_second_wind_uses" in pools:
            assert "fighter_second_wind_uses" in state[2]
        reading.evidence.spans.clear()
        state = f.bind(None, scope, sheet, principal.subject)
        assert not state or state[3] is None
    ask = f.attack_worker.ask

    def unavailable(request):
        if "funding_sources" in request or "funding" in request:
            raise Conflict("RulesEngine unavailable")
        return ask(request)

    monkeypatch.setattr(f.attack_worker, "ask", unavailable)
    players = inv.read(scope, 1, principal, "pc", "n", 1, 1, "c")
    combat = i._player_options(scope, 1, saved, row, principal)
    assert players["items"] and players["funding"] is None
    assert combat["menu"]["status"] == "standard" and combat["funding"] is None
    with pytest.raises(Conflict, match="unavailable"):
        f.bind(None, scope, sheet, principal.subject)


def selected_warlock():
    from types import SimpleNamespace as NS
    from contracts.character_interpretation import Widget
    from tests.test_paid_attack import wizard

    saved, stats, _ = fixture("Warlock", "Human")
    stats.update(abilities={"cha": 16}, proficiency=2)
    pair = wizard()[2]
    label = "Magic Initiate (Cleric)"
    fields = dict(
        BACKGROUND="Acolyte",
        ProfBonus="+2",
        CHA="16",
        spellSlotHeader1="1 Pact O",
        spellCastingClass0=label,
        spellCastingAbility0="CHA",
        spellSource1=label,
        spellName1="Guidance",
        spellSource2=label,
        spellName2="Light",
        spellSource3=label,
        spellName3="Guiding Bolt",
    )
    pair[1].evidence.spans[:] = [
        NS(id=k, text=v, page=5, locator=Widget(field=k, occurrence=1))
        for k, v in fields.items()
    ]
    grants = f.sources(stats, pair)
    key = "pact_magic:1"
    state = (
        grants,
        "a" * 64,
        {key: (9, 0), "background_acolyte": (3, 1)},
        f._account(stats),
    )
    return saved, stats, state, key


def test_funded_attack_uses_target_equipment():
    saved, stats, state, _ = selected_warlock()
    view = f.project(*state)
    choice = next(
        r["key"]
        for r in view["routes"]
        if r["pool"] == "background_acolyte"
        and "attack" in r["effect"]["program"]["ports"]
    )
    x = f.Use(
        actor="a",
        revision=saved.revision,
        cast=uuid4(),
        funding=view["token"],
        choice=choice,
        commit=True,
        facts=dict(target="b", distance=30, visible=True, face=9),
    )

    def settle(gear):
        turn = f.action_economy.Turn(saved, "a", stats, [], x.cast)
        return f.settle(saved, saved.draft.entities[0], x, turn, state, equipment=gear)

    def armor(actor, prop):
        assert (actor, prop) == ("b", "armor_class")
        return dict(base=14, value=15, included=[], sources={"a" * 64: 1})

    assert settle(None)["status"] == "ask"
    miss = settle(armor)
    assert miss.entities[1].hp == 12 and miss.entities[1].ac == 14
    assert miss.pools[-1].remaining == 0 and miss.last_cast.hits == 0


def test_selected_spell_and_ranked_slots_share_independent_receipts():
    saved, stats, state, key = selected_warlock()
    (route,) = [r for r in f.project(*state)["routes"] if r["pool"] == key]
    assert not route["ready"]
    after = apply(saved, stats, state, occurrence="finish_short_rest")
    (receipt,) = after.draft.pools
    assert (receipt.pool, receipt.sequence, receipt.remaining) == (
        "pact",
        10,
        1,
    )
    state[2][key] = (10, 1)
    assert any(r["ready"] and r["pool"] == key for r in f.project(*state)["routes"])


@pytest.mark.parametrize("event", ["finish_short_rest", "finish_long_rest"])
@pytest.mark.parametrize("extra", [0, 1])
def test_independent_recovery_over_all_local_levels(monkeypatch, event, extra):
    from types import SimpleNamespace

    conn = SimpleNamespace(execute=lambda *_: None)
    for level in range(1, 21 - extra):
        classes = f"Warlock {level}" + (" / Bard 1" if extra else "")
        saved, stats, base = ranked(classes, level + extra)
        independent = f._account(stats)
        assert independent.rank == level
        assert independent.terms == f.rank_account.lookup("warlock", level)
        key = independent.key
        assert f.physical(key) == "pact"
        state = (*base, independent)
        state[2][key] = (19, None)
        view = f.project(*state)
        assert not view["routes"] and view["accounts"][key]["left"] is None
        assert view["accounts"][key]["tier"] == independent.terms.tier
        after = apply(saved, stats, state, occurrence=event)
        (receipt,) = after.draft.pools
        assert (
            receipt.pool,
            receipt.sequence,
            receipt.remaining,
            receipt.operation,
        ) == ("pact", 20, independent.terms.capacity, "rest")
        assert after.draft.funding_history[-1].sources == ["warlock"]
        monkeypatch.setattr(
            f.paid_slots, "latest_balance", lambda *_: (20, receipt.remaining)
        )
        restored = after.draft.model_copy(deep=True)
        f.undo(conn, after, after.draft.last_cast.cast, restored)
        assert restored.pools[0].unrecorded and restored.pools[0].sequence == 21
        state[2][key] = (20, receipt.remaining)
        with pytest.raises(Conflict):
            apply(saved, stats, state, occurrence=event, token=view["token"])


def test_independent_account_only_accepts_witnessed_actions():
    saved, stats, base = ranked("Warlock 3", 3)
    independent = f._account(stats)
    key = independent.key
    state = (*base, independent)
    state[2][key] = (7, 0)
    assert (
        apply(saved, stats, state, correct=key, remaining=1).draft.pools[0].pool
        == "pact"
    )
    for args in [
        dict(occurrence="unrelated"),
        dict(occurrence="finish_short_rest", face=3),
        dict(correct=key, remaining=3),
        dict(correct="slot:2", remaining=1),
        dict(choice="a" * 64),
    ]:
        with pytest.raises(Conflict):
            apply(saved, stats, state, **args)
    assert f._account(dict(classes="Warlock 3 / Bard 2", level=5)) == independent
    assert not f._account(dict(classes="Warlock 3 / Bard 2", level=6))
    assert not f._account(dict(classes="Warlock 3", level=4))


def test_one_rest_updates_only_matching_grants():
    saved, stats, base = ranked("Warlock 5", 5, "Orc", left=0)
    independent = f._account(stats)
    state = (*base, independent)
    state[2][independent.key] = (9, 1)
    for event in ["finish_short_rest", "finish_long_rest"]:
        after = apply(saved, stats, state, occurrence=event)
        balances = {r.pool: r.remaining for r in after.draft.pools}
        assert balances["pact"] == 2
        terms = f.project(*state)["accounts"]["orc_adrenaline_rush"]
        assert ("orc_adrenaline_rush" in balances) == (event in terms["recover"])


def test_independent_rest_preserves_shared_receipt():
    saved, stats, base = ranked("Bard 3 / Warlock 3", 6)
    independent = f._account(stats)
    state = (*base, independent)
    state[2][independent.key] = (7, 0)
    shared = f.PoolReceipt(
        native="n",
        pc="pc",
        pool="slot:2",
        actor="a",
        reading="a" * 64,
        sequence=6,
        starting=2,
        remaining=1,
        operation="set",
    )
    saved.draft.pools = [shared.model_copy()]
    after = apply(saved, stats, state, occurrence="finish_short_rest")
    by_pool = {p.pool: p for p in after.draft.pools}
    assert by_pool["slot:2"] == shared
    assert by_pool["pact"].remaining == 2
    assert by_pool["pact"].sequence == 8


@pytest.mark.parametrize("other", [{}, {"warlock": [1, 2]}, {"warlock": [2, 1]}])
def test_mixed_account_requires_consistent_schedule(monkeypatch, other):
    capacity = f.progression._capacity

    def changed(ranks, total):
        original = capacity(ranks, total)
        if len(ranks) == 1:
            return original
        return original.model_copy(update={"independent": other})

    monkeypatch.setattr(f.progression, "_capacity", changed)
    assert f._account(dict(classes="Warlock 3", level=3)).terms.tier == 2
    with pytest.raises(f._QuoteUnavailable):
        f._account(dict(classes="Warlock 3 / Bard 2", level=5))
