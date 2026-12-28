import {sameInspectionPin,type InspectionPin,type NativeAssertion,type NativeGraphEntity} from '../api/nativeGraphInspection';
import {inspectNativeGraph} from '../api/liveApi';
import type {CitationChoice} from '../planSurface/components/SourceCitationEvidence';

/** One source may support several records; that is not independent corroboration. */
export type EvidenceChoices = (records: readonly NativeAssertion[]) => CitationChoice[];

export function createEvidenceChoices(detail: NativeGraphEntity, entityOnly: boolean): EvidenceChoices {
 if (entityOnly) return () => [];
 const supporting=new Set(detail.entity.evidence.filter(e=>e.evidence_role==='support').map(e=>e.evidence_ref_id));
 return records => evidenceForRecords(detail, supporting, records);
}

function evidenceForRecords(detail: NativeGraphEntity, supporting: ReadonlySet<string>, records: readonly NativeAssertion[]) {
 const seen=new Set<string>();
 const choices:CitationChoice[]=[];
 for(const assertion of records) for(const id of assertion.metadata.evidence_ref_ids) {
  if(!supporting.has(id)||seen.has(id)) continue;
  seen.add(id);
  const region = detail.map_evidence_regions?.[id];
  if (typeof region === "string" && /^[a-f0-9]{64}$/.test(region)) {
   const query = new URLSearchParams({
    world: detail.scope.managed_world_id, node: assertion.subject_entity_id, region,
   });
   choices.push({key:id,number:choices.length+1,title:'Map evidence',label:'Open supporting map region',kind:'passage',
    load:async()=>({title:'Map evidence',content:'',mapRegionHref:`/graph?${query}`})});
   continue;
  }
  choices.push({key:id,number:choices.length+1,title:'Supporting source · exact excerpt',label:'Read supporting source',kind:'passage',load:()=>readGraphEvidence(detail.scope,assertion.assertion_id,id)});
 }
 return choices;
}

/** Resolve exactly one supporting passage with the Graph reader's current access checks. */
export async function readGraphEvidence(scope:InspectionPin,assertion:string,id:string){
   const packet=await inspectNativeGraph(scope,{kind:'source',assertion_id:assertion,evidence_ref_id:id});
   if(!sameInspectionPin(packet.scope,scope)) throw new Error('Source unavailable');
   if(packet.schema==='dmb_native_graph_pdf_region_v1' && packet.evidence_ref_id===id &&
      Number.isInteger(packet.region.page) && packet.region.page>0 && /^[A-Za-z0-9+/]+={0,2}$/.test(packet.png_base64)) {
    return {title:`PDF evidence · Page ${packet.region.page}`,pngBase64:packet.png_base64};
   }
   if(packet.schema!=='dmb_native_graph_source_v1'||packet.source.status!=='available') throw new Error('Source unavailable');
   return {evidenceRef:"evidence_ref_id" in packet.source?packet.source.evidence_ref_id:undefined,
     content:packet.source.text, title:'Supporting source · exact excerpt', pagePin:{
     world:scope.managed_world_id,source:packet.source.source_revision_id,digest:packet.source.body_sha256,start:packet.source.span_start_byte,
   }};
}
