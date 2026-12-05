"""Prepared participation survives fresh scene combat initialization."""
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from application_state.combat_encounters.types import CombatEncounterDraft, CombatEncounterRecord
from application_state.play.session_encounters import _actors_without_starting_hp, initialize_draft


def test_fresh_scene_keeps_waiting_reinforcement_without_inheriting_defeat():
    source = CombatEncounterDraft.model_validate({
        "title": "Tower",
        "round": 3,
        "active_turn_entity_id": "noke",
        "entities": [
            {"id": "noke", "name": "Noke", "order": 1, "defeated": True},
            {"id": "wyrmling", "name": "Wyrmling", "order": 2, "hp": 5,
             "max_hp": 10, "waiting_to_enter": True},
        ],
    })
    draft, actor_ids, changes = initialize_draft(SimpleNamespace(draft=source), fresh_ids=True)
    assert draft.round == 1 and draft.active_turn_entity_id is None
    assert not draft.entities[0].defeated
    assert "waiting_to_enter" not in draft.entities[0].model_dump(mode="json")
    wyrmling = draft.entities[1]
    assert wyrmling.id == actor_ids["wyrmling"]
    assert wyrmling.waiting_to_enter and wyrmling.hp == 10
    assert changes[1]["waiting_to_enter"] is True
    assert "waiting_to_enter" not in changes[0]


def test_waiting_actor_cannot_hold_the_active_turn():
    with pytest.raises(ValidationError, match="waiting combatant cannot have the active turn"):
        CombatEncounterDraft.model_validate({
            "title": "Tower",
            "active_turn_entity_id": "wyrmling",
            "entities": [{"id": "wyrmling", "name": "Wyrmling", "order": 1, "waiting_to_enter": True}],
        })


def test_preparation_flags_only_unrecorded_starting_hp_in_the_legacy_roster():
    draft = CombatEncounterDraft.model_validate({
        "title": "Tower",
        "entities": [
            {"id": "noke", "name": "Noke", "order": 1, "max_hp": 55},
            {"id": "wolf", "name": "Wolf", "order": 2},
            {"id": "bear", "name": "Bear", "order": 3, "hp": 0},
        ],
    })
    record = CombatEncounterRecord.model_construct(draft=draft)
    assert _actors_without_starting_hp(record) == ["Wolf"]
    initialized, _, _ = initialize_draft(record)
    assert [actor.hp for actor in initialized.entities] == [55, None, 0]
    assert _actors_without_starting_hp(None) == []
