import { listWorkspacePageInventory } from "../api/liveApi";

export interface MatchingBuildPage {
  id: string;
  title: string;
}

export const buildPageTitleKey = (title: string) => title.trim().toLocaleLowerCase();

// PostgreSQL lower() and the browser locale can disagree, e.g. dotted I
// and the Kelvin sign. Filter by a stable fragment, then compare the whole
// title locally. With no such fragment, keep the full inventory fallback.
function titleCandidate(name: string) {
  let best = "";
  for (const part of name.split(/[^a-z0-9 ._-]|[ik]/)) {
    const text = part.trim();
    if (text.length > best.length) best = text;
  }
  return best.slice(0, 120) || undefined;
}

/** Index all titles for a scene, or only candidates for one selected object. */
export async function loadMatchingBuildPages(
  worldId: string,
  signal: AbortSignal,
  selectedName?: string,
): Promise<Map<string, MatchingBuildPage | null>> {
  const titleQuery = selectedName ? titleCandidate(selectedName) : undefined;
  const matches = new Map<string, MatchingBuildPage | null>();
  let before: { updatedAt: string; documentId: string } | undefined;
  do {
    const result = await listWorkspacePageInventory({ worldId, status: "active", titleQuery }, before, signal);
    if (signal.aborted || result.schema_version !== "dmb_workspace_document_registry_v1") return new Map();
    for (const record of result.records) {
      if (record.world_id !== worldId || record.kind !== "worldbuilding_source" ||
        record.status !== "active" || record.content_status !== "committed") continue;
      const name = buildPageTitleKey(record.title);
      if (selectedName && name !== selectedName) continue;
      if (selectedName && matches.has(name)) return new Map();
      matches.set(name, matches.has(name) ? null : { id: record.document_id, title: record.title });
    }
    if (Boolean(result.next_before_updated_at) !== Boolean(result.next_before_document_id)) return new Map();
    before = result.next_before_updated_at && result.next_before_document_id
      ? { updatedAt: result.next_before_updated_at, documentId: result.next_before_document_id }
      : undefined;
  } while (before);
  return matches;
}
