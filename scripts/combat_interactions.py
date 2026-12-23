"""Read-only extension of the frozen actor projection. No spell vocabulary."""

from typing import Annotated

from pydantic import Field

from application_state.combat_encounters.types import CombatEncounterRecord
from scripts.combat_actor_snapshot import Key, Strict, digest, project

Ordinal = Annotated[int, Field(ge=0, le=2147483647)]


class Rank(Strict):
    potency: Ordinal | None = None
    cast_order: Ordinal | None = None


class Context(Strict):
    record_digest: Key
    review_digest: Key
    ranks: dict[Key, Rank]
    # Explicitly reviewed IDs in the same order as the saved condition labels.
    conditions: dict[Key, list[Key]]


def interaction_snapshot(record, facts, context, *, resolving=None):
    base = project(record, facts, resolving=resolving)
    review = Context.model_validate(context)
    if review.record_digest != base["record"] or review.review_digest != base["review"]:
        raise ValueError("stale composition context")
    saved = CombatEncounterRecord.model_validate(record)
    effects = saved.draft.effects
    history = effects.history if effects else None
    intervals = (
        {v.effect: v for v in history.intervals if v.ended is None} if history else {}
    )
    if (
        review.ranks.keys() - base["effects"].keys()
        or review.conditions.keys() - base["actors"].keys()
    ):
        raise ValueError("foreign composition source")
    conditions = {}
    for actor in saved.draft.entities:
        ids = review.conditions.get(actor.id, [])
        if len(ids) != len(actor.conditions):
            raise ValueError("unbound condition")
        conditions[actor.id] = ids
    spans = {}
    for key in base["effects"]:
        interval = intervals.get(key)
        rank = review.ranks.get(key, Rank())
        spans[key] = {
            "start": interval.began if interval else None,
            "applied": interval.applied if interval else None,
            **rank.model_dump(),
        }
    return {
        "schema": "combat_interactions_v1",
        "base": base,
        "spans": spans,
        "stream": history.stream if history else None,
        "conditions": conditions,
        "context": digest(context),
    }
