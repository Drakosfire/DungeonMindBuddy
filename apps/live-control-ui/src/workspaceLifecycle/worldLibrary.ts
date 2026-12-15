import { type SessionCursor, listWorkspacePageInventory, listWorldPlanInventoryPage, listLibrarySessions, listWorldThreatDrafts } from "../api/liveApi";
import { readPdfCatalogPage, retainedPdfBuildHref } from "../api/retainedPdfRegions";
import { adventureHref } from "../chrome/appNavigation";
import { buildSavedStatblockHref } from "../statblocks/savedStatblockLocation";

export const folders = ["Pages", "Adventures", "Sessions", "PDFs", "Statblocks"] as const;
export type Folder = typeof folders[number];
export type Cursor = SessionCursor | { updatedAt: string; documentId: string } | { after: string };
export type Entry = { name: string; href: string; removal?: { id: string; revision: number } & ({folder:"sessions"; plan:string; activeSource:boolean} | {folder:"adventures" | "pages"}); statblock?: { draftId: string; version: number } };
export type Page = { items: Entry[]; next?: Cursor };

export async function readFolder(world: string, folder: Folder, signal: AbortSignal, before?: Cursor): Promise<Page> {
  if (folder === "Sessions") {
    const {items, next} = await listLibrarySessions(world, signal, before && "runId" in before ? before : undefined);
    return { next, items: items.map(run => ({
      name: (run.title || "Session") + " · " + new Date(run.created_at).toLocaleString(),
      removal: { folder:"sessions" as const, id: run.run_id, revision: run.run_revision, plan: run.playable_artifact_id, activeSource: run.title !== null },
      href: adventureHref("run", new URLSearchParams({ world, run: run.run_id })),
    })) };
  }
  if (folder === "PDFs") {
    const {documents, next} = await readPdfCatalogPage(world, signal, before && "after" in before ? before.after : "");
    return {
      items: documents.map(pdf => ({ name: pdf.name, href: retainedPdfBuildHref(world, pdf) })),
      next: next ? {after: next} : undefined,
    };
  }
  if (folder === "Statblocks") {
    const drafts = await listWorldThreatDrafts(world, signal);
    return { items: drafts.flatMap(draft => draft.world_id === world && draft.saved_revision_id ? [{
      name: draft.name,
      href: buildSavedStatblockHref({ worldId: world, draftId: draft.draft_id, revisionId: draft.saved_revision_id }),
      statblock: { draftId: draft.draft_id, version: draft.version },
    }] : []) };
  }
  if (before && !("documentId" in before)) throw new Error("Invalid document cursor");
  const pages = folder === "Pages";
  const result = pages ? await listWorkspacePageInventory({worldId: world, status: "active"}, before, signal)
    : await listWorldPlanInventoryPage(world, before, signal);
  const { next_before_document_id: documentId, next_before_updated_at: updatedAt } = result;
  if (!!documentId !== !!updatedAt || (before && documentId === before.documentId && updatedAt === before.updatedAt)) {
    throw new Error("Invalid library continuation.");
  }
  return {
    items: result.records.map(record => {
      if (record.world_id !== world || record.kind !== (pages ? "worldbuilding_source" : "plan") || record.status !== "active") {
        throw new Error("Document does not match this folder.");
      }
      const params = new URLSearchParams({ world, documentId: record.document_id });
      return { name: record.title,
        removal: {folder:pages ? "pages" as const : "adventures" as const, id:record.document_id, revision:record.revision},
        href: pages ? "/build?" + params : adventureHref("prep", params) };
    }),
    next: documentId && updatedAt ? { documentId, updatedAt } : undefined,
  };
}
