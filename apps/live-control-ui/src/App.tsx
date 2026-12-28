import { useEffect, useMemo, useSyncExternalStore } from "react";
import { HostedAuthGate, useHostedAuthStatus, type HostedWorldEntryTarget } from "./auth/HostedAuthGate";
import { appRouteFromLocationSnapshot, getAppLocationSnapshot, subscribeAppLocation } from "./chrome/appNavigation";
import { requestedWorldSelection, SELECTED_WORLD_LOCATION_CHANGED_EVENT, SelectedWorldProvider } from "./selectedWorld/SelectedWorldContext";
import { CREATE_WORLD_ANCHOR } from "./selectedWorld/worldSelectionNavigation";
import { deferredComponent } from "./ui/deferredComponent";
import { isWorkspaceStartRoute, workspaceStartHref } from "./ui/WorkspaceStart";

const SharedBuddyApp = deferredComponent(
  () => import("./BuddyApp").then(module => ({ default: module.BuddyApp })),
  "Buddy",
  { reloadAfterLoadFailure: true },
);
const GuestReleasePage = deferredComponent(
  () => import("./guestRelease/GuestReleasePage").then(module => ({ default: module.GuestReleasePage })),
  "shared World",
  { reloadAfterLoadFailure: true },
);
const GuestProductGraph = deferredComponent(
  () => import("./guestRelease/GuestProductGraph").then(module => ({ default: module.GuestProductGraph })),
  "shared Graph",
  { reloadAfterLoadFailure: true },
);

function guestReleaseId(locationSnapshot: string): string | null {
  const match = /^\/visit\/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(?:#.*)?$/.exec(locationSnapshot);
  return match?.[1] ?? null;
}

function guestHomeId(): string | null {
  const id = import.meta.env.VITE_GUEST_HOME_PUBLIC_ID;
  return import.meta.env.VITE_GUEST_RELEASE_PAGE === "1" && typeof id === "string"
    && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(id) ? id : null;
}

function isGuestHomeLocation(locationSnapshot: string): boolean {
  try {
    const url = new URL(locationSnapshot, "http://localhost");
    return url.pathname === "/" && url.search === "" &&
      (url.hash === "" || url.hash === "#copy" || url.hash.startsWith("#copy/"));
  } catch {
    return false;
  }
}

function subscribeSelectedWorldLocation(onChange: () => void): () => void {
  const unsubscribe = subscribeAppLocation(onChange);
  window.addEventListener(SELECTED_WORLD_LOCATION_CHANGED_EVENT, onChange);
  return () => {
    unsubscribe();
    window.removeEventListener(SELECTED_WORLD_LOCATION_CHANGED_EVENT, onChange);
  };
}

function isGuestWorkspaceRoute(route: ReturnType<typeof appRouteFromLocationSnapshot>): boolean {
  if (import.meta.env.VITE_HOSTED_GUEST_BUILD !== "1") return false;
  if (route === "build") return true;
  if (import.meta.env.VITE_HOSTED_GUEST_PLAN !== "1") return false;
  return route === "plan" || route === "play" && import.meta.env.VITE_HOSTED_GUEST_PLAY === "1";
}

function isCanonicalLocalGuestEntry(locationSnapshot: string): boolean {
  try {
    const url = new URL(locationSnapshot, "http://localhost");
    const route = appRouteFromLocationSnapshot(locationSnapshot);
    const homeAnchor = url.pathname === "/" && (["", "#buddy-about", "#buddy-home-main", CREATE_WORLD_ANCHOR].includes(url.hash)
      || Boolean(guestHomeId()) && isGuestHomeLocation(locationSnapshot));
    return isGuestWorkspaceRoute(route) || url.search === "" && (homeAnchor || url.pathname === "/graph" && url.hash === "");
  } catch {
    return false;
  }
}

function signedOutWorkspaceStart(locationSnapshot: string) {
  const route = appRouteFromLocationSnapshot(locationSnapshot);
  if (!isWorkspaceStartRoute(route)) return undefined;
  const entry = workspaceStartHref(route);
  const isBareEntry = locationSnapshot === entry || locationSnapshot === `/${route}`;
  return isBareEntry && !isCanonicalLocalGuestEntry(locationSnapshot) ? route : undefined;
}

function HomeOrWorld({ locationSnapshot, worldEntryTarget }: {
  locationSnapshot: string;
  worldEntryTarget?: HostedWorldEntryTarget;
}) {
  const auth = useHostedAuthStatus();
  const publicId = guestHomeId();
  const interactiveGuest = import.meta.env.VITE_HOSTED_GUEST_GRAPH === "1";
  if (!interactiveGuest && auth.status === "signed_out" && publicId && isGuestHomeLocation(locationSnapshot)) {
    return <GuestReleasePage publicId={publicId} home />;
  }
  if (!interactiveGuest && auth.status === "signed_out" && publicId && locationSnapshot === "/graph") {
    return <GuestProductGraph publicId={publicId} />;
  }
  const route = appRouteFromLocationSnapshot(locationSnapshot);
  const isGuestBuild = auth.status === "signed_out" && isGuestWorkspaceRoute(route);
  const initialHostedWorld = auth.worldEntry?.target === worldEntryTarget ? auth.worldEntry?.world : undefined;
  return <SelectedWorldProvider locationSnapshot={locationSnapshot} guestBuild={isGuestBuild} initialHostedWorld={initialHostedWorld}>
    <SharedBuddyApp locationSnapshot={locationSnapshot} guestBuild={isGuestBuild}
      signedOutStart={auth.status === "signed_out" ? signedOutWorkspaceStart(locationSnapshot) : undefined} />
  </SelectedWorldProvider>;
}

export function App() {
  const locationSnapshot = useSyncExternalStore(
    subscribeSelectedWorldLocation,
    getAppLocationSnapshot,
    getAppLocationSnapshot,
  );
  // The offer belongs to this route occurrence, including across A → B → A visits.
  const worldEntryTarget = useMemo(() => {
    const route = appRouteFromLocationSnapshot(locationSnapshot);
    if (route !== "graph" && route !== "build" && route !== "plan") return undefined;
    const { worldId } = requestedWorldSelection(locationSnapshot);
    return worldId ? { worldId } : undefined;
  }, [locationSnapshot]);
  const guestId = guestReleaseId(locationSnapshot);
  const publicVisit = guestId && import.meta.env.VITE_GUEST_RELEASE_PAGE === "1";
  const allowSignedOutChildren = import.meta.env.PROD && !publicVisit &&
    (isCanonicalLocalGuestEntry(locationSnapshot) || !!signedOutWorkspaceStart(locationSnapshot));
  // Both session outcomes use this code. Only the gate can mount it and open World data.
  const preloadWorkspace = allowSignedOutChildren && !guestHomeId();
  useEffect(() => {
    if (preloadWorkspace) SharedBuddyApp.preload();
  }, [preloadWorkspace]);
  if (publicVisit) return <GuestReleasePage publicId={guestId} />;
  return (
    <HostedAuthGate
      enabled={import.meta.env.PROD}
      allowSignedOutChildren={allowSignedOutChildren}
      worldEntryTarget={worldEntryTarget}
    >
      <HomeOrWorld locationSnapshot={locationSnapshot} worldEntryTarget={worldEntryTarget} />
    </HostedAuthGate>
  );
}
