// Capture the entry URL before workspace navigation can change the timing mode.
import "./nativeGraphDemo/graphStartupTiming";
import { createContext, useContext, useMemo, type ReactNode } from "react";
import { useHostedAuthStatus } from "./auth/HostedAuthGate";
import type { ManagedNativeGraphApiClient } from "./nativeGraphDemo/managedNativeGraphApi";
import { SurfaceContextProvider } from "./surfaceInteraction/contextHost";
import { PeekRegionProvider } from "./surfaceInteraction/peekHost";
import { deferredComponent } from "./ui/deferredComponent";

export const NativeGraphDemo = deferredComponent(
  () => import("./nativeGraphDemo/NativeGraphDemo").then(module => ({ default: module.NativeGraphDemo })),
  "Graph",
  { reloadAfterLoadFailure: true },
);

const DirectSessions = deferredComponent(
  () => import("./nativeGraphDemo/DirectSessions").then(module => ({default: module.DirectSessions})),
  "Sessions",
);

const DirectConnections = deferredComponent(
  () => import("./nativeGraphDemo/DirectSessions").then(module => ({default: module.DirectConnections})),
  "Connections",
);

export type GraphClient = ManagedNativeGraphApiClient["api"];
export const WarmWorldGraph = createContext<GraphClient | null>(null);

export function directOwnerGraphView(params: URLSearchParams, worldId?: string | null) {
  const view = params.get("view");
  if (!worldId || params.get("world") !== worldId || params.get("node") || params.get("edge")) return null;
  return view === "sessions" || view === "connections" ? view : null;
}

export function ManagedWorldGraph({ worldId, worldTitle, stateScopeId, openBuildHref, freshInitialRead = false }: {
  readonly worldId?: string;
  readonly worldTitle: string;
  readonly stateScopeId: string;
  readonly openBuildHref: string;
  readonly freshInitialRead?: boolean;
}) {
  const auth = useHostedAuthStatus();
  const api = useContext(WarmWorldGraph);
  const params = new URLSearchParams(window.location.search);
  const linkedNodeId = worldId && params.get("world") === worldId ? params.get("node") : null;
  const linkedEdgeId = worldId && params.get("world") === worldId ? params.get("edge") : null;
  const currentApi = useMemo(() => api && freshInitialRead
    ? { ...api, readInitialGraph: () => api.readGraph() } : api, [api, freshInitialRead]);
  const directView = directOwnerGraphView(params, worldId);
  if (currentApi?.readSessions && worldId && directView) {
    const View = directView === "connections" ? DirectConnections : DirectSessions;
    return <View key={stateScopeId} api={currentApi} world={worldId} title={worldTitle} scope={stateScopeId}/>;
  }
  return currentApi
    ? <NativeGraphDemo api={currentApi} embedded mode="managed" worldTitle={worldTitle} stateScopeId={stateScopeId} openBuildHref={openBuildHref} entityOnlyDetails={auth.status === "authenticated"} linkedNodeId={linkedNodeId} linkedEdgeId={linkedEdgeId} />
    : <main className="app-status" role="status">Loading World graph…</main>;
}

export function IsolatedEntry({ children }: { readonly children: ReactNode }) {
  return (
    <SurfaceContextProvider>
      <PeekRegionProvider>
        {children}
      </PeekRegionProvider>
    </SurfaceContextProvider>
  );
}
