"""The lazy client recovery validator follows current owning contract shapes."""
import json
from pathlib import Path
from scripts.generate_combat_recovery_schema import build_schema


def test_generated_combat_recovery_schema_matches_owners():
    schema = build_schema()
    assert "retcon" not in schema["$defs"]["EncounterEffects"]["required"]
    path = Path(__file__).parents[1] / "apps/live-control-ui/src/combat/combatRecoverySchema.json"
    assert json.loads(path.read_text()) == schema
    for name in ("CombatEncounterRecord", "ManualEncounterRecord"):
        assert "placement" not in schema["$defs"][name]["required"]
    assert "title" in schema["$defs"]["CombatEncounterDraft"]["properties"]
    assert "mechanical_changes" not in schema["$defs"]["CombatEncounterDraft"]["required"]
    assert "pools" not in schema["$defs"]["CombatEncounterDraft"]["required"]
    assert "impacts" not in schema["$defs"]["CastReceipt"]["required"]
    assert "item_pc" in schema["$defs"]["CastReceipt"]["properties"]
    assert "item_pc" not in schema["$defs"]["CastReceipt"]["required"]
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
    assert "mechanical_changes" not in draft.model_dump(by_alias=True)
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


def test_seven_actor_receipt_reader_and_undo():
    from types import SimpleNamespace
    from uuid import uuid4

    import pytest
    from pydantic import ValidationError

    from application_state.combat_encounters.types import CombatEncounterDraft, CastReceipt
    from apps.live_control_server.services.cast_commit import undo

    pin = 'a' * 64
    cast = uuid4()
    before = {str(i): dict(hp=i, temp_hp=2, defeated=False, conditions=[]) for i in range(1, 8)}
    receipt = CastReceipt(cast=cast, revision=2, request=pin, receipt=pin, artifact=pin,
                          before=before, effects=None, undone=False, hits=0, damage=0)
    draft = CombatEncounterDraft(title="Recovery", last_cast=receipt, entities=[
        dict(id=k, name=k, hp=12, max_hp=12, order=int(k)) for k in before])
    saved = SimpleNamespace(revision=2, draft=CombatEncounterDraft.model_validate_json(
        draft.model_dump_json(by_alias=True)))
    restored = undo(saved, cast)
    assert [(r.hp, r.temp_hp) for r in restored.entities] == [(i, 2) for i in range(1, 8)]
    assert restored.last_cast.undone and not restored.last_cast.before
    with pytest.raises(ValidationError):
        CastReceipt.model_validate({**receipt.model_dump(), 'before': {**before, '8': before['1']}})


def test_consequence_recovery_and_undo_without_hp_change():
    from types import SimpleNamespace
    from uuid import uuid4

    import pytest
    from pydantic import ValidationError

    from application_state.combat_encounters.types import CombatEncounterDraft, CastReceipt
    from apps.live_control_server.services.cast_commit import undo

    pin = 'a' * 64
    cast = uuid4()
    data = {"cast":cast,"revision":2,"request":pin,"receipt":pin,"artifact":pin,
            "before":{},"effects":None,"undone":False,"hits":0,"damage":0}
    assert "consequences" not in CastReceipt(**data).model_dump()
    move = {"kind":"push_away","feet":10,"target":"a"}
    receipt = CastReceipt(**data, consequences=[move, {"kind":"audible","feet":300}])
    draft = CombatEncounterDraft(title="Recovery",last_cast=receipt,entities=[{"id":"a","name":"A","order":1}])
    copy = CombatEncounterDraft.model_validate_json(draft.model_dump_json(by_alias=True))
    assert copy.last_cast.consequences == receipt.consequences
    assert not undo(SimpleNamespace(revision=2,draft=copy),cast).last_cast.consequences
    for bad in [[move]*9,[{"kind":"push_away","feet":1}],[{**move,"feet":0}],[{**move,"kind":"audible"}]]:
        with pytest.raises(ValidationError):
            CastReceipt(**data,consequences=bad)


def test_timed_speed_roundtrip():
    import pytest
    from application_state.combat_encounters.effects import OngoingEffect

    data = dict(
        id="slow",
        name="Test",
        source_id="caster",
        target_ids=["target"],
        owner_id=None,
        concentration=False,
        notes="",
        rounds_left=None,
        summon_ids=[],
        instructions=[],
        speed=dict(
            action="opaque",
            kind="reduce_speed",
            feet=10,
            include_special=True,
            expires="source_next_start",
        ),
    )
    assert OngoingEffect.model_validate(data).model_dump() == data
    for change in (
        {"target_ids": []},
        {"rounds_left": 1},
        {"speed": dict(data["speed"], feet=0)},
    ):
        with pytest.raises(ValueError):
            OngoingEffect.model_validate({**data, **change})


def test_condition_save_recovery():
    import pytest
    from application_state.combat_encounters.effects import OngoingEffect

    term = dict(action="opaque", program="a"*64, name="Veil",
                until="end_caster_next_turn", source_turn_started=False)
    data = dict(id="cast", name="Spell", source_id="caster", target_ids=["a","b"],
                owner_id=None, concentration=False, notes="", rounds_left=None,
                summon_ids=[], instructions=[], condition=term)
    assert OngoingEffect.model_validate(data).model_dump() == data
    for change in ({"target_ids":[]}, {"rounds_left":1}, {"concentration":True},
                   {"condition":dict(term,program="bad")}, {"condition":dict(term,until="round")}):
        with pytest.raises(ValueError):
            OngoingEffect.model_validate({**data, **change})


def test_hit_prevention_recovery():
    import pytest
    from application_state.combat_encounters.effects import OngoingEffect

    term = dict(action="opaque", program="c"*64, kind="prevent", operation="regain_hp",
                expires="source_next_end", source_turn_started=True)
    data = dict(id="hit", name="Test", source_id="caster", target_ids=["a"],
                owner_id=None, concentration=False, notes="", rounds_left=None,
                summon_ids=[], instructions=[], prevention=term)
    other = dict(term, operation="opportunity_attack", expires="target_next_start")
    for valid in (data, dict(data, prevention=dict(other, source_turn_started=False))):
        assert OngoingEffect.model_validate(valid).model_dump() == valid
    for change in ({"target_ids":[]}, {"target_ids":["a","b"]}, {"rounds_left":1},
                   {"concentration":True}, {"prevention":other},
                   {"prevention":dict(term, operation="reaction")},
                   {"prevention":dict(term, expires="target_next_start")}):
        with pytest.raises(ValueError):
            OngoingEffect.model_validate({**data, **change})


def test_ground_clock_recovery():
    import pytest
    from application_state.combat_encounters.effects import OngoingEffect

    term = {"action":"opaque", "program":"c"*64, "terrain":"Difficult Terrain",
            "substrate":"ground_in_cylinder", "ends":"end_of_casters_next_turn",
            "extra_foot_per_foot":1, "source_turn_started":False}
    data = {"id":"ground","name":"Test","source_id":"caster","target_ids":[],
            "owner_id":None,"concentration":False,"notes":"","rounds_left":None,
            "summon_ids":[],"instructions":[],"terrain":term}
    assert OngoingEffect.model_validate(data).model_dump() == data
    for change in ({"target_ids":["a"]},{"rounds_left":1},{"concentration":True},
                   {"terrain":{**term,"ends":"end_of_turn"}}):
        with pytest.raises(ValueError):
            OngoingEffect.model_validate({**data, **change})


def test_next_roll_recovery():
    import pytest
    from application_state.combat_encounters.effects import OngoingEffect

    term = {"kind":"next_attack", "action":"opaque", "program":"c"*64, "turn_started":False,
            "role":"attacker", "mode":"disadvantage", "until":"end_of_recipients_next_turn"}
    data = {"id":"roll","name":"Test","source_id":"caster","target_ids":["a"],
            "owner_id":None,"concentration":False,"notes":"","rounds_left":None,
            "summon_ids":[],"instructions":[],"next_attack":term}
    assert OngoingEffect.model_validate(data).model_dump() == data
    for change in ({"target_ids":[]},{"target_ids":["a","b"]},{"rounds_left":1},
                   {"concentration":True},{"next_attack":{**term,"mode":"advantage"}},
                   {"next_attack":{**term,"until":"end_of_casters_next_turn"}}):
        with pytest.raises(ValueError):
            OngoingEffect.model_validate({**data, **change})


def test_delayed_recipient_clock():
    import pytest
    from application_state.combat_encounters.effects import OngoingEffect

    due = {"id":"a"*64, "action":"opaque", "cast":"x", "program":"b"*64,
           "slot":4, "source":"caster", "target":"a", "critical":False,
           "count":5, "sides":4, "damage_type":"Acid", "when":"end_target_next_turn",
           "turn_started":False}
    step = {"action":"reminder","timing":"end","whose":"target","ends_on_success":False,
            "dc":None,"instruction":"Later roll","amount":"5d4"}
    data = {"id":"later:"+due["id"],"name":"Test","source_id":"caster","target_ids":["a"],
            "owner_id":None,"concentration":False,"notes":"","rounds_left":None,
            "summon_ids":[],"instructions":[step],"delayed":due}
    assert OngoingEffect.model_validate(data).model_dump() == data
    for change in ({"target_ids":["a","b"]},{"source_id":"a"},{"concentration":True},
                   {"end_queued_for":"a"},{"instructions":[{**step,"action":"damage"}]},
                   {"delayed":{**due,"count":0}},{"delayed":{**due,"when":"start"}}):
        with pytest.raises(ValueError):
            OngoingEffect.model_validate({**data, **change})


def test_rules_creature_pin_is_optional_exclusive_and_round_trips():
    import pytest
    from application_state.combat_encounters.types import CombatEntity

    base = dict(id="pilot", order=1, name="Custom label")
    assert "rule_actor" not in CombatEntity(**base).model_dump()
    pin = dict(release="a" * 64, definition="pilot_1")
    actor = CombatEntity(**base, rule_actor=pin)
    assert CombatEntity.model_validate_json(actor.model_dump_json()) == actor
    for change in (
        dict(source="imported"), dict(statblock_path="custom"),
        dict(rule_actor=dict(pin, release="a")), dict(rule_actor=dict(pin, title="alias")),
        dict(rule_actor=dict(pin, definition=" ")),
    ):
        with pytest.raises(ValueError):
            CombatEntity(**{**base, "rule_actor": pin, **change})
