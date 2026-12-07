import { listWorkspacePageInventory } from "../api/liveApi";

export interface MatchingBuildPage {
  id: string;
  title: string;
}

export const buildPageTitleKey = (title: string) => title.trim().toLocaleLowerCase();

/** Only a unique title from the complete, active World inventory is a match. */
export async function loadMatchingBuildPages(
  worldId: string,
  signal: AbortSignal,
): Promise<Map<string, MatchingBuildPage | null>> {
  const matches = new Map<string, MatchingBuildPage | null>();
  let before: { updatedAt: string; documentId: string } | undefined;
  do {
    const result = await listWorkspacePageInventory({ worldId, status: "active" }, before, signal);
    if (signal.aborted || result.schema_version !== "dmb_workspace_document_registry_v1") return new Map();
    for (const record of result.records) {
      if (record.world_id !== worldId || record.kind !== "worldbuilding_source" ||
        record.status !== "active" || record.content_status !== "committed") continue;
      const name = buildPageTitleKey(record.title);
      matches.set(name, matches.has(name) ? null : { id: record.document_id, title: record.title });
    }
    before = result.next_before_updated_at && result.next_before_document_id
      ? { updatedAt: result.next_before_updated_at, documentId: result.next_before_document_id }
      : undefined;
  } while (before);
  return matches;
}
