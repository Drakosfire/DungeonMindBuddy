import { useSyncExternalStore } from "react";
import { HostedAuthGate, useHostedAuthStatus } from "./auth/HostedAuthGate";
import { appRouteFromLocationSnapshot, getAppLocationSnapshot, subscribeAppLocation } from "./chrome/appNavigation";
import { SELECTED_WORLD_LOCATION_CHANGED_EVENT, SelectedWorldProvider } from "./selectedWorld/SelectedWorldContext";
import { CREATE_WORLD_ANCHOR } from "./selectedWorld/worldSelectionNavigation";
import { deferredComponent } from "./ui/deferredComponent";
import { isWorkspaceStartRoute } from "./ui/WorkspaceStart";

const SharedBuddyApp = deferredComponent(
  () => import("./BuddyApp").then(module => ({ default: module.BuddyApp })),
  "Buddy",
);
const GuestReleasePage = deferredComponent(
  () => import("./guestRelease/GuestReleasePage").then(module => ({ default: module.GuestReleasePage })),
  "shared World",
);
const GuestProductGraph = deferredComponent(
  () => import("./guestRelease/GuestProductGraph").then(module => ({ default: module.GuestProductGraph })),
  "shared Graph",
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

function isCanonicalLocalGuestEntry(locationSnapshot: string): boolean {
  try {
    const url = new URL(locationSnapshot, "http://localhost");
    const homeAnchor = url.pathname === "/" && (["", "#buddy-about", "#buddy-home-main", CREATE_WORLD_ANCHOR].includes(url.hash)
      || Boolean(guestHomeId()) && isGuestHomeLocation(locationSnapshot));
    const guestBuild = import.meta.env.VITE_HOSTED_GUEST_BUILD === "1" && url.pathname === "/build";
    const guestPlan = import.meta.env.VITE_HOSTED_GUEST_BUILD === "1" && import.meta.env.VITE_HOSTED_GUEST_PLAN === "1" && url.pathname === "/plan";
    const guestPlay = import.meta.env.VITE_HOSTED_GUEST_BUILD === "1" && import.meta.env.VITE_HOSTED_GUEST_PLAN === "1" && import.meta.env.VITE_HOSTED_GUEST_PLAY === "1" && url.pathname === "/play";
    return guestBuild || guestPlan || guestPlay || url.search === "" && (homeAnchor || url.pathname === "/graph" && url.hash === "");
  } catch {
    return false;
  }
}

function signedOutWorkspaceStart(locationSnapshot: string) {
  const route = appRouteFromLocationSnapshot(locationSnapshot);
  return isWorkspaceStartRoute(route) && locationSnapshot === `/${route}`
    && !isCanonicalLocalGuestEntry(locationSnapshot) ? route : undefined;
}

function HomeOrWorld({ locationSnapshot }: { locationSnapshot: string }) {
  const auth = useHostedAuthStatus();
  const publicId = guestHomeId();
  const interactiveGuest = import.meta.env.VITE_HOSTED_GUEST_GRAPH === "1";
  if (!interactiveGuest && auth.status === "signed_out" && publicId && isGuestHomeLocation(locationSnapshot)) {
    return <GuestReleasePage publicId={publicId} home />;
  }
  if (!interactiveGuest && auth.status === "signed_out" && publicId && locationSnapshot === "/graph") {
    return <GuestProductGraph publicId={publicId} />;
  }
  const isGuestBuild = auth.status === "signed_out" && import.meta.env.VITE_HOSTED_GUEST_BUILD === "1"
    && (new URL(locationSnapshot, "http://localhost").pathname === "/build" ||
      import.meta.env.VITE_HOSTED_GUEST_PLAN === "1" && new URL(locationSnapshot, "http://localhost").pathname === "/plan" ||
      import.meta.env.VITE_HOSTED_GUEST_PLAN === "1" && import.meta.env.VITE_HOSTED_GUEST_PLAY === "1" && new URL(locationSnapshot, "http://localhost").pathname === "/play");
  return <SelectedWorldProvider locationSnapshot={locationSnapshot} guestBuild={isGuestBuild}>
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
  const guestId = guestReleaseId(locationSnapshot);
  if (guestId && import.meta.env.VITE_GUEST_RELEASE_PAGE === "1") return <GuestReleasePage publicId={guestId} />;
  return (
    <HostedAuthGate
      enabled={import.meta.env.PROD}
      allowSignedOutChildren={import.meta.env.PROD && (isCanonicalLocalGuestEntry(locationSnapshot) || !!signedOutWorkspaceStart(locationSnapshot))}
    >
      <HomeOrWorld locationSnapshot={locationSnapshot} />
    </HostedAuthGate>
  );
}
