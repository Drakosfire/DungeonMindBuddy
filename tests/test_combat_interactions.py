"""Capture real actor, lifetime and condition schemas for offline replay."""

import pytest

from scripts.combat_interactions import digest, interaction_snapshot
from tests.test_combat_actor_snapshot import active, record, review


def with_history(saved, beginnings):
    effects = saved["draft"]["effects"]
    ticks = []
    intervals = []
    for i, e in enumerate(effects["active"]):
        ticks.append(
            {
                "id": str(i),
                "kind": "effect.applied",
                "actor": e["source_id"],
                "number": 1,
            }
        )
        intervals.append(
            {
                "effect": e["id"],
                "source": e["source_id"],
                "name": e["name"],
                "targets": e["target_ids"],
                "applied": i,
                "began": beginnings.get(e["id"], i),
                "ended": None,
            }
        )
    effects["history"] = {
        "version": 1,
        "stream": "demo",
        "ticks": ticks,
        "intervals": intervals,
        "decisions": [],
    }


def context(saved, facts):
    return {
        "record_digest": digest(saved),
        "review_digest": digest(facts),
        "ranks": {},
        "conditions": {},
    }


def test_corrected_start_is_distinct_from_entry_order():
    saved = record(
        [{"id": "a"}, {"id": "b"}],
        [active("first", "a", ["b"]), active("late", "b", ["b"])],
    )
    with_history(saved, {"late": 0})
    facts = review(saved)
    extra = context(saved, facts)
    extra["ranks"]["late"] = {"potency": 2}
    result = interaction_snapshot(saved, facts, extra)
    assert result["spans"]["late"] == {
        "start": 0,
        "applied": 1,
        "cast_order": None,
        "potency": 2,
    }
    facts["ruleset"] = "changed"
    with pytest.raises(ValueError, match="stale"):
        interaction_snapshot(saved, facts, extra)


def test_legacy_time_unknown_and_conditions_qualified():
    saved = record([{"id": "a", "conditions": ["label"]}], [active("e", "a", ["a"])])
    facts = review(saved)
    extra = context(saved, facts)
    with pytest.raises(ValueError, match="unbound"):
        interaction_snapshot(saved, facts, extra)
    extra["conditions"]["a"] = ["condition-id"]
    result = interaction_snapshot(saved, facts, extra)
    assert result["spans"]["e"]["start"] is None
    assert result["conditions"]["a"] == ["condition-id"]
    extra["ranks"]["gone"] = {}
    with pytest.raises(ValueError, match="foreign"):
        interaction_snapshot(saved, facts, extra)
