import pytest
from application_state.combat_encounters.types import CombatEncounterDraft

def creature(name, order, controller=None, initiative="after"):
    row = dict(id=name, name=name, order=order)
    if controller:
        row["companion"] = dict(controller_id=controller, initiative=initiative)
    return row

def test_companions_roundtrip_without_changing_controller_shape():
    draft = CombatEncounterDraft(title="Test", entities=[
        creature("Mage", 1), creature("Fey", 2, "Mage"), creature("Sprite", 3, "Mage", "independent")
    ])
    assert "companion" not in draft.entities[0].model_dump()
    assert CombatEncounterDraft.model_validate_json(draft.model_dump_json(by_alias=True)) == draft

@pytest.mark.parametrize("owner", ["missing", "Sprite", "Fey"])
def test_companions_reject_orphans_self_and_nested_links(owner):
    with pytest.raises(ValueError, match="top-level controller"):
        CombatEncounterDraft(title="Test", entities=[
            creature("Mage", 1), creature("Fey", 2, "Mage"), creature("Sprite", 3, owner)
        ])
