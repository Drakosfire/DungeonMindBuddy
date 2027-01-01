"""Bind paid concentration casts to the saved encounter and verified programs."""

from hashlib import sha256
import json

from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest

from . import attack_worker, timed_cast


def catalog():
    raw = (attack_worker.BUNDLE / "roll_grants.json").read_bytes()
    if (
        sha256(raw).hexdigest()
        != (attack_worker.BUNDLE.parent / "roll_grants.sha256").read_text().strip()
    ):
        raise Conflict("Changed roll grant catalog.")
    return json.loads(raw)["rows"]


def bindings(state):
    """Only typed, admitted programs can bypass manual roll classification."""
    rules = {}
    ranks = {}
    for order, e in enumerate(state.active if state else []):
        if not (term := e.roll_grant):
            continue
        if state.replay_locked:
            raise Conflict("Unlock this turn before rolling.")
        spec = next(
            (
                s
                for s in catalog()
                if s["action"] == term.action and s["program"] == term.program
            ),
            None,
        )
        if not spec:
            raise Conflict("Review this roll grant manually.")
        step = timed_cast._terms(spec)
        if spec.get("derived_ac") or term.armor:
            if (not spec.get("derived_ac") or term.retry or
                term.armor != ("maintained" if step["concentration"] else "elapsed")
                or e.concentration != step["concentration"] or len(e.target_ids)!=1
                or term.remaining_cycles>step["rounds"]):
                raise Conflict("Check the saved armor grant.")
            continue
        if bool(term.retry) != bool(spec.get("recurring")):
            raise Conflict("Check the saved grant kind.")
        if term.retry:
            if (term.retry.ability, term.retry.condition) != (
                step["save"],
                step["on_failure"]["name"],
            ):
                raise Conflict("Check the saved condition.")
            continue
        rules[e.id] = term.action
        ranks[e.id] = dict(potency=abs(step["signed_die"]), cast_order=order)
    return rules, ranks


def resolve(saved, a, spec, grant, rows, *, equipment=None):
    from .combat_equipment import roll_modifier

    step = timed_cast._terms(spec)
    state = saved.draft.effects
    active = state.active if state else []
    armor = spec.get("derived_ac")
    recurring = spec.get("recurring")
    caster = rows[a.actor]
    if (
        (state and (state.pending or state.replay_locked))
        or caster.waiting_to_enter
        or not caster.hp
        or caster.hp < 0
        or caster.conditions
    ):
        raise Conflict("Resolve conditions and turn checks before casting.")
    if (
        a.reviewed
        or (a.willing != bool(armor and step["requires_willing"] and a.targets))
        or a.consume_material
        or a.roll_mode
        or a.label_review
        or (a.slot is None and (a.targets or a.answers or a.requirements_checked))
    ):
        raise Conflict("Reopen the cast.")
    eligible = [
        k
        for k, r in rows.items()
        if not r.defeated and not r.waiting_to_enter and r.hp and r.hp > 0
    ]
    if not set(a.targets) <= set(eligible) or set(a.rulings) != (
        set(a.targets) if step.get("save") else set()
    ):
        raise Conflict("Check the selected creatures and save bonuses.")
    replaced = [e.id for e in active if step["concentration"] and e.concentration and e.source_id == a.actor]
    if armor and any(type(rows[k].ac) is not int or rows[k].ac < 0 for k in a.targets):
        raise Conflict("Record a numeric AC first.")
    rules, ranks = bindings(state)
    facts = {}
    if any(
        (e.condition or e.stages or (e.roll_grant and e.roll_grant.retry))
        and a.actor in e.target_ids
        for e in active
    ):
        raise Conflict("Resolve caster conditions manually.")
    for target, r in a.rulings.items():
        if (
            rows[target].conditions
            or r.modifier is None
            or r.cover
            or r.defense != "normal"
            or r.save is not None
            or (r.type_answer and not recurring)
            or r.defenses is not None
            or r.remove
            or (r.condition_immune and not recurring)
        ):
            raise Conflict("Review this creature’s saving throw manually.")
        if recurring:
            expected = step["creature_type"]
            if (
                r.type_answer.tag if r.type_answer and r.type_answer.matches else None
            ) != expected or (not expected and r.type_answer):
                raise Conflict("Confirm the required creature type.")
        effects = []
        for i, e in enumerate(active):
            if target not in e.target_ids or e.id in replaced or e.owner_id in replaced:
                continue
            if e.id in rules:
                effects.append(dict(id=e.id, spell=rules[e.id], start=i, **ranks[e.id]))
            elif not (
                (e.roll_grant and (e.roll_grant.retry or e.roll_grant.armor))
                or e.sense
                or e.speed
                or e.prevention
                or e.next_attack
                or e.terrain
                or e.delayed
            ):
                raise Conflict("Resolve unclassified effects on this target manually.")
        facts[target] = dict(
            modifier=roll_modifier(equipment, target, "saving_throw", r.modifier),
            advantage=r.advantage,
            disadvantage=r.disadvantage,
            effects=effects,
            **(
                dict(immune=r.condition_immune, creature_type=step["creature_type"])
                if recurring
                else {}
            ),
        )
    result = attack_worker.ask(
        {
            "roll_cast": dict(
                grant,
                actor=a.actor,
                cast=str(a.cast),
                revision=saved.revision,
                caps=spec["caps"],
                slot=a.slot,
                eligible=eligible,
                targets=a.targets,
                confirmed=a.requirements_checked,
                **(dict(willing=a.willing) if armor else {}),
                answers=a.answers,
                facts=facts,
            )
        }
    )
    if result.get("status") in ("ask", "hold"):
        return result
    recipients = result.get("recipients", [])
    if (
        result.get("status") != "proposal"
        or not a.requirements_checked
        or not a.targets
        or not a.slot
        or result.get("program") != spec["program"]
        or result.get("rounds") != step["rounds"]
        or not set(recipients) <= set(a.targets)
        or len(set(recipients)) != len(recipients)
    ):
        raise Conflict("Check grant recipients and funding.")
    instructions = []
    extra = dict(armor="maintained" if step["concentration"] else "elapsed") if armor else {}
    if recurring:
        condition = step["on_failure"]
        if condition["incapacitated"]:
            replaced.extend(
                e.id
                for e in active
                if e.concentration
                and e.source_id in recipients
                and e.id not in replaced
            )
            if a.actor in recipients:
                recipients = []
        instructions = [
            dict(
                action="save",
                timing="end",
                whose="target",
                instruction=step["save"] + " save",
                amount="",
                dc=grant["dc"],
                ends_on_success="recipient",
            )
        ]
        extra["retry"] = dict(
            condition=condition["name"],
            ability=step["save"],
            dc=grant["dc"],
            # Store the printed input. Re-evaluate equipment on each later save.
            bonuses={k: a.rulings[k].modifier for k in recipients},
        )
    return dict(
        status="proposal",
        cast=str(a.cast),
        receipt=digest(result),
        artifact=spec["program"],
        ended=replaced,
        payment=result["payment"],
        events=[dict(target=k, hit=False) for k in a.targets],
        roll_effect=dict(
            name=spec["name"],
            targets=recipients,
            instructions=instructions,
            roll_grant=dict(
                action=spec["action"],
                program=spec["program"],
                remaining_cycles=result["rounds"],
                awaiting_source=False,
                **extra,
            ),
        ),
    )


def retry_save(saved, request, parent, prompt, *, equipment=None):
    from .combat_equipment import roll_modifier

    state = saved.draft.effects
    target = prompt.actor_id
    term = parent.roll_grant
    retry = term.retry
    rules, ranks = bindings(state)
    if (
        parent.end_queued_for != target
        or target not in parent.target_ids
        or prompt.dc != retry.dc
        or request.save is None
        or request.defense != "normal"
    ):
        raise Conflict("Check this turn's save.")
    effects = [
        dict(id=e.id, spell=rules[e.id], start=i, **ranks[e.id])
        for i, e in enumerate(state.active)
        if e.id in rules and target in e.target_ids
    ]
    result = attack_worker.ask(
        {
            "roll_cast": dict(
                program=term.program,
                cast=parent.id,
                boundary=dict(event="turn_end", recipient=target, decision=prompt.id),
                revision=saved.revision,
                eligible=[target],
                targets=[target],
                confirmed=True,
                dc=retry.dc,
                facts={
                    target: dict(
                        modifier=roll_modifier(
                            equipment, target, "saving_throw", request.save
                        ),
                        advantage=request.advantage,
                        disadvantage=request.disadvantage,
                        effects=effects,
                    )
                },
                answers=request.answers,
            )
        }
    )
    if result.get("status") not in ("ask", "resolved"):
        raise Conflict("Review this save at the table.")
    return result


def armor_sources(state):
    result = {}
    for e in state.active if state else []:
        if (term := e.roll_grant) and term.armor:
            result.setdefault(e.target_ids[0], []).append(
                dict(action=term.action, program=term.program, id=e.id, concentration=e.concentration)
            )
    return result


def activation_terms(state, actor):
    # Identical grants never stack. Distinct additions precede spell floors.
    best = {}
    for e in state.active if state else []:
        a = e.activation
        if a and a.kind == "armor" and e.source_id == actor:
            if a.grant not in best or a.value >= best[a.grant]["value"]:
                best[a.grant] = dict(id=e.id, operator="add", value=a.value)
    return list(best.values())


def armor_input(state, actor, recorded, equipment=None):
    """Choose a base without printed equipment, then add each source once."""
    if type(recorded) is not int or recorded < 0:
        return recorded, []
    bases = [
        dict(id=e.id, operator="base", value=e.capability.value)
        for e in state.active if e.capability and e.capability.kind=="armor"
        and actor in e.target_ids and e.rounds_left
    ] if state else []
    additions = activation_terms(state, actor)
    item = equipment(actor, "armor_class") if equipment else None
    if item:
        if item["base"] != recorded:
            raise Conflict("Check the recorded AC before applying equipment.")
        recorded -= sum(item["sources"][key] for key in item["included"])
        if recorded < 0:
            raise Conflict("Check which bonuses are included in AC.")
        additions.extend(dict(id="equipment:"+key, operator="add", value=amount)
                         for key, amount in sorted(item["sources"].items()))
    base = max([recorded] + [b["value"] for b in bases])
    return base + sum(t["value"] for t in additions), bases + additions


def project_armor(saved, *, equipment=None, target=None):
    state = saved.draft.effects
    bindings(state)
    sources = armor_sources(state)
    projections = {}
    for row in saved.draft.entities:
        if target is not None and row.id != target:
            continue
        base, terms = armor_input(state, row.id, row.ac, equipment)
        if (terms or row.id in sources) and type(base) is int and base >= 0:
            result = attack_worker.ask({"derived_ac":dict(
                recorded=base, grants=sources.get(row.id, [])
            )})
            if type(result.get("effective")) is not int:
                raise Conflict("Check active armor before continuing.")
            projections[row.id] = dict(result, recorded=row.ac, applied=terms + result["applied"])
    return dict(status="armor", projections=projections)


def target_armor(saved, dest, equipment=None):
    projection = project_armor(saved, equipment=equipment, target=dest.id)
    return projection["projections"].get(dest.id, {}).get("effective", dest.ac)
