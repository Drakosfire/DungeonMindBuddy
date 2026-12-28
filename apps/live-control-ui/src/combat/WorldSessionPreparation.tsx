import {EncounterTime} from './EncounterTime';
import {useEffect,useState} from 'react';
import {previewSession,type PreparationPreview,type SessionSource,type WorldSessionRequest} from './runEncountersApi';
import {exactIntent} from './exactIntent';

export type PlanHandoffReview = {
 routes: ReadonlyMap<string, readonly { optionId: string; targetId: string; label: string; sceneTitle: string }[]>;
 passageLinks?: ReadonlyMap<string, number>;
 onReviewScene: (sceneId: string) => void;
 onPrepareChoice?: (sceneId: string) => void;
 onFindSources?: (sceneId: string) => void;
};

export function WorldSessionPreparation({worldId,source,entrySceneId,onChange,onPrepareScene,planReview,direct=false,disabled=false}:{worldId:string;source:SessionSource;entrySceneId?:string|null;onChange:(request:WorldSessionRequest|null)=>void;disabled?:boolean;direct?:boolean;onPrepareScene?:(sceneId:string)=>void;planReview?:PlanHandoffReview}){
 const [preview,setPreview]=useState<PreparationPreview|null>(null),[message,setMessage]=useState('');
 const sourceKey=exactIntent(source);
 useEffect(()=>{let live=true;onChange(null);setPreview(null);setMessage('Loading saved preparation…');
  previewSession(worldId,source,entrySceneId).then(result=>{if(!live)return;setPreview(result);setMessage('');onChange(result.request);}).catch(error=>{if(live)setMessage(String(error));});
  return()=>{live=false;};
 },[worldId,sourceKey,entrySceneId]);
 if (direct) return message ? <p role="status">{message}</p> : null;
 const encounterCount = preview?.request.encounters.filter(scene => scene.template !== null).length ?? 0;
 const linkedSceneCount = preview?.scenes.filter(scene => (planReview?.passageLinks?.get(scene.scene_id) ?? 0) > 0).length ?? 0;
 const pathCount = preview?.scenes.reduce((count, scene) => count + (planReview?.routes.get(scene.scene_id)?.length ?? 0), 0) ?? 0;
 const openingScene = preview?.scenes.find(scene => scene.scene_id === preview.request.entry_scene_id) ?? preview?.scenes[0];
 return <section aria-label="Session preparation"><h3>{planReview ? 'What will be available in Play' : 'Prepare this session'}</h3>
 {planReview ? <p>Check what the GM can open and run from the saved Plan.</p>
   : <p>Capture these saved encounters for this session. Combat starts only when you choose it in Play.</p>}
 {message&&<p role="status">{message}</p>}
 {preview&&<>{planReview && <p><strong>{pathCount} connected {pathCount === 1 ? 'path' : 'paths'} · {encounterCount} {encounterCount === 1 ? 'encounter' : 'encounters'} selected</strong></p>}
 {encounterCount>0&&<EncounterTime key={sourceKey} world={worldId} value={preview.request.position}
    disabled={disabled} prompt="Encounter time" onChange={position=>{
      const request={...preview.request,position};setPreview({...preview,request});onChange(request);
    }}/>}
 {planReview && openingScene && !pathCount && <div>
   <p>The GM can browse scenes in Plan order and choose when to make a scene current. Choices in the notes remain text until you connect them to scenes.</p>
   {planReview.onPrepareChoice && <button type="button" disabled={disabled}
     onClick={() => planReview.onPrepareChoice?.(openingScene.scene_id)}>Connect an opening choice</button>}
 </div>}
 {planReview?.passageLinks && <p>{linkedSceneCount
   ? `${linkedSceneCount} of ${preview.scenes.length} scenes have saved passage links.`
   : "No saved passage links. The GM will need to look up source titles and page numbers manually."}</p>}
 {planReview?.passageLinks && openingScene && !linkedSceneCount && planReview.onFindSources &&
   <button type="button" disabled={disabled}
     onClick={() => planReview.onFindSources?.(openingScene.scene_id)}>Find passages for the opening scene</button>}
 <label>Begin at <select disabled={disabled} value={preview.request.entry_scene_id??''} onChange={event=>{const next={...preview,request:{...preview.request,entry_scene_id:event.target.value||null}};setPreview(next);onChange(next.request);}}>
 {!preview.scenes.length&&<option value="">Opening Beat</option>}{preview.scenes.map(scene=><option key={scene.scene_id} value={scene.scene_id}>{scene.name}</option>)}</select></label>
 <ul>{preview.scenes.map(scene=><li key={scene.scene_id}><strong>{scene.name}</strong>{scene.template?<label><input type="checkbox" disabled={disabled} checked={!!preview.request.encounters.find(choice=>choice.scene_id===scene.scene_id)?.template} onChange={event=>{const next={...preview,request:{...preview.request,encounters:preview.request.encounters.map(choice=>choice.scene_id===scene.scene_id?{...choice,template:event.target.checked?scene.template:null}:choice)}};setPreview(next);onChange(next.request);}}/>{scene.encounter_name} · version {scene.template.revision}{scene.enemies.length?` · ${scene.enemies.join(', ')}`:''}</label>:<span> · No prepared encounter {onPrepareScene ? <button type="button" disabled={disabled}
   aria-label={`Prepare encounter for ${scene.name}`} onClick={() => onPrepareScene(scene.scene_id)}>Prepare encounter</button> : null}</span>}
   {scene.actors_without_starting_hp?.length && preview.request.encounters.some(choice => choice.scene_id === scene.scene_id && choice.template) ? <div>
     <p>Starting HP is unrecorded for {scene.actors_without_starting_hp.join(", ")}. Play cannot track damage for those combatants until HP is set.</p>
     {onPrepareScene && <button type="button" disabled={disabled}
       aria-label={`Edit prepared encounter for ${scene.name}`} onClick={() => onPrepareScene(scene.scene_id)}>Edit encounter</button>}
   </div> : null}
   {planReview && <div>
     {planReview.routes.get(scene.scene_id)?.length ? <ul aria-label={`Connected paths from ${scene.name}`}>
       {planReview.routes.get(scene.scene_id)?.map(route => <li key={`${route.optionId}:${route.targetId}`}>
         {route.label} → {route.sceneTitle}
       </li>)}
     </ul> : <span>No connected paths</span>}
     {' '}{planReview.onPrepareChoice && <button type="button" disabled={disabled}
       aria-label={`Connect a choice for ${scene.name}`} onClick={() => planReview.onPrepareChoice?.(scene.scene_id)}>Connect a choice</button>}
     {planReview.passageLinks && <span> · {planReview.passageLinks.get(scene.scene_id) || "No"} saved passage {planReview.passageLinks.get(scene.scene_id) === 1 ? "link" : "links"}</span>}
     {' '}{planReview.onFindSources && <button type="button" disabled={disabled}
       aria-label={`Find source passages for ${scene.name}`} onClick={() => planReview.onFindSources?.(scene.scene_id)}>Find source passages</button>}
     {' '}<button type="button" disabled={disabled} aria-label={`Review ${scene.name} in Plan`}
       onClick={() => planReview.onReviewScene(scene.scene_id)}>Review scene</button>
   </div>}
 </li>)}</ul>
 {preview.excluded_orphan_count>0&&<p>{preview.excluded_orphan_count} encounter links belong to scenes absent from this saved source and are excluded.</p>}</>}
 </section>;
}
