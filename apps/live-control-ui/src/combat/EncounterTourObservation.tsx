import {useTourOwnerReading,type TourDispatchScope} from '../guidedTour/GuidedTour';
import {sameEncounterScope} from '../guidedTour/EncounterScope';
import {planPin} from '../guidedTour/ownerPins';
import type {PreparedCombatOwnerReading} from '../surface/modules/CombatRosterModule';
import {combatDraftEqual} from './combatRecovery';
import type {PlanEncounterContext,SceneTemplateView} from './sceneTemplatesApi';

/** The scene owner has already admitted this view or verified its creation receipt. */
export function EncounterTourObservation({view,context,roster,acknowledgedOperation,dispatchScope,error,pending}:{view:SceneTemplateView|null;context:PlanEncounterContext;roster:PreparedCombatOwnerReading|null;acknowledgedOperation:string|null;dispatchScope?:TourDispatchScope|null;error:string|null;pending:boolean}){
 const pin=context.verifiedPlan;
 const target=pin&&pin.contentSha256===context.contentSha256?planPin(context.worldId,context.documentId,pin):null;
 const version=view?.versions.find(item=>item.revision===view.encounter.revision);
 const scoped=!!view&&view.binding.world_id===context.worldId&&view.binding.origin.document_id===context.documentId&&view.binding.origin.scene_id===context.sceneId&&view.encounter.world_id===context.worldId&&view.encounter.encounter_id===view.binding.encounter_id;
 const record=roster?.record;
 const admitted=scoped&&!!record&&record.world_id===context.worldId&&record.encounter_id===view.binding.encounter_id&&record.revision===view.encounter.revision&&combatDraftEqual(record.draft,view.encounter.draft);
 const usable=!error&&!!target&&!!view&&!!version&&view.scene_present&&context.canCreate&&!pending&&!!roster&&!roster.blocked&&!roster.error&&admitted;
 const saved=roster?.acknowledged;
 const scope=target&&view?{plan:target,sceneId:context.sceneId,encounterId:view.binding.encounter_id}:null;
 const acknowledgedSave=usable&&!!saved&&sameEncounterScope(scope,saved.scope)&&saved.saved.world_id===record!.world_id&&saved.saved.encounter_id===record!.encounter_id&&saved.saved.revision===record!.revision&&saved.saved.revision===saved.before.revision+1&&combatDraftEqual(saved.saved.draft,record!.draft);
 const acknowledgedCreation=acknowledgedOperation===view?.binding.operation_id;
 const failure=error??roster?.error;
 useTourOwnerReading({step:'encounter',dispatchScope:acknowledgedSave?saved!.dispatchScope:dispatchScope,target,control:'encounter',status:failure?'failed':usable?'ready':'unavailable',
  reason:failure??(usable?undefined:pending?'Resolve pending scene preparation before continuing.':'Open the intended scene and a clean saved Plan, verify its exact version with Start Play, and finish encounter saves or recovery.'),
  ...(usable&&target&&view&&version?{observation:{step:'encounter',target,observedAt:acknowledgedSave?saved!.saved.updated_at:version.saved_at,origin:acknowledgedSave||acknowledgedCreation?'acknowledged':'existing',receiptId:`encounter:${view.binding.operation_id}:${version.revision}:${version.digest}`,
   proof:{kind:'encounter',sceneId:context.sceneId,encounterId:view.binding.encounter_id,revision:version.revision,digest:version.digest,operationId:view.binding.operation_id}}}:{})});
 return null;
}
