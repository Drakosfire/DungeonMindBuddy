import type {PlanOpeningCapture, PlanPlacementCatalogV2} from "../api/planAuthoringReviewApi";
import type {PlanAuthoringIdentity, WorldPlanEditBridge} from "../planSurface/agentEdit/planAgentEditProposal";
import type {Origin} from "./conversationController";

export type AdventureCapture = {capture:PlanOpeningCapture; catalog:PlanPlacementCatalogV2|null};
export type AdventureReader = {
  current:(bound:Origin)=>boolean;
  read:(bound:Origin, identity:PlanAuthoringIdentity, verify:()=>void)=>Promise<AdventureCapture|null>;
};

/** Register coordinates only. The editor is first consulted on a bound placement request. */
export function adventureReader(bridge:WorldPlanEditBridge,world:string,document:string,revision:number,
    draft:number,selection:number,playable:{kind:string;id:string}|null|undefined,
    mounted:(bound:Origin)=>boolean): AdventureReader {
  function current(bound:Origin) {
    const work=bound.saved?.work;
    return work?.kind==="plan" && work.object_id===document && work.expected_revision===revision
      && mounted(bound) && bridge.canCaptureAuthoring?.()===true;
  }
  return {current,async read(bound,identity,verify) {
    const ready=()=>{verify(); return current(bound);};
    if (!ready()) return null;
    const freeze=await bridge.freezeComposedAuthoring?.();
    if (!ready()) return null;
    let capture:PlanOpeningCapture;
    let catalog:PlanPlacementCatalogV2|null=null;
    if (freeze) capture=freeze(identity);
    else {
      const value=await bridge.captureAuthoring?.(identity);
      if (!ready() || value?.capture.schema!=="dmb_plan_authoring_capture_v1" || value.capture.saved_reply) return null;
      capture=value.capture;
      const locations=await bridge.capturePlacementCatalog?.(value.target,capture);
      if (locations?.schema!=="dmb_plan_placement_catalog_v2") return null;
      catalog=locations;
    }
    // The editor can use the current Scene without an explicit edit selection.
    // A text selection at Send takes precedence over the Scene for editing only.
    const target=bound.saved && "playable_target" in bound.saved ? bound.saved.playable_target : undefined;
    const selected=bound.saved && "text_selection" in bound.saved && bound.saved.text_selection;
    if (selected ? capture.target_kind!=="replace_selection"
        : capture.playable_target?.kind!==target?.kind || capture.playable_target?.id!==target?.id
          || (playable && (playable.kind!==target?.kind || playable.id!==target?.id))) return null;
    if (!ready() || capture.saved_reply || capture.world_id!==world || capture.document_id!==document
        || capture.base_revision!==revision || bound.saved?.work.kind!=="plan"
        || capture.base_content_sha256!==bound.saved.work.expected_content_sha256
        || capture.draft_generation!==draft || capture.selection_generation!==selection
        || capture.idempotency_key!==identity.idempotencyKey || capture.conversation_id!==identity.conversationId
        || capture.expected_pointer_revision!==identity.pointerRevision) return null;
    return {capture,catalog};
  }};
}
