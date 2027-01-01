"""Bind observed inputs to a released action and persist only its consequences."""

import re
from typing import Literal
from pydantic import Field, StrictInt, StrictBool
from application_state.combat_encounters.placement import Closed
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest
from . import attack_worker, character_binding, paid_slots, progression, rank_account


class Inputs(Closed):
    target: str | None = Field(None, min_length=1, max_length=128)
    distance: int | None = Field(None, strict=True, ge=0, le=100000)
    visible: StrictBool = False
    willing: StrictBool = False
    unarmored: StrictBool = False
    touch: StrictBool = False
    unattended: StrictBool = False
    size: str | None = Field(None, max_length=40)
    object: str | None = Field(None, min_length=1, max_length=120)
    skill: str | None = Field(None, max_length=80)
    modifier: int | None = Field(None, strict=True, ge=-10, le=50)
    replace: Literal["keep_old", "take_new"] | None = None
    face: int | None = Field(None, strict=True, ge=1, le=20)
    total: int | None = Field(None, strict=True, ge=-50, le=100)
    dice: list[StrictInt] | None = Field(None, max_length=24)
    link: str | None = Field(None, max_length=128)
    defense: Literal["normal", "resistance", "vulnerability", "immunity"] = "normal"


def require(ok, why="Check the selected action and target. Nothing spent."):
    if not ok:
        raise Conflict(why)


def select(stats, pair, job, predicates, spec, selected):
    """Require the complete selected set on one accepted, undisputed reading."""
    if not selected:
        return {}
    fields = character_binding._Fields(*pair)

    def read(k):
        return fields.field(k).text.strip()

    found = {}
    for key, rule in selected.items():
        slots = {j.lower(): k for j, k in rule["slots"].items()}
        if job not in slots or stats.get("level") != predicates[key]["level"]:
            continue
        try:
            if read("BACKGROUND") != rule["background"]:
                continue
            label = rule["label"] + " (" + rule["school"] + ")"
            indices = [
                m[1]
                for span in fields.spans
                if (m := re.fullmatch(r"spellSource(\d+)", span.locator.field or ""))
                and span.text.strip() == label
            ]
            if len(indices) != rule["count"] + 1 or not all(
                read("spellSource" + i) == label for i in indices
            ):
                continue
            chosen = [rule["members"][read("spellName" + i)] for i in indices]
            allowed = sorted(v["action"] for v in chosen)
            if (
                len(set(allowed)) != len(indices)
                or sum(v["level"] for v in chosen) != 1
            ):
                continue
            headers = [
                m[1]
                for span in fields.spans
                if (
                    m := re.fullmatch(
                        r"spellCastingClass(\d+)", span.locator.field or ""
                    )
                )
                and span.text.strip() == label
            ]
            if len(headers) != 1 or read("spellCastingClass" + headers[0]) != label:
                continue
            ability = read("spellCastingAbility" + headers[0]).lower()
            if ability not in {a[:3].lower() for a in rule["abilities"]}:
                continue
            score = stats["abilities"][ability]
            prof = stats["proficiency"]
            slot = slots[job]
            if (
                type(score) is not int
                or type(prof) is not int
                or int(read("ProfBonus")) != prof
                or int(read(ability.upper())) != score
                or paid_slots.printed_capacity(
                    read("spellSlotHeader1"), rank_account.funding_address(slot)
                ) != spec["accounts"][slot]["capacity"]
            ):
                continue
            attack = prof + (score - 10) // 2
            predicate = predicates[key]
            found[key] = dict(
                predicate,
                label=label,
                allowed=allowed,
                attack=attack,
                dc=8 + attack,
                accounts=[*predicate["accounts"], slot],
            )
        except (progression._Unsupported, character_binding.Gap, ValueError, KeyError, TypeError):
            continue
    return found


def active(draft):
    return draft.effects.active if draft.effects else []


def attached(draft, who, kind):
    return [
        e
        for e in active(draft)
        if e.capability
        and e.capability.kind == kind
        and e.rounds_left
        and e.capability.expires > draft.round
        and e.source_id == who
    ]


def links(turn):
    draft = turn.saved.draft
    rows = {r.id: r for r in draft.entities}
    return [
        dict(
            id=e.id,
            choice=e.capability.choice,
            target=e.target_ids[0],
            remaining=e.rounds_left,
            move=rows[e.target_ids[0]].hp == 0 and not turn.reason("bonus"),
        )
        for e in attached(draft, turn.actor, "link")
        if e.target_ids[0] in rows
    ]


def resume(draft, e, event, actors, base=None):
    from . import funding

    key = e.capability.choice
    receipt = next(
        (
            r
            for r in draft.funding_history
            if "standard:" + str(r.cast) == e.id
            and r.actor == e.source_id
            and r.choice == key
            and not r.undone
        ),
        None,
    )
    require(receipt and e.concentration and e in attached(draft, e.source_id, "link"))
    target = e.target_ids[0]
    dropped = any(r.id == target and r.hp == 0 for r in draft.entities)
    p = funding.release()[1]["choices"][key]["effect"]["program"]
    result = attack_worker.ask(
        dict(
            capability=dict(
                choice=key,
                facts=dict(
                    caster=e.source_id,
                    target=target,
                    cast=str(receipt.cast),
                    actors=actors,
                    event=event,
                    elapsed=p["duration"]["rounds"] - e.rounds_left,
                    dropped=dropped,
                    **({"base": base} if base else {}),
                ),
            )
        )
    )
    require(result.get("active"), "This effect cannot respond to that event.")
    return result


def follow(saved, row, x, turn, route, *, equipment=None):
    from .combat_equipment import roll_modifier
    from .combat_items import actor

    f = x.facts
    draft = saved.draft
    e = next(
        (
            e
            for e in attached(draft, row.id, "link")
            if e.id == f.link and e.capability.choice == x.choice
        ),
        None,
    )
    require(
        e
        and not any((x.face, x.clear, x.elapsed))
        and f.face is None
        and f.total is None
    )
    old = e.target_ids[0]
    actors = {row.id: actor(row), old: {}}
    event = dict(id=str(x.cast), actor=row.id)
    if f.skill:
        require(
            f.skill
            in route["effect"]["program"]["ports"]["subscriptions"]["granted"][
                "finding"
            ]
        )
        require(
            not f.target
            and f.modifier is not None
            and len(f.dice or []) == 2
            and all(1 <= v <= 20 for v in f.dice)
        )
        event.update(
            kind="check",
            finding=old,
            skill=f.skill,
            roll=dict(
                advantage=False,
                disadvantage=False,
                modifier=roll_modifier(equipment, row.id, "ability_check", f.modifier),
                faces=f.dice,
            ),
        )
        r = resume(draft, e, event, actors)
        return dict(
            operation=None,
            changes={},
            result={},
            label=f"{f.skill} · {r['result']['total']} (advantage)",
        )
    from .immediate import member
    from .standard_actions import check_sight

    require(not turn.reason("bonus") and f.target not in (row.id, old))
    check_sight(draft, {"visible": True}, [f.target])
    actors[f.target] = actor(member(draft, f.target))
    event.update(
        kind="activate",
        target=f.target,
        distance=f.distance,
        visible=f.visible,
        available=True,
        owner=row.id,
        can_act=True,
        turn=1,
        action=route["effect"]["program"]["ports"]["subscriptions"]["granted"][
            "action"
        ],
    )
    r = resume(draft, e, event, actors)
    require(r["grant"]["target"] == f.target)
    return dict(
        operation="bonus",
        changes={},
        result=dict(grant=r["grant"], expiry=e.rounds_left),
        ended=[e.id],
        expires=e.capability.expires,
    )


def resolve(saved, row, x, turn, query, route, *, equipment=None):
    from . import combat_items, immediate, standard_actions, roll_cast

    f = x.facts
    draft = saved.draft
    if f.link:
        return follow(saved, row, x, turn, route, equipment=equipment)
    require(route["ready"] and not route["hold"])
    effect = route["effect"]
    ended = []
    if effect["kind"] == "bundle":
        require(f.model_fields_set <= {"replace"})
        facts = dict(
            temporary=row.temp_hp,
            replace=f.replace,
            movement=standard_actions.movement(turn, row, turn.stats),
        )
    else:
        p = effect["program"]
        ports = p["ports"]
        subs = ports.get("subscriptions", {})
        if p.get("concentration"):
            require(
                not any(
                    e.source_id == row.id and e.concentration for e in active(draft)
                ),
                "End your current concentration first.",
            )
        if "light" in subs:
            require(not f.target and (f.object or "").strip())
            dest = row
            ended = (
                [e.id for e in attached(draft, row.id, "light")]
                if subs["light"]["recast"]
                else []
            )
        else:
            dest = immediate.member(draft, f.target)
        who = dest.id
        actors = {r.id: combat_items.actor(r) for r in [row, dest]}
        facts = dict(
            f.model_dump(),
            caster=row.id,
            target=who,
            cast=str(x.cast),
            actors=actors,
            level=turn.stats["level"],
            attack=route.get("attack"),
            dc=route.get("dc"),
        )
        if "granted" in subs or "save" in ports:
            require(who != row.id)
            standard_actions.check_sight(draft, {"visible": True}, [who])
        if "attack" in ports or "save" in ports:
            require(who != row.id and f.distance is not None)
            combat_items.check_effects(
                draft.effects, {r.id: r for r in draft.entities}, row, dest, "spell"
            )
            if "attack" in ports:
                require(type(dest.ac) is int and dest.ac > 0 and f.total is None)
                # This route records the final d20 supplied at the table.
                for kind, target, source in (("against", who, row.id), ("outgoing", row.id, None)):
                    ended.extend(e.id for e in standard_actions.terms(draft,target,kind,source=source))
                actors[who]["ac"] = roll_cast.target_armor(saved, dest, equipment)
                ended.extend(
                    e.id
                    for e in active(draft)
                    if e.next_attack
                    and who in e.target_ids
                    and e.next_attack.role == "defender"
                )
            else:
                require(f.face is None)
            if f.defense != "normal":
                pool = (ports.get("attack") or ports["save"])["pool"]
                actors[who]["state"]["defenses"].append(
                    dict(source="review", kind=f.defense, damage_type=pool["kind"])
                )
        else:
            require(f.face is None and f.total is None and f.dice is None)
    raw = attack_worker.ask(dict(capability=dict(query, facts=facts)))
    if "ask" in raw:
        return dict(
            status="ask",
            decision=dict(kind="damage", **raw["ask"]),
            request=digest([query, facts]),
            bonus=0,
            damage_type="",
        )
    require("result" in raw, "Check the visible target, range and roll. Nothing spent.")
    return dict(
        raw,
        replace=f.replace,
        ended=ended,
        target=facts.get("target"),
        expires=draft.round
        + (raw["result"].get("expiry") or raw["result"].get("rounds") or 0),
    )


def project(row, route, result):
    out = result["result"]
    label = route["label"]
    effect = None
    extra = {}
    events = []
    if "standard" in out:
        effect = dict(
            name=label,
            targets=[row.id],
            standard=out["standard"],
            notes=f"+{out['standard']['value']} ft this turn.",
        )
    if "temporary" in out:
        term = next(t for t in route["effect"]["effects"] if t["kind"] == "temporary")
        until = next((v for v in term["until"] if v != "depletion"), None)
        expiry = row.temp_expires if result.get("replace") == "keep_old" else until
        events.append(
            dict(
                target=row.id,
                hit=False,
                temporary=out["temporary"],
                temp_expires=expiry,
            )
        )
        extra["funded_bundle"] = True
    if "hit" in out:
        event = dict(target=out["target"], hit=out["hit"])
        if out["hit"]:
            hit = out["impact"]
            if "allocation" in hit:
                event.update(allocation=hit["allocation"], life=hit["life"])
            else:
                require(hit.get("amount") == 0)
                event["hit"] = False
        events.append(event)
        if "next" in out:
            effect = dict(
                name=label,
                targets=[out["target"]],
                notes="Advantage on the next attack.",
                next_attack=dict(
                    out["next"],
                    action=route["action"],
                    program=digest(out["next"]),
                    turn_started=False,
                ),
            )
    elif out and not effect:
        term = dict(choice=route["key"], expires=result["expires"])
        target = result.get("target")
        if "grant" in out:
            target = out["grant"]["target"]
            term.update(kind="link")
            hit = route["effect"]["program"]["ports"]["subscriptions"]["hit"]
            notes = f"Add {hit['pool']['count']}d{hit['pool']['sides']} {hit['pool']['kind']} on a hit. Advantage to find the target."
        elif "light" in out:
            a = out["light"]
            term.update(kind="light", detail=out["object"])
            notes = f"{out['object']} · {a['bright']} ft bright, then {a['dim']} ft dim. Cover to block the light."
        elif "armor" in out:
            term.update(kind="armor", value=out["armor"])
            notes = f"Base AC {out['armor']}. End when armor is donned."
        else:
            require("skill" in out)
            term.update(kind="skill", value=out["roll"]["die"], detail=out["skill"])
            notes = f"Add 1d{term['value']} to {out['skill']} checks."
        effect = dict(
            name=label,
            targets=[target],
            notes=notes,
            capability=term,
            focus=route["effect"]["program"]["concentration"],
            rounds_left=out.get("expiry") or out["rounds"],
        )
    return events, effect, extra


def contribution(draft, x, actors, event, critical, delivery, dice):
    """A separate question can never settle, spend or move the base attack."""
    from . import funding

    links = [
        e for e in attached(draft, x.actor, "link") if event["target"] in e.target_ids
    ]
    if not links or not event["hit"]:
        require(dice is None)
        return
    require(len(links) == 1)
    e = links[0]
    hit = funding.release()[1]["choices"][e.capability.choice]["effect"]["program"][
        "ports"
    ]["subscriptions"]["hit"]
    if delivery not in hit["attacks"]:
        require(dice is None)
        return
    count = hit["pool"]["count"] * (hit["critical"] if critical else 1)
    sides = hit["pool"]["sides"]
    if dice is None:
        return dict(
            status="ask",
            decision=dict(
                kind=e.name,
                contribution=True,
                critical=critical,
                count=count,
                sides=sides,
                pools=[dict(dice=count, sides=sides)],
            ),
            request=digest([str(x.cast), event, e.id]),
            bonus=0,
            damage_type=hit["pool"]["kind"],
        )
    allocation = event["allocation"]
    base = dict(
        incoming=allocation.get("incoming", 0),
        kind=allocation.get("damage_type", hit["pool"]["kind"]),
    )
    attack = dict(
        kind="attack",
        actor=x.actor,
        id=str(x.cast),
        target=event["target"],
        delivery=delivery,
        hit=True,
        critical=critical,
        dice=dice,
    )
    result = resume(draft, e, attack, actors, base)["result"]["combined"]
    event.update(allocation=result["allocation"], life=result["life"])
