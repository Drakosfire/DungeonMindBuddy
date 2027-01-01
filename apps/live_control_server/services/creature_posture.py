"""Bind observed target facts and the installed source of a posture grant."""

from application_state.errors import ApplicationStateConflictError as Conflict
from . import standard_actions as standard


def active(draft, actor):
    terms = standard.terms(draft, actor, "prone")
    if not terms:
        return None
    if len(terms) != 1 or not terms[0].standard.origin_action:
        raise Conflict("Resolve the existing posture before this attack.")
    return terms[0].standard.origin_action


def installed_grant(data, key):
    profile = (
        data["programs"]
        .get(key, {})
        .get("ports", {})
        .get("offer", {})
        .get("profile", {})
    )
    grant = profile.get("on_hit", {}).get("grant", {})
    if grant.get("until") != "stand":
        raise Conflict("The posture source changed. Check the effect in Combat.")
    return grant


def bind(saved, dst, use, options, body, bounds):
    from . import creature_actions as creatures

    _, data = creatures.installed()
    # Initial actor facts are part of the first roll digest, including
    # when only a later option can grant a condition.
    rules = [p["on_hit"] for p in options.values() if "on_hit" in p]
    rule = rules[0] if rules else None
    if any(r != rule for r in rules):
        raise Conflict("Check the target requirements for these attacks.")
    if rule:
        field = rule["when"]["property"]
        label = rule["grant"]["label"]
        if dst.rule_actor:
            pin = creatures.verify_pin(saved, dst)
            base = data["subjects"][pin.definition]
            if use.property_value is not None or use.immune is not None:
                raise Conflict("Use the creature’s verified traits.")
            body.update(
                properties={field: base["properties"][field]},
                immunities={label: base["immunities"][label]},
            )
        else:
            if use.property_value not in rule["when"]["domain"] or use.immune is None:
                raise Conflict(f"Check {dst.name}’s {field} and immunity to {label}.")
            body.update(
                properties={field: use.property_value}, immunities={label: use.immune}
            )
    elif use.property_value is not None or use.immune is not None:
        raise Conflict("This attack needs no target traits.")
    # The service reports a representative distance only for a band whose
    # range and posture predicates are constant throughout that band.
    feet = bounds[-1 if use.long_range else 0]
    if source := active(saved.draft, dst.id):
        body["posture"] = source
        near = installed_grant(data, source)["near"]
        minimum = bounds[0] + 1 if use.long_range else 0
        if minimum <= near < feet:
            if use.close is None:
                raise Conflict(f"Is {dst.name} within {near} ft?")
            return near if use.close else feet
    elif rules:
        # A later use may see a provisional grant. Verify after assembling
        # the request. Single attacks have no prior use.
        return feet
    if use.close is not None:
        raise Conflict("Check the current reach and posture.")
    return feet


def bind_followups(release, facts, options, items, data):
    from . import attack_worker

    potential = {}
    for index, item in enumerate(items):
        target = item.target
        if "posture" in facts["actors"][target]:
            continue  # bind already verified the saved posture
        use = facts["uses"][index]
        profile = options[item.child]
        bounds = profile["distances"][item.mode]
        minimum = bounds[0] + 1 if item.long_range else 0
        feet = use["observed"]["feet"]
        if target in potential and any(
            minimum <= near < feet for near in potential[target]
        ):
            prefix = dict(facts, uses=facts["uses"][:index], finish=False)
            result = attack_worker.ask(
                dict(owned_attack=dict(release=release, query=prefix))
            )
            if result.get("status") != "continue" or len(result["strikes"]) != index:
                raise Conflict("Check the earlier attacks.")
            origin = next(
                (
                    s["after"]["posture"]
                    for s in result["strikes"]
                    if s["target"] == target and s.get("grant")
                ),
                None,
            )
            if origin:
                near = installed_grant(data, origin)["near"]
                if minimum <= near < feet:
                    if item.close is None:
                        raise Conflict(f"Is the target within {near} ft?")
                    use["observed"]["feet"] = near if item.close else feet
                    continue
        if item.close is not None:
            raise Conflict("Check the current reach and posture.")
        if rule := profile.get("on_hit"):
            potential.setdefault(target, set()).add(rule["grant"]["near"])


def consequence(data, action, strike):
    grant = installed_grant(data, action)
    if (
        grant != strike["grant"]
        or strike["after"].get("posture") != action
        or not strike.get("impact")
        or strike["after"]["actor"].get("dead")
    ):
        raise Conflict("The attack consequence changed. Reopen the attack.")
    return dict(
        name=grant["label"],
        targets=[strike["target"]],
        standard=dict(kind="prone", until="removed", origin_action=action),
        notes=f"Stand to end. Attacks within {grant['near']} ft have Advantage, others have Disadvantage.",
    )


def movement(saved, x):
    """Use the existing movement ledger without granting unrelated sheet actions."""
    from . import creature_actions as creatures, immediate

    row = immediate.member(saved.draft, x.actor)
    standard.require(
        not row.player_sheet
        and x.form in ("posture", "travel")
        and not (x.target or x.grant or x.triggered or x.opportunity or x.contribution)
        and x.facts.model_fields_set <= {"speed", "feet", "surcharge"}
        and active(saved.draft, x.actor),
        "Choose movement for a prone combatant.",
    )
    stats = {}
    if row.rule_actor:
        pin = creatures.verify_pin(saved, row)
        speed = creatures.installed()[1]["subjects"][pin.definition]["speed"]
        standard.require(x.facts.speed is None, "Use the creature’s verified speed.")
        stats["speed"] = str(speed)
    return standard.settle(saved, x, stats, [])
