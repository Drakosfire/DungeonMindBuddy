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
