/**
 * Same-document primary-surface navigation.
 *
 * `window.location` remains source of truth. React observes popstate.
 * Eligible unmodified same-tab clicks on primary in-app hrefs push history
 * instead of loading a new document. Modified/native gestures
 * stay with the browser.
 */

import type { MouseEvent as ReactMouseEvent } from "react";

export type AppLocationRoute =
  | "index"
  | "graph"
  | "surface"
  | "plan"
  | "play"
  | "ingest"
  | "build"
  | "players"
  | "combat"
  | "statblock";

const PRIMARY_APP_PATHNAMES = new Set(["/", "/graph", "/adventure", "/plan", "/play", "/ingest", "/build", "/players", "/combat", "/statblock"]);

export function adventureHref(mode: "prep" | "run", query = new URLSearchParams()): string {
  const params = new URLSearchParams(query);
  if (mode === "run") params.set("mode", "run");
  else params.delete("mode");
  const search = params.toString();
  return search ? `/adventure?${search}` : "/adventure";
}

export interface NavigationClickLike {
  defaultPrevented: boolean;
  button: number;
  metaKey: boolean;
  ctrlKey: boolean;
  shiftKey: boolean;
  altKey: boolean;
}

export function normalizeAppPathname(pathname: string): string {
  return pathname.replace(/\/+$/, "") || "/";
}

export function isPrimaryAppPathname(pathname: string): boolean {
  return PRIMARY_APP_PATHNAMES.has(normalizeAppPathname(pathname));
}

export function getAppLocationSnapshot(): string {
  return `${window.location.pathname}${window.location.search}${window.location.hash}`;
}

export function subscribeAppLocation(onStoreChange: () => void): () => void {
  window.addEventListener("popstate", onStoreChange);
  return () => window.removeEventListener("popstate", onStoreChange);
}

export function pathnameFromLocationSnapshot(snapshot: string): string {
  const withoutHash = snapshot.split("#")[0] ?? snapshot;
  const pathname = withoutHash.split("?")[0] ?? withoutHash;
  return normalizeAppPathname(pathname);
}

export function appRouteFromPathname(pathname: string): AppLocationRoute {
  const path = normalizeAppPathname(pathname);
  if (path === "/graph") return "graph";
  if (path === "/surface") return "surface";
  if (path === "/plan") return "plan";
  if (path === "/play") return "play";
  if (path === "/ingest") return "ingest";
  if (path === "/build") return "build";
  if (path === "/players") return "players";
  if (path === "/combat") return "combat";
  if (path === "/statblock") return "statblock";
  return "index";
}

export function appRouteFromLocationSnapshot(snapshot: string): AppLocationRoute {
  const pathname = pathnameFromLocationSnapshot(snapshot);
  if (pathname === "/adventure") {
    const { searchParams } = new URL(snapshot, "http://localhost");
    return searchParams.get("mode") === "run" ? "play" : "plan";
  }
  return appRouteFromPathname(pathname);
}

function resolveSameOriginUrl(href: string): URL | null {
  try {
    const url = new URL(href, window.location.origin);
    if (url.origin !== window.location.origin) return null;
    return url;
  } catch {
    return null;
  }
}

export function isPrimaryAppHref(href: string): boolean {
  const url = resolveSameOriginUrl(href);
  if (!url) return false;
  return isPrimaryAppPathname(url.pathname);
}

export function shouldInterceptPrimaryNavigationClick(
  event: NavigationClickLike,
  anchor: HTMLAnchorElement,
): boolean {
  if (event.defaultPrevented) return false;
  if (event.button !== 0) return false;
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return false;
  const target = anchor.target.trim();
  if (target !== "" && target.toLowerCase() !== "_self") return false;
  if (anchor.hasAttribute("download")) return false;
  const href = anchor.getAttribute("href");
  if (!href) return false;
  return isPrimaryAppHref(href);
}

export function directOwnerGraphView(params: URLSearchParams, worldId?: string | null) {
  const view = params.get("view");
  if (!worldId || params.get("world") !== worldId || params.get("node") || params.get("edge")) return null;
  return view === "sessions" || view === "connections" ? view : null;
}

export function primaryAppNavigationTarget(href: string, options?: { allowBuildTargetChange: boolean }): string | null {
  const url = resolveSameOriginUrl(href);
  if (!url) return null;
  const pathname = normalizeAppPathname(url.pathname);
  if (!isPrimaryAppPathname(pathname)) return null;
  if (normalizeAppPathname(window.location.pathname) === pathname) {
    const current = new URLSearchParams(window.location.search);
    const currentWorld = current.get("world");
    const nextWorld = url.searchParams.get("world");
    const changesGraphTarget = pathname === "/graph" && (
      directOwnerGraphView(current, currentWorld) !== directOwnerGraphView(url.searchParams, nextWorld)
      || ["node", "edge"].some(key => {
        const target = url.searchParams.get(key);
        return target !== null && target !== current.get(key);
      })
    );
    const changesBuildTarget = pathname === "/build" && (options?.allowBuildTargetChange
      || (url.searchParams.has("draft") && url.searchParams.has("revision")));
    if (currentWorld === nextWorld && pathname !== "/statblock" && pathname !== "/adventure" && !changesBuildTarget && !changesGraphTarget) return null;
  }
  const next = `${pathname}${url.search}${url.hash}`;
  return getAppLocationSnapshot() === next ? null : next;
}

export function navigatePrimaryAppHref(href: string, options?: { allowBuildTargetChange: boolean }): void {
  const next = primaryAppNavigationTarget(href, options);
  if (!next) return;
  pushAppHistoryEntry(next);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

export const APP_HISTORY_ENTRY_PUSHED = "dmb:app-history-entry-pushed";

export function pushAppHistoryEntry(href: string): void {
  window.history.pushState({}, "", href);
  window.dispatchEvent(new Event(APP_HISTORY_ENTRY_PUSHED));
}

export function interceptPrimaryNavigationClick(
  event: ReactMouseEvent<HTMLAnchorElement>,
): void {
  const anchor = event.currentTarget;
  if (!shouldInterceptPrimaryNavigationClick(event, anchor)) return;
  event.preventDefault();
  const href = anchor.getAttribute("href");
  if (!href) return;
  navigatePrimaryAppHref(href);
}
