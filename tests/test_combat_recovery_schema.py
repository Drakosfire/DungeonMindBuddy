"""The lazy client recovery validator follows current owning contract shapes."""
import json
from pathlib import Path
from scripts.generate_combat_recovery_schema import build_schema


def test_generated_combat_recovery_schema_matches_owners():
    schema = build_schema()
    path = Path(__file__).parents[1] / "apps/live-control-ui/src/combat/combatRecoverySchema.json"
    assert json.loads(path.read_text()) == schema
    assert "title" in schema["$defs"]["CombatEncounterDraft"]["properties"]
    assert "pools" not in schema["$defs"]["CombatEncounterDraft"]["required"]
    assert "conditions" in schema["$defs"]["CombatEntity"]["required"]
    assert schema["$defs"]["CombatMechanicsSnapshot"]["properties"]["resource"] == {"$ref": "#/$defs/ExactRevisionResourceV1"}


def test_local_companion_reference_survives_draft_round_trip():
    from application_state.combat_encounters.types import CombatEncounterDraft

    card = dict(kind="Helper", source="Book", definition="a"*64, version="b"*64,
                effect_id="origin", lines=[dict(label="Move", text="Fly")])
    draft = CombatEncounterDraft.model_validate(dict(title="Round trip", entities=[
        dict(id="p", order=1, name="Pilot"),
        dict(id="c", order=2, name="Drone", companion_card=card,
             companion=dict(controller_id="p", initiative="after"))]))
    restored = CombatEncounterDraft.model_validate_json(draft.model_dump_json(by_alias=True))
    assert restored.entities[1].companion_card.model_dump() == card
    assert "companion_card" not in restored.entities[0].model_dump()


def test_recipient_save_scope_preserves_legacy_boolean_values():
    import pytest
    from application_state.combat_encounters.effects import EffectInstruction

    fields = dict(action="save", timing="end", whose="target", instruction="Resist", amount="", dc=12)
    for scope in (True, False, "recipient"):
        step = EffectInstruction(**fields, ends_on_success=scope)
        assert json.loads(step.model_dump_json())["ends_on_success"] == scope
    with pytest.raises(ValueError):
        EffectInstruction(**fields, ends_on_success="unknown")
    with pytest.raises(ValueError):
        EffectInstruction(**{**fields, "action": "damage"}, ends_on_success="recipient")


def test_legacy_and_paid_cast_receipts():
    from application_state.combat_encounters.types import CastReceipt
    pin = "a"*64
    old = dict(cast="01234567-1234-1234-1234-123456789abc", revision=2, request=pin,
               receipt=pin, artifact=pin, before={}, effects=None, undone=False, hits=0, damage=0)
    assert CastReceipt(**old).model_dump(mode="json") == old
    paid = dict(old, payment=dict(native="world", pc="pc", actor="actor", pool="slot:2",
                reading=pin, sequence=1, starting=1, remaining=0, operation="cast", spent_turn=pin))
    assert CastReceipt(**paid).model_dump(mode="json") == paid
    schema = build_schema()["$defs"]
    assert "payment" not in schema["CastReceipt"]["required"]
    assert "spent_turn" not in schema["PoolReceipt"]["required"]
