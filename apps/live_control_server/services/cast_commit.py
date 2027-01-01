"""Commit a recomputed, complete attack proposal under encounter CAS."""

from datetime import UTC, datetime
from uuid import uuid4

from application_state.combat_encounters import repository as repo
from application_state.combat_encounters.types import CombatEncounterDraft
from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest

from . import paid_slots


def _apply_condition(data, cast, effect):
    term = effect["condition"]
    _timed(
        data,
        "save:" + str(cast),
        effect["label"],
        effect["source"],
        effect["targets"],
        notes=_condition_notes(term),
        condition=dict(
            action=effect["action"],
            name=term["name"],
            until=term["until"],
            program=effect["artifact"],
            source_turn_started=False,
        ),
    )


def _activate(data, event, cast):
    effect = event["timed_effect"]
    caster = effect["source"]
    if effect["change"]["kind"] == "next_attack":
        return _timed(
            data,
            "hit:" + str(cast),
            event["effect_label"],
            caster,
            [effect["target"]],
            next_attack={
                "action": effect["action"],
                "program": effect["program"],
                "turn_started": False,
                **effect["change"],
            },
        )
    if effect["change"]["kind"] == "prevent":
        return _timed(
            data,
            "hit:" + str(cast),
            event["effect_label"],
            caster,
            [effect["target"]],
            prevention=dict(
                action=effect["action"],
                program=effect["program"],
                source_turn_started=False,
                **effect["change"],
            ),
        )
    if effect["change"]["kind"] == "condition":
        return _apply_condition(
            data,
            cast,
            dict(
                condition=effect["change"],
                source=caster,
                targets=[effect["target"]],
                label=event["effect_label"],
                action=effect["action"],
                artifact=effect["program"],
            ),
        )
    _timed(
        data,
        "hit:" + str(cast),
        event["effect_label"],
        caster,
        [effect["target"]],
        speed=dict(action=effect["action"], **effect["change"]),
    )


def _empty_effects():
    return {"cursor": 0, "processed": 0, "pending": [], "active": [],
            "recent": [], "review_summons": []}


def _timed(data, key, name, caster, targets, notes="", **terms):
    state = data.setdefault("effects", _empty_effects())
    history = state.setdefault(
        "history",
        {
            "version": 1,
            "stream": str(uuid4()),
            "ticks": [],
            "intervals": [],
            "decisions": [],
        },
    )
    if (
        len(state["active"]) >= 100
        or len(history["intervals"]) >= 1000
        or len(history["ticks"]) >= 4096
    ):
        raise Conflict("Check effect limits and checkpoint history before casting.")
    if any(item["id"] == key for item in state["active"]) or any(
        i["effect"] == key for i in history["intervals"]
    ):
        raise Conflict("Duplicate effect.")
    state["active"].append(
        dict(
            id=key,
            name=name,
            source_id=caster,
            target_ids=targets,
            summon_ids=[],
            owner_id=None,
            concentration=terms.pop("focus",False) or bool(terms.get("standard",{}).get("spell")) or ("roll_grant" in terms and terms["roll_grant"].get("armor") != "elapsed"),
            notes=notes,
            instructions=terms.pop("instructions", []),
            rounds_left=terms.pop("rounds_left", None),
            **terms,
        )
    )
    at = len(history["ticks"])
    history["ticks"].append(
        dict(id=str(uuid4()), kind="effect.applied", actor=caster, number=data["round"])
    )
    history["intervals"].append(
        dict(
            effect=key,
            name=name,
            source=caster,
            targets=targets,
            applied=at,
            began=at,
            ended=None,
        )
    )


def _condition_notes(term):
    phrases = []
    if term.get("ability_check_modifiers") == ["disadvantage"]:
        phrases.append("Ability checks have disadvantage.")
    if term.get("cannot_see"):
        phrases.append("Cannot see.")
    if term.get("automatic_failure") == "ability_checks_requiring_sight":
        phrases.append("Ability checks requiring sight fail.")
    modes = {
        "outgoing_disadvantage": "Attacks have disadvantage.",
        "incoming_advantage": "Attacks against the creature have advantage.",
    }
    phrases.extend(modes[mode] for mode in term["attack_roll_modifiers"])
    return " ".join(phrases)


def change(saved, attempt, result, payment=None):
    targets = attempt.targets
    if any("temporary" in event for event in result["events"]):
        if targets or len(result["events"]) != 1 or (payment is None and not result.get("funded_bundle")):
            raise Conflict("Unexpected temporary HP recipient.")
        targets = [attempt.actor]
    if (
        (result.get("payment") is not None) != (payment is not None)
        or result["cast"] != str(attempt.cast)
        or [e["target"] for e in result["events"]] != targets
    ):
        raise Conflict("Unsupported result")
    data = saved.draft.model_dump(mode="json", by_alias=True)
    if any(
        item["id"]
        in {prefix + str(attempt.cast) for prefix in ("hit:", "save:", "ground:", "timed:")}
        or item.get("delayed", {}).get("cast") == str(attempt.cast)
        for item in data.get("effects", {}).get("active", [])
    ):
        raise Conflict(
            "A previous hit, save or ground effect still owns this cast identity."
        )
    actors = {a["id"]: a for a in data["entities"]}
    prior = {}
    for event in result["events"]:
        if ("life" in event or event["hit"] or event.get("miss_damage")) and "allocation" not in event:
            raise Conflict("Missing damage allocation.")
        if (
            not event["hit"]
            and not event.get("miss_damage")
            and "restored" not in event
            and "temporary" not in event
        ):
            continue
        k = event["target"]
        row = actors[k]
        prior.setdefault(
            k,
            {
                field: row[field]
                for field in ("hp", "temp_hp", "conditions", "defeated")
            },
        )
        if "temp_expires" in row:
            prior[k].setdefault("temp_expires",row["temp_expires"])
        if "temporary" in event:
            row.pop("temp_expires",None)
            if event.get("temp_expires"):
                row["temp_expires"]=event["temp_expires"]
            row["temp_hp"] = event["temporary"]
            continue
        if "restored" in event:
            row["hp"] = event["hp"]
            if labels := event.get("remove_labels"):
                row["conditions"] = [v for v in row["conditions"] if v not in labels]
            continue
        life = event["life"]
        row.update(hp=life["hp"], temp_hp=life["temporary"], defeated=life["dead"])
        if not row["temp_hp"]:
            row.pop("temp_expires",None)
        if "death_marker" in event:
            if not life["dead"] or event["death_marker"] != {
                "kind": "frozen_statue",
                "until": "thawed",
            }:
                raise Conflict("Unknown death consequence.")
            row["conditions"] = [*row["conditions"], "Frozen statue until thawed"]
        if life["incapacitated"]:
            row["conditions"] = [*row["conditions"], "Unconscious"]
        if life["prone"]:
            row["conditions"] = [*row["conditions"], "Prone"]
    ending = set(result["ended"])
    # An eligible roll spends its modifiers even on a miss.
    for event in result["events"]:
        ending.update(event.get("consumed", []))
    old = None
    if timed := result.get("timed"):
        if not payment or not targets or len(set(targets)) != len(targets):
            raise Conflict("Check timed targets and payment.")
        if saved.draft.effects is not None:
            old = saved.draft.effects.model_dump(mode="json")
        elif "sense" in timed:
            # Earlier readers restore an explicit prior state even for an
            # unfamiliar writer. Never refund while leaving a grant active.
            old = _empty_effects()
        _timed(data, "timed:" + str(attempt.cast), timed["name"], attempt.actor,
               targets, **({"sense": timed["sense"]} if "sense" in timed else {"speed": timed["speed"]}))
    for event in result["events"]:
        for link in event.get("remove_links", []):
            old = saved.draft.effects.model_dump(mode="json")
            state = data["effects"]
            effect = next(e for e in state["active"] if e["id"] == link)
            if len(effect["target_ids"]) == 1:
                ending.add(link)
                continue
            effect["target_ids"].remove(event["target"])
            if history := state.get("history"):
                for span in history["intervals"]:
                    if span["effect"] == link:
                        span["targets"] = list(effect["target_ids"])
                        archived = str(uuid4())
                        at = len(history["ticks"])
                        for kind in ("effect.applied", "effect.ended"):
                            history["ticks"].append(
                                dict(
                                    id=str(uuid4()),
                                    kind=kind,
                                    actor=effect["source_id"],
                                    number=data["round"],
                                )
                            )
                        history["intervals"].append(
                            dict(
                                span,
                                effect=archived,
                                targets=[event["target"]],
                                applied=at,
                                ended=at + 1,
                            )
                        )
                        for decision in history["decisions"]:
                            if (
                                decision["effect"] == link
                                and decision["actor"] == event["target"]
                            ):
                                decision["effect"] = archived
                        break
    # Mirror finishSummons inside the same operation, before recording undo.
    for key in prior:
        row = actors[key]
        card = row.get("companion_card")
        if (
            card
            and row["hp"] == 0
            and any(
                e["id"] == card["effect_id"] and key in e["summon_ids"]
                for e in data.get("effects", {}).get("active", [])
            )
        ):
            ending.add(card["effect_id"])
    if ending:
        state = data["effects"]
        old = saved.draft.effects.model_dump(mode="json")
        active = state["active"]
        if not ending.issubset({e["id"] for e in active}):
            raise Conflict("Effect changed")
        while children := {e["id"] for e in active if e["owner_id"] in ending} - ending:
            ending.update(children)
        state["active"] = [e for e in active if e["id"] not in ending]
        for e in active:
            if e["id"] not in ending:
                continue
            state["review_summons"] = list(
                dict.fromkeys(state["review_summons"] + e["summon_ids"])
            )
            if h := state.get("history"):
                interval = next(
                    (i for i in h["intervals"] if i["effect"] == e["id"]), None
                )
                if interval is None:
                    continue
                interval["ended"] = len(h["ticks"])
                h["ticks"].append(
                    {
                        "id": str(uuid4()),
                        "kind": "effect.ended",
                        "actor": e["source_id"],
                        "number": data["round"],
                    }
                )
    for event in result["events"]:
        if due := event.get("delayed"):
            if saved.draft.effects is not None:
                old = saved.draft.effects.model_dump(mode="json")
            _timed(
                data,
                "later:" + due["id"],
                event["effect_label"],
                due["source"],
                [due["target"]],
                delayed={**due, "turn_started": False},
                instructions=[
                    dict(
                        action="reminder",
                        timing="end",
                        whose="target",
                        dc=None,
                        ends_on_success=False,
                        amount=f"{due['count']}d{due['sides']}",
                        instruction=f"Resolve {due['damage_type']} damage",
                    )
                ],
            )
        if "timed_effect" in event:
            if saved.draft.effects is not None:
                old = saved.draft.effects.model_dump(mode="json")
            _activate(data, event, attempt.cast)
    if ground := result.get("ground"):
        if saved.draft.effects is not None:
            old = saved.draft.effects.model_dump(mode="json")
        _timed(
            data,
            "ground:" + str(attempt.cast),
            ground["label"],
            ground["source"],
            [],
            terrain={
                **ground["term"],
                "action": ground["action"],
                "program": ground["program"],
                "source_turn_started": False,
            },
        )
    for effect in result.get("equipment_effects", ()):
        old = saved.draft.effects.model_dump(mode="json") if saved.draft.effects else _empty_effects()
        _timed(data, effect["standard"]["kind"] + ":" + str(attempt.cast), caster=attempt.actor, **effect)
    for index, effect in enumerate(result.get("attack_effects", ())):
        old = saved.draft.effects.model_dump(mode="json") if saved.draft.effects else _empty_effects()
        suffix = f":{index}" if index else ""
        _timed(data, f"standard:{attempt.cast}{suffix}", caster=attempt.actor, **effect)
    if consequence := result.get("standard"):
        old = saved.draft.effects.model_dump(mode="json") if saved.draft.effects else _empty_effects()
        _timed(data, "standard:" + str(attempt.cast), caster=attempt.actor, **consequence)
    if terms := result.get("activations"):
        old = saved.draft.effects.model_dump(mode="json") if saved.draft.effects else _empty_effects()
        for term in terms:
            name = "Disengaged" if term["kind"] == "nonprovoking" else f"AC +{term['value']}"
            notes = ("Movement doesn't provoke opportunity attacks this turn."
                     if term["kind"] == "nonprovoking" else "Until the start of your next turn.")
            _timed(data, term["kind"] + ":" + str(attempt.cast), name,
                   attempt.actor, [attempt.actor], notes=notes, activation=term)
    if (grant := result.get("roll_effect")) and grant["targets"]:
        if not payment or not set(grant["targets"]) <= set(targets):
            raise Conflict("Check concentration recipients and payment.")
        old = saved.draft.effects.model_dump(mode="json") if saved.draft.effects else _empty_effects()
        _timed(data, "timed:" + str(attempt.cast), grant["name"], attempt.actor,
               grant["targets"], roll_grant=grant["roll_grant"], instructions=grant.get("instructions",[]))
    if (effect := result.get("condition_effect")) and effect["targets"]:
        if saved.draft.effects is not None:
            old = saved.draft.effects.model_dump(mode="json")
        _apply_condition(data, attempt.cast, effect)
    # (encounter, post-cast revision, cast UUID, original index) distinguishes
    # simultaneous recipients and multiple rays, even across a reused UUID.
    # An attack's worker "source" string identifies the roll, not its actor.
    impacts = []
    for index, event in enumerate(result["events"]):
        if "allocation" not in event:
            continue
        allocation = event["allocation"]
        taken = allocation.get("taken") if isinstance(allocation, dict) else None
        if type(taken) is not int or not 0 <= taken <= 2147483647:
            raise Conflict("Check damage before applying this cast.")
        if taken:
            if not (event["hit"] or event.get("miss_damage")) or event["target"] not in prior:
                raise Conflict("Check the damage recipient.")
            impacts.append({
                "index": index, "source": attempt.actor,
                "target": event["target"], "taken": taken,
            })
    data["last_cast"] = {
        "cast": str(attempt.cast),
        "revision": saved.revision + 1,
        "request": digest(attempt.model_dump(mode="json")),
        "receipt": result["receipt"],
        "artifact": result["artifact"],
        "consequences": result.get("consequences", []),
        "before": prior,
        "effects": old,
        "undone": False,
        "hits": sum(e["hit"] for e in result["events"]),
        "impacts": impacts,
        "damage": sum(row["taken"] for row in impacts),
    }
    draft = CombatEncounterDraft.model_validate(data)
    if payment:
        draft.last_cast.payment = payment
        paid_slots.replace(draft, payment)
    return draft


def undo(saved, cast, refund=None):
    data = saved.draft.model_dump(mode="json", by_alias=True)
    last = data.get("last_cast")
    if last and last.get("payment") and not refund:
        raise Conflict("Paid undo requires the slot-aware writer.")
    if (
        not last
        or last["cast"] != str(cast)
        or last["revision"] != saved.revision
        or last["undone"]
    ):
        raise Conflict("Only the most recent unchanged cast can be undone.")
    for row in data["entities"]:
        if row["id"] in last["before"]:
            row.pop("temp_expires",None)
            row.update(last["before"][row["id"]])
    if last["effects"] is not None:
        data["effects"] = last["effects"]
    elif any(
        (
            (item.get("speed") or item.get("prevention") or item.get("next_attack"))
            and item["id"] == "hit:" + str(cast)
        )
        or (item.get("delayed") and item["delayed"]["cast"] == str(cast))
        or (item.get("speed") and item["id"] == "timed:" + str(cast))
        or (item.get("terrain") and item["id"] == "ground:" + str(cast))
        or (item.get("condition") and item["id"] == "save:" + str(cast))
        for item in data.get("effects", {}).get("active", [])
    ):
        # A generated hit always snapshots an existing clock. Null means it created the first one.
        data.pop("effects")
    last.pop("consequences", None)
    last.pop("impacts", None)
    last.update(undone=True, revision=saved.revision + 1, before={}, effects=None)
    draft = CombatEncounterDraft.model_validate(data)
    for entry in draft.expenditures:
        if entry.event==str(cast):
            entry.voided=True
    if refund:
        paid_slots.replace(draft, refund)
    return draft


def save(conn, saved, draft, authorize):
    try:
        draft = CombatEncounterDraft.model_validate(
            draft.model_dump(mode="json", by_alias=True)
        )
    except ValueError as exc:
        raise Conflict(
            "Cannot save this cast. Check encounter size and state."
        ) from exc
    authorize()
    after = repo.cas_replace_draft(
        conn,
        encounter_id=saved.encounter_id,
        world_id=saved.world_id,
        expected_revision=saved.revision,
        draft=draft.model_dump(mode="json", by_alias=True),
        updated_at=datetime.now(UTC),
    )
    if not after:
        raise Conflict("Encounter changed. Reload before casting.")
    return {"status": "saved", "record": after.model_dump(mode="json", by_alias=True)}
