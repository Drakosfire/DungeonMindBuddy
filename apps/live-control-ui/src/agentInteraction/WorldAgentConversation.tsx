import { useConversationRequestOwner } from './useConversationRequestOwner';
import { useConversationComposerDrafts } from "./conversationComposerDrafts";
import type { PlaySceneEditBridge } from "../playSurface/agentEdit/playSceneEditBridge";
import type { BuildComposeBridge } from "../buildSurface/buildComposeBridge";
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type Dispatch, type ReactNode, type SetStateAction } from "react";
import type { PlanConversationPresentationHosts } from "../planSurface/components/PlanConversationDockAdapter";
import type { WorldAgentConversationHistoryResponse } from "../api/types";
import type { WorldPlanAgentConversationProps } from "../planSurface/components/WorldPlanAgentConversation";
import { deferredComponent } from "../ui/deferredComponent";
import { useWorldConversationActivation } from "./worldConversationActivation";
import { useOptionalAgentInteraction } from "./AgentInteractionProvider";
import { useSurfaceConversationRequests } from "./surfaceConversationRequests";
import { guestBuildActive } from "../guestWorld/guestBuildSession";

const WorldPlanAgentConversation = deferredComponent(
  () => import("../planSurface/components/WorldPlanAgentConversation").then(module => ({ default: module.WorldPlanAgentConversation })),
  "World conversation",
);
import "./WorldAgentConversation.css";

export interface AdmittedWorldPlayConversationContext {
  worldId: string;
  runId: string;
  parentPlanId?: string;
  runRevision: number;
  contentBasis?: import("../api/types").WorldPlayContentBasis;
  surfaceInstanceId: string;
  beatTitle?: string | null;
  sceneTitle?: string | null;
  beatId: string | null;
  sceneId: string | null;
  inspectedSceneId?: string;
}

export interface SavedWorldBuildConversationContext {
  worldId: string; documentId: string; revision: number; contentSha256: string;
  surfaceInstanceId: string; title: string; dirty: boolean;
}

interface BuildConversationRegistration { savedSource: SavedWorldBuildConversationContext | null; composeBridge?: BuildComposeBridge | null; presentationHosts?: PlanConversationPresentationHosts }

interface Registration<T> { token: symbol; value: T; unavailableReason?: string | null }

interface WorldConversationRegistry {
  worldId: string | null;
  controllerRequested: boolean;
  requestController: () => void;
  sceneEditor: Registration<PlaySceneEditBridge> | null;
  registerSceneEditor: (token: symbol, bridge: PlaySceneEditBridge) => void;
  unregisterSceneEditor: (token: symbol) => void;
  plan: Registration<WorldPlanAgentConversationProps> | null;
  build: Registration<BuildConversationRegistration> | null;
  registerBuild: (token: symbol, value: BuildConversationRegistration) => void;
  unregisterBuild: (token: symbol) => void;
  play: Registration<AdmittedWorldPlayConversationContext | null> | null;
  registerPlan: (token: symbol, value: WorldPlanAgentConversationProps) => void;
  unregisterPlan: (token: symbol) => void;
  registerPlay: (token: symbol, value: AdmittedWorldPlayConversationContext | null, unavailableReason?: string | null) => void;
  unregisterPlay: (token: symbol) => void;
  composerDrafts: Record<string, string>;
  composerDraftWarning: string | null;
  setComposerDrafts: Dispatch<SetStateAction<Record<string, string>>>;
  history: WorldAgentConversationHistoryResponse | null;
  setHistory: Dispatch<SetStateAction<WorldAgentConversationHistoryResponse | null>>;
  requestOwner: ReturnType<typeof useConversationRequestOwner>;
  pendingTurn: { surface: "plan" | "play" | "build"; turnId: string } | null;
  setPendingTurn: Dispatch<SetStateAction<{ surface: "plan" | "play" | "build"; turnId: string } | null>>;
  historyRefreshNonce: number;
  setHistoryRefreshNonce: Dispatch<SetStateAction<number>>;
}

const Registry = createContext<WorldConversationRegistry | null>(null);

export function WorldAgentConversationProvider({ children, worldId }: { children: ReactNode; worldId: string | null }) {
  const [controllerWorld, setControllerWorld] = useState<string | null>(null);
  const controllerRequested = worldId !== null && controllerWorld === worldId;
  const requestController = useCallback(() => setControllerWorld(worldId), [worldId]);
  const [sceneEditor, setSceneEditor] = useState<Registration<PlaySceneEditBridge> | null>(null);
  const registerSceneEditor = useCallback((token: symbol, value: PlaySceneEditBridge) => setSceneEditor({ token, value }), []);
  const unregisterSceneEditor = useCallback((token: symbol) => setSceneEditor(current => current?.token === token ? null : current), []);
  const [plan, setPlan] = useState<Registration<WorldPlanAgentConversationProps> | null>(null);
  const [build, setBuild] = useState<Registration<BuildConversationRegistration> | null>(null);
  const registerBuild = useCallback((token: symbol, value: BuildConversationRegistration) => setBuild({ token, value }), []);
  const unregisterBuild = useCallback((token: symbol) => setBuild(current => current?.token === token ? null : current), []);
  const [play, setPlay] = useState<Registration<AdmittedWorldPlayConversationContext | null> | null>(null);
  const {composerDrafts,setComposerDrafts,composerDraftWarning} = useConversationComposerDrafts(worldId);
  const [history, setHistory] = useState<WorldAgentConversationHistoryResponse | null>(null);
  const requestOwner = useConversationRequestOwner();
  const [pendingTurn, setPendingTurn] = useState<{ surface: "plan" | "play" | "build"; turnId: string } | null>(null);
  const [historyRefreshNonce, setHistoryRefreshNonce] = useState(0);
  const registerPlan = useCallback((token: symbol, value: WorldPlanAgentConversationProps) => setPlan({ token, value }), []);
  const unregisterPlan = useCallback((token: symbol) => setPlan((current) => current?.token === token ? null : current), []);
  const registerPlay = useCallback((token: symbol, value: AdmittedWorldPlayConversationContext | null, unavailableReason: string | null = null) => setPlay({ token, value, unavailableReason }), []);
  const unregisterPlay = useCallback((token: symbol) => setPlay((current) => current?.token === token ? null : current), []);
  const value = useMemo(() => ({ worldId, controllerRequested, requestController, sceneEditor, registerSceneEditor, unregisterSceneEditor, plan, play, build, registerBuild, unregisterBuild, registerPlan, unregisterPlan, registerPlay, unregisterPlay,
    composerDrafts, setComposerDrafts, composerDraftWarning, history, setHistory, requestOwner, pendingTurn, setPendingTurn, historyRefreshNonce, setHistoryRefreshNonce }),
  [worldId, controllerRequested, requestController, sceneEditor, registerSceneEditor, unregisterSceneEditor, plan, play, build, registerBuild, unregisterBuild, registerPlan, unregisterPlan, registerPlay, unregisterPlay, composerDrafts, composerDraftWarning, history, requestOwner, pendingTurn, historyRefreshNonce]);
  return <Registry.Provider value={value}>{children}</Registry.Provider>;
}

/** Optional because isolated Plan tests mount the component without the App shell. */
export function useWorldAgentConversationState(): WorldConversationRegistry | null { return useContext(Registry); }

export function WorldPlanConversationRegistration(props: WorldPlanAgentConversationProps) {
  const registry = useContext(Registry);
  const token = useRef(Symbol("world-plan-conversation"));
  useLayoutEffect(() => {
    if (!registry || registry.worldId !== props.worldId) return;
    registry.registerPlan(token.current, props);
    return () => registry.unregisterPlan(token.current);
  }, [registry?.registerPlan, registry?.unregisterPlan, registry?.worldId, props]);
  return registry ? null : <WorldPlanAgentConversation {...props} />;
}

/** A Play route may publish only the Run admitted by its current native projection. */
export function usePublishWorldPlayConversation(context: AdmittedWorldPlayConversationContext | null, unavailableReason: string | null = null): void {
  const registry = useContext(Registry);
  const token = useRef(Symbol("world-play-conversation"));
  const worldId = context?.worldId ?? null;
  const runId = context?.runId ?? null;
  const parentPlanId = context?.parentPlanId ?? null;
  const runRevision = context?.runRevision ?? null;
  const editionRevision = context?.contentBasis?.edition_revision ?? null;
  const editionRevisionId = context?.contentBasis?.edition_revision_id ?? null;
  const contentSha = context?.contentBasis?.content_sha256 ?? null;
  const surfaceInstanceId = context?.surfaceInstanceId ?? null;
  const beatTitle = context?.beatTitle ?? null;
  const sceneTitle = context?.sceneTitle ?? null;
  const beatId = context?.beatId ?? null;
  const sceneId = context?.sceneId ?? null;
  const inspectedSceneId = context?.inspectedSceneId ?? null;
  useLayoutEffect(() => {
    if (!registry) return;
    registry.registerPlay(token.current, context, unavailableReason);
    return () => registry.unregisterPlay(token.current);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [registry?.registerPlay, registry?.unregisterPlay, worldId, runId, parentPlanId, runRevision, editionRevision, editionRevisionId, contentSha, surfaceInstanceId, beatTitle, sceneTitle, beatId, sceneId, inspectedSceneId, unavailableReason]);
}

export function usePublishWorldBuildConversation(context: SavedWorldBuildConversationContext | null, presentationHosts?: PlanConversationPresentationHosts, composeBridge?: BuildComposeBridge | null) {
  const registry = useContext(Registry);
  const token = useRef(Symbol("world-build-conversation"));
  useLayoutEffect(() => {
    if (!registry) return;
    registry.registerBuild(token.current, { savedSource: context, presentationHosts, composeBridge });
    return () => registry.unregisterBuild(token.current);
  }, [registry?.registerBuild, registry?.unregisterBuild, context, presentationHosts, composeBridge]);
}

export function usePublishPlaySceneEditBridge(bridge: PlaySceneEditBridge): void {
  const registry = useContext(Registry);
  const token = useRef(Symbol("play-scene-editor"));
  useLayoutEffect(() => {
    if (!registry) return;
    registry.registerSceneEditor(token.current, bridge);
    return () => registry.unregisterSceneEditor(token.current);
  }, [registry?.registerSceneEditor, registry?.unregisterSceneEditor, bridge]);
}

/** One persistent conversation controller; route adapters supply current context and portal hosts. */
type WorldConversationSurface = "plan" | "play" | "build" | "other";

export function WorldAgentConversation({ surface, worldId, worldName }: {
  surface: WorldConversationSurface;
  worldId: string | null;
  worldName?: string;
}) {
  const registry = useContext(Registry);
  if (!worldId || !registry || registry.worldId !== worldId) return null;
  return <ScopedWorldConversation key={worldId} surface={surface} worldId={worldId}
    worldName={worldName} registry={registry} />;
}

function ScopedWorldConversation({ surface, worldId, worldName, registry }: {
  surface: WorldConversationSurface;
  worldId: string;
  worldName?: string;
  registry: WorldConversationRegistry;
}) {
  const agent = useOptionalAgentInteraction();
  const requests = useSurfaceConversationRequests();
  const documentSurface = surface === "plan" || surface === "build";
  const buildSource = registry.build?.value.savedSource;
  const buildDocumentId = buildSource?.worldId === worldId ? buildSource.documentId : undefined;
  const buildReviewAvailable = Boolean(registry.build?.value.composeBridge)
    && (!guestBuildActive() || import.meta.env.VITE_HOSTED_GUEST_BUILD_PROPOSALS === "1");
  const [proposalPage, setProposalPage] = useState<string | null>(null);
  const queuedBuild = surface === "build" && requests.some(request =>
    request.worldId === worldId && request.surfaceId === "build" && request.objectId === buildDocumentId);
  // Run's launcher is registered by its controller. Document workspaces
  // already own a launcher and can wait for user intent or visible work.
  const activated = useWorldConversationActivation(worldId, surface === "play"
    || (documentSurface && (!agent || agent.paneState.isOpen || registry.controllerRequested || queuedBuild
      || (surface === "build" && proposalPage === buildDocumentId))));
  useEffect(() => {
    if (activated || surface !== "build" || !buildDocumentId || !buildReviewAvailable) return;
    const controller = new AbortController();
    const { signal } = controller;
    void (async () => {
      try {
        const [{ readActiveConversationPointer }, { listBuildProposals, latestBuildPageProposal }] = await Promise.all([
          import("../api/conversationLibraryApi"), import("../api/buildDocumentProposalApi"),
        ]);
        if (signal.aborted) return;
        const pointer = await readActiveConversationPointer(worldId, signal);
        if (!pointer.conversation_id || signal.aborted) return;
        const records = await listBuildProposals(worldId, pointer.conversation_id, signal);
        const proposal = latestBuildPageProposal(records, buildDocumentId);
        if (!signal.aborted && proposal && !proposal.inserted_in_draft
          && proposal.reservation.expected_pointer_revision === pointer.pointer_revision) setProposalPage(buildDocumentId);
      } catch {
        // Let the existing controller own retries and recovery when the check is inconclusive.
        if (!signal.aborted) setProposalPage(buildDocumentId);
      }
    })();
    return () => controller.abort();
  }, [activated, surface, buildDocumentId, buildReviewAvailable, worldId]);
  const lastPlan = useRef<WorldPlanAgentConversationProps | null>(null);
  if (registry?.plan?.value.worldId === worldId) lastPlan.current = registry.plan.value;
  if (!activated) return null;
  // Unmount the transport/recovery controller, not just its composer. Late
  // history and in-flight replies cannot reactivate a session-copy transport.
  if (surface === "play" && registry.play?.unavailableReason) {
    return <section aria-label="Play conversation unavailable" role="status">{registry.play.unavailableReason}</section>;
  }
  const props: WorldPlanAgentConversationProps = lastPlan.current ?? {
    worldId, worldName: worldName ?? "World", documentId: null, surfaceInstanceId: "",
    revision: null, editBridge: null, draftGeneration: 0, selectionGeneration: 0,
    savedDirty: false, pageReady: false, saveInFlight: false,
  };
  const build = registry.build?.value;
  const savedSource = build?.savedSource?.worldId === worldId ? build.savedSource : null;
  const run = registry.play?.value;
  const admittedRun = run && run.worldId === worldId && run.runId.trim()
    && Number.isSafeInteger(run.runRevision) && run.runRevision > 0 && run.surfaceInstanceId.trim()
    ? run : null;
  return <WorldPlanAgentConversation {...props} editBridge={surface === "plan" ? props.editBridge : null}
    onSavePlan={surface === "plan" ? props.onSavePlan : undefined}
    savePlanEnabled={surface === "plan" && props.savePlanEnabled}
    onClearPlayableTarget={surface === "plan" ? props.onClearPlayableTarget : undefined}
    onClearPlayableEditTarget={surface === "plan" ? props.onClearPlayableEditTarget : undefined}
    worldName={worldName ?? props.worldName}
    presentationHosts={surface === "plan" ? props.presentationHosts : surface === "build" ? build?.presentationHosts : undefined}
    visible={(surface === "plan" && registry.plan?.value.worldId === worldId) || surface === "play" || surface === "build"}
    buildMode={surface === "build" ? { savedSource, composeBridge: build?.composeBridge ?? null } : null}
    playMode={surface === "play" ? { admittedRun, sceneEditBridge: registry.sceneEditor?.value ?? null } : null} />;
}
