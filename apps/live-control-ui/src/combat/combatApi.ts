import {combatDraftEqual} from './combatRecovery';
import type {Options,Position} from './EncounterTime';
import {encounterPath,type RunEncounterScope} from './runEncountersApi';
import { authenticatedApiFetch } from "../api/liveApi";
import {verifyHistoricalAdoptionReceipt} from './CombatMechanicsAdoptionRecovery';
import {isManualCombatRecord,type AnyCombatRecord,type ManualCombatRecord,type ManualCombatProfile,type ManualCombatDraft} from './ManualCombatTypes';
import {isCombatRecoveryRecord} from './validateCombatRecovery';
import type {
  AddGeneratedStatblockRequest,
  AddGeneratedStatblockResponse,
  CombatEncounterDraft,
  CombatEncounterRecord,
  CreateCombatEncounterRequest,
} from "./combatTypes";

async function fetchCombat(path: string, init?: RequestInit): Promise<Response> {
  return (await authenticatedApiFetch(path, init)).response;
}

export async function getWorldCombatCorpusSheet(
  worldId: string, encounterId: string, participantId: string,
  sourceId: string, sha256: string, signal: AbortSignal,
): Promise<string> {
  const path = scopedPath(worldId, `/${encodeURIComponent(encounterId)}/participants/${encodeURIComponent(participantId)}/corpus-sheet`);
  const sheet = await readJson<{
    participant_id?: string; source_artifact_id?: string; content_sha256?: string; markdown?: string;
  }>(await fetchCombat(path, {signal}));
  if (sheet?.participant_id !== participantId || sheet.source_artifact_id !== sourceId ||
    sheet.content_sha256 !== sha256 || typeof sheet.markdown !== 'string') {
    throw new Error('Combat returned a different corpus sheet than the saved participant.');
  }
  return sheet.markdown;
}

async function readJson<T>(response: Response): Promise<T> {
  const body = await response.text();
  let parsed: unknown;
  try {
    parsed = body ? JSON.parse(body) : null;
  } catch {
    throw new Error(`Combat API returned invalid JSON (HTTP ${response.status}).`);
  }
  if (!response.ok) {
    const detail = typeof parsed === "object" && parsed !== null && "detail" in parsed
      ? (parsed as { detail?: unknown }).detail
      : null;
    throw new Error(typeof detail === "string" ? detail : `Combat API request failed (HTTP ${response.status}).`);
  }
  return parsed as T;
}

function scopedPath(worldId: string, path = "", scope?:RunEncounterScope): string {
  if(scope)return encounterPath(worldId,scope,`/encounters${path}`);
  const query = new URLSearchParams({ world_id: worldId });
  return `/api/live/combat/encounters${path}?${query.toString()}`;
}

function checkedRecord(value:unknown,worldId:string,encounterId?:string):AnyCombatRecord {
  if(!isCombatRecoveryRecord(value))throw new Error('Combat response has an unsupported or invalid record.');
  const record=value as AnyCombatRecord;
  if(record.world_id!==worldId || encounterId!==undefined&&record.encounter_id!==encounterId)throw new Error('Combat response belongs to a different encounter.');
  return record;
}
export type CombatEncounterPickerRecord = Pick<AnyCombatRecord, 'encounter_id' | 'world_id' | 'revision'> & {
  draft: { title: string };
};

export function combatEncounterPickerRecord(record: AnyCombatRecord): CombatEncounterPickerRecord {
  const { encounter_id, world_id, revision, draft: { title } } = record;
  return { encounter_id, world_id, revision, draft: { title } };
}

export async function listWorldCombatEncounterPicker(worldId: string): Promise<CombatEncounterPickerRecord[]> {
  const records = await readJson<unknown>(await fetchCombat(scopedPath(worldId, '/picker')));
  if (!Array.isArray(records)) throw new Error('Combat inventory is invalid.');
  return records.map((record: unknown) => {
    const item = record as Partial<CombatEncounterPickerRecord> | null;
    if (item?.world_id !== worldId || typeof item.encounter_id !== 'string' || !item.encounter_id ||
        typeof item.revision !== 'number' || !Number.isSafeInteger(item.revision) || item.revision < 1 ||
        typeof item.draft?.title !== 'string' || !item.draft.title.trim()) {
      throw new Error('Combat inventory contains an invalid encounter for this World.');
    }
    return {
      encounter_id: item.encounter_id, world_id: item.world_id, revision: item.revision,
      draft: { title: item.draft.title },
    };
  });
}

export async function getAnyWorldCombatEncounter(worldId:string,encounterId:string,scope?:RunEncounterScope):Promise<AnyCombatRecord> {
  return checkedRecord(await readJson(await fetchCombat(scopedPath(worldId,`/${encodeURIComponent(encounterId)}`,scope))),worldId,encounterId);
}
export async function createManualCombatEncounter(worldId:string,title:string,profile:ManualCombatProfile,position?:Position):Promise<ManualCombatRecord> {
  const record=checkedRecord(await readJson(await fetchCombat(scopedPath(worldId),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({schema_version:'dmb_manual_combat_create_v2',title,profile,position}),
  })),worldId);
  if(!isManualCombatRecord(record))throw new Error('Combat creation returned a different profile version.');
  return record;
}
export async function saveManualCombatEncounter(worldId:string,encounterId:string,expectedRevision:number,draft:ManualCombatDraft,scope?:RunEncounterScope):Promise<ManualCombatRecord> {
  const record=checkedRecord(await readJson(await fetchCombat(scopedPath(worldId,`/${encodeURIComponent(encounterId)}`,scope),{
    method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({expected_revision:expectedRevision,draft}),
  })),worldId,encounterId);
  if(!isManualCombatRecord(record))throw new Error('Combat Save returned a different profile version.');
  return record;
}

export async function listWorldCombatEncounters(worldId: string): Promise<CombatEncounterRecord[]> {
  return readJson<CombatEncounterRecord[]>(await fetchCombat(scopedPath(worldId)));
}

export async function createWorldCombatEncounter(
  worldId: string,
  request: CreateCombatEncounterRequest,
): Promise<CombatEncounterRecord> {
  return readJson<CombatEncounterRecord>(await fetchCombat(scopedPath(worldId), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  }));
}

export async function getWorldCombatEncounter(
  worldId: string,
  encounterId: string,
  scope?:RunEncounterScope,
): Promise<CombatEncounterRecord> {
  return readJson<CombatEncounterRecord>(await fetchCombat(scopedPath(worldId, `/${encodeURIComponent(encounterId)}`,scope)));
}

export async function saveWorldCombatEncounter(
  worldId: string,
  encounterId: string,
  expectedRevision: number,
  draft: CombatEncounterDraft,
  scope?:RunEncounterScope,
): Promise<CombatEncounterRecord> {
  return readJson<CombatEncounterRecord>(await fetchCombat(scopedPath(worldId, `/${encodeURIComponent(encounterId)}`,scope), {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_revision: expectedRevision, draft }),
  }));
}

export async function addGeneratedStatblockToEncounter(
  worldId: string,
  encounterId: string,
  artifactId: string,
  request: AddGeneratedStatblockRequest,
): Promise<AddGeneratedStatblockResponse> {
  const path = `/${encodeURIComponent(encounterId)}/statblocks/${encodeURIComponent(artifactId)}`;
  return readJson<AddGeneratedStatblockResponse>(await fetchCombat(scopedPath(worldId, path), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  }));
}


export async function previewWorldCombatMechanics(worldId: string, selection: import('./combatTypes').CombatMechanicsSelection): Promise<import('./combatTypes').AssociatedCombatMechanicsSnapshot> {
  return readJson(await fetchCombat(scopedPath(worldId, '/world-mechanics/preview'), {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(selection),
  }));
}


export async function previewAcceptedCombatMechanics(worldId: string, selection: import('./combatTypes').AcceptedCombatMechanicsSelection): Promise<import('./combatTypes').AcceptedCombatMechanicsSnapshot> {
  return readJson(await fetchCombat(scopedPath(worldId, '/accepted-mechanics/preview'), {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(selection),
  }));
}

/** Page the existing saved-draft catalog; loading this list never reads DMS. */
export async function listAcceptedCombatMechanics(worldId: string, offset = 0, limit = 20): Promise<{
  choices: import('./combatTypes').AcceptedCombatMechanicsChoice[]; nextOffset: number | null;
}> {
  const query = new URLSearchParams({world_id: worldId, limit: String(limit), offset: String(offset)});
  const page = await readJson<{drafts: {schema: string; draft_id: string; version: number; world_id: string | null; name: string; updated_at: string; workflow_state: string}[]; total: number; limit: number; offset: number}>(
    await fetchCombat(`/api/live/threat-drafts?${query}`));
  if (page.drafts.some(draft => draft.world_id !== worldId)) throw new Error('Saved mechanics belong to another World.');
  return {choices: page.drafts.filter(draft => draft.schema === 'dmb_threat_draft_summary_v2' && draft.workflow_state === 'mechanics_saved')
    .map(draft => ({draft_id: draft.draft_id, draft_version: draft.version, name: draft.name, updated_at: draft.updated_at})),
    nextOffset: page.offset + page.limit < page.total ? page.offset + page.limit : null};
}

export async function previewSavedCombatMechanics(worldId:string,draftId:string,locator:import('./combatTypes').SavedCombatMechanicsSnapshot['locator']):Promise<import('./combatTypes').MechanicsAdoptionPreview> {
  return readJson(await fetchCombat(scopedPath(worldId,'/saved-mechanics/preview'),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({draft_id:draftId,locator}),
  }));
}
export async function previewConversationPortrait(
  worldId:string, source:import('./combatTypes').ConversationPortraitSelection,
):Promise<{snapshot:import('./combatTypes').ConversationVariantCombatSnapshot}> {
  return readJson(await fetchCombat(scopedPath(worldId,'/saved-mechanics/preview'),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(source),
  }));
}
export async function adoptCombatMechanics(worldId:string,encounterId:string,request:import('./combatTypes').CombatAdoptionRequest,cancel=false,scope?:RunEncounterScope):Promise<import('./combatTypes').MechanicsAdoptionOutcome> {
  return readJson(await fetchCombat(scopedPath(worldId,`/${encodeURIComponent(encounterId)}/mechanics-adoptions${cancel?':cancel':''}`,scope),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(request),
  }));
}

export async function listCombatMechanicsAdoptions(worldId:string,encounterId:string,before:string|null=null,scope?:RunEncounterScope):Promise<import('./combatTypes').MechanicsAdoptionHistory> {
  const path=scopedPath(worldId,`/${encodeURIComponent(encounterId)}/mechanics-adoptions`,scope)+(before?`&before_operation_id=${encodeURIComponent(before)}`:'');
  const page=await readJson<import('./combatTypes').MechanicsAdoptionHistory>(await fetchCombat(path));
  if(!page||Object.keys(page).sort().join(',')!=='encounter_id,next_before_operation_id,receipts,schema,world_id'||page.schema!=='dmb_combat_mechanics_adoption_history_v1'
    ||page.world_id!==worldId||page.encounter_id!==encounterId||!Array.isArray(page.receipts))throw new Error('Saved adoption history belongs to another encounter or cannot be verified.');
  page.receipts.forEach(r=>verifyHistoricalAdoptionReceipt(r,worldId,encounterId));
  const ids=page.receipts.map(r=>r.operation_id);
  if(new Set(ids).size!==ids.length||ids.includes(before??'')||(page.next_before_operation_id!==null&&(!ids.length||page.next_before_operation_id!==ids[ids.length-1])))throw new Error('Saved adoption history pagination cannot be verified.');
  return page;
}
export async function inspectCombatMechanicsAdoption(worldId:string,encounterId:string,operationId:string,scope?:RunEncounterScope):Promise<import('./combatTypes').MechanicsAdoptionOutcome|null> {
  return readJson(await fetchCombat(scopedPath(worldId,`/${encodeURIComponent(encounterId)}/mechanics-adoptions/${encodeURIComponent(operationId)}`,scope)));
}

export async function previewConversationVariantMechanics(
  worldId: string, selection: import('./combatTypes').ConversationVariantCombatSelection,
): Promise<import('./combatTypes').ConversationVariantCombatSnapshot> {
  return readJson(await fetchCombat(scopedPath(worldId, '/conversation-variant/preview'), {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(selection),
  }));
}

interface EffectProjection {
  occurrence?:{id:string;stream:string|null;placement:import('./EncounterTime').Placement};
  world_id:string; encounter_id:string; revision:number; visibility:string; local:number;
  edges:{id:string; source_label:string; target_label:string; name:string;
    temporal_scope:{payload:import('../fictionalTime/mechanical').Anchor}}[];
}

export async function savedEffectProjection(record:AnyCombatRecord,scope?:RunEncounterScope) {
  const path=scopedPath(record.world_id,'/'+encodeURIComponent(record.encounter_id)+'/effect-history',scope);
  const result=await readJson<EffectProjection>(await fetchCombat(path));
  if(result.world_id!==record.world_id||result.encounter_id!==record.encounter_id||
    result.revision!==record.revision||result.visibility!=='dungeonbuddy.visibility:gm'||
    !!record.placement!==!!result.occurrence||
    (record.placement&&(!result.occurrence?.id||result.occurrence.stream!==(record.draft.effects?.history?.stream??null)||
      result.occurrence.placement.timeline!==record.placement.timeline||
      result.occurrence.placement.session!==record.placement.session))||
    result.edges.some(e=>e.temporal_scope.payload.parent!==result.occurrence?.id)||
    result.edges.some(e=>e.temporal_scope.payload.stream_id!==record.draft.effects?.history?.stream))
    throw new Error('Encounter changed. Reload and try again.');
  return result;
}

export async function ruleRoster(world:string,id:string){
  const response=await fetchCombat(scopedPath(world,'/'+encodeURIComponent(id)+'/cast'),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({roster:true}),
  });
  const result=await readJson<import('./ruleRoster').Roster>(response);
  if(result?.status!=='roster'||!Array.isArray(result.actors)||!/^[a-f0-9]{64}$/.test(result.release))
    throw Error('Refresh the creature rules.');
  return result;
}

export async function castDecision(world:string,id:string,revision:number,body:object){
  const route='equipment' in body?'/equipment':'/cast';
  const response=await fetchCombat(scopedPath(world,'/'+encodeURIComponent(id)+route),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,revision}),
  });
  const reply=await readJson<import('./AttackCast').Reply>(response);
  if(reply.status==='saved'){
    const record=checkedRecord(reply.record,world,id);
    if(isManualCombatRecord(record)||record.revision!==revision+1)throw Error('Reopen the encounter to check the cast.');
  }
  return reply;
}

export async function standardMenu(world:string,id:string,revision:number,actor:string){
  const response=await fetchCombat(scopedPath(world,'/'+encodeURIComponent(id)+'/cast'),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision,actor,standard:true}),
  });
  const result=await readJson<import('../players/StandardActions').Menu>(response);
  if(result.status!=="standard"||!Array.isArray(result.roots)||!result.forms)throw Error("Reopen the sheet to check actions.");
  return result;
}

export async function directions(world:string,id:string,revision:number,actor:string,recipient?:string){
  return readJson<import('../players/Immediate').Projection>(await fetchCombat(scopedPath(world,'/'+encodeURIComponent(id)+'/cast'),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision,actor,directions:true,recipient}),
  }));
}

export async function turnAllowances(world:string,id:string,revision:number,actor:string){
  const response=await fetchCombat(scopedPath(world,'/'+encodeURIComponent(id)+'/cast'),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision,actor,allowances:true}),
  });
  const result=await readJson<{status:string;economy:import('../players/AllowanceBar').Allowances}>(response);
  if(result.status!=="allowances"||!Array.isArray(result.economy?.balances))throw Error("Refresh the sheet to check this turn.");
  return result.economy;
}

export async function castOffers(world:string,id:string,revision:number,actor:string,offers:string){
  const response=await fetchCombat(scopedPath(world,'/'+encodeURIComponent(id)+'/cast'),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision,actor,offers}),
  });
  const result=await readJson<{status:string;holds?:import('./AttackCast').Offer[];rows:import('./AttackCast').Offer[]}>(response);
  if(result.status!=='offers'||!Array.isArray(result.rows))throw Error('Reopen the sheet to check casting.');
  return result.rows.concat(result.holds??[]);
}

// A read-only observation uses the same authorized saved encounter route.
export async function readLight(world:string,id:string,revision:number,body:object) {
  return readJson<import('./CombatLight').LightView>(await fetchCombat(scopedPath(world,'/'+encodeURIComponent(id)+'/cast'),{
    method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,illumination:true,revision}),
  }));
}

type InventorySheet={pc_id:string;revision:number;operation_id:string};
type Check=import("../players/ActiveItems").Selection;

export function readEncounterInventory(record:AnyCombatRecord,sheet:InventorySheet,scope?:RunEncounterScope){
  return requestItems<import("../players/Inventory").View>(record,sheet,scope);
}

export function compareEncounterItems(record:AnyCombatRecord,sheet:InventorySheet,scope:RunEncounterScope|undefined,check:Check){
  return requestItems<import("../players/ActiveItems").Capacity>(record,sheet,scope,check);
}

async function requestItems<T>(record:AnyCombatRecord,sheet:InventorySheet,scope?:RunEncounterScope,item_check?:Check){
  const run=scope?{run_id:scope.runId,scene_id:scope.sceneId}:undefined;
  return readJson<T>(await fetchCombat(
    scopedPath(record.world_id,'/'+encodeURIComponent(record.encounter_id)+'/inventory'),{
      method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({expected_revision:record.revision,run,item_check,
        pc_id:sheet.pc_id,revision:sheet.revision,operation_id:sheet.operation_id}),
    }));
}

export async function placementOptions(world:string):Promise<Options>{
  return readJson(await fetchCombat(scopedPath(world,'/placements')));
}
export async function placeEncounter(record:AnyCombatRecord,position:Position,scope?:RunEncounterScope){
  const {world_id,encounter_id,revision}=record;
  const run=scope?{run_id:scope.runId,scene_id:scope.sceneId}:undefined;
  let response:Response|undefined;
  try {
    response=await fetchCombat(scopedPath(world_id,'/'+encounter_id+'/placement'),{
      method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({expected_revision:revision,position,run}),
    });
    return checkedRecord(await readJson(response),world_id,encounter_id);
  } catch (error) {
    // Transport can go away after the compare-and-swap commits. Never resend.
    if(response&&response.status<500&&(!response.ok||!(error instanceof TypeError)))throw error;
    if(!response&&!(error instanceof TypeError))throw error;
    const saved=await getAnyWorldCombatEncounter(world_id,encounter_id,scope).catch(()=>null);
    const p=saved?.placement;
    if(saved&&p&&saved.revision===revision+1&&saved.ruleset_digest===record.ruleset_digest&&
        saved.campaign_id===position.campaign&&saved.session===position.session&&
        p.campaign===position.campaign&&p.session===position.session&&p.relation===position.relation&&
        p.native_world_id===position.native_world_id&&p.binding_version===position.binding_version&&
        p.graph_revision===position.graph_revision&&p.location===position.location&&p.event===position.event&&
        combatDraftEqual(p.prior,position.prior)&&combatDraftEqual(saved.draft,record.draft))return saved;
    throw new Error("Couldn’t confirm the saved time. Reopen this encounter before changing it again.");
  }
}
