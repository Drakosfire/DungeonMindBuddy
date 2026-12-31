import { workspaceDocumentSelectionSearch } from "../workspaceDocument/workspaceDocumentNavigation";
import { navigatePrimaryAppHref } from "../chrome/appNavigation";

export const BUILD_LOCAL_DRAFT_PARAM = "localDraft";

export function buildDocumentScrollPane(element: HTMLElement | null): HTMLElement | null {
  const projection = element?.closest<HTMLElement>(
    ".build-workspace-projection > .build-surface-with-graph-context",
  );
  if (!projection) return element?.closest<HTMLElement>(".conversation-dock__reader") ?? null;

  // On a stacked layout the context wrapper can scroll the full-height document.
  const context = projection.closest<HTMLElement>(".build-document-context-layout");
  if (projection.scrollHeight <= projection.clientHeight && context && getComputedStyle(context).overflowY === "auto") {
    return context;
  }
  return projection;
}

export function startLocalBuildDraft() {
  const params = new URLSearchParams({ [BUILD_LOCAL_DRAFT_PARAM]: crypto.randomUUID() });
  const world = new URLSearchParams(window.location.search).get("world");
  if (world) params.set("world", world);
  navigatePrimaryAppHref(`/build?${params}`, { allowBuildTargetChange: true });
}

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
  if (new URLSearchParams(currentSearch ?? "").get("documentId") !== documentId) params.delete("savedPassage");
  params.delete(BUILD_LOCAL_DRAFT_PARAM);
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

export function forgetBuildArticle(worldId: string, documentId: string): void {
  try {
    if (readLastBuildArticle(worldId) === documentId) window.localStorage.removeItem(lastArticleKey(worldId));
  } catch { /* Storage is optional. */ }
}

const PENDING_SOURCE_IMPORT_STORAGE_KEY = "dmb.build.pendingSourceImport.v1";

export function readPendingImportDocumentIdFromStorage(): string | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = sessionStorage.getItem(PENDING_SOURCE_IMPORT_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as { documentId?: string };
    const documentId = parsed.documentId?.trim();
    return documentId || null;
  } catch {
    return null;
  }
}

export function writePendingImportDocumentIdToStorage(documentId: string | null): void {
  if (typeof window === "undefined") return;
  if (documentId) {
    sessionStorage.setItem(
      PENDING_SOURCE_IMPORT_STORAGE_KEY,
      JSON.stringify({ documentId }),
    );
  } else {
    sessionStorage.removeItem(PENDING_SOURCE_IMPORT_STORAGE_KEY);
  }
}
