import {apiFetch} from "./liveTransport";

export type PagePin = {world: string; source: string; digest: string; start?: number};
type CitedPage = {world: string; page: string; title: string; body: string; current: number; revision: number};

export async function hashText(text: string) {
  const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
}

export async function readPage({world, source, digest}: PagePin, signal?: AbortSignal) {
  if (!/^srev:[a-f0-9]{64}$/.test(source) || !/^[a-f0-9]{64}$/.test(digest)) return null;
  const query = new URLSearchParams({world_id: world, source, digest});
  const page = await apiFetch<CitedPage | null>("/api/live/workspace-documents/pages/cited-recap?" + query,
    {signal, cache: "no-store"});
  if (!page || page.world !== world || page.revision !== 1 || await hashText(page.body) !== digest) return null;
  return page;
}

export async function citationHref(pin: PagePin, text: string) {
  if (!text) return null;
  const page = await readPage(pin);
  if (!page) return null;
  const encoder = new TextEncoder();
  const offset = page.body.indexOf(text);
  if (offset < 0 || (pin.start == null && page.body.lastIndexOf(text) !== offset)) return null;
  const start = pin.start ?? encoder.encode(page.body.slice(0, offset)).length;
  const end = start + encoder.encode(text).length;
  if (new TextDecoder().decode(encoder.encode(page.body).slice(start, end)) !== text) return null;
  return "/build?" + new URLSearchParams({
    world: pin.world, documentId: page.page, revision: String(page.revision),
    source: pin.source, digest: pin.digest, cited: await hashText(text), start: String(start), end: String(end),
  });
}
