"""Translate a funded, confirmed touch grant into one shared encounter interval."""

import json
from hashlib import sha256

from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest

from . import attack_worker


def _terms(spec):
    raw = (attack_worker.BUNDLE / "factory.json").read_bytes()
    if (
        sha256(raw).hexdigest()
        != (attack_worker.BUNDLE.parent / "factory.sha256").read_text().strip()
    ):
        raise Conflict("Changed action factory.")
    matches = [
        step
        for route in json.loads(raw)["decision"]["routes"]
        if route["id"] == spec["action"]
        for step in route["steps"]
        if step["op"] == ("derived_ac" if spec.get("derived_ac") else "recurring_save" if spec.get("recurring") else "grant_roll_die" if spec.get("roll_grant") else "timed_touch") and step["program"] == spec["program"]
    ]
    if len(matches) != 1:
        raise Conflict("Unknown saved grant.")
    return matches[0]


def resolve(saved, attempt, spec, grant, rows):
    actor = rows[attempt.actor]
    state = saved.draft.effects
    if state and (
        state.pending
        or any(
            actor.id in effect.target_ids
            and not (
                effect.sense
                or effect.speed
                or effect.terrain
                or effect.prevention
                or effect.delayed
                or effect.next_attack
            )
            for effect in state.active
        )
    ):
        raise Conflict("Resolve active caster effects before casting.")
    if (
        actor.waiting_to_enter
        or actor.conditions
        or not actor.hp
        or actor.hp < 0
        or not attempt.sequential_srd
        or attempt.rulings
        or attempt.answers
        or attempt.reviewed
        or attempt.roll_mode
        or attempt.selected
        or bool(attempt.targets) != attempt.requirements_checked
        or (attempt.targets and attempt.slot is None)
    ):
        raise Conflict("Check the caster and confirm touch for each creature.")
    eligible = [
        k for k, row in rows.items() if not row.defeated and not row.waiting_to_enter
    ]
    payload = {
        **grant,
        "actor": actor.id,
        "cast": str(attempt.cast),
        "revision": saved.revision,
        "caps": spec["caps"],
        "slot": attempt.slot,
        "eligible": eligible,
        "targets": attempt.targets,
        "confirmed": attempt.requirements_checked,
    }
    step = _terms(spec)
    sense = step["change"]["kind"] == "grant_sense"
    if attempt.willing != (
        sense and attempt.requirements_checked
    ) or attempt.consume_material != (
        sense and attempt.requirements_checked and bool(step.get("material"))
    ):
        raise Conflict("Confirm willingness and material use for this cast.")
    if sense:
        payload.update(
            willing=attempt.willing, consume_material=attempt.consume_material
        )
    result = attack_worker.ask({"save_quote": payload})
    if result.get("status") == "hold":
        return result
    if attempt.slot is None:
        if (
            result.get("status") == "ask"
            and result.get("decision", {}).get("kind") == "slot"
        ):
            return result
        raise Conflict("Check funded levels.")
    if result.get("program") != spec["program"]:
        raise Conflict("Check the timed spell and selected creatures.")
    if not attempt.targets:
        decision = result.get("decision", {})
        if (
            result.get("status") != "ask"
            or decision.get("kind") != "targets"
            or decision.get("timed") is not True
            or decision.get("eligible") != eligible
            or not 1 <= decision.get("count", 0) <= 9
            or decision.get("change") != step["change"]
            or decision.get("requires_willing", False) is not sense
            or decision.get("material") != step.get("material")
            or decision.get("components") != step["components"]
            or decision.get("seconds") != step["seconds"]
        ):
            raise Conflict("Check timed spell targeting.")
        return result
    if (
        result.get("status") != "proposal"
        or result.get("cast") != str(attempt.cast)
        or result.get("revision") != saved.revision
        or result.get("actor") != actor.id
        or result.get("targets") != attempt.targets
        or not set(attempt.targets) <= set(eligible)
        or result.get("action") != spec["action"]
        or result.get("change") != step["change"]
    ):
        raise Conflict("Check the timed spell proposal.")
    if sense:
        interval = {
            "sense": {
                "action": spec["action"],
                "program": spec["program"],
                "feet": step["change"]["feet"],
                "remaining_cycles": step["change"]["remaining_cycles"],
                "awaiting_source": False,
            }
        }
    else:
        interval = {
            "speed": dict(step["change"], action=spec["action"], awaiting_source=False)
        }
    return {
        "status": "proposal",
        "cast": result["cast"],
        "receipt": digest(result),
        "artifact": spec["program"],
        "ended": [],
        "payment": result["payment"],
        "events": [{"target": k, "hit": False} for k in attempt.targets],
        "timed": {
            "name": spec["name"],
            **interval,
        },
    }


def sight(saved, request):
    if request.revision != saved.revision or not saved.draft.effects:
        raise Conflict("Refresh the encounter before checking sight.")
    grants = [
        dict(
            id=effect.id,
            recipient=request.sight,
            action=effect.sense.action,
            program=effect.sense.program,
            remaining_cycles=effect.sense.remaining_cycles,
        )
        for effect in saved.draft.effects.active
        if effect.sense and request.sight in effect.target_ids
    ]
    if not grants:
        raise Conflict("No active sight grants for this creature.")
    result = attack_worker.ask(
        {
            "sight": dict(
                recipient=request.sight,
                distance_feet=request.distance_feet,
                grants=grants,
            )
        }
    )
    for effect in saved.draft.effects.active:
        if effect.sense and request.sight in effect.target_ids:
            step = _terms(
                {"action": effect.sense.action, "program": effect.sense.program}
            )
            if step["change"]["feet"] != effect.sense.feet:
                raise Conflict("Check the saved range for this grant.")
    if not isinstance(result.get("within_range"), dict):
        raise Conflict("Review these senses at the table.")
    return {"senses": list(result["within_range"].values())}
