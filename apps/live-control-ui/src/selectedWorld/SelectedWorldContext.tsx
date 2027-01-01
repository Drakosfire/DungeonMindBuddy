import { watchPeerCatalog } from "./worldCatalogChange";
import { clearGuestBuildSession, openGuestBuildWorld, reusableGuestBuildWorld } from "../guestWorld/guestBuildSession";
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";

import { getExtractionRun, getHostedWorldContainer, getNativeGraphAccessGeneration, getPlayRun, getWorldOwnedPlanSnapshot, getWorkspaceDocumentAny, getWorkspaceDocumentSnapshot, listWorldContainers } from "../api/liveApi";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import { appRouteFromLocationSnapshot, normalizeAppPathname } from "../chrome/appNavigation";
import type { ExtractionRunRecord, WorkspaceDocumentRecord, WorkspaceDocumentSnapshot, WorldContainerRecord, WorldOwnedPlanRecordV2, WorldOwnedPlanSnapshotV2 } from "../api/types";

type WorkspaceDocumentRecordAny = WorkspaceDocumentRecord | WorldOwnedPlanRecordV2;

export interface VerifiedManagedWorld {
  kind: "managed";
  worldId: string;
  name: string;
  documentId: string | null;
  graphStatus?: NonNullable<WorldContainerRecord["native_graph_binding"]>["status"];
}

export type SelectedWorldState =
  | { kind: "legacy" }
  | { kind: "loading"; requestedWorldId: string | null }
  | { kind: "error"; message: string }
  | VerifiedManagedWorld;

const unavailable={worldId:null,unscoped:false,checking:null};
const ConversationWorldContext=createContext<{worldId:string|null;unscoped:boolean;checking:string|null}>(unavailable);
export function useConversationWorld() { return useContext(ConversationWorldContext); }

const SelectedWorldContext = createContext<SelectedWorldState>({ kind: "legacy" });
// Route/work admission is separate from the lifetime of an already verified World.
const SelectedWorldAdmissionContext = createContext<SelectedWorldState>({ kind: "legacy" });
const AdmittedDocumentSnapshotContext = createContext<WorkspaceDocumentSnapshot | WorldOwnedPlanSnapshotV2 | null>(null);
export type AdmittedExtractionRun = {
  run: ExtractionRunRecord;
  search: string;
  accessGeneration: number;
};
const AdmittedExtractionRunContext = createContext<AdmittedExtractionRun | null>(null);
const SelectedWorldRetryContext = createContext<() => void>(() => undefined);
export const SELECTED_WORLD_LOCATION_CHANGED_EVENT = "dmb:selected-world-location-changed";

export function announceSelectedWorldLocationChange(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new Event(SELECTED_WORLD_LOCATION_CHANGED_EVENT));
  }
}

/** This is a volatile read-through for existing pure Build admission helpers, not authority. */
let currentVerifiedManagedWorld: VerifiedManagedWorld | null = null;

export function getVerifiedManagedWorld(): VerifiedManagedWorld | null {
  return currentVerifiedManagedWorld;
}

export function requestedWorldSelection(locationSnapshot: string): {
  worldId: string | null;
  documentId: string | null;
  runId: string | null;
  extractionRunId: string | null;
  explicit: boolean;
} {
  const url = new URL(locationSnapshot, "http://localhost");
  const route = appRouteFromLocationSnapshot(`${url.pathname}${url.search}`);
  const explicit = url.searchParams.has("world");
  const worldId = url.searchParams.get("world")?.trim() || null;
  const documentId = ["plan", "build", "ingest"].includes(route)
    ? url.searchParams.get("documentId")?.trim() || null
    : null;
  const runId = !explicit && route === "play"
    ? url.searchParams.get("run")?.trim() || null
    : null;
  const extractionRunId = !explicit && !documentId && route === "ingest"
    ? url.searchParams.get("extractionRunId")?.trim() || null
    : null;
  return { worldId, documentId, runId, extractionRunId, explicit };
}

function selectionIdentity(selection: ReturnType<typeof requestedWorldSelection>): string {
  return JSON.stringify([selection.explicit, selection.worldId, selection.documentId,
    selection.runId, selection.extractionRunId]);
}

export function verifyManagedWorldSelection(input: {
  requestedWorldId: string | null;
  document: WorkspaceDocumentRecordAny | null;
  worlds: readonly WorldContainerRecord[];
}): SelectedWorldState {
  const worldOwnedPlan = input.document?.schema_version === "dmb_world_owned_plan_record_v2";
  const page = input.document?.kind === "worldbuilding_source";
  const documentWorldId = input.document?.world_id?.trim()
    || (!worldOwnedPlan && !page && input.worlds.some((world) => world.world_id === input.document?.campaign_id)
      ? input.document?.campaign_id : null);
  const selectedId = input.requestedWorldId ?? documentWorldId;
  if (!selectedId) return { kind: "legacy" };
  const world = input.worlds.find((candidate) => candidate.world_id === selectedId);
  if (!world) return { kind: "error", message: `Unknown managed World: ${selectedId}` };
  if (input.document && (documentWorldId !== selectedId || (worldOwnedPlan
    ? input.document.kind !== "plan" || input.document.campaign_id !== null
    : !page && input.document.campaign_id !== selectedId))) {
    return { kind: "error", message: `Document ${input.document.document_id} does not belong to World ${selectedId}.` };
  }
  return {
    kind: "managed",
    worldId: world.world_id,
    name: world.name,
    documentId: input.document?.document_id ?? null,
    ...(world.native_graph_binding ? { graphStatus: world.native_graph_binding.status } : {}),
  };
}

function useManagedWorldSelection(
  locationSnapshot: string, enabled: boolean, initialHostedWorld?: WorldContainerRecord,
) {
  const auth = useHostedAuthStatus();
  const hosted = auth.status === "authenticated";
  const selection = requestedWorldSelection(locationSnapshot);
  const selectionKey = selectionIdentity(selection);
  const location = new URL(locationSnapshot, "http://localhost");
  const pathname = normalizeAppPathname(location.pathname);
  const isHome = pathname === "/";
  const route = appRouteFromLocationSnapshot(locationSnapshot);
  const hostedPlanDocument = hosted && route === "plan" && selection.documentId !== null;
  const coldBuildPage = hosted && route === "build" && selection.documentId !== null
    && initialHostedWorld !== undefined && initialHostedWorld.world_id === selection.worldId;
  const [retryGeneration, setRetryGeneration] = useState(0);
  // Each selector transition owns fresh page admission, including A→B→A.
  const principal=JSON.stringify([auth.status,auth.subject]);
  const selectionScope = useMemo(() => ({ key: selectionKey,principal }), [selectionKey, retryGeneration, isHome, hostedPlanDocument, coldBuildPage, enabled, principal]);
  const [loaded, setLoaded] = useState<{
    scope: typeof selectionScope;
    value: SelectedWorldState;
    documentSnapshot?: WorkspaceDocumentSnapshot | WorldOwnedPlanSnapshotV2;
    extractionRun?: AdmittedExtractionRun;
  } | null>(null);
  const retry = useCallback(() => {
    setLoaded(null);
    setRetryGeneration((current) => current + 1);
  }, []);
  const continuedWorldOnly = loaded?.scope.principal===principal && selection.explicit && Boolean(selection.worldId)
    && !selection.documentId && !selection.runId && !selection.extractionRunId
    && loaded?.value.kind === "managed" && loaded.value.worldId === selection.worldId
    && (!isHome || loaded.scope === selectionScope);
  const admission = useMemo<SelectedWorldState>(() => continuedWorldOnly && loaded?.value.kind === "managed"
    ? { ...loaded.value, documentId: null }
    : !selection.explicit && !selection.documentId && !selection.runId && !selection.extractionRunId
    ? { kind: "legacy" }
    : loaded?.scope === selectionScope
      ? loaded.value
      : { kind: "loading", requestedWorldId: selection.worldId },
    [continuedWorldOnly, loaded, selectionScope]);
  const state = useMemo<SelectedWorldState>(() => admission.kind === "loading"
    && selection.explicit && selection.worldId && loaded?.scope.principal===principal && loaded.value.kind === "managed"
    && loaded.value.worldId === selection.worldId
    ? { ...loaded.value, documentId: null }
    : admission, [admission, loaded, selection.explicit, selection.worldId,principal]);

  // A page may fail or stall independently of its explicit World lookup.
  // Keep the receipt separate. It never admits a page or supplies an editor.
  const [access,setAccess]=useState<{principal:string;worldId:string}>();
  const sameAccess=enabled && access && access.principal===principal
    && selection.worldId===access.worldId;
  useLayoutEffect(()=>{
    if (access && !sameAccess) setAccess(undefined);
  },[access,sameAccess]);
  const conversationWorldId=state.kind==="managed" ? state.worldId : sameAccess ? access.worldId : null;

  // Only Home can recheck its selection without interrupting an editor.
  // A peer signal is a hint. Keep a surviving World mounted and let the
  // usual authenticated lookup resolve absence or an in-flight admission.
  useLayoutEffect(() => {
    const id = selection.worldId;
    if (!enabled || !hosted || !isHome || !id) return;
    let pending: AbortController | undefined;
    const stop = watchPeerCatalog(() => {
      pending?.abort();
      pending = new AbortController();
      const { signal } = pending;
      void listWorldContainers(signal).then(({records}) => {
        if (signal.aborted || records.some(record => record.world_id === id)) return;
        setAccess(undefined);
        retry();
      }).catch(() => { /* A failed catalog read cannot establish removal. */ });
    });
    return () => { stop?.(); pending?.abort(); };
  }, [enabled, hosted, isHome, selection.worldId, principal, retry]);

  const matchesExtractionHandoff = pathname === "/ingest"
    && loaded?.extractionRun?.search === location.search;
  useLayoutEffect(() => {
    if (!enabled) { setLoaded(null); return; }
    if (loaded?.value.kind === "managed" && loaded.scope !== selectionScope
      && (loaded.scope.principal!==selectionScope.principal || !selection.explicit || selection.worldId !== loaded.value.worldId)) {
      // A committed World boundary ends eligibility of the previous receipt.
      // It cannot be reused if navigation returns before the new read settles.
      setLoaded(null);
    } else if (loaded?.extractionRun && !matchesExtractionHandoff
      && !(loaded.scope === selectionScope && selection.extractionRunId)) {
      setLoaded({ ...loaded, extractionRun: undefined });
    }
  }, [enabled, loaded, matchesExtractionHandoff, selectionScope, selection.explicit, selection.extractionRunId, selection.worldId]);

  useEffect(() => {
    if (!enabled) return;
    if (continuedWorldOnly && loaded?.value.kind === "managed") {
      if (loaded.scope !== selectionScope || loaded.value.documentId !== null) {
        setLoaded({
          scope: selectionScope,
          value: { ...loaded.value, documentId: null },
          extractionRun: matchesExtractionHandoff ? loaded.extractionRun : undefined,
        });
      }
      return;
    }
    if (!selection.explicit && !selection.documentId && !selection.runId && !selection.extractionRunId) return;
    const catalogRequest = new AbortController();
    let cancelled = false;
    const accessGeneration = hosted ? getNativeGraphAccessGeneration() : null;
    const readHostedEntry = async <T,>(read: () => Promise<T>): Promise<T> => {
      try {
        return await read();
      } catch (error) {
        // A successful response can still lose its body. Retry only the failed
        // entry read while this selection and its signed-in account are current.
        if (!(error instanceof TypeError) || catalogRequest.signal.aborted
          || accessGeneration !== getNativeGraphAccessGeneration()) throw error;
        return read();
      }
    };
    const lookupWorld=async (id:string)=>{
      try {
        const initial = retryGeneration === 0 && initialHostedWorld?.world_id === id
          ? initialHostedWorld : undefined;
        const record = hosted
          ? initial ?? await readHostedEntry(() => getHostedWorldContainer(id, catalogRequest.signal))
          : (await listWorldContainers(catalogRequest.signal)).records.find(item => item.world_id === id);
        if (!record) throw new Error(`Unknown managed World: ${id}`);
        // A mismatched response revokes the old receipt immediately, even
        // if the concurrent page lookup never settles.
        if (record.world_id!==id) throw new Error("World access could not be verified.");
        if (!cancelled && selection.worldId===id) {
          setAccess({principal,worldId:id});
        }
        return record;
      } catch (error) {
        if (!cancelled) setAccess(undefined);
        throw error;
      }
    };

    void (async () => {
      try {
        if (selection.explicit && !selection.worldId) {
          setLoaded({ scope: selectionScope, value: { kind: "error", message: "World selection is empty." } });
          return;
        }
        const readDocument = async (documentId: string) => {
          if (coldBuildPage) {
            const snapshot = await readHostedEntry(() =>
              getWorkspaceDocumentSnapshot(documentId, catalogRequest.signal));
            const record = snapshot.record;
            if (snapshot.schema_version !== "dmb_workspace_document_snapshot_v1"
              || record?.schema_version !== "dmb_workspace_document_record_v1"
              || record.kind !== "worldbuilding_source" || record.document_id !== documentId) {
              throw new Error("The saved Build Page could not be verified.");
            }
            return { record, documentSnapshot: snapshot };
          }
          if (!hostedPlanDocument) return { record: await getWorkspaceDocumentAny(documentId) };
          // The hosted Plan read uses the snapshot route's exact ownership policy.
          const snapshot = await readHostedEntry(() => getWorldOwnedPlanSnapshot(documentId, catalogRequest.signal));
          const record = snapshot.record;
          if (snapshot.schema_version !== "dmb_workspace_document_snapshot_v2"
            || record?.schema_version !== "dmb_world_owned_plan_record_v2"
            || record.scope_mode !== "world"
            || record.document_id !== documentId) {
            throw new Error("The saved Plan could not be verified.");
          }
          return { record, documentSnapshot: snapshot };
        };
        const explicitWorld=selection.worldId && (hosted || auth.status==="local_operator")
          ? selection.worldId : null;
        const [documentRead,resolvedWorld]=explicitWorld
          ? await Promise.all([
            selection.documentId ? readDocument(selection.documentId) : null,
            lookupWorld(explicitWorld),
          ])
          : [selection.documentId ? await readDocument(selection.documentId) : null,null] as const;
        if (cancelled) return;
        const document = documentRead?.record ?? null;
        const worldOwnedPlan = document?.schema_version === "dmb_world_owned_plan_record_v2";
        // An exact Play link can arrive without a World query. Resolve the
        // server-owned Run before mounting Play, so its campaign cannot be
        // hydrated under the legacy C1/C2 shell by default.
        const run = selection.runId ? await getPlayRun(selection.runId) : null;
        if (cancelled) return;
        const extractionAccessGeneration = selection.extractionRunId ? getNativeGraphAccessGeneration() : null;
        const extractionRun = selection.extractionRunId
          ? await getExtractionRun(selection.extractionRunId)
          : null;
        if (cancelled) return;
        const extractionCampaignId = extractionRun?.campaign_id?.trim() || null;
        if (extractionRun && !extractionCampaignId) {
          throw new Error(`Extraction Run ${selection.extractionRunId} has no campaign binding.`);
        }
        if (!selection.explicit && document && document.kind !== "worldbuilding_source" && !worldOwnedPlan && document.campaign_id !== null && /^longmont-c[12]$/.test(document.campaign_id)
          && (!document.world_id || document.world_id === "eldyrwild")) {
          if (!cancelled) setLoaded({ scope: selectionScope, value: { kind: "legacy" } });
          return;
        }
        if (!selection.explicit && run && /^longmont-c[12]$/.test(run.campaign_id)) {
          if (!cancelled) setLoaded({ scope: selectionScope, value: { kind: "legacy" } });
          return;
        }
        if (!selection.explicit && extractionCampaignId && /^longmont-c[12]$/.test(extractionCampaignId)) {
          if (!cancelled) setLoaded({ scope: selectionScope, value: { kind: "legacy" } });
          return;
        }
        const requestedWorldId = selection.worldId ?? run?.campaign_id ?? extractionCampaignId;
        // A saved object's binding selects the lookup, never grants admission.
        const lookupId = requestedWorldId ?? document?.world_id?.trim();
        const worlds = resolvedWorld ? [resolvedWorld]
          : hosted && lookupId
            ? [await lookupWorld(lookupId)]
            : (await listWorldContainers(catalogRequest.signal)).records;
        if (!cancelled) {
          const verified = verifyManagedWorldSelection({
            requestedWorldId,
            document,
            worlds,
          });
          const result: NonNullable<typeof loaded> = {
            scope: selectionScope,
            value: verified,
            documentSnapshot: verified.kind === "managed" ? documentRead?.documentSnapshot : undefined,
          };
          if (verified.kind === "managed" && (selection.runId || selection.extractionRunId)
            && selectionIdentity(requestedWorldSelection(window.location.href)) === selectionKey) {
            // Run-only deep links need a stable World query before a chooser
            // transition removes the Run ID. Replace, never create a second
            // history entry for the same exact object.
            const canonical = new URL(window.location.href);
            canonical.searchParams.set("world", verified.worldId);
            if (extractionRun && extractionRun.run_id === selection.extractionRunId && extractionAccessGeneration !== null) {
              result.extractionRun = { run: extractionRun, search: canonical.search, accessGeneration: extractionAccessGeneration };
            }
            setLoaded(result);
            window.history.replaceState({}, "", `${canonical.pathname}${canonical.search}${canonical.hash}`);
            announceSelectedWorldLocationChange();
          } else {
            setLoaded(result);
          }
        }
      } catch (error) {
        // A rejected document must not cancel a still-valid World read.
        // Navigation cleanup below aborts it and retires the result.
        if (!cancelled) {
          setLoaded({
            scope: selectionScope,
            value: {
              kind: "error",
              message: error instanceof Error ? error.message : "World selection could not be verified.",
            },
          });
        }
      }
    })();
    return () => { cancelled = true; catalogRequest.abort(); };
  }, [selectionScope, continuedWorldOnly, hosted, hostedPlanDocument, coldBuildPage, enabled, initialHostedWorld, retryGeneration]);

  const documentSnapshot = loaded?.scope === selectionScope ? loaded.documentSnapshot ?? null : null;
  const extractionRun = matchesExtractionHandoff && admission.kind === "managed"
    && loaded?.extractionRun?.accessGeneration === getNativeGraphAccessGeneration()
    ? loaded.extractionRun : null;
  const conversationWorld={
    worldId:conversationWorldId,
    unscoped:!selection.explicit && !selection.runId && !selection.documentId && !selection.extractionRunId,
    checking:admission.kind==="loading" ? admission.requestedWorldId : null,
  };
  return { state, admission, retry, documentSnapshot, extractionRun,conversationWorld };
}

export function useAdmittedExtractionRun(): AdmittedExtractionRun | null {
  return useContext(AdmittedExtractionRunContext);
}

export function useAdmittedPlanSnapshot(): WorldOwnedPlanSnapshotV2 | null {
  const snapshot = useContext(AdmittedDocumentSnapshotContext);
  return snapshot?.schema_version === "dmb_workspace_document_snapshot_v2" ? snapshot : null;
}

export function useAdmittedBuildSnapshot(): WorkspaceDocumentSnapshot | null {
  const snapshot = useContext(AdmittedDocumentSnapshotContext);
  return snapshot?.schema_version === "dmb_workspace_document_snapshot_v1" ? snapshot : null;
}

export function useSelectedWorld(): SelectedWorldState {
  return useContext(SelectedWorldContext);
}

/** Incoming page/selector admission. Persistent World owners must not be keyed by this status. */
export function useSelectedWorldAdmission(): SelectedWorldState {
  return useContext(SelectedWorldAdmissionContext);
}

export function useRetrySelectedWorld(): () => void {
  return useContext(SelectedWorldRetryContext);
}

/** Resolve guest Build through the same session that owns the Graph copy. */
function useGuestWorldSelection(locationSnapshot: string, enabled: boolean) {
  const [retryGeneration, setRetryGeneration] = useState(0);
  const guestWorldRef = useRef<string | null>(null);
  const { explicit, worldId, documentId, runId } = requestedWorldSelection(locationSnapshot);
  const route = appRouteFromLocationSnapshot(locationSnapshot);
  // Draft IDs and view options do not change the World or saved-page authority.
  const scope = useMemo(() => ({ explicit, worldId, documentId, runId, route }),
    [explicit, worldId, documentId, runId, route, retryGeneration, enabled]);
  const [loaded, setLoaded] = useState<{ scope: typeof scope; selection: SelectedWorldState }>();
  const verifiedWorld = enabled ? reusableGuestBuildWorld() : null;
  const currentWorld: VerifiedManagedWorld | null = verifiedWorld && (!explicit || worldId === verifiedWorld.worldId)
    ? { kind: "managed", ...verifiedWorld, documentId: null, graphStatus: "active" } : null;
  const admission: SelectedWorldState = loaded?.scope === scope ? loaded.selection
    : currentWorld && !documentId ? currentWorld
    : { kind: "loading", requestedWorldId: null };
  const retryAfter = useRef(retryGeneration);
  const retry = useCallback(() => setRetryGeneration(value => value + 1), []);
  useEffect(() => {
    if (!enabled) return;
    const controller = new AbortController();
    const retrying = retryAfter.current !== retryGeneration;
    retryAfter.current = retryGeneration;
    void (async () => {
      try {
        const resumeExactSelection = scope.explicit || Boolean(scope.documentId || scope.runId);
        const world = (!retrying && reusableGuestBuildWorld())
          || await openGuestBuildWorld(controller.signal, !resumeExactSelection);
        if (controller.signal.aborted) return;
        guestWorldRef.current = world.worldId;
        if (scope.explicit && scope.worldId !== world.worldId) throw new Error("This document belongs to another World.");
        if (scope.documentId) {
          const document = await getWorkspaceDocumentAny(scope.documentId);
          const expectedKind = scope.route === "plan" ? "plan" : "worldbuilding_source";
          if (document.kind !== expectedKind || document.world_id !== world.worldId) {
            throw new Error("This document belongs to another World.");
          }
        }
        if (!controller.signal.aborted) setLoaded({ scope, selection: { kind: "managed", worldId: world.worldId,
          name: world.name, documentId: scope.documentId, graphStatus: "active" } });
      } catch (error) {
        if (!controller.signal.aborted) setLoaded({ scope, selection: {
          kind: "error",
          message: error instanceof Error ? error.message : "Guest World unavailable.",
        } });
      }
    })();
    return () => { controller.abort(); };
  }, [scope, enabled, retryGeneration]);
  useEffect(() => {
    if (!enabled) return;
    return () => {
      clearGuestBuildSession();
      // A sign-in transition can unmount this provider without leaving Build.
      // Do not carry a guest document selector into the signed-in World picker.
      const url = new URL(window.location.href);
      if ((url.pathname === "/build" || url.pathname === "/plan" || url.pathname === "/play" || url.pathname === "/adventure") && guestWorldRef.current &&
          (url.searchParams.get("world") === guestWorldRef.current || url.searchParams.get("campaign") === guestWorldRef.current)) {
        url.searchParams.delete("world");
        url.searchParams.delete("campaign");
        url.searchParams.delete("documentId");
        window.history.replaceState({}, "", `${url.pathname}${url.search}${url.hash}`);
        announceSelectedWorldLocationChange();
      }
      guestWorldRef.current = null;
    };
  }, [enabled]);
  return { state: admission.kind === "loading" && currentWorld ? currentWorld : admission, admission, retry };
}

export function SelectedWorldProvider({ locationSnapshot, guestBuild = false, children, initialHostedWorld }: {
  locationSnapshot: string;
  guestBuild?: boolean;
  children: ReactNode;
  initialHostedWorld?: WorldContainerRecord;
}) {
  const managed = useManagedWorldSelection(locationSnapshot, !guestBuild, initialHostedWorld);
  const guest = useGuestWorldSelection(locationSnapshot, guestBuild);
  const { state, admission, retry } = guestBuild ? guest : managed;

  // Retained World identity conveys no admission for incoming page selectors.
  currentVerifiedManagedWorld = state.kind === "managed" ? state : null;
  useEffect(() => () => { currentVerifiedManagedWorld = null; }, []);

  return <SelectedWorldRetryContext.Provider value={retry}>
    <SelectedWorldContext.Provider value={state}>
      <SelectedWorldAdmissionContext.Provider value={admission}>
        <AdmittedDocumentSnapshotContext.Provider value={guestBuild ? null : managed.documentSnapshot}>
          <AdmittedExtractionRunContext.Provider value={guestBuild ? null : managed.extractionRun}>
            <ConversationWorldContext.Provider value={guestBuild ? unavailable : managed.conversationWorld}>
              {children}
            </ConversationWorldContext.Provider>
          </AdmittedExtractionRunContext.Provider>
        </AdmittedDocumentSnapshotContext.Provider>
      </SelectedWorldAdmissionContext.Provider>
    </SelectedWorldContext.Provider>
  </SelectedWorldRetryContext.Provider>;
}
