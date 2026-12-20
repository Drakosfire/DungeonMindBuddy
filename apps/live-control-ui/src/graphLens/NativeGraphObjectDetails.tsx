import { memo, useMemo } from "react";
import { MatchingBuildPageLink } from "./MatchingBuildPageLink";
import {assertionStatus} from './nodeExplorerModel';
import {type NativeAssertion,type NativeGraphEntity} from '../api/nativeGraphInspection';
import {createEvidenceChoices, type EvidenceChoices} from './nativeObjectEvidence';
import {nativeObjectSubjectKey,projectNativeObject} from './nativeObjectProjection';
import {SourceCitationEvidence} from '../planSurface/components/SourceCitationEvidence';
import {NativeObjectStatblock} from './NativeObjectStatblock';

export const NativeGraphObjectDetails = memo(function NativeGraphObjectDetails({detail,entityId,label,labels=new Map<string,string>([[entityId,label]]),inlineHost,onPageOpen,onInlineOpened,entityOnly=false}:{detail:NativeGraphEntity;entityId:string;label:string;labels?:Map<string,string>;inlineHost?:HTMLElement;onPageOpen?:()=>void;onInlineOpened?:()=>void;entityOnly?:boolean}) {
 const projection=projectNativeObject({kind:"admitted-native",entityId,pin:detail.scope},detail);
 const choicesFor = useMemo(() => createEvidenceChoices(detail, entityOnly), [detail, entityOnly]);
 return <>
  <h3>{label}</h3>
  {!detail.entity.found?<p>This object is unavailable in the selected revision.</p>:<>
   {!entityOnly && detail.scope.scope_mode === "world" && label !== entityId &&
    <MatchingBuildPageLink worldId={detail.scope.managed_world_id} label={label} onOpen={onPageOpen} />}
   {entityOnly?<p>Source excerpts and linked statblocks are not available in the hosted explorer yet.</p>:<NativeObjectStatblock key={JSON.stringify([detail.scope,entityId])} pin={detail.scope} entityId={entityId} inlineHost={inlineHost} onInlineOpened={onInlineOpened}/>}
   {detail.entity.completeness.status!=='complete'?<p role="status">Some records are unavailable.</p>:null}
   {!detail.entity.assertions.length?<p>No admitted records for this object in this view.</p>:null}
   {projection.records.map(a=><NativeRecord key={`${entityId}:${a.assertion_id}`} assertion={a} detail={detail} choicesFor={choicesFor} labels={labels} entityOnly={entityOnly}/>)}
  </>}
 </>;
});

function valueText(a:NativeAssertion,labels:Map<string,string>):string {
 const v=a.value;
 return v.kind==='entity_ref' ? labels.get(v.entity_id)??v.entity_id
  :v.kind==='term_ref' ? v.term :typeof v.value==='string' ? v.value :JSON.stringify(v.value);
}
function NativeRecord({assertion:a,detail,choicesFor,labels,entityOnly}:{choicesFor:EvidenceChoices;assertion:NativeAssertion;detail:NativeGraphEntity;labels:Map<string,string>;entityOnly:boolean}) {
 const choices=choicesFor([a]);
 const text=`${labels.get(a.subject_entity_id)??a.subject_entity_id} · ${a.predicate.split(':').at(-1)!.replaceAll('_',' ')}: ${valueText(a,labels)}`;
 return <section aria-label="Reviewed Graph record">
  <p>{assertionStatus(a)}</p>
  {entityOnly?<p>{text}</p>:<SourceCitationEvidence identity={JSON.stringify([nativeObjectSubjectKey({kind:"admitted-native",entityId:a.subject_entity_id,pin:detail.scope}),a.assertion_id])}
   statements={[{text,choices}]}/> }
  <details><summary>Record qualifications</summary><pre>{JSON.stringify(a.metadata,null,2)}</pre></details>
 </section>;
}
