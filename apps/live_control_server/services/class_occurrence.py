"""Check one accepted class occurrence. The menu alone never selects a spell."""

import re

from application_state.player_sheets import Sheet

from . import (
    attack_worker,
    paid_slots,
    progression,
    rank_account,
    rank_payment,
    spell_rosters,
    timed_cast,
)
from .character_binding import Gap


def _check_save(fields, page, index, spec, dc):
    ability = (
        spec["save"]["ability"]
        if "save" in spec
        else timed_cast._terms(spec).get("save")
    )
    key = "spellSaveHit" + index
    if not ability or not any(
        s.page == page and s.locator.field == key for s in fields.spans
    ):
        return
    # The page DC supplies an omitted value. An explicit row must agree with
    # both the installed saving throw and the verified class difficulty.
    value = fields.field(key, page).text.strip()
    if value in ("--", "—"):
        return
    match = re.fullmatch(r"([A-Za-z]+)\s*(?:DC\s*)?([0-9]+)", value, re.IGNORECASE)
    if (
        not match
        or match[1].lower() not in (ability.lower(), ability[:3].lower())
        or int(match[2]) != dc
    ):
        raise Gap("Check this spell’s save and DC")


def ordinary(fields, sheet, page, index, owner, ranks, ability, spec, previous):
    prepared = "spellPrepared" + index
    level = sum(ranks.values())
    option = spec["action"]
    try:
        keys, menus = spell_rosters.sources(sheet["classes"], level)
        if dict(keys) != ranks:
            raise Gap("Check class ranks")
        menu = menus[owner]
        label, tier, basis = menu["identified"][option]
        if (
            label != spec["name"]
            or basis not in ("ordinary", "cantrip", "collection")
            or ("slots" in spec) != (basis != "cantrip")
        ):
            raise Gap("Check the class list at this level")
        marked = any(
            s.page == page and s.locator.field == prepared for s in fields.spans
        )
        if (
            tier
            and marked
            and fields.field(prepared, page).text.strip().lower()
            not in {"yes", "true", "1", "prepared", "on"}
        ):
            raise Gap("Preparation")
        roster = None
        if sheet.get("spell_rosters"):
            saved = Sheet.model_validate(sheet)
            spell_rosters.comparison(saved)
            roster = saved.spell_rosters.get(owner)

        # A pre-existing unranked grant has its own accepted-paper contract.
        # Constrain it to the legal menu too. Never infer book evidence for
        # that path or let it override a recorded roster.
        schedule = progression._capacity(keys, level)
        mixed_payment = bool(tier and len(keys) > 1 and schedule.independent)
        independent = tier and owner in schedule.independent
        if previous and roster is None and not independent and not mixed_payment:
            return previous, None

        selected = not tier or marked
        collected = False
        if roster is not None:
            selected = option in (roster.prepared if tier else roster.cantrips)
            collected = option in (roster.collection or ())
        axis = progression._ATTRIBUTES[ability]
        scores = {axis: sheet["abilities"][ability]}
        if type(scores[axis]) is not int or not 1 <= scores[axis] <= 30:
            raise Gap("Check printed score")
        request = dict(
            source=owner,
            option=option,
            selected=selected,
            collected=collected,
            scores=scores,
        )
        query = (
            dict(payment=request, tiers=spec["slots"])
            if mixed_payment
            else dict(membership=request)
        )
        reply = attack_worker.ask(
            {"rank_lookup": dict(ranks=keys, total=level, **query)}
        )
        if not isinstance(reply, dict) or reply.get("status") != "qualified":
            raise Gap("Unqualified class spell")
        profile = progression._CastingSource.model_validate(reply["profile"])
        pools = progression._Capacity.model_validate(reply["pools"])
        bonus = progression._bonus(keys, level)
        if (
            not selected
            or (basis == "collection" and not collected)
            or reply["source"] != owner
            or reply["option"] != option
            or reply["label"] != label
            or reply["basis"] != basis
            or type(reply["tier"]) is not int
            or reply["tier"] != tier
            or type(reply["bonus"]) is not int
            or reply["bonus"] != bonus
            or profile.axis != axis
            or profile.values is None
            or progression._casting_inputs(attack_worker.BUNDLE)[owner] != axis
            or pools != schedule
            or type(sheet.get("proficiency")) is not int
            or sheet["proficiency"] != bonus
            or int(fields.field("ProfBonus").text) != bonus
        ):
            raise Gap("Check printed class statistics")
        payment = {}
        if mixed_payment:
            payment["payment_options"] = rank_payment.options(
                fields, page, ranks, schedule, tier, spec["slots"], reply["payments"]
            )
        elif tier:
            if independent:
                account = rank_account.lookup(owner, level)
                if account.tier < tier or account.tier not in spec["slots"]:
                    raise Gap("Check payment tier")
                capacity = {account.tier: account.capacity}
                payment["payment_account"] = rank_account.address(
                    owner, account.resource
                )
            elif (
                isinstance(pools.shared, progression._Shared)
                and owner in pools.shared.owners
            ):
                capacity = {i: n for i, n in enumerate(pools.shared.counts, 1) if n}
            else:
                raise Gap("Check payment source")
            if (
                paid_slots.capacities(fields, page, {"slots": range(1, 10), **payment})
                != capacity
            ):
                raise Gap("Check slots against class progression")
        if spec.get("roll_grant") or "save" in spec:
            if (
                int(fields.field("spellSaveDC0", page).text)
                != profile.values.difficulty
            ):
                raise Gap("Check printed save DC")
            _check_save(fields, page, index, spec, profile.values.difficulty)
        return dict(
            previous or {},
            **payment,
            caster=owner,
            source=owner.title(),
            ability=axis.title(),
        ), profile.values
    except progression._Unsupported as exc:
        raise Gap("Check the installed progression program") from exc
