"""Translate reviewed area membership and requested faces to one atomic cast."""

import json
from hashlib import sha256

from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_attacks import digest

from . import attack_worker, roll_cast


def catalog():
    raw = (attack_worker.BUNDLE / "saves.json").read_bytes()
    if (
        sha256(raw).hexdigest()
        != "304a2a2bc8d60aaf565b408b8a0e5f2250dbbdd90398451787a2751f44f87c79"
    ):
        raise Conflict("Changed save catalog")
    data = json.loads(raw)
    return data["rows"] + data["recovery"] + data["temporary"] + data["timed"] + roll_cast.catalog()


def resolve(base, attempt, spec, grant, eligible, *, evading=(), equipment=None):
    from .combat_equipment import roll_modifier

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
                "pools",
                "terrain",
                "mixed",
                "type_save",
                "visible",
                "alternative",
                "object_damage",
                "on_failure",
                "perception",
                "shape",
                "radius",
                "extent",
                "width",
                "maximum_cubes",
                "range_feet",
                "delayed",
                "area_effect",
                "on_death",
                "selection",
                "direct",
                "consequences",
            )
        )
        or quote["program"] != spec["program"]
    ):
        raise Conflict("Mismatched area consequence.")
    pools = save.get("pools")
    roll_pools = quote.get("roll_pools")
    if pools is not None:
        if (
            not roll_pools
            or [p.get("type") for p in roll_pools] != save["mixed"]["types"]
            or any(
                type(p.get("count")) is not int
                or not 1 <= p["count"] <= 40
                or p.get("sides") != raw["sides"]
                for p, raw in zip(roll_pools, pools, strict=True)
            )
        ):
            raise Conflict("Check the damage pools.")
    elif roll_pools is not None:
        raise Conflict("Unexpected damage pools.")
    condition = save.get("on_failure")
    modifier = None
    if condition and condition.get("kind") == "next_attack":
        modifier, condition = condition, None
        if save.get("perception") != "see_or_hear":
            raise Conflict("Check target requirements.")
    if condition and quote.get("ability") != ability:
        raise Conflict("Check the save ability.")
    direct = quote.get("direct")
    selection = quote.get("selection")
    single = not selection and save.get("radius") is None and "shape" not in save
    limit = quote["target_limit"] if selection else 1 if single else 4
    if selection and (not 1 <= limit <= 7 or len(ids) > limit):
        raise Conflict("Check recipient count for this slot.")
    if not ids:
        if attempt.answers:
            raise Conflict("Choose targets again.")
        return {
            "status": "ask",
            "damage_type": condition["name"] if condition else spec["type"],
            "bonus": 0,
            "request": "area",
            "decision": {
                "kind": "targets",
                **({"on_failure": condition} if condition else {}),
                **(
                    {"next_attack": modifier, "perception": save["perception"]}
                    if modifier
                    else {}
                ),
                "area": True,
                **{
                    k: save[k]
                    for k in (
                        "mixed",
                        "terrain",
                        "type_save",
                        "visible",
                        "alternative",
                        "object_damage",
                    )
                    if k in save
                },
                "count": limit,
                **({"on_death": save["on_death"]} if "on_death" in save else {}),
                **({"selection": selection} if selection else {}),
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
                "delayed": quote.get("delayed"),
                "area_effect": quote.get("area_effect"),
            },
        }
    if single and len(ids) != 1:
        raise Conflict("Choose exactly one recipient.")
    if (
        "caps" in spec or direct or modifier or save.get("delayed")
    ) and not attempt.requirements_checked:
        raise Conflict("Confirm casting range and components.")
    if len(set(ids)) != len(ids) or not set(ids).issubset(eligible):
        raise Conflict("Select each affected creature once.")
    facts = {}
    for key, r in attempt.rulings.items():
        term = save.get("type_save")
        answer = r.type_answer
        if term and (answer is None or answer.tag != term["type"]):
            raise Conflict("Confirm each target’s creature type.")
        forced = bool(term and answer and answer.matches and term["op"] == "fail")
        if forced and r.modifier is not None:
            raise Conflict("No modifier for automatic failure.")
        if (not forced and r.modifier is None) or r.advantage or r.disadvantage:
            raise Conflict(
                "Enter save modifiers. Resolve external advantage or disadvantage manually."
            )
        bonuses = {} if forced else {ability: r.modifier}
        if r.save is not None:
            if not forced and ability == "constitution" and r.save != r.modifier:
                raise Conflict("Check Constitution modifiers.")
            bonuses["constitution"] = r.save
        # Constitution may be both the original save and concentration.
        # Compose after deduplication so the source participates only once.
        facts[key] = {
            "scope": r.scope,
            "bonuses": {
                stat: roll_modifier(equipment, key, "saving_throw", amount)
                for stat, amount in bonuses.items()
            },
        }
        if key in evading and not forced:
            from .standard_program import project
            mode,_=project("evade",dict(speed=evading[key],incapacitated=False,test="save",ability=ability))
            if mode.get("mode")=="advantage":
                facts[key]["initial_advantage"]=True
        if answer:
            facts[key]["type_answer"] = answer.model_dump()
        if direct:
            if r.cover in direct["blocked"] or r.cover not in direct["save_bonus"]:
                raise Conflict("Choose a target with a clear path.")
            facts[key]["observation"] = {
                "visible": attempt.requirements_checked
                and (not selection or key == ids[0]),
                "cover": r.cover,
            }
    token = digest(
        [base, grant, attempt.model_dump(mode="json", exclude={"answers", "commit"})]
    )
    if not condition and not attempt.answers:
        return {
            "status": "ask",
            "request": token,
            "decision": {
                "kind": "damage",
                **({"roll_pools": roll_pools} if pools else {}),
                **({"mixed": save["mixed"]} if "mixed" in save else {}),
                "area": True,
                "target": ids[0],
                "shared": len(ids) > 1,
                "count": quote["count"],
                "single": single,
                "sides": quote["sides"],
            },
        }
    rest = list(attempt.answers)
    first = {} if condition else rest.pop(0)
    if not condition and (
        first.get("request") != token or not isinstance(first.get("value"), dict)
    ):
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
            "faces": first.get("value", {}).get("faces"),
        },
    }
    if condition:
        trial["cast"] = {
            "id": str(attempt.cast),
            "grant": {
                **grant,
                "actor": attempt.actor,
                "caps": spec["caps"],
                "slot": attempt.slot,
            },
            "immune": {k: r.defense == "immunity" for k, r in attempt.rulings.items()},
        }
    while True:
        result = attack_worker.ask(
            {"save_condition" if condition else "save_damage": trial}
        )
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
    if condition:
        failed = []
        for k in sorted(ids):
            outcome = (
                result["rolls"]
                .get(
                    json.dumps(
                        ["initial", k], separators=(",", ":"), ensure_ascii=False
                    ),
                    {},
                )
                .get("success")
            )
            if type(outcome) is not bool:
                raise Conflict("Check each target’s save.")
            if not outcome and not trial["cast"]["immune"][k]:
                failed.append(k)
        expected = {
            "action": spec["action"],
            "source": attempt.actor,
            "cast": str(attempt.cast),
            "targets": failed,
            "payment": quote["payment"],
            "condition": condition,
            "artifact": quote["program"],
        }
        if rest or any(proposal.get(k) != v for k, v in expected.items()):
            raise Conflict("Check the condition outcome.")
        return {
            "status": "proposal",
            "cast": proposal["cast"],
            "artifact": proposal["artifact"],
            "payment": proposal["payment"],
            "receipt": digest([quote, result]),
            "ended": [],
            "events": [{"target": k, "hit": False} for k in ids],
            "condition_effect": {**expected, "label": spec["name"]},
        }
    event = proposal["event"]
    if rest or not event["settled"] or event["holds"] or event["pending"]:
        raise Conflict("Resolve outstanding consequences manually.")
    from .delayed_damage import checked

    recipients = []
    if save.get("delayed"):
        for target in ids:
            key = json.dumps(
                ["initial", target], separators=(",", ":"), ensure_ascii=False
            )
            passed = result["rolls"].get(key, {}).get("success")
            if type(passed) is not bool:
                raise Conflict("Check the target’s save.")
            if not passed:
                recipients.append(target)
    later = checked(attempt, spec, recipients, proposal.get("delayed", []))
    timed = None
    if modifier:
        (target,) = ids
        key = json.dumps(["initial", target], separators=(",", ":"), ensure_ascii=False)
        passed = result["rolls"].get(key, {}).get("success")
        if type(passed) is not bool:
            raise Conflict("Check the target’s save.")
        if not passed:
            timed = {
                "source": attempt.actor,
                "target": target,
                "action": spec["action"],
                "change": modifier,
                "program": digest(modifier),
            }
    if ("timed_effect" in proposal) != (timed is not None) or proposal.get(
        "timed_effect"
    ) != timed:
        raise Conflict("Mismatched next attack effect.")
    allocation = event["allocation"]
    markers = proposal.get("death_markers", {})
    if "on_death" in save:
        expected_markers = {
            k: save["on_death"] for k in ids if event["life"][k]["dead"]
        }
        if proposal.get("death_markers") != expected_markers:
            raise Conflict("Check the death outcome before applying damage.")
    elif "death_markers" in proposal:
        raise Conflict("Unexpected death outcome.")
    if allocation["save"]["artifact"] != quote["program"]:
        raise Conflict("Mismatched save program.")
    return {
        "status": "proposal",
        "cast": allocation["save"]["cast"],
        "artifact": allocation["save"]["artifact"],
        "payment": quote["payment"],
        "receipt": digest([quote, result]),
        "ended": proposal["ended"],
        **(
            {
                "ground": {
                    "term": save["terrain"],
                    "source": attempt.actor,
                    "action": spec["action"],
                    "label": spec["name"],
                    "program": quote["program"],
                }
            }
            if save.get("terrain")
            else {}
        ),
        "consequences": proposal.get("consequences", []),
        "events": [
            {
                "target": k,
                "hit": allocation["targets"][k]["taken"] > 0,
                "life": event["life"][k],
                **(
                    {"delayed": later[k], "effect_label": spec["name"]}
                    if k in later
                    else {}
                ),
                **(
                    {"timed_effect": timed, "effect_label": spec["name"]}
                    if timed
                    else {}
                ),
                **({"death_marker": markers[k]} if k in markers else {}),
                "allocation": allocation["targets"][k],
            }
            for k in ids
        ],
    }
