"""Read saved item observations without rewriting the custody or stock record."""

from types import SimpleNamespace as Row
from uuid import uuid4

import pytest

from apps.live_control_server.services import combat_inventory
from apps.live_control_server.services.player_inventory import (
    bond_history,
    display,
    projection,
    references,
    service,
)
from tests.test_inventory_references import (
    _active,
    _begin,
    correction,
    key,
    scope,
    sheet,
)
from tests.test_player_inventory import assertion, world


@pytest.fixture
def dated(monkeypatch):
    saved = Row(
        **(
            vars(sheet)
            | dict(
                operation_id=uuid4(),
                sheet=Row(
                    inventory="",
                    level=1,
                    classes="Cleric 1",
                    subclasses=None,
                    extraction="manual",
                ),
            )
        )
    )
    rows = world()
    item = projection.project(rows, "pc", "a", 6, saved, [])[0]
    c = correction("magic_amulet_health")
    journal = [
        dict(
            key=key,
            version=1,
            name=item["name"],
            basis=item["basis"],
            sheet_revision=2,
            observation=c.observation.model_dump(mode="json"),
            **references.record(c, item, saved),
        )
    ]

    def source(*_):
        return "r", rows, ["a"]

    monkeypatch.setattr(display, "sheet_facts", source)
    monkeypatch.setattr(combat_inventory, "sheet_facts", source)
    monkeypatch.setattr(combat_inventory, "verify", lambda *_: None)
    monkeypatch.setattr(service.sheets, "history", lambda *_: [saved])
    monkeypatch.setattr(service.db, "history", lambda *_: journal)
    monkeypatch.setattr(service.db, "campaigns", lambda *_: {"a"})

    def players(at=7):
        return service.read(scope, 3, None, "pc", "native", 3, 2, "a", at)

    def combat(at=7, relation="end"):
        pin = Row(
            native_world_id="native",
            pc_id="pc",
            revision=2,
            operation_id=saved.operation_id,
        )
        encounter = Row(
            encounter_id=uuid4(),
            world_id="w",
            revision=3,
            placement=Row(campaign="a", session=at, relation=relation, prior=None),
            draft=Row(entities=[Row(player_sheet=pin)], round=1),
        )
        request = combat_inventory.Request(
            expected_revision=3, pc_id="pc", revision=2, operation_id=pin.operation_id
        )
        return combat_inventory.read(scope, 3, None, encounter, request)

    inv = players()
    focus = inv["items"][0]["reference"]["instance"]

    def event(at=7, release=False):
        packet = dict(
            view=inv["active_view"],
            instance=focus,
            complete=True,
            active=[focus] if release else [],
            check=(_active("release") | dict(blocked=False, rest=_begin()["rest"]))
            if release
            else _begin(),
        )
        event = bond_history.Decision.model_validate(
            dict(
                actor=bond_history.identity(scope, 3, saved),
                campaign="a",
                session=at,
                pins=bond_history.copies(inv["items"]),
                request=packet,
                recipient="unrestricted",
                capacity="already_active" if release else "available",
                result=dict(outcome="end", reason="release")
                if release
                else dict(outcome="begin", reason="begin"),
            )
        )
        return dict(
            key=key,
            version=len(journal) + 1,
            sheet_revision=2,
            observation=dict(session=at),
            bond_event=event.model_dump(mode="json"),
        )

    return Row(**locals())


def test_both_readers_observe_the_same_cutoff_without_changing_custody(dated):
    d = dated
    before = d.players()
    d.journal.append(d.event())
    after = d.players()
    assert before["items"] == after["items"]
    assert before["active_view"] != after["active_view"]
    assert after["expected"] == 2
    assert (
        after["attunement"]
        == d.combat()["attunement"]
        == dict(
            session=7, version=2, active=[d.focus], instance=d.focus, outcome="begin"
        )
    )
    assert "attunement" not in d.combat(7, "start")
    assert "attunement" not in d.players(6)
    assert d.combat(7, "session")["attunement"] == dict(review=True)
    assert d.combat(8, "start")["attunement"] == after["attunement"]
    d.journal.append(d.event(8, True))
    assert d.players(8)["attunement"]["active"] == []
    assert d.combat(8, "start")["attunement"] == after["attunement"]
    d.journal.append(
        dict(
            version=4,
            sheet_revision=2,
            key=key,
            observation=dict(session=8),
            bond_event=dict(target=3),
        )
    )
    assert (
        d.players(8)["attunement"] == d.combat(8)["attunement"] == after["attunement"]
    )
    assert d.players(8)["items"] == before["items"]


@pytest.mark.parametrize(
    "change",
    [
        "actor",
        "transfer",
        "revised",
        "missing",
        "partial",
        "wrong campaign",
        "bad undo",
        "no rest",
        "false death",
        "bad reason",
        "wrong capacity",
    ],
)
def test_withhold_a_stale_list_in_both_readers(dated, change):
    d = dated
    row = d.event(release=change == "false death")
    d.journal.append(row)
    event = row["bond_event"]
    if change == "no rest":
        event["request"]["check"]["rest"] = None
    elif change == "false death":
        event["result"]["reason"] = "death"
    elif change == "bad reason":
        event["result"]["reason"] = "other"
    elif change == "wrong capacity":
        event["capacity"] = "already_active"
    elif change == "actor":
        event["actor"] = "a" * 64
    elif change == "transfer":
        d.rows.append(assertion("give", "next", "holds", "i", 8, "a"))
    elif change == "revised":
        d.journal.append(dict(d.journal[0], version=3))
    elif change == "missing":
        event["pins"] = {}
    elif change == "partial":
        event["request"]["complete"] = False
    elif change == "wrong campaign":
        event["campaign"] = "b"
    else:
        d.journal.append(dict(row, version=3, bond_event=dict(target=1)))
    assert d.players(8)["attunement"] == d.combat(8)["attunement"] == dict(review=True)


def test_earlier_lists_stay_inspectable_but_cannot_replace_a_later_decision(dated):
    d = dated
    d.journal.append(d.event(6))
    assert d.players(6)["can_record_attunement"]
    d.journal.append(d.event(7, True))
    old = d.players(6)
    assert old["attunement"]["active"] == [d.focus]
    assert old["active_view"] and not old.get("can_record_attunement")
    assert d.players(7)["can_record_attunement"]
    assert not d.combat(7).get("can_record_attunement")
    d.journal.append(dict(version=4, sheet_revision=2, key=key,
                          observation=dict(session=7), bond_event=dict(target=3)))
    assert d.players(6)["can_record_attunement"]
