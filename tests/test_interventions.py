import os
from uuid import uuid4
import pytest
from application_state.errors import ApplicationStateConflictError as Conflict
from apps.live_control_server.services import (
    combat_items as c,
    interventions as i,
    immediate,
)
from tests.test_item_actions import setup
from tests.test_action_economy import replay_fixture

worker = pytest.mark.skipif(
    not os.getenv("BUDDY_ATTACK_WORKER"), reason="installed worker replay"
)


def test_explicit_sheet_grant(monkeypatch):
    _, sheet, *_ = setup()
    (key,) = i.profiles()
    monkeypatch.setattr(immediate, "_features", lambda *_: ([], None, [key]))
    assert immediate.adjustment(None, sheet) is None
    sheet.sheet.classes = "Fighter 6"
    assert immediate.adjustment(None, sheet) == key
    monkeypatch.setattr(immediate, "_features", lambda *_: ([], None, []))
    assert immediate.adjustment(None, sheet) is None


@worker
@pytest.mark.parametrize(
    "choice,hp,left", [([0], 12, 4), ([1, 1], 12, 3), ([1, 4], 5, 3)]
)
def test_shared_balance(choice, hp, left):
    saved, sheet, x, items = setup()
    saved = saved.model_copy(update=dict(revision=x.revision))
    sheet.sheet.classes = "Fighter 6"
    sheet.sheet.abilities["str"] = 18
    items[0]["reviews"][0]["observation"]["binding"]["rider"] = None
    (key,) = i.profiles()

    def attempt():
        return c.resolve(saved, sheet, x, items, [], adjustment=key)

    def answer(faces):
        r = attempt()
        assert not saved.draft.expenditures
        x.answers.append(c.Answer(request=r["request"], value=faces))
        return r["decision"]

    answer([4])
    assert answer(choice)["needed"] == 3
    if hp < 12:
        assert answer([3])["adjustment"]["total"] == 15
    draft, _, count, _ = attempt()
    assert count == 1 and draft.entities[1].hp == hp
    assert {r.pool for r in draft.expenditures} == (
        {"action", "dice"} if choice[0] else {"action"}
    )
    after = saved.model_copy(update=dict(draft=draft, revision=x.revision + 1))
    grant = next(
        k
        for k, g in immediate.release()["grants"].items()
        if g["operation"] == "replace"
    )
    direction = immediate.Direction(
        after, draft.entities[0], ([grant], vars(sheet.sheet), []), grant, uuid4()
    )
    assert direction.left == left and direction.view["attacks"] == 1
    restored = c.cast_commit.undo(after, x.cast)
    assert restored.entities[1].hp == 12 and all(
        r.voided for r in restored.expenditures
    )


@worker
def test_unlocked_turn_and_existing_balance():
    saved, sheet, x, items = replay_fixture()
    sheet.sheet.classes = "Fighter 6"
    sheet.sheet.abilities["str"] = 18
    (key,) = i.profiles()

    def attempt():
        return c.resolve(saved, sheet, x, items, [], adjustment=key)

    with pytest.raises(Conflict, match="Unlock"):
        attempt()
    saved.draft.effects.retcon = "first"
    t = c.economy.Turn(saved, "a", vars(sheet.sheet), [], uuid4(), granted=["maneuver"])
    from application_state.combat_encounters.types import Expenditure

    saved.draft.expenditures.append(
        Expenditure(
            actor="a",
            event="prior",
            own=t.windows["own"],
            turn=t.windows["turn"],
            pool="dice",
            window=t.windows["rest"],
            units=2,
            operation="opening",
        )
    )
    t = c.economy.Turn(saved, "a", vars(sheet.sheet), [], uuid4(), granted=["maneuver"])
    fact = i.quote(t, key)
    assert fact["remaining"] == 2
    i.charge(
        t,
        fact,
        dict(
            proof=i.profiles()[key]["digest"],
            grant=key,
            pool=fact["pool"],
            before=2,
            remaining=1,
        ),
    )
    saved.draft.expenditures.extend(t.prior)
    x.answers.append(c.Answer(request=attempt()["request"], value=[4]))
    ask = attempt()
    assert ask["decision"]["remaining"] == 1
    x.answers.append(c.Answer(request=ask["request"], value=[1, 1]))
    draft, *_ = attempt()
    assert sum(e.units for e in draft.expenditures if e.pool == "dice") == 4
    assert draft.effects.retcon == "first"


def test_edited_source_cannot_grant_all_fighters(tmp_path, monkeypatch):
    import json

    folder = tmp_path / "bundle"
    folder.mkdir()
    original = i.attack_worker.BUNDLE
    (folder / "interventions.json").write_bytes(
        (original / "interventions.json").read_bytes()
    )
    changed = json.loads((original.parent / "intervention_sources.json").read_bytes())
    (row,) = changed.values()
    row["source"]["passages"] = []
    assert not immediate.match(row["source"], ["", ""], {"fighter": 6})
    (tmp_path / "intervention_sources.json").write_text(json.dumps(changed))
    monkeypatch.setattr(i.attack_worker, "BUNDLE", folder)
    i.profiles.cache_clear()
    with pytest.raises(Conflict, match="profile"):
        i.profiles()


@worker
def test_previous_turn_exhaustion_is_shared_and_skips_intervention():
    from application_state.combat_encounters.types import Expenditure
    from apps.live_control_server.services import activations

    saved, sheet, x, items = setup()
    sheet.sheet.classes = "Fighter 6"
    sheet.sheet.abilities["str"] = 18
    saved.draft.expenditures.append(
        Expenditure(
            actor="a",
            event="earlier",
            pool="dice",
            units=4,
            operation="opening",
            window=str(saved.encounter_id),
            own="prior",
            turn="prior",
        )
    )
    ability, = [k for k, p in activations.profiles().items() if p.get("payment")]
    _, offer = activations.quote(saved, "a", ability, vars(sheet.sheet), [], "check")
    assert offer["hold"] == "No dice left."
    key = next(
        k
        for k, g in immediate.release()["grants"].items()
        if g["operation"] == "replace"
    )
    command = immediate.Direction(
        saved, saved.draft.entities[0], ([key], vars(sheet.sheet), []), key, uuid4()
    )
    assert command.view["hold"] == "No dice left."
    (adjustment,) = i.profiles()
    attack = c.resolve(saved, sheet, x, items, [], adjustment=adjustment)
    x.answers.append(c.Answer(request=attack["request"], value=[4]))
    draft, *_ = c.resolve(saved, sheet, x, items, [], adjustment=adjustment)
    assert draft.entities[1].hp == 12
    assert sum(r.units for r in draft.expenditures if r.pool == "dice") == 4
