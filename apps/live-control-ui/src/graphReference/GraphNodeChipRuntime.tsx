import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import type { GraphNodeChipRuntimeValue } from "./types";

const defaultRuntime: GraphNodeChipRuntimeValue = {
  nodeViews: {},
  activeNodeId: null,
  onSelectNode: () => undefined,
  deltaByNodeId: {},
  exactGraphScope: null,
};

type RuntimeStackEntry = {
  ownerId: symbol;
  value: GraphNodeChipRuntimeValue;
};

let storeState: GraphNodeChipRuntimeValue = defaultRuntime;
/**
 * Mount-order stack keyed by stable owner id.
 * Value updates mutate the owner's slot in place so an earlier provider
 * re-render cannot leapfrog a still-mounted later sibling to the top.
 */
const runtimeStack: RuntimeStackEntry[] = [];
const listeners = new Set<() => void>();

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function publishTopOfStack() {
  const top = runtimeStack.at(-1)?.value ?? defaultRuntime;
  if (top === storeState) return;
  storeState = top;
  for (const listener of listeners) listener();
}

const subscribeToContextOnly = () => () => undefined;
const readStore = () => storeState;
const readDefault = () => defaultRuntime;

const GraphNodeChipRuntimeContext = createContext<GraphNodeChipRuntimeValue | null>(null);

/**
 * Publishes chip runtime for TipTap NodeViews and React consumers.
 * TipTap node views subscribe via the module store (reliable across portals);
 * React children can also read context.
 *
 * Concurrent providers (Plan canvas + graph-reader tool) register by owner id.
 * Unmount restores the previous owner; value updates keep stack order.
 */
export function GraphNodeChipRuntimeProvider({
  value,
  children,
}: {
  value: GraphNodeChipRuntimeValue;
  children: ReactNode;
}) {
  const ownerId = useRef(Symbol("graph-node-chip-runtime-owner")).current;
  const memoized = useMemo(
    () => ({
      nodeViews: value.nodeViews,
      activeNodeId: value.activeNodeId,
      onSelectNode: value.onSelectNode,
      onSelectEditorNode: value.onSelectEditorNode,
      deltaByNodeId: value.deltaByNodeId ?? {},
      exactGraphScope: value.exactGraphScope ?? null,
    }),
    [
      value.activeNodeId,
      value.deltaByNodeId,
      value.exactGraphScope,
      value.nodeViews,
      value.onSelectNode,
      value.onSelectEditorNode,
    ],
  );

  useEffect(() => {
    runtimeStack.push({ ownerId, value: memoized });
    publishTopOfStack();
    return () => {
      const index = runtimeStack.findIndex((entry) => entry.ownerId === ownerId);
      if (index >= 0) {
        runtimeStack.splice(index, 1);
      }
      publishTopOfStack();
    };
    // Mount/unmount only — value updates must not re-push (would reorder the stack).
    // eslint-disable-next-line react-hooks/exhaustive-deps -- ownerId is stable; memoized synced below
  }, [ownerId]);

  useEffect(() => {
    const entry = runtimeStack.find((candidate) => candidate.ownerId === ownerId);
    if (!entry) return;
    entry.value = memoized;
    publishTopOfStack();
  }, [ownerId, memoized]);

  return (
    <GraphNodeChipRuntimeContext.Provider value={memoized}>
      {children}
    </GraphNodeChipRuntimeContext.Provider>
  );
}

export function useGraphNodeChipRuntime(): GraphNodeChipRuntimeValue {
  const fromContext = useContext(GraphNodeChipRuntimeContext);
  const fallback = useSyncExternalStore(
    fromContext ? subscribeToContextOnly : subscribe,
    fromContext ? readDefault : readStore,
    readDefault,
  );
  return fromContext ?? fallback;
}

/** Test-only: reset module store + stack between cases. */
export function __resetGraphNodeChipRuntimeForTests(): void {
  runtimeStack.length = 0;
  publishTopOfStack();
}
