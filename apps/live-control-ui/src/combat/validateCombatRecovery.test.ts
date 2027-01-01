import {expect,it} from 'vitest';
import resource from '../../../../tests/fixtures/statblocks/v1/exact-revision-response.json';
import {isCombatRecoveryDraft,isCombatRecoveryRecord} from './validateCombatRecovery';
const target={managed_world_id:'elderwyld',native_world_id:'native-world',binding_version:1,graph_revision_id:'head',node_id:'keeper',label:'Keeper',kind:'npc',role:'npc',campaign_scope:null};
const actor={id:'actor',name:'Keeper',team:'enemy',order:1,init:null,ac:null,hp:null,max_hp:null,temp_hp:0,defeated:false,notes:'',conditions:[],tags:[],statblock_path:null,statblock_artifact_id:null,statblock_title:null,corpus_fingerprint:null,source:'manual',world_identity:target,provenance:[],mechanics_snapshot:{association_id:'3f620410-21cb-4d18-88d4-5ea5e60b0b14',association_version:1,target,locator:{provider:'dungeonmind',statblock_id:resource.statblock_id,revision_id:resource.revision_id,contract:resource.contract,contract_version:resource.contract_version,definition_digest:resource.definition_digest},resource,snapshot_digest:'sha256:'+'a'.repeat(64)}};
const draft={schema:'dmb_combat_encounter_draft_v1',title:'Fight',round:1,queue_model:'circular_barrel_v1',entities:[actor],groups:[],provenance:[],active_turn_entity_id:null,round_start_entity_id:null};
it('accepts the complete current exact resource shape inside a Combat draft',()=>{expect(isCombatRecoveryDraft(draft)).toBe(true);});
it.each(['resource','definition','abilities','rule','conditions','groups'])('refuses nested malformed %s before the renderer sees it',field=>{
  const invalid=structuredClone(draft);
  const snapshot=invalid.entities[0].mechanics_snapshot as unknown as Record<string,any>;
  if(field==='resource')snapshot.resource={};
  else if(field==='definition')snapshot.resource.definition={};
  else if(field==='abilities')snapshot.resource.definition.abilities.strength={};
  else if(field==='rule')snapshot.resource.definition.rule_elements[0].mechanic={kind:'attack',attack_bonus:{}};
  else if(field==='conditions')(invalid.entities[0] as unknown as Record<string,unknown>).conditions={};
  else (invalid as unknown as Record<string,unknown>).groups=[{group_key:'x',label:'x',statblock_path:null,member_ids:{},collapsed:false}];
  expect(isCombatRecoveryDraft(invalid)).toBe(false);
});
it('requires the complete serialized base rather than a partial input body',()=>{expect(isCombatRecoveryRecord({world_id:'elderwyld',draft})).toBe(false);});
it('accepts the direct accepted-mechanics origin without a fabricated World identity and rejects mixed origins',()=>{
  const direct={origin:'world_accepted_mechanics_v1',managed_world_id:'elderwyld',draft_id:'3f620410-21cb-4d18-88d4-5ea5e60b0b14',draft_version:2,
    acceptance_operation_id:'accepted-operation',acceptance_request_digest:'sha256:'+'a'.repeat(64),accepted_from_draft_version:1,accepted_from_candidate_id:'cand_fixture1',
    locator:actor.mechanics_snapshot.locator,resource,snapshot_digest:actor.mechanics_snapshot.snapshot_digest};
  const directDraft={...draft,entities:[{...actor,world_identity:null,mechanics_snapshot:direct}]};
  expect(isCombatRecoveryDraft(directDraft)).toBe(true);
  expect(isCombatRecoveryDraft({...directDraft,entities:[{...directDraft.entities[0],mechanics_snapshot:{...direct,association_id:'forged'}}]})).toBe(false);
  expect(isCombatRecoveryDraft({...directDraft,entities:[{...directDraft.entities[0],mechanics_snapshot:{...direct,resource:{}}}]})).toBe(false);
});


it('accepts an identifier-only deleted statblock reference on recovery', () => {
  const deleted = {statblock_id: resource.statblock_id, revision_id: resource.revision_id};
  const retained = {...actor, mechanics_snapshot: null, deleted_mechanics: deleted};
  expect(isCombatRecoveryDraft({...draft, entities: [retained]})).toBe(true);
  expect(isCombatRecoveryDraft({...draft, entities: [
    {...retained, deleted_mechanics: {...deleted, resource}},
  ]})).toBe(false);
});

it('checks pending effects against active links before rendering recovered combat', () => {
  const effect = {id:'spell', name:'Focus', source_id:'actor', target_ids:[], summon_ids:[],
    owner_id:null, concentration:true, notes:'', rounds_left:null, instructions:[]};
  const check = {id:'hit',effect_id:'spell',actor_id:'actor',instruction_index:null,
    damage:12,dc:null,amount:'',instruction:'Concentration'};
  const effects = {active:[effect], pending:[check], recent:[], review_summons:[], cursor:1, processed:2};
  expect(isCombatRecoveryDraft({...draft,effects})).toBe(true);
  expect(isCombatRecoveryDraft({...draft,effects,entities:[actor,{...actor,order:2}]})).toBe(false);
  for (const change of [
    {pending:[check,check]}, {active:[]}, {active:[{...effect,owner_id:'spell'}]},
    {pending:[{...check,actor_id:'missing'}]}, {review_summons:['gone']},
    {cursor:3}, {pending:[{...check,damage:'invalid'}]},
  ]) expect(isCombatRecoveryDraft({...draft,effects:{...effects,...change}})).toBe(false);
});

it('recovers only single-level companion links to this roster',()=>{
  const child={...actor,id:'fey',order:2,companion:{controller_id:actor.id,initiative:'after'}};
  const valid=(...entities:unknown[])=>isCombatRecoveryDraft({...draft,entities});
  expect(valid(actor,child)).toBe(true);
  expect(valid(actor,{...child,companion:null})).toBe(false);
  expect(valid(child)).toBe(false);
  expect(valid(actor,child,{...child,id:'sprite',order:3,companion:{controller_id:'fey',initiative:'independent'}})).toBe(false);
});

it.each([0,4,5,6,7,8])('checks saved cast recovery with %i before-images',count=>{
  const pin='a'.repeat(64);
  const before=Object.fromEntries(Array.from({length:count},(_,i)=>[String(i),{hp:1,temp_hp:0,conditions:[],defeated:false}]));
  const last_cast={cast:'01234567-1234-1234-1234-123456789abc',revision:2,request:pin,receipt:pin,artifact:pin,before,effects:null,undone:false,hits:0,damage:0};
  expect(isCombatRecoveryDraft({...draft,last_cast})).toBe(count<=7);
});

it('bounds saved consequences independently of HP changes',()=>{
  const pin='a'.repeat(64);
  const last_cast={cast:'01234567-1234-1234-1234-123456789abc',revision:2,request:pin,receipt:pin,artifact:pin,before:{},effects:null,undone:false,hits:0,damage:0};
  const valid=(...consequences:unknown[])=>isCombatRecoveryDraft({...draft,last_cast:{...last_cast,consequences}});
  const move={kind:'push_away',target:'actor',feet:10};
  expect(valid(move,{kind:'audible',feet:300},{kind:'push_unsecured_inside_away',feet:10})).toBe(true);
  expect(valid({...move,feet:0})).toBe(false);
  expect(valid({kind:'push_away',feet:10})).toBe(false);
  expect(valid(...Array(9).fill(move))).toBe(false);
});

it('checks restriction timing and recipient cardinality on recovery',()=>{
  const term={kind:'prevent',action:'opaque',program:'a'.repeat(64),operation:'opportunity_attack',
    expires:'target_next_start',source_turn_started:false};
  const valid=(prevention:typeof term,target_ids=['other'])=>isCombatRecoveryDraft({...draft,
    entities:[actor,{...actor,id:'other',order:2}],
    effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[{
      id:'hit',name:'Spell',source_id:'actor',target_ids,owner_id:null,summon_ids:[],
      concentration:false,notes:'',rounds_left:null,instructions:[],prevention}]}});
  expect(valid(term)).toBe(true);
  expect(valid({...term,source_turn_started:true})).toBe(false);
  expect(valid({...term,operation:'regain_hp'})).toBe(false);
  expect(valid(term,['actor','other'])).toBe(false);
});

it('keeps ground effects independent of creature membership',()=>{
  const valid=(target_ids:string[])=>isCombatRecoveryDraft({...draft,entities:[actor],
    effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[{
      id:'zone',name:'Spell',source_id:'actor',target_ids,owner_id:null,summon_ids:[],
      concentration:false,notes:'',rounds_left:null,instructions:[],terrain:{action:'opaque',program:'b'.repeat(64),terrain:'Difficult Terrain',substrate:'ground_in_cylinder',
      ends:'end_of_casters_next_turn',extra_foot_per_foot:1,source_turn_started:false}}]}});
  expect(valid([])).toBe(true);
  expect(valid(['actor'])).toBe(false);
});

it('checks next attack direction and clock before recovery',()=>{
  const term={kind:'next_attack',action:'opaque',program:'a'.repeat(64),role:'defender',mode:'advantage',
    until:'end_of_casters_next_turn',turn_started:false};
  const valid=(next_attack:typeof term,target_ids=['other'])=>isCombatRecoveryDraft({...draft,
    entities:[actor,{...actor,id:'other',order:2}],
    effects:{cursor:0,processed:0,pending:[],recent:[],review_summons:[],active:[{
      id:'hit',name:'Spell',source_id:'actor',target_ids,owner_id:null,summon_ids:[],
      concentration:false,notes:'',rounds_left:null,instructions:[],next_attack}]}});
  expect(valid(term)).toBe(true);
  expect(valid({...term,role:'attacker'})).toBe(false);
  expect(valid({...term,until:'end_of_recipients_next_turn'})).toBe(false);
  expect(valid(term,[])).toBe(false);
});

it('preserves ordered impacts across roster edits and rejects corrupt receipts',()=>{
  const pin='b'.repeat(64);
  const before={old:{hp:15,temp_hp:1,conditions:[],defeated:false}};
  const last={cast:'01234567-1234-1234-1234-123456789abc',revision:2,request:pin,receipt:pin,
    artifact:pin,before,effects:null,undone:false,hits:2,damage:9};
  const a={source:'caster',target:'old',index:0,taken:4},b={...a,index:2,taken:5};
  const valid=(...impacts:unknown[])=>isCombatRecoveryDraft({...draft,last_cast:{...last,impacts}});
  expect(valid(a,b)).toBe(true);
  expect(valid(b,a)).toBe(false);
  for(const patch of [{index:0},{index:7},{taken:4},{source:'other'},{target:'missing'}])
    expect(valid(a,{...b,...patch})).toBe(false);
  expect(isCombatRecoveryDraft({...draft,last_cast:{...last,undone:true,impacts:[a,b]}})).toBe(false);
});

it('reopens an item receipt with its inventory owner and still accepts ordinary casts',()=>{
  const pin='a'.repeat(64);
  const last={cast:'01234567-1234-1234-1234-123456789abc',revision:2,request:pin,
    receipt:pin,artifact:pin,before:{},effects:null,undone:false,hits:0,damage:0};
  const accepts=(extra:object)=>isCombatRecoveryDraft({...draft,last_cast:{...last,...extra}});
  expect(accepts({item_pc:'pc:archer'})).toBe(true);
  expect(accepts({})).toBe(true);
  for(const item_pc of ['',12,'a'.repeat(257)])expect(accepts({item_pc})).toBe(false);
  expect(accepts({other_pc:'pc:archer'})).toBe(false);
});

it("keeps paid and nested attack receipts through recovery",()=>{
  const receipt={actor:"actor",window:"tick",turn:"tick",own:"tick",units:0,event:"id",pool:"action",
    resource:null,sequence:2,capacity:2,parent:"p",voided:false,operation:"Attack",ruling:null};
  expect(isCombatRecoveryDraft({...draft,expenditures:[receipt]})).toBe(true);
  expect(isCombatRecoveryDraft({...draft,expenditures:[{...receipt,units:-1}]})).toBe(false);
});

it('accepts omitted or valid change history and still checks each saved receipt',()=>{
  const event={occurrence:'turn',request:'a'.repeat(64),proof:'b'.repeat(64),revision:1,
    actor:'actor',subject:'actor',source:'skill',before:{},after:{},result:{},undone:false};
  expect(isCombatRecoveryDraft(draft)).toBe(true);
  expect(isCombatRecoveryDraft({...draft,mechanical_changes:[event]})).toBe(true);
  expect(isCombatRecoveryDraft({...draft,mechanical_changes:[{...event,proof:"invalid"}]})).toBe(false);
  expect(isCombatRecoveryDraft({...draft,mechanical_changes:null})).toBe(false);
});

it('recovers an independent rules creature without accepting a merged source',()=>{
  const rule_actor={release:'c'.repeat(64),definition:'pilot_1'};
  const row={...actor,mechanics_snapshot:null,world_identity:null,rule_actor};
  const accepts=(changes:object)=>isCombatRecoveryDraft({...draft,entities:[{...row,...changes}]});
  expect(accepts({})).toBe(true);
  expect(accepts({world_identity:target})).toBe(false);
  expect(accepts({mechanics_snapshot:actor.mechanics_snapshot})).toBe(false);
  expect(accepts({rule_actor:{...rule_actor,release:'old'}})).toBe(false);
  expect(accepts({rule_actor:{...rule_actor,program:{}}})).toBe(false);
});

it('recovers attack-sourced Prone and older terms without weakening source validation', () => {
  const recover = (extra: Record<string, unknown>) => {
    const standard = {kind:'prone', until:'removed', value:null, choice:null, trigger:null,
      spell:null, intent:null, ...extra};
    const effect = {id:'hit', name:'Prone', source_id:'actor', target_ids:['victim'], summon_ids:[],
      owner_id:null, concentration:false, notes:'', rounds_left:null, instructions:[], standard};
    const effects = {active:[effect], pending:[], recent:[], review_summons:[], cursor:1, processed:2};
    return isCombatRecoveryDraft({...draft, entities:[actor, {...actor,id:'victim',order:2}], effects});
  };
  expect(recover({origin_action:'strike'})).toBe(true);
  expect(recover({})).toBe(true);
  expect(recover({origin_action:' '})).toBe(false);
  expect(recover({origin_action:'strike',kind:'stable'})).toBe(false);
  expect(recover({unknown_key:'strike'})).toBe(false);
});
