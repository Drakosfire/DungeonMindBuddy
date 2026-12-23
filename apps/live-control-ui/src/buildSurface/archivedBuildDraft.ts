import type { WorkspaceDocumentSnapshot } from "../api/types";
import { protectedLayoutDraftStorage, readWorkspaceDocumentLocalState } from "../tiptap/state/tiptapLocalState";
import { buildPageStorage } from "./buildStudioActions";

/** Recovery only. Never admit an archived page to the editable session. */
export function archivedBuildDraft(snapshot: WorkspaceDocumentSnapshot, id: string, world: string, scope: string | null) {
  const r = snapshot.record;
  if (r.status !== "discarded" || r.kind !== "worldbuilding_source" || r.world_id !== world ||
      r.document_id !== id || !r.require_processing_intent || r.content_status !== "committed" ||
      !Number.isSafeInteger(r.revision) || r.revision !== snapshot.loaded_revision ||
      !snapshot.content_sha256 || snapshot.content_sha256 !== snapshot.committed_content_sha256) return null;
  try {
    const storage = protectedLayoutDraftStorage(scope === null ? window.localStorage : buildPageStorage(scope), id);
    const draft = readWorkspaceDocumentLocalState(storage, id);
    if (!draft?.dirty || draft.surface !== "build" || draft.kind !== r.kind ||
        draft.base_revision !== r.revision - 1 || draft.base_content_sha256 !== snapshot.content_sha256) return null;
    return draft.exported_markdown;
  } catch {
    return null;
  }
}
