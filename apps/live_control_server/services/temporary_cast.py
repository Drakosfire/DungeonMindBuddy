"""Bind a self-only grant to the caster and the current buffer."""

from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_attacks import digest

from . import attack_worker


def resolve(saved, attempt, spec, grant, actor):
    state = saved.draft.effects
    if (
        attempt.targets
        or attempt.rulings
        or attempt.reviewed
        or attempt.roll_mode
        or actor.conditions
        or actor.waiting_to_enter
        or type(actor.hp) is not int
        or type(actor.max_hp) is not int
        or not 0 < actor.hp <= actor.max_hp
        or (
            state
            and (
                state.pending
                or any(
                    not e.prevention
                    and not e.sense
                    and not e.terrain
                    and not e.next_attack
                    and not e.delayed
                    and not (e.speed and e.speed.kind == "increase_speed")
                    and (actor.id in e.target_ids or e.source_id == actor.id)
                    for e in state.active
                )
            )
        )
    ):
        raise Conflict("Check the caster and resolve active effects manually.")
    if attempt.answers and (attempt.slot is None or not attempt.requirements_checked):
        raise Conflict("Confirm the casting requirements.")
    payload = {
        **grant,
        "actor": actor.id,
        "cast": str(attempt.cast),
        "revision": saved.revision,
        "hp": actor.hp,
        "maximum": actor.max_hp,
        "temporary": actor.temp_hp,
        "caps": spec["caps"],
        "slot": attempt.slot,
        "answers": attempt.answers,
        "confirmed": attempt.requirements_checked,
    }
    result = attack_worker.ask({"save_quote": payload})
    status = result.get("status")
    if attempt.slot is None and status in ("hold", "ask"):
        return result
    if result.get("program") != spec["program"]:
        raise Conflict("Reopen the spell and check the roll or slot.")
    if status == "ask" and result["decision"]["kind"] in ("temporary", "replacement"):
        return result
    if (
        status != "proposal"
        or result["cast"] != str(attempt.cast)
        or result["target"] != actor.id
        or result["current"] != actor.temp_hp
        or not attempt.answers
        or result["choice"] not in ("keep_old", "take_new")
        or (
            actor.temp_hp
            and (
                len(attempt.answers) != 2
                or attempt.answers[1]["value"] != result["choice"]
            )
        )
        or (
            not actor.temp_hp
            and (len(attempt.answers) != 1 or result["choice"] != "take_new")
        )
        or result["temporary"]
        != (actor.temp_hp if result["choice"] == "keep_old" else result["offer"])
        or type(result["temporary"]) is not int
        or not 0 < result["temporary"] <= 999999
    ):
        raise Conflict("Check the temporary HP decision.")
    return {
        "status": "proposal",
        "cast": str(attempt.cast),
        "receipt": digest(result),
        "artifact": spec["program"],
        "ended": [],
        "payment": result["payment"],
        "events": [
            {"target": actor.id, "hit": False, "temporary": result["temporary"],
             "temp_expires": actor.temp_expires if result["choice"]=="keep_old" else None}
        ],
    }
