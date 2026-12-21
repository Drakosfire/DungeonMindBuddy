import {useLayoutEffect,useRef,useState} from "react";
import type {ActiveConversationMessages,SuggestionReference} from "../api/conversationLibraryApi";
import {getWorldAgentConversationHistory} from "../api/liveApi";
import {isPlanAuthoredProposal,readWorldSuggestion,planProposalDigestsBound,planThreadNamespace,type PlanAuthoredProposal} from "../api/planAuthoringReviewApi";
import type {WorldPlanEditBridge} from "../planSurface/agentEdit/planAgentEditProposal";
import {deferredComponent} from "../ui/deferredComponent";

const Review=deferredComponent(
  async()=>({default:(await import("../planSurface/agentEdit/PlanPageProposal")).PlanPageProposal}),
  "Adventure suggestion",{reloadAfterLoadFailure:false},
);

type Message=ActiveConversationMessages["messages"][number];
export type AdventureReviewTarget={documentId:string;bridge:WorldPlanEditBridge};

type Outcome=NonNullable<Message["plan_review_state"]>;

function matchesBasis(work:Message["provenance"]["primary_work"],basis:PlanAuthoredProposal["origin"]["basis"]){
  return work.resolution==="resolved" && work.kind==="plan" && work.object_id===basis.document_id
    && work.object_revision===basis.object_revision
    && (work.work_revision_id==null || work.work_revision_id===basis.work_revision_id)
    && (work.revision_n==null || work.revision_n===basis.revision_n)
    && (work.content_sha256==null || work.content_sha256===basis.content_sha256);
}

export function AdventureSuggestion({world,conversation,pointer,message,target,onDraft,outcome,onTerminal}:{
  world:string;conversation:string;pointer:number;message:SuggestionReference;target:AdventureReviewTarget;
  onDraft:(id:string,present:boolean)=>void;
  outcome?:Outcome;
  onTerminal:(state:Outcome)=>void;
}) {
  const [proposal,setProposal]=useState<PlanAuthoredProposal>();
  const [loading,setLoading]=useState(false);
  const [error,setError]=useState<string>();
  const active=useRef(false);
  const reading=useRef<AbortController|null>(null);
  const {documentId,bridge}=target;
  useLayoutEffect(()=>{
    active.current=true;
    return ()=>{active.current=false;reading.current?.abort();};
  },[]);
  useLayoutEffect(()=>{
    if (outcome || (!proposal && !loading)) return;
    const id="suggestion:"+message.turn_id;
    onDraft(id,true);
    return ()=>onDraft(id,false);
  },[proposal,loading,message.turn_id,onDraft,outcome]);

  async function open(){
    if (reading.current) return;
    const request=new AbortController();
    reading.current=request;
    setLoading(true);
    setError(undefined);
    try {
      const basis=message.plan_suggestion_basis;
      let value:unknown;
      if (basis && message.plan_suggestion_id) {
        value=await readWorldSuggestion(world,message.plan_suggestion_id,conversation,message.turn_id,
          message.revision,pointer,request.signal);
        if (request.signal.aborted) return;
        if (!isPlanAuthoredProposal(value) || basis.world_id!==world || basis.document_id!==documentId
          || basis.document_id!==value.origin.basis.document_id || basis.object_revision!==value.origin.basis.object_revision
          || basis.work_revision_id!==value.origin.basis.work_revision_id || basis.revision_n!==value.origin.basis.revision_n
          || basis.content_sha256!==value.origin.basis.content_sha256) throw new Error("Suggestion basis mismatch");
      } else {
        // Loading the transcript never opens a review or discloses its captured draft.
        const page=await getWorldAgentConversationHistory(world,{limit:1,beforeSequence:message.sequence+1,
          includeTurnCorrelation:true,signal:request.signal});
        if (request.signal.aborted) return;
        const turn=page.turns[0], original=message.provenance?.primary_work;
        value=turn?.plan_proposal;
        if (page.world_id!==world || page.conversation_state!=="active" || page.pointer_revision!==pointer
          || page.conversation_id!==conversation || page.active_conversation_id!==conversation
          || page.turns.length!==1 || !turn || turn.lifecycle_status!=="completed"
          || turn.turn_id!==message.turn_id || turn.sequence!==message.sequence
          || turn.user_text!==message.user_text || turn.assistant_text!==message.assistant_text
          || !("idempotency_key" in turn) || turn.idempotency_key!==message.idempotency_key
          || turn.provenance.surface_id!=="plan" || turn.provenance.world_id!==world
          || !isPlanAuthoredProposal(value) || !original || !matchesBasis(original,value.origin.basis)
          || !matchesBasis(turn.provenance.primary_work,value.origin.basis)) throw new Error("Suggestion mismatch");
      }
      if (value.origin.action_id!==message.plan_suggestion_id
        || value.origin.expected_turn_revision+1!==message.revision
        || value.origin.turn_id!==message.turn_id || value.origin.conversation_id!==conversation
        || value.origin.idempotency_key!==message.idempotency_key || value.capture.world_id!==world
        || value.capture.document_id!==documentId || !await planProposalDigestsBound(value)) throw new Error("Suggestion mismatch");
      if (!request.signal.aborted) setProposal(value);
    } catch {
      if (!request.signal.aborted) setError("Buddy couldn’t verify this saved suggestion.");
    } finally {
      if (!request.signal.aborted) { reading.current=null;setLoading(false); }
    }
  }

  if (!proposal && outcome) return null;
  if (!proposal) return <>
    <button type="button" disabled={loading} onClick={()=>void open()}>
      {loading ? "Checking suggestion…" : "Review Adventure suggestion"}
    </button>
    {error && <p role="status">{error}</p>}
  </>;
  const namespace=planThreadNamespace(world,documentId);
  return <Review proposal={proposal} bridge={bridge} disabled={false} onVisible={()=>{}}
    onTerminal={onTerminal}
    identity={{idempotencyKey:message.idempotency_key,conversationId:conversation,pointerRevision:pointer}}
    expectedBinding={{worldId:world,documentId,threadId:conversation,namespace}}
    getBinding={()=>({mounted:active.current,verifiedWorldId:world,activeThreadId:conversation,
      scope:{campaignId:namespace,surfaceId:"plan",sessionNumber:null,documentId}})}/>;
}
