import { assertionPdfCitationId, parseAssertionPdfCitationId, parseSavedTextCitationId } from "../../tiptap/references/runbookReferences";
import {getNativeRelatedRecaps, readNativeRecapPage} from "../../api/liveApi";
import {sameInspectionPin, type InspectionPin} from "../../api/nativeGraphInspection";
import {sessionSources,type SessionPreview} from "../../shared/sessionRecordClaim";
import {apiFetch,getAgentSavedSection} from '../../api/liveApi';
import {readSavedSourcePage, savedSourceSections} from './savedSourceSections';
import {isSavedSectionTargets} from './BuildSavedSectionEvidence';
import {getAgentNativeAssertionSource,getAgentNativeSourceClause,getAgentSourcePassage,getAgentNativeSourceSection,getAgentNativeBodyExcerpt,getAgentRelatedPage} from '../../api/liveApi';
import type {NativeBodyExcerptCitationV1,WorldBuildSourceCompletion,SurfaceSourceCompletionV1,SurfaceEvidenceCompletion,SurfaceEvidenceCompletionV3,SurfaceEvidenceCompletionV5,SurfaceEvidenceCompletionV6,SurfaceEvidenceCompletionV7,SurfaceNativeCompletionV1} from '../../api/types';
import {exact,canonical} from '../../shared/sourcePassageProtocol';
import type {CitationChoice} from './SourceCitationEvidence';
export type PassageCompletion=WorldBuildSourceCompletion|SurfaceSourceCompletionV1|SurfaceEvidenceCompletion|SurfaceNativeCompletionV1;
async function hash(content:string){
  const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(content));
  return Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
}

function savedTextReference(kind:'passage'|'excerpt',turnId:string,index:number) {
  const id = `${kind}_${turnId}_${index}`;
  return parseSavedTextCitationId(id) ? `[Read supporting passage](#dmb-ref:citation:${id})` : undefined;
}

async function readRelatedPassages(worldId:string,turnId:string,readId:string,citationIndex:number,
  expected?:{title:string;passages:unknown}) {
  const result = await getAgentRelatedPage(worldId, turnId, readId, citationIndex);
  if (!exact(result, ['schema','world_id','turn_id','read_id','segment_index','title','passages','excerpts'])
    || result.schema !== 'dmb_agent_related_page_passage_read_v1' || result.world_id !== worldId
    || result.turn_id !== turnId || result.read_id !== readId || result.segment_index !== citationIndex
    || typeof result.title !== 'string' || !result.title.trim() || !Array.isArray(result.excerpts)
    || !Array.isArray(result.passages) || !result.passages.length || result.passages.length !== result.excerpts.length) {
    throw new Error('Saved related passage binding differs');
  }
  if (expected && (result.title !== expected.title || canonical(result.passages) !== canonical(expected.passages))) {
    throw new Error('Related passage differs from the pinned claim');
  }
  const encoder = new TextEncoder();
  const passages = result.passages;
  const excerpts = await Promise.all(result.excerpts.map(async (text, index) => {
    const passage = passages[index];
    if (typeof text !== 'string' || !text || !exact(passage, ['start_byte','end_byte','content_sha256'])
      || typeof passage.start_byte !== 'number' || !Number.isSafeInteger(passage.start_byte) || passage.start_byte < 0
      || typeof passage.end_byte !== 'number' || !Number.isSafeInteger(passage.end_byte)
      || encoder.encode(text).length !== passage.end_byte - passage.start_byte || await hash(text) !== passage.content_sha256) {
      throw new Error('Saved related passage content differs');
    }
    return text;
  }));
  return {content: excerpts.join('\n\n'), title: result.title};
}

export async function readSavedTextCitation(worldId:string, refId:string) {
  const target = parseSavedTextCitationId(refId);
  if (!target) throw new Error('Invalid saved passage reference');
  if (target.kind === 'section') {
    const source = await readSavedSourcePage(worldId, target.documentId);
    if (source.sha256 !== target.sha256 || await hash(source.markdown) !== target.sha256) {
      throw new Error('This source changed after the passage was attached. Open the saved document to find the current text.');
    }
    const section = savedSourceSections(source.markdown, source.title)[target.index];
    if (!section) throw new Error('Saved source section is unavailable');
    return section;
  }
  const {turnId,citationIndex} = target;
  if (target.kind === 'related') return readRelatedPassages(worldId,turnId,target.readId,citationIndex);
  if (target.kind === 'passage') {
    const result = await getAgentSourcePassage(worldId,turnId,citationIndex);
    const receipt = result.citation?.receipt;
    if (result.schema !== 'dmb_agent_source_passage_read_v1' || result.target?.schema !== 'dmb_agent_source_passage_open_target_v1'
      || result.target.kind !== 'source_passage' || result.target.world_id !== worldId || result.target.turn_id !== turnId
      || result.target.citation_index !== citationIndex || receipt?.outcome !== 'enough'
      || receipt.evidence_sufficiency_status !== 'sufficient' || receipt.truncated !== false || typeof result.content !== 'string'
      || !result.content || [...result.content].length !== receipt.returned_chars || await hash(result.content) !== receipt.content_sha256) {
      throw new Error('Saved passage binding differs');
    }
    const title = 'source_name' in result.citation && typeof result.citation.source_name === 'string'
      ? result.citation.source_name : 'Supporting passage';
    return {content:result.content,title};
  }
  const result = await getAgentNativeBodyExcerpt(worldId,turnId,citationIndex);
  if (result.schema !== 'dmb_agent_native_body_excerpt_read_v2' || result.world_id !== worldId
    || result.turn_id !== turnId || result.citation_index !== citationIndex || typeof result.content !== 'string'
    || !result.content || await hash(result.content) !== result.citation?.excerpt_sha256) {
    throw new Error('Saved excerpt binding differs');
  }
  const title = typeof result.display_label === 'string' && result.display_label.trim()
    ? result.display_label : 'Supporting passage';
  return {content:result.content,title,pagePin:{
    world:worldId,source:result.citation.native_source_revision_id,digest:result.citation.content_sha256,
  }};
}
export function passageChoices(completion:PassageCompletion,worldId:string,turnId:string,segmentIndex?:number):CitationChoice[] {
  const seen=new Set<string>();
  const passages: CitationChoice[]=('source_citations' in completion ? completion.source_citations : []).flatMap((citation,index)=>{
    if(segmentIndex!==undefined && citation.segment_index!==segmentIndex)return [];
    const r=citation.receipt;
    const key=canonical([citation.segment_index,r.source_artifact_id,r.source_revision_id,r.content_sha256,r.line_start,r.line_end]);
    if(seen.has(key))return [];seen.add(key);
    const title='source_name' in citation ? `${citation.source_name} · ${r.line_start===null ? 'passage' : `lines ${r.line_start}–${r.line_end}`}` : `Passage ${index+1}`;
    return [{key:`passage:${index}`,retainText:true,number:index+1,segmentIndex:citation.segment_index,title,label:'source_name' in citation ? `Read ${title}` : `Read passage ${index+1}`,kind:'passage' as const,
      savedReferenceMarkdown:savedTextReference('passage',turnId,index),load:async()=>{
      const result=await getAgentSourcePassage(worldId,turnId,index);
      if(!exact(result,['schema','target','citation','content']) || result.schema!=='dmb_agent_source_passage_read_v1'
        || !exact(result.target,['schema','kind','world_id','turn_id','citation_index'])
        || result.target.schema!=='dmb_agent_source_passage_open_target_v1' || result.target.kind!=='source_passage'
        || result.target.world_id!==worldId || result.target.turn_id!==turnId || result.target.citation_index!==index
        || canonical(result.citation)!==canonical(citation) || typeof result.content!=='string'
        || [...result.content].length!==r.returned_chars || await hash(result.content)!==r.content_sha256)throw new Error('Source binding differs');
      return result.content;
    }}];
  });
  const pages: CitationChoice[]=completion.answer_segments.flatMap((segment,index)=>{
    if(segment.kind!=='related_page_claim' || segmentIndex!==undefined && index!==segmentIndex)return [];
    return [{...relatedPageChoice(segment,worldId,turnId,index),number:('source_citations' in completion ? completion.source_citations.length : 0)+index+1}];
  });
  return [...passages,...pages];
}
/** Shared saved-page reader; lightweight presentation never grants read authority. */
export function sessionRecordChoice(segment:SessionPreview,turn:string,index:number,positions:ReadonlySet<number>):CitationChoice {
  const {world_id:world,read_id:read,source,ended_at:ended}=segment;
  const title=`${sessionSources[source]} · ${segment.title} · ${ended.slice(0,10)}`;
  const linked=positions.size>1;
  return {sessionSource:sessionSources[source],key:`session:${read}:${index}`,title,label:`Read ${title}`,number:index+1,segmentIndex:index,
    kind:"passage",load:async()=>{
      const result=await apiFetch<unknown>(`/api/live/agent/worlds/${encodeURIComponent(world)}/conversation/turns/${encodeURIComponent(turn)}/session-records/${index}/${encodeURIComponent(read)}?include_context=true${linked?"&include_related=true":""}`);
      const fields=["world_id","turn_id","segment_index","read_id","source","title","ended_at","quote","record_sha256"];
      if(linked)fields.push("related_indices");
      if(!(exact(result,fields)||exact(result,[...fields,"passage_context"]))
        ||result.world_id!==world||result.turn_id!==turn||result.segment_index!==index||result.read_id!==read
        ||result.source!==source||result.title!==segment.title||result.ended_at!==ended
        ||result.record_sha256!==segment.record_sha256||typeof result.quote!=="string"||!result.quote.trim()
        ||await hash(result.quote)!==segment.quote_sha256)throw new Error("Session quotation differs");
      const related=linked ? result.related_indices : [];
      if(!Array.isArray(related)||!related.every((i,j)=>positions.has(i)&&i!==index&&(!j||i>related[j-1])))
        throw new Error("Invalid related session positions");
      const opened={title,content:result.quote,related};
      if (!("passage_context" in result)) return opened;
      const context=result.passage_context;
      if (typeof context!=="string" || Array.from(context).length>256 ||
          (source!=="prepared_roster" && source!=="scene_note")) throw new Error("Invalid session context");
      const start=context.indexOf(result.quote);
      if (start<0 || start!==context.lastIndexOf(result.quote)) throw new Error("Ambiguous session quote");
      return {...opened,sessionContext:{
        before:context.slice(0,start),after:context.slice(start+result.quote.length),
      }};
    }};
}

export function relatedPageChoice(segment:Extract<import('../../api/types').WorldBuildRelatedPageCompletionV1['answer_segments'][number],{kind:'related_page_claim'}>,worldId:string,turnId:string,index:number):CitationChoice {
    const page=segment.page;
    const title=`${page.title} · saved revision ${page.registry_revision}`;
    const passages=segment.passages ?? [];
    const refId = `related_${turnId}_${segment.read_id}_${index}`;
    return {key:`related:${segment.read_id}:${index}`,retainText:passages.length>0,number:index+1,segmentIndex:index,
      savedReferenceMarkdown: passages.length && parseSavedTextCitationId(refId)
        ? `[Read supporting passage](#dmb-ref:citation:${refId})` : undefined,
      title,label:`${passages.length ? 'Read supporting passage' : 'Read full document'} · ${title}`,
      kind:passages.length ? 'passage' : 'document',load:async()=>{
        if(page.world_id!==worldId)throw new Error('Related page World differs');
        if(passages.length)return (await readRelatedPassages(worldId,turnId,segment.read_id,index,{title,passages})).content;
        const result=await getAgentRelatedPage(worldId,turnId,segment.read_id);
        if(!exact(result,['schema','world_id','turn_id','read_id','page','markdown'])
          || result.schema!=='dmb_agent_related_page_read_v1' || result.world_id!==worldId || result.turn_id!==turnId
          || result.read_id!==segment.read_id || canonical(result.page)!==canonical(page)
          || typeof result.markdown!=='string' || await hash(result.markdown)!==page.content_sha256)throw new Error('Related page binding differs');
        return result.markdown;
      }};
}

// A writer can cite a smaller range from an authorized full-document read.
export function bodyCitationTitle(citation:NativeBodyExcerptCitationV1) {
  if(citation.selector_policy!=='native_full_document_v1' || citation.excerpt_sha256===citation.content_sha256)
    return citation.section_title;
  const {line_start:start,line_end:end}=citation;
  return start===end ? `Line ${start}` : `Lines ${start}–${end}`;
}

export function nativeChoices(completion:Partial<Pick<SurfaceEvidenceCompletionV3,"native_source_citations"> & Pick<SurfaceEvidenceCompletionV5,"native_body_citations"> & Pick<SurfaceEvidenceCompletionV6,"native_clause_citations"> & Pick<SurfaceEvidenceCompletionV7,"native_assertion_citations">>,worldId:string,turnId:string,segmentIndex:number):CitationChoice[] {
  const sections=(completion.native_source_citations??[]).flatMap((citation,index)=>citation.segment_index!==segmentIndex ? [] : [{
    key:`section:${index}`,retainText:true,number:index+1,title:`${citation.source_name} · ${citation.section_title}`,
    label:`${citation.source_name} · ${citation.section_title}`,kind:'section' as const,load:async()=>{
      const result=await getAgentNativeSourceSection(worldId,turnId,index);
      if(!exact(result,['schema','world_id','turn_id','citation_index','citation','content'])
        || result.schema!=='dmb_agent_native_source_section_read_v1' || result.world_id!==worldId
        || result.turn_id!==turnId || result.citation_index!==index || canonical(result.citation)!==canonical(citation)
        || typeof result.content!=='string' || !result.content || await hash(result.content)!==citation.excerpt_sha256)throw new Error('Source section binding differs');
      return result.content;
    },
  }]);
  return [...sections,...(completion.native_body_citations??[]).flatMap((citation,index)=>citation.segment_index!==segmentIndex?[]:[{
    pagePin:{world:worldId,source:citation.native_source_revision_id,digest:citation.content_sha256},key:`body:${index}`,retainText:true,number:sections.length+index+1,resolveTitle:true,title:`Source · ${bodyCitationTitle(citation)}`,
      label:`Read source · ${bodyCitationTitle(citation)}`,kind:'section' as const,
      savedReferenceMarkdown:savedTextReference('excerpt',turnId,index),load:async()=>{
      const result=await getAgentNativeBodyExcerpt(worldId,turnId,index);
      if(!exact(result,['schema','world_id','turn_id','citation_index','citation','content','display_label'])
        || result.schema!=='dmb_agent_native_body_excerpt_read_v2' || result.world_id!==worldId
        || result.turn_id!==turnId || result.citation_index!==index || canonical(result.citation)!==canonical(citation)
        || (result.display_label!==null && (typeof result.display_label!=='string' || !result.display_label.trim()))
        || typeof result.content!=='string' || !result.content || await hash(result.content)!==citation.excerpt_sha256)
        throw new Error('Source excerpt binding differs');
      return result.display_label===null ? result.content : {content:result.content,title:`${result.display_label} · ${bodyCitationTitle(citation)}`};
    },
  }]),...(completion.native_clause_citations??[]).flatMap((citation,index)=>citation.segment_index!==segmentIndex?[]:[{
    key:`statement:${index}`,retainText:true,number:sections.length+index+1,title:`Source statement · ${citation.campaign_id}`,
    label:`Read source statement · ${citation.campaign_id}`,kind:'section' as const,load:async()=>{
      const result=await getAgentNativeSourceClause(worldId,turnId,index);
      if(!exact(result,['schema','world_id','turn_id','citation_index','citation','content'])
        ||result.schema!=='dmb_native_statement_clause_read_v1'||result.world_id!==worldId||result.turn_id!==turnId
        ||result.citation_index!==index||canonical(result.citation)!==canonical(citation)||typeof result.content!=='string'
        ||new TextEncoder().encode(result.content).length!==citation.end_byte-citation.start_byte
        ||await hash(result.content)!==citation.clause_sha256)throw new Error('Native statement source binding differs');
      return result.content;
    },
  }]),...(completion.native_assertion_citations??[]).flatMap((citation,index)=>citation.segment_index!==segmentIndex?[]:[{
    pagePin:"region" in citation ? undefined : {world:worldId,source:citation.source_revision_id,digest:citation.body_sha256,start:citation.start_byte},key:`assertion:${index}`,retainText:!('region' in citation),number:sections.length+index+1,title:'Reviewed Graph · supporting source',label:'Read Graph assertion source',kind:'section' as const,
    savedReferenceMarkdown:'region' in citation && parseAssertionPdfCitationId(`pdf_${turnId}_${index}`)
      ? `[PDF page ${citation.region.page}](#dmb-ref:citation:${assertionPdfCitationId(turnId,index)})` : undefined,
    load:async()=>{
      const result=await getAgentNativeAssertionSource(worldId,turnId,index);
      if ('region' in citation) {
        if (!exact(result,['schema','world_id','turn_id','citation_index','citation','png_base64'])
          || result.schema!=='dmb_native_assertion_pdf_source_read_v1' || result.world_id!==worldId
          || result.turn_id!==turnId || result.citation_index!==index
          || canonical(result.citation)!==canonical(citation)
          || typeof result.png_base64!=='string' || !result.png_base64.startsWith('iVBORw0KGgo'))
          throw new Error('Native PDF assertion source binding differs');
        return {pngBase64:result.png_base64,title:`Supporting PDF · page ${citation.region.page}`};
      }
      if(!exact(result,['schema','world_id','turn_id','citation_index','citation','content'])
        ||result.schema!=='dmb_native_assertion_source_read_v1'||result.world_id!==worldId||result.turn_id!==turnId
        ||result.citation_index!==index||canonical(result.citation)!==canonical(citation)||typeof result.content!=='string'
        ||new TextEncoder().encode(result.content).length!==citation.end_byte-citation.start_byte
        ||await hash(result.content)!==citation.span_sha256)throw new Error('Native assertion source binding differs');
      return result.content;
    },
  }])];
}

/** Open only the section IDs accepted in the native completion, never today's page. */
export function nativeSavedChoices(completion:{surface_id:string;answer_segments:{kind:string;text:string;content_sha256?:string}[];saved_source_citations:SurfaceNativeCompletionV1['saved_source_citations']},
  basis:import('../../api/types').WorldBuildGraphReceiptV1['source_basis'],worldId:string,turnId:string,segmentIndex:number):CitationChoice[] {
  if(basis.world_id!==worldId||completion.surface_id!=='build')return [];
  return completion.saved_source_citations.filter(c=>c.segment_index===segmentIndex).flatMap(c=>c.section_event_ids.map(id=>({
    key:`saved-native:${segmentIndex}:${id}`,retainText:true,number:0,title:`Saved authored page · revision ${basis.registry_revision}`,
    label:'Read saved page source',kind:'section' as const,load:async()=>{
      if(await hash(completion.answer_segments[segmentIndex]!.text)!==c.text_sha256)throw new Error('Saved claim differs');
      const result=await getAgentSavedSection({world_id:worldId,turn_id:turnId,segment_index:segmentIndex,section_event_id:id});
      if(!exact(result,['schema','target','content'])||result.schema!=='dmb_saved_build_section_read_v1'
        ||!isSavedSectionTargets([result.target],basis,completion)||result.target.world_id!==worldId||result.target.turn_id!==turnId
        ||result.target.segment_index!==segmentIndex||result.target.section_event_id!==id||result.target.text_sha256!==c.text_sha256
        ||typeof result.content!=='string'||!result.content.trim()||await hash(result.content)!==result.target.excerpt_sha256)throw new Error('Saved native section binding differs');
      return result.content;
    },
  })));
}

export function nativeRecapChoices(
  completion: SurfaceEvidenceCompletion | SurfaceNativeCompletionV1,
  scope: InspectionPin, segmentIndex: number,
): CitationChoice[] {
  if (!("native_assertion_citations" in completion)) return [];
  return completion.native_assertion_citations.flatMap((citation, index) => {
    if ('region' in citation || citation.segment_index !== segmentIndex || citation.managed_world_id !== scope.managed_world_id
        || citation.native_world_id !== scope.native_world_id || citation.read_revision_id !== scope.revision_id) return [];
    return [{
      key: `native-recap:${index}`, number: 0, title: "Related session recap",
      label: "Open related session recap", kind: "section" as const,
      load: async () => {
        const discovered = await getNativeRelatedRecaps(scope, citation.assertion_id);
        const target = discovered.targets.find(row => row.selection.assertion_id === citation.assertion_id
          && row.selection.evidence_ref_id === citation.evidence_ref_id
          && row.source_artifact_id === citation.source_artifact_id
          && row.source_revision_id === citation.source_revision_id);
        if (!sameInspectionPin(discovered.scope, scope) || !target) throw new Error("Related recap unavailable");
        let content = "";
        let cursor: string | undefined;
        const seen = new Set<string>();
        do {
          const page = await readNativeRecapPage(scope, target.selection, cursor);
          if (!sameInspectionPin(page.scope, scope) || page.source.span_sha256 !== citation.span_sha256
              || page.source.body_sha256 !== citation.body_sha256 || page.source.source_revision_id !== citation.source_revision_id
              || page.source.source_artifact_id !== citation.source_artifact_id || !page.source.text) throw new Error("Related recap binding differs");
          content += page.source.text;
          cursor = page.next_continuation ?? undefined;
          if (new TextEncoder().encode(content).length > citation.end_byte - citation.start_byte
              || (cursor && seen.has(cursor))) throw new Error("Related recap pagination differs");
          if (cursor) seen.add(cursor);
        } while (cursor);
        if (await hash(content) !== citation.span_sha256) throw new Error("Related recap bytes differ");
        return content;
      },
    }];
  });
}
