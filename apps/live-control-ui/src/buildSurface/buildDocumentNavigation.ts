import { workspaceDocumentSelectionSearch } from "../workspaceDocument/workspaceDocumentNavigation";

/**
 * Build document selection URL: exact `documentId` plus canonical `campaign`.
 * Preserves unrelated query params (campaigns, session, tool, dogfood, graphNodeId, …).
 */
export function buildDocumentSelectionSearch(
  currentSearch: string | null | undefined,
  documentId: string,
  campaignId: string | null,
): string {
  const base = workspaceDocumentSelectionSearch(currentSearch, documentId);
  const params = new URLSearchParams(base.startsWith("?") ? base.slice(1) : base);
  const trimmedCampaign = campaignId?.trim() ?? "";
  if (trimmedCampaign) {
    params.set("campaign", trimmedCampaign);
  } else {
    params.delete("campaign");
  }
  const query = params.toString();
  return query ? `?${query}` : "";
}

function lastArticleKey(worldId: string | null): string {
  return `dmb.build.lastArticle:${JSON.stringify(worldId)}`;
}

export function readLastBuildArticle(worldId: string | null): string | null {
  try {
    return window.localStorage.getItem(lastArticleKey(worldId))?.trim() || null;
  } catch {
    return null;
  }
}

export function rememberBuildArticle(worldId: string | null, documentId: string): void {
  try {
    window.localStorage.setItem(lastArticleKey(worldId), documentId);
  } catch {
    // Opening an article does not depend on browser storage.
  }
}
