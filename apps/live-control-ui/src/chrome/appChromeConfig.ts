export type AppRouteKey =
  | "index"
  | "graph"
  | "surface"
  | "plan"
  | "play"
  | "ingest"
  | "build"
  | "combat"
  | "statblock";

export interface AppNavItem {
  route?: AppRouteKey;
  href: string;
  label: string;
}

/** Native product surfaces share AppChrome and selected-World navigation. */
export const APP_NAV_ITEMS: AppNavItem[] = [
  {
    route: "index",
    href: "/",
    label: "Home",
  },
  {
    route: "build",
    href: "/build",
    label: "Build",
  },
  {
    route: "plan",
    href: "/adventure",
    label: "Adventure",
  },
  {
    route: "graph",
    href: "/graph",
    label: "Graph",
  },
  {
    route: "ingest",
    href: "/ingest",
    label: "Ingest",
  },
  {
    route: "combat",
    href: "/combat",
    label: "Combat Tracker",
  },
];

export function isAdventureRoute(route: AppRouteKey | undefined): route is "plan" | "play" {
  return route === "plan" || route === "play";
}

export function matchesAppNavRoute(item: AppNavItem, route: AppRouteKey) {
  return item.route === route || (item.route === "plan" && isAdventureRoute(route));
}

export const APP_ROUTE_LABELS: Record<AppRouteKey, string> = {
  index: "Home",
  graph: "Graph",
  surface: "Live Control",
  plan: "Plan",
  play: "Play",
  ingest: "Memory Ingest",
  build: "Build",
  combat: "Combat",
  statblock: "Statblock",
};

/** Default campaign for shared World Graph lens when URL has no campaigns yet. */
export const WORLD_GRAPH_LENS_DEFAULT_CAMPAIGN_ID = "longmont-c2" as const;
