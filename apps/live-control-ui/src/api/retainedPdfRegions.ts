import { authenticatedApiFetch } from "./liveApi";

export type PdfReceipt = { source_revision_id: string; content_sha256: string };
export class PdfUploadError extends Error {}

export async function uploadPdfSource(worldId: string, file: File, admission: {
  id: string; createdAt: string;
}): Promise<PdfReceipt> {
  const tooLarge = "Choose a PDF of 32 MB or less.";
  const retry = "Buddy couldn’t confirm the save. Check your account and the PDFs in your World library before retrying.";
  if (file.size > 32 * 1024 * 1024) throw new PdfUploadError(tooLarge);
  const path = `/api/live/agent/worlds/${encodeURIComponent(worldId)}/build-pdf-sources`;
  const result = await authenticatedApiFetch(`${path}?admission_id=${admission.id}`, {
    method: "POST",
    headers: { "Content-Type": "application/pdf", "X-Pdf-Created-At": admission.createdAt },
    body: file,
  }).catch(() => null);
  if (!result) throw new PdfUploadError(retry);
  const { response } = result;
  if (response.status === 413) throw new PdfUploadError(tooLarge);
  if (response.status === 422) {
    throw new PdfUploadError("Buddy couldn’t read this PDF. Export a new copy without a password and try again.");
  }
  if (response.status === 401 || response.status === 403) {
    throw new PdfUploadError("Sign in with an account that can edit this World and try again.");
  }
  const receipt = response.ok ? await response.json().catch(() => null) : null;
  if (typeof receipt?.source_revision_id !== "string" || !receipt.source_revision_id ||
      typeof receipt.content_sha256 !== "string" || !/^[a-f0-9]{64}$/.test(receipt.content_sha256)) {
    throw new PdfUploadError(retry);
  }
  return receipt;
}

export type PdfLocator = PdfReceipt & { page: number; left: number; top: number; right: number; bottom: number };

export type RetainedPdf = { name: string; locator: PdfLocator };

export function retainedPdfKey(worldId: string) {
  return `buddy:retained-pdf-region:${encodeURIComponent(worldId)}:`;
}

export function pdfRegionKey(locator: PdfLocator) {
  return JSON.stringify([locator.source_revision_id, locator.content_sha256, locator.page,
    locator.left, locator.top, locator.right, locator.bottom]);
}

export function readRetainedPdfRegions(worldId: string, revision?: string): RetainedPdf[] {
  try {
    // pdfRegionKey starts with the JSON revision followed by a comma.
    const prefix = retainedPdfKey(worldId) + (revision === undefined ? "" : `[${JSON.stringify(revision)},`);
    const entries = new Map<string, RetainedPdf>();
    for (const key of Object.getOwnPropertyNames(localStorage)) {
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

export function pdfShortcuts(worldId: string, revision?: string) {
  const documents = new Map<string, RetainedPdf>();
  for (const entry of readRetainedPdfRegions(worldId, revision)) {
    const id = entry.locator.source_revision_id;
    const existing = documents.get(id);
    if (!existing || entry.locator.page < existing.locator.page) documents.set(id, entry);
  }
  return documents;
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
    const { name, restored } = pdfDocument(receipt, created_at, shortcuts.get(receipt.source_revision_id));
    return { name, locator: restored ?? { ...receipt, page: 1, left: 0, top: 0, right: 1, bottom: 1 } };
  });
  return { documents, next: page.next };
}

function pdfDocument(receipt: PdfReceipt, createdAt: string, shortcut?: RetainedPdf) {
  const saved = shortcut?.locator.content_sha256 === receipt.content_sha256 ? shortcut : undefined;
  return {
    receipt,
    name: saved?.name ?? `PDF · ${createdAt.slice(0, 10)} · ${receipt.content_sha256.slice(0, 8)}`,
    restored: saved?.locator,
  };
}

export async function openRetainedPdf(worldId: string, target: RetainedPdf | string, signal?: AbortSignal) {
  const path = `/api/live/agent/worlds/${encodeURIComponent(worldId)}/build-pdf-sources/open`;
  const shortcut = typeof target === "string" ? pdfShortcuts(worldId, target).get(target) : undefined;
  const body = typeof target === "string"
    ? { document_revision_id: target, shortcut: shortcut?.locator }
    : target.locator;
  const { response } = await authenticatedApiFetch(path, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal,
  });
  if (response.status === 404) return null;
  if (!response.ok) throw new Error("PDF unavailable");
  let entry: ReturnType<typeof pdfDocument>;
  if (typeof target === "string") {
    const digest = response.headers.get("X-Pdf-Sha256");
    const createdAt = response.headers.get("X-Pdf-Created-At");
    if (!digest || !/^[a-f0-9]{64}$/.test(digest) || !createdAt) throw new Error("Missing PDF metadata");
    entry = pdfDocument({ source_revision_id: target, content_sha256: digest }, createdAt, shortcut);
  } else {
    entry = { name: target.name, receipt: target.locator, restored: target.locator };
  }
  const file = new File([await response.blob()], entry.name, { type: "application/pdf" });
  return { file, receipt: entry.receipt, restored: entry.restored };
}

export type PdfCatalog = {
  documents: Map<string, RetainedPdf>;
  seen: Set<string>;
  next: string | null;
};

export async function listRetainedPdfDocuments(
  worldId: string, signal: AbortSignal, wanted: readonly string[] | null, prior?: PdfCatalog,
): Promise<PdfCatalog> {
  const documents = new Map(prior?.documents);
  const shortcuts = pdfShortcuts(worldId);
  const seen = new Set(prior?.seen);
  let next = prior ? prior.next : "";
  while (next !== null && !signal.aborted) {
    const page = await readPdfCatalogPage(worldId, signal, next, shortcuts);
    signal.throwIfAborted();
    for (const entry of page.documents) documents.set(entry.locator.source_revision_id, entry);
    next = page.next;
    if (!next) break;
    if (seen.has(next)) throw new Error("PDF catalog repeated a page");
    seen.add(next);
    if (wanted?.every(id => documents.has(id))) break;
  }
  return { documents, seen, next };
}
