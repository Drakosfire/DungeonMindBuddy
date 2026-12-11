import {
  commitWorldOwnedPlanMarkdownWrite, getWorldOwnedPlanSnapshot,
  prepareTiptapMarkdownWrite, getNativeGraphAccessGeneration,
} from '../api/liveApi';
import type {
  TiptapMarkdownWriteCommitRequest, TiptapMarkdownWriteCommitResponse, TiptapMarkdownWritePrepareRequest,
  WorkspaceDocumentRecord, WorkspaceDocumentSnapshot, WorldOwnedPlanRecordV2,
} from '../api/types';
import { presentationFingerprint } from '../tiptap/pageComposer/presentation';

export function worldPlanEditorTransport(worldId: string, documentId: string) {
  const generation = getNativeGraphAccessGeneration();
  const assertAccess = () => {
    if (generation !== getNativeGraphAccessGeneration()) throw new Error('World access changed. Reopen the Plan to continue.');
  };
  const assertRecord = (record: WorldOwnedPlanRecordV2) => {
    if (record.schema_version !== 'dmb_world_owned_plan_record_v2' || record.scope_mode !== 'world'
      || record.kind !== 'plan' || record.document_id !== documentId || record.world_id !== worldId
      || record.campaign_id !== null || record.status !== 'active' || record.content_status !== 'committed') {
      throw new Error('The saved Plan is no longer available in this World.');
    }
  };
  // Translate the envelope only for the existing local draft machinery. All writes
  // and readbacks continue to travel through the World-owned Plan APIs.
  const localRecord = (record: WorldOwnedPlanRecordV2): WorkspaceDocumentRecord => {
    const { scope_mode, schema_version, ...body } = record;
    return { ...body, schema_version: 'dmb_workspace_document_record_v1' };
  };

  return {
    async read(): Promise<WorkspaceDocumentSnapshot> {
      assertAccess();
      const snapshot = await getWorldOwnedPlanSnapshot(documentId);
      assertAccess();
      assertRecord(snapshot.record);
      if (snapshot.schema_version !== 'dmb_workspace_document_snapshot_v2'
        || snapshot.loaded_revision !== snapshot.record.revision) {
        throw new Error('The saved Plan revision could not be verified.');
      }
      return { ...snapshot, record: localRecord(snapshot.record), schema_version: 'dmb_workspace_document_snapshot_v1' };
    },
    async prepare(request: TiptapMarkdownWritePrepareRequest) {
      assertAccess();
      const { page_presentation, ...body } = request;
      const prepared = await prepareTiptapMarkdownWrite({
        ...body, ...(page_presentation ? { page_presentation } : {}), scope_mode: 'world', world_id: worldId, schema_version: 'dmb_tiptap_markdown_write_prepare_v2',
        read_only_prepare: true,
      });
      assertAccess();
      if (prepared.writer_ok && (prepared.world_id !== worldId || prepared.scope_mode !== 'world'
        || prepared.schema_version !== 'dmb_tiptap_markdown_write_prepare_v2' || prepared.document_id !== documentId
        || prepared.registry_revision !== request.expected_revision
        || (prepared.page_presentation_sha256 ?? null) !== presentationFingerprint(request.page_presentation))) {
        throw new Error('The prepare response did not confirm the expected saved Plan revision.');
      }
      return prepared;
    },
    async commit(request: TiptapMarkdownWriteCommitRequest): Promise<TiptapMarkdownWriteCommitResponse> {
      assertAccess();
      const { page_presentation, ...body } = request;
      const committed = await commitWorldOwnedPlanMarkdownWrite({
        ...body, ...(page_presentation ? { page_presentation } : {}), scope_mode: 'world', world_id: worldId, schema_version: 'dmb_tiptap_markdown_write_commit_v2',
      });
      assertAccess();
      assertRecord(committed.committed_record);
      if (!committed.writer_ok || committed.scope_mode !== 'world' || committed.world_id !== worldId
        || committed.schema_version !== 'dmb_tiptap_markdown_write_commit_v2' || committed.document_id !== documentId
        || committed.registry_revision !== committed.committed_record.revision
        || committed.committed_revision !== committed.registry_revision
        || (committed.page_presentation_sha256 ?? null) !== presentationFingerprint(request.page_presentation)) {
        throw new Error('The save receipt did not confirm this World Plan. Your draft was kept.');
      }
      return { ...committed, committed_record: localRecord(committed.committed_record) };
    },
  };
}
