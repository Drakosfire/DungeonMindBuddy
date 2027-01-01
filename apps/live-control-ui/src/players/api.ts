import {authenticatedApiFetch} from "../api/liveApi";
import type {Sheet} from "./importSheet";

export interface EntryCheck {
  minimum:number;
  checks:Record<string,{mode:"all"|"any";fields:string[];met:boolean|null}>;
  candidates:Record<string,boolean|null>;
}
export interface Timeline {
  minimum:number;
  steps:[number,string,number,number][];
  entries:{level:number;met:boolean|null;checks:EntryCheck["checks"]}[];
}
export interface SlotCapacity {
  shared:null|{owners:string[];held:true}|{owners:string[];rank:number;counts:(number|null)[]};
  independent:Record<string,[number,number]>;
}
export interface SourceChoices {
  book?:{
    level:number; pending:boolean;
    groups:{tier:number;names:string[]}[];
    gains:{level:number;title:string;count:number;optional:boolean;unresolved:boolean;groups:number[]}[];
  };
  change?:{event:"advance"|"refresh";limit:"one"|"all"};
  cantrip_change?:SourceChoices["change"];
  ceiling:number; prepared:number; cantrips:number;
  casting?:{axis:string;values:{attack:number;difficulty:number}|null};
  benefits?:{group:string;option:string;label:string;amount:number;check:{axis:string;modifier:string;minimum:number;skills:string[];bonus:number|null}}[];
  options:{state:"ordinary"|"collection"|"cantrip"|"higher"|"missing_row"|"conflicting_classification";tier:number|null;names:string[]}[];
}
export type ClassGrowth={pools:Record<string,number>} & (
  {base:number;hold?:never}|{base:null;hold:"initial_source"|"score"|"fixed_below_minimum"}
);
export type EquipmentChoice={
  title:string; track:string; limit:number; maximum:number; after:string;
  incomplete:boolean; properties:Record<string,string[]>; selected?:string[];
};
export type EquipmentTraining={
  missing_first:boolean; pending:string[];
  groups:{kind:string;category:string;sources:string[];items:string[]}[];
};
export type ClassTraining={hold:"initial_source";values?:never}|
  {hold?:never;values:Record<string,{value:number|null;sources:Record<string,string>}>};
export interface ClassSchedule {
  limits?:Record<string,{column:string;capacity:number}>;
  level:number; pending:boolean; selected?:string; starting?:boolean;
  entries:{level:number;title:string;repeat:boolean;choices?:string[]|null;improvements?:string[];change_after?:string[]}[];
}
type Values=Record<string,number>;
export type EarnedGrowth={pools:Record<string,number>} & (
  {base:number;history:[number,number,number,number][]}|{base:null;hold:"fixed_below_minimum"}
);
export type Advancement={entries?:Timeline["entries"];growth?:EarnedGrowth;scores:Values;modifiers:Values;
  changes:{label:string;rank:number;increase:Values;scores:Values}[]};
export type FeatRow={label:string;rank:number;source:string;variant:string|null};
export type CoreSkills=Record<string,{sources:string[];value:number}>;
export interface Snapshot {
  progression?:{benefits_unverified?:boolean;fixed_lists?:Record<string,{title:string;spells:string[]}[]>;spell_rosters?:Record<string,{prepared:string[];cantrips:string[];unfilled_cantrips?:number;unprepared?:string[]}>;class_path?:Timeline;total:number; bonus:number; milestones?:Record<string,ClassSchedule>; growth?:ClassGrowth; training?:ClassTraining; equipment_training?:EquipmentTraining; equipment_choices?:EquipmentChoice[]; core_skills?:CoreSkills;
    advancement?:Advancement;feats?:FeatRow[];training_awards?:{label:string;rank:number;items:string[]}[];training_pending?:boolean; entry?:EntryCheck; capacity?:SlotCapacity; selection?:Record<string,SourceChoices>};
  pc_id:string; revision:number; operation_id:string; digest:string; created_at:string; sheet:Sheet;
}
export interface Catalog {
  native_world_id:string; binding_version:number; graph_revision:string|null; can_create:boolean|null;
  characters:{id:string; name:string}[]; sheets:Snapshot[];
}
export class InvalidSheet extends Error {}
export class PreviewUnavailable extends Error {}
import type {OperationTrace} from "../planSurface/components/TraceExplorer";
export async function api(world:string, suffix:string, init?:RequestInit, inspect?:(trace:OperationTrace)=>void) {
  const {response}=await authenticatedApiFetch("/api/live/worlds/"+encodeURIComponent(world)+"/players"+suffix,init);
  if (!response.ok) {
    if(suffix==="/reading/preview"&&response.status>=500)throw new PreviewUnavailable("Unable to preview this sheet. Try again.");
    if(response.status===413)throw new InvalidSheet("The upload exceeds the hosted size limit. Choose a smaller PDF.");
    if(response.status===504&&suffix===""&&init?.method==="POST")throw Error("The server timed out. The save may still complete. Check the roster before starting a new save.");
    const body = await response.json().catch(()=>null);
    if(body?.trace?.world_id===world && body.trace.schema==="buddy_operation_trace_v1")inspect?.(body.trace);
    const detail = body?.detail;
    if (response.status===422) throw new InvalidSheet(typeof detail==="string"?detail:"Check your PDF and fields.");
    throw Error(typeof detail==="string"?detail:response.status===403?"Only the World owner can access Players.":"Unable to verify this request. Try again.");
  }
  return response;
}
export async function roster(world:string,pc?:string,full=false):Promise<Catalog> {
  const query=new URLSearchParams();
  if(pc)query.set("pc_id",pc);
  if(!full)query.set("view","sheets");
  return (await api(world,query.size?"?"+query:"")).json();
}
export async function original(world:string,s:Snapshot) {
  const response=await api(world,"/source?"+new URLSearchParams({pc_id:s.pc_id,revision:String(s.revision)}));
  return new File([await response.blob()],"sheet.pdf",{type:"application/pdf"});
}
export async function luna(world:string,file:File,inspect:(trace:OperationTrace)=>void):Promise<Sheet> {
  const body=await (await api(world,"/extract?trace=true",{method:"POST",headers:{"Content-Type":"application/pdf"},body:file},inspect)).json();
  if(!("trace" in body))return body;
  if(body.trace?.schema!=="buddy_operation_trace_v1"||body.trace.world_id!==world||!body.draft)throw new InvalidSheet("Unexpected extraction result.");
  inspect(body.trace);
  return body.draft;
}
export function sheetUpload(metadata:object,file:File) {
  return new Blob([JSON.stringify(metadata),"\n",file],{type:"application/vnd.dungeonmind.player-sheet"});
}
export async function save(world:string,body:Blob):Promise<Snapshot> {
  return (await api(world,"",{method:"POST",headers:{"Content-Type":body.type},body})).json();
}
export const message=(e:unknown)=>e instanceof Error?e.message:"Unable to complete request.";

import type {Preview} from "./Reading";
export type SavedReading=Preview & {base:string;capabilities?:Record<string,"bound"|"inspection">};
type Revision=Pick<Snapshot,"pc_id"|"revision"|"digest">;
export type ProgressRow=Revision & {
  name:string;level:string|null;base:string|null;version:string|null;exceptions:number|null;unresolved:number|null;
};
export async function readingInventory(world:string,c:Catalog,signal:AbortSignal):Promise<ProgressRow[]>{
  const params=new URLSearchParams({native_world_id:c.native_world_id,binding_version:String(c.binding_version)});
  return (await api(world,"/reading/inventory?"+params,{signal})).json();
}
export function readingPin(c:Catalog,s:Revision){
  return {native_world_id:c.native_world_id,binding_version:c.binding_version,pc_id:s.pc_id,revision:s.revision};
}
export async function readCharacter(world:string,c:Catalog,s:Revision,preview=false,signal?:AbortSignal,base?:string,inspectClass=false):Promise<SavedReading|null>{
  const pin=readingPin(c,s);
  const params=new URLSearchParams(Object.entries(pin).map(([k,v])=>[k,String(v)]));
  if(base)params.set("base",base);
  if(inspectClass)params.set("inspect_class","true");
  const response=preview?await api(world,"/reading/preview",{signal,
    method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...pin,digest:s.digest}),
  }):await api(world,"/reading?"+params,{signal});
  const result:SavedReading|null=await response.json();
  if(result){
    const source=result.reading?.evidence?.source;
    if(!source||source.pc!==s.pc_id||source.revision!==s.revision||source.sha256!==s.digest||
       source.native_world!==c.native_world_id||source.managed_world!==world)
      throw Error("The source changed. Reopen the roster.");
  }
  return result;
}

export type Change=
  |{kind:"label";target:string;replacement:string}
  |{kind:"remove";target:string}
  |{kind:"relation";target:string;origin:string;destination:string;relationship:string;
    amount?:string;trigger?:string;condition?:string};
export type Correction={change:Change;assertion:string};
export function acceptance(c:Catalog,s:Revision,data:SavedReading,changes:Correction[]){
  const interpretation=data.reading.interpretation;
  return {...readingPin(c,s),base:data.base,changes,operation_id:crypto.randomUUID(),
    expected:interpretation.review==="accepted"?interpretation.version:null};
}
export async function acceptReading(world:string,body:ReturnType<typeof acceptance>,signal?:AbortSignal){
  await api(world,"/reading/accept",{signal,method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
}

export async function previewUpload(world:string,c:Catalog,file:File,signal?:AbortSignal):Promise<Preview>{
  const response=await api(world,"/reading/upload",{signal,method:"POST",headers:{"Content-Type":"application/pdf"},body:file});
  const result:Preview & {binding_version:number}=await response.json();
  const source=result.reading.evidence.source;
  if(result.binding_version!==c.binding_version||source.native_world!==c.native_world_id||
     source.managed_world!==world||source.revision!==null)
    throw Error("The World changed. Reopen Players.");
  return result;
}

// The saved version has new source and version pins. Compare everything the
// owner reviewed, including interpreter settings, before accepting that copy.
function reviewedContent({reading,exceptions}:Preview){
  const {evidence,interpretation,view}=reading;
  return JSON.stringify([evidence.source.sha256,evidence.spans,interpretation.entries,
    interpretation.links,interpretation.unresolved,view.groups,exceptions,
    "interpreter" in interpretation?interpretation.interpreter:null]);
}
export async function acceptUpload(world:string,c:Catalog,s:Snapshot,preview:Preview,signal?:AbortSignal){
  if(s.digest!==preview.reading.evidence.source.sha256)throw Error("Source changed.");
  const stored=await readCharacter(world,c,s,true,signal);
  signal?.throwIfAborted();
  if(!stored||reviewedContent(stored)!==reviewedContent(preview))throw Error("Reading changed.");
  if(stored.reading.interpretation.review==="draft")
    await acceptReading(world,acceptance(c,s,stored,[]),signal);
}

import type {Offer} from '../combat/summon';
export type Capability=Offer|{needs_reading:true}|{version:string;occurrence:string;title:string;gaps:Record<string,string>}|null;
export async function companion(world:string,c:Catalog,s:Snapshot,signal:AbortSignal,expected?:string):Promise<Capability>{
  const params=new URLSearchParams(Object.entries(readingPin(c,s)).map(([k,v])=>[k,String(v)]));
  params.set('companion_operation',s.operation_id);
  if(expected)params.set('expected_reading',expected);
  return (await api(world,'/reading?'+params,{signal,cache:'no-store'})).json();
}

export async function stagedOffer(world:string,c:Catalog,s:Snapshot,signal:AbortSignal):Promise<import('../combat/stagedSave').SaveCard|null>{
  const params=new URLSearchParams(Object.entries(readingPin(c,s)).map(([k,v])=>[k,String(v)]));
  params.set('pool_operation',s.operation_id);
  return (await api(world,'/reading?'+params,{signal,cache:'no-store'})).json();
}
