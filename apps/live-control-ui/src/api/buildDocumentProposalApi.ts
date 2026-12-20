import { authenticatedApiFetch } from './liveApi';

export interface BuildProposalBasis {
  world_id: string; document_id: string; registry_revision: number; content_sha256: string;
  visibility: 'internal' | 'player_safe'; draft_sha256: string; caret: number;
  draft_generation: number; selection_generation: number; editor_sha256?: string | null;
  selection?: { end: number; text: string } | null;
}
export interface BuildPageBodyTarget { end: number }
export interface BuildPageEndTarget { end: number }
export interface BuildProseBoundaryTarget {
  schema: 'dmb_build_prose_boundary_target_v1';
  catalog_sha256: string;
  alias: string;
  operation: 'insert_before' | 'insert_after';
  from: number;
  to: number;
  before_text_sha256: string;
}

export function isBuildProseBoundaryTarget(value: unknown): value is BuildProseBoundaryTarget {
  if (!value || typeof value !== 'object' || Array.isArray(value) || Object.keys(value).length !== 7) return false;
  const target = value as Partial<BuildProseBoundaryTarget>;
  const digest = /^[a-f0-9]{64}$/;
  return target.schema === 'dmb_build_prose_boundary_target_v1'
    && (target.operation === 'insert_before' || target.operation === 'insert_after')
    && typeof target.alias === 'string' && /^passage[1-9][0-9]*:insert_(?:before|after)$/.test(target.alias)
    && target.alias.endsWith(`:${target.operation}`) && target.alias.length <= 128
    && typeof target.from === 'number' && Number.isSafeInteger(target.from) && target.from >= 0 && target.from === target.to
    && typeof target.catalog_sha256 === 'string' && digest.test(target.catalog_sha256)
    && typeof target.before_text_sha256 === 'string' && digest.test(target.before_text_sha256);
}
export interface BuildProposalRequest {
  page_body_offer?: BuildPageBodyTarget | null;
  page_end_offer?: BuildPageEndTarget | null;
  reference_image_id?: string;
  idempotency_key: string; conversation_id: string; expected_pointer_revision: number;
  basis: BuildProposalBasis; instruction: string; draft_markdown: string;
  origin?: { client_turn_id: string; durable_turn_id: string; turn_attempt: number; broker_operation_id: string; arguments_sha256: string } | null;
}
export interface BuildProposalRecord {
  schema_version: 'dmb_build_document_proposal_v1' | 'dmb_build_document_proposal_v3'; action_id: string;
  reservation: Omit<BuildProposalRequest, 'draft_markdown'> & {prose_target?: BuildProseBoundaryTarget};
  request_fingerprint: string; after_turn_sequence: number; revision: number;
  state: 'reserved' | 'authorized' | 'sdk_entered' | 'response_received' | 'proposed' | 'failed' | 'unknown';
  created_at: string; updated_at: string; claim_expires_at: string;
  authorization: null | { provider_attempt_id: string; provider: string; model: string; api_mode: string;
    payload_sha256: string; payload_utf8_bytes: number; evidence_id: string | null; serializer_version: string };
  proposal: null | { replacement_markdown: string; summary: string; assumptions: string[];
    recap_citations?: Array<{ excerpt_handle: string; read_event_id: string; section_id: string;
      excerpt_sha256: string; quote: string; supports: string }>;
    citations?: Array<{ read_id: string; quote: string; supports: string;
      page: Extract<import('./types').WorldBuildRelatedPageCompletionV1['answer_segments'][number],
        {kind:'related_page_claim'}>['page'] }>; target?: 'captured' | 'page_body' | 'page_end' | 'prose_target' | null };
  failure_code: string | null; inserted_in_draft: boolean;
}
const root = (world: string) => `/api/live/agent/worlds/${encodeURIComponent(world)}/build-proposals`;
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const { response } = await authenticatedApiFetch(path, init);
  if (!response.ok) throw new Error(`Build proposal unavailable (${response.status}). No new request was sent automatically.`);
  return response.json() as Promise<T>;
}
function checked(record: BuildProposalRecord, world: string, action?: string, conversation?: string) {
  const boundary = record.schema_version === 'dmb_build_document_proposal_v3';
  if ((!boundary && record.schema_version !== 'dmb_build_document_proposal_v1') || record.reservation.basis.world_id !== world
    || (boundary ? !isBuildProseBoundaryTarget(record.reservation.prose_target) || (!!record.proposal && record.proposal.target !== 'prose_target')
      : record.reservation.prose_target !== undefined || record.proposal?.target === 'prose_target')
    || (action && record.action_id !== action) || (conversation && record.reservation.conversation_id !== conversation)) {
    throw new Error('The returned proposal does not belong to this conversation.');
  }
  return record;
}
export async function composeBuildProposal(body: BuildProposalRequest): Promise<BuildProposalRecord> {
  const reply = await request<{ record: BuildProposalRecord }>(root(body.basis.world_id), { method: 'POST', body: JSON.stringify(body) });
  return checked(reply.record, body.basis.world_id, body.idempotency_key, body.conversation_id);
}
export async function getBuildProposal(world: string, action: string): Promise<BuildProposalRecord> {
  const reply = await request<{ record: BuildProposalRecord }>(`${root(world)}/${encodeURIComponent(action)}`);
  return checked(reply.record, world, action);
}
export async function readBuildSuggestion(scope:{
  world:string; conversation:string; turn:string; revision:number; action:string;
  documentId:string; pointer:number; pageRevision:string|null; contentSha256:string|null;
},signal:AbortSignal){
  const {world,conversation,turn,revision,action,documentId,pointer,pageRevision,contentSha256}=scope;
  const query=new URLSearchParams({conversation_id:conversation,turn_id:turn,revision:String(revision),
    document_id:documentId,pointer_revision:String(pointer)});
  const result=await request<{record:BuildProposalRecord;review_state:null|'editing'|'applying'|'applied'|'discarded'}>(
    `${root(world)}/${encodeURIComponent(action)}/suggestion?${query}`,{signal,cache:'no-store'});
  const record=checked(result.record,world,action,conversation);
  const {origin,basis,idempotency_key,expected_pointer_revision}=record.reservation;
  if (idempotency_key!==action || origin?.durable_turn_id!==turn || expected_pointer_revision!==pointer
    || basis.document_id!==documentId || String(basis.registry_revision)!==pageRevision
    || basis.content_sha256!==contentSha256 || !basis.editor_sha256 || record.state!=='proposed'
    || !record.proposal?.replacement_markdown.trim() || typeof record.inserted_in_draft!=='boolean'
    || ![null,'editing','applying','applied','discarded'].includes(result.review_state)) {
    throw new Error('Build suggestion origin changed.');
  }
  return result;
}

export async function listBuildProposals(world: string, conversation: string, signal?: AbortSignal): Promise<BuildProposalRecord[]> {
  const reply = await request<{ schema: string; world_id: string; conversation_id: string; records: BuildProposalRecord[] }>(
    `${root(world)}?conversation_id=${encodeURIComponent(conversation)}`, { signal });
  if (reply.schema !== 'dmb_build_proposal_list_v1' || reply.world_id !== world || reply.conversation_id !== conversation) throw new Error('Proposal history scope changed.');
  return reply.records.map(record => checked(record, world, undefined, conversation));
}
export async function hasActiveBuildPageProposal(world: string, documentId: string, signal?: AbortSignal): Promise<boolean> {
  const query = new URLSearchParams({ document_id: documentId });
  const reply = await request<{ schema: string; world_id: string; document_id: string; available: boolean }>(
    `${root(world)}?${query}`, { signal, cache: "no-store" });
  if (reply.schema !== "dmb_build_page_proposal_availability_v1" || reply.world_id !== world
    || reply.document_id !== documentId || typeof reply.available !== "boolean") {
    throw new Error("Build proposal availability scope changed.");
  }
  return reply.available;
}
export async function reportBuildInsertion(world: string, record: BuildProposalRecord): Promise<BuildProposalRecord> {
  const reply = await request<{ record: BuildProposalRecord }>(`${root(world)}/${encodeURIComponent(record.action_id)}/inserted?expected_revision=${record.revision}`, { method: 'POST' });
  return checked(reply.record, world, record.action_id);
}
export async function getBuildProposalPrompt(world: string, action: string, signal?: AbortSignal) {
  return request<{ schema: string; world_id: string; action_id: string; payload_json: string;
    reference: NonNullable<BuildProposalRecord['authorization']> }>(`${root(world)}/${encodeURIComponent(action)}/prompt`, { signal });
}
