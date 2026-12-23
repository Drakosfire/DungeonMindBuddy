"""Bind removable condition instances to server-owned recipients."""

from application_state.errors import ApplicationStateConflictError as Conflict
from scripts.combat_attacks import digest
from . import attack_worker


def resolve(saved, attempt, spec, grant, rows, policies, prohibited):
    state = saved.draft.effects
    active = state.active if state else []
    if (
        (state and state.pending)
        or attempt.reviewed
        or attempt.roll_mode
        or attempt.answers
    ):
        raise Conflict("Resolve pending decisions before removing conditions.")
    blocked = set()
    timed = {}
    parents = {effect.owner_id for effect in active if effect.owner_id}
    for effect in active:
        if effect.sense or (effect.speed and effect.speed.kind == "increase_speed"):
            continue
        if effect.prevention or effect.terrain or effect.next_attack or effect.delayed:
            continue
        term = effect.condition
        if not term or effect.id in parents:
            blocked.update([effect.source_id, *effect.target_ids, *effect.summon_ids])
            continue
        policy = policies.get((term.program, term.action))
        if not policy or term.name != policy["name"] or term.until != policy["until"]:
            blocked.update(effect.target_ids)
            continue
        for target in effect.target_ids:
            timed.setdefault(target, []).append((effect.id, term.name))
    candidates = {}
    for k, row in rows.items():
        if (
            k in blocked
            or row.waiting_to_enter
            or row.defeated
            or row.companion_card
            or type(row.hp) is not int
            or type(row.max_hp) is not int
            or not 0 < row.hp <= row.max_hp <= 999999
        ):
            continue
        candidates[k] = dict(
            hp=row.hp,
            regain_hp_blocked=k in prohibited,
            maximum=row.max_hp,
            temporary=row.temp_hp,
            conditions=[*row.conditions, *(name for _, name in timed.get(k, []))],
        )
    actor = candidates.get(attempt.actor)
    if actor is None or actor["conditions"]:
        raise Conflict("Resolve caster conditions and active effects manually.")
    payload = dict(
        **grant,
        caps=spec["caps"],
        slot=attempt.slot,
        actor=attempt.actor,
        cast=str(attempt.cast),
        revision=saved.revision,
        candidates=candidates,
    )
    quote = attack_worker.ask({"save_quote": payload})
    if (
        not attempt.targets
        and quote.get("status") in ("ask", "hold")
        and attempt.slot is None
    ):
        return quote
    if (
        quote.get("status") != "quoted"
        or quote["program"] != spec["program"]
        or quote.get("removal") != spec["removal"]
    ):
        raise Conflict("Reopen the spell and check the current slot.")
    options = quote["options"]
    if any(option["restored"] for key, option in options.items() if key in prohibited):
        raise Conflict("HP cannot be regained.")
    if not attempt.targets:
        return dict(
            status="ask",
            request="recipient",
            decision=dict(
                kind="targets",
                healing=True,
                count=1,
                eligible=list(options),
                matches=options,
                blocked_hp=sorted(prohibited),
                **{
                    k: quote[k]
                    for k in (
                        "range",
                        "components",
                        "casting_time",
                        "visible",
                        "amount",
                        "removal",
                    )
                },
            ),
        )
    if (
        len(attempt.targets) != 1
        or attempt.targets[0] not in options
        or not attempt.requirements_checked
    ):
        raise Conflict("Choose one eligible recipient and check casting requirements.")
    key = attempt.targets[0]
    ruling = attempt.rulings[key]
    if (
        ruling.modifier is not None
        or ruling.save is not None
        or ruling.advantage
        or ruling.disadvantage
        or ruling.defense != "normal"
    ):
        raise Conflict("Resolve modified recovery manually.")
    payload.update(target=key, confirmed=True)
    if ruling.remove is not None:
        payload["choice"] = ruling.remove
    result = attack_worker.ask({"save_quote": payload})
    if (
        result.get("status") != "proposal"
        or result.get("program") != spec["program"]
        or result.get("target") != key
        or result.get("temporary") != rows[key].temp_hp
        or result.get("restored") != options[key]["restored"]
        or result.get("hp") != rows[key].hp + options[key]["restored"]
    ):
        raise Conflict("Check the current condition choice.")
    choices = options[key]["choices"]
    expected = choices
    if quote["removal"]["mode"] == "one":
        if ruling.remove not in choices:
            raise Conflict("Check the current condition choice.")
        expected = [ruling.remove]
    if result.get("removed") != expected:
        raise Conflict("Condition removals changed.")
    removed = {name.casefold() for name in result["removed"]}
    labels = [v for v in rows[key].conditions if v.casefold() in removed]
    links = [i for i, n in timed.get(key, []) if n.casefold() in removed]
    if len(labels) + len(links) != len(removed):
        raise Conflict("Ambiguous condition source.")
    return dict(
        status="proposal",
        cast=str(attempt.cast),
        artifact=spec["program"],
        receipt=digest(result),
        payment=result["payment"],
        ended=[],
        events=[
            dict(
                target=key,
                hit=False,
                hp=result["hp"],
                restored=result["restored"],
                remove_labels=labels,
                remove_links=links,
            )
        ],
    )
