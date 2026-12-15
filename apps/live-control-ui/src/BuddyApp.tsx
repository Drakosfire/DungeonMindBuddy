import { IDENTITY_PARAMS } from "./planSurface/graphReviewWorkbench/graphReviewIdentity";
import { IngestionModule, isRecapEntry } from "./ingestSurface/recapEntry";
import { DocumentReferenceProvider } from "./documentReference/DocumentReferenceProvider";
import { useWorkspacePrimaryNavigation } from "./chrome/WorkspacePrimaryNavigation";
import "./statblocks/render/statblockCampaignTheme.css";
import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import type { GraphProjectionReuse } from "./nativeGraphDemo/managedNativeGraphApi";
import { createBuddyIndexGraphApi, type GuestSource } from "./nativeGraphDemo/buddyIndexGraphApi";
import { AdventureWorkspace, adventureModes } from "./adventure/AdventureWorkspace";
import { AppChrome } from "./chrome/AppChrome";
import { WorkspacePrimaryNavigation } from "./chrome/WorkspacePrimaryNavigation";
import type { AppRouteKey } from "./chrome/appChromeConfig";
import {
  appRouteFromLocationSnapshot,
  interceptPrimaryNavigationClick,
} from "./chrome/appNavigation";
import { BuildOpening } from "./buildSurface/BuildOpening";
import { deferredComponent } from "./ui/deferredComponent";
import { workspaceStartHref, WorkspaceStart, type WorkspaceStartRoute } from "./ui/WorkspaceStart";
import { dungeonMindLoginHref, useHostedAuthStatus } from "./auth/HostedAuthGate";

import {
  useRetrySelectedWorld,
  useSelectedWorldAdmission,
  useSelectedWorld,
} from "./selectedWorld/SelectedWorldContext";
import { CREATE_WORLD_HOME, worldScopedSurfaceHref } from "./selectedWorld/worldSelectionNavigation";
import { SignedInHome, WorldWelcome } from "./home/SignedInHome";
import { homeDestination, rememberHomeContinuation } from "./home/homeContinuation";
import { WorldSelector } from "./selectedWorld/WorldSelector";

import { IsolatedEntry, ManagedWorldGraph, NativeGraphDemo } from "./appEntryShared";
import { initializeWorldGraph } from "./api/liveApi";

const GuestReleaseDrawer = import.meta.env.VITE_GUEST_RELEASE_REVIEW === "1"
  ? deferredComponent(
      () => import("./guestRelease/GuestReleaseDrawer").then(module => ({ default: module.GuestReleaseDrawer })),
      "guest review",
      { reloadAfterLoadFailure: true, loadingFallback: () => false },
    )
  : null;

const LocalWorkspace = deferredComponent(
  () => import("./LocalWorkspace").then(module => ({ default: module.LocalWorkspace })),
  "World workspace",
  { reloadAfterLoadFailure: true, loadingFallback: ({ route }) => route === "build" ? <BuildOpening /> : undefined },
);
const LiveControlApp = deferredComponent(
  () => import("./LiveControlApp").then(module => ({ default: module.LiveControlApp })),
  "Live Control",
  { reloadAfterLoadFailure: true },
);
const LocalWorldSurface = deferredComponent(
  () => import("./localWorld/localWorldSurface/LocalWorldSurface").then(module => ({ default: module.LocalWorldSurface })),
  "local World",
  { reloadAfterLoadFailure: true },
);
const BuildSurfacePage = deferredComponent(() => import("./buildSurface/BuildSurfacePage").then(module => ({ default: module.BuildSurfacePage })), "Build", { reloadAfterLoadFailure: true, loadingFallback: () => <BuildOpening /> });
const StatblockPage = deferredComponent(() => import("./statblocks/StatblockPage").then(module => ({ default: module.StatblockPage })), "Statblock", { reloadAfterLoadFailure: true });
const CombatSurfacePage = deferredComponent(() => import("./combat/CombatSurfacePage").then(module => ({ default: module.CombatSurfacePage })), "Combat", { reloadAfterLoadFailure: true });
const MemoryIngestPage = deferredComponent(() => import("./ingestSurface/MemoryIngestPage").then(module => ({ default: module.MemoryIngestPage })), "Ingest", { reloadAfterLoadFailure: true });
const BuddyHome = deferredComponent(() => import("./home/BuddyHome").then(module => ({ default: module.BuddyHome })), "Buddy Home", { reloadAfterLoadFailure: true });

const workspaceSurfaceModules = {
  build: BuildSurfacePage,
  combat: CombatSurfacePage,
  graph: NativeGraphDemo,
  ingest: MemoryIngestPage,
  ...adventureModes,
  statblock: StatblockPage,
  surface: LiveControlApp,
} satisfies Record<Exclude<AppRouteKey, "index">, { preload: () => void }>;

function BuddyLandingPage() {
  const auth = useHostedAuthStatus();
  return (
    <AppChrome activeRoute="index" localOnlyNavigation={auth.status === "signed_out"} workspaceLayout="bounded">
      <BuddyHome />
    </AppChrome>
  );
}

function GuestWorkspaceStart({ route, retry, pending = false, exactEntry = false }: {
  route: WorkspaceStartRoute;
  retry: () => void;
  pending?: boolean;
  exactEntry?: boolean;
}) {
  return <WorkspaceStart route={route} status={exactEntry
    ? "This guest item couldn’t open. You can open the workspace from the beginning."
    : "The example couldn’t open right now."}>
    {exactEntry
      ? <a href={workspaceStartHref(route)}>Open workspace</a>
      : <button type="button" disabled={pending} onClick={retry}>{pending ? "Opening example…" : "Open the example"}</button>}
    <a href={dungeonMindLoginHref(CREATE_WORLD_HOME)}>Sign in to create a World</a>
  </WorkspaceStart>;
}

function GuestNodeSources({ nodeId, read }: { readonly nodeId: string; readonly read: (id: string) => Promise<readonly GuestSource[]> }) {
  const [sources, setSources] = useState<readonly GuestSource[] | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let active = true;
    setSources(null);
    setError(false);
    void read(nodeId).then(value => { if (active) setSources(value); }).catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [nodeId, read]);
  return <section aria-label="Node sources"><h3>Sources</h3>{error ? <p role="alert">Sources are unavailable.</p> : sources === null ? <p>Opening sources…</p> : sources.length === 0 ? <p>No source excerpts are linked to this node.</p> : sources.map((source, index) => <details key={index}><summary>{source.role === "context" ? "Context" : "Source evidence"}: {source.claim}</summary><p>{source.qualification}</p><blockquote>{source.text}</blockquote></details>)}</section>;
}

export function OpeningManagedWorldGraph({ worldId, worldTitle, stateScopeId, needsInitialization }: {
  readonly worldId: string; readonly worldTitle: string; readonly stateScopeId: string;
  readonly needsInitialization: boolean;
}) {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<"opening" | "ready" | "error">(needsInitialization ? "opening" : "ready");
  const pending = useRef<{ worldId: string; result: ReturnType<typeof initializeWorldGraph> } | null>(null);
  useEffect(() => {
    if (!needsInitialization) { setState("ready"); return; }
    let current = true;
    setState("opening");
    if (pending.current?.worldId !== worldId) {
      pending.current = { worldId, result: initializeWorldGraph(worldId) };
    }
    const result = pending.current.result;
    void result.then(() => {
      if (current) setState("ready");
    }, () => { if (current) setState("error"); }).finally(() => {
      if (pending.current?.result === result) pending.current = null;
    });
    return () => { current = false; };
  }, [worldId, needsInitialization, attempt]);
  if (state === "opening") return <main className="app-status" role="status">Preparing your World graph…</main>;
  if (state === "error") return <main className="app-status"><p role="alert">Your World graph could not be opened. Please try again.</p><button type="button" onClick={() => setAttempt(value => value + 1)}>Retry</button></main>;
  return <ManagedWorldGraph worldId={worldId} worldTitle={worldTitle} stateScopeId={stateScopeId} openBuildHref={worldScopedSurfaceHref("/build", worldId)} freshInitialRead={needsInitialization} />;
}

function BuddyGraphPage({
  localOnlyNavigation = false,
}: {
  readonly localOnlyNavigation?: boolean;
}) {
  const auth = useHostedAuthStatus();
  const selectedWorld = useSelectedWorld();
  const admitted = auth.status === "local_operator" || auth.status === "authenticated" && auth.subject !== null;
  const managedWorldId = admitted && selectedWorld.kind === "managed" ? selectedWorld.worldId : null;
  const stateScopeId = auth.status === "authenticated"
    ? JSON.stringify(["hosted", auth.subject, managedWorldId])
    : `managed:${managedWorldId}`;
  const guest = auth.status === "signed_out";
  const playgroundApi = useMemo(() => createBuddyIndexGraphApi({ recoverExpiredOnGraphRead: guest }), [guest]);
  const [guestGeneration, setGuestGeneration] = useState(0);
  const [resetting, setResetting] = useState(false);
  const [resetError, setResetError] = useState("");
  const [legacyWorldsOpen, setLegacyWorldsOpen] = useState(false);

  let explorer: ReactNode;
  if (managedWorldId && selectedWorld.kind === "managed") {
    explorer = <OpeningManagedWorldGraph key={stateScopeId} worldId={managedWorldId}
      worldTitle={selectedWorld.name} stateScopeId={stateScopeId}
      needsInitialization={selectedWorld.graphStatus === "provisioning"} />;
  } else if (auth.status === "local_operator") {
    explorer = <NativeGraphDemo api={playgroundApi} embedded mode="playground" />;
  } else if (auth.status === "signed_out" && import.meta.env.VITE_HOSTED_GUEST_GRAPH === "1") {
    explorer = <>
      <div><button type="button" disabled={resetting} onClick={() => {
        if (!window.confirm("Reset your Sizzek World changes?")) return;
        setResetting(true);
        setResetError("");
        void playgroundApi.reset().then(() => setGuestGeneration(value => value + 1))
          .catch(() => setResetError("The reset outcome could not be confirmed. Refresh to reopen your session."))
          .finally(() => setResetting(false));
      }}>Reset guest World</button>{resetError && <span role="alert">{resetError}</span>}</div>
      {resetting ? <p role="status">Resetting your World…</p> :
        <NativeGraphDemo key={guestGeneration} api={playgroundApi} embedded mode="playground" worldTitle="Sizzek World"
          renderGuestStart={(retry, pending) => <GuestWorkspaceStart route="graph" retry={retry} pending={pending} />}
          renderGuestNodeDetails={id => <GuestNodeSources key={id} nodeId={id} read={playgroundApi.readSources} />} />}
    </>;
  } else if (auth.status === "signed_out") {
    explorer = <WorkspaceStart route="graph" status="Sign in to work in your own World.">
      <a href={dungeonMindLoginHref("/graph")}>Sign in with DungeonMind</a>
    </WorkspaceStart>;
  } else {
    explorer = <main className="app-status" aria-labelledby="buddy-playground-title">
      <p className="module-muted">BUDDY · PLAYGROUND</p>
      <h1 id="buddy-playground-title">Buddy graph playground</h1>
      <p>Choose a managed World in the navigation above to load its native graph. The synthetic playground is available on local Buddy deployments only.</p>
    </main>;
  }

  return (
    <AppChrome activeRoute="graph" localOnlyNavigation={localOnlyNavigation} workspaceLayout="bounded">
      {explorer}
      {GuestReleaseDrawer && auth.status === "authenticated" && managedWorldId &&
        <GuestReleaseDrawer key={stateScopeId} worldId={managedWorldId} />}
      {auth.status === "local_operator" && !managedWorldId && <details className="buddy-index-legacy" onToggle={(event) => setLegacyWorldsOpen(event.currentTarget.open)}>
        <summary>Existing browser-only Worlds and notes</summary>
        <p>These older Worlds stay in this browser and remain separate from the private DungeonMind graph above. Opening them does not migrate or publish them.</p>
        {legacyWorldsOpen
          ? <LocalWorldSurface />
          : null}
      </details>}
    </AppChrome>
  );
}

export function BuddyApp({ locationSnapshot, guestBuild = false, signedOutStart }: {
  locationSnapshot: string;
  guestBuild?: boolean;
  signedOutStart?: WorkspaceStartRoute;
}) {
  const auth = useHostedAuthStatus();
  const route = appRouteFromLocationSnapshot(locationSnapshot);
  const selectedWorld = useSelectedWorld();
  const routeParams = new URL(locationSnapshot, "http://localhost").searchParams;
  const buildDraftWithoutWorld = route === "build" && !["documentId", "nativeDocument", "pdf", "pdfReview", "world"]
    .some(param => routeParams.has(param));
  const worldPicker = auth.status === "authenticated" && selectedWorld.kind === "legacy"
    && route !== "index" && route !== "surface" && !buildDraftWithoutWorld;
  return (
    <WorkspacePrimaryNavigation route={route}
      localOnly={worldPicker || guestBuild || !!signedOutStart || (route === "index" && auth.status === "signed_out")}
      signInReturnTo={signedOutStart ? locationSnapshot : undefined}>
      {signedOutStart ? (
        <WorkspaceStart route={signedOutStart} status="Sign in to work in your own World.">
          <a href={dungeonMindLoginHref(locationSnapshot)}>Sign in with DungeonMind</a>
        </WorkspaceStart>
      ) : <BuddySurface routeParams={routeParams} worldPicker={worldPicker} route={route} locationSnapshot={locationSnapshot} guestBuild={guestBuild} />}
    </WorkspacePrimaryNavigation>
  );
}

function BuddySurface({ locationSnapshot, routeParams, route, guestBuild, worldPicker }: {
  routeParams: URLSearchParams;
  worldPicker: boolean;
  locationSnapshot: string;
  route: AppRouteKey;
  guestBuild: boolean;
}) {
  const auth = useHostedAuthStatus();
  const selectedWorld = useSelectedWorld();
  const retrySelectedWorld = useRetrySelectedWorld();
  const toolbar = useWorkspacePrimaryNavigation()?.documentHost;
  const admission = useSelectedWorldAdmission();
  const projectionAccount = auth.status === "authenticated" && !guestBuild ? auth.subject : null;
  const projectionWorld = selectedWorld.kind === "managed" ? selectedWorld.worldId : null;
  const projectionReuse = useMemo<GraphProjectionReuse | undefined>(() =>
    projectionAccount && projectionWorld ? {} : undefined, [projectionAccount, projectionWorld]);

  useEffect(() => {
    if (guestBuild || auth.status !== "authenticated" || !auth.subject || admission.kind !== "managed") return;
    const href = homeDestination(locationSnapshot, admission.worldId);
    if (href) rememberHomeContinuation(auth.subject, admission.name, href);
  }, [admission, auth.status, auth.subject, guestBuild, locationSnapshot]);
  const hostedLiveControl = route === "surface" && auth.status === "authenticated";
  const preloadRecap = route === "ingest" && isRecapEntry(projectionWorld, routeParams);
  const canOpenWorkspace = !worldPicker && (selectedWorld.kind === "managed" || selectedWorld.kind === "legacy");
  useEffect(() => {
    if (route === "index" || hostedLiveControl || !canOpenWorkspace) return;
    if (route === "graph" && selectedWorld.kind === "legacy" && auth.status === "signed_out"
      && import.meta.env.VITE_HOSTED_GUEST_GRAPH !== "1") return;
    if (route !== "graph" || selectedWorld.kind !== "legacy") LocalWorkspace.preload();
    workspaceSurfaceModules[route].preload();
    if (preloadRecap) IngestionModule.preload();
  }, [route, canOpenWorkspace, preloadRecap, selectedWorld.kind, auth.status, hostedLiveControl]);
  if (route === "index") return <IsolatedEntry>{auth.status === "authenticated"
    ? <DocumentReferenceProvider worldName={selectedWorld.kind === "managed" ? selectedWorld.name : undefined} worldId={selectedWorld.kind === "managed" ? selectedWorld.worldId : null}
      sourceIdentity={auth.subject ?? ""} toolbar={toolbar} editorAccount={auth.subject}>
      <SignedInHome createWorld={locationSnapshot === CREATE_WORLD_HOME} requestedWorldId={new URL(locationSnapshot, "http://localhost").searchParams.get("world")?.trim() ?? null} />
    </DocumentReferenceProvider> : <BuddyLandingPage />}</IsolatedEntry>;
  if (hostedLiveControl) return <IsolatedEntry>
    <AppChrome activeRoute="surface">
      <main className="workspace-start" aria-labelledby="live-control-unavailable-title">
        <h1 id="live-control-unavailable-title">Live Control is available in local operator mode</h1>
        <p>Use Adventure to run your session or Combat Tracker to open an encounter.</p>
        <div className="workspace-start__actions">
          <a href={worldScopedSurfaceHref("/", admission.kind === "managed" ? admission.worldId : null)}
            onClick={interceptPrimaryNavigationClick}>Return to Home</a>
        </div>
      </main>
    </AppChrome>
  </IsolatedEntry>;
  if (selectedWorld.kind === "loading") {
    return route === "build" ? <BuildOpening /> : <main className="app-status" role="status">Verifying World selection…</main>;
  }
  if (selectedWorld.kind === "error") {
    if (guestBuild && (route === "build" || route === "plan" || route === "play")) {
      return <IsolatedEntry><AppChrome activeRoute={route} localOnlyNavigation>
        <GuestWorkspaceStart route={route} retry={retrySelectedWorld}
          exactEntry={routeParams.has("world") || routeParams.has("documentId") || routeParams.has("run")} />
      </AppChrome></IsolatedEntry>;
    }
    const error = <main className="app-status app-error" role="alert">
      <h1>World selection unavailable</h1>
      <p>{selectedWorld.message}</p>
      <button type="button" onClick={retrySelectedWorld}>Retry selection</button>
      <WorldSelector />
    </main>;
    return error;
  }
  if (worldPicker) {
    return <IsolatedEntry>
      <DocumentReferenceProvider worldId={null} sourceIdentity={JSON.stringify([auth.subject, route])} toolbar={toolbar} editorAccount={auth.subject}>
      <AppChrome activeRoute={route} workspaceLayout="bounded">
        <WorldWelcome key={route} route={route} />
      </AppChrome>
      </DocumentReferenceProvider>
    </IsolatedEntry>;
  }
  if (route === "graph" && selectedWorld.kind === "legacy") {
    return <IsolatedEntry>
      <BuddyGraphPage />
    </IsolatedEntry>;
  }
  const pageAdmitted = admission.kind !== "loading";
  let content;
  if (route === "plan" || route === "play") {
    content = <AdventureWorkspace route={route} admitted={pageAdmitted} />;
  } else if (!pageAdmitted) {
    content = route === "build" ? <BuildOpening /> : <main className="app-status" role="status">Verifying page selection…</main>;
  } else if (route === "graph") {
    content = <BuddyGraphPage />;
  } else if (route === "ingest") {
    // Replace the review controller when back/forward changes its exact-run identity.
    content = <MemoryIngestPage key={IDENTITY_PARAMS.map(name => routeParams.get(name) ?? "").join("::")} />;
  } else if (route === "combat") {
    content = <CombatSurfacePage />;
  } else if (route === "statblock") {
    content = <StatblockPage />;
  } else if (route === "build") {
    content = <BuildSurfacePage />;
  } else {
    content = <LiveControlApp />;
  }
  return <LocalWorkspace route={route} pageAdmitted={pageAdmitted} projectionReuse={projectionReuse}>{content}</LocalWorkspace>;
}
