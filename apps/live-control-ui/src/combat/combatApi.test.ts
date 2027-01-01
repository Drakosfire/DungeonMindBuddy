import { afterEach, expect, it, vi } from 'vitest';
import {placeEncounter} from './combatApi';
import { listWorldCombatEncounters, savedEffectProjection, saveWorldCombatEncounter } from './combatApi';
import { setNativeGraphAccessToken } from '../api/liveApi';
import type { CombatEncounterDraft } from './combatTypes';
afterEach(() => {vi.restoreAllMocks(); setNativeGraphAccessToken(null);});
it('uses native authorization for Combat reads and preserves exact Save/CAS intent without retries', async () => {
  setNativeGraphAccessToken('synthetic-combat-test-credential');
  const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValueOnce(Response.json([]));
  await listWorldCombatEncounters('elderwyld');
  expect(fetch.mock.calls[0][1]?.headers).toMatchObject({Authorization:'Bearer synthetic-combat-test-credential'});
  fetch.mockResolvedValueOnce(Response.json({detail:'changed since it was opened'},{status:409}));
  const draft={title:'Draft',entities:[]} as unknown as CombatEncounterDraft;
  await expect(saveWorldCombatEncounter('elderwyld','encounter-a',7,draft)).rejects.toThrow('changed since it was opened');
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toEqual({expected_revision:7,draft});
  expect(fetch.mock.calls[1][1]?.headers).toMatchObject({Authorization:'Bearer synthetic-combat-test-credential'});
});

it('authenticates exact mechanics preview and sends selected identity unchanged without retry', async () => {
  setNativeGraphAccessToken('synthetic-combat-test-credential');
  const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValueOnce(Response.json({detail:'Exact mechanics unavailable'},{status:503}));
  const {previewWorldCombatMechanics}=await import('./combatApi');
  const selection={association_id:'association-one',association_version:3,target:{managed_world_id:'elderwyld',node_id:'npc-one'}} as import('./combatTypes').CombatMechanicsSelection;
  await expect(previewWorldCombatMechanics('elderwyld',selection)).rejects.toThrow('Exact mechanics unavailable');
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toContain('/world-mechanics/preview?world_id=elderwyld');
  expect(fetch.mock.calls[0][1]?.headers).toMatchObject({Authorization:'Bearer synthetic-combat-test-credential'});
  expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual(selection);
});

it('pages the existing World draft list and keeps only saved World mechanics without provider reads',async()=>{
  const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValue(Response.json({drafts:[
    {schema:'dmb_threat_draft_summary_v2',draft_id:'saved',version:2,world_id:'elderwyld',name:'Wolf',updated_at:'2026-12-17T12:00:00Z',workflow_state:'mechanics_saved'},
    {schema:'dmb_threat_draft_summary_v2',draft_id:'unsaved',version:1,world_id:'elderwyld',name:'Draft',workflow_state:'draft'},
    {schema:'dmb_threat_draft_summary_v1',draft_id:'campaign',version:2,world_id:'elderwyld',name:'Campaign',workflow_state:'mechanics_saved'},
  ],offset:20,limit:20,total:50}));
  const {listAcceptedCombatMechanics}=await import('./combatApi');
  expect(await listAcceptedCombatMechanics('elderwyld',20)).toEqual({choices:[{draft_id:'saved',draft_version:2,name:'Wolf',updated_at:'2026-12-17T12:00:00Z'}],nextOffset:40});
  expect(fetch).toHaveBeenCalledTimes(1);expect(fetch.mock.calls[0][0]).toContain('world_id=elderwyld&limit=20&offset=20');
});
it('refuses a foreign draft catalog and sends exact direct preview selection once',async()=>{
  setNativeGraphAccessToken('synthetic-combat-test-credential');
  const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValueOnce(Response.json({drafts:[{world_id:'foreign'}],offset:0,limit:20,total:1}))
    .mockResolvedValueOnce(Response.json({detail:'Saved draft changed'},{status:409}));
  const {listAcceptedCombatMechanics,previewAcceptedCombatMechanics}=await import('./combatApi');
  await expect(listAcceptedCombatMechanics('elderwyld')).rejects.toThrow('another World');
  const selection={draft_id:'exact-draft',draft_version:2};
  await expect(previewAcceptedCombatMechanics('elderwyld',selection)).rejects.toThrow('Saved draft changed');
  expect(fetch).toHaveBeenCalledTimes(2);
  expect(JSON.parse(String(fetch.mock.calls[1][1]?.body))).toEqual(selection);
  expect(fetch.mock.calls[1][1]?.headers).toMatchObject({Authorization:'Bearer synthetic-combat-test-credential'});
});

it('reads a placed event before tick one and rejects mismatched parents',async()=>{
  setNativeGraphAccessToken('synthetic-combat-test-credential');
  const base={world_id:'elderwyld',encounter_id:'fight',revision:1};
  const placement={timeline:'campaign',session:32};
  const saved={...base,placement,draft:{}} as unknown as Parameters<typeof savedEffectProjection>[0];
  const reply={...base,visibility:'dungeonbuddy.visibility:gm',edges:[]};
  const event={...reply,occurrence:{id:'combat:test',placement,stream:null}};
  vi.spyOn(globalThis,'fetch').mockResolvedValueOnce(Response.json(event))
    .mockResolvedValueOnce(Response.json(reply)).mockResolvedValueOnce(Response.json(event));
  await expect(savedEffectProjection(saved)).resolves.toEqual(event);
  await expect(savedEffectProjection(saved)).rejects.toThrow(/changed/);
  await expect(savedEffectProjection({...saved,placement:undefined})).rejects.toThrow(/changed/);
});

it('requests inventory only for the exact sheet and saved scene with no client clock',async()=>{
  const {readEncounterInventory}=await import('./combatApi');
  setNativeGraphAccessToken('synthetic-combat-test-credential');
  const fetch=vi.spyOn(globalThis,'fetch').mockResolvedValueOnce(Response.json({}));
  const saved={world_id:'elderwyld',encounter_id:'fight',revision:289} as Parameters<typeof readEncounterInventory>[0];
  const sheet={revision:2,pc_id:'pc',operation_id:'sheet'};
  await readEncounterInventory(saved,sheet,{runId:'run',sceneId:'scene:a'});
  expect(fetch.mock.calls[0][0]).toContain('/fight/inventory?world_id=elderwyld');
  expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual({...sheet,expected_revision:289,run:{run_id:'run',scene_id:'scene:a'}});
});

const beforePlacement={world_id:'elderwyld',encounter_id:'3f620410-21cb-4d18-88d4-5ea5e60b0b14',revision:1,campaign_id:null,session:null,created_at:'2026-10-22T00:00:00Z',updated_at:'2026-10-22T00:00:00Z',ruleset_digest:'a'.repeat(64),ruleset:{schema:'dmb_combat_ruleset_v1',config_id:'generic.manual-tracking',system_id:'generic',edition_id:'manual',revision:'1',mode:'manual_tracking',fields:[],manual_defaults:{}},
  draft:{schema:'dmb_combat_encounter_draft_v1',title:'Fight',round:1,queue_model:'circular_barrel_v1',entities:[],groups:[],provenance:[],active_turn_entity_id:null,round_start_entity_id:null}} as unknown as Parameters<typeof placeEncounter>[0];
const position={native_world_id:'native',binding_version:1,graph_revision:'rev:1',campaign:'second',session:32,
  relation:'session' as const,event:null,location:'bath',prior:{campaign:'first',through:17}};
const placed={...beforePlacement,revision:2,campaign_id:'second',session:32,
  placement:{...position,timeline:'two',prior_timeline:'one',place:'Old Bath House',label:null,witness:null}};

it('reconciles an interrupted placement through one read of the owning scene',async()=>{
  setNativeGraphAccessToken('synthetic-combat-test-credential');
  const fetch=vi.spyOn(globalThis,'fetch').mockRejectedValueOnce(new TypeError('Failed to fetch'))
    .mockResolvedValueOnce(Response.json(placed));
  await expect(placeEncounter(beforePlacement,position,{runId:'run',sceneId:'scene:a'})).resolves.toEqual(placed);
  expect(fetch.mock.calls.map(c=>c[1]?.method??'GET')).toEqual(['POST','GET']);
  expect(fetch.mock.calls[1][0]).toContain('/run-encounters/run/scenes/scene%3Aa/encounters/');
});

it('never accepts a changed clock, intervening draft or another revision on readback',async()=>{
  setNativeGraphAccessToken('synthetic-combat-test-credential');
  const fetch=vi.spyOn(globalThis,'fetch');
  for(const changed of [beforePlacement,{...placed,revision:3},
    {...placed,draft:{...placed.draft,round:2}},
    {...placed,placement:{...placed.placement,prior:null}}]){
    fetch.mockResolvedValueOnce(new Response('',{status:504})).mockResolvedValueOnce(Response.json(changed));
    await expect(placeEncounter(beforePlacement,position)).rejects.toThrow(/confirm the saved time/);
  }
  fetch.mockResolvedValueOnce(Response.json({detail:'Revoked'},{status:403}));
  await expect(placeEncounter(beforePlacement,position)).rejects.toThrow('Revoked');
  expect(fetch).toHaveBeenCalledTimes(9);
});

it("sends a revision-bound observation without cast fields or automatic retry",async()=>{
  setNativeGraphAccessToken("synthetic-combat-test-credential");
  const {castDecision}=await import("./combatApi");
  const fetch=vi.spyOn(globalThis,"fetch").mockResolvedValueOnce(Response.json({detail:"Recheck custody."},{status:409}));
  const change={actor:"a",equipment:"clear",operation:crypto.randomUUID()};
  await expect(castDecision("test","enc",8,change)).rejects.toThrow("Recheck custody.");
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(fetch.mock.calls[0][0]).toContain("/enc/equipment?");
  expect(JSON.parse(String(fetch.mock.calls[0][1]?.body))).toEqual({...change,revision:8});
});
