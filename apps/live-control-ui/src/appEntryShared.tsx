import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { AgentInteractionProvider } from "./agentInteraction/AgentInteractionProvider";
import { useHostedAuthStatus } from "./auth/HostedAuthGate";
import { createManagedNativeGraphApi, type GraphProjectionReuse } from "./nativeGraphDemo/managedNativeGraphApi";
import { SurfaceContextProvider } from "./surfaceInteraction/contextHost";
import { PeekRegionProvider } from "./surfaceInteraction/peekHost";
import { deferredComponent } from "./ui/deferredComponent";
import { deferGraphWarmupForTiming } from "./nativeGraphDemo/graphStartupTiming";

export const NativeGraphDemo = deferredComponent(
  () => import("./nativeGraphDemo/NativeGraphDemo").then(module => ({ default: module.NativeGraphDemo })),
  "Graph",
  { reloadAfterLoadFailure: true },
);

type GraphClient = ReturnType<typeof createManagedNativeGraphApi>["api"];
const WarmWorldGraph = createContext<GraphClient | null>(null);

export function WarmWorldGraphProvider({ worldId, warmOnEntry = true, projectionReuse, children }: {
  worldId: string | null;
  warmOnEntry?: boolean;
  projectionReuse?: GraphProjectionReuse;
  children: ReactNode;
}) {
  const [current, setCurrent] = useState<{ worldId: string; api: GraphClient } | null>(null);
  useEffect(() => {
    if (!worldId) return;
    const owned = createManagedNativeGraphApi(worldId, { projectionReuse });
    const lifetime = new AbortController();
    type GraphRead = ReturnType<GraphClient["readGraph"]>;
    let warmRead: { result: GraphRead; signal?: AbortSignal } | undefined;
    const readGraph: GraphClient["readGraph"] = signal => {
      const result = owned.api.readGraph(signal
        ? AbortSignal.any([lifetime.signal, signal]) : lifetime.signal);
      warmRead = { result, signal };
      void result.then(graph => {
        if (warmRead?.result === result) warmRead = { result: Promise.resolve(graph) };
      }, () => {
        if (warmRead?.result === result) warmRead = undefined;
      });
      return result;
    };
    const readInitialGraph = () => warmRead && !warmRead.signal?.aborted ? warmRead.result : readGraph();
    const rememberGraph = (graph: Awaited<GraphRead>) => {
      if (!lifetime.signal.aborted) warmRead = { result: Promise.resolve(graph) };
    };
    setCurrent({ worldId, api: {
      ...owned.api, readGraph, readInitialGraph,
      async prepare(input) {
        const result = await owned.api.prepare(input);
        if (result.status === "already_exists") rememberGraph(result.graph);
        return result;
      },
      async confirm(operationId) {
        const result = await owned.api.confirm(operationId);
        if (result.status === "committed") rememberGraph(result.graph);
        return result;
      },
      async readOperation(operationId) {
        const result = await owned.api.readOperation(operationId);
        if (result.status === "committed" && result.graph) rememberGraph(result.graph);
        return result;
      },
    } });
    return () => {
      lifetime.abort();
      owned.invalidate();
    };
  }, [worldId, projectionReuse]);

  useEffect(() => {
    if (warmOnEntry && !deferGraphWarmupForTiming && current?.worldId === worldId) {
      void current.api.readInitialGraph?.();
    }
  }, [current, worldId, warmOnEntry]);

  return <WarmWorldGraph.Provider value={current?.worldId === worldId ? current.api : null}>
    {children}
  </WarmWorldGraph.Provider>;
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
  return currentApi
    ? <NativeGraphDemo api={currentApi} embedded mode="managed" worldTitle={worldTitle} stateScopeId={stateScopeId} openBuildHref={openBuildHref} entityOnlyDetails={auth.status === "authenticated"} linkedNodeId={linkedNodeId} linkedEdgeId={linkedEdgeId} />
    : <main className="app-status" role="status">Loading World graph…</main>;
}

export function IsolatedEntry({ children }: { readonly children: ReactNode }) {
  return (
    <AgentInteractionProvider>
      <SurfaceContextProvider>
        <PeekRegionProvider>
          {children}
        </PeekRegionProvider>
      </SurfaceContextProvider>
    </AgentInteractionProvider>
  );
}
