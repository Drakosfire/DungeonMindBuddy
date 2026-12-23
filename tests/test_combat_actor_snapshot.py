"""Synthetic record factory shared with the offline H4 controls."""

import hashlib
import json

import pytest

from application_state.combat_encounters.rulesets import (
    GENERIC_MANUAL_V1,
    ruleset_digest,
)
from application_state.combat_encounters.types import SavedCombatMechanicsSnapshot
from scripts.combat_actor_snapshot import digest, project

UID = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"


def mechanics(items):
    definition = {"defenses": {"damage_interactions": items}}
    text = json.dumps(definition)
    checksum = "sha256:" + hashlib.sha256(text.encode()).hexdigest()
    info = {
        "statblock_id": "sb_actor",
        "revision_id": "rev_actor",
        "definition_digest": checksum,
        "contract": "dungeonmind.dungeonbuddy-statblocks",
        "contract_version": "1.0.0",
    }
    data = {
        "origin": "buddy_saved_mechanics_override_v1",
        "managed_world_id": "test",
        "draft_id": UID,
        "origin_acceptance_operation_id": "fixture",
        "revision_operation_id": None,
        "locator": dict(provider="dungeonmind", **info),
        "resource": dict(
            **info,
            canonical_definition=text,
            definition=definition,
            validation_receipt={"definition_digest": checksum},
        ),
    }
    return dict(
        **data, snapshot_digest=SavedCombatMechanicsSnapshot.digest_payload(data)
    )


def record(entities, active=(), revision=1):
    roster = [dict(name="Identical", order=i + 1, **e) for i, e in enumerate(entities)]
    return {
        "world_id": "test",
        "encounter_id": UID,
        "revision": revision,
        "ruleset": GENERIC_MANUAL_V1.model_dump(mode="json", by_alias=True),
        "ruleset_digest": ruleset_digest(GENERIC_MANUAL_V1),
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
        "draft": {
            "title": "Offline",
            "entities": roster,
            "effects": {
                "active": list(active),
                "pending": [],
                "recent": [],
                "review_summons": [],
                "cursor": 2,
                "processed": 2,
            },
        },
    }


def active(key, source, targets):
    return {
        "id": key,
        "name": "Unknown",
        "source_id": source,
        "target_ids": targets,
        "summon_ids": [],
        "owner_id": None,
        "concentration": True,
        "notes": "",
        "rounds_left": None,
        "instructions": [],
    }


def review(saved):
    return {
        "ruleset": "example",
        "record_digest": digest(saved),
        "actors": {},
        "effects": {},
    }


def test_no_name_inference_or_leak():
    saved = record(
        [
            {
                "id": "one",
                "hp": "unknown",
                "notes": "private",
                "conditions": ["immune"],
            },
            {"id": "two"},
        ],
        [active("e", "one", ["two"])],
    )
    value = project(saved, review(saved))
    assert value["actors"]["one"]["hp"] is None
    assert value["actors"]["one"]["defenses_complete"] is False
    assert value["effects"]["e"]["rule"] is None
    assert value["effects"]["e"]["source"] == "one"
    assert value["effects"]["e"]["targets"] == ["two"]
    assert "private" not in json.dumps(value) and "immune" not in json.dumps(value)


def test_snapshot_integrity():
    source = mechanics(
        [
            {
                "key": "d",
                "kind": "resistance",
                "damage_types": ["x"],
                "qualifiers": ["q"],
                "bypasses": ["b"],
            }
        ]
    )
    saved = record([{"id": "a", "mechanics_snapshot": source}])
    row = project(saved, review(saved))["actors"]["a"]
    assert row["defenses"][0]["source"] == source["snapshot_digest"]
    assert row["defenses"][0]["qualifiers"] == ["q"]
    assert row["defenses"][0]["bypasses"] == ["b"]
    source["resource"]["definition"]["defenses"].clear()
    with pytest.raises(ValueError):
        project(saved, review(saved))


def test_stale_binding_and_sheet():
    saved = record(
        [
            {
                "id": "one",
                "player_sheet": {
                    "initiative_bonus": None,
                    "native_world_id": "native",
                    "pc_id": "p",
                    "revision": 1,
                    "operation_id": UID,
                },
            }
        ]
    )
    facts = review(saved)
    first = project(saved, facts)["actors"]["one"]["origin"]
    saved["draft"]["entities"][0]["player_sheet"]["revision"] = 2
    with pytest.raises(ValueError):
        project(saved, facts)
    assert project(saved, review(saved))["actors"]["one"]["origin"] != first
    facts = review(saved)
    facts["effects"]["missing"] = {"rule": "unknown"}
    with pytest.raises(ValueError):
        project(saved, facts)


def test_unsettled():
    saved = record([{"id": "a"}])
    saved["draft"]["effects"]["cursor"] = 1
    with pytest.raises(ValueError):
        project(saved, review(saved))


def test_expired_branch():
    parent = active("parent", "a", ["b"])
    parent["rounds_left"] = 0
    child = active("child", "b", ["a"])
    child["owner_id"] = "parent"
    saved = record([{"id": "a"}, {"id": "b"}], [parent, child])
    with pytest.raises(ValueError, match="expired"):
        project(saved, review(saved))


@pytest.mark.parametrize(
    "items",
    [
        None,
        [
            {
                "key": "d",
                "kind": "resistance",
                "damage_types": ["x"],
                "qualifiers": None,
                "bypasses": None,
            }
        ],
    ],
)
def test_nullable_fields(items):
    saved = record([{"id": "a", "mechanics_snapshot": mechanics(items)}])
    row = project(saved, review(saved))["actors"]["a"]
    assert not row["defenses_complete"]
    if items is None:
        assert row["defenses"] == []
    else:
        assert row["defenses"][0]["qualifiers"] == row["defenses"][0]["bypasses"] == []
