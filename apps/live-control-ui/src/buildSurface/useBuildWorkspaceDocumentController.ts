import { archivedBuildDraft } from "./archivedBuildDraft";
import { guestBuildActive } from "../guestWorld/guestBuildSession";
import { graphTagFromFragment } from "../documentReference/documentReference";
import {useTourNavigationRegistry} from '../guidedTour/Navigation';
import { useBindComposerDraft } from "../agentInteraction/conversationComposerDrafts";
import { readStoredBuildStarter, readBuildDraft, belongsToBuildScope, buildDraftScope, buildStarterTransferKey } from "./buildStudioActions";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";

import {
  LiveApiError,
  admitNativeWorldSource,
  commitTiptapMarkdownWrite,
  createWorldContainer,
  getCommittedPageSnapshot,
  getWorkspaceDocumentSnapshot,
  listWorkspacePageInventory,
  listWorldContainers,
  prepareTiptapMarkdownWrite,
  updateWorkspaceDocumentMetadata,
} from "../api/liveApi";
import type {
  WorldContainerRecord,
  WorkspaceDocumentRecord,
  WorkspaceDocumentSnapshot,
} from "../api/types";
import {
  announceSelectedWorldLocationChange,
  useAdmittedBuildSnapshot,
  useSelectedWorld,
} from "../selectedWorld/SelectedWorldContext";
import {
  classifyBuildDocumentScope,
  getWorldIdForCampaign,
} from "../worldGraph/worldGraphSurfaceContext";
import {
  createWorkspaceDocumentCreationController,
  WorkspaceDocumentCreationError,
} from "../workspaceDocument/workspaceDocumentCreation";
import { readPendingImportDocumentIdFromStorage, writePendingImportDocumentIdToStorage, BUILD_LOCAL_DRAFT_PARAM, buildDocumentSelectionSearch, readLastBuildArticle, rememberBuildArticle } from "./buildDocumentNavigation";
import {
  readBuildLastCampaignId,
  resolveBareBuildCampaignId,
  resolveBuildCreateCampaignChoices,
  resolveSuggestedBuildCreateCampaignId,
  writeBuildLastCampaignId,
} from "./buildBareEntryCampaign";
import type {
  BuildDocumentCreateSubmitPayload,
  BuildSourceDestinationIntent,
  BuildSourceDestinationOption,
} from "./BuildDocumentCreateControl";

export type BuildDocumentListStatus = "loading" | "ready" | "error";
export type BuildDocumentLoadStatus = "idle" | "loading" | "ready" | "empty" | "error";

/** How a successful/failed document resolve may commit browser URL identity. */
type DocumentUrlCommit =
  | { mode: "push"; search: string }
  | { mode: "history" };

function readDocumentIdFromSearch(search: string): string | null {
  const raw = new URLSearchParams(search.startsWith("?") ? search.slice(1) : search)
    .get("documentId")
    ?.trim();
  return raw || null;
}

function validateBuildSourceRecord(
  record: WorkspaceDocumentRecord,
  requestedId: string,
  selectedWorldId: string | null,
): WorkspaceDocumentRecord {
  if (record.document_id !== requestedId) {
    throw new Error("Document identity mismatch");
  }
  if (record.kind !== "worldbuilding_source") {
    throw new Error("Not a worldbuilding source");
  }
  if (record.status !== "active") {
    throw new Error("Document is not active");
  }
  if (selectedWorldId && record.world_id !== selectedWorldId) {
    throw new Error(`Source ${requestedId} does not belong to World ${selectedWorldId}.`);
  }
  return record;
}

export function resolveWorldIdForBuildCreate(campaignId: string): string | null {
  const mapped = getWorldIdForCampaign(campaignId);
  if (mapped) return mapped;
  const scope = classifyBuildDocumentScope(campaignId);
  if (scope.kind === "world") return scope.worldId;
  return null;
}

function buildWorldbuildingCreateIntent(
  title: string,
  campaignId: string,
  worldId: string,
): {
  kind: "worldbuilding_source";
  campaignId: string;
  title: string;
  worldId: string;
  documentClass: string;
  authorityState: "draft";
  visibilityState: "internal";
} {
  return {
    kind: "worldbuilding_source",
    campaignId,
    title,
    worldId,
    documentClass: "lore",
    authorityState: "draft",
    visibilityState: "internal",
  };
}

/**
 * Create or reconcile one managed world via server-owned idempotence.
 * On ambiguous create failure, retry POST rather than reimplementing the
 * server's casefold/whitespace duplicate rule in the client.
 */
async function ensureManagedWorld(name: string): Promise<WorldContainerRecord> {
  const trimmed = name.trim();
  if (!trimmed) {
    throw new Error("That world name is required.");
  }
  try {
    return await createWorldContainer({ name: trimmed });
  } catch (firstError) {
    if (firstError instanceof LiveApiError && [400, 401, 403, 422].includes(firstError.status)) {
      throw firstError;
    }
    try {
      return await createWorldContainer({ name: trimmed });
    } catch {
      throw firstError instanceof Error
        ? firstError
        : new Error("Could not create the world.");
    }
  }
}

async function resolveBuildDestinationScope(
  destination: BuildSourceDestinationIntent,
): Promise<{ campaignId: string; worldId: string; createdNewWorld: boolean }> {
  if (destination.kind === "campaign") {
    const campaignId = destination.campaignId.trim();
    const worldId = resolveWorldIdForBuildCreate(campaignId);
    if (!worldId) {
      throw new Error("Choose a campaign mapped to an admitted world");
    }
    return { campaignId, worldId, createdNewWorld: false };
  }
  if (destination.kind === "world") {
    const worldId = destination.worldId.trim();
    if (!worldId) {
      throw new Error("Choose a destination");
    }
    return { campaignId: worldId, worldId, createdNewWorld: false };
  }
  const world = await ensureManagedWorld(destination.name);
  return {
    campaignId: world.world_id,
    worldId: world.world_id,
    createdNewWorld: true,
  };
}

/** Pending-lifecycle empty draft only — never reuse an arbitrary active Canvas draft. */
function isPendingImportableDraft(
  record: WorkspaceDocumentRecord | null | undefined,
  campaignId: string,
  worldId: string | null,
): boolean {
  return (
    record != null &&
    record.kind === "worldbuilding_source" &&
    record.status === "active" &&
    record.content_status === "draft" &&
    record.campaign_id === campaignId &&
    (record.world_id ?? null) === worldId
  );
}

function recordMatchesImportScope(
  record: WorkspaceDocumentRecord,
  campaignId: string,
  worldId: string | null,
): boolean {
  return !record.require_processing_intent && record.campaign_id === campaignId && (record.world_id ?? null) === worldId;
}

function isSnapshotImportCommitted(
  snapshot: WorkspaceDocumentSnapshot,
  expectedMarkdown: string,
): boolean {
  return (
    snapshot.record.content_status === "committed" &&
    snapshot.markdown === expectedMarkdown
  );
}

function nativeWorldSourceAdmissionPin(
  snapshot: WorkspaceDocumentSnapshot,
  expectedRevision: number,
  expectedMarkdown?: string,
): { revision: number; bodySha256: string } {
  if (
    snapshot.record.kind !== "worldbuilding_source" ||
    snapshot.record.content_status !== "committed"
  ) {
    throw new Error("Imported source is not committed and ready for native admission");
  }
  if (
    snapshot.record.revision !== expectedRevision ||
    snapshot.loaded_revision !== expectedRevision
  ) {
    throw new Error("Imported source changed; refresh or reselect it before native admission");
  }
  if (expectedMarkdown !== undefined && snapshot.markdown !== expectedMarkdown) {
    throw new Error("Imported content does not match pasted Markdown");
  }
  if (!/^[0-9a-f]{64}$/.test(snapshot.content_sha256)) {
    throw new Error("Imported source snapshot did not provide a valid content digest");
  }
  return { revision: snapshot.loaded_revision, bodySha256: snapshot.content_sha256 };
}

function isSnapshotActivationReady(snapshot: WorkspaceDocumentSnapshot): boolean {
  return snapshot.record.content_status === "committed";
}

async function applyImportTitleIfNeeded(
  record: WorkspaceDocumentRecord,
  title: string,
): Promise<WorkspaceDocumentRecord> {
  if (record.title === title) return record;
  return updateWorkspaceDocumentMetadata(record.document_id, {
    title,
    expected_revision: record.revision,
  });
}

export interface BuildWorkspaceDocumentController {
  activeRecord: WorkspaceDocumentRecord | null;
  activeDocumentId: string | null;
  archivedCopy?: string | null;
  initialEditorSnapshot: WorkspaceDocumentSnapshot | null;
  documents: WorkspaceDocumentRecord[] | null;
  listStatus: BuildDocumentListStatus;
  loadStatus: BuildDocumentLoadStatus;
  switching: boolean;
  switchError: string | null;
  creating: boolean;
  createError: string | null;
  activationError: string | null;
  importError: string | null;
  selectDocument: (documentId: string, isCurrent?:()=>boolean, expected?:{worldId:string;revision:number;digest:string}) => Promise<boolean>;
  createDocument: (payload: BuildDocumentCreateSubmitPayload) => void;
  importSourceDocument: (payload: {
    title: string;
    destination: BuildSourceDestinationIntent;
    markdown: string;
  }) => void;
  retryImportSource: (payload: { markdown: string }) => void;
  retryCreatedDocument: () => void;
  loadDocuments: () => void;
  refreshDocuments: () => void;
  hasMoreDocuments: boolean;
  loadMoreDocuments: () => void;
  /** Existing campaign + managed-world destinations for New Source / Import. */
  loadDestinationOptions?: () => void;
  destinationOptions: BuildSourceDestinationOption[];
  suggestedDestinationValue: string | null;
  suggestedCreateCampaignId: string | null;
  /** Retained empty source from a failed import lifecycle, if any. */
  pendingImportDocumentId: string | null;
}

export function useBuildWorkspaceDocumentController(): BuildWorkspaceDocumentController {
  const tourNavigation=useTourNavigationRegistry();
  const { status: authStatus, subject } = useHostedAuthStatus();
  const selectedWorld = useSelectedWorld();
  const worldLoading = selectedWorld.kind === "loading";
  const selectedWorldId = selectedWorld.kind === "managed" ? selectedWorld.worldId : null;
  const admittedSnapshot = useAdmittedBuildSnapshot();
  const canResume = selectedWorld.kind === "managed" || selectedWorld.kind === "legacy";
  const rememberedArticle = useCallback((params: URLSearchParams) => {
    const explicit = ["documentId", "campaign", "campaigns", BUILD_LOCAL_DRAFT_PARAM].some(key => params.has(key));
    return canResume && !explicit && !guestBuildActive() ? readLastBuildArticle(selectedWorldId) : null;
  }, [canResume, selectedWorldId]);
  const [locationSearch, setLocationSearch] = useState(
    () => (typeof window !== "undefined" ? window.location.search : ""),
  );
  const [activeRecord, setActiveRecord] = useState<WorkspaceDocumentRecord | null>(null);
  const [recovery, setRecovery] = useState<{ scope: string; id: string; text: string } | null>(null);
  const [initialEditorSnapshot, setInitialEditorSnapshot] = useState<WorkspaceDocumentSnapshot | null>(null);
  const [loadStatus, setLoadStatus] = useState<BuildDocumentLoadStatus>(() =>
    (readDocumentIdFromSearch(locationSearch) || rememberedArticle(new URLSearchParams(locationSearch)))
      ? "loading"
      : "empty",
  );
  const [switching, setSwitching] = useState(false);
  const [switchError, setSwitchError] = useState<string | null>(null);
  const switchingRef = useRef(false);
  switchingRef.current = switching;
  const [documents, setDocuments] = useState<WorkspaceDocumentRecord[] | null>(null);
  const [campaignTags, setCampaignTags] = useState<string[]>([]);
  const [documentCursor, setDocumentCursor] = useState<{ updatedAt: string; documentId: string } | null>(null);
  const [listStatus, setListStatus] = useState<BuildDocumentListStatus>("loading");
  const [managedWorlds, setManagedWorlds] = useState<WorldContainerRecord[]>();
  const catalogRequest = useRef<AbortController | null>(null);
  const [creating, setCreating] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  const [activationError, setActivationError] = useState<string | null>(null);
  const [importError, setImportError] = useState<string | null>(null);
  const [pendingImportDocumentId, setPendingImportDocumentIdState] = useState<string | null>(
    () => readPendingImportDocumentIdFromStorage(),
  );
  const pendingImportDocumentIdRef = useRef<string | null>(pendingImportDocumentId);
  pendingImportDocumentIdRef.current = pendingImportDocumentId;
  const persistPendingImportDocumentId = useCallback((documentId: string | null) => {
    pendingImportDocumentIdRef.current = documentId;
    setPendingImportDocumentIdState(documentId);
    writePendingImportDocumentIdToStorage(documentId);
  }, []);
  const importCommittedRef = useRef(false);

  const bindComposer = useBindComposerDraft(selectedWorldId);
  const createControllerRef = useRef(createWorkspaceDocumentCreationController());
  const activeRecordRef = useRef<WorkspaceDocumentRecord | null>(null);
  activeRecordRef.current = activeRecord;
  const locationSearchRef = useRef(locationSearch);
  locationSearchRef.current = locationSearch;
  const documentLoadGenerationRef = useRef(0);
  const selectorListGenerationRef = useRef(0);
  const inventoryStatus = useRef<BuildDocumentListStatus | null>(null);

  const updateInventoryStatus = useCallback((status: BuildDocumentListStatus) => {
    inventoryStatus.current = status;
    setListStatus(status);
  }, []);

  const activeDocumentId = activeRecord?.document_id ?? null;
  useLayoutEffect(() => {
    inventoryStatus.current = null;
    setDocuments(null);
    setCampaignTags([]);
    setDocumentCursor(null);
    setListStatus("loading");
    return () => { selectorListGenerationRef.current += 1; };
  }, [authStatus, subject, selectedWorldId, worldLoading]);

  useEffect(() => {
    setManagedWorlds(undefined);
    return () => {
      catalogRequest.current?.abort();
      catalogRequest.current = null;
    };
  }, [authStatus, subject, selectedWorldId]);

  const refreshManagedWorlds = useCallback(async () => {
    if (guestBuildActive()) return;
    catalogRequest.current?.abort();
    const request = new AbortController();
    catalogRequest.current = request;
    try {
      const listed = await listWorldContainers(request.signal);
      if (!request.signal.aborted) setManagedWorlds(listed.records);
    } catch {
      // Keep the verified World available. Reopening retries an initial failure.
    } finally {
      if (catalogRequest.current === request) catalogRequest.current = null;
    }
  }, []);

  const refreshDocuments = useCallback(async (
    before?: { updatedAt: string; documentId: string },
  ) => {
    if (worldLoading) return;
    const generation = ++selectorListGenerationRef.current;
    if (authStatus === "authenticated" && (!subject || selectedWorldId === null)) {
      setDocuments([]);
      updateInventoryStatus("ready");
      return;
    }
    updateInventoryStatus("loading");
    try {
      const list = await listWorkspacePageInventory({ worldId: selectedWorldId ?? undefined }, before);
      if (generation !== selectorListGenerationRef.current) return;
      if (!before) setCampaignTags(list.campaign_tags ?? []);
      setDocuments((current) => {
        if (!before) return list.records;
        const seen = new Set(current?.map((record) => record.document_id));
        return [...(current ?? []), ...list.records.filter((record) => !seen.has(record.document_id))];
      });
      setDocumentCursor(list.next_before_updated_at && list.next_before_document_id
        ? { updatedAt: list.next_before_updated_at, documentId: list.next_before_document_id }
        : null);
      updateInventoryStatus("ready");
    } catch {
      if (generation !== selectorListGenerationRef.current) return;
      updateInventoryStatus("error");
    }
  }, [authStatus, selectedWorldId, subject, updateInventoryStatus, worldLoading]);

  const loadDocuments = useCallback(() => {
    if (inventoryStatus.current === null || inventoryStatus.current === "error") void refreshDocuments();
  }, [refreshDocuments]);

  const refreshLoadedDocuments = useCallback(() => {
    if (inventoryStatus.current !== null) void refreshDocuments();
  }, [refreshDocuments]);

  const loadDestinationOptions = useCallback(() => {
    loadDocuments();
    if (!managedWorlds && !catalogRequest.current) return refreshManagedWorlds();
  }, [loadDocuments, managedWorlds, refreshManagedWorlds]);

  const loadBuildDocument = useCallback(
    async (
      search: string,
      urlCommit: DocumentUrlCommit,
      {
        purpose = "default", isCurrent = () => true, expectedSnapshot, bindDraft, entrySnapshot,
      }: {
        purpose?: "default" | "create_activate" | "resume";
        isCurrent?: () => boolean;
        expectedSnapshot?: { worldId: string; revision: number; digest: string };
        bindDraft?: (snapshot: WorkspaceDocumentSnapshot) => void;
        entrySnapshot?: WorkspaceDocumentSnapshot;
      } = {},
    ): Promise<boolean> => {
      if(!isCurrent())return false;
      const generation = ++documentLoadGenerationRef.current;
      setRecovery(null);
      const requestedId = readDocumentIdFromSearch(search);
      const switchingNow =
        activeRecordRef.current != null &&
        purpose !== "create_activate" &&
        requestedId != null &&
        requestedId !== activeRecordRef.current.document_id;
      const retainedSearch = locationSearchRef.current;
      const destination=!expectedSnapshot&&requestedId&&selectedWorldId?tourNavigation?.claimDestination('build',selectedWorldId,requestedId):null;
      const routePin=destination?.pin;
      const selectionIsCurrent=()=>isCurrent()&&(!destination||destination.isCurrent());
      const expected=expectedSnapshot??(routePin?{worldId:routePin.worldId,revision:routePin.revision,digest:routePin.digest}:null);

      if (!requestedId) {
        if (generation !== documentLoadGenerationRef.current) return false;
        setActiveRecord(null);
        setInitialEditorSnapshot(null);
        setLoadStatus("empty");
        setSwitching(false);
        setSwitchError(null);
        return false;
      }

      if (switchingNow) {
        setSwitching(true);
        setSwitchError(null);
      } else if (purpose !== "create_activate") {
        setLoadStatus("loading");
      }

      try {
        const useEditorSnapshot = !!bindDraft || (!expected && purpose !== "create_activate");
        const admittedPage = entrySnapshot?.record.document_id === requestedId
          && entrySnapshot.record.world_id === selectedWorldId ? entrySnapshot : undefined;
        const snapshot = useEditorSnapshot
          ? admittedPage ?? await getWorkspaceDocumentSnapshot(requestedId)
          : await getCommittedPageSnapshot(requestedId);
        if (generation !== documentLoadGenerationRef.current) return false;
        if (purpose === "default" && !switchingNow && !expected && selectedWorldId && !guestBuildActive()
            && (authStatus === "local_operator" || (authStatus === "authenticated" && subject))) {
          const scope = buildDraftScope(authStatus, subject, selectedWorldId);
          const text = archivedBuildDraft(snapshot, requestedId, selectedWorldId, authStatus === "authenticated" ? scope : null);
          if (text) setRecovery({scope, id: requestedId, text});
        }
        const record = validateBuildSourceRecord(snapshot.record, requestedId, selectedWorldId);
        if (generation !== documentLoadGenerationRef.current) return false;

        if(!selectionIsCurrent()){
          // This reservation still owns loading, but may not replace a newly dirty editor.
          setSwitching(false);setLoadStatus(activeRecordRef.current?'ready':'empty');
          setSwitchError('Guided selection canceled. The current page and its draft are retained.');return false;
        }
        if(expected&&(record.world_id!==expected.worldId||snapshot.loaded_revision!==expected.revision||record.revision!==expected.revision||snapshot.content_sha256!==expected.digest))throw new Error('The bound saved source version is unavailable. The current page and draft were retained.');
        bindDraft?.(snapshot);
        destination?.complete();
        setActiveRecord(record);
        setInitialEditorSnapshot(useEditorSnapshot ? snapshot : null);
        setLoadStatus("ready");
        setSwitching(false);
        setSwitchError(null);
        writeBuildLastCampaignId(record.campaign_id);
        if (!guestBuildActive()) rememberBuildArticle(selectedWorldId, record.document_id);

        if (purpose !== "create_activate") {
          createControllerRef.current.reconcileActivatedDocument(record.document_id);
          setCreateError(null);
          setActivationError(null);
          setImportError(null);
          if (!pendingImportDocumentIdRef.current) {
            importCommittedRef.current = false;
          }
        }
        if (typeof window !== "undefined") {
          const canonical = buildDocumentSelectionSearch(
            search,
            record.document_id,
            record.campaign_id,
          );
          if (urlCommit.mode === "push") {
            window.history.pushState({}, "", `${window.location.pathname}${canonical}`);
            setLocationSearch(canonical);
          } else {
            const currentParams = new URLSearchParams(window.location.search);
            const currentCampaign = currentParams.get("campaign")?.trim() ?? "";
            if (
              currentParams.get("documentId") === record.document_id &&
              currentCampaign === record.campaign_id
            ) {
              setLocationSearch(window.location.search);
            } else {
              const tagHash = currentParams.get("documentId") === record.document_id
                && currentParams.get("world") === record.world_id
                && graphTagFromFragment(window.location.hash) ? window.location.hash : "";
              window.history.replaceState(
                {},
                "",
                `${window.location.pathname}${canonical}${tagHash}`,
              );
              setLocationSearch(canonical);
            }
          }
        }
        return true;
      } catch (error) {
        if (generation !== documentLoadGenerationRef.current) return false;
        const message = expected&&!selectionIsCurrent()?'Guided selection canceled. The current page and its draft are retained.'
          : error instanceof Error ? error.message : "Failed to load worldbuilding source";

        if (purpose === "create_activate") {
          setSwitching(false);
          throw error instanceof Error ? error : new Error(message);
        }

        if (switchingNow) {
          setSwitching(false);
          setSwitchError(expected?message:"Could not open that source. Try another.");
          setLoadStatus("ready");
          if (urlCommit.mode === "history" && typeof window !== "undefined") {
            const retainedUrl = `${window.location.pathname}${retainedSearch}`;
            const currentUrl = `${window.location.pathname}${window.location.search}`;
            if (currentUrl !== retainedUrl) {
              window.history.replaceState({}, "", retainedUrl);
              setLocationSearch(retainedSearch);
            }
          }
        } else {
          setActiveRecord(null);
          setInitialEditorSnapshot(null);
          setLoadStatus(purpose === "resume" ? "empty" : "error");
        }
        return false;
      }
    },
    [persistPendingImportDocumentId, selectedWorldId, tourNavigation, authStatus, subject],
  );

  useEffect(() => {
    if (typeof window === "undefined") return;
    let historyOpen = 0;
    let listsStarted = false;
    const sync = (resume = false) => {
      const sequence = ++historyOpen;
      const search = window.location.search;
      const params = new URLSearchParams(search);
      const remembered = resume ? rememberedArticle(params) : null;
      if (remembered) params.set("documentId", remembered);
      createControllerRef.current.supersedePendingCreateIntent();
      const open = loadBuildDocument(remembered ? `?${params}` : search, { mode: "history" }, {
        purpose: remembered ? "resume" : "default",
        entrySnapshot: resume && !remembered ? admittedSnapshot ?? undefined : undefined,
      });
      if (listsStarted) return;

      const loadEntryLists = (opened: boolean) => {
        if (sequence !== historyOpen || listsStarted || worldLoading) return;
        if (opened && selectedWorldId && !guestBuildActive()) return;
        listsStarted = true;
        loadDocuments();
        if (!selectedWorldId) void refreshManagedWorlds();
      };
      if (remembered || readDocumentIdFromSearch(search)) void open.then(loadEntryLists);
      else loadEntryLists(false);
    };
    const syncHistory = () => sync();
    sync(true);
    window.addEventListener("popstate", syncHistory);
    return () => {
      historyOpen += 1;
      createControllerRef.current.supersedePendingCreateIntent();
      window.removeEventListener("popstate", syncHistory);
      documentLoadGenerationRef.current += 1;
    };
  }, [admittedSnapshot, loadBuildDocument, loadDocuments, refreshManagedWorlds, rememberedArticle, selectedWorldId, worldLoading]);

  const selectDocument = useCallback(
    async (documentId: string, isCurrent:()=>boolean = ()=>true, expected?:{worldId:string;revision:number;digest:string}) => {
      if(!isCurrent())return false;
      if (typeof window === "undefined") return false;
      if(!expected)tourNavigation?.discardDestination('build');
      if (documentId === activeRecordRef.current?.document_id && !switchingRef.current) return true;
      createControllerRef.current.supersedePendingCreateIntent();
      setCreateError(null);
      setActivationError(null);
      setImportError(null);
      if (documentId !== pendingImportDocumentIdRef.current) {
        persistPendingImportDocumentId(null);
        importCommittedRef.current = false;
      }
      const record = documents?.find((entry) => entry.document_id === documentId);
      const campaignHint =
        record?.campaign_id ??
        activeRecordRef.current?.campaign_id ??
        resolveBareBuildCampaignId({ search: window.location.search }) ??
        readBuildLastCampaignId() ??
        "";
      const search = buildDocumentSelectionSearch(
        window.location.search,
        documentId,
        campaignHint,
      );
      return loadBuildDocument(search, { mode: "push", search }, { isCurrent, expectedSnapshot: expected });
    },
    [documents, loadBuildDocument, persistPendingImportDocumentId],
  );

  const activateCreatedRecord = useCallback(
    async (record: WorkspaceDocumentRecord, bindDraft?: (snapshot: WorkspaceDocumentSnapshot) => void): Promise<boolean> => {
      if (typeof window === "undefined") return false;
      const search = buildDocumentSelectionSearch(
        window.location.search,
        record.document_id,
        record.campaign_id,
      );
      // An explicitly chosen alternate managed destination changes the
      // verified selection before the newly created document is mounted.
      if ((selectedWorldId !== null && record.world_id !== selectedWorldId)
        || (selectedWorldId === null && record.world_id === record.campaign_id)) {
        const params = new URLSearchParams(search);
        if (record.world_id && record.world_id === record.campaign_id) {
          params.set("world", record.world_id);
        } else {
          params.delete("world");
        }
        window.history.pushState({}, "", `${window.location.pathname}?${params.toString()}`);
        // The old Build controller owns the previous World. Announce the
        // selection change to App without asking that controller to resolve
        // the new World's document through its obsolete scope.
        announceSelectedWorldLocationChange();
        setActivationError(null);
        persistPendingImportDocumentId(null);
        importCommittedRef.current = false;
        return true;
      }
      const createState = createControllerRef.current.getState();
      const canUseCreateControllerActivate =
        createState.record != null &&
        createState.record.document_id === record.document_id &&
        (createState.phase === "created" ||
          createState.phase === "activation_failed" ||
          createState.phase === "activating" ||
          createState.phase === "activated");

      if (!canUseCreateControllerActivate) {
        const applied = await loadBuildDocument(search, { mode: "push", search }, { purpose: "create_activate", bindDraft });
        if (applied) {
          setActivationError(null);
          persistPendingImportDocumentId(null);
          importCommittedRef.current = false;
        }
        return applied;
      }

      const { applied } = await createControllerRef.current.activate(async () =>
        loadBuildDocument(search, { mode: "push", search }, { purpose: "create_activate", bindDraft }),
      );
      if (applied) {
        setActivationError(null);
        persistPendingImportDocumentId(null);
        importCommittedRef.current = false;
      }
      return applied;
    },
    [loadBuildDocument, persistPendingImportDocumentId, selectedWorldId],
  );

  const commitSourceImport = useCallback(
    async (record: WorkspaceDocumentRecord, markdown: string): Promise<WorkspaceDocumentRecord> => {
      try {
        const prepared = await prepareTiptapMarkdownWrite({
          document_id: record.document_id,
          markdown,
          expected_revision: record.revision,
          write_mode: "source_import",
        });
        if (!prepared.writer_confirm_token) {
          throw new Error("Source import prepare did not return a confirm token");
        }
        const committed = await commitTiptapMarkdownWrite({
          document_id: record.document_id,
          markdown,
          writer_confirm_token: prepared.writer_confirm_token,
          expected_revision: record.revision,
          write_mode: "source_import",
        });
        importCommittedRef.current = true;
        persistPendingImportDocumentId(record.document_id);
        return committed.committed_record;
      } catch (error) {
        const snapshot = await getCommittedPageSnapshot(record.document_id);
        if (isSnapshotImportCommitted(snapshot, markdown)) {
          importCommittedRef.current = true;
          persistPendingImportDocumentId(record.document_id);
          return snapshot.record;
        }
        if (
          snapshot.record.content_status === "committed" &&
                snapshot.markdown !== markdown
        ) {
          throw new Error("Imported content does not match pasted Markdown");
        }
        throw error;
      }
    },
    [persistPendingImportDocumentId],
  );

  const resolveImportRecordForRetry = useCallback(
    async (expectedMarkdown: string): Promise<WorkspaceDocumentRecord> => {
      const pendingId = pendingImportDocumentIdRef.current;
      if (pendingId) {
        const snapshot = await getCommittedPageSnapshot(pendingId);
        if (isSnapshotImportCommitted(snapshot, expectedMarkdown)) {
          importCommittedRef.current = true;
          return snapshot.record;
        }
        if (
          snapshot.record.content_status === "committed" &&
                snapshot.markdown !== expectedMarkdown
        ) {
          throw new Error("Imported content does not match pasted Markdown");
        }
        return snapshot.record;
      }

      const retained = createControllerRef.current.getState().record;
      if (retained == null) {
        throw new Error("No created source is available to import into");
      }
      const snapshot = await getCommittedPageSnapshot(retained.document_id);
      if (isSnapshotImportCommitted(snapshot, expectedMarkdown)) {
        importCommittedRef.current = true;
        return snapshot.record;
      }
      if (
        snapshot.record.content_status === "committed" &&
            snapshot.markdown !== expectedMarkdown
      ) {
        throw new Error("Imported content does not match pasted Markdown");
      }
      return snapshot.record;
    },
    [],
  );

  const creatableCampaignIds = useMemo(
    () =>
      resolveBuildCreateCampaignChoices({
        documents: campaignTags.map((campaign_id) => ({ campaign_id })),
        activeCampaignId: activeRecord?.campaign_id,
      }),
    [activeRecord?.campaign_id, campaignTags],
  );

  const destinationOptions = useMemo((): BuildSourceDestinationOption[] => {
    const options: BuildSourceDestinationOption[] = [];
    for (const campaignId of guestBuildActive() ? [] : creatableCampaignIds) {
      const worldId = resolveWorldIdForBuildCreate(campaignId);
      if (!worldId) continue;
      // A World-level Page repeats its World ID as the campaign tag. Only the
      // World option supports PDF import. Keep campaigns mapped to another World.
      if (campaignId === selectedWorldId && worldId === selectedWorldId) continue;
      options.push({ kind: "campaign", campaignId, worldId, label: campaignId, value: `campaign:${campaignId}` });
    }
    const seenWorlds = new Set<string>();
    if (selectedWorld.kind === "managed") {
      options.push({ kind: "world", worldId: selectedWorld.worldId, label: selectedWorld.name,
        value: `world:${selectedWorld.worldId}` });
      seenWorlds.add(selectedWorld.worldId);
    }
    for (const world of managedWorlds ?? []) {
      if (seenWorlds.has(world.world_id)) continue;
      seenWorlds.add(world.world_id);
      options.push({ kind: "world", worldId: world.world_id, label: world.name, value: `world:${world.world_id}` });
    }
    return options;
  }, [creatableCampaignIds, managedWorlds, selectedWorld, selectedWorldId]);

  const createDocument = useCallback(
    async ({
      title,
      destination,
      starterDraft,
    }: BuildDocumentCreateSubmitPayload) => {
      setCreating(true);
      setCreateError(null);
      setActivationError(null);
      setImportError(null);
      importCommittedRef.current = false;
      let worldCreated = false;
      try {
        if (starterDraft) {
          const source = starterDraft.storageKey;
          const unassigned = !guestBuildActive() && belongsToBuildScope(source, buildDraftScope(authStatus, subject, null));
          if (!unassigned && (!selectedWorldId || destination.kind !== "world" || destination.worldId !== selectedWorldId
            || !belongsToBuildScope(source, buildDraftScope(authStatus, subject, selectedWorldId)))) {
            setCreateError("The draft belongs to another workspace. Reopen it before saving.");
            return;
          }
        }
        const allocation = starterDraft?.allocation;
        const origin = window.location.href;
        const current = () => !allocation || window.location.href === origin;
        if (allocation && allocation.title !== title) throw new Error("Reopen the draft to retry its original title.");
        if (allocation || (starterDraft && pendingImportDocumentIdRef.current)) createControllerRef.current.supersedePendingCreateIntent();
        persistPendingImportDocumentId(null);
        const scope = await resolveBuildDestinationScope(destination);
        worldCreated = scope.createdNewWorld;
        if (worldCreated) void refreshManagedWorlds();
        if (!current()) return;
        const created = await createControllerRef.current.create({
          ...buildWorldbuildingCreateIntent(title, scope.campaignId, scope.worldId),
          firstSaveId: allocation?.id,
          requireProcessingIntent: !guestBuildActive() && (allocation ? allocation.enrolled === true : import.meta.env.VITE_BUILD_AUTOSAVE === "true"),
        });
        refreshLoadedDocuments();
        if (!created.intentCurrent || !current()) {
          return;
        }
        if (starterDraft) {
          if (!isPendingImportableDraft(created.record, scope.campaignId, scope.worldId) || created.record.title !== title) {
            setCreateError("The created page could not be verified. Your starter draft is still on this device.");
            return;
          }
        }
        const transfer = (snapshot?: WorkspaceDocumentSnapshot) => {
          if (!starterDraft) return;
          let draft = starterDraft;
          if (allocation) {
            const latest = readStoredBuildStarter(readBuildDraft(draft.storageKey));
            if (!current() || latest?.storageKey !== draft.storageKey || latest.allocation?.id !== allocation.id
              || (latest.generation ?? 0) < (draft.generation ?? 0) || latest.title !== draft.title
              || snapshot?.loaded_revision !== 1 || snapshot.record.revision !== 1 || snapshot.record.title !== title
              || snapshot.record.content_status !== "draft" || snapshot.markdown || snapshot.committed_markdown != null) {
              throw new Error("The draft or saved page changed. Your local text has been kept.");
            }
            // Allocation confirms the title only. Carry any newer body as unsaved text.
            draft = latest;
          }
          const scopeKey = buildDraftScope(authStatus, subject, scope.worldId);
          sessionStorage.setItem(buildStarterTransferKey(created.record.document_id, scopeKey), JSON.stringify(draft));
          if (allocation) bindComposer("build:" + draft.storageKey, "build:" + created.record.document_id);
        };
        try {
          if (!allocation) transfer();
          await activateCreatedRecord(created.record, allocation ? transfer : undefined);
        } catch (error) {
          const message =
            error instanceof WorkspaceDocumentCreationError
              ? error.message
              : error instanceof Error
                ? error.message
                : "Failed to open created worldbuilding source";
          setActivationError(message);
        }
      } catch (error) {
        const message =
          error instanceof WorkspaceDocumentCreationError
            ? error.message
            : error instanceof Error
              ? error.message
              : "Failed to create worldbuilding source";
        if (worldCreated) {
          setCreateError(
            `The world was created, but the source could not be created. ${message}`,
          );
        } else if (error instanceof WorkspaceDocumentCreationError) {
          if (error.code === "create_failed") {
            setCreateError(message);
          }
        } else {
          setCreateError(message);
        }
      } finally {
        setCreating(false);
      }
    },
    [activateCreatedRecord, authStatus, bindComposer, persistPendingImportDocumentId, refreshLoadedDocuments, refreshManagedWorlds, selectedWorldId, subject],
  );

  const importSourceDocument = useCallback(
    async ({
      title,
      destination,
      markdown,
    }: {
      title: string;
      destination: BuildSourceDestinationIntent;
      markdown: string;
    }) => {
      if (markdown.trim().length === 0) {
        setImportError("Paste non-empty Markdown to import");
        return;
      }
      setCreating(true);
      setCreateError(null);
      setActivationError(null);
      setImportError(null);
      let worldCreated = false;
      try {
        const scope = await resolveBuildDestinationScope(destination);
        worldCreated = scope.createdNewWorld;
        if (worldCreated) void refreshManagedWorlds();
        const campaign = scope.campaignId;
        const worldId = scope.worldId;

        let record: WorkspaceDocumentRecord;
        let skipCommit = false;
        const pendingId = pendingImportDocumentIdRef.current;
        if (pendingId) {
          // Only the persisted pending-import lifecycle may reuse an identity.
          // Fresh Import never targets the currently active Canvas draft.
          const snapshot = await getCommittedPageSnapshot(pendingId);
          const pendingRecord = snapshot.record;
          if (!recordMatchesImportScope(pendingRecord, campaign, worldId)) {
            throw new Error(
              "This source belongs to a different destination.",
            );
          }
          if (isSnapshotImportCommitted(snapshot, markdown)) {
            record = pendingRecord;
            importCommittedRef.current = true;
            skipCommit = true;
          } else if (isPendingImportableDraft(pendingRecord, campaign, worldId)) {
            record = await applyImportTitleIfNeeded(pendingRecord, title);
            persistPendingImportDocumentId(record.document_id);
          } else if (pendingRecord.content_status === "committed") {
            throw new Error("Imported content does not match pasted Markdown");
          } else {
            throw new Error(
              "A pending import source exists but cannot be reused for this import",
            );
          }
        } else {
          importCommittedRef.current = false;
          // Only the persisted pending import above may reuse a document.
          createControllerRef.current.supersedePendingCreateIntent();
          const created = await createControllerRef.current.create(
            buildWorldbuildingCreateIntent(title, campaign, worldId),
          );
          refreshLoadedDocuments();
          if (!created.intentCurrent) {
            return;
          }
          record = created.record;
          persistPendingImportDocumentId(record.document_id);
        }

        let committedRecord = record;
        if (!skipCommit && !importCommittedRef.current) {
          committedRecord = await commitSourceImport(record, markdown);
        } else if (importCommittedRef.current && !skipCommit) {
          const snapshot = await getCommittedPageSnapshot(record.document_id);
          committedRecord = snapshot.record;
        }

        if (
          committedRecord.kind === "worldbuilding_source" &&
          committedRecord.content_status === "committed"
        ) {
          // Open the saved document while its exact source admission runs.
          // The toolbar can check or retry admission independently.
          const imported = committedRecord;
          void getCommittedPageSnapshot(imported.document_id).then(snapshot => {
            const pin = nativeWorldSourceAdmissionPin(snapshot, imported.revision, markdown);
            return admitNativeWorldSource(imported.document_id, pin.revision, pin.bodySha256);
          }).catch(() => undefined);
        }

        try {
          await activateCreatedRecord(committedRecord);
        } catch (error) {
          const message =
            error instanceof WorkspaceDocumentCreationError
              ? error.message
              : error instanceof Error
                ? error.message
                : "Failed to open imported source";
          setActivationError(
            importCommittedRef.current
              ? "Source imported; could not open it yet"
              : message,
          );
        }
      } catch (error) {
        const message =
          error instanceof WorkspaceDocumentCreationError
            ? error.message
            : error instanceof Error
              ? error.message
              : "Failed to import source";
        if (worldCreated && !(pendingImportDocumentIdRef.current || createControllerRef.current.getState().record)) {
          setImportError(
            `The world was created, but the source could not be created. ${message}`,
          );
        } else if (error instanceof WorkspaceDocumentCreationError && error.code === "create_failed") {
          setImportError(message);
        } else {
          setImportError(message);
          const retained = createControllerRef.current.getState().record;
          if (retained != null) {
            persistPendingImportDocumentId(retained.document_id);
          } else if (pendingImportDocumentIdRef.current) {
            persistPendingImportDocumentId(pendingImportDocumentIdRef.current);
          }
        }
      } finally {
        setCreating(false);
      }
    },
    [
      activateCreatedRecord,
      commitSourceImport,
      persistPendingImportDocumentId,
      refreshLoadedDocuments,
      refreshManagedWorlds,
    ],
  );

  const retryImportSource = useCallback(
    async ({ markdown }: { markdown: string }) => {
      if (markdown.trim().length === 0) {
        setImportError("Paste non-empty Markdown to import");
        return;
      }
      setCreating(true);
      setImportError(null);
      setActivationError(null);
      try {
        const record = await resolveImportRecordForRetry(markdown);
        if (importCommittedRef.current) {
          const snapshot = await getCommittedPageSnapshot(record.document_id);
          const pin = nativeWorldSourceAdmissionPin(snapshot, record.revision, markdown);
          await admitNativeWorldSource(record.document_id, pin.revision, pin.bodySha256).catch(() => undefined);
          await activateCreatedRecord(record);
          return;
        }
        const committedRecord = await commitSourceImport(record, markdown);
        const snapshot = await getCommittedPageSnapshot(committedRecord.document_id);
        const pin = nativeWorldSourceAdmissionPin(
          snapshot,
          committedRecord.revision,
          markdown,
        );
        await admitNativeWorldSource(
          committedRecord.document_id,
          pin.revision,
          pin.bodySha256,
        ).catch(() => undefined);
        try {
          await activateCreatedRecord(committedRecord);
        } catch (error) {
          setActivationError("Source imported; could not open it yet");
          void error;
        }
      } catch (error) {
        setImportError(error instanceof Error ? error.message : "Failed to import source");
      } finally {
        setCreating(false);
      }
    },
    [activateCreatedRecord, commitSourceImport, resolveImportRecordForRetry],
  );

  const retryCreatedDocument = useCallback(async () => {
    setCreating(true);
    setActivationError(null);
    try {
      const pendingId = pendingImportDocumentIdRef.current;
      if (pendingId) {
        const snapshot = await getCommittedPageSnapshot(pendingId);
        if (isSnapshotActivationReady(snapshot)) {
          importCommittedRef.current = true;
          if (snapshot.record.kind === "worldbuilding_source") {
            const pin = nativeWorldSourceAdmissionPin(
              snapshot,
              snapshot.record.revision,
            );
            await admitNativeWorldSource(
              snapshot.record.document_id,
              pin.revision,
              pin.bodySha256,
            ).catch(() => undefined);
          }
        }
      }
      if (importCommittedRef.current && pendingId) {
        const snapshot = await getCommittedPageSnapshot(pendingId);
        await activateCreatedRecord(snapshot.record);
        return;
      }
      const record = createControllerRef.current.getState().record;
      if (record == null) {
        setActivationError("No created source is available to open");
        return;
      }
      await activateCreatedRecord(record);
    } catch (error) {
      const message =
        error instanceof WorkspaceDocumentCreationError
          ? error.message
          : error instanceof Error
            ? error.message
            : importCommittedRef.current
              ? "Source imported; could not open it yet"
              : "Failed to open created worldbuilding source";
      setActivationError(message);
    } finally {
      setCreating(false);
    }
  }, [activateCreatedRecord, pendingImportDocumentId]);

  const suggestedCreateCampaignId = useMemo(
    () =>
      resolveSuggestedBuildCreateCampaignId({
        activeCampaignId: activeRecord?.campaign_id,
        search: locationSearch,
        creatableCampaignIds,
      }),
    [activeRecord?.campaign_id, creatableCampaignIds, locationSearch],
  );
  const suggestedDestinationValue = useMemo(() => {
    const activeCampaign = activeRecord?.campaign_id?.trim() ?? "";
    const activeWorld = activeRecord?.world_id?.trim() ?? "";
    if (selectedWorldId) {
      const selectedDestination = destinationOptions.find(
        (option) => option.kind === "world" && option.worldId === selectedWorldId,
      );
      if (selectedDestination) return selectedDestination.value;
    }

    // World-level Build sources use campaign_id === world_id. Prefer the
    // kind-qualified world destination before any campaign suggestion so a
    // colliding campaign id cannot steal the default (e.g. managed world
    // longmont-c2 vs campaign longmont-c2).
    if (activeWorld && activeWorld === activeCampaign) {
      const worldMatch = destinationOptions.find(
        (option) => option.kind === "world" && option.worldId === activeWorld,
      );
      if (worldMatch) return worldMatch.value;
    }

    if (suggestedCreateCampaignId) {
      const match = destinationOptions.find(
        (option) =>
          option.kind === "campaign" && option.campaignId === suggestedCreateCampaignId,
      );
      if (match) return match.value;
    }

    if (activeCampaign) {
      const campaignMatch = destinationOptions.find(
        (option) =>
          option.kind === "campaign" && option.campaignId === activeCampaign,
      );
      if (campaignMatch) return campaignMatch.value;
      const worldMatch = destinationOptions.find(
        (option) => option.kind === "world" && option.worldId === activeCampaign,
      );
      if (worldMatch) return worldMatch.value;
    }
    return destinationOptions[0]?.value ?? null;
  }, [activeRecord?.campaign_id, activeRecord?.world_id, destinationOptions, selectedWorldId, suggestedCreateCampaignId]);

  return {
    activeRecord,
    activeDocumentId,
    archivedCopy: recovery && loadStatus === "error" && recovery.scope === buildDraftScope(authStatus, subject, selectedWorldId)
      && readDocumentIdFromSearch(window.location.search) === recovery.id ? recovery.text : null,
    initialEditorSnapshot,
    documents,
    listStatus,
    loadStatus,
    switching,
    switchError,
    creating,
    createError,
    activationError,
    importError,
    selectDocument,
    createDocument: (payload) => void createDocument(payload),
    importSourceDocument: (payload) => void importSourceDocument(payload),
    retryImportSource: (payload) => void retryImportSource(payload),
    retryCreatedDocument: () => void retryCreatedDocument(),
    loadDocuments,
    refreshDocuments: refreshLoadedDocuments,
    hasMoreDocuments: documentCursor !== null,
    loadMoreDocuments: () => {
      if (documentCursor && inventoryStatus.current === "ready") void refreshDocuments(documentCursor);
    },
    loadDestinationOptions: selectedWorldId && !guestBuildActive() &&
      (!managedWorlds || documents === null || listStatus === "error") ? loadDestinationOptions : undefined,
    destinationOptions,
    suggestedDestinationValue,
    suggestedCreateCampaignId,
    pendingImportDocumentId,
  };
}
