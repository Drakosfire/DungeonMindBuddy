from uuid import uuid4
import os, pytest
from apps.live_control_server.services import activations as a, roll_cast, cast_commit
from application_state.errors import ApplicationStateConflictError as Conflict
from tests.test_item_actions import setup
from tests.test_action_economy import replay_fixture

pytestmark = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)


def fixture(f=setup):
    saved, sheet, *_ = f()
    saved.draft.entities[0].ac = 19
    stats = vars(sheet.sheet) | dict(classes="Fighter 6", level=6)
    key, = [k for k, p in a.profiles().items() if p.get("payment")]
    x = a.Use(
        actor="a",
        cast=uuid4(),
        activate=key,
        commit=True,
        face=5,
        revision=saved.revision,
    )
    return saved, x, stats


def test_shared_spend_and_undo():
    saved, x, stats = fixture()
    draft = a.settle(saved, x, stats, [])
    assert draft.expenditures == a.settle(saved, x, stats, []).expenditures
    updated = saved.model_copy(update=dict(draft=draft, revision=saved.revision + 1))
    acct, offer = a.quote(updated, "a", x.activate, stats, [], "next")
    assert offer["remaining"] == 3 and "spent" in offer["hold"]
    assert acct.summary()["attacks"] == 2
    assert acct.balances["response"]["left"] == 1
    assert [e.name for e in draft.effects.active] == ["Disengaged", "AC +5"]
    assert (
        roll_cast.project_armor(updated)["projections"]["a"]["effective"] == 24
        and draft.entities[0].ac == 19
    )
    with pytest.raises(Conflict):
        a.settle(updated, x, stats, [])
    undone = cast_commit.undo(updated, x.cast)
    assert all(r.voided for r in undone.expenditures) and not undone.effects.active
    assert (
        a.quote(
            updated.model_copy(update=dict(draft=undone)),
            "a",
            x.activate,
            stats,
            [],
            "next",
        )[1]["hold"]
        is None
    )


@pytest.mark.parametrize("change", [dict(face=9), dict(face=None)])
def test_bad_inputs(change):
    saved, x, stats = fixture()
    with pytest.raises(Conflict):
        a.settle(saved, x.model_copy(update=change), stats, [])
    assert not saved.draft.expenditures


def test_past_debits_and_exhaustion():
    from application_state.combat_encounters.types import Expenditure
    from pydantic import ValidationError

    saved, x, stats = fixture()
    with pytest.raises(ValidationError):
        a.Use(**x.model_dump(), remaining=4)
    t, offer = a.quote(saved, x.actor, x.activate, stats, [], "inspect")
    assert offer["remaining"] == offer["resource"]["capacity"] == 4
    saved.draft.expenditures.append(
        Expenditure(
            actor=x.actor,
            event="previous",
            own=t.windows["own"],
            turn=t.windows["turn"],
            pool="dice",
            window=t.windows["rest"],
            units=3,
            operation="opening",
        )
    )
    assert (
        a.quote(saved, x.actor, x.activate, stats, [], "inspect")[1]["remaining"] == 1
    )
    draft = a.settle(saved, x, stats, [])
    assert [e.units for e in draft.expenditures if e.pool == "dice"] == [3, 1]
    saved.draft.expenditures[0].units = 4
    with pytest.raises(Conflict, match="No dice"):
        a.settle(saved, x, stats, [])


def test_retcon():
    saved, x, stats = fixture(replay_fixture)
    with pytest.raises(Conflict):
        a.settle(saved, x, stats, [])
    saved.draft.effects.retcon = "first"
    draft = a.settle(saved, x, stats, [])
    assert not draft.effects.active and draft.expenditures


def test_incoming_item_and_spell_use_saved_bonus():
    from apps.live_control_server.services import (
        combat_items as items,
        combat_cast as spells,
    )
    from tests.test_live_attack import fixture as blast

    saved, x, stats = fixture()
    saved.draft.active_turn_entity_id = "b"
    saved.draft.entities[1].ac = 19
    x = x.model_copy(update={"actor": "b"})
    saved = saved.model_copy(update=dict(draft=a.settle(saved, x, stats, [])))
    saved.draft.active_turn_entity_id = "a"
    _, sheet, bow, gear = setup()
    prompt = items.resolve(saved, sheet, bow, gear, [])
    bow.answers.append(items.Answer(request=prompt["request"], value=[15]))
    draft, *_ = items.resolve(saved, sheet, bow, gear, [])
    assert draft.entities[1].hp == 12
    record, attack, pair, sheet = blast()
    record.draft.entities[1].ac = 19
    record.draft.effects = saved.draft.effects
    attack.selected = True
    attack.targets = ["b", "b"]
    attack.rulings = {"b": spells.Ruling(scope="character")}
    decision = spells.evaluate(record, attack, spells.bind(pair, sheet, attack))[
        "decision"
    ]
    assert decision["dc"] == 24


def test_retcon_same_round_keeps_only_armor():
    saved, x, stats = fixture(replay_fixture)
    state = saved.draft.effects
    state.history.ticks = state.history.ticks[:4]
    state.processed = state.cursor + 1
    state.retcon = "first"
    draft = a.settle(saved, x, stats, [])
    assert [e.name for e in draft.effects.active] == ["AC +5"]


def test_no_class_only_binding():
    from apps.live_control_server.services import immediate

    source = next(p for p in a.profiles().values() if p.get("payment"))["source"]["requires"]
    assert not immediate.match(source, ["", "Evasive Footwork"], dict(fighter=6))

def test_self_grants_without_resource():
    for key, spec in a.profiles().items():
        if spec.get("payment"):
            continue
        saved, x, stats = fixture()
        stats.update(classes=spec["source"]["class"].title() + " 5, Fighter 1", level=6)
        x = x.model_copy(update=dict(activate=key, face=None))
        with pytest.raises(Conflict):
            a.settle(saved, x.model_copy(update=dict(face=1)), stats, [])
        draft = a.settle(saved, x, stats, [])
        assert draft.expenditures == a.settle(saved, x, stats, []).expenditures
        assert [e.name for e in draft.effects.active] == ["Disengaged"]
        assert [(e.pool, e.units) for e in draft.expenditures] == [("bonus", 1)]
        after = saved.model_copy(update=dict(draft=draft, revision=saved.revision+1))
        turn, quote = a.quote(after, x.actor, key, stats, [], "again")
        assert quote["hold"] == "Bonus Action spent this turn."
        assert turn.balances["action"]["left"] == turn.balances["response"]["left"] == 1
        assert turn.summary()["attacks"] == 1


def test_printed_feature_is_required(monkeypatch):
    saved, x, stats = fixture()
    key = next(k for k, spec in a.profiles().items() if not spec.get("payment"))
    monkeypatch.setattr(a, "eligibility", lambda *args: [])
    with pytest.raises(Conflict, match="No verified"):
        a.use(None, 1, saved, x.model_copy(update=dict(activate=key, face=None)))
    assert not saved.draft.expenditures


def test_from_verified_pdf_to_sheet_and_turn(monkeypatch):
    from types import SimpleNamespace as NS
    from hashlib import sha256
    from apps.live_control_server.services import immediate
    from tests.test_character_features import layout, block, profiles

    key = next(k for k, spec in a.profiles().items() if not spec.get("payment"))
    spec = dict(a.profiles()[key], source=profiles["jump"])
    monkeypatch.setattr(a, "profiles", lambda: {key: spec})
    source = b"fixture"
    sheet = NS(pc_id="pc", revision=1, operation_id=uuid4(), digest=sha256(source).hexdigest(),
               sheet=NS(classes="Scout 2, Fighter 1", level=3))
    scope = NS(params=lambda: ("world","native"))
    calls = []
    monkeypatch.setattr(immediate.player_sheets, "source", lambda *args: source)

    def read(*args, **kwargs):
        calls.append(kwargs["input"])
        return NS(stdout="\f".join(layout(block)).encode())

    monkeypatch.setattr(immediate.subprocess, "run", read)
    card, = a.printed(scope, sheet)
    assert card["grant"] == key and card["reference"] == "Test 11"
    assert immediate._features(scope, sheet)[3] == [key]
    assert calls == [source]
    sheet.sheet.classes = "Scout 1, Fighter 2"
    assert a.printed(scope, sheet) == []
    sheet.digest = "0" * 64
    assert a.printed(scope, sheet) == []


def test_paid_feature_and_resource_are_independent(monkeypatch):
    from apps.live_control_server.services import immediate
    from tests.test_character_features import layout, block, profiles, fingerprint
    from hashlib import sha256
    from types import SimpleNamespace as NS

    key = next(k for k, spec in a.profiles().items() if spec.get("payment"))
    witness = {"class":"scout", "level":2, "page":1, "columns":[[0,40]],
               "passages":[[2, fingerprint("verified pool")]]}
    binding = dict(profiles["jump"], requires=witness)
    spec = dict(a.profiles()[key], source=binding)
    monkeypatch.setattr(a, "profiles", lambda: {key:spec})
    for paid, present in [(True,True),(False,True),(True,False)]:
        pages = layout(block if present else [])
        pages[0] = "verified pool" if paid else "unknown"
        source = "\f".join(pages).encode()
        monkeypatch.setattr(immediate.player_sheets, "source", lambda *args: source)
        monkeypatch.setattr(immediate.subprocess, "run", lambda *args, **kwargs: NS(stdout=source))
        result = immediate.verified(("w","n"), "pc", 2, uuid4(), sha256(source).hexdigest(),
                                    (("scout",2),), ("test",))
        assert result[3] == ([key] if paid and present else [])
