"""Offline attack input. Authority and resource checks stay with the host."""

from typing import Annotated

from pydantic import Field

from application_state.combat_encounters.types import CombatEncounterRecord
from scripts.combat_actor_snapshot import Key, Strict, digest
from scripts.combat_interactions import interaction_snapshot

Modifier = Annotated[int, Field(ge=-100, le=100)]
Tier = Annotated[int, Field(ge=1, le=20)]


class Grant(Strict):
    occurrence: Key
    action: Key
    source: Key
    level: Tier
    class_level: Tier
    ability: Key
    modifier: Modifier
    proficiency: Annotated[int, Field(ge=0, le=100)]
    printed_attack: Modifier | None
    printed_damage_bonus: Modifier | None
    # Reviewed feature -> selected action IDs. Opting in is a separate choice.
    selections: dict[Key, list[Key]]
    remaining: dict[Key, Annotated[int, Field(ge=0, le=100)]]
    turn_spends: Annotated[int, Field(ge=0)]


class AttackReview(Strict):
    snapshot: Key
    actor: Key
    origin: Key
    grant: Grant
    save_bonuses: dict[Key, dict[Key, Modifier]]


def attack_snapshot(record, facts, context, review):
    interaction = interaction_snapshot(record, facts, context)
    checked = AttackReview.model_validate(review)
    actors = interaction["base"]["actors"]
    if checked.snapshot != digest(interaction):
        raise ValueError("stale roster")
    actor = actors.get(checked.actor)
    if actor is None or actor["origin"] != checked.origin or actor["waiting"]:
        raise ValueError("invalid origin")
    grant = checked.grant
    if grant.class_level > grant.level or checked.save_bonuses.keys() - actors.keys():
        raise ValueError("foreign actor or invalid level")
    for feature, choices in grant.selections.items():
        if (
            feature not in actor["features"]
            or not choices
            or len(set(choices)) != len(choices)
        ):
            raise ValueError("invalid selection")
    saved = CombatEncounterRecord.model_validate(record)
    ac = {
        row.id: row.ac if type(row.ac) is int and row.ac >= 0 else None
        for row in saved.draft.entities
    }
    return {
        "schema": "combat_attacks_v1",
        "interaction": interaction,
        "ac": ac,
        "review": checked.model_dump(),
    }
