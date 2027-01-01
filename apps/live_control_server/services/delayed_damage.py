"""Bind the worker's later rolls to the reviewed cast and ordered recipients."""

from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_actor_snapshot import digest


def checked(attempt, spec, targets, receipts, critical=False):
    term = spec.get("save", spec).get("delayed")
    if not isinstance(receipts, list) or len(receipts) != len(targets):
        raise Conflict("Check later damage recipients.")
    out = {}
    for target, due in zip(targets, receipts, strict=True):
        cast = str(attempt.cast)
        program = digest(term)
        key = digest(
            [
                cast,
                attempt.actor,
                target,
                spec["action"],
                attempt.slot,
                program,
                critical,
            ]
        )
        if not term:
            raise Conflict("Unexpected later damage.")
        growth = term["growth"]
        count = term["base"]
        if growth["basis"] == "slot":
            count += (attempt.slot - growth["base"]) * growth["increment"]
        if (
            not isinstance(due, dict)
            or type(due.get("count")) is not int
            or due["count"] != count
            or due.get("id") != key
            or due.get("program") != program
            or (
                due.get("cast"),
                due.get("source"),
                due.get("target"),
                due.get("action"),
                due.get("slot"),
                due.get("critical"),
                due.get("when"),
                due.get("damage_type"),
                due.get("sides"),
            )
            != (
                cast,
                attempt.actor,
                target,
                spec["action"],
                attempt.slot,
                critical,
                term["when"],
                term["damage_type"],
                term["sides"],
            )
        ):
            raise Conflict("Check later damage identity.")
        out[target] = due
    return out


def settle(saved, request, *, equipment=None):
    """Only propose a result. The existing effect edit owns Undo, CAS and turn advance."""
    from .combat_equipment import roll_modifier
    from scripts.combat_attacks import interaction_snapshot

    from . import attack_worker

    state = saved.draft.effects
    if (
        not state
        or request.revision != saved.revision
        or state.cursor != state.processed
    ):
        raise Conflict("Refresh the current turn.")
    prompt = next((p for p in state.pending if p.id == request.settle), None)
    if (
        not prompt
        or prompt != state.pending[0]
        or prompt.instruction_index != 0
        or prompt.actor_id != saved.draft.active_turn_entity_id
    ):
        raise Conflict("Check the pending roll.")
    target = prompt.actor_id
    parent=next((e for e in state.active if e.id==prompt.effect_id),None)
    if parent and parent.roll_grant and parent.roll_grant.retry:
        from .roll_cast import retry_save

        return retry_save(saved, request, parent, prompt, equipment=equipment)
    due = next((e.delayed for e in state.active if e.id == prompt.effect_id), None)
    if not due or not due.turn_started or due.target != target:
        raise Conflict("No later damage due here.")
    if any(
        target in e.target_ids and e.stages and e.stages.ends_on_damage
        for e in state.active
    ):
        raise Conflict("Resolve damage to this staged effect manually.")
    row = next(e for e in saved.draft.entities if e.id == target)
    if row.defeated or not row.hp or row.conditions:
        raise Conflict("Check conditions and prior life at the table.")
    record = saved.model_dump(mode="json", by_alias=True)
    actor = {"features_complete": True, "defenses_complete": True}
    if request.defense != "normal":
        actor["adjustments"] = [
            {
                "key": "adjudicated",
                "kind": request.defense,
                "damage_types": [due.damage_type],
            }
        ]
    facts = {
        "record_digest": digest(record),
        "ruleset": "srd-5.2.1",
        "actors": {target: actor},
        "effects": {e.id: {"rule": "reviewed:maintenance-only"} for e in state.active},
    }
    context = {
        "record_digest": digest(record),
        "review_digest": digest(facts),
        "ranks": {},
        "conditions": {
            r.id: ["unknown"] * len(r.conditions) for r in saved.draft.entities
        },
    }
    try:
        snapshot = interaction_snapshot(record, facts, context, resolving=prompt.id)
    except ValueError as exc:
        raise Conflict("Check current effects before resolving.") from exc
    for effect in snapshot["base"]["effects"].values():
        effect["targets"] = []
    payload = dict(
        snapshot=snapshot,
        expected=digest(snapshot),
        due=due.model_dump(mode="json", exclude={"turn_started"}),
        actor={"scope": request.scope},
        ledger=[],
        answers=request.answers,
        save_bonuses={
            target: {
                "constitution": roll_modifier(
                    equipment, target, "saving_throw", request.save
                )
            }
        }
        if request.save is not None
        else {},
    )
    result = attack_worker.ask({"settle_damage": payload})
    if result.get("status") == "ask":
        return result
    focus = {e.id for e in state.active if e.concentration and e.source_id == target}
    if (
        result.get("status") != "proposal"
        or result.get("settled") != due.id
        or result.get("snapshot") != payload["expected"]
        or result["event"]["target"] != target
        or not set(result["ended"]) <= focus
    ):
        raise Conflict("Check the current defenses, roll and concentration.")
    return dict(status="proposal", life=result["event"]["life"], ended=result["ended"])
