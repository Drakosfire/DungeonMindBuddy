import { adventureHref, isPrimaryAppPathname, navigatePrimaryAppHref, normalizeAppPathname } from "../chrome/appNavigation";

export const WORLD_CATALOG_CHANGED = "dmb:world-catalog-changed";
export const CREATE_WORLD_ANCHOR = "#create-world";
export const CREATE_WORLD_HOME = `/${CREATE_WORLD_ANCHOR}`;

/** A World switch discards every route-bound object identity, including Run and review pins. */
export function worldSelectionHref(locationSnapshot: string, worldId: string | null): string {
  const current = new URL(locationSnapshot, "http://localhost");
  const pathname = normalizeAppPathname(current.pathname);
  const route = isPrimaryAppPathname(pathname) ? pathname : "/";
  const world = worldId?.trim();
  if (route === "/adventure" || route === "/plan" || route === "/play") {
    const run = route === "/play" || (route === "/adventure" && current.searchParams.get("mode") === "run");
    return adventureHref(run ? "run" : "prep",
      new URLSearchParams(world ? { world } : {}));
  }
  return world ? `${route}?world=${encodeURIComponent(world)}` : route;
}

export function selectWorldFromLocation(worldId: string | null): void {
  navigatePrimaryAppHref(worldSelectionHref(
    `${window.location.pathname}${window.location.search}${window.location.hash}`,
    worldId,
  ));
}

export function worldScopedSurfaceHref(pathname: string, worldId: string | null): string {
  return worldSelectionHref(pathname, worldId);
}
