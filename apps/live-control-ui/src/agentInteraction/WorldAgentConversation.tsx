import {LineupProvider,useSavedLineup} from "./savedLineup";
import {registerWorkspace,WorldConversationSession, type WorkspaceBinding} from "./WorldConversationSession";
import {clientKey, type DraftReader, type Origin} from "./conversationController";
import {adventureReader} from "./adventureCapture";
import {buildReader} from "./buildCapture";
import {conversationAccount} from "./conversationRequestStorage";
import type {ReadWorkingTarget} from "./workingTarget";
import {useHostedAuthStatus} from "../auth/HostedAuthGate";
import { useConversationRequestOwner } from './useConversationRequestOwner';
import { registeredDraftKey, useConversationComposerDrafts } from "./conversationComposerDrafts";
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
  playField?: import("../api/buildConstructionStream").PlayFieldOrigin;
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

interface BuildConversationRegistration { localDraftKey?: string; readWorkingTarget?: ReadWorkingTarget; savedSource: SavedWorldBuildConversationContext | null; composeBridge?: BuildComposeBridge | null; presentationHosts?: PlanConversationPresentationHosts }

type DiscussionExcerpt = {
  account:string; worldId:string;
  current?:()=>boolean;
  read:DraftReader["read"];
  watchExcerpt:NonNullable<ReadWorkingTarget["watchExcerpt"]>;
};
type SceneDraft = DiscussionExcerpt & {runId:string; revision:number; sceneId:string};
type PlanRegistration = WorldPlanAgentConversationProps & {
  visibleScene?:string;
  currentGeneration?:()=>number;
  displayedSavedScene?:string;
  cardDraft?:DiscussionExcerpt & {documentId:string};
};
type SceneRegistration = Registration<PlaySceneEditBridge> & {discussion?: SceneDraft};
interface Registration<T> { account?:string|null; token: symbol; value: T; unavailableReason?: string | null }

interface WorldRegistrations {
  worldId: string | null;
  sceneEditor: SceneRegistration | null;
  registerSceneEditor: (token: symbol, bridge: PlaySceneEditBridge, discussion?:SceneDraft) => void;
  unregisterSceneEditor: (token: symbol) => void;
  plan: Registration<PlanRegistration> | null;
  build: Registration<BuildConversationRegistration> | null;
  registerBuild: (token: symbol, value: BuildConversationRegistration, account?:string|null) => void;
  unregisterBuild: (token: symbol) => void;
  play: Registration<AdmittedWorldPlayConversationContext | null> | null;
  registerPlan: (token: symbol, value: PlanRegistration, account?:string|null) => void;
  unregisterPlan: (token: symbol) => void;
  registerPlay: (token: symbol, value: AdmittedWorldPlayConversationContext | null, unavailableReason?: string | null, account?:string|null) => void;
  unregisterPlay: (token: symbol) => void;
}

type ProviderProps = { children: ReactNode; worldId: string | null };
const Registrations = createContext<WorldRegistrations | null>(null);

export function useWorldRegistrations() { return useContext(Registrations); }

function useRegistrations(worldId: string | null): WorldRegistrations {
  const [sceneEditor, setSceneEditor] = useState<SceneRegistration | null>(null);
  const registerSceneEditor = useCallback((token: symbol, value: PlaySceneEditBridge, discussion?:SceneDraft) => setSceneEditor({ token, value, discussion }), []);
  const unregisterSceneEditor = useCallback((token: symbol) => setSceneEditor(current => current?.token === token ? null : current), []);
  const [plan, setPlan] = useState<Registration<PlanRegistration> | null>(null);
  const [build, setBuild] = useState<Registration<BuildConversationRegistration> | null>(null);
  const registerBuild = useCallback((token: symbol, value: BuildConversationRegistration, account?:string|null) => setBuild({ token, value, account }), []);
  const unregisterBuild = useCallback((token: symbol) => setBuild(current => current?.token === token ? null : current), []);
  const [play, setPlay] = useState<Registration<AdmittedWorldPlayConversationContext | null> | null>(null);
  const registerPlan = useCallback((token: symbol, value: PlanRegistration, account?:string|null) => setPlan({ token, value, account }), []);
  const unregisterPlan = useCallback((token: symbol) => setPlan((current) => current?.token === token ? null : current), []);
  const registerPlay = useCallback((token: symbol, value: AdmittedWorldPlayConversationContext | null, unavailableReason: string | null = null, account?:string|null) => setPlay({ token, value, unavailableReason, account }), []);
  const unregisterPlay = useCallback((token: symbol) => setPlay((current) => current?.token === token ? null : current), []);
  return useMemo(() => ({worldId, sceneEditor, registerSceneEditor, unregisterSceneEditor, plan, play, build, registerBuild, unregisterBuild, registerPlan, unregisterPlan, registerPlay, unregisterPlay}),
    [worldId, sceneEditor, registerSceneEditor, unregisterSceneEditor, plan, play, build, registerBuild, unregisterBuild, registerPlan, unregisterPlan, registerPlay, unregisterPlay]);
}

export function WorldRegistrationProvider({children,worldId}: ProviderProps) {
  const registrations = useRegistrations(worldId);
  return <Registrations.Provider value={registrations}><LineupProvider>{children}</LineupProvider></Registrations.Provider>;
}

// Guest Plan sessions retain their own controller. Personal Worlds register
// capabilities above the page and own their history, recovery and drafts there.
interface WorldConversationRegistry extends WorldRegistrations {
  controllerRequested: boolean;
  requestController: () => void;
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

export function WorldAgentConversationProvider({ children, worldId }: ProviderProps) {
  const registrations = useRegistrations(worldId);
  const [controllerWorld, setControllerWorld] = useState<string | null>(null);
  const controllerRequested = worldId !== null && controllerWorld === worldId;
  const requestController = useCallback(() => setControllerWorld(worldId), [worldId]);
  const {composerDrafts,setComposerDrafts,composerDraftWarning} = useConversationComposerDrafts(worldId);
  const [history, setHistory] = useState<WorldAgentConversationHistoryResponse | null>(null);
  const requestOwner = useConversationRequestOwner();
  const [pendingTurn, setPendingTurn] = useState<{ surface: "plan" | "play" | "build"; turnId: string } | null>(null);
  const [historyRefreshNonce, setHistoryRefreshNonce] = useState(0);
  const value = useMemo(() => ({ ...registrations, controllerRequested, requestController,
    composerDrafts, setComposerDrafts, composerDraftWarning, history, setHistory, requestOwner, pendingTurn, setPendingTurn, historyRefreshNonce, setHistoryRefreshNonce }),
  [registrations, controllerRequested, requestController, composerDrafts, setComposerDrafts, composerDraftWarning, history, requestOwner, pendingTurn, historyRefreshNonce]);
  return <Registrations.Provider value={registrations}>
    <Registry.Provider value={value}>{children}</Registry.Provider>
  </Registrations.Provider>;
}

// A surviving workspace must never acquire a different account's authority.
// The World shell mounts a fresh workspace on account admission.
function useRegistrationAccount() {
  const auth=useHostedAuthStatus();
  const current=conversationAccount(auth.status,auth.subject);
  const [account,retire]=useState(current);
  useLayoutEffect(()=>{
    if(account!==null && account!==current)retire(null);
  },[account,current]);
  return account===current ? account : null;
}

/** Optional because isolated Plan tests mount the component without the App shell. */
export function useWorldAgentConversationState(): WorldConversationRegistry | null { return useContext(Registry); }

export function WorldPlanConversationRegistration(props: PlanRegistration) {
  const registry = useWorldRegistrations();
  const token = useRef(Symbol("world-plan-conversation"));
  const account=useRegistrationAccount();
  useLayoutEffect(() => {
    if (!registry || registry.worldId !== props.worldId) return;
    registry.registerPlan(token.current, props, account);
    return () => registry.unregisterPlan(token.current);
  }, [registry?.registerPlan, registry?.unregisterPlan, account, registry?.worldId, props]);
  return registry ? null : <WorldPlanAgentConversation {...props} />;
}

/** A Play route may publish only the Run admitted by its current native projection. */
export function usePublishWorldPlayConversation(context: AdmittedWorldPlayConversationContext | null, unavailableReason: string | null = null): void {
  const registry = useWorldRegistrations();
  const token = useRef(Symbol("world-play-conversation"));
  const account=useRegistrationAccount();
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
  const field = context?.playField?.field;
  const reviewRevision = context?.playField?.review_revision;
  const inspectedSceneId = context?.inspectedSceneId ?? null;
  useLayoutEffect(() => {
    if (!registry) return;
    registry.registerPlay(token.current, context, unavailableReason, account);
    return () => registry.unregisterPlay(token.current);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [registry?.registerPlay, registry?.unregisterPlay, account, worldId, runId, parentPlanId, runRevision, editionRevision, editionRevisionId, contentSha, surfaceInstanceId, beatTitle, sceneTitle, beatId, sceneId, inspectedSceneId, field, reviewRevision, unavailableReason]);
}

export function usePublishWorldBuildConversation(context: SavedWorldBuildConversationContext | null, presentationHosts?: PlanConversationPresentationHosts, composeBridge?: BuildComposeBridge | null, readWorkingTarget?: ReadWorkingTarget, localDraftKey?: string) {
  const registry = useWorldRegistrations();
  const token = useRef(Symbol("world-build-conversation"));
  const account=useRegistrationAccount();
  useLayoutEffect(() => {
    if (!registry) return;
    registry.registerBuild(token.current, { savedSource: context, presentationHosts, composeBridge, readWorkingTarget, localDraftKey }, account);
    return () => registry.unregisterBuild(token.current);
  }, [registry?.registerBuild, registry?.unregisterBuild, account, context, presentationHosts, composeBridge, readWorkingTarget, localDraftKey]);
}

export function usePublishPlaySceneEditBridge(bridge: PlaySceneEditBridge, discussion?:SceneDraft): void {
  const registry = useWorldRegistrations();
  const token = useRef(Symbol("play-scene-editor"));
  useLayoutEffect(() => {
    if (!registry) return;
    registry.registerSceneEditor(token.current, bridge, discussion);
    return () => registry.unregisterSceneEditor(token.current);
  }, [registry?.registerSceneEditor, registry?.unregisterSceneEditor, bridge, discussion]);
}

const positiveRevision = (n:number) => Number.isSafeInteger(n) && n>0;
const savedId = (id:string) => typeof id==="string" && id.length>0 && id.length<=128 && id.trim()===id
  && !/[\u0000\ud800-\udfff]/u.test(id);
const digest = (value:string) => typeof value==="string" && /^[0-9a-f]{64}$/.test(value);
const marker = (id:string,kind:string) => typeof id==="string" && id.startsWith(kind+":")
  && /^(beat|scene|choice|option):[a-z0-9][a-z0-9._-]{0,127}$/.test(id);

/** Copy admitted coordinates only. Resolving the document belongs to a later, authorized read. */
function savedOrigin(world:string, build?:SavedWorldBuildConversationContext|null,
    plan?:PlanRegistration, play?:AdmittedWorldPlayConversationContext|null):Origin["saved"] {
  if (build?.worldId===world && savedId(build.documentId) && positiveRevision(build.revision) && digest(build.contentSha256)) {
    return {work:{kind:"build",object_id:build.documentId,expected_revision:build.revision,
      expected_content_sha256:build.contentSha256}};
  }
  const pin=plan?.snapshotPin;
  if (pin && plan?.worldId===world && pin.worldId===world && pin.documentId===plan.documentId
      && savedId(pin.documentId) && pin.objectRevision===plan.revision && positiveRevision(pin.objectRevision)
      && positiveRevision(pin.revisionN) && digest(pin.contentSha256)) {
    const settled=plan.pageReady && !plan.savedDirty && !plan.saveInFlight;
    // The visible saved card can survive a save that retired the old explicit selection.
    const displayed=settled && plan.displayedSavedScene;
    let target=displayed ? {kind:"scene" as const,id:displayed} : plan.playableTarget;
    const selected=!!target && plan.editorSelectionActive;
    const basis=plan.playableTargetBasis;
    if (target && (!marker(target.id,target.kind) || (!displayed && (plan.playableTargetStale
        || basis?.revision!==pin.objectRevision || basis.contentSha256!==pin.contentSha256)))) {
      if (!selected) return;
      // Autosave can retire the old card while a new text selection is valid.
      target=null;
    }
    return {work:{kind:"plan",object_id:pin.documentId,expected_revision:pin.objectRevision,
        expected_revision_n:pin.revisionN,expected_content_sha256:pin.contentSha256},
      ...(target?.kind==="scene" && settled
        && {scene_saved:true as const}),
      ...(selected && {text_selection:true as const}),
      ...(target && {playable_target:{schema:"dmb_plan_playable_target_v1",kind:target.kind,id:target.id}})};
  }
  const edition=play?.contentBasis;
  if (play?.worldId===world && edition && savedId(play.runId) && positiveRevision(play.runRevision)
      && play.beatId && marker(play.beatId,"beat") && (play.sceneId===null || marker(play.sceneId,"scene"))
      && (play.inspectedSceneId===undefined || marker(play.inspectedSceneId,"scene"))
      && digest(edition.content_sha256) && (edition.edition_revision===0 ? edition.edition_revision_id===null :
        positiveRevision(edition.edition_revision) && typeof edition.edition_revision_id==="string"
        && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(edition.edition_revision_id))) {
    return {work:{kind:"run",object_id:play.runId,expected_revision:play.runRevision,
        play_content_basis:{edition_revision:edition.edition_revision,edition_revision_id:edition.edition_revision_id,
          content_sha256:edition.content_sha256}},
      ...(play.playField && (play.playField.field==="closing_reflections" || play.sceneId)
        && {play_field:{field:play.playField.field,review_revision:play.playField.review_revision}}),
      play_target:{beat_id:play.beatId,scene_id:play.sceneId,marker_grammar_version:"v2",
        ...(play.inspectedSceneId && {inspected_scene_id:play.inspectedSceneId})}};
  }
}

/** The composer binds a capability, never a snapshot, to the queued message. */
export function useDiscussionOrigin(binding:Exclude<Origin["surface"],"workspace"> | WorkspaceBinding, account:string, world:string, admissionDraftKey?:string):WorkspaceBinding {
  const surface = typeof binding === "string" ? binding : binding.origin.surface;
  const registry = useWorldRegistrations();
  const auth = useHostedAuthStatus();
  const sameWorld = typeof binding === "string" && registry?.worldId === world && account === conversationAccount(auth.status,auth.subject);
  const plan = sameWorld && surface === "plan" && registry.plan?.account===account ? registry.plan.value : undefined;
  const build = sameWorld && surface === "build" && registry.build?.account===account ? registry.build.value : undefined;
  const play = sameWorld && surface === "play" && registry.play?.account===account
    && registry.play.value?.worldId===world && !registry.play.unavailableReason ? registry.play.value : undefined;
  const scene = play ? registry?.sceneEditor?.discussion : undefined;
  const source = plan?.worldId === world ? plan.readWorkingTarget : build?.readWorkingTarget;
  const card = plan?.worldId === world ? plan.cardDraft : undefined;
  const activeScene = card && card.account === account && card.worldId === world && card.documentId === plan?.documentId
    ? card : scene && scene.account === account && play && play.worldId === world && scene.worldId === world
    && scene.runId === play.runId && scene.revision === play.runRevision
    && scene.sceneId === (play.inspectedSceneId ?? play.sceneId) ? scene : undefined;
  const instance = plan?.surfaceInstanceId ?? build?.savedSource?.surfaceInstanceId
    ?? build?.localDraftKey ?? play?.surfaceInstanceId;
  const origin = useMemo(() => ({surface,instance:clientKey()}), [surface,account,world,instance]);
  const sceneId=plan?.visibleScene;
  const documentId=plan?.documentId;
  const edit=plan?.draftGeneration;
  const save=useMemo(() => {
    if (!sceneId || !marker(sceneId,"scene") || !documentId || !/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(documentId)
        || edit===undefined || !Number.isSafeInteger(edit) || edit<0) return;
    const target=Object.freeze({document_id:documentId,scene_id:sceneId,generation:edit});
    let mounted:PlanRegistration|undefined;
    return {target, update(value?:PlanRegistration){ mounted=value; },
      receipt(bound:Origin){
        if (!mounted || mounted.worldId!==world || mounted.documentId!==documentId
            || bound.instance!==origin.instance || bound.surface!=="plan" || bound.pendingScene!==target
            || mounted.currentGeneration?.()!==edit || guestBuildActive()) return null;
        if (mounted.savedDirty || mounted.saveInFlight) return undefined;
        const pin=mounted.snapshotPin;
        if (!mounted.pageReady || !pin || pin.worldId!==world || pin.documentId!==documentId
            || mounted.displayedSavedScene!==sceneId || pin.objectRevision!==mounted.revision
            || !positiveRevision(pin.objectRevision) || !positiveRevision(pin.revisionN)
            || !digest(pin.contentSha256)) return null;
        return {target,revision:pin.objectRevision,revision_n:pin.revisionN,
          work_revision_id:pin.workRevisionId,content_sha256:pin.contentSha256};
      }};
  // The replacement editor may start with exactly the same edit counter.
  },[origin,world,sceneId,documentId,edit,registry?.plan?.token]);
  useLayoutEffect(()=>{
    save?.update(plan);
    return ()=>save?.update();
  },[save,plan]);
  const [generation, refresh] = useState(0);
  const live = useRef<{reader?:DraftReader; scene?:DiscussionExcerpt; target?:ReadWorkingTarget}>({});
  const excerpt=useMemo<DraftReader|undefined>(() => {
    if (!source && !activeScene && !save && !plan?.editBridge) return;
    const reader:DraftReader = {
      receipt:save?.receipt,
      current(bound) {
        if (live.current.reader !== reader || guestBuildActive()
            || bound.surface !== surface || bound.instance !== origin.instance) return false;
        if (live.current.scene) return live.current.scene.current?.() ?? true;
        const target = live.current.target?.();
        return !!target && target.account === account && target.worldId === world && target.surface === surface;
      },
      read() {
        if (!reader.current(origin)) return null;
        const {scene,target} = live.current;
        return scene ? scene.read() : target?.excerpt() ?? null;
      },
    };
    return reader;
  }, [account,world,surface,source,activeScene,origin,save,generation,plan?.selectionGeneration,edit,plan?.editBridge]);
  // Autosave can retire placement without retiring an independent card excerpt.
  const livePlacement=useRef<DraftReader["authoring"]>(undefined);
  const liveBuild=useRef<DraftReader["build"]>(undefined);
  // A section is pinned by the saved document. Moving the cursor after
  // Send retires an excerpt or cursor, but does not change that section.
  const [contentGeneration, refreshContent]=useState(0);
  const boundary=useMemo(()=>{
    if (!build?.composeBridge || build.savedSource?.worldId!==world || !source?.watchExcerpt) return;
    let active=false;
    const reader=buildReader(build.composeBridge,world,bound=>{
      if (!active || guestBuildActive() || bound.instance!==origin.instance || (bound.saved && "text_selection" in bound.saved && bound.saved.text_selection)) return false;
      const original=source();
      const work=bound.saved?.work;
      return !!original && original.account===account && original.surface==="build" && original.worldId===world
        && original.documentId===work?.object_id && original.revision===work.expected_revision;
    },'savedBoundary');
    return {reader, mount(){
      try {
        const stop=source.watchExcerpt!(()=>{active=false;refreshContent(n=>n+1);},true);
        active=true;
        return ()=>{active=false;stop();};
      } catch { active=false; }
    }};
  },[account,origin,world,source,build?.composeBridge,build?.savedSource,registry?.build?.token,contentGeneration]);
  useLayoutEffect(()=>boundary?.mount(),[boundary]);
  const draftReader=useMemo<DraftReader|undefined>(() => {
    if (excerpt && build?.composeBridge && build.savedSource?.worldId===world && source?.watchExcerpt) {
      const placement:NonNullable<DraftReader["build"]>=buildReader(build.composeBridge,world,bound=>{
        if (liveBuild.current!==placement || bound.instance!==origin.instance || !excerpt.current(bound)) return false;
        const original=source();
        const work=bound.saved?.work;
        return !!original && original.documentId===work?.object_id && original.revision===work.expected_revision;
      });
      return {...excerpt,build:placement,savedBoundary:boundary?.reader};
    }
    if (!excerpt || plan?.worldId!==world || !plan.pageReady || !plan.documentId || !plan.surfaceInstanceId
        || plan.revision==null || !plan.editBridge || plan.saveInFlight || (plan.playableEditTargetStale && !plan.editorSelectionActive)) return excerpt;
    const authoring:NonNullable<DraftReader["authoring"]>=adventureReader(
      plan.editBridge,world,plan.documentId,plan.revision,plan.draftGeneration,plan.selectionGeneration,
      plan.playableEditTarget,bound=>livePlacement.current===authoring && live.current.reader===excerpt
        && !guestBuildActive() && bound.surface==="plan" && bound.instance===origin.instance
        && plan.currentGeneration?.()===edit);
    return {...excerpt,authoring};
  },[boundary,excerpt,origin,world,edit,source,build?.composeBridge,build?.savedSource,registry?.build?.token,plan?.selectionGeneration,
    plan?.worldId,plan?.pageReady,documentId,plan?.revision,plan?.editBridge,plan?.saveInFlight,sceneId,
    plan?.playableEditTarget?.kind,plan?.playableEditTarget?.id,plan?.playableEditTargetGeneration,
    plan?.editorSelectionActive,plan?.playableEditTargetStale,plan?.sectionScopeKey,registry?.plan?.token]);
  useLayoutEffect(()=>{
    livePlacement.current=draftReader?.authoring;
    liveBuild.current=draftReader?.build;
    return ()=>{livePlacement.current=undefined;liveBuild.current=undefined;};
  },[draftReader]);
  useLayoutEffect(() => {
    live.current = {reader:excerpt, scene:activeScene, target:source};
    const retire = () => {
      live.current = {};
      refresh(value => value + 1);
    };
    let stop: (()=>void) | undefined;
    try { stop = (activeScene ?? source)?.watchExcerpt?.(retire); }
    catch { live.current = {}; }
    return () => {
      live.current = {};
      try { stop?.(); } catch { /* An editor may already have been destroyed. */ }
    };
  }, [source,activeScene,excerpt]);
  // Unsent prose follows the document across remounts. Never persist the
  // ephemeral transport instance as a draft key.
  if (typeof binding !== "string") return binding;
  const draftKey = surface === "build"
    ? "build:" + (build?.savedSource?.documentId ?? build?.localDraftKey ?? "unavailable")
    : surface === "plan" ? "plan:" + (plan?.documentId ?? plan?.localPlanDraftKey ?? "unsaved")
    : play?.parentPlanId ? "plan:" + play.parentPlanId : "play:" + (play?.runId ?? "unadmitted");
  const identity = build?.savedSource?.documentId ?? build?.localDraftKey
    ?? plan?.documentId ?? plan?.localPlanDraftKey ?? plan?.surfaceInstanceId ?? play?.runId;
  let saved:Origin["saved"];
  try {
    saved=savedOrigin(world,build?.savedSource,plan,play);
    if (saved?.work.kind==="build" && draftReader?.build && source?.hasTextSelection?.()) {
      saved={work:saved.work,text_selection:true};
    }
  } catch { /* An unavailable registration cannot veto the message. */ }
  const pendingScene=save && plan?.pageReady && (plan.savedDirty || plan.saveInFlight) ? save.target : undefined;
  if (pendingScene && saved && (saved.work.object_id!==pendingScene.document_id
      || ("playable_target" in saved && saved.playable_target && saved.playable_target.id!==pendingScene.scene_id))) saved=undefined;
  const placement=saved?.work.kind==="build" && build?.composeBridge
    ? {documentId:saved.work.object_id,bridge:build.composeBridge} : undefined;
  const adventure=plan?.worldId===world && plan.pageReady && plan.documentId && plan.surfaceInstanceId
    && plan.revision!=null && positiveRevision(plan.revision) && plan.editBridge
    ? {documentId:plan.documentId,bridge:plan.editBridge} : undefined;
  // Once the parent is known the shared Adventure draft is primary. Keep
  // earlier session work reachable without changing the message's origin.
  const alternateDraft=play?.parentPlanId && play.runId ? {
    key:"play:"+play.runId,open:"Open session draft",back:"Return to Adventure draft",
  } : undefined;
  return {account,world,placement,adventure,alternateDraft,origin:{...origin,...(pendingScene && {pendingScene}),...(saved && {saved})},draftReader,
    draftKey:identity ? draftKey : admissionDraftKey ?? draftKey};
}

/** One persistent conversation controller; route adapters supply current context and portal hosts. */
type WorldConversationSurface = "plan" | "play" | "build" | "other";

/** Replacement slot for the shared World layout. Guest access remains separate. */
export function RegisteredWorldConversation({surface,worldId,pendingRoute,workspace,workspaceRoute}:{
  workspaceRoute?:string;
  workspace?:WorkspaceBinding;
  pendingRoute?:Exclude<WorldConversationSurface,"other">;
  surface:WorldConversationSurface;worldId:string|null;
}) {
  const auth = useHostedAuthStatus();
  const account = conversationAccount(auth.status,auth.subject);
  const registrations = useWorldRegistrations();
  if (!account || !worldId || registrations?.worldId !== worldId || guestBuildActive()) return null;
  return <ScopedRegistration key={JSON.stringify([account,worldId])}
    account={account} worldId={worldId} surface={surface} pendingRoute={pendingRoute}
    workspaceRoute={workspaceRoute}
    workspace={workspace?.world === worldId && workspace.account === account
      && workspace.origin.surface === "workspace" ? workspace : undefined}/>;
}

function ScopedRegistration({surface,account,worldId,pendingRoute,workspace,workspaceRoute}:{
  workspaceRoute?:string;
  workspace?:WorkspaceBinding;
  pendingRoute?:Exclude<WorldConversationSurface,"other">;
  surface:WorldConversationSurface;account:string;worldId:string;
}) {
  const route = pendingRoute ?? workspaceRoute ?? surface;
  // Each mounted generation owns its reader, even if the same workspace
  // object is reused after a switch. A delayed request cannot revive it.
  const reader = workspace?.draftReader;
  const instance = workspace?.origin.instance;
  const registered = useMemo(() => instance === undefined ? undefined
    : registerWorkspace(account,worldId,instance),[account,worldId,instance]);
  const lease = useMemo(() => {
    if (!reader) return;
    let active = false;
    return {
      activate() { active = true; return () => { active = false; }; },
      draftReader: {
        current: (bound:Origin) => active && bound.surface === "workspace"
          && bound.instance === instance && reader.current(bound),
        read: () => active ? reader.read() : null,
      },
    };
  },[reader,instance,workspaceRoute]);
  useLayoutEffect(() => lease?.activate(),[lease]);
  const empty = useMemo(() => registerWorkspace(account,worldId,"admission-"+route),[account,worldId,route]);
  const registration = useDiscussionOrigin(surface === "other" ? empty : surface,account,worldId,empty.draftKey);
  const current = registered ? {...registered,draftKey:registeredDraftKey(workspaceRoute,registered.draftKey),
      admissionDraftKey:empty.draftKey,draftReader:lease?.draftReader}
    : {...registration,admissionDraftKey:empty.draftKey};
  // No page capability until admission. Keep the original route's composer
  // available while the editor publishes its final document identity.
  const lineup=useSavedLineup(worldId,current.origin);
  return <BoundWorldConversation workspace={lineup ? {...current,origin:{...current.origin,lineup}} : current}/>;
}

export function BoundWorldConversation({workspace}:{workspace:WorkspaceBinding}) {
  const registrations=useWorldRegistrations();
  const auth=useHostedAuthStatus();
  const account=conversationAccount(auth.status,auth.subject);
  const world=registrations?.worldId;
  if (!account || !world || guestBuildActive() || workspace.account!==account || workspace.world!==world) return null;
  return <WorldConversationSession key={JSON.stringify([account,world])}
    account={account} world={world} workspace={workspace}/>;
}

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
        const { hasActiveBuildPageProposal } = await import("../api/buildDocumentProposalApi");
        if (signal.aborted) return;
        if (await hasActiveBuildPageProposal(worldId, buildDocumentId, signal) && !signal.aborted) {
          setProposalPage(buildDocumentId);
        }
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
  return <WorldPlanAgentConversation {...props}
    readWorkingTarget={surface === "build" ? build?.readWorkingTarget
      : surface === "plan" ? registry.plan?.value.readWorkingTarget : undefined}
    editBridge={surface === "plan" ? props.editBridge : null}
    onSavePlan={surface === "plan" ? props.onSavePlan : undefined}
    savePlanEnabled={surface === "plan" && props.savePlanEnabled}
    onClearPlayableTarget={surface === "plan" ? props.onClearPlayableTarget : undefined}
    onClearPlayableEditTarget={surface === "plan" ? props.onClearPlayableEditTarget : undefined}
    worldName={worldName ?? props.worldName}
    presentationHosts={surface === "plan" ? props.presentationHosts : surface === "build" ? build?.presentationHosts : undefined}
    visible={(surface === "plan" && registry.plan?.value.worldId === worldId) || surface === "play" || surface === "build"}
    buildMode={surface === "build" ? { savedSource, localDraftKey: build?.localDraftKey, composeBridge: build?.composeBridge ?? null } : null}
    playMode={surface === "play" ? { admittedRun, sceneEditBridge: registry.sceneEditor?.value ?? null } : null} />;
}
