import type {EncounterEffects} from './ongoingEffects';
import type { StatblockRevisionResourceV1 } from '../contracts/dungeonbuddy-statblocks-v1/client';
import type { WorldMechanicsAssociation, WorldMechanicsTarget } from '../api/worldMechanicsTypes';
export interface CombatMechanicsSelection {
  association_id: string; association_version: number; target: CombatWorldIdentity;
}
export interface AssociatedCombatMechanicsSnapshot extends CombatMechanicsSelection {
  locator: WorldMechanicsAssociation['proof']['locator'];
  resource: StatblockRevisionResourceV1; snapshot_digest: string;
}

export interface AcceptedCombatMechanicsSelection { draft_id: string; draft_version: number; }
export interface AcceptedCombatMechanicsSnapshot extends AcceptedCombatMechanicsSelection {
  origin: 'world_accepted_mechanics_v1'; managed_world_id: string;
  acceptance_operation_id: string; acceptance_request_digest: string;
  accepted_from_draft_version: number; accepted_from_candidate_id: string | null;
  locator: WorldMechanicsAssociation['proof']['locator'];
  resource: StatblockRevisionResourceV1; snapshot_digest: string;
}
export interface ConversationVariantCombatSelection {
  conversation_id: string; turn_id: string; review_id: string;
}
export interface ConversationVariantCombatSnapshot extends ConversationVariantCombatSelection {
  origin: 'conversation_variant_mechanics_v1'; managed_world_id: string;
  locator: WorldMechanicsAssociation['proof']['locator'];
  resource: StatblockRevisionResourceV1; snapshot_digest: string;
}
export type CombatMechanicsSnapshot = AssociatedCombatMechanicsSnapshot | AcceptedCombatMechanicsSnapshot | SavedCombatMechanicsSnapshot | ConversationVariantCombatSnapshot;
export interface AcceptedCombatMechanicsChoice extends AcceptedCombatMechanicsSelection { name: string; updated_at?: string; }

export interface CombatRulesetField {
  key: "initiative" | "armor_class" | "hit_points" | "temp_hit_points" | "conditions" | "notes";
  label: string;
  enabled: boolean;
}

export interface CombatRulesetConfig {
  schema: "dmb_combat_ruleset_v1";
  config_id: string;
  system_id: string;
  edition_id: string;
  revision: string;
  mode: "manual_tracking";
  fields: CombatRulesetField[];
  manual_defaults: Record<string, string | number | boolean | null>;
}

export interface CombatEntityProvenance {
  source: "generated_statblock_view";
  artifact_id: string;
  draft_id: string | null;
  corpus_display_path: string | null;
  corpus_file_fingerprint: string | null;
  retrieval_status: string | null;
  retrieval_verified_at: string | null;
  added_at: string;
  hydration_contract: "combat_defaults";
}

export type CombatWorldIdentity = WorldMechanicsTarget;

export interface CombatEntity {
  companion_card?: {kind:string; source:string; definition:string; version:string; effect_id:string; lines:{label:string;text:string}[]};
  id: string;
  name: string;
  team: "pc" | "ally" | "enemy" | "neutral";
  order: number;
  init: number | null;
  ac: number | string | null;
  hp: number | string | null;
  max_hp: number | string | null;
  temp_hp: number;
  temp_expires?: "finish_long_rest";
  defeated: boolean;
  waiting_to_enter?: boolean;
  companion?: {controller_id:string; initiative:'after'|'independent'};
  notes: string;
  conditions: string[];
  tags: string[];
  statblock_path: string | null;
  statblock_artifact_id: string | null;
  statblock_title: string | null;
  corpus_fingerprint: string | null;
  source: "corpus" | "generated_pending" | "manual" | "imported";
  rule_actor?: {release:string;definition:string} | null;
  player_sheet?: {native_world_id:string;pc_id:string;revision:number;operation_id:string;initiative_bonus:number|null} | null;
  world_identity?: CombatWorldIdentity | null;
  mechanics_snapshot?: CombatMechanicsSnapshot | null;
  deleted_mechanics?: { statblock_id: string; revision_id: string } | null;
  provenance: CombatEntityProvenance[];
}

export interface CombatGroup {
  group_key: string;
  label: string;
  statblock_path: string | null;
  member_ids: string[];
  collapsed: boolean;
}

export interface CombatEncounterProvenance {
  source: "statblock_combat_add";
  artifact_id: string;
  added_entity_ids: string[];
  added_at: string;
}

export type CastConsequence =
  | {kind:"push_away";target:string;feet:number}
  | {kind:"push_unsecured_inside_away"|"audible";feet:number};

export interface CombatEncounterDraft {
  mechanical_changes?: {source:string; actor:string; subject:string; occurrence:string; revision:number; result:Record<string,unknown>; undone:boolean}[];
  last_cast?: {ability?:string;item_pc?:string;impacts?:{index:number;source:string;target:string;taken:number}[];consequences?:CastConsequence[];before?:Record<string,{hp:number}>;artifact?:string;payment?:import("./stagedSave").Receipt;revision:number;cast:string;hits:number;damage:number;undone:boolean};
  expenditures?: {actor:string;event:string;operation?:string;pool:string;units:number;voided:boolean}[];
  pools?: import("./stagedSave").Receipt[];
  effects?: EncounterEffects | null;
  schema: "dmb_combat_encounter_draft_v1";
  title: string;
  round: number;
  active_turn_entity_id: string | null;
  round_start_entity_id: string | null;
  queue_model: "circular_barrel_v1";
  entities: CombatEntity[];
  groups: CombatGroup[];
  provenance: CombatEncounterProvenance[];
}

import type {Position,Placement} from './EncounterTime';
export interface CombatEncounterRecord {
  placement?:Placement;
  encounter_id: string;
  world_id: string;
  campaign_id: string | null;
  session: number | null;
  revision: number;
  ruleset: CombatRulesetConfig;
  ruleset_digest: string;
  draft: CombatEncounterDraft;
  created_at: string;
  updated_at: string;
}

export interface CreateCombatEncounterRequest {
  position?:Position;
  title: string;
  campaign_id?: string | null;
  session?: number | null;
  ruleset_id?: string;
}

export interface AddGeneratedStatblockRequest {
  expected_revision: number;
  team: CombatEntity["team"];
  count: number;
  name_override?: string | null;
  initiative?: number | null;
  insert_after_entity_id?: string | null;
  group_key?: string | null;
  notes?: string | null;
  hp_override?: number | null;
  max_hp_override?: number | null;
}

export interface AddGeneratedStatblockResponse {
  added_entities: CombatEntity[];
  encounter: CombatEncounterRecord;
}

export interface SavedCombatMechanicsSnapshot {
  origin:'buddy_saved_mechanics_override_v1'; managed_world_id:string; draft_id:string;
  origin_acceptance_operation_id:string; revision_operation_id:string|null;
  locator:WorldMechanicsAssociation['proof']['locator'];resource:StatblockRevisionResourceV1;snapshot_digest:string;
}
export interface ActorMechanicsAdoption {
  actor_id:string;expected_snapshot_digest:string;ac_policy:'keep'|'use_saved';
  hp_policy:'keep'|'preserve_current'|'clamp_current'|'reset_full';
}
export interface AdoptMechanicsRequest {
  schema:'dmb_combat_mechanics_adoption_request_v1';operation_id:string;expected_revision:number;
  draft_id:string;locator:WorldMechanicsAssociation['proof']['locator'];actors:ActorMechanicsAdoption[];
}
export interface ConversationPortraitSelection extends ConversationVariantCombatSelection {
  portrait_operation_id:string;
  locator:ConversationVariantCombatSnapshot['locator'];
}
export interface AdoptConversationPortraitRequest {
  schema:'dmb_combat_conversation_portrait_adoption_v1';operation_id:string;expected_revision:number;
  source:ConversationPortraitSelection;actors:ActorMechanicsAdoption[];
}
export type CombatAdoptionRequest = AdoptMechanicsRequest | AdoptConversationPortraitRequest;
export interface MechanicsAdoptionPreview {snapshot:SavedCombatMechanicsSnapshot;armor_class:number|null;hit_points:number|null}
export interface MechanicsAdoptionTransition {
  actor_id:string;before_snapshot_digest:string;after_snapshot_digest:string;
  ac_policy:ActorMechanicsAdoption['ac_policy'];hp_policy:ActorMechanicsAdoption['hp_policy'];
  before_ac:number|string|null;after_ac:number|string|null;before_hp:number|string|null;after_hp:number|string|null;
  before_max_hp:number|string|null;after_max_hp:number|string|null;
}
export interface MechanicsAdoptionOutcome {
  receipt:{schema:'dmb_combat_mechanics_adoption_receipt_v1';operation_id:string;world_id:string;encounter_id:string;
    request_digest:string;state:'applied'|'canceled';source:WorldMechanicsAssociation['proof']['locator'];
    expected_revision:number;committed_revision:number|null;transitions:MechanicsAdoptionTransition[];created_at:string};
  encounter:CombatEncounterRecord;advanced_since_apply:boolean;
}
export interface MechanicsAdoptionHistory {
  schema:'dmb_combat_mechanics_adoption_history_v1';world_id:string;encounter_id:string;
  receipts:MechanicsAdoptionOutcome['receipt'][];next_before_operation_id:string|null;
}
