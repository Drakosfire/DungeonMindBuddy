type HomeContinuation = { worldId: string; worldName: string; href: string };

const destinationParameters = {
  "/build": ["documentId", "nativeDocument", "draft", "revision", "sourceReview", "pdf", "pdfReview"],
  "/adventure": ["mode", "documentId", "run", "card"],
  "/graph": [],
  "/ingest": ["extractionRunId", "sourceArtifactId", "documentId", "revision"],
  "/players": [],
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

export function homeContinuationKey(subject: string) {
  return `buddy:home-continuation:${encodeURIComponent(subject)}`;
}

export function rememberHomeContinuation(subject: string, worldName: string, href: string) {
  try { window.localStorage.setItem(homeContinuationKey(subject), JSON.stringify({ worldName, href })); }
  catch { /* This browser may disable local storage. */ }
}

export function readHomeContinuation(subject: string): HomeContinuation | null {
  try {
    const item = JSON.parse(window.localStorage.getItem(homeContinuationKey(subject)) ?? "null");
    if (typeof item?.worldName !== "string" || !item.worldName.trim() || typeof item?.href !== "string") return null;
    const worldId = new URL(item.href, "https://buddy.invalid").searchParams.get("world");
    const href = worldId && homeDestination(item.href, worldId);
    return worldId && href ? { worldId, worldName: item.worldName, href } : null;
  } catch { return null; }
}

export function forgetHomeWorld(subject: string, removed: ReadonlySet<string>) {
  const saved = readHomeContinuation(subject);
  if (!saved || !removed.has(saved.worldId)) return;
  try { window.localStorage.removeItem(homeContinuationKey(subject)); }
  catch { /* The server has already removed the World. */ }
}

type DeletedTarget =
  | { folder: "pages" | "adventures" | "statblocks"; id: string }
  | { folder: "sessions"; id: string; plan: string; activeSource: boolean };

export function forgetHomeTarget(subject: string, worldId: string, target: DeletedTarget) {
  const saved = readHomeContinuation(subject);
  if (saved?.worldId !== worldId) return;
  const { pathname, searchParams: query } = new URL(saved.href, "https://buddy.invalid");
  let href: string;
  switch (target.folder) {
    case "pages":
      if (pathname !== "/build" || query.get("documentId") !== target.id) return;
      query.delete("documentId");
      href = pathname + "?" + query;
      break;
    case "statblocks":
      if ((pathname !== "/build" && pathname !== "/statblock") || query.get("draft") !== target.id) return;
      for (const key of ["draft", "revision", "sourceReview"]) query.delete(key);
      href = "/build?" + (pathname === "/build" ? query : new URLSearchParams({world: worldId}));
      break;
    case "sessions":
      if (pathname !== "/adventure" || query.get("mode") !== "run" || query.get("run") !== target.id) return;
      href = "/adventure?" + new URLSearchParams(target.activeSource
        ? {world: worldId, documentId: target.plan} : {world: worldId});
      break;
    case "adventures":
      if (pathname !== "/adventure" || query.get("documentId") !== target.id || query.get("mode") === "run") return;
      href = "/adventure?" + new URLSearchParams({world: worldId});
      break;
  }
  rememberHomeContinuation(subject, saved.worldName, href);
}
