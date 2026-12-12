import type {PdfLocator} from "./retainedPdfRegions";

/** Native Core records, not the classic WorldGraphProjection dialect. */
export type InspectionScope={managed_world_id:string;scope_mode:'world'|'campaign';campaign_id:string|null};
export type InspectionPin=InspectionScope&{native_world_id:string;binding_version:number;revision_id:string};
export type NativeAssertion={assertion_id:string;subject_entity_id:string;predicate:string;
 value:{kind:'literal';value:unknown}|{kind:'term_ref';term:string}|{kind:'entity_ref';entity_id:string};
 metadata:{scope:{axis:string;value:string}[];visibility:unknown;epistemic_basis:string;claim_mode:string;
 standing?:string|null;lifecycle?:'active'|'retracted'|null;evidence_ref_ids:string[];temporal_scope:unknown;domain_metadata:unknown[]}};
export type NativeGraphCatalog={schema:'dmb_native_graph_catalog_v1';scope:InspectionPin;
 catalogue:{identity:{space_id:string;revision_id:string};entities:{entity_id:string}[];
 admitted_assertion_ids:string[];completeness:{status:'complete'|'partial';reason:string|null};
 request_sha256:string;result_digest:string};assertions:NativeAssertion[]};
export type InspectionSelection={kind:'entity';entity_id:string}|{kind:'source';assertion_id:string;evidence_ref_id:string};
export type TaggedDocument={document_id:string;title:string};
export type VisualEvidenceRegion = {
 region_id: string; kind: "visible_text" | "observation"; text: string;
 left: number; top: number; right: number; bottom: number;
};
export type GraphDepiction = {
 asset_id: string; content_sha256: string; media_type: string; width: number; height: number;
 visual_state?: "pending" | "running" | "complete" | "failed" | null;
 visual_width?: number | null; visual_height?: number | null;
 visual_regions?: VisualEvidenceRegion[] | null;
};
export type NativeGraphEntity={schema:'dmb_native_graph_entity_v1';scope:InspectionPin;tagged_documents?:TaggedDocument[];depictions?:GraphDepiction[];map_evidence_regions?:Record<string,string>;entity:{found:boolean;
 assertions:NativeAssertion[];evidence:{evidence_ref_id:string;evidence_role:string}[];
 completeness:{status:'complete'|'partial';reason:string|null}}};
export type NativeGraphSource={schema:'dmb_native_graph_source_v1';scope:InspectionPin;source:{status:'available';
 text:string;source_artifact_id:string;source_revision_id:string;body_sha256:string;span_sha256:string;
 span_start_byte:number;span_end_byte:number;source_authority_epoch:number}};

/** Exact transport pin shared by native object and source inspection. */
export const sameInspectionPin=(a:InspectionPin,b:InspectionPin)=>a.managed_world_id===b.managed_world_id&&a.native_world_id===b.native_world_id&&a.revision_id===b.revision_id&&a.binding_version===b.binding_version&&a.scope_mode===b.scope_mode&&a.campaign_id===b.campaign_id;

export type NativeGraphObjectIndex = {
 schema: 'dmb_native_graph_objects_v1';
 scope: InspectionPin;
 identity: NativeGraphCatalog['catalogue']['identity'];
 completeness: NativeGraphCatalog['catalogue']['completeness'];
 connections: number;
 objects: {id: string; names: string[]}[];
};

/** Reuse the native catalogue admission check across inspection entry points. */
export function isObjectIndexForWorld(packet:NativeGraphObjectIndex,worldId:string):boolean {
 return packet.schema==='dmb_native_graph_objects_v1'&&packet.scope.managed_world_id===worldId&&packet.scope.scope_mode==='world'&&packet.scope.campaign_id===null&&packet.identity.space_id===packet.scope.native_world_id&&packet.identity.revision_id===packet.scope.revision_id;
}

export type NativeGraphPdfRegion={schema:"dmb_native_graph_pdf_region_v1";scope:InspectionPin;
 evidence_ref_id:string;region:PdfLocator;png_base64:string};

export type NativeGraphChronology = {schema:"dmb_native_graph_chronology_v1";scope:InspectionPin;assertions:NativeAssertion[];completeness:{status:"complete"|"partial"}};
