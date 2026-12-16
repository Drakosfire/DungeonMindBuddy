import { useEffect, useState, type ReactNode } from "react";
import { watchGraphReceipts } from "./graphReceipt";
import { WarmWorldGraph, type GraphClient } from "./appEntryShared";
import { createManagedNativeGraphApi, type GraphProjectionReuse } from "./nativeGraphDemo/managedNativeGraphApi";
import { deferGraphWarmupForTiming } from "./nativeGraphDemo/graphStartupTiming";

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
    const stop = watchGraphReceipts(worldId, () => {
      // Detach even an in-flight warmup. Its completion can no longer
      // replace the next read. Keep server-validated projection reuse.
      warmRead = undefined;
    });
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
      stop();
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
