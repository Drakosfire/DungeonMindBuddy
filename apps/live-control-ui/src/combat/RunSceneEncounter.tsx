import {EncounterTime,type Position} from './EncounterTime';
import {useEffect,useRef,useState} from 'react';
import {TourRunScopeProvider,type TourRunScope} from '../guidedTour/RunScope';
import {validPin} from '../guidedTour/protocol';
import {CombatMechanicsInspection} from './CombatMechanicsInspection';
import {DeferredCombat} from './DeferredCombat';
import {exactIntent,withIntentLock} from './exactIntent';
import {materializeRunEncounter,readRunEncounter,type EncounterApplied,type EncounterOutcome,type EncounterPreview,type MaterializeRequest,type RunEncounterScope} from './runEncountersApi';

export type RunEncounterContext=RunEncounterScope&{worldId:string;sceneTitle:string;readOnly?:boolean;tourRun?:TourRunScope|null};
function admittedTourScope(context:RunEncounterContext):TourRunScope|null{
 const scope=context.tourRun;
 if(!scope||!validPin(scope.target,context.worldId)||!validPin(scope.parent,context.worldId)
  ||scope.target.kind!=='run'||scope.parent.kind!=='plan'||scope.target.objectId!==context.runId
  ||scope.target.digest!==scope.parent.digest)return null;
 return scope;
}
export function RunSceneEncounter({context}:{context:RunEncounterContext}){
 const {worldId,runId,sceneId}=context,epoch=useRef(0);
 const key=`dmb.scene.encounter.creation:${JSON.stringify([worldId,runId,sceneId])}`;
 const [position,setPosition]=useState<Position>();
 const [pending,setPending]=useState<MaterializeRequest|null>(null),[current,setCurrent]=useState<EncounterApplied|null>(null);
 const [preview,setPreview]=useState<EncounterPreview|null>(null),[busy,setBusy]=useState(false),[fatal,setFatal]=useState(false),[message,setMessage]=useState('');
 function verify(result:EncounterOutcome,request:MaterializeRequest){
  const intent=result.state==='applied'?result.receipt.intent:result;
  if(intent.world_id!==worldId||intent.run_id!==runId||intent.scene_id!==sceneId||exactIntent(intent.request)!==exactIntent(request))throw new Error('Encounter receipt differs from the retained scene intent');
  if(result.state==='applied'&&(result.encounter.world_id!==worldId||result.receipt.encounter_id!==result.encounter.encounter_id))throw new Error('Encounter belongs to another scene');
 }
 useEffect(()=>{const generation=++epoch.current;setBusy(true);
  try{const raw=localStorage.getItem(key);if(raw){const request=JSON.parse(raw) as MaterializeRequest;if(!['dmb_scene_encounter_materialize_v1','dmb_scene_encounter_materialize_v2'].includes(request.schema_version)||!request.operation_id||!request.template)throw new Error('Stored encounter intent is invalid. It has been preserved.');setPending(request);setMessage('A creation is retained. Check, retry or cancel its exact request.');setBusy(false);return()=>{epoch.current++;};}}
  catch(error){setFatal(true);setMessage(String(error));setBusy(false);return()=>{epoch.current++;};}
  readRunEncounter(worldId,context).then(result=>{if(epoch.current!==generation)return;
   if(result===null){setMessage('No encounter was prepared for this scene when the session began.');return;}
   if(result.state==='applied'){if(result.encounter.world_id!==worldId||result.receipt.encounter_id!==result.encounter.encounter_id||result.receipt.intent.world_id!==worldId||result.receipt.intent.run_id!==runId||result.receipt.intent.scene_id!==sceneId)throw new Error('Saved encounter belongs to another session scene');setCurrent(result);return;}
   if(result.state!=='prepared')throw new Error('Invalid session encounter response');
   const proposed=result.preview;
   setPosition(proposed.position);
   if(proposed.world_id!==worldId||proposed.run_id!==runId||proposed.scene_id!==sceneId)throw new Error('Preparation belongs to another session scene');setPreview(proposed);
  }).catch(error=>{if(epoch.current===generation)setMessage(String(error));}).finally(()=>{if(epoch.current===generation)setBusy(false);});
  return()=>{epoch.current++;};
 },[key]);
 async function submit(request:MaterializeRequest,action:''|'/cancel'|'/inspect'=''){
  const generation=++epoch.current;setBusy(true);setMessage('Checking encounter creation…');
  try{
   const retained=localStorage.getItem(key);if(!retained||exactIntent(JSON.parse(retained))!==exactIntent(request))throw new Error('Retained encounter intent changed; recovery is preserved');
   const result=await materializeRunEncounter(worldId,context,request,action);if(epoch.current!==generation)return;
   if(!result){setMessage('No terminal result yet. Retry or cancel this same retained request.');return;}
   verify(result,request);await withIntentLock(key,()=>{const raw=localStorage.getItem(key);if(raw&&exactIntent(JSON.parse(raw))!==exactIntent(request))throw new Error('Retained encounter changed; recovery is preserved');localStorage.removeItem(key);});if(epoch.current!==generation)return;setPending(null);
   if(result.state==='applied'){setCurrent(result);setMessage('');}else{setMessage('Encounter creation canceled.');}
  }catch(error){if(epoch.current===generation)setMessage(`${String(error)} The creation intent remains retained.`);}
  finally{if(epoch.current===generation)setBusy(false);}
 }
 async function start(){if(!preview)return;const generation=epoch.current;try{
  const common={...(position?{position}:{}),operation_id:crypto.randomUUID(),expected_preparation_digest:preview.preparation_digest,template:preview.template,preview_digest:preview.preview_digest};
  const request:MaterializeRequest=preview.initialization_policy==='dmb_preserve_manual_preparation_v2'
    ?{...common,schema_version:'dmb_scene_encounter_materialize_v2',initialization_policy:preview.initialization_policy}
    :{...common,schema_version:'dmb_scene_encounter_materialize_v1',initialization_policy:preview.initialization_policy};
  await withIntentLock(key,()=>{if(epoch.current!==generation)throw new Error('Scene changed before encounter creation');if(localStorage.getItem(key))throw new Error('Resolve the retained scene creation first');localStorage.setItem(key,JSON.stringify(request));});
  if(epoch.current!==generation)return;setPending(request);void submit(request);
 }catch(error){if(epoch.current===generation)setMessage(String(error));}}

 if(current)return <TourRunScopeProvider scope={admittedTourScope(context)}><DeferredCombat scope={{worldId,encounterId:current.encounter.encounter_id,label:context.sceneTitle,initialRecord:current.encounter,runScope:{runId,sceneId}}}/></TourRunScopeProvider>;
 return <section aria-label="Scene encounter"><h3>{context.sceneTitle}</h3>{message&&<p role="status">{message}</p>}{busy&&<p>Loading encounter…</p>}
 {pending?<><button disabled={busy||fatal} onClick={()=>void submit(pending,'/inspect')}>Check creation</button><button disabled={busy||fatal||context.readOnly} onClick={()=>void submit(pending)}>Retry creation</button><button disabled={busy||fatal} onClick={()=>void submit(pending,'/cancel')}>Cancel creation</button></>:preview&&<>
 <h4>{preview.title}</h4><p>This starts a separate encounter from the preparation captured when this session began.</p>
 {preview.initialization_policy==='dmb_preserve_manual_preparation_v2'?<><ul>{preview.actors.map(actor=><li key={actor.actor_id}>{actor.name} · {actor.participation==='in_action'?'In action':'Out of action'} · {actor.statuses.join(', ')||'No statuses'}</li>)}</ul><p>Prepared stats, resource values and bounds, notes, statuses and participation are kept. Turn selection resets, and rounds restart only when this profile counts them.</p></>:<><ul>{preview.actors.map(actor=><li key={actor.actor_id}><strong>{actor.name}</strong> · HP {String(actor.hp_before??'unset')} → {String(actor.hp_after??'unset')}{!actor.typed_maximum?' (no numeric maximum; current HP kept)':''} · temporary HP {actor.temp_hp_before} → 0 · conditions {actor.conditions_before.join(', ') || 'none'} → none · {actor.waiting_to_enter ? 'Waiting to enter' : 'Undefeated'}</li>)}</ul>
 <p>Start at round 1 with no active turn. Names, initiative, notes, groups and saved mechanics are kept.</p></>}
 {!!preview.saved_mechanics?.length && <section aria-label="Captured statblocks">
  <h5>Captured statblocks</h5>
  {preview.saved_mechanics.map(snapshot => <CombatMechanicsInspection key={snapshot.snapshot_digest} snapshot={snapshot} presentation="dialog"/>)}
 </section>}
 <EncounterTime key={key} world={worldId} value={position} onChange={setPosition} disabled={busy||fatal||context.readOnly}/>
 <button disabled={busy||fatal||context.readOnly} onClick={start}>{position?'Start this encounter':'Start without a timeline'}</button>{context.readOnly&&<p>Reopen the session to start its encounter.</p>}</>}
 </section>;
}
