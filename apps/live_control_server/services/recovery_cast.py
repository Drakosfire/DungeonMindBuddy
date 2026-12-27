"""Bind a recovery proposal to positive-HP recipients and a funded grant."""

from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_attacks import digest

from . import attack_worker


def caster_check(saved, attempt, actor):
    state = saved.draft.effects
    if (
        actor.waiting_to_enter
        or type(actor.hp) is not int
        or actor.hp <= 0
        or attempt.reviewed
        or (state and state.pending)
    ):
        raise Conflict("Check the caster and outstanding effects.")
    affected = {
        k
        for effect in (state.active if state else [])
        if not effect.sense and not effect.prevention and not effect.terrain and not effect.next_attack and not effect.delayed
        and not (effect.speed and effect.speed.kind == "increase_speed")
        for k in [effect.source_id, *effect.target_ids]
    }
    if actor.id in affected:
        raise Conflict("Resolve healing with active caster effects manually.")
    return affected


def review_key(saved, attempt, actor):
    if not actor.conditions:
        return None
    return digest([saved.revision, actor.id, attempt.version, attempt.occurrence,
                   str(attempt.cast), actor.conditions])


def quote_payload(saved, attempt, spec, grant):
    return {
        **grant,
        "caps": spec["caps"],
        "slot": attempt.slot,
        "cast": str(attempt.cast),
        "actor": attempt.actor,
        "revision": saved.revision,
    }


def resolve(saved, attempt, spec, grant, rows, blocked):
    actor = rows[attempt.actor]
    affected = caster_check(saved, attempt, actor)
    if attempt.label_review != review_key(saved, attempt, actor):
        raise Conflict("Check the caster’s conditions before healing.")
    eligible = [
        k
        for k, r in rows.items()
        if not r.defeated
        and not r.conditions
        and not r.waiting_to_enter
        and k not in affected
        and k not in blocked
        and type(r.hp) is int
        and type(r.max_hp) is int
        and 0 < r.hp < r.max_hp <= 999999
    ]
    payload = quote_payload(saved, attempt, spec, grant)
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
                "count": quote.get("limit", 1),
                "radius": quote.get("radius"),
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
        len(set(attempt.targets)) != len(attempt.targets)
        or not set(attempt.targets) <= set(eligible)
        or not attempt.requirements_checked
        or attempt.slot is None
        or set(attempt.rulings) != set(attempt.targets)
    ):
        raise Conflict(
            "Confirm at least one injured recipient, range and casting requirements."
        )
    quote = attack_worker.ask({"save_quote": payload})
    if (
        quote.get("program") != spec["program"]
        or quote.get("status") != "quoted"
        or len(attempt.targets) > quote["limit"]
        or (len(attempt.targets) > 1) != (attempt.roll_mode is not None)
    ):
        raise Conflict("Check recipient count and healing rolls.")
    recipients = []
    for key in attempt.targets:
        row = rows[key]
        ruling = attempt.rulings[key]
        if (
            ruling.modifier is not None
            or ruling.advantage
            or ruling.disadvantage
            or ruling.defense != "normal"
            or ruling.save is not None
        ):
            raise Conflict("Resolve modified healing manually.")
        recipients.append(
            {
                "id": row.id,
                "hp": row.hp,
                "maximum": row.max_hp,
                "temporary": row.temp_hp,
                "defeated": row.defeated,
            }
        )
    answers = []
    for answer in attempt.answers:
        value = answer.get("value")
        if not isinstance(value, dict) or not isinstance(value.get("faces"), list):
            raise Conflict("Check healing dice.")
        answers.append({"request": answer.get("request"), "faces": value["faces"]})
    payload["confirmed"] = True
    group = quote["limit"] > 1
    if group:
        payload.update(
            recipients=recipients, roll_mode=attempt.roll_mode, answers=answers
        )
    else:
        payload.update(recipient=recipients[0])
        if len(answers) > 1:
            raise Conflict("Check healing dice.")
        if answers:
            payload.update(answers[0])
    result = attack_worker.ask({"save_quote": payload})
    if result.get("status") == "ask" and result["decision"]["kind"] == "healing":
        return result
    if result.get("status") != "proposal" or result["program"] != spec["program"]:
        raise Conflict("Reopen the spell and check the healing roll.")
    results = result["events"] if group else [result]
    if [v["target"] for v in results] != attempt.targets:
        raise Conflict("Check recipients.")
    events = []
    for v in results:
        row = rows[v["target"]]
        if (
            v["temporary"] != row.temp_hp
            or not row.hp <= v["hp"] <= row.max_hp
            or v["hp"] - row.hp != v["restored"]
        ):
            raise Conflict("Check healing result.")
        events.append(
            {"target": row.id, "hit": False, "restored": v["restored"], "hp": v["hp"]}
        )
    return {
        "status": "proposal",
        "cast": str(attempt.cast),
        "receipt": digest(result),
        "artifact": result["program"],
        "ended": [],
        "payment": result["payment"],
        "events": events,
    }
