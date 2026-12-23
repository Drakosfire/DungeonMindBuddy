import {AdventureIdeas} from "./AdventureIdeas";
import {isSessionSummary} from '../../shared/surfaceEvidenceProtocol';
import {sessionSummaryMarkdown} from '../../shared/sessionEvidenceCitation';
import type {SavedCitationPreview} from '../../api/savedCitationPreview';
import {canonical,isRelatedPageClaim} from '../../shared/sourcePassageProtocol';
import {WorldPlanAgentAnswer} from './WorldPlanAgentAnswer';
import {SourceCitationEvidence} from './SourceCitationEvidence';
import {isSessionPreview} from "../../shared/sessionRecordClaim";
import {sessionRecordChoice,nativeChoices,nativeSavedChoices,relatedPageChoice} from './sourceCitationReads';

/** Retained display metadata; executable work and admission stay in full history. */
export function SavedCitationAnswer({preview,answer,worldId,turnId,evidenceScope,warmFirst,preserveReply}:{preserveReply?:boolean;evidenceScope?:string;warmFirst?:boolean;preview:SavedCitationPreview;answer:string;worldId:string;turnId:string}) {
  if(preview?.status!=='ready'||preview.answer_segments.map(s=>s.text).join('\n')!==answer)return <WorldPlanAgentAnswer conversationReply={!preserveReply} answer={answer}/>;
  if (preview.surface_id !== "build" && preview.answer_segments.length
    && preview.answer_segments.every(segment => segment.kind === "proposal")) {
    return <AdventureIdeas segments={preview.answer_segments}/>;
  }
  const sessions=new Set(preview.answer_segments.flatMap((s,i)=>isSessionPreview(s,worldId)?[i]:[]));
  let next=0;
  const displaySegments:string[]=[],targets:string[]=[];
  const statements=preview.answer_segments.map((segment,index)=>{
    if(isSessionSummary(segment)) {
      const summary=sessionSummaryMarkdown(segment,worldId,next+1);
      next=summary.nextNumber-1;displaySegments.push(summary.text);targets.push(...summary.targets);
      return {text:summary.text,choices:[]};
    }
    displaySegments.push(segment.text);
    return {text:segment.text,choices:[
    ...nativeChoices(preview,worldId,turnId,index),
    ...(isSessionPreview(segment,worldId)?[sessionRecordChoice(segment,turnId,index,sessions)]:[]),
    ...(isRelatedPageClaim(segment,worldId)?[relatedPageChoice(segment,worldId,turnId,index)]:[]),
    ...(preview.source_basis?nativeSavedChoices(preview,preview.source_basis,worldId,turnId,index):[]),
  ].map(choice=>({...choice,segmentIndex:index,number:++next}))};});
  return <SourceCitationEvidence preserveReply={preserveReply} clearOnHide evidenceScope={evidenceScope} warmFirst={warmFirst} identity={canonical([worldId,turnId,preview])} statements={statements}
    answer={displaySegments.join("\n")} displaySegments={displaySegments} allowedInternalLinks={targets}/>;
}
