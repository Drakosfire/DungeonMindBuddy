"""Offline projection only. Input is a trusted saved encounter and separately reviewed facts."""

import hashlib
import json
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from application_state.combat_encounters.rulesets import ruleset_digest
from application_state.combat_encounters.types import CombatEncounterRecord

Key = Annotated[str, Field(min_length=1, max_length=256, pattern=r"^\S(?:.*\S)?$")]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Interaction(Strict):
    key: Key
    kind: Key
    damage_types: list[Key] = Field(min_length=1)
    qualifiers: list[Key] = Field(default_factory=list)
    bypasses: list[Key] = Field(default_factory=list)


class Review(Strict):
    defenses_complete: bool = False
    features_complete: bool = False
    features: list[Key] = Field(default_factory=list)
    adjustments: list[Interaction] = Field(default_factory=list)


class Binding(Strict):
    rule: Key
    choice: Key | None = None


class Facts(Strict):
    record_digest: Key
    ruleset: Key
    actors: dict[Key, Review]
    effects: dict[Key, Binding]


def digest(value):
    raw = json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def project(record, facts, *, resolving=None):
    """No queries, name matching, or writes. Bind the review to the exact record."""
    saved = CombatEncounterRecord.model_validate(record)
    review = Facts.model_validate(facts)
    if digest(record) != review.record_digest or saved.ruleset_digest != ruleset_digest(
        saved.ruleset
    ):
        raise ValueError("stale record or ruleset")
    actors = {}
    for entity in saved.draft.entities:
        row = review.actors.get(entity.id, Review())
        sheet = entity.player_sheet
        snapshot = entity.mechanics_snapshot
        if snapshot and sheet:
            raise ValueError("ambiguous mechanics")
        defenses = []
        origin = "encounter"
        if sheet:
            origin = "player:" + digest(sheet.model_dump(mode="json"))
        if (
            entity.world_identity
            and entity.world_identity.managed_world_id != saved.world_id
        ):
            raise ValueError("foreign identity")
        if snapshot:
            world = getattr(snapshot, "managed_world_id", None)
            if world is not None and world != saved.world_id:
                raise ValueError("foreign mechanics")
            origin = snapshot.snapshot_digest
            block = snapshot.resource["definition"].get("defenses", {})
            items = block.get("damage_interactions")
            if items is not None:
                if not isinstance(items, list):
                    raise TypeError("invalid damage interactions")
                for item in items:
                    if not isinstance(item, dict):
                        raise TypeError("invalid interaction")
                    defenses.append(
                        Interaction.model_validate(
                            {
                                k: v
                                for k, v in item.items()
                                if v is not None or k not in ("qualifiers", "bypasses")
                            }
                        )
                    )
        entries = []
        for source, items in ((origin, defenses), ("gm", row.adjustments)):
            if len({item.key for item in items}) != len(items):
                raise ValueError("duplicate defense key")
            entries.extend(dict(source=source, **item.model_dump()) for item in items)
        if len(set(row.features)) != len(row.features):
            raise ValueError("duplicate feature")
        actors[entity.id] = {
            "origin": origin,
            "features": row.features,
            "features_complete": row.features_complete,
            "defenses": entries,
            "defenses_complete": row.defenses_complete,
            "hp": entity.hp if type(entity.hp) is int and entity.hp >= 0 else None,
            "maximum": entity.max_hp
            if type(entity.max_hp) is int and entity.max_hp > 0
            else None,
            "temporary": entity.temp_hp,
            "waiting": entity.waiting_to_enter,
        }
    state = saved.draft.effects
    effects = {}
    if state:
        if state.cursor != state.processed or (state.pending and state.pending[0].id != resolving):
            raise ValueError("unsettled boundary")
        for effect in state.active:
            if effect.rounds_left == 0:
                raise ValueError("expired branch awaiting cleanup")
            binding = review.effects.get(effect.id)
            effects[effect.id] = {
                "source": effect.source_id,
                "targets": effect.target_ids,
                "concentration": effect.concentration,
                "rule": binding.rule if binding else None,
                "choice": binding.choice if binding else None,
            }
    if review.actors.keys() - actors.keys() or review.effects.keys() - effects.keys():
        raise ValueError("foreign actor or effect")
    return {
        "schema": "combat_actor_snapshot_v1",
        "world": saved.world_id,
        "encounter": str(saved.encounter_id),
        "revision": saved.revision,
        "record": review.record_digest,
        "review": digest(facts),
        "ruleset": review.ruleset,
        "tick": state.processed if state else 0,
        "actors": actors,
        "effects": effects,
    }
