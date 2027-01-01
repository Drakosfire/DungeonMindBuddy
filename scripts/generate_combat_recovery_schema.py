"""Generate client recovery shape checks from the two owning runtime contracts.

The client schema is render safety, not Save authority; APP/HTTP still validate
all semantic invariants and exact mechanics proofs. No provider IO occurs here.
"""
from pathlib import Path
import json
from application_state.combat_encounters.manual_encounters import AnyCombatRecord
from pydantic import TypeAdapter
from apps.live_control_server.integrations.dungeonmind_statblocks.models import ExactRevisionResourceV1


def build_schema():
    schema = TypeAdapter(AnyCombatRecord).json_schema(by_alias=True)
    # Recovery stores complete model_dump records, not input bodies with omitted
    # defaults. The renderer's APP DTO requires these fields to be present.
    for key, node in [("", schema), *schema['$defs'].items()]:
        if 'properties' in node:
            optional = {'deleted_mechanics', 'waiting_to_enter', 'player_sheet'}
            if key in {'CombatEntity', 'BeforeHit'}:
                optional.add('temp_expires')
            if key == 'OngoingEffect':
                optional.add('capability')
            if key in {'CombatEncounterRecord', 'ManualEncounterRecord'}:
                optional.add('placement')
            if key == 'PoolReceipt':
                optional.update({'spent_turn', 'unrecorded'})
            if key == 'CastReceipt':
                optional.update({'ability', 'payment', 'consequences', 'impacts', 'item_pc'})
            if key == 'CombatEntity':
                optional.update({'companion', 'companion_card', 'rule_actor'})
            if key in {'CombatEncounterDraft', 'ManualEncounterDraft'}:
                optional.add('effects')
            if key == 'CombatEncounterDraft':
                optional.update({'mechanical_changes', 'funding_history', 'pools', 'last_cast','expenditures'})
            if key == 'OngoingEffect':
                optional.update({'standard', 'activation', 'stages', 'roll_grant', 'sense', 'speed', 'condition', 'prevention', 'terrain', 'next_attack', 'delayed'})
            if key == 'RollGrant':
                optional.update(('retry', 'armor'))
            if key == 'Lifetime':
                optional.add('stop_after')
            if key == 'EncounterEffects':
                optional.update(('history','anchors','retcon'))
            if key == 'OngoingEffect':
                optional.update({'end_queued_for', 'round_queued'})
            if key == 'StandardTerm':
                optional.add('origin_action')
            node['required'] = [name for name in node['properties'] if name not in optional]
    resource = ExactRevisionResourceV1.model_json_schema(by_alias=True)
    assert not set(schema['$defs']) & set(resource['$defs'])
    schema['$defs'].update(resource.pop('$defs'))
    for name in ('CombatMechanicsSnapshot', 'AcceptedCombatMechanicsSnapshot', 'SavedCombatMechanicsSnapshot', 'ConversationVariantCombatSnapshot'):
        schema['$defs'][name]['properties']['resource'] = {'$ref': '#/$defs/ExactRevisionResourceV1'}
    schema['$defs']['ExactRevisionResourceV1'] = resource
    annotations = {'title', 'description', 'default', 'examples', 'discriminator'}
    def compact(value):
        if isinstance(value, list): return [compact(item) for item in value]
        if not isinstance(value, dict): return value
        return {key: ({name: compact(child) for name, child in item.items()}
                      if key in {'properties', '$defs'} else compact(item))
                for key, item in value.items() if key not in annotations}
    return compact(schema)


if __name__ == '__main__':
    path = Path(__file__).resolve().parents[1] / 'apps/live-control-ui/src/combat/combatRecoverySchema.json'
    path.write_text(json.dumps(build_schema(), ensure_ascii=False, separators=(',', ':')) + '\n')
