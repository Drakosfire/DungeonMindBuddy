"""Bind a recovery proposal to one positive-HP actor and a funded grant."""

from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_attacks import digest

from . import attack_worker


def resolve(saved, attempt, spec, grant, rows):
    state = saved.draft.effects
    actor = rows[attempt.actor]
    if (
        actor.waiting_to_enter
        or actor.conditions
        or type(actor.hp) is not int
        or actor.hp <= 0
        or attempt.reviewed
        or (state and state.pending)
    ):
        raise Conflict("Check the caster and outstanding effects.")
    affected = {
        k
        for effect in (state.active if state else [])
        for k in [effect.source_id, *effect.target_ids]
    }
    if actor.id in affected:
        raise Conflict("Resolve healing with active caster effects manually.")
    eligible = [
        k
        for k, r in rows.items()
        if not r.defeated
        and not r.conditions
        and not r.waiting_to_enter
        and k not in affected
        and type(r.hp) is int
        and type(r.max_hp) is int
        and 0 < r.hp < r.max_hp <= 999999
    ]
    payload = {
        **grant,
        "caps": spec["caps"],
        "slot": attempt.slot,
        "cast": str(attempt.cast),
        "actor": actor.id,
        "revision": saved.revision,
    }
    if not attempt.targets:
        if attempt.answers:
            raise Conflict("Choose a recipient again.")
        quote = attack_worker.ask({"save_quote": payload})
        if quote.get("status") in ("ask", "hold") and attempt.slot is None:
            return quote
        if quote.get("status") != "quoted" or quote.get("program") != spec["program"]:
            raise Conflict("Reopen the healing spell.")
        return {
            "status": "ask",
            "request": "recipient",
            "decision": {
                "kind": "targets",
                "count": 1,
                "eligible": eligible,
                "healing": True,
                **{
                    k: quote[k]
                    for k in (
                        "range",
                        "components",
                        "casting_time",
                        "visible",
                        "modifier",
                        "sides",
                    )
                },
                "dice_count": quote["count"],
            },
        }
    if (
        len(attempt.targets) != 1
        or attempt.targets[0] not in eligible
        or not attempt.requirements_checked
        or attempt.slot is None
    ):
        raise Conflict("Confirm one injured recipient, range and casting requirements.")
    row = rows[attempt.targets[0]]
    ruling = attempt.rulings[row.id]
    if (
        ruling.modifier is not None
        or ruling.advantage
        or ruling.disadvantage
        or ruling.defense != "normal"
        or ruling.save is not None
    ):
        raise Conflict("Resolve modified healing manually.")
    payload.update(
        confirmed=True,
        recipient={
            "id": row.id,
            "hp": row.hp,
            "maximum": row.max_hp,
            "temporary": row.temp_hp,
            "defeated": row.defeated,
        },
    )
    if attempt.answers:
        answer = attempt.answers[0]
        value = answer.get("value")
        if (
            len(attempt.answers) != 1
            or not isinstance(value, dict)
            or not isinstance(value.get("faces"), list)
        ):
            raise Conflict("Check healing dice.")
        payload.update(request=answer.get("request"), faces=value["faces"])
    result = attack_worker.ask({"save_quote": payload})
    if (
        not attempt.answers
        and result.get("status") == "ask"
        and result["decision"]["kind"] == "healing"
    ):
        return result
    if (
        result.get("status") != "proposal"
        or result["program"] != spec["program"]
        or result["target"] != row.id
        or result["temporary"] != row.temp_hp
        or not row.hp <= result["hp"] <= row.max_hp
        or result["hp"] - row.hp != result["restored"]
    ):
        raise Conflict("Reopen the spell and check the healing roll.")
    return {
        "status": "proposal",
        "cast": str(attempt.cast),
        "receipt": digest(result),
        "artifact": result["program"],
        "ended": [],
        "payment": result["payment"],
        "events": [
            {
                "target": row.id,
                "hit": False,
                "restored": result["restored"],
                "hp": result["hp"],
            }
        ],
    }
