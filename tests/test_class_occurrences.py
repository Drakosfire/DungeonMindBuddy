"""Exercise the accepted-occurrence boundary, not spell execution."""

from collections import Counter
import json
import os
import pytest
from types import SimpleNamespace as NS
from apps.live_control_server.services import combat_cast as c, progression
from apps.live_control_server.services import spell_rosters
from contracts.character_interpretation import Widget
from tests.test_paid_attack import wizard


@pytest.mark.skipif(not os.getenv("BUDDY_ATTACK_WORKER"), reason="release worker")
@pytest.mark.parametrize("split", ["single", "extra", "accounts"])
def test_accepted_class_projection(split):
    mixed = split != "single"
    alternatives = set()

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
        # Rank 5 reaches tier 3 even on the two capped actions. Rank 9
        # reaches tier 5. Compare the same installed rows across accounts.
        ranks = (5, 9) if split == "accounts" else range(1, 21 - int(mixed))
        for rank in ranks:
            keys = ((owner, rank),)
            choices = progression._selection(keys, rank, frozenset([owner]))[owner][
                "identified"
            ]
            total = rank + int(mixed)
            if split == "accounts":
                keys += (("warlock" if owner != "warlock" else "bard", rank),)
                total = rank * 2
            elif mixed:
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
                if split == "accounts":
                    if (
                        "slots" not in r
                        or option not in choices
                        or choices[option][2] not in ("ordinary", "collection")
                        or pools.independent["warlock"][0] not in r["slots"]
                    ):
                        continue
                    if choices[option][2] == "collection":
                        menu = spell_rosters.sources(classes, total)[1][owner]
                        sheet.update(
                            name="Reader",
                            extraction="widgets",
                            spell_rosters={owner: _book(menu, rank, option)},
                        )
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
                missing_book = (
                    split == "extra" and expected and choices[option][2] == "collection"
                )
                try:
                    spec, source, _ = c.bind(pair, sheet, a)
                except c.Conflict:
                    if missing_book:
                        counts["missing_book"] += 1
                        continue
                    if expected:
                        raise AssertionError((classes, option, choices[option]))
                    counts["outside"] += 1
                else:
                    assert (
                        expected
                        and not missing_book
                        and source == owner.title()
                        and spec["action"] == option
                    ), (owner, rank, option)
                    if split == "accounts":
                        tier, capacity = pools.independent["warlock"]
                        expected_options = {
                            f"slot:{t}": (t, cap)
                            for t, cap in slots.items()
                            if t in r["slots"]
                        }
                        expected_options["pact"] = (tier, capacity)
                        assert spec["payment_options"] == expected_options
                        if len(expected_options) > 1:
                            alternatives.add(option)
                    elif separate:
                        tier, capacity = pools.independent[owner]
                        assert spec["payment_options"]["pact"] == (tier, capacity)
                        counts["separate"] += 1
                    elif owner in pools.independent and "slots" in r:
                        assert spec["payment_account"] == "pact"
                        assert spec["caps"] == slots
                        counts["independent"] += 1
                    else:
                        assert "payment_account" not in spec
                        counts["paid" if "slots" in r else "free"] += 1
    if split == "accounts":
        paid = {r["action"] for r in rows if "slots" in r and min(r["slots"]) <= 5}
        assert len(paid) == 30
        assert alternatives == paid
        return
    if mixed:
        assert counts == dict(
            free=342, paid=1094, separate=60, missing_book=320, outside=5024
        )
        return
    assert counts == dict(free=360, paid=1508, independent=64, outside=5268)


def _book(menu, rank, option):
    # Record the preparation and its collection separately for each row.
    entries = sorted(menu["identified"].items())
    free = [k for k, v in entries if v[2] == "cantrip"]
    book = [option] + [k for k, v in entries if v[2] == "collection" and k != option]
    return dict(
        program=spell_rosters._PROGRAM,
        rank=rank,
        cantrips=free[: menu["cantrips"]],
        prepared=book[: menu["prepared"]],
        collection=book[: menu["prepared"] + 1],
    )
