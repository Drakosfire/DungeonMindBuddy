type HomeContinuation = { worldId: string; worldName: string; href: string };

const destinationParameters = {
  "/build": ["documentId", "nativeDocument", "draft", "revision", "sourceReview", "pdf", "pdfReview"],
  "/adventure": ["mode", "documentId", "run", "card"],
  "/graph": [],
  "/ingest": ["extractionRunId", "sourceArtifactId", "documentId", "revision"],
  "/combat": ["encounter"],
  "/statblock": ["draft", "revision", "sourceReview", "conversation", "turn", "variantReview", "variantPortrait"],
} as const;

export function homeDestination(location: string, worldId: string): string | null {
  if (!location.startsWith("/") || location.startsWith("//") || location.includes("\\")) return null;
  const url = new URL(location, "https://buddy.invalid");
  const path = url.pathname === "/play" || url.pathname === "/plan" ? "/adventure" : url.pathname;
  if (!Object.hasOwn(destinationParameters, path)) return null;
  if (url.searchParams.has("world") && url.searchParams.get("world") !== worldId) return null;
  if (path === "/adventure" && (url.searchParams.has("choose") || url.searchParams.has("review"))) return null;
  const query = new URLSearchParams({ world: worldId });
  for (const key of destinationParameters[path as keyof typeof destinationParameters]) {
    const value = url.searchParams.get(key);
    if (value) query.set(key, value);
  }
  if (url.pathname === "/play") query.set("mode", "run");
  if (query.get("mode") === "run" && !query.has("run")) return null;
  return `${path}?${query}`;
}

function storageKey(subject: string) {
  return `buddy:home-continuation:${encodeURIComponent(subject)}`;
}

export function rememberHomeContinuation(subject: string, worldName: string, href: string) {
  try { window.localStorage.setItem(storageKey(subject), JSON.stringify({ worldName, href })); }
  catch { /* This browser may disable local storage. */ }
}

export function readHomeContinuation(subject: string): HomeContinuation | null {
  try {
    const item = JSON.parse(window.localStorage.getItem(storageKey(subject)) ?? "null");
    if (typeof item?.worldName !== "string" || !item.worldName.trim() || typeof item?.href !== "string") return null;
    const worldId = new URL(item.href, "https://buddy.invalid").searchParams.get("world");
    const href = worldId && homeDestination(item.href, worldId);
    return worldId && href ? { worldId, worldName: item.worldName, href } : null;
  } catch { return null; }
}

export function forgetHomeBuildPage(subject: string, worldId: string, documentId: string) {
  const saved = readHomeContinuation(subject);
  if (saved?.worldId !== worldId) return;
  const url = new URL(saved.href, "https://buddy.invalid");
  if (url.pathname !== "/build" || url.searchParams.get("documentId") !== documentId) return;
  url.searchParams.delete("documentId");
  rememberHomeContinuation(subject, saved.worldName, url.pathname + url.search);
}
