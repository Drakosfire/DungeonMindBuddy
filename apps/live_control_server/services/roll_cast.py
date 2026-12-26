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
        != "0c33224658e8a7cd8b2a39c42e814d2cba0f6c8e8faeb75d0d16abf33eb775de"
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
        if state.cursor < state.processed:
            raise Conflict("Return to the current turn before rolling.")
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
        rules[e.id] = term.action
        ranks[e.id] = dict(potency=abs(step["signed_die"]), cast_order=order)
    return rules, ranks


def resolve(saved, a, spec, grant, rows):
    step = timed_cast._terms(spec)
    state = saved.draft.effects
    active = state.active if state else []
    caster = rows[a.actor]
    if (
        (state and (state.pending or state.cursor < state.processed))
        or caster.waiting_to_enter
        or not caster.hp
        or caster.hp < 0
        or caster.conditions
    ):
        raise Conflict("Resolve conditions and turn checks before casting.")
    if (
        a.reviewed
        or a.willing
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
        set(a.targets) if step["save"] else set()
    ):
        raise Conflict("Check the selected creatures and save bonuses.")
    replaced = [e.id for e in active if e.concentration and e.source_id == a.actor]
    rules, ranks = bindings(state)
    facts = {}
    if any((e.condition or e.stages) and a.actor in e.target_ids for e in active):
        raise Conflict("Resolve caster conditions manually.")
    for target, r in a.rulings.items():
        if (
            rows[target].conditions
            or r.modifier is None
            or r.cover
            or r.defense != "normal"
            or r.save is not None
            or r.type_answer
            or r.defenses is not None
            or r.remove
            or r.condition_immune
        ):
            raise Conflict("Review this creature’s saving throw manually.")
        effects = []
        for i, e in enumerate(active):
            if target not in e.target_ids or e.id in replaced or e.owner_id in replaced:
                continue
            if e.id in rules:
                effects.append(dict(id=e.id, spell=rules[e.id], start=i, **ranks[e.id]))
            elif not (
                e.sense
                or e.speed
                or e.prevention
                or e.next_attack
                or e.terrain
                or e.delayed
            ):
                raise Conflict("Resolve unclassified effects on this target manually.")
        facts[target] = dict(
            modifier=r.modifier,
            advantage=r.advantage,
            disadvantage=r.disadvantage,
            effects=effects,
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
            roll_grant=dict(
                action=spec["action"],
                program=spec["program"],
                remaining_cycles=result["rounds"],
                awaiting_source=False,
            ),
        ),
    )
