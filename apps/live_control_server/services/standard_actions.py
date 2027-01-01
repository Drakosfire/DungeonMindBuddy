"""Build a turn from a pinned character. Only observations come from the GM."""

import re
from typing import Literal
from uuid import UUID
from pydantic import Field, StrictInt, StrictBool
from application_state.combat_encounters.effects import Identity, Label
from application_state.combat_encounters.placement import Closed
from application_state.combat_encounters.types import Expenditure
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest
from . import (
    action_economy as economy,
    activations,
    cast_commit,
    standard_program as rules,
)


class Roll(Closed):
    faces: list[StrictInt] = Field(min_length=1, max_length=2)
    advantage: StrictBool = False
    disadvantage: StrictBool = False
    modifier: StrictInt | None = Field(None, ge=-100, le=100)


class Observations(Closed):
    contribution: StrictInt | None = Field(None,exclude_if=lambda v:v is None)
    roll: Roll | None = None
    distance: StrictInt | None = None
    feet: StrictInt | None = None
    surcharge: StrictInt = 0
    speed: StrictInt | None = Field(None, ge=0, le=10000)
    visible: StrictBool | None = None
    cause: Identity | None = None
    size_delta: StrictInt | None = None
    ability: Identity | None = None
    free_hand: StrictBool | None = None
    choice: Identity | None = None
    skill: Label | None = None
    eligible: StrictBool | None = None
    proficient: StrictBool | None = None
    dying: StrictBool | None = None
    unseen: StrictBool | None = None
    cover: Identity | None = None
    dc: StrictInt | None = None
    intelligence: StrictInt | None = None
    disposition: Identity | None = None
    attitude: Identity | None = None
    intent: Label | None = None
    trigger: Label | None = None
    outcome: Label | None = None
    test: StrictBool | None = None
    during: Identity | None = None
    object: Label | None = None
    requires_action: StrictBool | None = None


class Inspect(Closed):
    actor: Identity
    revision: int = Field(strict=True, gt=0)
    standard: Literal[True]


class Use(Closed):
    contribution: list[StrictInt]|None=Field(None,max_length=24,exclude_if=lambda v:v is None)
    actor: Identity
    revision: int = Field(strict=True, gt=0)
    form: Identity
    grant: Identity | None = None
    target: Identity | None = None
    triggered: Identity | None = None
    opportunity: StrictBool = False
    facts: Observations
    cast: UUID
    commit: Literal[True]

    @property
    def targets(self):
        return [self.target] if self.form == "strike" else []

    @property
    def direction(self):
        return None


def require(test, why):
    if not test:
        raise Conflict(why)


def terms(draft, actor, kind, *, source=None):
    return [
        e
        for e in (draft.effects.active if draft.effects else [])
        if actor in e.target_ids
        and e.standard
        and e.standard.kind == kind
        and (source is None or source == e.source_id)
    ]


def ready_window(draft):
    state = draft.effects
    return not state or (state.cursor == state.processed and not state.pending)


def readied(draft, actor, link, choice):
    require(ready_window(draft), "Return to the current turn and resolve pending checks.")
    e = next((e for e in terms(draft, actor, "held") if e.id == link), None)
    require(
        e and e.standard.choice == choice,
        "Ready a matching action and wait for its trigger.",
    )
    return dict(choice=choice, triggered=True, active=True)


def opportunity(draft, source, dest, method, cause):
    effects = draft.effects.active if draft.effects else []
    require(
        not any(
            e.prevention
            and e.prevention.operation == "opportunity_attack"
            and source.id in e.target_ids
            for e in effects
        ),
        "Opportunity attacks are blocked.",
    )
    safe = any(
        dest.id in e.target_ids
        and (e.activation or e.standard)
        and (e.activation or e.standard).kind == "nonprovoking"
        for e in effects
    )
    require(not safe, "This movement won’t provoke an opportunity attack.")
    # Selecting the trigger attests visible departure, before leaving reach.
    return rules.project(
        "interrupt",
        dict(
            method=method,
            cause=cause,
            leaving=True,
            teleport=False,
            nonprovoking=safe,
            visible=True,
        ),
    )[1]


def speed(draft, row, stats):
    match = re.match(r"^\s*(\d+)\b", stats.get("speed") or "")
    base = int(match[1]) if match else None
    if terms(draft, row.id, "grappled") or "Grappled" in row.conditions:
        return 0
    if base is None:
        return None
    modifiers = {}
    for e in draft.effects.active if draft.effects else []:
        if row.id in e.target_ids and e.speed:
            modifiers[e.speed.action] = e.speed.feet * (
                -1 if e.speed.kind == "reduce_speed" else 1
            )
    return max(0, base + sum(modifiers.values()))


def usage(turn, kind):
    return sum(
        r.sequence
        for r in turn.receipts
        if r.operation == kind and r.window == turn.windows["turn"]
    )


def movement(turn, row, stats):
    draft = turn.saved.draft
    return dict(
        speed=speed(draft, row, stats),
        used=usage(turn, "movement"),
        extra=sum(e.standard.value for e in terms(draft, row.id, "extra_movement")),
    )


def inspect(turn, row, stats, keys):
    def grant_hold(key):
        # Verified grant ids refer to the allowance by budget, never by action name.
        reason = turn.reason(key)
        pool = turn.balances[activations.profiles()[key]["budget"]]
        if reason and not pool["left"] and not (turn.blocked or turn.replay):
            return pool["label"] + " spent this turn."
        return reason

    actions = rules.program()
    forms = {
        k: dict(
            label=f["label"],
            root=f["root"],
            operation=f["operation"],
            skills=f["terms"].get("skills", []),
            hold=turn.reason(f["operation"]) if f["operation"] else None,
        )
        for k, f in actions["forms"].items()
    }
    return dict(
        roots=actions["roots"],
        forms=forms,
        movement=movement(turn, row, stats),
        grants=[
            dict(
                key=k,
                name=activations.profiles()[k]["name"],
                roots=roots,
                hold=grant_hold(k),
            )
            for k, roots in rules.alternatives(keys).items()
        ],
    )


def check_facts(draft, x, stats, dest, a, ended, *, equipment=None):
    from .combat_equipment import roll_modifier

    require(
        not (x.form in ("object", "ruling") and not x.facts.test and x.facts.roll),
        "Remove the unused roll or choose a check.",
    )
    key = x.form
    if key in ("assist_attack", "assist_roll", "first_aid", "request"):
        require(dest and dest.id != x.actor, "Choose another participant.")
    if key == "first_aid":
        a.update(hp=dest.hp, skill="Medicine")
        require(not terms(draft, dest.id, "stable"), "Already stable.")
    if key == "conceal":
        a.update(skill="Stealth")
        ended.extend(e.id for e in terms(draft, x.actor, "hidden"))
    if key == "discover" and dest and (hidden := terms(draft, dest.id, "hidden")):
        a.update(hidden_dc=hidden[0].standard.value)
    if key == "request":
        a.update(
            retry_blocked=any(
                e.standard.intent.casefold() == str(a.get("intent")).strip().casefold()
                for e in terms(draft, dest.id, "retry", source=x.actor)
            )
        )
    if key == "escape":
        grab = terms(draft, x.actor, "grappled", source=x.target)
        require(x.target and grab, "Choose the grappler.")
        a.update(escape_dc=grab[0].standard.value)
    if key == "release":
        require(
            x.target and terms(draft, x.target, "grappled", source=x.actor),
            "Choose someone you grappled.",
        )
        a.update(owns=True)
    if "roll" in a and key in (
        "first_aid",
        "conceal",
        "discover",
        "recall",
        "request",
        "escape",
        "ruling",
        "object",
    ):
        skill = re.sub(r"^\w+ \((.*)\)$", r"\1", a.get("skill", ""))
        known = (stats.get("skills") or {}).get(skill)
        if known is not None:
            a["roll"]["modifier"] = known
        require("modifier" in a["roll"], "Enter the check modifier.")
        a["roll"]["modifier"] = roll_modifier(
            equipment, x.actor, "ability_check", a["roll"]["modifier"]
        )
        benefits = [e for e in draft.effects.active if e.capability and e.capability.kind=="skill"
                    and x.actor in e.target_ids and skill.casefold()==e.capability.detail.casefold() and e.rounds_left] if draft.effects else []
        if benefits:
            sides=max(e.capability.value for e in benefits)
            require(x.facts.contribution and 1<=x.facts.contribution<=sides,f"Enter the d{sides} for this skill check.")
            a["roll"]["modifier"]+=x.facts.contribution
        else:
            require(x.facts.contribution is None,"Check the selected skill.")
        help_ids = [
            e.id
            for e in terms(draft, x.actor, "assist_roll")
            if skill.casefold() == e.standard.value.casefold()
        ]
        a.update(helped=bool(help_ids))
        ended.extend(help_ids)


def dodge_speed(draft, row):
    active = terms(draft, row.id, "evasion")
    return speed(draft, row, {"speed": str(active[-1].standard.value)}) if active else 0


def dodging(draft, row):
    return (
        bool(dodge_speed(draft, row))
        and not row.defeated
        and bool(row.hp)
        and not (
            {v.casefold() for v in row.conditions}
            & {
                "incapacitated",
                "unconscious",
                "stunned",
                "paralyzed",
                "petrified",
                "grappled",
                "restrained",
            }
            or any(
                row.id in e.target_ids
                and (e.stages or (e.roll_grant and e.roll_grant.retry))
                for e in draft.effects.active
            )
        )
    )


def attack_modifiers(draft, src, dst, visible, close, *, sequential=False):
    from .immediate import allies

    ended = [e.id for e in terms(draft, src.id, "hidden")]
    adv = bool(ended)
    for e in draft.effects.active if draft.effects else []:
        if e.next_attack and e.next_attack.role=="defender" and dst.id in e.target_ids:
            adv=True
            ended.append(e.id)
    marked=terms(draft,dst.id,"against",source=src.id)
    penalties=terms(draft,src.id,"outgoing")
    ended.extend(e.id for e in marked+penalties)
    adv |= bool(marked)
    dis = bool(terms(draft, dst.id, "hidden")) or bool(penalties and not sequential)
    for e in terms(draft, dst.id, "assist_attack"):
        helper = next((r for r in draft.entities if r.id == e.source_id), None)
        if helper and helper.id != src.id and allies(helper, src):
            ended.append(e.id)
            adv = True
    if dodging(draft, dst):
        require(visible is not None, "Can the dodging target see the attacker?")
        d, _ = rules.project(
            "evade",
            dict(
                test="attack",
                speed=dodge_speed(draft, dst),
                incapacitated=False,
                visible=visible,
            ),
        )
        dis |= d["mode"] == "disadvantage"
    if terms(draft, dst.id, "prone"):
        require(close is not None, "Is the target within five feet?")
        adv |= close
        dis |= not close
    dis |= bool(terms(draft, src.id, "prone")) or any(
        e.source_id != dst.id for e in terms(draft, src.id, "grappled")
    )
    return adv, dis, ended


def result_label(label, r):
    k = r["kind"]
    if k == "strike":
        return f"{label} · " + (f"Hit for {r['damage']}" if r["hit"] else "Miss")
    if k == "move":
        return f"Move · {r['left']} ft left"
    if k == "decision":
        return label + " · " + r["result"].replace("_", " ")
    if roll := r.get("roll"):
        verdict = "Success" if roll["success"] else "Failure"
        if k in ("grappled", "prone", "push_away", "saved"):
            verdict = "Saved" if roll["success"] else k.replace("_", " ").capitalize()
        return f"{label} · {roll['total']} vs DC {roll['dc']} · {verdict}"
    return label


def timed(x, r, form):
    k = r["kind"]
    term = dict(kind=k, until=r["until"], value=r["value"])
    if k == "held":
        term.update(r["value"], value=None)
    if k == "retry":
        term.update(intent=x.facts.intent.strip())
    name = {
        "hidden": "Hidden",
        "nonprovoking": "Disengaged",
        "extra_movement": "Dash",
        "evasion": "Dodge",
        "held": "Ready",
        "stable": "Stable",
        "grappled": "Grappled",
        "prone": "Prone",
        "assist_attack": "Help attack",
        "assist_roll": "Help check",
        "retry": "Influence",
    }.get(k)
    require(name, "Unsupported consequence.")
    notes = {
        "hidden": f"Search DC {r['value']} · Ends on discovery, attack, loud noise or verbal casting.",
        "grappled": f"Speed 0 · Escape DC {r['value']}",
        "retry": f"{x.facts.intent} · Wait {r['value']} hours before retrying.",
        "held": x.facts.trigger,
        "assist_roll": x.facts.skill,
        "extra_movement": f"+{r['value']} ft this turn.",
    }.get(k, form["label"])
    target = (
        x.target
        if x.form
        in ("assist_roll", "assist_attack", "request", "seize", "displace", "first_aid")
        else x.actor
    )
    return dict(name=name, notes=notes, standard=term, targets=[target])


def settle(saved, x, stats, rows, verified=(), *, equipment=None):
    from . import immediate, combat_items, roll_cast

    draft = saved.draft
    actor = immediate.member(draft, x.actor)
    dest = next(
        (
            r
            for r in draft.entities
            if r.id == x.target and not r.waiting_to_enter and not r.defeated
        ),
        None,
    )
    require(not x.target or dest, "Choose an active target.")
    state = draft.effects
    require(
        not {c.casefold() for c in actor.conditions}.intersection(
            {"incapacitated", "unconscious", "stunned", "paralyzed", "petrified"}
        ),
        "Resolve incapacitation before acting.",
    )
    require(
        not state or not state.pending, "Resolve the pending check in Effects first."
    )
    key = x.form
    form = rules.program()["forms"].get(key)
    require(
        form and key not in ("interrupt", "cast", "weapon"),
        "Choose an attack or spell from the sheet.",
    )
    require(
        not x.opportunity
        or (not x.triggered and not x.grant and key in ("strike", "seize", "displace")),
        "Choose one unarmed strike.",
    )
    require(
        not x.grant or x.grant in rules.alternatives(verified),
        "Choose a verified ability.",
    )
    turn = economy.Turn(
        saved,
        x.actor,
        stats,
        rows,
        x.cast,
        granted=[x.grant] if x.grant else [],
        trigger=str(x.cast) if x.opportunity or x.triggered else None,
    )
    require(
        not turn.replay and not turn.blocked and "incapacitated" not in turn.features,
        "Check the current turn or incapacitation.",
    )
    held = readied(draft, x.actor, x.triggered, key) if x.triggered else None
    ended = [x.triggered] if held else []
    a = x.facts.model_dump(exclude_none=True)
    a.pop("contribution",None)
    if dest:
        a.update(target=dest.id)
    if key == "reserve":
        require(ready_window(draft), "Ready an action on the current turn.")
        require(
            not terms(draft, x.actor, "held"), "End the earlier readied action first."
        )
    if key in ("extend", "travel", "posture", "evade"):
        current = movement(turn, actor, stats)
        if current["speed"] is None and "speed" in a:
            current["speed"] = a["speed"]
        require(current["speed"] is not None, "Enter the current speed.")
        if held:
            current.update(used=0, extra=0)
        a.update(
            **current, incapacitated=False, prone=bool(terms(draft, x.actor, "prone"))
        )
        if key in ("travel", "posture") and any(
            e.standard.origin_action for e in terms(draft, x.actor, "prone")
        ):
            from . import creature_actions, creature_posture
            a["posture_source"] = dict(
                posture=creature_posture.active(draft, x.actor),
                release=creature_actions.installed()[0],
            )
        require(not (key == "evade" and "test" in a), "Choose Dodge on the sheet.")
        if key == "posture":
            require(
                "Prone" not in actor.conditions,
                "Remove the manually recorded Prone condition first.",
            )
    if key == "interact":
        a.update(used=usage(turn, "interaction"))
    if key in ("strike", "seize", "displace"):
        require(
            dest and dest != actor and dest.hp and a.get("roll"),
            "Choose another conscious target and enter the roll.",
        )
        strength = stats.get("abilities", {}).get("str")
        require(
            strength and stats.get("proficiency"),
            "Check Strength and proficiency on the pinned sheet.",
        )
        a.update(strength=(strength - 10) // 2, proficiency=stats["proficiency"])
        if key == "strike":
            require(
                not any(
                    e.concentration and e.source_id == dest.id
                    for e in (state.active if state else [])
                ),
                "Resolve this hit and concentration at the table.",
            )
            adv, dis, links = attack_modifiers(
                draft, actor, dest, a.get("visible"), True
            )
            ended.extend(links)
            a["roll"]["advantage"] |= adv
            a["roll"]["disadvantage"] |= dis
            a.update(
                ac=roll_cast.target_armor(saved, dest, equipment),
                defender=combat_items.actor(dest),
            )
        else:
            from .combat_equipment import roll_modifier

            if "modifier" in a["roll"]:
                a["roll"]["modifier"] = roll_modifier(
                    equipment, dest.id, "saving_throw", a["roll"]["modifier"]
                )
            if a.get("ability") == "dexterity" and dodging(draft, dest):
                a["roll"]["advantage"] = True
    check_facts(draft, x, stats, dest, a, ended, equipment=equipment)
    r, cost = rules.project(key, a, grant=x.grant, verified=verified, held=held)
    if x.opportunity:
        cost = opportunity(draft, actor, dest, "unarmed_strike", x.facts.cause)
    k = r["kind"]
    if cost:
        if reason := turn.reason(cost):
            raise Conflict(reason)
    else:
        require(
            draft.active_turn_entity_id == x.actor or key == "release",
            "Use this on your turn.",
        )
    require(k != "expired", "Dodge needs positive speed.")
    if k == "found":
        ended.extend(e.id for e in terms(draft, x.target, "hidden"))
    if k in ("escaped", "released"):
        recipient, owner = (
            (x.actor, x.target) if k == "escaped" else (x.target, x.actor)
        )
        ended.extend(e.id for e in terms(draft, recipient, "grappled", source=owner))
    if k == "stand":
        ended.extend(e.id for e in terms(draft, x.actor, "prone"))
    if k == "grappled":
        ended.extend(e.id for e in terms(draft, x.target, "evasion"))
    events = []
    if k == "strike":
        event = dict(target=x.target, hit=r["hit"])
        if r["hit"]:
            impact = r["impact"]
            if "allocation" in impact:
                event.update(allocation=impact["allocation"], life=impact["life"])
            else:
                require(impact.get("amount") == 0, "Check the damage result.")
                event.update(
                    allocation=dict(taken=0),
                    life=dict(
                        hp=dest.hp,
                        temporary=dest.temp_hp,
                        dead=False,
                        incapacitated=False,
                        prone=False,
                    ),
                )
        from . import funded_actions
        question=funded_actions.contribution(draft,x,{actor.id:combat_items.actor(actor),dest.id:combat_items.actor(dest)},event,r["critical"],"unarmed",x.contribution)
        if question:
            return question
        events.append(event)
    pos = state.selected_position() if state else None
    later = state.history.ticks[pos + 1 :] if pos is not None else []
    persistent = (
        "until" in r
        and k not in ("move", "interaction", "stand")
        and not (
            pos is not None
            and (
                r["until"] == "turn_end"
                or r["until"] == "next_start"
                and any(t.kind == "turn.start" and t.actor == x.actor for t in later)
            )
        )
    )
    receipt = dict(
        events=events,
        ended=ended,
        cast=turn.event,
        artifact=rules.PIN,
        receipt=digest([x.model_dump(mode="json"), r]),
    )
    if persistent:
        if k == "evasion":
            # Preserve the printed base, applying active speed terms only once.
            base = re.match(r"^\s*(\d+)\b", stats.get("speed") or "")
            r = dict(r, value=int(base[1]) if base else a["speed"])
        receipt["standard"] = timed(x, r, form)
    updated = cast_commit.change(saved, x, receipt)
    updated.last_cast.ability = result_label(form["label"], r)[:160]
    if cost:
        turn.commit(updated, cost)
    if not cost or k in ("move", "stand", "interaction"):
        counter = "movement" if k in ("move", "stand") else k
        updated.expenditures.append(
            Expenditure(
                actor=x.actor,
                event=turn.event,
                pool="action",
                units=0,
                operation=counter,
                window=turn.windows["turn"],
                own=turn.windows["own"],
                turn=turn.windows["turn"],
                sequence=r["value"] if counter in ("movement", "interaction") else 0,
            )
        )
    return updated


def verbal(spec):
    components = spec.get("components") or spec.get("save", {}).get("components") or ""
    return bool(re.search(r"(?:^|,\s*)V(?:,|$)", str(components)))


def finish_cast(draft, actor, spec, result):
    if verbal(spec):
        result["ended"].extend(
            e.id for e in terms(draft, actor, "hidden") if e.id not in result["ended"]
        )


def check_sight(draft, save, targets):
    direct = save.get("visible") or save.get("direct", {}).get("visible")
    first = save.get("selection", {}).get("first_visible_required")
    # Point visibility is observed separately from creatures in an area.
    required = targets if direct else targets[:1] if first else []
    require(
        not any(terms(draft, k, "hidden") for k in required),
        "Reveal the hidden target before casting a spell that requires sight.",
    )
