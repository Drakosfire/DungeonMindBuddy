"""Translate reviewed area membership and requested faces to one atomic cast."""

import json
from hashlib import sha256

from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_attacks import digest

from . import attack_worker


def catalog():
    raw = (attack_worker.BUNDLE / "saves.json").read_bytes()
    if (
        sha256(raw).hexdigest()
        != "5b430208376c0704846e27a2498ee21e48538023b241510b982b52938a6d09be"
    ):
        raise Conflict("Changed save catalog")
    data = json.loads(raw)
    return data["rows"] + data["recovery"]


def resolve(base, attempt, spec, grant, eligible):
    save = spec["save"]
    ability = save["ability"]
    ids = attempt.targets
    dc = grant["dc"]
    quote = attack_worker.ask(
        {"save_quote": {**grant, "caps": spec.get("caps", {}), "slot": attempt.slot}}
    )
    if quote.get("status") != "quoted":
        if (
            quote.get("status") in ("ask", "hold")
            and attempt.slot is None
            and not ids
            and not attempt.answers
        ):
            return quote
        raise Conflict("Check the current slot and turn.")
    if (
        any(
            quote.get(field) != save.get(field)
            for field in (
                "shape",
                "radius",
                "extent",
                "width",
                "maximum_cubes",
                "range_feet",
                "area_effect",
                "direct",
                "consequences",
            )
        )
        or quote["program"] != spec["program"]
    ):
        raise Conflict("Mismatched area consequence.")
    direct = quote.get("direct")
    single = save.get("radius") is None and "shape" not in save
    if not ids:
        if attempt.answers:
            raise Conflict("Choose targets again.")
        return {
            "status": "ask",
            "damage_type": spec["type"],
            "bonus": 0,
            "request": "area",
            "decision": {
                "kind": "targets",
                "area": True,
                "count": 1 if single else 4,
                "range": save["range"],
                "components": save["components"],
                "eligible": eligible,
                "ability": ability,
                "dc": dc,
                "radius": save.get("radius"),
                "shape": save.get("shape"),
                "extent": save.get("extent"),
                "width": save.get("width"),
                "maximum_cubes": save.get("maximum_cubes"),
                "range_feet": save.get("range_feet"),
                "direct": direct,
                "consequences": quote.get("consequences"),
                "area_effect": quote.get("area_effect"),
            },
        }
    if single and len(ids) != 1:
        raise Conflict("Choose exactly one recipient.")
    if ("caps" in spec or direct) and not attempt.requirements_checked:
        raise Conflict("Confirm casting range and components.")
    if len(set(ids)) != len(ids) or not set(ids).issubset(eligible):
        raise Conflict("Select each affected creature once.")
    facts = {}
    for key, r in attempt.rulings.items():
        if r.modifier is None or r.advantage or r.disadvantage:
            raise Conflict(
                "Enter save modifiers. Resolve external advantage or disadvantage manually."
            )
        bonuses = {ability: r.modifier}
        if r.save is not None:
            if ability == "constitution" and r.save != r.modifier:
                raise Conflict("Check Constitution modifiers.")
            bonuses["constitution"] = r.save
        facts[key] = {"scope": r.scope, "bonuses": bonuses}
        if direct:
            if r.cover in direct["blocked"] or r.cover not in direct["save_bonus"]:
                raise Conflict("Choose a visible target with a clear path.")
            facts[key]["observation"] = {
                "visible": attempt.requirements_checked,
                "cover": r.cover,
            }
    token = digest(
        [base, grant, attempt.model_dump(mode="json", exclude={"answers", "commit"})]
    )
    if not attempt.answers:
        return {
            "status": "ask",
            "request": token,
            "decision": {
                "kind": "damage",
                "area": True,
                "target": ids[0],
                "shared": len(ids) > 1,
                "count": quote["count"],
                "single": single,
                "sides": quote["sides"],
            },
        }
    first, *rest = attempt.answers
    if first.get("request") != token or not isinstance(first.get("value"), dict):
        raise Conflict("Restart this cast.")
    trial = {
        "snapshot": base,
        "expected": digest(base),
        "caster": attempt.actor,
        "dc": dc,
        "targets": ids,
        "facts": facts,
        "ledger": [],
        "histories": {},
        "repeat_dc": {},
        "answers": {},
        "cast": {
            "action": spec["action"],
            "ruleset": "srd-5.2.1",
            "id": str(attempt.cast),
            "level": quote["level"],
            "faces": first["value"].get("faces"),
        },
    }
    while True:
        result = attack_worker.ask({"save_damage": trial})
        if result.get("missing") or "rolls" not in result:
            raise Conflict(
                "Check the rolls, defenses and active effects or resolve manually."
            )
        if result["settled"]:
            break
        pending = next(
            ((k, v) for k, v in result["rolls"].items() if "success" not in v), None
        )
        if not pending:
            raise Conflict("Unresolved consequences. Track manually.")
        key, roll = pending
        stage, *_, target = json.loads(key)
        if not rest:
            return {
                "status": "ask",
                "request": roll["request"],
                "decision": {
                    **roll,
                    "kind": "save" if stage == "initial" else "concentration",
                    "target": target,
                },
            }
        answer = rest.pop(0)
        value = answer.get("value")
        if answer.get("request") != roll["request"] or not isinstance(value, dict):
            raise Conflict("Review the requested save.")
        trial["answers"][key] = {
            "request": roll["request"],
            "d20": value.get("d20"),
            "dice": value.get("dice"),
        }
    proposal = result["proposal"]
    event = proposal["event"]
    if rest or not event["settled"] or event["holds"] or event["pending"]:
        raise Conflict("Resolve outstanding consequences manually.")
    allocation = event["allocation"]
    if allocation["save"]["artifact"] != quote["program"]:
        raise Conflict("Mismatched save program.")
    return {
        "status": "proposal",
        "cast": allocation["save"]["cast"],
        "artifact": allocation["save"]["artifact"],
        "payment": quote["payment"],
        "receipt": digest([quote, result]),
        "ended": proposal["ended"],
        "consequences": proposal.get("consequences", []),
        "events": [
            {
                "target": k,
                "hit": allocation["targets"][k]["taken"] > 0,
                "life": event["life"][k],
                "allocation": allocation["targets"][k],
            }
            for k in ids
        ],
    }
