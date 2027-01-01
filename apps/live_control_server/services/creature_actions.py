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


class Roster(Closed):
    roster: Literal[True]


class Answer(Closed):
    request: str = Field(pattern="^[a-f0-9]{64}$")
    value: list[StrictInt] | Literal["average"]


Defense = Literal["normal", "resistance", "vulnerability", "immunity"]


class Strike(Closed):
    revision: int = Field(strict=True, gt=0)
    cast: UUID
    actor: str = Field(min_length=1, max_length=128)
    target: str = Field(min_length=1, max_length=128)
    strike: str = Field(min_length=1, max_length=128)
    mode: Literal["melee", "ranged"]
    long_range: StrictBool = False
    roll: Literal["normal", "advantage", "disadvantage"] = "normal"
    defense: Defense | dict[str, Defense]
    commit: Literal[True]
    answers: list[Answer]

    @property
    def targets(self):
        return [self.target]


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


def menu():
    release, data = installed()
    actors = []
    for identity, card in data["actors"].items():
        actions = []
        for key, info in card["actions"].items():
            offer = data["programs"][key]["ports"]["offer"]
            terms = offer["profile"]
            actions.append(
                dict(
                    key=key,
                    title=info["title"],
                    page=int(info["at"].split("@")[0]),
                    cost=offer["cost"],
                    bonus=terms["bonus"],
                    damage=terms["damage"],
                    distances=terms["distances"],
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
    profile = offer["profile"]
    damage = profile["damage"]
    parts = damage.get("components", [damage])
    if len(x.answers) > 1 + sum("dice" in part for part in parts):
        raise Conflict("Check the rolls for this attack.")
    if "components" in damage:
        if not isinstance(x.defense, dict) or set(x.defense) != {
            p["kind"] for p in parts
        }:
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
        if {src.id, dst.id}.intersection(
            [effect.source_id, effect.owner_id, *effect.target_ids, *effect.summon_ids]
        ):
            raise Conflict(
                f"{effect.name} may affect this attack. Resolve it at the table."
            )
    a = combat_items.actor(src)
    b = combat_items.actor(dst)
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
    b["ac"] = target_armor(saved, dst, equipment)
    for kind, defense in sorted(defenses.items()):
        if defense != "normal":
            b["state"]["defenses"].append(
                dict(source="review", kind=defense, damage_type=kind)
            )
    # Only the active turn is quoted. The release and exact saved occurrence
    # participate in the prompt context, including retcons with the same cursor.
    n = (effects.cursor if effects else 0) + 1
    event = digest([str(saved.encounter_id), turn.windows, pin.release, str(x.cast)])
    left = turn.balances[cost["pool"]]["left"]
    facts = dict(
        action=x.strike,
        owner=x.actor,
        target=x.target,
        actors={x.actor: a, x.target: b},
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
        observed=dict(
            mode=x.mode,
            feet=bounds[-1 if x.long_range else 0],
            eligible=True,
            advantage=x.roll == "advantage",
            disadvantage=x.roll == "disadvantage",
        ),
        answers=[v.model_dump() for v in x.answers],
    )
    result = attack_worker.ask(dict(owned_attack=dict(release=release, query=facts)))
    if result.get("status") == "ask":
        return result
    if (
        result.get("status") != "settled"
        or result["debit"] != cost
        or result["ledger"]["pools"][x.actor][cost["pool"]] != left - cost["amount"]
        or result["strike"]["actor"] != x.actor
        or result["strike"]["target"] != x.target
        or result["strike"]["event"] != event
    ):
        raise Conflict("Attack changed. Reopen the creature and check your rolls.")
    outcome = combat_items.attack_event(result["strike"], dst)
    receipt = dict(
        events=[outcome],
        cast=str(x.cast),
        artifact=pin.release,
        receipt=digest([result, outcome]),
        ended=[],
    )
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
