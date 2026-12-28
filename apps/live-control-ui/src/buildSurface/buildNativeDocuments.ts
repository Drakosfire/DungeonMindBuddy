import { getNativeSourceCatalog, readNativeSourceDocument } from "../api/liveApi";
import type { NativeSourceMetadata } from "../api/nativeSourceInspection";

export function nativeDocumentHref(worldId: string, source: NativeSourceMetadata) {
  return "/build?" + new URLSearchParams({
    world: worldId, nativeDocument: source.source_revision.source_revision_id,
  });
}

export async function loadNativeDocuments(worldId: string, signal: AbortSignal) {
  const packet = await getNativeSourceCatalog({
    managed_world_id: worldId, scope_mode: "world", campaign_id: null,
  }, signal);
  const { scope, catalogue } = packet;
  if (packet.schema !== "dmb_native_source_catalog_v1" || scope.managed_world_id !== worldId ||
    scope.scope_mode !== "world" || scope.campaign_id !== null ||
    catalogue.space_id !== scope.native_world_id || catalogue.revision_id !== scope.revision_id) {
    throw new Error("The World changed. Reopen the document.");
  }
  return { scope, sources: catalogue.sources.filter(source => source.navigation && source.evidence_ref_ids[0]) };
}

export async function readBuildNativeDocument(worldId: string, revisionId: string, signal: AbortSignal) {
  const packet = await readNativeSourceDocument(worldId, revisionId, signal);
  const { scope, source } = packet;
  if (packet.schema !== "dmb_native_source_document_v1" || scope?.managed_world_id !== worldId ||
    scope.scope_mode !== "world" || scope.campaign_id !== null || source?.status !== "available" ||
    source.source_revision_id !== revisionId || typeof source.body_text !== "string" ||
    typeof packet.title !== "string") {
    throw new Error("The exact document revision is unavailable.");
  }
  return { title: packet.title, markdown: source.body_text };
}
