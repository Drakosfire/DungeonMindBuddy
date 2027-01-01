"""Exercise the accepted-occurrence boundary, not spell execution."""

from collections import Counter
import json
import os
import pytest
from types import SimpleNamespace as NS
from apps.live_control_server.services import combat_cast as c, progression
from contracts.character_interpretation import Widget
from tests.test_paid_attack import wizard


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize("mixed", [False, True])
def test_accepted_class_projection(mixed):
    # Synthesize printed rows for every installed spell at every local
    # level. Compare the actual binder against the separately queried menu.
    # Printed rolls and slot headers are observations, never a balance.
    def bundle(name):
        return json.loads((c.attack_worker.BUNDLE / (name + ".json")).read_bytes())

    owners = bundle("ranked_offsets")["ports"]["ranked_offsets"]["inputs"]
    rows = c._attack_catalog()["rows"] + c.save_cast.catalog()
    attacks = {r["id"]: r["steps"][0] for r in bundle("attacks")["decision"]["routes"]}
    counts = Counter()
    assert len(rows) == 45 and len(owners) == 8
    for owner, axis in owners.items():
        for rank in range(1, 21 - int(mixed)):
            keys = ((owner, rank),)
            choices = progression._selection(keys, rank, frozenset([owner]))[owner][
                "identified"
            ]
            total = rank + int(mixed)
            if mixed:
                # Keep the local menu fixed. Recalculate scaling and funding
                # with one more level in a distinct ordinary casting class.
                keys += (("cleric" if owner != "cleric" else "bard", 1),)
            classes = " / ".join(f"{name.title()} {n}" for name, n in keys)
            bonus = progression._bonus(keys, total)
            values = c.attack_worker.ask(
                dict(rank_lookup=dict(ranks=keys, total=total, offsets={axis: 16}))
            )[owner]["values"]
            pools = progression._capacity(keys, total)
            if pools.shared:
                slots = {i: n for i, n in enumerate(pools.shared.counts, 1) if n}
            else:
                slots = dict([pools.independent[owner]])
            _, a, pair, sheet = wizard()
            sheet.update(
                classes=classes,
                level=total,
                proficiency=bonus,
                abilities={axis[:3]: 16},
            )
            for r in rows:
                option = r["action"]
                name = r["name"]
                data = dict(
                    spellName1=name,
                    spellPage1=r["references"][0],
                    spellSource1=owner.title(),
                    spellCastingClass0=owner.title(),
                    spellCastingAbility0=axis[:3].upper(),
                    ProfBonus=str(bonus),
                    spellPrepared1="Yes",
                    spellSaveDC0=str(values["difficulty"]),
                    spellSaveHit1=str(values["attack"]),
                    spellAtkBonus0=str(values["attack"]),
                )
                if mixed:
                    data["CLASS  LEVEL"] = classes
                data.update({f"spellSlotHeader{i}": str(n) for i, n in slots.items()})
                sheet["attacks"] = ""
                if option not in attacks:
                    del data["spellSaveHit1"]
                if option in attacks:
                    step = attacks[option]
                    dice = step["dice"]
                    if (
                        step["scale"] == "dice"
                        and step["growth"]["basis"] == "character"
                    ):
                        dice = max(
                            n
                            for threshold, n in step["growth"]["tiers"]
                            if total >= threshold
                        )
                    sheet["attacks"] = (
                        f"{name} · +{values['attack']} · {dice}d{step['sides']} {r['type']}"
                    )
                pair[1].evidence.spans[:] = [
                    NS(id=k, text=v, page=5, locator=Widget(field=k, occurrence=1))
                    for k, v in data.items()
                ]
                expected = choices.get(option, [None, None, None])[2] in (
                    "cantrip",
                    "collection",
                    "ordinary",
                )
                separate = mixed and "slots" in r and bool(pools.independent)
                missing_book = mixed and expected and choices[option][2] == "collection"
                try:
                    spec, source, _ = c.bind(pair, sheet, a)
                except c.Conflict:
                    if missing_book:
                        counts["missing_book"] += 1
                        continue
                    if expected and not separate:
                        raise AssertionError((classes, option, choices[option]))
                    counts["separate" if expected else "outside"] += 1
                else:
                    assert (
                        expected
                        and not separate
                        and not missing_book
                        and source == owner.title()
                        and spec["action"] == option
                    ), (owner, rank, option)
                    if owner in pools.independent and "slots" in r:
                        assert spec["payment_account"] == "pact"
                        assert spec["caps"] == slots
                        counts["independent"] += 1
                    else:
                        assert "payment_account" not in spec
                        counts["paid" if "slots" in r else "free"] += 1
    if mixed:
        assert counts == dict(
            free=342, paid=1094, separate=60, missing_book=320, outside=5024
        )
        return
    assert counts == dict(free=360, paid=1508, independent=64, outside=5268)
