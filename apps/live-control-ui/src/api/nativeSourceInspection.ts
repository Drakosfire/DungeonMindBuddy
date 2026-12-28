import {exact} from '../shared/sourcePassageProtocol';
import type {InspectionPin} from './nativeGraphInspection';
export type NativeSourceMetadata={
 source_artifact:{source_artifact_id:string;source_classification:string};
 source_revision:{source_revision_id:string;content_sha256:string};evidence_ref_ids:string[];
 origin:{namespace:string;object_id:string;revision_id:string}|null;
 navigation:{label:string|null;kind:'recap'|'worldbuilding'|'other';campaign_id:string|null;
 session_id:string|null;status:'available'|'unavailable';metadata_revision:string|null;
 origin_matches_current_metadata:boolean|null};
};
export type NativeSourceCatalog={schema:'dmb_native_source_catalog_v1';scope:InspectionPin;
 catalogue:{space_id:string;revision_id:string;source_authority_epoch:number;
 sources:NativeSourceMetadata[];complete:boolean};navigation_complete:boolean};
export type NativeSourceSelection={source_artifact_id:string;source_revision_id:string;evidence_ref_id:string;include_recap_passages?:boolean;include_sections?:boolean};
export type AuthoredRecapPassage={evidence_ref_id:string;section_id:string;byte_start:number;byte_end:number};
export type NativeSourceSection={section_id:string;label:string;line_start:number;line_end:number;char_start:number;char_end:number};
export type NativeSourceSections={selector_policy:'markdown_sections_v1';sections:NativeSourceSection[]};
export type IndexedSourceSection=NativeSourceSection & {startUtf16:number;endUtf16:number};
/** Verify native code-point offsets and retain JS string boundaries for display. */
export function indexNativeSourceSections(value:unknown,body:string):IndexedSourceSection[]|null {
 if(!exact(value,['selector_policy','sections'])||value.selector_policy!=='markdown_sections_v1'||!Array.isArray(value.sections)||!value.sections.length)return null;
 // Match Python splitlines(keepends=True), without parsing Markdown again.
 const lines=body.matchAll(/[^\n\r\v\f\x1c-\x1e\x85\u2028\u2029]*(?:\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]|$)/gu);
 const indexed:IndexedSourceSection[]=[];
 let line=0,char=0,offset=0;const ids=new Set<string>();
 for(const section of value.sections){
  if(!exact(section,['section_id','label','line_start','line_end','char_start','char_end'])
   ||typeof section.section_id!=='string'||!(/^[a-f0-9]{64}$/).test(section.section_id)||ids.has(section.section_id)
   ||typeof section.label!=='string'||!section.label.trim()
   ||!['line_start','line_end','char_start','char_end'].every(k=>Number.isSafeInteger(section[k]))
   ||section.line_start!==line+1||Number(section.line_end)<Number(section.line_start)
   ||section.char_start!==char||Number(section.char_end)<=char)return null;
  const startUtf16=offset;
  while(line<Number(section.line_end)){
   const next=lines.next();
   if(next.done||!next.value[0])return null;
   const text=next.value[0];
   offset+=text.length;
   for(const _ of text)char++;
   line++;
  }
  if(char!==section.char_end)return null;
  ids.add(section.section_id);
  indexed.push({...section as NativeSourceSection,startUtf16,endUtf16:offset});
 }
 return offset===body.length?indexed:null;
}
export type NativeSourceBody={section_catalog:NativeSourceSections|null;schema:'dmb_native_source_body_v1';scope:InspectionPin;
 authored_recap_passages?:AuthoredRecapPassage[];
 source:{status:'available';source_artifact_id:string;source_revision_id:string;
 body_text:string;body_sha256:string;evidence_ref_id:string;source_authority_epoch:number}};

export type NativeSourceDocument = {
 schema: 'dmb_native_source_document_v1';
 scope: InspectionPin;
 title: string;
 source: NativeSourceBody['source'];
};

export type PublishedNativeRecap = {
 evidence_ref_ids: string[];
 schema: 'dmb_native_published_recap_v1';
 scope: InspectionPin;
 campaign_id: string;
 session_id: string;
 source: NativeSourceBody['source'];
};
