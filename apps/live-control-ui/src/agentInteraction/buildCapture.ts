import type {BuildProposalRequest} from "../api/buildDocumentProposalApi";
import type {BuildComposeBridge} from "../buildSurface/buildComposeBridge";
import type {Origin} from "./conversationController";

type Identity={conversationId:string; pointerRevision:number; idempotencyKey:string};
type Capture=Omit<BuildProposalRequest,"instruction"|"reference_image_id"|"origin"> & {boundary_editor_json?:string};

export function buildReader(bridge:BuildComposeBridge,world:string,mounted:(origin:Origin)=>boolean,target?:'savedBoundary') {
  function current(origin:Origin) {
    return origin.surface==="build" && origin.saved?.work.kind==="build" && mounted(origin);
  }
  return {current,async read(origin:Origin,identity:Identity,verify:()=>void):Promise<Capture|null>{
    verify();
    const work=origin.saved?.work;
    if (work?.kind!=="build" || !current(origin)) return null;
    const snapshot=await bridge.capture(target);
    verify();
    const {basis,draftMarkdown,editorJson,contextualProse,pageBodyOffer,pageEndOffer}=snapshot;
    if (!current(origin) || basis.world_id!==world || basis.document_id!==work.object_id
        || basis.registry_revision!==work.expected_revision || basis.content_sha256!==work.expected_content_sha256
        || !basis.editor_sha256) return null;
    return {
      idempotency_key:identity.idempotencyKey, conversation_id:identity.conversationId,
      expected_pointer_revision:identity.pointerRevision, basis, draft_markdown:draftMarkdown,
      ...(contextualProse && !basis.selection && {boundary_editor_json:editorJson}),
      ...(pageBodyOffer && {page_body_offer:pageBodyOffer}),
      ...(pageEndOffer && {page_end_offer:pageEndOffer}),
    };
  }};
}
