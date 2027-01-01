"""GM-selected rule definitions. No label joins, submitted programs or inferred grants."""

from functools import cache
from hashlib import sha256
import json
from typing import Literal
from uuid import UUID

from application_state.combat_encounters.placement import Closed
from application_state.combat_encounters.rulesets import DND5E_MANUAL_V1
from application_state.combat_encounters.types import CombatEncounterRecord
from application_state.errors import (
    ApplicationStateConflictError as Conflict,
    ApplicationStateValidationError,
)
from application_state.unit_of_work import checked_unit_of_work
from pydantic import Field, StrictBool, StrictInt
from scripts.combat_actor_snapshot import digest
from . import action_economy, attack_worker, cast_commit, combat_equipment, combat_items
from .roll_cast import target_armor
from . import creature_posture as posture


class Roster(Closed):
    roster: Literal[True]


class Answer(Closed):
    request: str = Field(pattern="^[a-f0-9]{64}$")
    value: list[StrictInt] | Literal["average"]


Defense = Literal["normal", "resistance", "vulnerability", "immunity"]


class Use(Closed):
    property_value: str | None = Field(
        default=None, min_length=1, max_length=128, exclude_if=lambda v: v is None
    )
    immune: StrictBool | None = Field(default=None, exclude_if=lambda v: v is None)
    close: StrictBool | None = Field(default=None, exclude_if=lambda v: v is None)
    child: str | None = Field(
        default=None, min_length=1, max_length=128, exclude_if=lambda v: v is None
    )
    target: str = Field(min_length=1, max_length=128)
    mode: Literal["melee", "ranged"]
    long_range: StrictBool = False
    roll: Literal["normal", "advantage", "disadvantage"] = "normal"
    defense: Defense | dict[str, Defense]
    answers: list[Answer]


class Strike(Use):
    revision: int = Field(strict=True, gt=0)
    cast: UUID
    actor: str = Field(min_length=1, max_length=128)
    strike: str = Field(min_length=1, max_length=128)
    commit: Literal[True]
    # Keep existing single-attack request digests stable across upgrades.
    prior: list[Use] = Field(
        default_factory=list, max_length=6, exclude_if=lambda v: not v
    )
    finish: StrictBool = Field(default=False, exclude_if=lambda v: not v)

    @property
    def targets(self):
        return [u.target for u in self.prior] + [self.target]


def previous_actions(data):
    """An older pin can only select an exact, reproducible subset of this release."""
    history = {}
    for index, entry in enumerate(data.get("previous", [])):
        actions = set(entry["actions"])
        actors = {}
        for identity, card in data["actors"].items():
            subset = {k: v for k, v in card["actions"].items() if k in actions}
            if subset:
                actors[identity] = dict(card, actions=subset)
        prior = dict(
            schema=data["schema"],
            source=data["source"],
            graph=entry["graph"],
            actors=actors,
            programs={key: data["programs"][key] for key in actions},
        )
        if index:
            prior["previous"] = data["previous"][:index]
        # Earlier releases predate target evidence. Newer ones pin the
        # matching subset of subjects alongside their action grants.
        if digest(prior) != entry["release"]:
            prior["subjects"] = {k: data["subjects"][k] for k in actors}
        if digest(prior) != entry["release"] or entry["release"] in history:
            raise ValueError("Creature release changed")
        history[entry["release"]] = actions
    return history


@cache
def installed():
    try:
        raw = (attack_worker.BUNDLE / "owned_attacks.json").read_bytes()
        expected = (attack_worker.BUNDLE / "owned_attacks.sha256").read_text().strip()
        if sha256(raw).hexdigest() != expected:
            raise ValueError
        data = json.loads(raw)
        if data["schema"] != "owned-attacks/1":
            raise ValueError
        return expected, dict(data, history=previous_actions(data))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise Conflict("Creature rules unavailable. Keep tracking manually.") from exc


def profiles(data, actions, offer):
    """Resolve only installed, same-owner children, including unselected ones."""
    if "sequence" not in offer:
        return {None: offer["profile"]}
    seq = offer["sequence"]
    choices = seq.get("choices")
    if not 2 <= seq["count"] <= 7 or (choices is not None and len(choices) < 2):
        raise Conflict("Check the installed creature actions.")
    options = {}
    for child, pin in (choices or {seq["child"]: seq["sha256"]}).items():
        if child not in actions or actions[child]["sha256"] != pin:
            raise Conflict("Check the installed creature actions.")
        child_offer = data["programs"][child]["ports"]["offer"]
        if (
            child_offer.get("profile", {}).get("owner") != seq["owner"]
            or child_offer["cost"] != offer["cost"]
        ):
            raise Conflict("Check the installed creature actions.")
        options[child if choices else None] = child_offer["profile"]
    return options


def damage_kinds(options):
    return {
        part["kind"]
        for profile in options.values()
        for part in profile["damage"].get("components", [profile["damage"]])
    }


def menu():
    release, data = installed()
    actors = []
    for identity, card in data["actors"].items():
        actions = []
        combinations = []
        for key, info in card["actions"].items():
            offer = data["programs"][key]["ports"]["offer"]
            options = profiles(data, card["actions"], offer)
            seq = offer.get("sequence")
            if None not in options:
                # Older sheets can ignore these links and still use individual attacks.
                combinations.append(
                    dict(
                        key=key,
                        title=info["title"],
                        page=int(info["at"].split("@")[0]),
                        count=seq["count"],
                        options=list(options),
                        cost=offer["cost"],
                    )
                )
                continue
            terms = options[None]
            extra = (
                {}
                if not seq
                else dict(
                    repeat=dict(
                        count=seq["count"], title=card["actions"][seq["child"]]["title"]
                    )
                )
            )
            if rule := terms.get("on_hit"):
                extra["on_hit"] = rule
            actions.append(
                dict(
                    key=key,
                    title=info["title"],
                    page=int(info["at"].split("@")[0]),
                    cost=offer["cost"],
                    bonus=terms["bonus"],
                    damage=terms["damage"],
                    distances=terms["distances"],
                    **extra,
                )
            )
        actors.append(
            dict(
                definition=identity,
                title=card["title"],
                page=int(card["at"].split("@")[0]),
                ac=card["ac"],
                hp=card["hp"],
                actions=actions,
                subject=data["subjects"][identity],
                **(dict(combinations=combinations) if combinations else {}),
            )
        )
    return dict(
        status="roster",
        release=release,
        previous={k: sorted(v) for k, v in data["history"].items()},
        actors=sorted(actors, key=lambda a: a["title"]),
    )


def verify_pin(saved, row, *, adding=False):
    pin = row.rule_actor
    release, data = installed()
    if (
        not isinstance(saved, CombatEncounterRecord)
        or saved.ruleset != DND5E_MANUAL_V1
        or pin.definition not in data["actors"]
        or (
            pin.release != release
            and (
                adding
                or not data["history"]
                .get(pin.release, set())
                .intersection(data["actors"][pin.definition]["actions"])
            )
        )
    ):
        raise ApplicationStateValidationError(
            "Choose a creature from the current D&D 5e roster."
        )
    return pin


def observation(saved, src, dst, x, options, equipment):
    if not dst or src == dst:
        raise Conflict("Choose another saved combatant.")
    draft = saved.draft
    if x.child not in options:
        raise Conflict("Choose a listed attack for each use.")
    profile = options[x.child]
    damage = profile["damage"]
    parts = damage.get("components", [damage])
    if len(x.answers) > 1 + sum("dice" in part for part in parts):
        raise Conflict("Check the rolls for this attack.")
    # A target's initial state participates in every earlier prompt digest.
    # Bind all relevant types once, even when a later use changes attack.
    if "components" in damage or x.child:
        if not isinstance(x.defense, dict) or set(x.defense) != damage_kinds(options):
            raise Conflict("Check each damage type on this attack.")
        defenses = x.defense
    elif isinstance(x.defense, str):
        defenses = {damage["kind"]: x.defense}
    else:
        raise Conflict("Choose one defense for this attack.")
    bounds = profile["distances"].get(x.mode, [])
    if not bounds or x.long_range and len(bounds) != 2:
        raise Conflict("Choose a listed reach or range.")
    if type(dst.ac) is not int or dst.ac < 1:
        raise Conflict(f"Set {dst.name}’s AC first.")
    effects = draft.effects
    if effects and effects.pending:
        raise Conflict("Open Effects and resolve the pending check first.")
    for effect in effects.active if effects else []:
        if effect.standard and effect.standard.origin_action:
            continue
        if {src.id, dst.id}.intersection(
            [effect.source_id, effect.owner_id, *effect.target_ids, *effect.summon_ids]
        ):
            raise Conflict(
                f"{effect.name} may affect this attack. Resolve it at the table."
            )
    b = combat_items.actor(dst)
    b["ac"] = target_armor(saved, dst, equipment)
    for kind, defense in sorted(defenses.items()):
        if defense != "normal":
            b["state"]["defenses"].append(
                dict(source="review", kind=defense, damage_type=kind)
            )
    return b, dict(
        **(dict(child=x.child) if x.child else {}),
        target=x.target,
        observed=dict(
            mode=x.mode,
            feet=posture.bind(saved, dst, x, options, b, bounds),
            eligible=True,
            advantage=x.roll == "advantage",
            disadvantage=x.roll == "disadvantage",
        ),
        answers=[v.model_dump() for v in x.answers],
    )


def resolve(saved, x, equipment):
    draft = saved.draft
    actors = {r.id: r for r in draft.entities}
    src, dst = actors.get(x.actor), actors.get(x.target)
    if not src or not src.rule_actor or not dst or src == dst:
        raise Conflict("Choose a saved creature and another combatant.")
    pin = verify_pin(saved, src)
    release, data = installed()
    actions = data["actors"][pin.definition]["actions"]
    if x.strike not in actions or (
        pin.release != release and x.strike not in data["history"][pin.release]
    ):
        raise Conflict("Choose a listed attack on this creature.")
    offer = data["programs"][x.strike]["ports"]["offer"]
    options = profiles(data, actions, offer)
    count = offer.get("sequence", {}).get("count", 1)
    if len(x.prior) >= count or x.finish and len(x.prior) + 1 >= count:
        raise Conflict("Check the number of attacks remaining.")
    states = {}
    uses = []
    for item in [*x.prior, x]:
        state, use = observation(
            saved, src, actors.get(item.target), item, options, equipment
        )
        if states.setdefault(item.target, state) != state:
            raise Conflict(
                "Use the same defenses for this target throughout the action."
            )
        uses.append(use)
    a = combat_items.actor(src)
    if origin := posture.active(draft, src.id):
        a["posture"] = origin
    turn = action_economy.Turn(saved, src.id, {}, [], x.cast)
    if reason := turn.reason("ordinary"):
        raise Conflict(reason)
    receipts = turn.choices["ordinary"][0]["receipts"]
    cost = offer["cost"]
    if len(receipts) != 1 or cost != dict(
        pool=receipts[0]["pool"], amount=receipts[0]["units"]
    ):
        raise Conflict(
            "This attack needs a different payment. Resolve it at the table."
        )
    a.update(definition=pin.definition, version=saved.revision, can_act=True)
    # Only the active turn is quoted. The release and exact saved occurrence
    # participate in the prompt context, including retcons with the same cursor.
    effects = draft.effects
    n = (effects.cursor if effects else 0) + 1
    event = digest([str(saved.encounter_id), turn.windows, pin.release, str(x.cast)])
    left = turn.balances[cost["pool"]]["left"]
    facts = dict(
        action=x.strike,
        owner=x.actor,
        actors={x.actor: a, **states},
        grant=dict(
            actor=x.actor,
            action=x.strike,
            definition=pin.definition,
            version=a["version"],
            revision=saved.revision,
            eligible=True,
        ),
        revision=saved.revision,
        expected=saved.revision,
        event=event,
        turn=n,
        cursor=n,
        sources=[],
        ledger=dict(
            revision=saved.revision,
            turn=n,
            cursor=n,
            owner=x.actor,
            resolved=[],
            pools={x.actor: {cost["pool"]: left}},
        ),
    )
    if count > 1:
        facts.update(uses=uses, finish=x.finish)
        posture.bind_followups(release, facts, options, [*x.prior, x], data)
    else:
        if x.close is not None and "posture" not in states[x.target]:
            raise Conflict("Check the current reach and posture.")
        facts.update(uses[0])
    result = attack_worker.ask(dict(owned_attack=dict(release=release, query=facts)))
    if result.get("status") == "ask":
        return result
    continuing = result.get("status") == "continue"
    strikes = result.get("strikes", []) if count > 1 else [result.get("strike", {})]
    if len(strikes) != len(uses) or any(
        strike.get("actor") != x.actor
        or strike.get("target") != target
        or strike.get("child") != uses[index].get("child")
        or strike.get("event") != (digest([event, index]) if count > 1 else event)
        for index, (strike, target) in enumerate(zip(strikes, x.targets))
    ):
        raise Conflict("Attack changed. Reopen the creature and check your rolls.")
    if continuing and not x.finish and result.get("remaining") == count - len(uses) > 0:
        # Return a summary only. Every request replays from the saved revision.
        return dict(
            status="ask",
            request=digest(result),
            decision=dict(
                kind="next",
                remaining=result["remaining"],
                results=[
                    dict(
                        target=s["target"],
                        hit=bool(s.get("impact")),
                        hp=s.get("after", {}).get("state", {}).get("hp"),
                        **(
                            {"posture": s["after"]["posture"]}
                            if s.get("after", {}).get("posture")
                            else {}
                        ),
                    )
                    for s in strikes
                ],
            ),
        )
    if (
        result.get("status") != "settled"
        or (len(uses) < count and not x.finish)
        or result["debit"] != cost
        or result["ledger"]["pools"][x.actor][cost["pool"]] != left - cost["amount"]
    ):
        raise Conflict("Attack changed. Reopen the creature and check your rolls.")
    # A zero-damage hit must retain the last life state, not restore saved HP.
    current = actors.copy()
    outcomes = []
    for strike in strikes:
        target = strike["target"]
        outcome = combat_items.attack_event(strike, current[target])
        outcomes.append(outcome)
        if life := outcome.get("life"):
            current[target] = current[target].model_copy(
                update=dict(hp=life["hp"], temp_hp=life["temporary"])
            )
    receipt = dict(
        events=outcomes,
        cast=str(x.cast),
        artifact=pin.release,
        receipt=digest([result, outcomes if count > 1 else outcomes[0]]),
        ended=[],
    )
    grants = {}
    for strike in strikes:
        target = strike["target"]
        life = strike.get("impact", {}).get("life", {})
        if life.get("dead") or life.get("prone"):
            grants.pop(target, None)
            # The life transition owns its own row markers.
            receipt["ended"].extend(
                e.id
                for e in (draft.effects.active if draft.effects else [])
                if target in e.target_ids and e.standard and e.standard.origin_action
            )
        elif "grant" in strike:
            origin = strike.get("child") or offer.get("sequence", {}).get(
                "child", x.strike
            )
            if target in grants:
                raise Conflict("Check the repeated posture effect.")
            grants[target] = posture.consequence(data, origin, strike)
    if grants:
        receipt["attack_effects"] = list(grants.values())
    updated = cast_commit.change(saved, x, receipt)
    turn.commit(updated, "ordinary")
    return updated


def handle(scope, version, principal, encounter_id, x, authorize):
    from .combat_cast import _standard

    with checked_unit_of_work() as conn:
        saved = _standard(conn, scope.world_id, encounter_id)
        if isinstance(x, Roster):
            authorize()
            if saved.ruleset != DND5E_MANUAL_V1:
                raise Conflict("Use a D&D 5e encounter for the SRD roster.")
            return menu()
        last = saved.draft.last_cast
        if last and last.cast == x.cast:
            if (
                last.revision != saved.revision
                or last.undone
                or last.request != digest(x.model_dump(mode="json"))
            ):
                raise Conflict("Attack already handled. Reload Combat.")
            authorize()
            return dict(
                status="saved", record=saved.model_dump(mode="json", by_alias=True)
            )
        if saved.revision != x.revision:
            raise Conflict("Encounter changed. Reopen the attack.")
        equipment = combat_equipment.Contributions(
            scope, version, principal, saved, conn
        )
        result = resolve(saved, x, equipment)
        authorize()
        if isinstance(result, dict):
            return result
        equipment.before_save(conn)
        return cast_commit.save(conn, saved, result, authorize)
