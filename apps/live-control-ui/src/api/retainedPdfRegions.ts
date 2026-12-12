import { authenticatedApiFetch } from "./liveApi";

export type PdfReceipt = { source_revision_id: string; content_sha256: string };
export type PdfLocator = PdfReceipt & { page: number; left: number; top: number; right: number; bottom: number };

export type RetainedPdf = { name: string; locator: PdfLocator };

export function retainedPdfKey(worldId: string) {
  return `buddy:retained-pdf-region:${encodeURIComponent(worldId)}:`;
}

export function pdfRegionKey(locator: PdfLocator) {
  return JSON.stringify([locator.source_revision_id, locator.content_sha256, locator.page,
    locator.left, locator.top, locator.right, locator.bottom]);
}

export function readRetainedPdfRegions(worldId: string): RetainedPdf[] {
  try {
    const prefix = retainedPdfKey(worldId);
    const entries = new Map<string, RetainedPdf>();
    for (const key of Object.keys(localStorage)) {
      if (!key.startsWith(prefix)) continue;
      try {
        const entry = JSON.parse(localStorage.getItem(key) ?? "null") as RetainedPdf | null;
        if (entry?.locator && typeof entry.name === "string") {
          entries.set(pdfRegionKey(entry.locator), entry);
        }
      } catch {
        // A damaged entry must not hide other captures.
      }
    }
    return [...entries.values()];
  } catch {
    return [];
  }
}

export function retainedPdfBuildHref(worldId: string, entry: RetainedPdf) {
  return "/build?" + new URLSearchParams({ world: worldId, pdf: entry.locator.source_revision_id });
}

export function readRetainedPdfDocuments(worldId: string): RetainedPdf[] {
  const documents = new Map<string, RetainedPdf>();
  for (const entry of readRetainedPdfRegions(worldId)) {
    const id = entry.locator.source_revision_id;
    const existing = documents.get(id);
    if (!existing || entry.locator.page < existing.locator.page) documents.set(id, entry);
  }
  return [...documents.values()];
}

function pdfShortcuts(worldId: string) {
  return new Map(readRetainedPdfDocuments(worldId).map(entry => [entry.locator.source_revision_id, entry]));
}

export async function readPdfCatalogPage(
  worldId: string, signal: AbortSignal, after = "", shortcuts = pdfShortcuts(worldId),
) {
  const path = `/api/live/agent/worlds/${encodeURIComponent(worldId)}/build-pdf-sources`;
  const { response } = await authenticatedApiFetch(path + "?" + new URLSearchParams({ after }), { signal });
  if (!response.ok) throw new Error("PDF catalog unavailable");
  const page: { documents: Array<PdfReceipt & { created_at: string }>; next: string | null } =
    await response.json();
  if (page.next !== null && (!page.next || page.next === after ||
      page.next !== page.documents.at(-1)?.source_revision_id)) throw new Error("PDF catalog did not advance");
  const documents = page.documents.map(({ created_at, ...receipt }) => {
    const shortcut = shortcuts.get(receipt.source_revision_id);
    if (shortcut?.locator.content_sha256 === receipt.content_sha256) return shortcut;
    return {
      name: `PDF · ${created_at.slice(0, 10)} · ${receipt.content_sha256.slice(0, 8)}`,
      locator: { ...receipt, page: 1, left: 0, top: 0, right: 1, bottom: 1 },
    };
  });
  return { documents, next: page.next };
}

async function* pdfCatalog(worldId: string, signal: AbortSignal) {
  const shortcuts = pdfShortcuts(worldId);
  const seen = new Set<string>();
  let after = "";
  while (!signal.aborted) {
    const page = await readPdfCatalogPage(worldId, signal, after, shortcuts);
    if (signal.aborted) return;
    yield page.documents;
    if (!page.next) return;
    if (seen.has(page.next)) throw new Error("PDF catalog repeated a page");
    seen.add(page.next);
    after = page.next;
  }
}

export async function findRetainedPdf(worldId: string, id: string, signal: AbortSignal) {
  for await (const documents of pdfCatalog(worldId, signal)) {
    const matched = documents.find(entry => entry.locator.source_revision_id === id);
    if (matched) return matched;
  }
}

export async function listRetainedPdfDocuments(worldId: string, signal: AbortSignal): Promise<RetainedPdf[]> {
  const documents = new Map<string, RetainedPdf>();
  for await (const page of pdfCatalog(worldId, signal)) {
    for (const entry of page) documents.set(entry.locator.source_revision_id, entry);
  }
  return [...documents.values()];
}
