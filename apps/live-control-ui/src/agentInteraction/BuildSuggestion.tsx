import {useEffect,useLayoutEffect,useState} from "react";
import {readBuildSuggestion,type BuildProposalRecord} from "../api/buildDocumentProposalApi";
import type {VariantPagePlacement} from "./ConversationDraftEditor";
import type {BuildSuggestionReference} from "../api/conversationLibraryApi";
import {BuildPageProposal} from "../buildSurface/BuildPageProposal";
import {BuildProposalCitations,BuildPrompt} from "../planSurface/components/BuildProposalEvidence";

export function BuildSuggestion({world,conversation,pointer,message,target,onDraft,close}:{
  world:string; conversation:string; pointer:number; message:BuildSuggestionReference; target:VariantPagePlacement;
  onDraft:(key:string,editing:boolean)=>void; close:()=>void;
}) {
  const [proposal,setProposal]=useState<BuildProposalRecord>();
  const [outcome,setOutcome]=useState<"applied"|"discarded"|"inserted">();
  const [failed,setFailed]=useState(false);
  const {documentId,bridge}=target;
  const {action,turn,revision,pageRevision,contentSha256}=message;
  useLayoutEffect(()=>{
    if (failed || outcome) return;
    const key="build-review:"+turn;
    onDraft(key,true);
    return ()=>onDraft(key,false);
  },[turn,onDraft,failed,outcome]);

  useEffect(()=>{
    const controller=new AbortController();
    const {signal}=controller;
    async function open() {
      await Promise.resolve();
      if (signal.aborted || !action) return;
      try {
        const {record,review_state}=await readBuildSuggestion({
          world,conversation,turn,revision,action,documentId,pointer,
          pageRevision,contentSha256,
        },signal);
        if (signal.aborted) return;
        if (review_state==="applied" || review_state==="discarded") setOutcome(review_state);
        else if (record.inserted_in_draft) setOutcome("inserted");
        else setProposal(record);
      } catch {
        if (!signal.aborted) setFailed(true);
      }
    }
    void open();
    return ()=>controller.abort();
  },[action,world,conversation,turn,revision,documentId,pointer,pageRevision,contentSha256]);

  if (outcome) return <p role="status">{outcome==="discarded" ? "Suggestion discarded."
    : outcome==="inserted" ? "Inserted into the draft." : "Suggestion applied to the page."}</p>;
  return <>
    {failed ? <p role="status">Buddy couldn’t verify this saved suggestion.</p>
      : !proposal ? <p role="status">Checking suggestion…</p>
      : <BuildPageProposal record={proposal} bridge={bridge}
          sourceKey={JSON.stringify([world,documentId])} requestKey={1}
          inspector={<BuildPrompt record={proposal}/>} citations={<BuildProposalCitations record={proposal}/>}
          onStatus={()=>{}} onComplete={setOutcome}/>}
    <button type="button" onClick={close}>Close suggestion review</button>
  </>;
}
