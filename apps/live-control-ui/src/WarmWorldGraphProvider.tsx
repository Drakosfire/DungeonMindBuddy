import { useEffect, useState, type ReactNode } from "react";
import { watchGraphReceipts } from "./graphReceipt";
import { WarmWorldGraph, type GraphClient } from "./appEntryShared";
import { createManagedNativeGraphApi, type GraphProjectionReuse } from "./nativeGraphDemo/managedNativeGraphApi";
import { isGraphAccessDenied } from "./nativeGraphDemo/nativeGraphDemoApi";

export function WarmWorldGraphProvider({ worldId, warmOnEntry = false, projectionReuse, recoverInterruptedOverview = false, children }: {
  worldId: string | null;
  warmOnEntry?: boolean;
  projectionReuse?: GraphProjectionReuse;
  recoverInterruptedOverview?: boolean;
  children: ReactNode;
}) {
  const [current, setCurrent] = useState<{ worldId: string; api: GraphClient } | null>(null);
  useEffect(() => {
    if (!worldId) return;
    const owned = createManagedNativeGraphApi(worldId, { projectionReuse, recoverInterruptedOverview });
    const lifetime = new AbortController();
    type GraphRead = ReturnType<GraphClient["readGraph"]>;
    let warmRead: { result: GraphRead; signal?: AbortSignal } | undefined;
    let generation = 0;
    const forgetGraph = () => {
      generation++;
      warmRead = undefined;
    };
    const stop = watchGraphReceipts(worldId, () => {
      // Detach even an in-flight warmup. Its completion can no longer
      // replace the next read. Keep server-validated projection reuse.
      forgetGraph();
      // A Graph opened before Undo settled already took the old promise.
      setCurrent(previous => previous?.api.readGraph === readGraph
        ? {worldId, api: {...previous.api}} : previous);
    });
    const changes = new Set<Promise<void>>();
    const readGraph: GraphClient["readGraph"] = (signal, requestOptions) => {
      // A forced fresh visit skips readInitialGraph and comes here directly.
      if (changes.size) return Promise.all(changes).then(() => readGraph(signal, requestOptions));
      const scopedSignal = signal ? AbortSignal.any([lifetime.signal, signal]) : lifetime.signal;
      if (requestOptions?.exact) return owned.api.readGraph(scopedSignal, requestOptions);
      const result = owned.api.readGraph(scopedSignal);
      warmRead = { result, signal };
      void result.then(graph => {
        if (warmRead?.result === result) warmRead = { result: Promise.resolve(graph) };
      }, () => {
        if (warmRead?.result === result) warmRead = undefined;
      });
      return result;
    };
    function readInitialGraph(): GraphRead {
      // A newly mounted Graph must not take a pre-commit promise while
      // another visit is still confirming or recovering the operation.
      if (changes.size) return Promise.all(changes).then(readInitialGraph);
      return warmRead && !warmRead.signal?.aborted ? warmRead.result : readGraph();
    }
    const rememberGraph = (graph: Awaited<GraphRead>, started: number) => {
      if (!lifetime.signal.aborted && generation === started) warmRead = { result: Promise.resolve(graph) };
    };
    async function change<T extends { readonly status: string; readonly graph?: Awaited<GraphRead> }>(request: () => Promise<T>): Promise<T> {
      // A receipt certifies a save, never the cached canvas. Detach reads
      // from before and during the request, even when the response is lost.
      forgetGraph();
      const started = generation;
      let release!: () => void;
      const settled = new Promise<void>(resolve => { release = resolve; });
      changes.add(settled);
      let snapshot: Awaited<GraphRead> | undefined;
      try {
        const result = await request();
        if (result.status === "committed") snapshot = result.graph;
        return result;
      } finally {
        const reusable = generation === started && !warmRead;
        forgetGraph();
        if (snapshot && reusable) rememberGraph(snapshot, generation);
        changes.delete(settled);
        release();
      }
    }
    const { confirmChange, readChange, readCreateContext } = owned.api;
    setCurrent({ worldId, api: {
      ...owned.api, readGraph, readInitialGraph,
      readCreateContext: readCreateContext && (async signal => {
        try {
          return await readCreateContext(signal);
        } catch (error) {
          if (isGraphAccessDenied(error)) forgetGraph();
          throw error;
        }
      }),
      confirmChange: confirmChange && (input => change(() => confirmChange(input))),
      readChange: readChange && ((...args) => change(() => readChange(...args))),
      async prepare(input) {
        const started = generation;
        const result = await owned.api.prepare(input);
        if (result.status === "already_exists") rememberGraph(result.graph, started);
        return result;
      },
      async confirm(operationId) {
        const started = generation;
        const result = await owned.api.confirm(operationId);
        if (result.status === "committed") rememberGraph(result.graph, started);
        return result;
      },
      async readOperation(operationId) {
        const started = generation;
        const result = await owned.api.readOperation(operationId);
        if (result.status === "committed" && result.graph) rememberGraph(result.graph, started);
        return result;
      },
    } });
    return () => {
      stop();
      lifetime.abort();
      owned.invalidate();
    };
  }, [worldId, projectionReuse, recoverInterruptedOverview]);

  const initial = current?.worldId === worldId ? current.api.readInitialGraph : undefined;
  useEffect(() => {
    // The opt-in startup comparison can prefetch before Graph mounts.
    if (warmOnEntry) void initial?.().catch(() => undefined);
  }, [initial, warmOnEntry]);

  return <WarmWorldGraph.Provider value={current?.worldId === worldId ? current.api : null}>
    {children}
  </WarmWorldGraph.Provider>;
}
