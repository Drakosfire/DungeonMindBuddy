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
    (key,) = a.profiles()
    x = a.Use(
        actor="a",
        cast=uuid4(),
        activate=key,
        commit=True,
        remaining=3,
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
    assert offer["remaining"] == 2 and "spent" in offer["hold"]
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


@pytest.mark.parametrize(
    "change", [dict(face=9), dict(face=None), dict(remaining=5), dict(remaining=None)]
)
def test_bad_inputs(change):
    saved, x, stats = fixture()
    with pytest.raises(Conflict):
        a.settle(saved, x.model_copy(update=change), stats, [])
    assert not saved.draft.expenditures


def test_retcon():
    saved, x, stats = fixture(replay_fixture)
    with pytest.raises(Conflict):
        a.settle(saved, x, stats, [])
    saved.draft.effects.retcon = "first"
    draft = a.settle(saved, x, stats, [])
    assert not draft.effects.active and draft.expenditures
