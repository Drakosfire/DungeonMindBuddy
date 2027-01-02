import { watchDocumentReceipts } from "../agentInteraction/documentReceipt";
import {CardCombatLink} from '../combat/CardCombatLink';
import { useToolboxImages } from "../media/useToolboxImages";
import { useDraftAccount, watchEditorExcerpt, useWorkingTarget } from "../agentInteraction/workingTarget";
import { adventureHref, APP_HISTORY_ENTRY_PUSHED, appRouteFromLocationSnapshot, getAppLocationSnapshot, navigatePrimaryAppHref, pushAppHistoryEntry } from "../chrome/appNavigation";
import { RailResizeHandle } from "../shared/RailResizeHandle";
import { createPortal } from "react-dom";
import { WorldContextPicker } from "../worldContext/WorldContextPicker";
import { WorldContextPanel } from "../worldContext/WorldContextPanel";
import { SceneLooseEndPins } from "../adventure/looseEnds/SceneLooseEndPins";
import { planContextEntries, worldContextReferences, type WorldContextReference } from "../worldContext/worldContextReferences";
import { SceneWorldReferencePicker } from "./components/SceneWorldReferencePicker";
import { SavedSceneStatblockPicker } from "./components/SavedSceneStatblockPicker";
import { PreparedRollTableForm } from "./components/PreparedRollTableForm";
import {ConnectedPageReviewControl} from '../shared/ConnectedPageReviewControl';
import {useStatblockWorkbenchProjection,STATBLOCK_WORKBENCH_TOOL,STATBLOCK_WORKBENCH_PROJECTION} from '../statblocks/statblockWorkbenchProjection';
import {useTourNavigationOwner,useTourNavigationGuard,useTourNavigationRegistry} from '../guidedTour/Navigation';
import {planPin as guidedPlanPin} from '../guidedTour/ownerPins';
import {useGuidedTour} from '../guidedTour/GuidedTour';
import {TourImageProvider,collectTourMediaAssets} from '../guidedTour/ImageObservations';
import {planPin} from '../guidedTour/ownerPins';
import {PlanTourObservation,type TourPlanSave} from '../guidedTour/OwnerObservations';
import {capturePlanPlacementCatalog} from './agentEdit/planPlacementCatalog';
import {readPlanAuthoringReview,type PlanReviewApplication} from "../api/planAuthoringReviewApi";
import {SurfaceContextPopover} from '../surfaceInteraction/contextHost';
import {deferredComponent} from '../ui/deferredComponent';
import { useAskPluginSlotOptional } from '../agentInteraction/AskPluginSlot';
import {useAgentInteraction} from '../agentInteraction/useAgentInteraction';
import { readPlanScenePosition, writePlanScenePosition } from "./planScenePosition";
import {COMBAT_PROJECTION, useCombatProjection} from "../combat/combatProjection";
import { ADVENTURE_SCENE_ENCOUNTER_TOOL, AdventureToolboxAction } from "../shared/AdventureToolboxAction";
import { RulesToolbox } from "../chrome/RulesToolbox";
import { useSurfaceImageStudio } from "../shared/useSurfaceImageStudio";
import { CardSceneNavigation } from "../shared/CardSceneNavigation";
import { PlanCardEditing, focusCardTail, exportPlanCardMarkdown, planCardRange, planCardSelectionAllowed, readFocusedCardDraft, renameFocusedPlanCard, setPlanCardScope, withPlanStructureEditing } from "./planCardEditing";
import { generatePlayableElementId } from "../tiptap/playable/playableElementIdentity";
import { PlanCardDeck, planSceneEntries } from "./components/PlanCardDeck";
import { KeepSessionForkPanel } from "./components/KeepSessionForkPanel";
import { SurfaceNavbarIconButton } from "../surfaceInteraction/contextHost/SurfaceNavbarIconButton";
import { useWorkspaceInventoryVersion } from "../workspaceLifecycle/workspaceInventoryChange";
import { clearTrashedPlanRecovery, planDocumentDraftKey, readSelectedPlanDraft, worldPlanLocalDraftKey } from "./clearTrashedPlanRecovery";
import { WorkspaceTrashControl } from "../workspaceLifecycle/WorkspaceTrashControl";
import { preserveLeadingYamlFrontmatter, splitLeadingYamlFrontmatter } from "../tiptap/markdown/stripLeadingYamlFrontmatter";
import { cardDisplayName, deleteOutlineCard, addOutlineCard, renameOutlineItem, type OutlineAction, createAdventureBranch, addCardSceneButton, renameCardSceneButton, addSceneContextReference, removeSceneContextReference, updatePlanContextReference, addConnectedSceneChoice, addOpeningSceneToSingleBeat, attachSavedSceneCitation, canInsertAfterSceneCue, insertPreparedRollTable, insertSavedSceneStatblock, insertSceneWorldReference, insertPlanStructure, insertSceneOnPlanPath, insertSceneBeforeOutlineCard, keepPlayedFork, planStructureActions, promotePlanHeading, prepareUnstructuredPlanForPlay, previewPlanOutline, setPlanOptionDestinations, suggestOutlineRoutes } from "./planPlayableAuthoring";
import { PlanDocumentNavbarControls } from "./components/PlanDocumentNavbarControls";
import { PlanSavedSourcePicker } from "./components/PlanSavedSourcePicker";
import { guestBuildActive } from "../guestWorld/guestBuildSession";
import { useHostedAuthStatus } from "../auth/HostedAuthGate";
import { SceneChoiceForm } from "./components/SceneChoiceForm";
import { indexPlayableStructureV2 } from "../tiptap/playable/playableStructureIndex";
import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type ComponentProps, type ReactNode } from "react";
import type { Editor, JSONContent } from "@tiptap/core";
import { EditorContent } from "@tiptap/react";
import { PAGE_COMPOSER_EXTENSIONS, PageComposerTools, pageComposerActions } from "../tiptap/pageComposer/PageRow";
import { LAYOUT_EDITABILITY_EVENT } from "../tiptap/pageComposer/contextualLayout";
import {
  composerDisabledReason,
  flattenPresentation,
  hydratePresentation,
  presentationCanonicalJson,
  presentationFingerprint,
  projectPresentation,
  type PagePresentation,
} from "../tiptap/pageComposer/presentation";

import {
  LiveApiError,
  commitWorldOwnedPlanMarkdownWrite,
  createWorldOwnedPlan,
  renameAdventureDraft,
  getManagedWorldPlanContext,
  getWorldOwnedPlanCommittedRevision,
  getWorldOwnedPlanSnapshot,
  listWorldOwnedPlans,
  getAdventureResumeId,
  prepareTiptapMarkdownWrite,
  savePlanEditor,
} from "../api/liveApi";
import type { WorldOwnedCommittedRevisionV2, WorldPlanOption, WorldOwnedPlanSnapshotV2 } from "../api/types";
import { DurableSaveStatus, type DurableSaveState } from "../components/DurableSaveStatus";
import { DocumentImageStudio } from "../media/DocumentImageStudio";
import { createDocumentMediaBridge, type DocumentMediaState } from "../media/documentMediaBridge";
import { blankPage, MarkdownEditorCore } from "../tiptap/MarkdownEditorCore";
import { EditablePlanCitationContext } from "../markdownReader/EditablePlanCitationContext";
import { SavedTextCitation } from "../markdownReader/SavedTextCitation";
import { PlanMarkdownSource } from "./components/PlanMarkdownSource";
import { defaultMarkdownDocumentAdapter } from "../tiptap/MarkdownDocumentAdapter";
import { AdventureTransport, WorkspaceToolbox, useAdventureCardFocus, useAdventureSelection, useWorkspacePrimaryNavigation } from "../chrome/WorkspacePrimaryNavigation";
import { SurfaceWorldPicker } from "../shared/SurfaceWorldPicker";
import { markdownToTiptapDoc, type MarkdownImportDiagnostic } from "../tiptap/markdown/markdownToTiptap";
import { markdownDraftIssues } from "../tiptap/markdown/semanticMarkdownSafety";
import { requestedWorldSelection, useAdmittedPlanSnapshot, useSelectedWorld, useSelectedWorldAdmission } from "../selectedWorld/SelectedWorldContext";
import { isCanonicalUuid, CANONICAL_SHA256_RE } from "../playSurface/runbook/nativeRunbookProjection";
import { PLAYABLE_ELEMENT_MARKER_PREFIX } from "../tiptap/playable/playableElementIdentity";
import { WorldPlanSurfaceContext } from "./components/PlanSurfaceContext";
import {
  useWorldPlanGraphReferenceActivation,
  WorldPlanGraphReferenceActivationProvider,
} from "./components/WorldPlanGraphReferenceActivation";
import { PlanSurfaceCanvasFrame } from "./components/PlanSurfaceCanvasFrame";
import { PlanConversationDockAdapter } from "./components/PlanConversationDockAdapter";
import { useBindComposerDraft } from "../agentInteraction/conversationComposerDrafts";
import { WorldPlanConversationRegistration } from "../agentInteraction/WorldAgentConversation";
import {
  buildWorldPlanCardProjectionModel,
  projectWorldPlanDocument,
  flattenNodes,
  WorldPlanCardProjection,
  worldPlanCardTargetKey,
  worldPlanCardTargetKeys,
  type WorldPlanCardBasis,
  type WorldPlanCardTarget,
  type WorldPlanCardNode,
} from "./components/WorldPlanCardProjection";
import "./components/WorldPlanCardProjection.css";
import {
  applyWorldPlanEditProposal,
  captureWorldPlanEditTarget,
  captureWorldPlanAuthoringTarget,
  sealWorldPlanAuthoringTarget,
  freezeComposedPlanAuthoring,
  inspectComposedAuthoringTarget,
  applyComposedPlanAuthoring,
  restorePlanAuthoringTarget,
  preparePlanAuthoringApplication,
  previewWorldPlanEditProposal,
  restoreWorldPlanSelection,
  type WorldPlanEditBridge,
  type WorldPlanEditEditorState,
} from "./agentEdit/planAgentEditProposal";
import { SHOW_PLAN_INLINE_TOOLBAR } from "./config/planSurfaceConfig";
import { MarkdownEditorToolbar, type MarkdownEditorToolbarModel } from "../tiptap/MarkdownEditorToolbar";
import { CALLOUT_KINDS, defaultCalloutLabel } from "../tiptap/markdown/calloutMarkdown";
import { MarkdownLinkTyping } from "../tiptap/extensions/MarkdownLinkTyping";
import { SemanticMarkdownPaste } from "../tiptap/extensions/SemanticMarkdownPaste";
import { RULES_LOOKUP_TOOL, RULES_LOOKUP_PROJECTION, useRulesLookupProjection } from '../rulesLookup/rulesLookupProjection';
import { PLAN_SOURCE_TOOL, PLAN_IMAGES_TOOL, PLAN_TOOLBOX_PROJECTIONS, usePlanToolboxSlots } from "./projection/planToolboxSlots";
import { usePublishSurfaceInteraction } from "../agentInteraction/usePublishSurfaceInteraction";
import type { SurfaceInteractionPublication } from "../surfaceInteraction/types";
import { buildWorldPlanSurfaceIdentity, createWorldPlanLocalDraftId, worldPlanWorkObject } from "./worldPlanIdentity";
import "../tiptap/prepMarkdownThemes.css";
import "../tiptap/tiptapSpike.css";

type LoadStatus = "loading" | "ready" | "error";

type SelectedWorldPlanPlayableTarget = {
  target: WorldPlanCardTarget;
  worldId: string;
  documentId: string;
  revision: number;
  contentSha256: string;
  stale: boolean;
};

type SelectedWorldPlanPlayableEditTarget = {
  target: WorldPlanCardTarget;
  worldId: string;
  documentId: string;
  revision: number;
  contentSha256: string;
  generation: number;
  stale: boolean;
};

const DeferredSessionStart=deferredComponent(()=>import('../playSurface/StartRunPanel').then(module=>({default:module.StartRunPanel})),'Start session');

function hasAdventureContent(title: string, markdown: string) {
  return Boolean(title.trim() || markdown.trim());
}

function adventureTitle(value: string): string {
  return value.trim() || "Untitled Adventure";
}

function PlanContextPanel({ title, content, worldId, controls, onRemove }: {
  worldId: string;
  title: "Adventure context" | "Card context";
  content: JSONContent[];
  controls?: ReactNode;
  onRemove?: (reference: WorldContextReference) => void;
}) {
  const { activateNode } = useWorldPlanGraphReferenceActivation();
  return <WorldContextPanel title={title} references={worldContextReferences(content)}
    onOpen={activateNode} controls={controls} onRemove={onRemove} content={content} worldId={worldId} />;
}

function markdownImportWarnings(importDiagnostics: readonly MarkdownImportDiagnostic[]): string[] {
  return importDiagnostics
    .filter((diagnostic) => diagnostic.level === "warning")
    .map((diagnostic) => `${diagnostic.line != null ? `Line ${diagnostic.line}: ` : ""}${diagnostic.message}`);
}

function markdownFidelityWarnings(
  importDiagnostics: readonly MarkdownImportDiagnostic[],
  editorDocument: JSONContent,
): string[] {
  const importWarnings = markdownImportWarnings(importDiagnostics);
  const serializationWarnings = markdownDraftIssues(editorDocument);
  return [...new Set([...importWarnings, ...serializationWarnings])];
}

function markdownFidelityDetails(warnings: readonly string[]): string {
  const details = warnings.slice(0, 4).map((warning) => `• ${warning}`).join(" ");
  const remainder = warnings.length > 4 ? ` ${warnings.length - 4} more issue(s) are not shown.` : "";
  return `${details}${remainder}`;
}

function markdownFidelityWarningText(warnings: readonly string[]): string {
  return `This Plan contains Markdown the editor cannot safely preserve. Visual editing and autosave are paused to protect the saved text. Use Repair Markdown to resolve these constructs; the original and local recovery copy remain unchanged. ${markdownFidelityDetails(warnings)}`;
}

// Markdown is a projection. Keep the complete editable document when an edit
// has no projection yet, alongside the last verified Markdown and its revision.
type VisualDraft = {
  doc: JSONContent;
  issue: string;
  composing: boolean;
  starter?: string;
  cards?: string[];
  unfinishedBreak?: boolean;
};

function readVisualDraft(value: VisualDraft | null | undefined) {
  return value?.doc?.type === "doc" && Array.isArray(value.doc.content)
    && typeof value.issue === "string" && typeof value.composing === "boolean"
    && (value.starter === undefined || typeof value.starter === "string")
    && (value.cards === undefined || (Array.isArray(value.cards)
      && value.cards.every(id => typeof id === "string")))
    ? value : null;
}

async function verifyGuidedPlanSelection(snapshot:WorldOwnedPlanSnapshotV2,pin:import('../guidedTour/protocol').TargetPin){
 const committed=await getWorldOwnedPlanCommittedRevision(pin.objectId);
 if(pin.kind!=='plan'||!pin.revisionId||snapshot.record.world_id!==pin.worldId||snapshot.record.document_id!==pin.objectId
  ||snapshot.loaded_revision!==committed.object_revision||snapshot.content_sha256!==pin.digest
  ||committed.schema_version!=='dmb_workspace_committed_revision_v2'||committed.scope_mode!=='world'||committed.world_id!==pin.worldId||committed.document_id!==pin.objectId
  ||committed.kind!=='plan'||committed.campaign_id!==null||committed.status!=='active'||committed.has_divergent_working_copy
  ||committed.revision_n!==pin.revision||committed.work_revision_id!==pin.revisionId||committed.content_sha256!==pin.digest)
  throw new Error('The exact bound Plan version is unavailable. Your current Plan and draft were retained.');
}

class RejectedAdventure extends Error {
  constructor() {
    super("This Adventure is unavailable in the selected World. Choose another Adventure or start a new one. Any unsaved new Adventure will reopen first.");
  }
}

export function PlanWorkspace() {
  const [recoveryVisit, setRecoveryVisit] = useState(0);
  const selectedWorld = useSelectedWorld();
  const auth = useHostedAuthStatus();
  const draftScope = auth.status === "authenticated" ? `account:${auth.subject ?? ""}` : auth.status;
  const managedWorldId = selectedWorld.kind === "managed" ? selectedWorld.worldId : null;
  const [historyDraft, setHistoryDraft] = useState(() => ({ entry: planDraftHistoryEntry(), visit: 0 }));
  useEffect(() => {
    const restoreDraftEntry = () => {
      const entry = planDraftHistoryEntry();
      setHistoryDraft(previous => entry || previous.entry
        ? { entry, visit: previous.visit + 1 } : previous);
    };
    window.addEventListener("popstate", restoreDraftEntry);
    return () => window.removeEventListener("popstate", restoreDraftEntry);
  }, []);
  if (selectedWorld.kind === "loading") {
    return <main className="app-status"><p>Resolving selected World…</p></main>;
  }
  if (selectedWorld.kind === "error") {
    return <main className="app-status app-error"><h1>Plan</h1><p>{selectedWorld.message}</p></main>;
  }
  if (selectedWorld.kind === "managed" && managedWorldId) {
    const { entry, visit } = historyDraft;
    const draftId = entry?.worldId === managedWorldId && entry.scope === draftScope ? entry.id : null;
    return <WorldOwnedPlanPage key={JSON.stringify([recoveryVisit, draftScope, managedWorldId, draftId, draftId ? visit : null])} worldId={managedWorldId}
      onRecover={entry => {
        setHistoryDraft(previous => ({ entry, visit: previous.visit + 1 }));
        setRecoveryVisit(value => value + 1);
      }}
      worldName={selectedWorld.name} historyDraftId={draftId} draftScope={draftScope} />;
  }

  return (
    <main className="app-status plan-world-entry" aria-label="Plan workspace">
      <h1>Plan your next session</h1>
      <SurfaceWorldPicker surface="plan" />
    </main>
  );
}

interface PlanPresentationFields {
  page_presentation?: PagePresentation | null;
  page_presentation_sha256?: string | null;
}

interface PlanLayout {
  presentation: PagePresentation;
  verified?: { markdown: string; doc: JSONContent };
}

function checkedPlanLayout(markdown: string, fields: PlanPresentationFields): PlanLayout | null {
  const presentation = fields.page_presentation ?? null;
  if (presentationFingerprint(presentation) !== (fields.page_presentation_sha256 ?? null)) {
    throw new Error("The Plan layout fingerprint could not be verified.");
  }
  if (presentation === null) return null;
  return {
    presentation,
    verified: { markdown, doc: hydratePresentation(markdown, presentation) },
  };
}

interface WorldPlanLocalDraftV2 extends PlanPresentationFields {
  schema_version: "dmb_plan_promotion_recovery_v2";
  scope_mode: "world";
  world_id: string;
  document_id: string | null;
  local_draft_id?: string | null;
  history_scope?: string;
  clean?: boolean;
  pending_application_draft?: boolean;
  visual_draft?: VisualDraft | null;
  title: string;
  markdown: string;
  revision: number | null;
  edit_generation?: number;
  first_save?: { id: string; title: string };
  create_uncertain?: boolean;
  uncertain_create_draft?: {
    visual_draft?: VisualDraft | null;
    title: string;
    markdown: string;
    edit_generation: number;
    bound_document_id?: string | null;
  } | null;
  pending_write?: {
    phase: "prepare" | "commit";
    single_request?: true;
    base_revision: number;
    prepared_revision: number | null;
    base_markdown: string;
    markdown: string;
    title?: string;
    base_title?: string;
    base_page_presentation_sha256?: string | null;
    page_presentation_sha256?: string | null;
    edit_generation: number;
  } | null;
}

interface PlanApplicationHold {world_id:string;document_id:string;action_id:string;application_id:string}
function planApplicationHoldPrefix(world:string,document:string){
  return `dmb:plan-application-hold:v1:${encodeURIComponent(world)}:${encodeURIComponent(document)}:`;
}
function planApplicationHoldKey(hold:PlanApplicationHold){
  return `${planApplicationHoldPrefix(hold.world_id,hold.document_id)}${encodeURIComponent(hold.action_id)}:${encodeURIComponent(hold.application_id)}`;
}
// Each pending application has its own immutable pointer. Document navigation and
// ordinary draft persistence cannot erase another application's recovery fence.
function readPlanApplicationHold(world:string,document:string|null):unknown {
  if(!document)return null;
  const prefix=planApplicationHoldPrefix(world,document),values:unknown[]=[];
  try {
    for(let i=0;i<localStorage.length;i++){
      const key=localStorage.key(i);if(!key?.startsWith(prefix))continue;
      const value=JSON.parse(localStorage.getItem(key)!);
      if(!value||value.world_id!==world||value.document_id!==document||planApplicationHoldKey(value)!==key)return {conflict:true};
      values.push(value);
    }
  } catch {return {unavailable:true};}
  return values.length===0?null:values.length===1?values[0]:{conflict:true};
}
async function retainPlanApplicationHold(hold:PlanApplicationHold){
  if(!navigator.locks)throw new Error('This browser cannot coordinate application recovery between tabs. Nothing was inserted.');
  await navigator.locks.request(planApplicationHoldPrefix(hold.world_id,hold.document_id),()=>{
    if(readPlanApplicationHold(hold.world_id,hold.document_id)!==null)
      throw new Error('Resolve the pending application for this Plan before applying another.');
    const key=planApplicationHoldKey(hold),bytes=JSON.stringify(hold);
    localStorage.setItem(key,bytes);
    if(localStorage.getItem(key)!==bytes)throw new Error('The application recovery hold could not be retained. Nothing was inserted.');
  });
}
function clearPlanApplicationHold(hold:PlanApplicationHold){
  const key=planApplicationHoldKey(hold),bytes=localStorage.getItem(key);
  if(bytes===null)return;
  if(bytes!==JSON.stringify(hold))throw new Error('The application hold changed and was preserved.');
  localStorage.removeItem(key);
  if(localStorage.getItem(key)!==null)throw new Error('The resolved application hold could not be cleared.');
}

interface PlanDraftHistoryEntry { id: string; worldId: string; scope: string }

function planDraftHistoryEntry(): PlanDraftHistoryEntry | null {
  if (new URLSearchParams(window.location.search).has("documentId")) return null;
  const entry = window.history.state?.prepDraft;
  return typeof entry?.worldId === "string" && typeof entry.scope === "string"
    && typeof entry.id === "string" && entry.id.startsWith(`local-plan:${entry.worldId}:`)
    ? entry : null;
}

function planDraftHistoryKey(worldId: string, scope: string, id: string): string {
  return `dmb:prep-draft-history:${JSON.stringify([worldId, scope, id])}`;
}
const inMemoryPlanHistory = new Map<string, string>();

// Load/New replaces the World selection slot. Back must still address
// the exact unallocated draft even before its first edit on this visit.
function rememberVisualDraftEntry(worldId: string, scope: string, id: string) {
  try {
    const current = planDraftHistoryEntry();
    if (current?.id !== id || current.worldId !== worldId || current.scope !== scope) {
      window.history.replaceState({ ...window.history.state,
        prepDraft: {id, worldId, scope} satisfies PlanDraftHistoryEntry }, "");
    }
    return !inMemoryPlanHistory.has(planDraftHistoryKey(worldId, scope, id));
  } catch { return false; }
}

function readWorldPlanLocalDraft(worldId: string, scope: string, historyId?: string): WorldPlanLocalDraftV2 | null {
  let latest: WorldPlanLocalDraftV2 | null = null;
  try {
    const currentKey = worldPlanLocalDraftKey(worldId, scope);
    const raw = readSelectedPlanDraft(currentKey);
    const stored = parseWorldPlanLocalDraft(worldId, raw);
    if (stored?.history_scope === undefined || stored.history_scope === scope) latest = stored;
    // Older slots were shared across accounts. Recover only proven ownership.
    if (raw === null && historyId === undefined && scope.startsWith("account:")) {
      const previous = parseWorldPlanLocalDraft(worldId, localStorage.getItem(worldPlanLocalDraftKey(worldId)));
      if (previous?.history_scope === scope) latest = previous;
    }
  } catch { /* An exact blank draft can still be available in this tab. */ }
  if (historyId === undefined) return latest;
  if (latest?.local_draft_id === historyId) return latest;
  const key = planDraftHistoryKey(worldId, scope, historyId);
  let raw = inMemoryPlanHistory.get(key) ?? null;
  if (raw === null) {
    try { raw = sessionStorage.getItem(key); } catch { /* Browser storage is best effort. */ }
  }
  if (raw?.startsWith("plan:")) {
    const id = raw.slice(5);
    // Clean recovery slots can be pruned. Reopen through the usual authorized snapshot.
    return readDocumentDraft(worldId, scope, id) ?? {
      schema_version: "dmb_plan_promotion_recovery_v2", scope_mode: "world", world_id: worldId,
      local_draft_id: historyId, history_scope: scope, document_id: id,
      title: "", markdown: "", revision: null, clean: true,
    };
  }
  const retained = parseWorldPlanLocalDraft(worldId, raw);
  return retained?.document_id === null && retained.local_draft_id === historyId
    && retained.history_scope === scope ? retained : null;
}

function readDocumentDraft(worldId: string, scope: string, id: string) {
  try {
    const key = planDocumentDraftKey(worldPlanLocalDraftKey(worldId, scope), id);
    const saved = parseWorldPlanLocalDraft(worldId, localStorage.getItem(key));
    return saved?.document_id === id && saved.history_scope === scope ? saved : null;
  } catch { return null; }
}

function parseWorldPlanLocalDraft(worldId: string, raw: string | null): WorldPlanLocalDraftV2 | null {
  try {
    if (!raw) return null;
    const value = JSON.parse(raw) as Partial<WorldPlanLocalDraftV2>;
    if (value.schema_version !== "dmb_plan_promotion_recovery_v2" || value.scope_mode !== "world"
      || value.world_id !== worldId || typeof value.title !== "string" || typeof value.markdown !== "string") return null;
    const documentId = typeof value.document_id === "string" ? value.document_id : null;
    const existingLocalId = typeof value.local_draft_id === "string"
      && value.local_draft_id.startsWith(`local-plan:${worldId}:`)
      ? value.local_draft_id : null;
    const localDraftId = existingLocalId ?? (documentId === null ? createWorldPlanLocalDraftId(worldId) : null);
    const draft: WorldPlanLocalDraftV2 = {
      schema_version: "dmb_plan_promotion_recovery_v2",
      scope_mode: "world",
      world_id: worldId,
      document_id: documentId,
      local_draft_id: localDraftId,
      ...(typeof value.history_scope === "string" ? { history_scope: value.history_scope } : {}),
      clean: value.clean === true && !value.visual_draft,
      visual_draft: readVisualDraft(value.visual_draft),
      title: value.title,
      markdown: value.markdown,
      page_presentation: value.page_presentation,
      page_presentation_sha256: value.page_presentation_sha256,
      revision: typeof value.revision === "number" ? value.revision : null,
      pending_application_draft: value.pending_application_draft === true,
      edit_generation: typeof value.edit_generation === "number" ? value.edit_generation : 0,
      first_save: documentId === null ? value.first_save : undefined,
      create_uncertain: value.create_uncertain === true,
      uncertain_create_draft: value.uncertain_create_draft
        && typeof value.uncertain_create_draft === "object"
        && typeof value.uncertain_create_draft.title === "string"
        && typeof value.uncertain_create_draft.markdown === "string"
        && typeof value.uncertain_create_draft.edit_generation === "number"
        ? {
          visual_draft: readVisualDraft(value.uncertain_create_draft.visual_draft),
          title: value.uncertain_create_draft.title,
          markdown: value.uncertain_create_draft.markdown,
          edit_generation: value.uncertain_create_draft.edit_generation,
          bound_document_id: typeof value.uncertain_create_draft.bound_document_id === "string"
            ? value.uncertain_create_draft.bound_document_id
            : null,
        }
        : null,
      pending_write: value.pending_write && typeof value.pending_write === "object"
        && (value.pending_write.phase === "prepare" || value.pending_write.phase === "commit")
        && typeof value.pending_write.base_revision === "number"
        && typeof value.pending_write.base_markdown === "string"
        && typeof value.pending_write.markdown === "string"
        && typeof value.pending_write.edit_generation === "number"
        ? {
          phase: value.pending_write.phase,
          ...(value.pending_write.single_request === true ? { single_request: true as const } : {}),
          base_revision: value.pending_write.base_revision,
          prepared_revision: typeof value.pending_write.prepared_revision === "number"
            ? value.pending_write.prepared_revision
            : null,
          base_markdown: value.pending_write.base_markdown,
          markdown: value.pending_write.markdown,
          ...("title" in value.pending_write ? {title: typeof value.pending_write.title === "string" ? value.pending_write.title : ""} : {}),
          ...("base_title" in value.pending_write ? {base_title: typeof value.pending_write.base_title === "string" ? value.pending_write.base_title : ""} : {}),
          base_page_presentation_sha256: value.pending_write.base_page_presentation_sha256,
          page_presentation_sha256: value.pending_write.page_presentation_sha256,
          edit_generation: value.pending_write.edit_generation,
        }
        : null,
    };
    return draft;
  } catch {
    return null;
  }
}

type PlanDraftWrite = Pick<WorldPlanLocalDraftV2, "document_id" | "title" | "markdown" | "revision">
  & PlanPresentationFields
  & Partial<Pick<WorldPlanLocalDraftV2, "visual_draft" | "first_save" | "clean" | "pending_application_draft" | "local_draft_id" | "edit_generation" | "create_uncertain" | "uncertain_create_draft" | "pending_write">>;

function persistWorldPlanLocalDraft(
  worldId: string, scope: string, draft: PlanDraftWrite, prior?: WorldPlanLocalDraftV2 | null, select = false,
): void {
  try {
    // Reuse only a synchronous read of this slot. Null means it was empty.
    const previous = prior !== undefined ? prior : draft.document_id
      ? readDocumentDraft(worldId, scope, draft.document_id)
      : readWorldPlanLocalDraft(worldId, scope, draft.local_draft_id ?? undefined);
    const uncertainCreateDraft = Object.hasOwn(draft, "uncertain_create_draft")
      ? draft.uncertain_create_draft ?? null
      : previous?.uncertain_create_draft ?? null;
    // Prepare/commit receipts may arrive after the next keystroke. They
    // acknowledge Markdown only and must not retire a newer visual draft.
    const visual = draft.visual_draft !== undefined ? draft.visual_draft
      : previous?.document_id === draft.document_id && previous.markdown === draft.markdown
        && previous.edit_generation === draft.edit_generation ? previous.visual_draft : null;
    const next = {
      schema_version: "dmb_plan_promotion_recovery_v2",
      scope_mode: "world",
      world_id: worldId,
      local_draft_id: previous?.local_draft_id ?? null,
      edit_generation: 0,
      create_uncertain: false,
      pending_write: null,
      uncertain_create_draft: uncertainCreateDraft,
      first_save: draft.document_id === null && draft.local_draft_id === previous?.local_draft_id ? previous?.first_save : undefined,
      ...(previous?.document_id === draft.document_id && previous.markdown === draft.markdown
        ? {
          page_presentation: previous.page_presentation,
          page_presentation_sha256: previous.page_presentation_sha256,
        }
        : {}),
      ...draft,
      ...(visual ? { visual_draft: visual, clean: false } : {}),
      history_scope: scope,
    } satisfies WorldPlanLocalDraftV2;
    const value = JSON.stringify(next);
    if (next.document_id === null && next.local_draft_id) {
      const key = planDraftHistoryKey(worldId, scope, next.local_draft_id);
      try {
        sessionStorage.setItem(key, value);
        inMemoryPlanHistory.delete(key);
      } catch {
        inMemoryPlanHistory.set(key, value);
      }
    }
    const worldKey = worldPlanLocalDraftKey(worldId, scope);
    const selection = next.document_id ? `plan:${next.document_id}` : value;
    const changing = select || (!next.document_id && !previous);
    let priorSelection = changing ? localStorage.getItem(worldKey) : null;
    if (priorSelection && !priorSelection.startsWith("plan:")) {
      // Move a pre-split saved draft before replacing its only recovery copy.
      const old = parseWorldPlanLocalDraft(worldId, priorSelection);
      if (old?.document_id && old.document_id !== next.document_id && (!old.history_scope || old.history_scope === scope)) {
        const key = planDocumentDraftKey(worldKey, old.document_id);
        if (!localStorage.getItem(key)) {
          localStorage.setItem(key, JSON.stringify({ ...old, history_scope: scope }));
          priorSelection = `plan:${old.document_id}`;
        }
      }
    }
    if (next.document_id) localStorage.setItem(planDocumentDraftKey(worldKey, next.document_id), value);
    if (select || !next.document_id) localStorage.setItem(worldKey, selection);
    if (priorSelection?.startsWith("plan:") && priorSelection !== selection) {
      const id = priorSelection.slice(5);
      const key = planDocumentDraftKey(worldKey, id);
      const raw = localStorage.getItem(key);
      const old = parseWorldPlanLocalDraft(worldId, raw);
      if (old?.document_id !== id || old.history_scope !== scope || localStorage.getItem(key) !== raw) return;
      // Transfer the same quarantined creation only after the new owner was persisted.
      const transferred = old.uncertain_create_draft && JSON.stringify(old.uncertain_create_draft)
        === JSON.stringify(next.uncertain_create_draft);
      if (old.clean && !old.pending_write && !old.create_uncertain && (!old.uncertain_create_draft || transferred)) {
        localStorage.removeItem(key);
      } else if (transferred) {
        localStorage.setItem(key, JSON.stringify({ ...old, uncertain_create_draft: null }));
      }
    }
  } catch {
    // Browser-local recovery is best effort; durable Save remains server-owned.
  }
}

function assertGuidedDraftReady(draft: WorldPlanLocalDraftV2 | null) {
  if (draft && (!draft.clean || draft.pending_write)) {
    throw new Error("Open the Plan directly to resolve its retained draft before taking the tour.");
  }
}

function matchesActivePlan(snapshot: WorldOwnedPlanSnapshotV2, worldId: string, documentId: string) {
  const { record } = snapshot;
  return record.document_id === documentId && record.world_id === worldId
    && record.campaign_id === null && record.kind === "plan" && record.status === "active"
    && record.revision === snapshot.loaded_revision;
}

function verifiedCardBasis(
  worldId:string, documentId:string, revision:number, contentSha256:string,
  {work_revision_id:workRevisionId, revision_n:revisionN}:Pick<WorldOwnedPlanSnapshotV2,"work_revision_id"|"revision_n">,
): WorldPlanCardBasis {
  const basis = { status:"verified" as const, revision, contentSha256 };
  if (typeof workRevisionId !== "string" || !isCanonicalUuid(workRevisionId)
      || typeof revisionN !== "number" || !Number.isSafeInteger(revisionN) || revisionN <= 0
      || typeof contentSha256 !== "string" || !CANONICAL_SHA256_RE.test(contentSha256)) return basis;
  return {...basis, pin:{worldId, documentId, objectRevision:revision, workRevisionId, revisionN, contentSha256}};
}

function worldPlanCardBasisFromSnapshot(
  snapshot: WorldOwnedPlanSnapshotV2,
  hasPendingWrite = false,
): WorldPlanCardBasis {
  if (hasPendingWrite) return { status: "unavailable" };
  if (snapshot.record.content_status === "committed") {
    return verifiedCardBasis(snapshot.record.world_id, snapshot.record.document_id, snapshot.loaded_revision,
      snapshot.content_sha256, snapshot);
  }
  if (snapshot.record.content_status === "draft") return { status: "server-draft" };
  return { status: "unavailable" };
}

const PLAN_AUTOSAVE_DELAY_MS = 700;
const ISOLATED_PLAN_EDIT_DELAY_MS = 350;

function durableTimestamp(value: string | null | undefined): string | null {
  return value && Number.isFinite(Date.parse(value)) ? value : null;
}

function ActivatingWorldPlanCards(props:Omit<ComponentProps<typeof WorldPlanCardProjection>,'onActivateGraphNode'>) {
 const {activateNode}=useWorldPlanGraphReferenceActivation();
 return <WorldPlanCardProjection {...props} onActivateGraphNode={activateNode}/>;
}

function WorldOwnedPlanPage({ worldId, worldName, historyDraftId, draftScope, onRecover }: {
  onRecover: (entry: PlanDraftHistoryEntry | null) => void;
  worldId: string; worldName: string; historyDraftId: string | null; draftScope: string;
}) {
  const contextRailId = useId();
  const admission = useSelectedWorldAdmission();
  const auth = useHostedAuthStatus();
  const [historyOwner] = useState(() => createWorldPlanLocalDraftId(worldId));
  const historyPosition = useRef(0);
  const historyRollback = useRef<number | null>(null);
  useLayoutEffect(() => {
    const markPosition = () => window.history.replaceState({
      ...window.history.state, prepHistoryOwner: historyOwner, prepHistoryPosition: historyPosition.current,
    }, "");
    const markPush = () => {
      if (appRouteFromLocationSnapshot(getAppLocationSnapshot()) !== "plan") return;
      historyPosition.current++;
      markPosition();
    };
    markPosition();
    window.addEventListener(APP_HISTORY_ENTRY_PUSHED, markPush);
    return () => window.removeEventListener(APP_HISTORY_ENTRY_PUSHED, markPush);
  }, [historyOwner]);
 const guidance=useGuidedTour();
 const tourNavigation=useTourNavigationRegistry();
  const [localDraft] = useState(() => {
    const existing = readWorldPlanLocalDraft(worldId, draftScope, historyDraftId ?? undefined);
    const requestedDocumentId = new URLSearchParams(window.location.search).get("documentId")?.trim();
    if (requestedDocumentId && existing?.document_id !== requestedDocumentId) {
      const exact = readDocumentDraft(worldId, draftScope, requestedDocumentId);
      if (exact) return exact;
    }
    if (existing) return existing;
    if (requestedDocumentId) return null;
    const fresh: WorldPlanLocalDraftV2 = {
      schema_version: "dmb_plan_promotion_recovery_v2",
      scope_mode: "world",
      world_id: worldId,
      document_id: null,
      local_draft_id: historyDraftId ?? createWorldPlanLocalDraftId(worldId),
      title: "",
      markdown: "",
      revision: null,
    };
    persistWorldPlanLocalDraft(worldId, draftScope, fresh);
    return fresh;
  });
  const [initialDocumentId] = useState(() =>
    new URLSearchParams(window.location.search).get("documentId")?.trim() || localDraft?.document_id || null,
  );
  // A signed-in saved Plan's snapshot independently checks World ownership.
  const needsWorldContext = !initialDocumentId || auth.status !== "authenticated" || !auth.subject;
  const admittedSnapshot = useAdmittedPlanSnapshot();
  const [initialSnapshot] = useState(() => admittedSnapshot?.record.document_id === initialDocumentId
    && admittedSnapshot.record.world_id === worldId ? admittedSnapshot : null);
  const [forkRequest] = useState(() => {
    const params = new URLSearchParams(window.location.search);
    const runId = params.get("fromRun");
    const forkId = params.get("keepFork");
    if (!runId || !forkId || !/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(runId)
      || !/^fork:[0-9a-f]{32}$/.test(forkId)) return null;
    return { runId, forkId };
  });
  const initialLocalDraft = localDraft?.document_id === initialDocumentId ? localDraft : null;
  const [rejected, setRejected] = useState(false);
  const [records, setRecords] = useState<WorldPlanOption[]>([]);
  const [inventoryStatus, setInventoryStatus] = useState<"loading" | "ready" | "error">("loading");
  const inventoryRequested = useRef(false);
  const inventoryRequest = useRef<Map<string, WorldPlanOption> | null>(null);
  const loadPlanInventory = useCallback(async () => {
    inventoryRequested.current = true;
    const edits = new Map<string, WorldPlanOption>();
    inventoryRequest.current = edits;
    setInventoryStatus("loading");
    try {
      const result = await listWorldOwnedPlans(worldId);
      if (inventoryRequest.current !== edits) return false;
      if (result.world_id !== worldId) throw new Error("Saved Plans do not match the selected World.");
      const current = new Map(result.records.map(record => [record.document_id, record]));
      for (const [id, record] of edits) {
        const listed = current.get(id);
        if (!listed || listed.revision <= record.revision) current.set(id, record);
      }
      setRecords([...current.values()]);
      setInventoryStatus("ready");
      return true;
    } catch (error) {
      if (inventoryRequest.current !== edits) return false;
      setInventoryStatus("error");
      throw error;
    } finally {
      if (inventoryRequest.current === edits) inventoryRequest.current = null;
    }
  }, [worldId]);
  const retainInventoryRecord = (record: WorldPlanOption) => {
    inventoryRequest.current?.set(record.document_id, record);
    setRecords(current => current.some(item => item.document_id === record.document_id)
      ? current.map(item => item.document_id === record.document_id ? record : item)
      : [record, ...current]);
  };
  const [documentId, setDocumentId] = useState<string | null>(initialDocumentId);
  const [localDraftId, setLocalDraftId] = useState(() => initialLocalDraft?.local_draft_id ?? createWorldPlanLocalDraftId(worldId));
  const [title, setTitle] = useState(initialLocalDraft?.title ?? "");
  // Accepted visual edits already have a fidelity-validated import. Keep it
  // paired with its exact source in immutable state; every other source write
  // drops the pair, so load/recovery cannot reuse an outgoing document's parse.
  const [markdownState, setMarkdownState] = useState<{
    markdown: string;
    validated?: { editorIdentity: string; imported: ReturnType<typeof markdownToTiptapDoc> };
  }>(() => ({ markdown: initialLocalDraft?.markdown ?? "" }));
  const markdown = markdownState.markdown;
  const setMarkdown = useCallback((value: string) => setMarkdownState({ markdown: value }), []);
  const [visualDraft, setVisualDraft] = useState<VisualDraft | null>(() => initialLocalDraft?.visual_draft ?? null);
  const visualRef = useRef(visualDraft);
  const [volatileDraft, setVolatileDraft] = useState(false);
  const replaceVisualDraft = (value: VisualDraft | null) => {
    visualRef.current = value;
    setVisualDraft(value);
    setVolatileDraft(false);
  };
  const [sourceEditing, setSourceEditing] = useState(false);
  const sourceEditingRef = useRef(sourceEditing);
  sourceEditingRef.current = sourceEditing;
  const [tourPlanSave,setTourPlanSave]=useState<TourPlanSave|null>(null);
  const [savedBasis, setSavedBasis] = useState<WorldPlanCardBasis>({ status: "unavailable" });
  const savingCueSceneRef = useRef<string | null>(null);
  const [createUncertain, setCreateUncertain] = useState(initialLocalDraft?.create_uncertain ?? false);
  const [uncertainCreateDraft, setUncertainCreateDraft] = useState(localDraft?.uncertain_create_draft ?? null);
  const [serverDraft, setServerDraft] = useState<WorldOwnedPlanSnapshotV2 | null>(null);
  const recoveryConflict = serverDraft !== null;
  const [editorGeneration, setEditorGeneration] = useState(0);
  const [selectionGeneration, setSelectionGeneration] = useState(0);
  const [editor, setEditor] = useState<Editor | null>(null);
  const [choiceFormSceneId, setChoiceFormSceneId] = useState<string | null>(null);
  const [sceneNavigation, setSceneNavigation] = useState<{ identity: string; sceneId: string | null } | null>(null);
  const [documentSceneJump, setDocumentSceneJump] = useState<{ identity: string; sceneId: string; preparation?: "review" | "choice" | "source" } | null>(null);
  const [sceneNavigationNotice, setSceneNavigationNotice] = useState<{ identity: string; sceneId: string } | null>(null);
  const [selectedPlayableTarget, setSelectedPlayableTarget] = useState<SelectedWorldPlanPlayableTarget | null>(null);
  const selectedPlayableTargetRef=useRef(selectedPlayableTarget);selectedPlayableTargetRef.current=selectedPlayableTarget;
  const [selectedPlayableEditTarget, setSelectedPlayableEditTarget] = useState<SelectedWorldPlanPlayableEditTarget | null>(null);
  const [playableEditTargetGeneration, setPlayableEditTargetGeneration] = useState(0);
  const [composing, setComposing] = useState(false);
  const [layoutAvailabilityVersion, refreshLayoutAvailability] = useState(0);
  const [layout, setLayout] = useState<PlanLayout | null>(null);
  const presentation = layout?.presentation ?? null;
  const presentationRef = useRef<PagePresentation | null>(null);
  const serverPresentationRef = useRef<PagePresentation | null>(null);
  const updateLayout = (next: PlanLayout | null) => {
    presentationRef.current = next?.presentation ?? null;
    setLayout(next);
  };
  // A first save changes the action target, but keeps the editor and its undo history.
  // Loading, replacing or resetting the document already advances editorGeneration.
  const editorMount = `${worldId}:${editorGeneration}${composing ? ":layout" : ""}`;
  const editorIdentity = `${worldId}:${documentId ?? localDraftId}:${editorGeneration}${composing ? ":layout" : ""}`;
  // The untouched card is a view over an empty draft. Only an edit reaches the writer.
  const [outlineMount, setOutlineMount] = useState<string | null>(null);
  const starterMarkdown = useMemo(() => visualRef.current?.starter ?? [
    `<!-- dmb-playable-element:v2 kind=beat id=${generatePlayableElementId("beat")} beat_kind=spine -->`,
    "## Untitled parent card", "",
    `<!-- dmb-playable-element:v2 kind=scene id=${generatePlayableElementId("scene")} -->`,
    "### Untitled card", "",
  ].join("\n"), [editorMount]);
  const startsWithCard = useMemo(() => !markdown && !layout && !composing && outlineMount !== editorMount, [editorMount]);
  const starter = startsWithCard && !markdown;
  const editorMarkdown = starter ? starterMarkdown : markdown;
  const importedMarkdown = useMemo(() => {
    const accepted = markdownState.validated;
    return accepted?.editorIdentity === editorIdentity
      ? accepted.imported
      : markdownToTiptapDoc(editorMarkdown);
  }, [markdownState, editorIdentity, editorMarkdown]);
  const editorContent = useMemo(() => {
    if (layout?.verified?.markdown === markdownState.markdown) return layout.verified.doc;
    if (layout) return hydratePresentation(markdownState.markdown, layout.presentation);
    // The editor needs a valid text position even before the first keystroke or after Undo.
    if (starter) return { ...importedMarkdown.doc, content: [...(importedMarkdown.doc.content ?? []), { type: "paragraph" }] };
    if (!composing && !importedMarkdown.doc.content?.length) return blankPage;
    if (!composing) return importedMarkdown.doc;
    // The pre-layout history must already carry identities so Undo of the
    // first row can retain them if that row's Save actually committed.
    return {
      ...importedMarkdown.doc,
      content: importedMarkdown.doc.content?.map((block, index) => ({
        ...block,
        attrs: { ...block.attrs, pageBlockId: `block-${index}` },
      })),
    };
  }, [composing, layout, markdownState.markdown, importedMarkdown, starter]);
  const fidelityWarnings = useMemo(
    () => markdownFidelityWarnings(importedMarkdown.diagnostics, flattenPresentation(editorContent)),
    [importedMarkdown, editorContent],
  );
  const fidelityBlocked = fidelityWarnings.length > 0;
  const trashInventoryVersion = useWorkspaceInventoryVersion(worldId);
  useEffect(() => {
    if (inventoryRequested.current) void loadPlanInventory().catch(() => undefined);
    return () => { inventoryRequest.current = null; };
  }, [loadPlanInventory, trashInventoryVersion]);
  const [status, setStatus] = useState<LoadStatus>("loading");
  useAdventureSelection(status === "ready" ? worldId : null, documentId);
  const adventureNavigation = useWorkspacePrimaryNavigation();
  const resumeRunHref = guidance?.tracking ? undefined : adventureNavigation?.resumeRunHref;
  const [initialLoadAttempt, setInitialLoadAttempt] = useState(0);
  const [retryTarget, setRetryTarget] = useState<
    { kind: "initial" } | { kind: "document"; documentId: string; restoreHistory: boolean } | null
  >(null);
  const [saving, setSaving] = useState(false);
  const [autoSavePaused, setAutoSavePaused] = useState(false);
  const [lastSavedAt, setLastSavedAt] = useState<string | null>(null);
  const [startingPlay, setStartingPlay] = useState(false);
  const [startPlayError, setStartPlayError] = useState<string | null>(null);
  const [outlinePreview, setOutlinePreview] = useState<{ documentId: string; worldId: string; state: Parameters<typeof previewPlanOutline>[0]; titles: string[]; routes: number[][] } | null>(null);
  const planVerificationRequestRef = useRef(0);
  const tourPlanVerificationAttemptRef = useRef<string | null>(null);
  const [tourVerifiedPlan,setTourVerifiedPlan]=useState<{documentId:string;worldId:string;objectRevision:number;pin:{revisionN:number;workRevisionId:string;contentSha256:string};assetIds:string[]}|null>(null);
  const toolboxLauncherRef = useRef<HTMLButtonElement>(null);
  const [sessionStart, setSessionStart] = useState<{plan: WorldOwnedCommittedRevisionV2; direct: boolean} | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const mountedRef = useRef(false);
  const selectionEpochRef = useRef(0);
  const documentIdRef = useRef(initialDocumentId);
  const localDraftIdRef = useRef(localDraftId);
  const localPlanDraftKey = planDraftHistoryKey(worldId, draftScope, localDraftId);
  const bindComposer = useBindComposerDraft(worldId);
  const readDraft = () => documentIdRef.current
    ? readDocumentDraft(worldId, draftScope, documentIdRef.current)
    : readWorldPlanLocalDraft(worldId, draftScope);
  const readMountedBlank = () => readWorldPlanLocalDraft(worldId, draftScope, localDraftIdRef.current);
  const persistDraft = (draft: PlanDraftWrite, prior?: WorldPlanLocalDraftV2 | null, select = false) => persistWorldPlanLocalDraft(worldId, draftScope,
    draft.document_id === null ? { ...draft, local_draft_id: draft.local_draft_id ?? localDraftIdRef.current } : draft, prior, select);
  const revisionRef = useRef<number | null>(initialLocalDraft?.revision ?? null);
  const titleRef = useRef(initialLocalDraft?.title ?? "");
  const markdownRef = useRef(initialLocalDraft?.markdown ?? "");
  const serverDigestRef = useRef<string | null>(null);
  const editGenerationRef = useRef(initialLocalDraft?.edit_generation ?? 0);
  const isolatedBodyEditRef = useRef<{editor: Editor; epoch: number; generation: number} | null>(null);
  const selectionGenerationRef = useRef(0);
  const selectedPlayableEditTargetRef = useRef<SelectedWorldPlanPlayableEditTarget | null>(null);
  const playableEditTargetGenerationRef = useRef(0);
  const playableEditTargetStaleRef = useRef(false);
  selectedPlayableEditTargetRef.current = selectedPlayableEditTarget;
  const pendingWriteRef = useRef(initialLocalDraft?.pending_write ?? null);
  const authoringHoldRef = useRef<unknown>(null);
  const uncertainCreateDraftRef = useRef(localDraft?.uncertain_create_draft ?? null);
  const savingRef = useRef(false);
  const startPlayRequestRef = useRef(0);
  const statusRef = useRef(status);
  statusRef.current = status;
  const switchingDocumentRef = useRef(false);
  const serverTitleRef = useRef("");
  const serverMarkdownRef = useRef("");
  const editorRef = useRef<Editor | null>(null);
  const reviewedComposedCopies = useRef(new WeakMap<Editor, Map<string, {markdown: string; layout: PagePresentation}>>());
  const getLiveFidelityWarnings = useCallback((editorDocument?: JSONContent) => {
    const currentMarkdown = markdownRef.current;
    const currentImport = currentMarkdown === markdown
      ? importedMarkdown
      : markdownToTiptapDoc(currentMarkdown);
    return markdownFidelityWarnings(
      currentImport.diagnostics,
      composing
        ? flattenPresentation(editorDocument ?? editorRef.current?.getJSON() ?? currentImport.doc)
        : editorDocument ?? editorRef.current?.getJSON() ?? currentImport.doc,
    );
  }, [composing, importedMarkdown, markdown]);
  const workObject = useMemo(() => worldPlanWorkObject({ worldId, documentId, localDraftId }), [worldId, documentId, localDraftId]);
  const surfaceIdentity = useMemo(() => buildWorldPlanSurfaceIdentity({ worldId, documentId, localDraftId }), [worldId, documentId, localDraftId]);
  const activePublication = useMemo<SurfaceInteractionPublication | null>(() => status === "ready" ? {
    surfaceId: "plan",
    label: "World Plan",
    identity: surfaceIdentity,
    canvas: {
      canvasId: "markdown-canvas",
      workObject,
    },
    agentContext: null,
    tools: [RULES_LOOKUP_TOOL, ADVENTURE_SCENE_ENCOUNTER_TOOL, STATBLOCK_WORKBENCH_TOOL, PLAN_SOURCE_TOOL, PLAN_IMAGES_TOOL],
    projections: [RULES_LOOKUP_PROJECTION, COMBAT_PROJECTION, STATBLOCK_WORKBENCH_PROJECTION, ...PLAN_TOOLBOX_PROJECTIONS],
    projectionBindings: [],
  } : null, [status, surfaceIdentity, workObject]);
  usePublishSurfaceInteraction(activePublication);
  useRulesLookupProjection("plan", activePublication !== null);


  useEffect(() => {
    mountedRef.current = true;
    return () => { mountedRef.current = false; };
  }, []);

  const selectedViewIsCurrent = (epoch: number, expectedDocumentId: string | null) =>
    mountedRef.current
    && selectionEpochRef.current === epoch
    && documentIdRef.current === expectedDocumentId;

  const navigationIdentity = `${worldId}:${documentId ?? localDraftId}:${selectionEpochRef.current}`;
  // TipTap can still expose the previous editor while it mounts the loaded
  // document. Never adopt that editor's starter card as the saved selection.
  const editorMounts = useRef(new WeakMap<Editor, string>());
  const editorDocument = editor && editorMounts.current.get(editor) === editorMount
    ? editor.state.doc : undefined;
  const cardProjectionDocument = useMemo(() => {
    const visualDocument = editorDocument?.toJSON() ?? editorContent;
    return composing ? flattenPresentation(visualDocument) : visualDocument;
  }, [editorDocument, editorContent, composing]);
  const { structure: playableStructure, model: currentCardProjection } = useMemo(
    () => projectWorldPlanDocument({
      document: cardProjectionDocument,
      markdown: editorMarkdown,
      sourceWarnings: fidelityWarnings,
    }),
    [cardProjectionDocument, editorMarkdown, fidelityWarnings],
  );
  const navigationNodes = useMemo(() => currentCardProjection.status === "ready"
    ? flattenNodes(currentCardProjection.roots).map(node => {
      const title = cardDisplayName(node.kind, node.title);
      return title === node.title ? node : { ...node, title };
    }) : [], [currentCardProjection]);
  const navigationScenes = useMemo(() => navigationNodes.filter(node => node.kind === "scene"), [navigationNodes]);
  const sceneEntries = useMemo(() => planSceneEntries(navigationScenes, navigationNodes), [navigationScenes, navigationNodes]);
  const cardsViewActive = status === "ready" && !sourceEditing && !composing
    && currentCardProjection.status === "ready" && navigationScenes.length > 0;
  const editorIdentityRef = useRef(editorIdentity);
  editorIdentityRef.current = editorIdentity;
  const isCurrentEditTarget = useMemo(() => {
    const epoch = selectionEpochRef.current;
    return (allowDuringSave = false) => mountedRef.current
      && !switchingDocumentRef.current
      && selectionEpochRef.current === epoch
      && documentIdRef.current === documentId
      && localDraftIdRef.current === localDraftId
      && editorIdentityRef.current === editorIdentity
      && statusRef.current === "ready"
      && (allowDuringSave || !savingRef.current);
  }, [documentId, localDraftId, editorIdentity]);
  const setCurrentEditor = (next: Editor | null) => {
    if (next && !editorMounts.current.has(next)) editorMounts.current.set(next, editorMount);
    editorRef.current = next;
    setEditor(next);
  };

  useLayoutEffect(() => {
    if (!editor) return;
    const onSelectionUpdate = () => {
      selectionGenerationRef.current += 1;
      setSelectionGeneration(selectionGenerationRef.current);
    };
    editor.on("selectionUpdate", onSelectionUpdate);
    return () => { editor.off("selectionUpdate", onSelectionUpdate); };
  }, [editor]);
  useEffect(() => {
    if (!SHOW_PLAN_INLINE_TOOLBAR || !composing || !editor || editor.isDestroyed) return;
    const dom = editor.view.dom;
    const refresh = () => refreshLayoutAvailability(version => version + 1);
    dom.addEventListener(LAYOUT_EDITABILITY_EVENT, refresh);
    editor.on("transaction", refresh);
    return () => {
      dom.removeEventListener(LAYOUT_EDITABILITY_EVENT, refresh);
      editor.off("transaction", refresh);
    };
  }, [composing, editor]);

  const worldEditStateGetterRef = useRef<(applicationId?:string, composedMode?:boolean) => WorldPlanEditEditorState>(() => ({
    editor: null,
    documentId: null,
    worldId,
    baseRevision: null,
    baseContentSha256: null,
    sourceMarkdown: "",
    draftGeneration: 0,
    selectionGeneration: 0,
    playableTarget: null,
    playableTargetGeneration: 0,
    playableTargetStale: false,
    canEdit: false,
  }));
  worldEditStateGetterRef.current = (applicationId, composedMode = false) => ({
    editor: editorRef.current,
    documentId: documentIdRef.current,
    worldId,
    baseRevision: revisionRef.current,
    baseContentSha256: serverDigestRef.current,
    sourceMarkdown: markdownRef.current,
    draftGeneration: editGenerationRef.current,
    selectionGeneration: selectionGenerationRef.current,
    playableTarget: selectedPlayableEditTargetRef.current?.target ?? null,
    playableTargetGeneration: playableEditTargetGenerationRef.current,
    playableTargetStale: playableEditTargetStaleRef.current,
    currentSceneTarget: selectedPlayableTargetRef.current?.target.kind === "scene" ? selectedPlayableTargetRef.current.target : null,
    currentSceneTargetStale: selectedPlayableTargetRef.current!==null&&selectedPlayableTargetStale,
    currentSceneTargetLabel: cardTargetLabel(selectedPlayableTargetRef.current?.target ?? null),
    playableTargetLabel: cardTargetLabel(selectedPlayableEditTargetRef.current?.target ?? null),
    composedAuthoring: composing && serverPresentationRef.current && presentationRef.current
      ? {saved: serverPresentationRef.current, draft: presentationRef.current} : undefined,
    canEdit: Boolean(
      !visualRef.current && !sourceEditingRef.current
      && (activeAuthoringViewRef.current === null || activeAuthoringViewRef.current === planViewEpochRef.current)
      && composing === composedMode
      && documentIdRef.current
      && serverDigestRef.current
      && isCurrentEditTarget()
      && !savingRef.current
      && !createUncertain
      && !recoveryConflict
      && pendingWriteRef.current === null
      && (authoringHoldRef.current === null || (applicationId !== undefined
        && typeof authoringHoldRef.current === 'object' && authoringHoldRef.current !== null
        && 'application_id' in authoringHoldRef.current && authoringHoldRef.current.application_id === applicationId))
      && getLiveFidelityWarnings(editorRef.current?.getJSON()).length === 0
    ),
  });
  // A view/Scene change may arrive while a saved application is being prepared.
  const planViewEpochRef = useRef(0);
  const activeAuthoringViewRef = useRef<number | null>(null);
  const preparedAuthoringViews = useRef(new WeakMap<object, number>());
  const authoringMoveCaptureRef=useRef<NonNullable<WorldPlanEditBridge['captureAuthoringAt']>>(async()=>{throw new Error('Plan placement owner unavailable');});
  const authoringSaveRef=useRef<NonNullable<WorldPlanEditBridge['saveAuthoring']>>(async()=>{throw new Error('Plan Save owner unavailable');});
  const authoringReconcileRef=useRef<NonNullable<WorldPlanEditBridge['reconcileAuthoring']>>(async()=>{throw new Error('Plan recovery owner unavailable');});
  const authoringAckRef=useRef<(application:PlanReviewApplication, isRecoveryCurrent?:()=>boolean)=>Promise<void>>(async()=>{throw new Error('Plan Save receipt owner unavailable');});
  const worldPlanEditBridge = useMemo<WorldPlanEditBridge>(() => ({
    canCaptureAuthoring: () => {
      const composed = worldEditStateGetterRef.current(undefined, true);
      const state = composed.composedAuthoring ? composed : worldEditStateGetterRef.current();
      return state.canEdit && !!state.editor && !state.editor.isDestroyed;
    },
    freezeComposedAuthoring: async () => {
      const current = worldEditStateGetterRef.current(undefined, true);
      return current.composedAuthoring
        ? freezeComposedPlanAuthoring(current, () => worldEditStateGetterRef.current(undefined, true))
        : null;
    },
    inspectComposedAuthoring: (capture, applicationId) => inspectComposedAuthoringTarget(
      capture, worldEditStateGetterRef.current(applicationId, true),
    ),
    captureAuthoring: (identity,applicationId) => captureWorldPlanAuthoringTarget(
      worldEditStateGetterRef.current(applicationId), () => worldEditStateGetterRef.current(applicationId), identity,
    ),
    sealAuthoring:sealWorldPlanAuthoringTarget,
    capturePlacementCatalog:(target,capture)=>capturePlanPlacementCatalog(target.editor,capture,true),
    captureAuthoringAt:(...args)=>authoringMoveCaptureRef.current(...args),
    restoreAuthoring:(capture,identity)=>restorePlanAuthoringTarget(capture,
      worldEditStateGetterRef.current(undefined, capture.schema === 'dmb_plan_authoring_slot_boundary_capture_v1'),
      ()=>worldEditStateGetterRef.current(undefined, capture.schema === 'dmb_plan_authoring_slot_boundary_capture_v1'),identity),
    prepareAuthoring:async (target,markdown,action,expected,binding)=>{
      const viewEpoch = planViewEpochRef.current;
      const prepared = await preparePlanAuthoringApplication(
        target,markdown,action,()=>worldEditStateGetterRef.current(undefined, Boolean(target.slotCapture)),expected,binding);
      if (viewEpoch !== planViewEpochRef.current) throw new Error('The Plan view changed while preparing this suggestion.');
      preparedAuthoringViews.current.set(prepared, viewEpoch);
      return prepared;
    },
    saveAuthoring:(...args)=>authoringSaveRef.current(...args),
    acknowledgeAuthoring:application=>authoringAckRef.current(application),
    reconcileAuthoring:(...args)=>authoringReconcileRef.current(...args),
    authoringTitle:()=>adventureTitle(titleRef.current),
    matchesAuthoringAfter:async application=>mountedRef.current&&worldEditStateGetterRef.current().editor!==null
      &&statusRef.current==='ready'&&!switchingDocumentRef.current
      &&application.capture.world_id===worldId&&application.capture.document_id===documentIdRef.current
      &&JSON.stringify(editorRef.current?.getJSON())===application.after_editor_json
      &&markdownRef.current===application.after_markdown&&adventureTitle(titleRef.current)===application.after_title
      &&(!application.after_page_presentation_sha256
        || presentationFingerprint(presentationRef.current) === application.after_page_presentation_sha256),
    preview: previewWorldPlanEditProposal,
    capture: () => captureWorldPlanEditTarget(
      worldEditStateGetterRef.current(),
      () => worldEditStateGetterRef.current(),
    ),
    restoreSelection: (anchor, draftSha256, selectedTextSha256, expectedBasis, isOriginCurrent) =>
      restoreWorldPlanSelection(anchor, draftSha256, selectedTextSha256, expectedBasis,
        isOriginCurrent, () => worldEditStateGetterRef.current()),
    apply: (captured, admitted, expectedAgentBinding, getAgentBinding) => applyWorldPlanEditProposal({
      captured,
      admitted,
      getCurrent: () => worldEditStateGetterRef.current(),
      expectedAgentBinding,
      getAgentBinding,
    }),
  }), []);

  const [sceneCueTarget, setSceneCueTarget] = useState<{
    kind: "roll-table" | "statblock" | "world-reference"; editor: Editor; state: Editor["state"]; generation: number; selectionGeneration: number; viewEpoch: number;
  } | null>(null);
  const structureProtectionRef = useRef(false);
  structureProtectionRef.current = !!visualDraft || sourceEditing || createUncertain || recoveryConflict || pendingWriteRef.current !== null || saving || fidelityBlocked;
  const closeSceneCueInsert = () => {
    setSceneCueTarget(null);
    if (editorRef.current && editorRef.current === sceneCueTarget?.editor && isCurrentEditTarget()) {
      editorRef.current.view.focus();
    }
  };
  const completeSceneCueInsert = (insert: (active: Editor, basis: Editor["state"]) => void) => {
    const active = editorRef.current;
    if (!active || !sceneCueTarget || active !== sceneCueTarget.editor || !isCurrentEditTarget()
      || structureProtectionRef.current || authoringHoldRef.current !== null
      || sceneCueTarget.viewEpoch !== planViewEpochRef.current || sceneCueTarget.generation !== editGenerationRef.current
      || sceneCueTarget.selectionGeneration !== selectionGenerationRef.current) {
      throw new Error("The Plan or cursor changed. Choose the scene insert action again.");
    }
    const issues = getLiveFidelityWarnings(active.getJSON());
    if (issues.length) throw new Error(markdownFidelityWarningText(issues));
    insert(active, sceneCueTarget.state);
    closeSceneCueInsert();
  };
  const toolbarModel = useMemo<MarkdownEditorToolbarModel | null>(() => {
    if (!SHOW_PLAN_INLINE_TOOLBAR || status !== "ready") return null;
    const action = (id: string, label: string, invoke: (active: Editor) => void, disabled = false) => ({
      id,
      label,
      onClick: () => {
        const active = editorRef.current;
        if (!active || sourceEditingRef.current || !isCurrentEditTarget() || disabled) return;
        const fidelityIssues = getLiveFidelityWarnings(active.getJSON());
        if (fidelityIssues.length) {
          setError(markdownFidelityWarningText(fidelityIssues));
          return;
        }
        invoke(active);
      },
      disabled: sourceEditing || !editor || status !== "ready" || saving || fidelityBlocked || disabled,
    });
    const structureState = editor?.state;
    const structureDraftGeneration = editGenerationRef.current;
    const structureSelectionGeneration = selectionGenerationRef.current;
    const structureActions = planStructureActions(editor, true);
    const sceneCueReady = canInsertAfterSceneCue(editor);
    const structureProtected = !!visualDraft || saving || createUncertain || recoveryConflict || pendingWriteRef.current !== null;
    const indexed = editor ? indexPlayableStructureV2(editor.getJSON()) : null;
    const titles = new Map<string, string>();
    if (indexed?.status === "ready" && indexed.index.options.length) {
      editor?.state.doc.descendants(node => {
        const id = node.attrs.playableElementId;
        if (typeof id === "string") titles.set(id, node.textContent.trim());
      });
    }
    const destinations = indexed?.status === "ready"
      ? indexed.index.elements.filter(element => element.kind === "scene" || element.kind === "beat") : [];
    const destinationPanel = indexed?.status === "ready" && indexed.index.options.length ? (
      <details>
        <summary>Option destinations</summary>
        {indexed.index.options.map(option => (
          <details key={option.optionId}>
            <summary>{titles.get(option.choiceId) || "Choice"} · {titles.get(option.optionId) || "Option"}</summary>
            {destinations.map(target => (
              <label key={target.id} style={{ display: "block" }}>
                <input type="checkbox" checked={option.activates.includes(target.id)}
                  disabled={sourceEditing || status !== "ready" || structureProtected || fidelityBlocked
                    || !editor?.isEditable || option.suppresses.includes(target.id)}
                  onChange={event => {
                    const active = editorRef.current;
                    if (!active || active !== editor || !isCurrentEditTarget() || structureProtectionRef.current
                      || structureDraftGeneration !== editGenerationRef.current || sourceEditingRef.current) return;
                    try {
                      const next = event.currentTarget.checked ? [...option.activates, target.id]
                        : option.activates.filter(id => id !== target.id);
                      withPlanStructureEditing(active, () => setPlanOptionDestinations(active, option.optionId, next));
                      setError(null);
                    } catch (cause) {
                      setError(cause instanceof Error ? cause.message : "Could not change the option destination.");
                    }
                  }} />
                {titles.get(target.id) || "Untitled"} ({target.kind})
                {option.suppresses.includes(target.id) ? " · suppressed" : ""}
              </label>
            ))}
          </details>
        ))}
      </details>
    ) : null;
    const cueAction = (kind: "roll-table" | "statblock" | "world-reference", label: string) => ({
      ...action(`world-plan-insert-${kind}`, label, active => {
        if (structureProtectionRef.current || authoringHoldRef.current !== null) return;
        setSceneCueTarget({ kind, editor: active, state: active.state, generation: editGenerationRef.current,
          selectionGeneration: selectionGenerationRef.current, viewEpoch: planViewEpochRef.current });
      }, structureProtected || !sceneCueReady),
      disabledReason: !sceneCueReady ? "Place the cursor in a scene paragraph." : undefined,
    });
    return {
      sections: [
        {
          id: "world-plan-source",
          title: "Source editing",
          defaultOpen: true,
          actions: [{
            id: "world-plan-edit-source",
            label: sourceEditing ? "Return to editor" : "Edit Markdown source",
            disabled: status !== "ready" || composing || cardsViewActive || !!visualDraft,
            onClick: () => {
              if (status !== "ready" || composing || cardsViewActive || visualRef.current) return;
              setSourceEditing(!sourceEditing);
              if (!sourceEditing) setEditorGeneration(value => value + 1);
            },
          }],
        },
        {
          id: "world-plan-structure",
          title: "Playable structure",
          defaultOpen: true,
          panel: <div><p>Parent cards contain cards. Put the cursor in an ordinary heading to make it playable without rewriting its text.</p>{structureActions.filter(item => item.disabledReason).map(item => <p key={`${item.kind}:${item.operation}`}>{item.label}: {item.disabledReason}</p>)}{destinationPanel}</div>,
          actions: structureActions.map(item => ({
            ...action(item.operation==='insert-before' ? 'world-plan-insert-scene-before' : `world-plan-add-${item.kind}`, item.label, active => {
              if (!structureState || structureProtectionRef.current || !active.isEditable || active.isDestroyed) return;
              try {
                if (structureDraftGeneration !== editGenerationRef.current || structureSelectionGeneration !== selectionGenerationRef.current) throw new Error("The Plan or cursor changed. Choose the structure action again.");
                withPlanStructureEditing(active, () => {
                  if (item.operation === 'promote') promotePlanHeading(active, item.kind, structureState);
                  else insertPlanStructure(active, item.kind, structureState, item.operation === 'insert-before' ? 'before-scene' : 'default');
                });
                setError(null);
              }
              catch (cause) { setError(cause instanceof Error ? cause.message : "Could not add playable structure."); }
            }, structureProtected || Boolean(item.disabledReason)),
            disabledReason: item.disabledReason ?? undefined,
          })),
        },
        {
          id: "world-plan-format",
          title: "Text",
          defaultOpen: true,
          actions: [
            action("world-plan-bold", "Bold", (active) => { active.chain().focus().toggleBold().run(); }),
            action("world-plan-italic", "Italic", (active) => { active.chain().focus().toggleItalic().run(); }),
            action("world-plan-heading", "Heading", (active) => { active.chain().focus().toggleHeading({ level: 2 }).run(); }),
          ],
        },
        {
          id: "world-plan-blocks",
          title: "Insert blocks",
          defaultOpen: true,
          actions: [
            cueAction("roll-table", "Insert roll table"),
            cueAction("statblock", "Insert saved statblock"),
            cueAction("world-reference", "Insert World reference"),
            ...CALLOUT_KINDS.map(kind => action(
              `world-plan-insert-${kind}`,
              defaultCalloutLabel(kind),
              active => { active.chain().focus().insertCallout({ kind }).run(); },
            )),
          ],
        },
      ],
    };
  }, [editor, fidelityBlocked, getLiveFidelityWarnings, isCurrentEditTarget, saving, status, markdown, title, selectionGeneration, createUncertain, recoveryConflict, sourceEditing, cardsViewActive, composing, visualDraft]);

  const adoptPlan = (snapshot: WorldOwnedPlanSnapshotV2, draft: WorldPlanLocalDraftV2 | null) => {
    const id = snapshot.record.document_id;
    const recoverLocal = draft?.document_id === id && (!draft.clean || Boolean(draft.pending_write));
    const recovery = (documentIdRef.current === null ? readMountedBlank()?.uncertain_create_draft : null)
      ?? draft?.uncertain_create_draft ?? uncertainCreateDraftRef.current;
    authoringHoldRef.current = readPlanApplicationHold(worldId, id);
    setLastSavedAt(snapshot.record.content_status === "committed" || snapshot.record.content_status === "draft"
      ? durableTimestamp(snapshot.record.updated_at)
      : null);
    const nextTitle = recoverLocal ? draft.title : snapshot.record.title;
    const savedLayout = checkedPlanLayout(snapshot.markdown, snapshot);
    const savedPresentation = savedLayout?.presentation ?? null;
    // A final scene separator can leave one extra LF locally after the writer removed it.
    // Only reconcile against the same committed revision outside any recovery operation.
    const savedWithExtraSeparator = recoverLocal && !draft.visual_draft && snapshot.record.content_status === "committed"
      && markdown === draft.markdown && !fidelityBlocked && navigationScenes.length > 0
      && draft.revision === snapshot.loaded_revision && nextTitle === snapshot.record.title
      && !draft.pending_write && !draft.uncertain_create_draft && !draft.create_uncertain
      && !authoringHoldRef.current && !savedPresentation && !draft.page_presentation
      && !draft.page_presentation_sha256 && snapshot.markdown.endsWith("\n")
      && draft.markdown.length === snapshot.markdown.length + 1
      && !snapshot.markdown.endsWith("\n\n") && !snapshot.markdown.includes("\r")
      && draft.markdown === snapshot.markdown + "\n";
    const nextMarkdown = recoverLocal && !savedWithExtraSeparator ? draft.markdown : snapshot.markdown;
    const localLayout = recoverLocal
      ? checkedPlanLayout(nextMarkdown, draft)
        ?? (nextMarkdown === snapshot.markdown ? savedLayout : null)
      : savedLayout;
    const localPresentation = localLayout?.presentation ?? null;
    const matchesSavedContent = !draft?.visual_draft && (snapshot.record.content_status === "committed"
      || (snapshot.record.content_status === "draft" && !snapshot.markdown && !draft?.pending_write
        && draft?.revision != null && draft.revision + 1 === snapshot.loaded_revision))
      && nextTitle === snapshot.record.title
      && nextMarkdown === snapshot.markdown
      && (draft?.page_presentation_sha256 ?? null) === presentationFingerprint(savedPresentation);
    const revisionChangedUnderDraft = recoverLocal
      && draft.revision !== snapshot.loaded_revision
      && !draft.pending_write
      && !matchesSavedContent;
    serverPresentationRef.current = savedPresentation;
    updateLayout(localLayout);
    replaceVisualDraft(recoverLocal ? draft.visual_draft ?? null : null);
    setComposing(Boolean(localPresentation || savedPresentation || (recoverLocal && draft.visual_draft?.composing)));
    documentIdRef.current = id;
    revisionRef.current = snapshot.loaded_revision;
    titleRef.current = nextTitle;
    markdownRef.current = nextMarkdown;
    serverTitleRef.current = snapshot.record.title;
    serverMarkdownRef.current = snapshot.markdown;
    serverDigestRef.current = snapshot.content_sha256;
    setSavedBasis(worldPlanCardBasisFromSnapshot(snapshot, recoverLocal && Boolean(draft.pending_write)));
    pendingWriteRef.current = recoverLocal ? draft.pending_write ?? null : null;
    editGenerationRef.current = draft?.edit_generation ?? 0;
    uncertainCreateDraftRef.current = recovery;
    setUncertainCreateDraft(recovery);
    setDocumentId(id);
    setCreateUncertain(false);
    setServerDraft(null);
    if (localPresentation || savedPresentation) setSourceEditing(false);
    // Retiring an application releases the hold, not permission to autosave
    // its local after-copy. An explicit Save or another edit replaces it.
    const pendingDraft = Boolean(recoverLocal && !matchesSavedContent
      && (draft.pending_application_draft || authoringHoldRef.current));
    setAutoSavePaused(pendingWriteRef.current !== null || authoringHoldRef.current !== null || pendingDraft);
    setTitle(nextTitle);
    setMarkdown(nextMarkdown);
    setEditorGeneration((value) => value + 1);
    if (revisionChangedUnderDraft) {
      setServerDraft(snapshot);
      setError("The saved Plan changed since this local draft. Your draft is preserved; choose which version to keep before saving.");
    }
    persistDraft({
      document_id: id,
      title: nextTitle,
      markdown: nextMarkdown,
      page_presentation: localPresentation,
      page_presentation_sha256: presentationFingerprint(localPresentation),
      revision: revisionChangedUnderDraft ? draft.revision : snapshot.loaded_revision,
      edit_generation: editGenerationRef.current,
      pending_write: pendingWriteRef.current,
      clean: !recoverLocal || matchesSavedContent,
      pending_application_draft: pendingDraft,
      uncertain_create_draft: recovery,
      create_uncertain: false,
    }, draft, true);
  };

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;
    const destination=initialDocumentId?tourNavigation?.claimDestination('plan',worldId,initialDocumentId):null;
    const assertDestinationCurrent=()=>{if(destination&&!destination.isCurrent())throw new Error("Guided navigation canceled. Choose a Plan explicitly or retry to open it normally.");};
    void (async () => {
      try {
        const contextRead = needsWorldContext ? getManagedWorldPlanContext(worldId, controller.signal) : null;
        const snapshotRead = initialDocumentId
          ? initialLoadAttempt === 0 && initialSnapshot
            ? Promise.resolve(initialSnapshot)
            : getWorldOwnedPlanSnapshot(initialDocumentId, controller.signal)
          : null;
        if (contextRead) {
          // Preserve context error precedence if the parallel snapshot fails first.
          void snapshotRead?.catch(() => undefined);
          const context = await contextRead;
          if (context.schema_version !== "dmb_managed_world_plan_context_v2"
            || context.scope_mode !== "world" || context.world_id !== worldId
            || context.campaign_id !== null || context.session !== null) {
            throw new Error("Managed Plan context does not match the selected World.");
          }
        }
        if (cancelled) return;
        if (initialDocumentId && snapshotRead) {
          const snapshot = await snapshotRead;
          if (cancelled) return;
          if (!matchesActivePlan(snapshot, worldId, initialDocumentId)) {
            throw new RejectedAdventure();
          }
          assertDestinationCurrent();
          const requestedPin=destination?.pin;
          if(requestedPin)await verifyGuidedPlanSelection(snapshot,requestedPin);
          if (cancelled) return;
          assertDestinationCurrent();
          const targetDraft = readDocumentDraft(worldId, draftScope, initialDocumentId) ?? initialLocalDraft;
          if (requestedPin) assertGuidedDraftReady(targetDraft);
          destination?.complete();
          adoptPlan(snapshot, targetDraft);
          if (!new URLSearchParams(window.location.search).has("documentId")) {
            const url = new URL(window.location.href);
            url.searchParams.set("world", worldId);
            url.searchParams.set("documentId", initialDocumentId);
            window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}`);
          }
        }
        else if (localDraft?.document_id === null) {
          documentIdRef.current = null;
          revisionRef.current = null;
          serverDigestRef.current = null;
          setSavedBasis({ status: "unavailable" });
          const draftLayout = checkedPlanLayout(localDraft.markdown, localDraft);
          updateLayout(draftLayout);
          setComposing(Boolean(draftLayout || localDraft.visual_draft?.composing));
          persistDraft(localDraft, localDraft, true);
          if (localDraft.visual_draft) {
            setVolatileDraft(!rememberVisualDraftEntry(worldId, draftScope, localDraftIdRef.current));
          }
        }
        if (!cancelled) {
          setRetryTarget(null);
          setStatus("ready");
        }
      } catch (reason) {
        controller.abort();
        if (!cancelled) {
          setError(reason instanceof Error ? reason.message : "World Plan could not be loaded.");
          setRetryTarget({ kind: "initial" });
          setRejected(reason instanceof RejectedAdventure);
          setStatus("error");
        }
      }
    })();
    return () => { cancelled = true; controller.abort(); };
  }, [initialDocumentId, initialLoadAttempt, initialSnapshot, localDraft, needsWorldContext, worldId]);

  useEffect(() => {
    if (status !== "ready" || !documentId || recoveryConflict || createUncertain) return;
    // adoptPlan reads the hold after admission. Recheck live ownership only
    // for a recovery candidate and at the write boundary.
    const hold = authoringHoldRef.current;
    if (!hold || typeof hold !== "object"
      || !("action_id" in hold) || typeof hold.action_id !== "string"
      || !("application_id" in hold) || typeof hold.application_id !== "string") return;
    const { action_id: actionId, application_id: applicationId } = hold;
    const epoch = selectionEpochRef.current;
    let cancelled = false;
    const holdIsCurrent = () => {
      const current = readPlanApplicationHold(worldId, documentId);
      return !cancelled && selectedViewIsCurrent(epoch, documentId)
        && !savingRef.current && pendingWriteRef.current === null
        && !!current && typeof current === "object"
        && "action_id" in current && current.action_id === actionId
        && "application_id" in current && current.application_id === applicationId;
    };
    const recoveryIsCurrent = () => holdIsCurrent()
        && markdownRef.current === serverMarkdownRef.current
        && titleRef.current === serverTitleRef.current
        && presentationFingerprint(presentationRef.current) === presentationFingerprint(serverPresentationRef.current);
    if (!holdIsCurrent()) return;
    void (async () => {
      const receipt = await readPlanAuthoringReview(worldId, actionId);
      const application = receipt.review?.applications.find(item => item.application_id === applicationId);
      if (receipt.action_id !== actionId || receipt.world_id !== worldId
        || !application || !holdIsCurrent()) return;
      if (application.outcome === "superseded" || application.outcome === "not_applied") {
        await authoringReconcileRef.current(actionId, applicationId);
      } else if (application.outcome === "saved" && recoveryIsCurrent()) {
        await authoringAckRef.current(application, recoveryIsCurrent);
      }
    })().catch(() => {
      // Preserve the hold unless readback can verify its exact Save.
    });
    return () => { cancelled = true; };
  }, [status, documentId, recoveryConflict, createUncertain, worldId]);

  const protectLayoutRecovery = () => {
    if (visualRef.current && volatileDraft) {
      setError("This draft is only in this tab. Keep it open and copy your text before leaving.");
      return true;
    }
    if (visualRef.current && !pendingWriteRef.current && !recoveryConflict && !authoringHoldRef.current) return false;
    if (!documentIdRef.current || !composing) return false;
    const layoutPending = pendingWriteRef.current?.page_presentation_sha256 != null;
    const layoutChanged = presentationFingerprint(presentationRef.current) !== presentationFingerprint(serverPresentationRef.current);
    const sourceChanged = (presentationRef.current || serverPresentationRef.current)
      && (markdownRef.current !== serverMarkdownRef.current || titleRef.current !== serverTitleRef.current);
    if (!layoutPending && !layoutChanged && !sourceChanged) return false;
    setError("Save or resolve this Plan’s layout draft before opening another Plan.");
    return true;
  };

  const hasUnsavedPlan = () => Boolean(documentIdRef.current && (
    titleRef.current !== serverTitleRef.current || markdownRef.current !== serverMarkdownRef.current
    || presentationFingerprint(presentationRef.current) !== presentationFingerprint(serverPresentationRef.current)
  ));

  const [refreshNotice, setRefreshNotice] = useState<string | null>(null);
  const pendingRefresh = useRef<string | null>(null);
  const receiptTarget = status === "ready" ? documentId
    : retryTarget?.kind === "document" ? retryTarget.documentId : initialDocumentId;
  useLayoutEffect(() => {
    if (!receiptTarget) return;
    setRefreshNotice(null);
    if (pendingRefresh.current !== receiptTarget) pendingRefresh.current = null;
    if (status !== "ready") {
      return watchDocumentReceipts(worldId, receiptTarget, () => { pendingRefresh.current = receiptTarget; });
    }

    if (!documentId) return;
    let current = true;
    let latest = 0;
    const refresh = () => {
      const request = ++latest;
      const epoch = selectionEpochRef.current;
      const generation = editGenerationRef.current;
      const revision = revisionRef.current;
      const active = () => current && request === latest && selectedViewIsCurrent(epoch, documentId)
        && statusRef.current === "ready" && !switchingDocumentRef.current;
      void getWorldOwnedPlanSnapshot(documentId).then(snapshot => {
        if (!active() || !matchesActivePlan(snapshot, worldId, documentId)) return;
        setRefreshNotice(null);
        if (snapshot.loaded_revision <= (revisionRef.current ?? 0)) return;
        const draft = readDocumentDraft(worldId, draftScope, documentId);
        if (revision !== revisionRef.current || generation !== editGenerationRef.current
            || structureProtectionRef.current || savingRef.current || pendingWriteRef.current
            || visualRef.current || authoringHoldRef.current || readPlanApplicationHold(worldId, documentId)
            || hasUnsavedPlan() || (draft && (!draft.clean || draft.pending_write))
            || snapshot.record.content_status !== "committed") {
          setRefreshNotice("A newer Adventure is available. Your draft is still here.");
          return;
        }
        adoptPlan(snapshot, draft);
        retainInventoryRecord(snapshot.record);
      }).catch(() => {
        if (active()) setRefreshNotice("Could not refresh the Adventure. Reopen it to check the saved changes.");
      });
    };
    const unsubscribe = watchDocumentReceipts(worldId, documentId, refresh);
    if (pendingRefresh.current === documentId) {
      pendingRefresh.current = null;
      refresh();
    }
    return () => { current = false; unsubscribe(); };
  }, [worldId, documentId, draftScope, status, receiptTarget]);

  const protectPlanRecovery = () => {
    if (protectLayoutRecovery()) return true;
    if (!documentIdRef.current && readMountedBlank()?.first_save) {
      setError("Retry this Plan’s first save before opening another Plan. Your draft is still here.");
      return true;
    }
    if (!documentIdRef.current || (!pendingWriteRef.current && !recoveryConflict && !authoringHoldRef.current && (!hasUnsavedPlan() || visualRef.current))) return false;
    setError("Save or resolve this Plan’s draft before opening another Plan.");
    return true;
  };

  const openPlan = async (nextDocumentId: string, allowRetry = false, isCurrent:()=>boolean = ()=>true, expectedPin?:import('../guidedTour/protocol').TargetPin, restoreHistory = false) => {
    if(!isCurrent())return;
    if(!expectedPin)tourNavigation?.discardDestination('plan');
    if (savingRef.current || (statusRef.current !== "ready" && !allowRetry) || protectPlanRecovery()) return;
    const epoch = ++selectionEpochRef.current;
    const priorDocumentId = documentIdRef.current;
    const priorSavedBasis = savedBasis;
    startPlayRequestRef.current += 1;
    setSessionStart(null);
    setStartingPlay(false);
    setStartPlayError(null);
    // Close the outgoing edit lease before React paints the loading state.
    switchingDocumentRef.current = true;
    setSavedBasis({ status: "unavailable" });
    setLastSavedAt(null);
    editorRef.current?.setEditable(false);
    editorIdentityRef.current = `${worldId}:${nextDocumentId}:${editorGeneration + 1}`;
    editorRef.current = null;
    setEditor(null);
    setStatus("loading");
    setRetryTarget({ kind: "document", documentId: nextDocumentId, restoreHistory });
    setError(null);
    try {
      const snapshot = await getWorldOwnedPlanSnapshot(nextDocumentId);
      if (!matchesActivePlan(snapshot, worldId, nextDocumentId)) {
        throw new RejectedAdventure();
      }
      if (!selectedViewIsCurrent(epoch, priorDocumentId)) return;
      if(expectedPin&&isCurrent())await verifyGuidedPlanSelection(snapshot,expectedPin);
      if (!selectedViewIsCurrent(epoch, priorDocumentId)) return;
      if(!isCurrent()){
        switchingDocumentRef.current=false;setSavedBasis(priorSavedBasis);setStatus('ready');setEditorGeneration(value=>value+1);
        setError('Guided selection canceled. Your current Plan and draft are retained.');return;
      }
      const targetDraft = readDocumentDraft(worldId, draftScope, nextDocumentId);
      if (expectedPin) assertGuidedDraftReady(targetDraft);
      adoptPlan(snapshot, targetDraft);
      const url = new URL(window.location.href);
      url.searchParams.set("world", worldId);
      url.searchParams.set("documentId", nextDocumentId);
      url.searchParams.delete("view");
      url.searchParams.delete("card");
      url.searchParams.delete("fromRun");
      url.searchParams.delete("keepFork");
      if (!restoreHistory) pushAppHistoryEntry(`${url.pathname}${url.search}`);
      setMessage(null);
      switchingDocumentRef.current = false;
      setRetryTarget(null);
      setStatus("ready");
    } catch (reason) {
      if (!selectedViewIsCurrent(epoch, priorDocumentId)) return;
      setError(expectedPin&&!isCurrent()?"Guided selection canceled. Your current Plan and draft were retained.":reason instanceof Error ? reason.message : "Plan could not be opened.");
      if(expectedPin){switchingDocumentRef.current=false;setSavedBasis(priorSavedBasis);setStatus('ready');setEditorGeneration(value=>value+1);} else {
        setRejected(reason instanceof RejectedAdventure);
        setStatus("error");
      }
    }
  };

  const retryPlanLoad = () => {
    if (statusRef.current !== "error" || !retryTarget) return;
    if (retryTarget.kind === "document") {
      void openPlan(retryTarget.documentId, true, undefined, undefined, retryTarget.restoreHistory);
      return;
    }
    tourNavigation?.discardDestination('plan');
    setStatus("loading");
    setError(null);
    setInitialLoadAttempt((attempt) => attempt + 1);
  };

  useLayoutEffect(() => {
    const restoreAdmittedPlan = (event: PopStateEvent) => {
      const location = window.location.pathname + window.location.search;
      const selection = requestedWorldSelection(location);
      const exactDocumentId = selection.documentId;
      const sameWorld = !selection.explicit || selection.worldId === worldId;
      const prep = appRouteFromLocationSnapshot(location) === "plan";
      const position = event.state?.prepHistoryOwner === historyOwner
        ? event.state.prepHistoryPosition : null;
      if (historyRollback.current !== null) {
        const expectedPosition = historyRollback.current;
        historyRollback.current = null;
        if (position === expectedPosition) {
          event.stopImmediatePropagation();
          return;
        }
      }
      if (Number.isInteger(position) && position !== historyPosition.current) {
        if (savingRef.current || protectPlanRecovery()) {
          if (savingRef.current) setError("Wait for this Plan to finish saving before changing history.");
          historyRollback.current = historyPosition.current;
          event.stopImmediatePropagation();
          window.history.go(historyPosition.current - position);
          return;
        }
        historyPosition.current = position;
      }
      // The app observes all other selector transitions. It keeps this page
      // mounted when Back returns to the exact selector it already admitted.
      if (!prep || !sameWorld
        || historyDraftId !== null
        || !exactDocumentId || exactDocumentId === documentIdRef.current
        || admission.kind !== "managed" || admission.worldId !== worldId
        || admission.documentId !== exactDocumentId) return;
      void openPlan(exactDocumentId, true, undefined, undefined, true);
    };
    window.addEventListener("popstate", restoreAdmittedPlan, true);
    return () => window.removeEventListener("popstate", restoreAdmittedPlan, true);
  });

  const resetBlankPlan = () => {
    if (statusRef.current !== "ready" || savingRef.current || protectPlanRecovery()) return;
    ++selectionEpochRef.current;
    startPlayRequestRef.current += 1;
    setSessionStart(null);
    setStartingPlay(false);
    setStartPlayError(null);
    switchingDocumentRef.current = false;
    editorIdentityRef.current = `${worldId}:blank:${editorGeneration + 1}`;
    editorRef.current = null;
    setEditor(null);
    documentIdRef.current = null;
    const nextLocalDraftId = createWorldPlanLocalDraftId(worldId);
    localDraftIdRef.current = nextLocalDraftId;
    setLocalDraftId(nextLocalDraftId);
    revisionRef.current = null;
    titleRef.current = "";
    markdownRef.current = "";
    serverTitleRef.current = "";
    serverMarkdownRef.current = "";
    serverPresentationRef.current = null;
    updateLayout(null);
    setComposing(false);
    serverDigestRef.current = null;
    setSavedBasis({ status: "unavailable" });
    setLastSavedAt(null);
    setAutoSavePaused(false);
    pendingWriteRef.current = null;
    authoringHoldRef.current=null;
    setServerDraft(null);
    setCreateUncertain(false);
    const url = new URL(window.location.href);
    url.searchParams.set("world", worldId);
    url.searchParams.delete("documentId");
    url.searchParams.delete("view");
    url.searchParams.delete("card");
    pushAppHistoryEntry(`${url.pathname}${url.search}`);
    window.history.replaceState({
      ...window.history.state, prepDraft: { id: nextLocalDraftId, worldId, scope: draftScope } satisfies PlanDraftHistoryEntry,
    }, "");
    setDocumentId(null);
    setTitle("");
    replaceVisualDraft(null);
    setMarkdown("");
    setEditorGeneration((value) => value + 1);
    persistDraft({
      document_id: null,
      local_draft_id: nextLocalDraftId,
      title: "",
      markdown: "",
      revision: null,
      edit_generation: ++editGenerationRef.current,
      pending_write: null,
      create_uncertain: false,
      uncertain_create_draft: uncertainCreateDraftRef.current,
    });
    setMessage(null);
    setError(null);
    setStatus("ready");
  };

  const save = async (announceSuccess = true) => {
 const tourDispatch=guidance?.captureScope()??null;
    if (statusRef.current !== "ready" || visualRef.current) return;
    const fidelityIssues = getLiveFidelityWarnings(editorRef.current?.getJSON());
    if (fidelityIssues.length) {
      if (!fidelityBlocked) setError(markdownFidelityWarningText(fidelityIssues));
      return;
    }
    if (savingRef.current || authoringHoldRef.current !== null
      || readPlanApplicationHold(worldId,documentIdRef.current)!==null
      || createUncertain || recoveryConflict
      || (uncertainCreateDraftRef.current && !documentIdRef.current)
      || (!documentIdRef.current && !hasAdventureContent(titleRef.current, markdownRef.current))) return;
    const epoch = selectionEpochRef.current;
    const initialId = documentIdRef.current;
    let uiDocumentId = initialId;
    const isCurrent = () => selectedViewIsCurrent(epoch, uiDocumentId);
    let exactId = initialId;
    let currentRevision = revisionRef.current;
    let submittedTitle = adventureTitle(titleRef.current);
    let submittedMarkdown = markdownRef.current;
    let submittedGeneration = editGenerationRef.current;
    savingCueSceneRef.current = cueSourceRevision === null ? null : cardScopeKey;
    savingRef.current = true;
    setSaving(true);
    setAutoSavePaused(false);
    const titleOnly = savedBasis.status === "server-draft" && !submittedMarkdown.trim()
      && !serverMarkdownRef.current.trim() && !pendingWriteRef.current;
    if (isCurrent() && !titleOnly) setSavedBasis({ status: "unavailable" });
    setError(null);
    setMessage(null);
    try {
      if (titleOnly && exactId && currentRevision !== null) {
        const id = exactId;
        const renamed = await renameAdventureDraft(id, worldId, submittedTitle, currentRevision).catch(async reason => {
          if (!isCurrent()) throw reason;
          const snapshot = await getWorldOwnedPlanSnapshot(id);
          if (!matchesActivePlan(snapshot, worldId, id) || snapshot.markdown !== ""
            || snapshot.record.title !== submittedTitle) throw reason;
          return snapshot.record;
        });
        if (!isCurrent()) return false;
        if (renamed.document_id !== exactId || renamed.world_id !== worldId || renamed.kind !== "plan"
          || renamed.campaign_id !== null || renamed.status !== "active" || renamed.content_status !== "draft"
          || renamed.title !== submittedTitle || renamed.revision !== currentRevision + 1) {
          throw new Error("Could not verify the Adventure title. Your draft is still here.");
        }
        const latest = readDocumentDraft(worldId, draftScope, exactId);
        if (!latest || latest.revision !== currentRevision) throw new Error("The Adventure changed. Reopen it to check the saved title.");
        const unchanged = submittedGeneration === editGenerationRef.current && latest.edit_generation === submittedGeneration
          && latest.markdown === submittedMarkdown && adventureTitle(latest.title) === submittedTitle;
        revisionRef.current = renamed.revision;
        serverTitleRef.current = renamed.title;
        setLastSavedAt(durableTimestamp(renamed.updated_at));
        retainInventoryRecord(renamed);
        persistDraft({ ...latest, revision: renamed.revision, clean: unchanged,
          title: unchanged ? renamed.title : latest.title }, latest);
        if (unchanged) {
          titleRef.current = renamed.title;
          setTitle(renamed.title);
        }
        return unchanged;
      }
      if (!exactId) {
        const blankDraft = readMountedBlank();
        if (blankDraft?.document_id) throw new Error("This draft was saved elsewhere. Reopen the saved Plan.");
        submittedTitle = blankDraft?.title ?? submittedTitle;
        submittedMarkdown = blankDraft?.markdown ?? submittedMarkdown;
        submittedGeneration = blankDraft?.edit_generation ?? submittedGeneration;
        const localId = localDraftIdRef.current;
        const attempt = blankDraft?.first_save ?? { id: crypto.randomUUID(), title: adventureTitle(submittedTitle) };
        persistDraft({
          ...blankDraft, document_id: null, local_draft_id: localId, title: submittedTitle,
          markdown: submittedMarkdown, revision: null, edit_generation: submittedGeneration, first_save: attempt,
        }, blankDraft);
        const retained = () => readWorldPlanLocalDraft(worldId, draftScope, localId);
        // The in-memory history fallback cannot reconcile a lost reply after reload.
        const durable = readWorldPlanLocalDraft(worldId, draftScope);
        if (!attempt.id || durable?.history_scope !== draftScope || durable.local_draft_id !== localId
          || durable.first_save?.id !== attempt.id || durable.first_save.title !== attempt.title
          || durable.edit_generation !== submittedGeneration || durable.markdown !== submittedMarkdown
          || durable.title !== submittedTitle) {
          throw new Error("Keep this draft open. Buddy could not retain a safe retry for this Plan.");
        }
        const request = {
          schema_version: "dmb_workspace_document_create_v2" as const,
          scope_mode: "world" as const, world_id: worldId, title: attempt.title, first_save_id: attempt.id,
        };
        // Replay transport loss once. Rejections and changed records require attention.
        const created = await createWorldOwnedPlan(request).catch(reason => {
          if (!isCurrent() || !(reason instanceof TypeError) || retained()?.first_save?.id !== attempt.id) throw reason;
          return createWorldOwnedPlan(request);
        }).catch(reason => {
          const copy = retained();
          if (reason instanceof LiveApiError && [409,422].includes(reason.status) && isCurrent()
            && copy?.first_save?.id === attempt.id) {
            // The operation cannot be replayed. Preserve its text for explicit recovery.
            const recovery = {visual_draft:copy.visual_draft, title:copy.title, markdown:copy.markdown, edit_generation:copy.edit_generation ?? 0};
            persistDraft({...copy, first_save:undefined, create_uncertain:true, uncertain_create_draft:recovery},copy);
            uncertainCreateDraftRef.current = recovery;
            setUncertainCreateDraft(recovery);
            setCreateUncertain(true);
          }
          throw reason;
        });
        const latest = retained();
        if (latest?.first_save?.id !== attempt.id || created.world_id !== worldId || created.campaign_id !== null
          || created.kind !== "plan" || created.status !== "active" || created.content_status !== "draft"
          || created.title !== attempt.title || !created.document_id || created.revision !== 1) {
          throw new Error("Buddy could not verify this Plan. Your local text has been kept.");
        }
        exactId = created.document_id;
        currentRevision = created.revision;
        if (readDocumentDraft(worldId, draftScope, exactId)) {
          throw new Error("This Plan is already open elsewhere. Your local text has been kept.");
        }
        const select = readDraft()?.local_draft_id === localId;
        persistDraft({
          ...latest, document_id: exactId, revision: currentRevision, first_save: undefined,
          create_uncertain: false, uncertain_create_draft: null, pending_write: null,
        }, null, select);
        const bound = readDocumentDraft(worldId, draftScope, exactId);
        if (bound?.local_draft_id !== localId || bound.edit_generation !== latest.edit_generation) {
          throw new Error("Keep this tab open. Buddy could not retain the Plan on this device.");
        }
        const pointer = "plan:" + exactId;
        try {
          sessionStorage.setItem(localPlanDraftKey, pointer);
          inMemoryPlanHistory.delete(localPlanDraftKey);
        } catch { inMemoryPlanHistory.set(localPlanDraftKey, pointer); }
        bindComposer("plan:" + localPlanDraftKey, pointer);
        if (isCurrent()) {
          uiDocumentId = exactId;
          documentIdRef.current = exactId;
          revisionRef.current = currentRevision;
          serverTitleRef.current = created.title;
          serverMarkdownRef.current = "";
          serverDigestRef.current = null;
          setSavedBasis({ status: "server-draft" });
          setDocumentId(exactId);
          const identity = `${worldId}:${exactId}:${epoch}`;
          setSceneNavigation(previous => previous?.identity === navigationIdentity ? { ...previous, identity } : previous);
          retainInventoryRecord(created);
          const url = new URL(window.location.href);
          url.searchParams.set("world", worldId);
          url.searchParams.set("documentId", exactId);
          const historyState = { ...window.history.state };
          delete historyState.prepDraft;
          window.history.replaceState(historyState, "", `${url.pathname}${url.search}`);
        }
        // Creation persists a title, but no Markdown. Never send an empty body to the writer.
        if (isCurrent() && !submittedMarkdown.trim()) {
          setLastSavedAt(durableTimestamp(created.updated_at));
          if (latest.edit_generation !== submittedGeneration || latest.title !== submittedTitle
            || latest.markdown !== submittedMarkdown || adventureTitle(submittedTitle) !== created.title) return false;
          titleRef.current = created.title;
          setTitle(created.title);
          persistDraft({ ...bound, title: created.title, clean: true }, bound);
          return true;
        }
        // The allocation acknowledges no content. Let the next autosave own newer edits.
        if (latest.edit_generation !== submittedGeneration || latest.markdown !== submittedMarkdown
          || latest.title !== submittedTitle) return false;
      }

      if (!exactId || currentRevision == null) {
        throw new Error("The exact World Plan identity or revision is unavailable.");
      }

      let savedLocal = readDocumentDraft(worldId, draftScope, exactId);
      if (savedLocal?.document_id === exactId) {
        submittedTitle = adventureTitle(isCurrent() ? titleRef.current : savedLocal.title);
        submittedMarkdown = isCurrent() ? markdownRef.current : savedLocal.markdown;
        submittedGeneration = isCurrent() ? editGenerationRef.current : (savedLocal.edit_generation ?? 0);
      }

      const previousPending = savedLocal?.document_id === exactId
        ? savedLocal.pending_write ?? null
        : pendingWriteRef.current;
      if (previousPending) {
        const snapshot = await getWorldOwnedPlanSnapshot(exactId);
        if (!matchesActivePlan(snapshot, worldId, exactId)) {
          throw new Error("Pending write recovery could not verify the selected World Plan.");
        }
        const snapshotPresentation = checkedPlanLayout(snapshot.markdown, snapshot)?.presentation ?? null;
        const snapshotFingerprint = presentationFingerprint(snapshotPresentation);
        const layoutWrite = previousPending.page_presentation_sha256 != null;
        const priorLayoutMatches = snapshotFingerprint === (previousPending.base_page_presentation_sha256 ?? null);
        const layoutWriteWasNoOp = priorLayoutMatches && previousPending.markdown === previousPending.base_markdown
          && previousPending.title === previousPending.base_title;
        // A divergent working copy is a draft, even if an older commit matches the pending text.
        const committed = snapshot.record.content_status === "committed"
          && snapshot.markdown === previousPending.markdown
          && snapshotFingerprint === (previousPending.page_presentation_sha256 ?? null)
          && (!layoutWrite || snapshot.loaded_revision === previousPending.base_revision + (layoutWriteWasNoOp ? 0 : 1))
          && (!previousPending.single_request || snapshot.loaded_revision === previousPending.base_revision + 2)
          && (previousPending.title === undefined || snapshot.record.title === previousPending.title);
        if (committed) {
          const revision = await getWorldOwnedPlanCommittedRevision(exactId);
          if (revision.document_id !== exactId || revision.world_id !== worldId || revision.campaign_id !== null
            || revision.kind !== "plan" || revision.status !== "active" || revision.title !== snapshot.record.title
            || revision.object_revision !== snapshot.loaded_revision || revision.content_sha256 !== snapshot.content_sha256
            || revision.markdown !== snapshot.markdown || revision.has_divergent_working_copy !== false) {
            throw new Error("The Plan changed while checking the previous save. Retry to check the latest revision.");
          }
        }
        const priorTitleMatches = priorLayoutMatches
          && (previousPending.base_title === undefined || snapshot.record.title === previousPending.base_title);
        const preparedCopy = !layoutWrite && priorTitleMatches && previousPending.prepared_revision !== null
          && snapshot.loaded_revision === previousPending.prepared_revision
          && snapshot.markdown === previousPending.markdown;
        const prepareApplied = !layoutWrite && priorTitleMatches && previousPending.phase === "prepare"
          && snapshot.loaded_revision === previousPending.base_revision + 1
          && snapshot.markdown === previousPending.markdown;
        const prepareDidNotApply = priorTitleMatches && (layoutWrite || previousPending.phase === "prepare")
          && snapshot.loaded_revision === previousPending.base_revision
          && snapshot.markdown === previousPending.base_markdown;
        if (!committed && !preparedCopy && !prepareApplied && !prepareDidNotApply) {
          if (isCurrent()) {
            setServerDraft(snapshot);
            setError("The previous save outcome cannot be proven against the current World revision. Your local draft is preserved and saving is blocked until you choose a version.");
          }
          return;
        }
        currentRevision = snapshot.loaded_revision;
        revisionRef.current = currentRevision;
        serverTitleRef.current = snapshot.record.title;
        serverMarkdownRef.current = snapshot.markdown;
        serverPresentationRef.current = snapshotPresentation;
        serverDigestRef.current = snapshot.content_sha256;
        if (committed) {
          setLastSavedAt(durableTimestamp(snapshot.record.updated_at));
        }
        if (isCurrent()) {
          setSavedBasis(committed
            ? worldPlanCardBasisFromSnapshot(snapshot)
            : { status: "unavailable" });
        }
        pendingWriteRef.current = null;
        const latest = readDocumentDraft(worldId, draftScope, exactId);
        const preserveLatest = latest?.document_id === exactId
          && (latest.edit_generation ?? 0) > previousPending.edit_generation;
        if (committed && !preserveLatest) {
          const currentRecovery = latest?.uncertain_create_draft
            ?? uncertainCreateDraftRef.current;
          const recoveryWasSubmitted = currentRecovery?.bound_document_id === exactId
            && currentRecovery.edit_generation <= previousPending.edit_generation
            && currentRecovery.markdown === previousPending.markdown;
          const remainingRecovery = recoveryWasSubmitted ? null : currentRecovery;
          uncertainCreateDraftRef.current = remainingRecovery;
          if (isCurrent()) setUncertainCreateDraft(remainingRecovery);
          persistDraft({
            document_id: exactId,
            title: snapshot.record.title,
            markdown: submittedMarkdown,
            revision: currentRevision,
            edit_generation: submittedGeneration,
            create_uncertain: false,
            clean: true,
            uncertain_create_draft: remainingRecovery,
            pending_write: null,
          }, latest);
          if (isCurrent()) {
            if (editGenerationRef.current === previousPending.edit_generation) {
              titleRef.current = snapshot.record.title;
              setTitle(snapshot.record.title);
            }
            setMessage(announceSuccess ? "Saved to this World." : null);
            setSaving(false);
          }
          return;
        }
        persistDraft({
          document_id: exactId,
          title: preserveLatest ? latest.title : submittedTitle,
          markdown: preserveLatest ? latest.markdown : submittedMarkdown,
          revision: currentRevision,
          edit_generation: preserveLatest ? latest.edit_generation ?? submittedGeneration : submittedGeneration,
          create_uncertain: false,
          pending_write: null,
        }, latest);
        savedLocal = readDocumentDraft(worldId, draftScope, exactId);
        if (savedLocal?.document_id === exactId) {
          submittedTitle = adventureTitle(isCurrent() ? titleRef.current : savedLocal.title);
          submittedMarkdown = isCurrent() ? markdownRef.current : savedLocal.markdown;
          submittedGeneration = isCurrent() ? editGenerationRef.current : (savedLocal.edit_generation ?? 0);
        }
      }

      const baseRevision = currentRevision;
      const baseMarkdown = serverMarkdownRef.current;
      const submittedPresentation = isCurrent()
        ? presentationRef.current
        : savedLocal?.document_id === exactId ? checkedPlanLayout(submittedMarkdown, savedLocal)?.presentation ?? null : null;
      const submittedPresentationFingerprint = presentationFingerprint(submittedPresentation);
      if (serverPresentationRef.current && !submittedPresentation) {
        throw new Error("Recover the Plan layout before saving.");
      }
      const singleRequest = !guestBuildActive() && isCurrent() && exactId === initialId
        && !previousPending && focusedCardEditable && navigationSceneId !== null
        && savedTargetKeys?.has(worldPlanCardTargetKey({kind: "scene", id: navigationSceneId}))
        && savedBasis.status === "verified" && savedBasis.revision === baseRevision && !submittedPresentation && !serverPresentationRef.current
        && submittedTitle === serverTitleRef.current && !!submittedMarkdown.trim()
        && submittedMarkdown.trimEnd() !== baseMarkdown.trimEnd();
      const preparing = {
        phase: "prepare" as const,
        ...(singleRequest ? { single_request: true as const } : {}),
        base_revision: baseRevision,
        prepared_revision: null,
        base_markdown: baseMarkdown,
        markdown: submittedMarkdown,
        title: submittedTitle,
        base_title: serverTitleRef.current,
        base_page_presentation_sha256: presentationFingerprint(serverPresentationRef.current),
        page_presentation_sha256: submittedPresentationFingerprint,
        edit_generation: submittedGeneration,
      };
      const retainPending = (
        pending: NonNullable<WorldPlanLocalDraftV2["pending_write"]>,
        draft: WorldPlanLocalDraftV2 | null,
      ) => {
        pendingWriteRef.current = pending;
        persistDraft({
          document_id: exactId,
          title: draft?.title ?? submittedTitle,
          markdown: draft?.markdown ?? submittedMarkdown,
          revision: pending.prepared_revision ?? pending.base_revision,
          edit_generation: draft?.edit_generation ?? submittedGeneration,
          create_uncertain: false,
          pending_write: pending,
        }, draft);
      };
      retainPending(preparing, savedLocal);
      const write = {
        world_id: worldId, document_id: exactId, markdown: submittedMarkdown,
        title: submittedTitle, expected_revision: baseRevision,
      };
      let committed: Awaited<ReturnType<typeof savePlanEditor>>;
      if (singleRequest) {
        committed = await savePlanEditor(write);
      } else {
        const prepared = await prepareTiptapMarkdownWrite({
          ...write,
          schema_version: "dmb_tiptap_markdown_write_prepare_v2",
          scope_mode: "world",
          ...(submittedPresentation ? { page_presentation: submittedPresentation } : {}),
        });
        if (!prepared.writer_ok || !prepared.writer_confirm_token || prepared.world_id !== worldId || prepared.title !== submittedTitle
          || (prepared.page_presentation_sha256 ?? null) !== submittedPresentationFingerprint
          || prepared.document_id !== exactId || (submittedPresentation && prepared.registry_revision !== baseRevision)) {
          throw new Error(prepared.warnings.join(" ") || "Plan write could not be prepared.");
        }
        currentRevision = prepared.registry_revision;
        revisionRef.current = currentRevision;
        // A newer edit may have landed while preparation was in flight.
        retainPending({
          ...preparing,
          phase: "commit",
          prepared_revision: prepared.registry_revision,
        }, readDocumentDraft(worldId, draftScope, exactId));

        committed = await commitWorldOwnedPlanMarkdownWrite({
          ...write,
          schema_version: "dmb_tiptap_markdown_write_commit_v2",
          scope_mode: "world",
          expected_revision: prepared.registry_revision,
          writer_confirm_token: prepared.writer_confirm_token,
          ...(submittedPresentation ? { page_presentation: submittedPresentation } : {}),
        });
      }
      const layoutWriteWasNoOp = submittedMarkdown === baseMarkdown && submittedTitle === preparing.base_title
        && submittedPresentationFingerprint === preparing.base_page_presentation_sha256;
      if (!committed.writer_ok || committed.world_id !== worldId || committed.committed_record.schema_version !== "dmb_world_owned_plan_record_v2"
        || committed.title !== submittedTitle || committed.committed_record.title !== submittedTitle
        || (committed.page_presentation_sha256 ?? null) !== submittedPresentationFingerprint
        || committed.document_id !== exactId || committed.committed_record.document_id !== exactId
        || committed.committed_record.world_id !== worldId || committed.committed_record.campaign_id !== null
        || (singleRequest && (committed.registry_revision !== baseRevision + 2
          || committed.committed_revision !== committed.registry_revision
          || committed.committed_record.revision !== committed.registry_revision
          || committed.committed_record.content_status !== "committed"))
        || (submittedPresentation && (committed.registry_revision !== baseRevision + (layoutWriteWasNoOp ? 0 : 1)
          || committed.committed_revision !== committed.registry_revision
          || committed.normalized_content_sha256 !== submittedPresentation.markdown_sha256))) {
        throw new Error("Commit receipt did not preserve World-owned Plan scope.");
      }
      const committedAt = durableTimestamp(committed.committed_record.updated_at);
      currentRevision = committed.registry_revision;
      revisionRef.current = currentRevision;
      serverTitleRef.current = committed.title;
      serverMarkdownRef.current = submittedMarkdown;
      serverPresentationRef.current = submittedPresentation;
      serverDigestRef.current = committed.normalized_content_sha256;
      if (isCurrent()) {
        setLastSavedAt(committedAt);
        setTourPlanSave(committedAt?{dispatchScope:tourDispatch,worldId,documentId:exactId,revision:committed.registry_revision,digest:committed.normalized_content_sha256,observedAt:committedAt}:null);
        const pinMatches = committed.committed_record.revision === committed.registry_revision
          && committed.committed_revision === committed.registry_revision
          && committed.committed_record.content_status === "committed";
        setSavedBasis(verifiedCardBasis(worldId, exactId, committed.registry_revision,
          committed.normalized_content_sha256, pinMatches ? committed : {}));
      }
      pendingWriteRef.current = null;
      const latest = readDocumentDraft(worldId, draftScope, exactId);
      const preserveLatest = latest?.document_id === exactId
        && (latest.edit_generation ?? 0) > submittedGeneration;
      const finalTitle = preserveLatest ? latest.title : committed.title;
      const finalMarkdown = preserveLatest ? latest.markdown : submittedMarkdown;
      const finalGeneration = preserveLatest ? latest.edit_generation ?? submittedGeneration : submittedGeneration;
      const currentRecovery = latest?.uncertain_create_draft ?? uncertainCreateDraftRef.current;
      const recoveryWasSubmitted = currentRecovery?.bound_document_id === exactId
        && currentRecovery.edit_generation <= submittedGeneration
        && currentRecovery.markdown === submittedMarkdown;
      const remainingRecovery = recoveryWasSubmitted ? null : currentRecovery;
      persistDraft({
        document_id: exactId,
        clean: !preserveLatest,
        title: finalTitle,
        markdown: finalMarkdown,
        revision: currentRevision,
        edit_generation: finalGeneration,
        create_uncertain: false,
        uncertain_create_draft: remainingRecovery,
        pending_write: null,
      }, latest);
      uncertainCreateDraftRef.current = remainingRecovery;
      if (isCurrent()) {
        setUncertainCreateDraft(remainingRecovery);
        if (!preserveLatest && editGenerationRef.current === submittedGeneration) {
          titleRef.current = committed.title;
          markdownRef.current = submittedMarkdown;
          setTitle(committed.title);
          setMarkdown(submittedMarkdown);
          // Acknowledging these exact bytes must not reset the mounted editor
          // selection/undo history or the active Cards view.
        }
        retainInventoryRecord(committed.committed_record);
        setCreateUncertain(false);
        setServerDraft(null);
        setMessage(announceSuccess ? "Saved to this World." : null);
        return !preserveLatest;
      }
    } catch (reason) {
      if (isCurrent()) {
        setAutoSavePaused(true);
        setError(reason instanceof Error ? reason.message : "Plan could not be saved.");
      }
    } finally {
      savingCueSceneRef.current = null;
      savingRef.current = false;
      if (isCurrent()) setSaving(false);
    }
  };

  // Proposal Save uses the same Content owner; adopting its receipt never
  // replaces mounted editor content or a newer local working copy.
  authoringAckRef.current=async (application,isRecoveryCurrent)=>{
    const exactId=application.capture.document_id,epoch=selectionEpochRef.current;
    if(application.outcome!=='saved'||application.capture.world_id!==worldId
      ||documentIdRef.current!==exactId)throw new Error('The Plan Save receipt belongs to another page.');
    const [snapshot,committed]=await Promise.all([
      getWorldOwnedPlanSnapshot(exactId),getWorldOwnedPlanCommittedRevision(exactId),
    ]);
    if(!selectedViewIsCurrent(epoch,exactId) || (isRecoveryCurrent && !isRecoveryCurrent()))
      throw new Error('The page changed while checking its saved suggestion.');
    if (isRecoveryCurrent && (snapshot.record.content_status !== "committed" || committed.has_divergent_working_copy))
      throw new Error("The current Plan is not an exact saved revision.");
    const savedPresentation = checkedPlanLayout(snapshot.markdown, snapshot)?.presentation ?? null;
    if (!matchesActivePlan(snapshot, worldId, exactId)) throw new Error("The saved suggestion returned a different Plan.");
    if(committed.work_revision_id!==application.saved_work_revision_id
      ||committed.revision_n!==application.saved_revision_n||committed.object_revision!==snapshot.loaded_revision
      ||committed.world_id!==worldId||committed.document_id!==exactId
      ||snapshot.markdown!==application.after_markdown||snapshot.content_sha256!==application.after_draft_sha256
      ||committed.content_sha256!==application.after_draft_sha256||snapshot.record.title!==application.after_title
      ||(application.after_page_presentation_sha256 !== undefined
        && presentationFingerprint(savedPresentation) !== application.after_page_presentation_sha256)){
      if (!isRecoveryCurrent) {
        setServerDraft(snapshot);
      }
      throw new Error('The saved page changed after this suggestion. Your local draft is retained; inspect both copies.');
    }
    const retained=readDraft();
    if(retained?.document_id===exactId){
      const hold=readPlanApplicationHold(worldId,exactId);
      if(hold!=null && (typeof hold!=='object'||!('application_id' in hold)||hold.application_id!==application.application_id))
        throw new Error('Another application owns the retained Plan draft. Both copies remain available.');
      const matchesMounted=retained.markdown===markdownRef.current&&retained.title===titleRef.current;
      if(matchesMounted)persistDraft({...retained,revision:snapshot.loaded_revision});
    }
    revisionRef.current=snapshot.loaded_revision;serverTitleRef.current=snapshot.record.title;
    serverMarkdownRef.current=snapshot.markdown;serverDigestRef.current=snapshot.content_sha256;
    serverPresentationRef.current = savedPresentation;
    const hold=readPlanApplicationHold(worldId,exactId);
    if(hold!==null){
      if(typeof hold!=='object'||!('action_id' in hold))throw new Error('The application recovery hold needs inspection.');
      clearPlanApplicationHold({world_id:worldId,document_id:exactId,action_id:String(hold.action_id),application_id:application.application_id});
    }
    authoringHoldRef.current=readPlanApplicationHold(worldId,exactId);
    const newerComposedDraft = application.after_page_presentation_sha256 !== undefined && (
      markdownRef.current !== application.after_markdown
      || presentationFingerprint(presentationRef.current) !== application.after_page_presentation_sha256
      || adventureTitle(titleRef.current) !== application.after_title
    );
    setAutoSavePaused(authoringHoldRef.current!==null || newerComposedDraft);
    setSavedBasis(worldPlanCardBasisFromSnapshot(snapshot));setLastSavedAt(durableTimestamp(snapshot.record.updated_at));
    retainInventoryRecord(snapshot.record);
    setServerDraft(null);setCreateUncertain(false);
    setMessage(newerComposedDraft ? 'Suggestion saved. Your newer draft is retained.' : 'Suggestion saved to this Plan.');
  };
  authoringReconcileRef.current=async(actionId,applicationId)=>{
    const exactId=documentIdRef.current,epoch=selectionEpochRef.current;
    const snapshot=await readPlanAuthoringReview(worldId,actionId);
    if(!selectedViewIsCurrent(epoch,exactId))throw new Error('The page changed during application recovery.');
    const review=snapshot.review,application=review?.applications.find(item=>item.application_id===applicationId);
    if(!application||application.capture.document_id!==exactId||application.capture.world_id!==worldId)
      throw new Error('The saved review does not identify this Plan application.');
    if(application.outcome==='saved'){await authoringAckRef.current(application);return;}
    if(application.outcome!=='not_applied'&&application.outcome!=='superseded')
      throw new Error('This application is still unresolved. Inspect its review before continuing.');
    const hold=readPlanApplicationHold(worldId,exactId);
    if(hold===null){
      if(authoringHoldRef.current!==null){authoringHoldRef.current=null;setAutoSavePaused(hasUnsavedPlan());}
      return;
    }
    if(!exactId||typeof hold!=='object'
      ||!('application_id' in hold)||hold.application_id!==applicationId
      ||!('action_id' in hold)||hold.action_id!==actionId)
      throw new Error('Another application owns this draft recovery hold. It was preserved.');
    clearPlanApplicationHold({world_id:worldId,document_id:exactId,action_id:actionId,application_id:applicationId});
    authoringHoldRef.current=readPlanApplicationHold(worldId,exactId);
    const dirty=hasUnsavedPlan();
    setAutoSavePaused(dirty||authoringHoldRef.current!==null);
    setMessage(dirty?'Pending Save retired. Inspect your draft and save it when ready.':'Application reconciled. Your current draft is unchanged.');
  };
  authoringSaveRef.current=async(target,prepared,application,expected,binding,commit)=>{
    if(composing!==Boolean(target.slotCapture)||savingRef.current||authoringHoldRef.current!==null||pendingWriteRef.current||!isCurrentEditTarget())
      throw new Error('Resolve the current Plan Save before applying this suggestion.');
    if(application.outcome!=='applying'||application.capture.world_id!==worldId
      ||application.capture.document_id!==target.request.document_id
      ||application.capture.editor_json!==target.editorJson
      ||application.capture.selection_json!==(target.slotCapture?.selection_json??target.selectionJson)
      ||application.capture.draft_sha256!==target.request.draft_sha256
      ||application.capture.base_revision!==target.request.base_revision
      ||application.after_editor_json!==prepared.afterEditorJson||application.after_editor_sha256!==prepared.afterEditorSha256
      ||application.after_markdown!==prepared.afterMarkdown||application.after_draft_sha256!==prepared.afterDraftSha256
      ||application.markdown!==prepared.admitted.canonicalMarkdown||adventureTitle(titleRef.current)!==application.after_title
      ||application.after_page_presentation_sha256!==prepared.composed?.fingerprint
      ||presentationFingerprint(application.after_page_presentation)!==(prepared.composed?.fingerprint??null)
      ||(target.slotCapture && presentationCanonicalJson(application.capture)!==presentationCanonicalJson(target.slotCapture)))
      throw new Error('The sealed application differs from the reviewed Plan change. Nothing was inserted.');
    const epoch=selectionEpochRef.current,exactId=documentIdRef.current;
    if(!exactId)throw new Error('Open the saved Plan before applying.');
    const hold={world_id:worldId,document_id:exactId,action_id:prepared.admitted.response.action_id,application_id:application.application_id};
    await retainPlanApplicationHold(hold);
    if(!selectedViewIsCurrent(epoch,exactId))throw new Error('The page changed before applying. Its recovery hold is retained.');
    authoringHoldRef.current=hold;setAutoSavePaused(true);
    try {
      const preparedView = preparedAuthoringViews.current.get(prepared);
      if (preparedView === undefined || preparedView !== planViewEpochRef.current)
        throw new Error('The Plan view changed before applying. Its recovery hold is retained.');
      activeAuthoringViewRef.current = preparedView;
      if (target.slotCapture && prepared.composed) {
        let copies = reviewedComposedCopies.current.get(target.editor);
        if (!copies) {
          copies = new Map();
          reviewedComposedCopies.current.set(target.editor, copies);
        }
        copies.set(target.editorJson, {markdown:target.slotCapture.draft_markdown, layout:target.slotCapture.draft_page_presentation});
        copies.set(prepared.afterEditorJson, {markdown:prepared.afterMarkdown, layout:prepared.composed.layout});
        applyComposedPlanAuthoring(target, prepared, worldEditStateGetterRef.current(application.application_id, true), expected, binding());
      } else {
        await applyWorldPlanEditProposal({captured:target,admitted:prepared.admitted,
          getCurrent:()=>worldEditStateGetterRef.current(application.application_id),expectedAgentBinding:expected,getAgentBinding:binding});
      }
      if(JSON.stringify(editorRef.current?.getJSON())!==application.after_editor_json
        ||markdownRef.current!==application.after_markdown||adventureTitle(titleRef.current)!==application.after_title
        ||(prepared.composed && presentationFingerprint(presentationRef.current)!==prepared.composed.fingerprint))
        throw new Error('The local application differs from its sealed copy. Inspect the retained draft before saving.');
      savingRef.current=true;setSaving(true);
      const saved=await commit();
      const result=saved.applications.at(-1);
      if(saved.state!=='applied'||result?.application_id!==application.application_id)
        throw new Error('The Plan did not acknowledge this application. Its exact identity is retained.');
      await authoringAckRef.current(result);
      return saved;
    } catch(reason){
      if(selectedViewIsCurrent(epoch,exactId)){setAutoSavePaused(true);setError(reason instanceof Error?reason.message:'Suggestion Save is uncertain.');}
      throw reason;
    } finally {activeAuthoringViewRef.current=null;savingRef.current=false;if(selectedViewIsCurrent(epoch,exactId))setSaving(false);}
  };

  const refreshSavedPlans = async () => {
    const epoch = selectionEpochRef.current;
    const selectedId = documentIdRef.current;
    try {
      if (!await loadPlanInventory() || !selectedViewIsCurrent(epoch, selectedId)) return;
      setMessage("Saved Plans refreshed. Opening a candidate will not bind the recovered draft; you can choose that explicitly afterward.");
      setError(null);
    } catch (reason) {
      if (selectedViewIsCurrent(epoch, selectedId)) {
        setError(reason instanceof Error ? reason.message : "Saved Plans could not be refreshed.");
      }
    }
  };

  const useServerVersion = () => {
    if (statusRef.current !== "ready" || !serverDraft || serverDraft.record.document_id !== documentIdRef.current) return;
    const { record, markdown, loaded_revision: revision, page_presentation: layout } = serverDraft;
    titleRef.current = record.title;
    markdownRef.current = markdown;
    serverTitleRef.current = record.title;
    serverMarkdownRef.current = markdown;
    serverPresentationRef.current = layout ?? null;
    updateLayout(serverPresentationRef.current && { presentation: serverPresentationRef.current });
    setComposing(Boolean(layout));
    serverDigestRef.current = serverDraft.content_sha256;
    revisionRef.current = revision;
    setSavedBasis(worldPlanCardBasisFromSnapshot(serverDraft));
    setLastSavedAt(record.content_status === "committed" ? durableTimestamp(record.updated_at) : null);
    retainInventoryRecord(record);
    pendingWriteRef.current = null;
    authoringHoldRef.current = readPlanApplicationHold(worldId, record.document_id);
    setAutoSavePaused(authoringHoldRef.current !== null);
    const generation = ++editGenerationRef.current;
    setTitle(record.title);
    replaceVisualDraft(null);
    setMarkdown(markdown);
    setEditorGeneration((value) => value + 1);
    setServerDraft(null);
    setError(null);
    persistDraft({
      document_id: documentIdRef.current,
      clean: true,
      title: record.title,
      markdown,
      page_presentation: serverPresentationRef.current,
      page_presentation_sha256: presentationFingerprint(serverPresentationRef.current),
      revision,
      edit_generation: generation,
      create_uncertain: false,
      pending_write: null,
    });
  };

  const restoreUncertainDraftIntoSelectedPlan = () => {
    const recovery = uncertainCreateDraftRef.current;
    const selectedId = documentIdRef.current;
    if (statusRef.current !== "ready" || !recovery || !selectedId || savingRef.current || composing || visualRef.current) return;
    const generation = Math.max(editGenerationRef.current, recovery.edit_generation) + 1;
    const boundRecovery = { ...recovery, edit_generation: generation, bound_document_id: selectedId };
    uncertainCreateDraftRef.current = boundRecovery;
    editGenerationRef.current = generation;
    titleRef.current = recovery.title;
    markdownRef.current = recovery.markdown;
    setUncertainCreateDraft(boundRecovery);
    setTitle(recovery.title);
    replaceVisualDraft(recovery.visual_draft ?? null);
    setComposing(!!recovery.visual_draft?.composing);
    setMarkdown(recovery.markdown);
    setEditorGeneration((value) => value + 1);
    persistDraft({
      document_id: selectedId,
      visual_draft: recovery.visual_draft,
      title: recovery.title,
      markdown: recovery.markdown,
      revision: revisionRef.current,
      edit_generation: generation,
      create_uncertain: false,
      uncertain_create_draft: boundRecovery,
      pending_write: null,
    });
    setMessage("Recovered draft is now explicitly associated with this Plan. Save to write it to the World.");
    setError(null);
  };

  const discardUncertainDraft = () => {
    if (statusRef.current !== "ready" || !uncertainCreateDraftRef.current || savingRef.current) return;
    uncertainCreateDraftRef.current = null;
    setUncertainCreateDraft(null);
    setCreateUncertain(false);
    const current = readDraft();
    const discardActiveDraft = documentIdRef.current === null;
    const nextTitle = discardActiveDraft ? "" : titleRef.current;
    const nextMarkdown = discardActiveDraft ? "" : markdownRef.current;
    const nextGeneration = discardActiveDraft ? ++editGenerationRef.current : editGenerationRef.current;
    if (discardActiveDraft) {
      replaceVisualDraft(null);
      titleRef.current = nextTitle;
      markdownRef.current = nextMarkdown;
      setTitle(nextTitle);
      setMarkdown(nextMarkdown);
      setEditorGeneration((value) => value + 1);
    }
    persistDraft({
      document_id: documentIdRef.current,
      title: nextTitle,
      markdown: nextMarkdown,
      revision: discardActiveDraft ? null : revisionRef.current,
      edit_generation: nextGeneration,
      create_uncertain: false,
      uncertain_create_draft: null,
      pending_write: current?.pending_write ?? pendingWriteRef.current,
    });
    setMessage("Recovered draft discarded.");
    setError(null);
  };

  const persistEditorDraft = (nextTitle: string, nextMarkdown: string, generation: number) => {
    if (statusRef.current !== "ready") return;
    const latest = documentIdRef.current === null ? readMountedBlank() : readDraft();
    if (!documentIdRef.current && latest?.document_id) {
      setAutoSavePaused(true);
      setError("This draft was saved elsewhere. Copy your new changes before reopening the saved Plan.");
      return;
    }
    const saved = latest?.document_id === documentIdRef.current ? latest : null;
    const existingRecovery = saved?.uncertain_create_draft ?? uncertainCreateDraftRef.current;
    const isPendingCreate = createUncertain || saved?.create_uncertain === true;
    const recoveryIsBoundHere = Boolean(documentIdRef.current)
      && existingRecovery?.bound_document_id === documentIdRef.current;
    const nextRecovery = isPendingCreate || recoveryIsBoundHere
      ? {
        title: nextTitle,
        markdown: nextMarkdown,
        edit_generation: generation,
        visual_draft: visualRef.current,
        bound_document_id: existingRecovery?.bound_document_id ?? null,
      }
      : existingRecovery;
    uncertainCreateDraftRef.current = nextRecovery ?? null;
    setUncertainCreateDraft(nextRecovery ?? null);
    const layoutDigest = presentationFingerprint(presentationRef.current);
    persistDraft({
      visual_draft: visualRef.current,
      pending_application_draft: authoringHoldRef.current !== null,
      clean: !visualRef.current && nextTitle === serverTitleRef.current && nextMarkdown === serverMarkdownRef.current
        && layoutDigest === presentationFingerprint(serverPresentationRef.current),
      document_id: documentIdRef.current,
      title: nextTitle,
      markdown: nextMarkdown,
      revision: revisionRef.current,
      page_presentation: presentationRef.current,
      page_presentation_sha256: layoutDigest,
      edit_generation: generation,
      create_uncertain: isPendingCreate,
      uncertain_create_draft: nextRecovery ?? null,
      pending_write: saved?.pending_write ?? pendingWriteRef.current,
    }, latest);
    if (visualRef.current) {
      const stored = readDraft();
      const id = localDraftIdRef.current;
      let retained = !!stored?.visual_draft && stored.edit_generation === generation
        && stored.document_id === documentIdRef.current && stored.title === nextTitle
        && (stored.document_id !== null || stored.local_draft_id === id);
      if (!documentIdRef.current) retained = rememberVisualDraftEntry(worldId, draftScope, id) && retained;
      setVolatileDraft(!retained);
    }
  };

  const retainVisualEdit = (doc: JSONContent, issue: string, unfinishedBreak = false) => {
    const cards = new Set(visualRef.current?.cards);
    if (cardsViewActive && navigationSceneId) cards.add(navigationSceneId);
    const visual = { doc, issue, composing, unfinishedBreak, starter: starter ? starterMarkdown : undefined, cards: [...cards] };
    replaceVisualDraft(visual);
    const generation = ++editGenerationRef.current;
    persistEditorDraft(titleRef.current, markdownRef.current, generation);
  };

  const updateVisualDraft = (json: JSONContent, updatedEditor: Editor, nativeEdit = false) => {
    let currentFidelityIssues: string[];
    try { currentFidelityIssues = getLiveFidelityWarnings(json); }
    catch { retainVisualEdit(json, "Could not check the current formatting."); return; }
    if (currentFidelityIssues.length) {
      retainVisualEdit(json, currentFidelityIssues[0], currentFidelityIssues.length === 1
        && currentFidelityIssues[0].startsWith("A trailing hard break"));
      return;
    }
    let next: string;
    let verifiedImport: ReturnType<typeof markdownToTiptapDoc> | undefined;
    let nextPresentation: PagePresentation | null = null;
    try {
      if (composing) {
        const previous = presentationRef.current;
        const original = previous
          ? hydratePresentation(markdownRef.current, previous)
          : markdownToTiptapDoc(markdownRef.current).doc;
        const awaitingEnrollment = pendingWriteRef.current?.phase === "commit"
          && pendingWriteRef.current.page_presentation_sha256 != null;
        const reviewed = reviewedComposedCopies.current.get(updatedEditor)?.get(JSON.stringify(json));
        if (reviewed) {
          next = reviewed.markdown;
          nextPresentation = reviewed.layout;
        } else {
          const projected = projectPresentation(json, markdownRef.current, original, previous,
            serverPresentationRef.current !== null || awaitingEnrollment);
          next = projected.markdown;
          nextPresentation = projected.presentation;
        }
      } else {
        const canonical = defaultMarkdownDocumentAdapter.exportMarkdown(json);
        const exported = exportPlanCardMarkdown(updatedEditor, markdownRef.current || editorMarkdown, canonical,
          undefined, { markdown: editorMarkdown, imported: importedMarkdown }, visualRef.current?.cards);
        next = exported.markdown;
        verifiedImport = exported.imported;
      }
    } catch (cause) {
      retainVisualEdit(json, cause instanceof Error ? cause.message : "Markdown conversion failed.");
      return;
    }
    // A title-only allocation still has no saved body. Undo must leave it empty.
    if (startsWithCard && (!documentIdRef.current || savedBasis.status === "server-draft")
      && !serverMarkdownRef.current && !savingRef.current && !createUncertain
      && !pendingWriteRef.current && next.trim() === starterMarkdown.trim()) next = "";
    let nextImport;
    try {
      nextImport = verifiedImport ?? markdownToTiptapDoc(next);
    } catch {
      retainVisualEdit(json, "Could not read the current formatting.");
      return;
    }
    // getLiveFidelityWarnings already checked this editor snapshot before export.
    const nextFidelityIssues = [...new Set(markdownImportWarnings(nextImport.diagnostics))];
    if (nextFidelityIssues.length) {
      retainVisualEdit(json, nextFidelityIssues[0]);
      return;
    }
    if (!visualRef.current && next === markdownRef.current
      && presentationFingerprint(nextPresentation) === presentationFingerprint(presentationRef.current)) return;
    // A clean, committed card can use a shorter idle wait. Once it is dirty,
    // continued typing uses the normal window even if the next pause is longer.
    const isolatedEdit = nativeEdit && !updatedEditor.view.composing && !composing && !visualRef.current
      && !savingRef.current && !pendingWriteRef.current && !authoringHoldRef.current
      && !!documentIdRef.current && savedBasis.status === "verified" && savedBasis.revision === revisionRef.current
      && !presentationRef.current && !serverPresentationRef.current && !nextPresentation
      && titleRef.current === serverTitleRef.current && markdownRef.current === serverMarkdownRef.current;
    if (visualRef.current) replaceVisualDraft(null);
    updateLayout(nextPresentation && { presentation: nextPresentation });
    markdownRef.current = next;
    const generation = ++editGenerationRef.current;
    isolatedBodyEditRef.current = isolatedEdit
      ? {editor:updatedEditor, epoch:selectionEpochRef.current, generation} : null;
    const pendingRecovery = (pendingWriteRef.current !== null || authoringHoldRef.current !== null) && !savingRef.current;
    setAutoSavePaused(pendingRecovery);
    setMarkdownState({ markdown: next, validated: next ? { editorIdentity, imported: nextImport } : undefined });
    persistEditorDraft(titleRef.current, next, generation);
    if (!pendingRecovery) setError(null);
  };

  const saveRef = useRef(save);
  saveRef.current = save;

  const canRecover = status === "error" && rejected;
  const requestPlanSwitch = async (nextId: string | null) => {
    if (canRecover && !savingRef.current) {
      // Remount through normal World and snapshot validation. Never save a rejected selection.
      tourNavigation?.discardDestination("plan");
      const url = new URL(window.location.href);
      url.searchParams.set("world", worldId);
      for (const key of ["documentId", "view", "card", "fromRun", "keepFork"]) url.searchParams.delete(key);
      // A deep link can mask the only copy of a blank draft from another visit.
      // Resume it through normal first-save recovery before replacing the selection.
      const prior = readWorldPlanLocalDraft(worldId, draftScope);
      const resume = prior?.document_id === null && Boolean(prior.title || prior.markdown || prior.visual_draft
        || prior.first_save || prior.create_uncertain || prior.uncertain_create_draft || prior.pending_write);
      if (nextId && !resume) url.searchParams.set("documentId", nextId);
      const entry = resume || nextId ? null : { id: createWorldPlanLocalDraftId(worldId), worldId, scope: draftScope };
      pushAppHistoryEntry(url.pathname + url.search);
      if (entry) window.history.replaceState({ ...window.history.state, prepDraft: entry }, "");
      onRecover(entry);
      return;
    }
    if (savingRef.current || statusRef.current !== "ready" || protectLayoutRecovery()) return;
    const firstSave = !documentIdRef.current && !uncertainCreateDraftRef.current
      && !createUncertain && hasAdventureContent(titleRef.current, markdownRef.current);
    if (firstSave && (autoSavePaused || pendingWriteRef.current || recoveryConflict || authoringHoldRef.current)) {
      protectPlanRecovery();
      return;
    }
    if (!visualRef.current && (firstSave || hasUnsavedPlan()) && !autoSavePaused && !pendingWriteRef.current && !recoveryConflict && !authoringHoldRef.current) {
      const epoch = selectionEpochRef.current;
      const outgoingDraft = localDraftIdRef.current;
      const generation = editGenerationRef.current;
      if (!await saveRef.current(false) || !mountedRef.current || selectionEpochRef.current !== epoch
        || localDraftIdRef.current !== outgoingDraft || editGenerationRef.current !== generation) return;
    }
    if (nextId === null) resetBlankPlan();
    else await openPlan(nextId);
  };
  const persistEditorDraftRef = useRef(persistEditorDraft);
  persistEditorDraftRef.current = persistEditorDraft;

  useEffect(() => {
    if (visualDraft || status !== "ready" || saving || savingRef.current || authoringHoldRef.current !== null || autoSavePaused
      || fidelityBlocked || createUncertain || recoveryConflict
      || (uncertainCreateDraft && !documentId) || pendingWriteRef.current !== null) return;
    const dirty = documentId
      ? title !== serverTitleRef.current || markdown !== serverMarkdownRef.current
        || presentationFingerprint(presentation) !== presentationFingerprint(serverPresentationRef.current)
      : hasAdventureContent(title, markdown);
    if (!dirty) return;

    const epoch = selectionEpochRef.current;
    const targetDocumentId = documentId;
    const targetDraftId = localDraftId;
    const generation = editGenerationRef.current;
    const isolatedEdit = isolatedBodyEditRef.current;
    const useShortDelay = isolatedEdit?.epoch === epoch && isolatedEdit.generation === generation
      && isolatedEdit.editor === editorRef.current;
    let timer: number;
    const saveWhenIdle = () => {
      if (!selectedViewIsCurrent(epoch, targetDocumentId)
        || localDraftIdRef.current !== targetDraftId
        || editGenerationRef.current !== generation
        || savingRef.current || authoringHoldRef.current !== null) return;
      const currentEditor = editorRef.current;
      if (useShortDelay && currentEditor && !currentEditor.isDestroyed && currentEditor.view.composing) {
        timer = window.setTimeout(saveWhenIdle, PLAN_AUTOSAVE_DELAY_MS);
        return;
      }
      void saveRef.current(false);
    };
    timer = window.setTimeout(saveWhenIdle, useShortDelay ? ISOLATED_PLAN_EDIT_DELAY_MS : PLAN_AUTOSAVE_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [visualDraft, autoSavePaused, createUncertain, documentId, fidelityBlocked, localDraftId,
    markdown, presentation, recoveryConflict, saving, status, title, uncertainCreateDraft, worldId]);

  const documentActions = useMemo(() => {
    // ProseMirror replaces the immutable document on body changes. Only reuse a
    // successful check for this editor target and its matching Markdown import.
    let checkedDocument: Editor["state"]["doc"] | undefined;
    return {
      onTitleChange: (next: string) => {
        if (!isCurrentEditTarget(true)) return;
        const doc = editorRef.current?.state.doc;
        if (!doc || checkedDocument !== doc || markdownRef.current !== markdown) {
          if (!visualRef.current && getLiveFidelityWarnings().length) return;
          checkedDocument = markdownRef.current === markdown ? doc : undefined;
        }
        titleRef.current = next;
        const generation = ++editGenerationRef.current;
        setAutoSavePaused((pendingWriteRef.current !== null || authoringHoldRef.current !== null) && !savingRef.current);
        setTitle(next);
        persistEditorDraftRef.current(next, markdownRef.current, generation);
      },
      onSave: () => {
        if (isCurrentEditTarget()) void saveRef.current();
      },
    };
  }, [getLiveFidelityWarnings, isCurrentEditTarget, markdown]);
  const layoutActions = useMemo(
    () => SHOW_PLAN_INLINE_TOOLBAR && composing && !cardsViewActive && editor && !editor.isDestroyed && editor.schema.nodes.pageRow
      ? pageComposerActions(editor).filter(action => action.id !== "image-text")
      : [],
    [composing, cardsViewActive, editor, layoutAvailabilityVersion],
  );
  const planEditorControls = useMemo<MarkdownEditorToolbarModel | null>(() => toolbarModel ? ({
    sections: [
      ...(layoutActions.length ? [{
        id: "world-plan-layout",
        title: "Page layout",
        actions: layoutActions.map(action => ({
          id: action.id,
          label: action.label,
          disabled: !action.enabled || saving || recoveryConflict || fidelityBlocked,
          onClick: () => {
            if (!editor || editorRef.current !== editor || !isCurrentEditTarget() || recoveryConflict) return;
            const current = pageComposerActions(editor).find(candidate => candidate.id === action.id);
            if (current?.enabled) current.invoke();
          },
        })),
      }] : []),
      ...(toolbarModel.sections ?? []),
    ],
  }) : null, [saving, fidelityBlocked, recoveryConflict, toolbarModel, layoutActions, editor, isCurrentEditTarget]);
  const [cardEditNotice, setCardEditNotice] = useState<string | null>(null);
  const focusFollowedScene = useRef<string | null>(null);
  const editCardSceneButton = useRef<(id: string, label: string) => void>(() => {});
  const followCardScene = useRef<(id: string) => void>(() => {});
  const cardEditingExtensions = useMemo(() => [SemanticMarkdownPaste, MarkdownLinkTyping, PlanCardEditing.configure({ worldId, onFollowScene: id => followCardScene.current(id), onEditSceneButton: (id, label) => editCardSceneButton.current(id, label), onBlocked: () => setCardEditNotice("This change reaches outside the selected card or changes its structure. Use the card’s structure controls.") })], [worldId]);
  const documentEditingExtensions = useMemo(
    () => composing ? [SemanticMarkdownPaste, MarkdownLinkTyping, ...PAGE_COMPOSER_EXTENSIONS] : cardEditingExtensions,
    [composing, cardEditingExtensions],
  );
  const needsPlayPreparation = playableStructure.status === "ready" && playableStructure.index.beats.length === 0;
  const canRetrySave = !visualDraft && autoSavePaused && !createUncertain && !recoveryConflict && !fidelityBlocked;
  const offerPlayPreparation = Boolean(documentId && markdown.trim() && needsPlayPreparation);
  const playPreparationNeedsEditor = sourceEditing || composing || cardsViewActive;
  const canAddOpeningScene = playableStructure.status === "ready" && playableStructure.index.beats.length === 1
    && playableStructure.index.scenes.length === 0 && playableStructure.index.choices.length === 0 && playableStructure.index.options.length === 0;
  const cardProjectionDirty = !!visualDraft || documentId !== null
    && (markdown !== serverMarkdownRef.current || title !== serverTitleRef.current);
  const savedPlanDirty = !!visualDraft || Boolean(documentId && (title !== serverTitleRef.current || markdown !== serverMarkdownRef.current
    || presentationFingerprint(presentation) !== presentationFingerprint(serverPresentationRef.current)));
  const layoutSource = !composing && !cardsViewActive && !sourceEditing && documentId
    && savedBasis.status === "verified" && !savedPlanDirty && !fidelityBlocked ? markdown : null;
  const canComposeLayout = useMemo(() => layoutSource !== null && !composerDisabledReason(layoutSource), [layoutSource]);
  const titleInput = useRef<HTMLInputElement>(null);
  const readWorkingTarget = useWorkingTarget({
    editor, titleInput, title, createBranch: starter
      ? (active, text) => createAdventureBranch(active, text, editorContent) : createAdventureBranch,
    surface: "plan", worldId, localId: documentId ?? localDraftId, generation: editGenerationRef.current,
    editable: status === "ready" && !!editor?.isEditable && !sourceEditing && !composing
      && !recoveryConflict && !fidelityBlocked && !createUncertain && !saving
      && (!cardsViewActive || (!documentId && startsWithCard && navigationScenes.length === 1)) && !pendingWriteRef.current && !authoringHoldRef.current
      && (!documentId || (savedBasis.status === "verified" && savedBasis.revision === revisionRef.current)),
    emptyScene: starter,
    populated: !!visualDraft || !!markdown.trim() || !!title.trim(),
    documentId, revision: revisionRef.current, dirty: savedPlanDirty,
  });
  const durableSaveState: DurableSaveState = status === "error"
    ? "needs-attention"
    : visualDraft ? volatileDraft ? "unsaved" : "draft"
    : saving
      ? "saving"
      : autoSavePaused || createUncertain || recoveryConflict
        ? "needs-attention"
        : status !== "ready" || (documentId && savedBasis.status === "unavailable")
          ? "checking"
          : !documentId
            ? hasAdventureContent(title, markdown) ? "unsaved" : "draft"
            : savedPlanDirty ? "unsaved" : lastSavedAt ? "saved" : "checking";
  const canSavePlan = !visualDraft && !saving && !fidelityBlocked && !createUncertain && !recoveryConflict
    && !(uncertainCreateDraft && !documentId) && Boolean(markdown.trim() || ((!documentId || savedBasis.status === "server-draft") && title.trim()));
  const canStartPlayFromSavedPlan = Boolean(
    documentId
    && documentIdRef.current === documentId
    && status === "ready"
    && savedBasis.status === "verified"
    && !cardProjectionDirty
    && !saving
    && !savingRef.current
    && pendingWriteRef.current === null
    && !createUncertain
    && !recoveryConflict
    && !fidelityBlocked
    && !startingPlay
  );
  const tourVerificationScope = guidance?.tracking ? guidance.captureScope() : null;
  const tourVerificationKey = tourVerificationScope ? JSON.stringify([tourVerificationScope.walkthroughId, tourVerificationScope.epoch,
    worldId, documentId, savedBasis, markdown, title]) : null;
  // One owner predicate for explicit Play preview and read-only tour re-entry.
  // The caller owns cancellation; this function never creates a session.
  const verifySelectedSavedPlan = async (isCurrent: () => boolean) => {
    if (!canStartPlayFromSavedPlan || !documentId || savedBasis.status !== "verified") return null;
    const selectedDocumentId = documentId;
    const selectedBasis = savedBasis;
    const selectionEpoch = selectionEpochRef.current;
    const editGeneration = editGenerationRef.current;
    const committed = await getWorldOwnedPlanCommittedRevision(selectedDocumentId);
    if (!isCurrent() || !selectedViewIsCurrent(selectionEpoch, selectedDocumentId)) return null;
    // The authoring writer collapses trailing LF before the content owner
    // normalizes CRLF/CR. Keep the editor's bytes/undo intact while comparing
    // against that exact directional transformation, never arbitrary trimming.
    const savedAuthoringMarkdown = (serverMarkdownRef.current.replace(/\n+$/, "") + "\n")
      .replace(/\r\n?/g, "\n");
    if (
      committed.schema_version !== "dmb_workspace_committed_revision_v2"
      || committed.scope_mode !== "world"
      || committed.world_id !== worldId
      || committed.document_id !== selectedDocumentId
      || committed.kind !== "plan"
      || committed.campaign_id !== null
      || committed.status !== "active"
      || committed.has_divergent_working_copy
      || committed.object_revision !== selectedBasis.revision
      || committed.content_sha256 !== selectedBasis.contentSha256
      || (committed.markdown !== serverMarkdownRef.current && committed.markdown !== savedAuthoringMarkdown)
      || revisionRef.current !== selectedBasis.revision
      || serverDigestRef.current !== selectedBasis.contentSha256
      || !isCanonicalUuid(committed.work_revision_id)
      || !CANONICAL_SHA256_RE.test(committed.content_sha256)
      || editGenerationRef.current !== editGeneration
      || markdownRef.current !== serverMarkdownRef.current
      || titleRef.current !== serverTitleRef.current
      || pendingWriteRef.current !== null
      || savingRef.current
    ) {
      throw new Error("The selected Plan no longer matches its verified saved revision. Save and reopen the Plan before starting Play.");
    }
    const location = new URLSearchParams(window.location.search);
    if (
      location.get("world") !== worldId
      || location.get("documentId") !== selectedDocumentId
      || documentIdRef.current !== selectedDocumentId
    ) {
      throw new Error("The selected Plan or World changed before Play could start. Reopen the Plan and try again.");
    }
    const verified = {documentId:selectedDocumentId,worldId,objectRevision:committed.object_revision,pin:{revisionN:committed.revision_n,workRevisionId:committed.work_revision_id,contentSha256:committed.content_sha256},assetIds:collectTourMediaAssets(cardProjectionDocument)};
    setTourVerifiedPlan(verified);
    return committed;
  };
  const startPlayFromSavedPlan = async (tourIsCurrent:()=>boolean = ()=>true, direct = true) => {
    if(!tourIsCurrent())return;
    if (!canStartPlayFromSavedPlan || !documentId) return;
    if (playableStructure.status !== "ready") {
      setStartPlayError("This Plan's playable structure needs attention. Review the adventure headings before starting Play.");
      return;
    }
    if (needsPlayPreparation) {
      setStartPlayError("Prepare this Plan for Play first. Your notes will stay in the Plan.");
      return;
    }
    const selectedDocumentId = documentId;
    const selectionEpoch = selectionEpochRef.current;
    const request = ++startPlayRequestRef.current;
    const verification = ++planVerificationRequestRef.current;
    tourPlanVerificationAttemptRef.current = tourVerificationKey;
    const isCurrent = () => tourIsCurrent() && startPlayRequestRef.current === request
      && planVerificationRequestRef.current === verification
      && selectedViewIsCurrent(selectionEpoch, selectedDocumentId);
    setStartingPlay(true);
    setStartPlayError(null);
    try {
      if (direct && !guidance?.tracking) {
        const runId = await getAdventureResumeId(worldId, selectedDocumentId);
        if (!isCurrent()) return;
        if (runId) {
          adventureNavigation?.requestTransportFocus("play");
          navigatePrimaryAppHref(adventureHref("run", new URLSearchParams({world: worldId, run: runId})));
          return;
        }
      }
      const verified = await verifySelectedSavedPlan(isCurrent);
      if (verified && isCurrent()) setSessionStart({plan: verified, direct});
    } catch (reason) {
      if (isCurrent()) {
        setTourVerifiedPlan(null);
        setStartPlayError(reason instanceof Error ? reason.message : "The saved Plan could not be verified for Play.");
      }
    } finally {
      if (startPlayRequestRef.current === request && selectedViewIsCurrent(selectionEpoch, selectedDocumentId)) setStartingPlay(false);
    }
  };
  const query = new URLSearchParams(window.location.search);
  const cardHint = documentId && query.get("documentId") === documentId ? query.get("card") : null;
  const handedOffSceneId = navigationScenes.some(scene => scene.id === cardHint) ? cardHint : null;
  const rememberedSceneId = useMemo(() => documentId ? readPlanScenePosition(worldId, documentId) : null,
    [worldId, documentId, navigationIdentity]);
  const requestedSceneId = handedOffSceneId ?? (sceneNavigation?.identity === navigationIdentity
    ? sceneNavigation.sceneId : rememberedSceneId);
  // Cards always opens a scene. Null/stale cursors cannot revive the retired outline destination.
  const {activateProjectionTool:openSceneEncounterTool, setPaneOpen, close: closeToolbox}=useAgentInteraction();
  const { sourcesSlot, imagesSlot } = usePlanToolboxSlots(status === "ready");
  const askSlot = useAskPluginSlotOptional();
  const navigationSceneId = navigationScenes.some(scene => scene.id === requestedSceneId)
    ? requestedSceneId : navigationScenes[0]?.id ?? null;
  useAdventureCardFocus("plan", status === "ready" ? worldId : null, documentId,
    requestedSceneId === navigationSceneId ? navigationSceneId : null);
  const cardScopeEpoch = useRef({ key: "", generation: 0 });
  const navigationSceneTitle=navigationScenes.find(scene=>scene.id===navigationSceneId)?.title ?? "Scene";
  const currentTourPlan=canStartPlayFromSavedPlan&&!savedPlanDirty&&savedBasis.status==="verified"&&tourVerifiedPlan?.documentId===documentId&&tourVerifiedPlan.worldId===worldId&&tourVerifiedPlan.objectRevision===savedBasis.revision&&tourVerifiedPlan.pin.contentSha256===savedBasis.contentSha256?tourVerifiedPlan:null;
  useEffect(() => {
    if (!guidance?.tracking) { tourPlanVerificationAttemptRef.current = null; return; }
    if (!tourVerificationScope || !canStartPlayFromSavedPlan
      || tourPlanVerificationAttemptRef.current === tourVerificationKey) return;
    tourPlanVerificationAttemptRef.current = tourVerificationKey;
    let active = true, pending = true;
    setTourVerifiedPlan(null);
    const scope = tourVerificationScope;
    const verification = ++planVerificationRequestRef.current;
    const isCurrent = () => active && planVerificationRequestRef.current === verification && guidance.isScopeCurrent(scope);
    setStartPlayError(null);
    void verifySelectedSavedPlan(isCurrent).catch(reason => {
      pending = false;
      if (!isCurrent()) return;
      setTourVerifiedPlan(null);
      setStartPlayError(reason instanceof Error ? reason.message : "The saved Plan could not be verified. Use Start Play to retry its verification.");
    }).finally(() => { pending = false; });
    return () => {
      active = false;
      if (pending && planVerificationRequestRef.current === verification
        && tourPlanVerificationAttemptRef.current === tourVerificationKey) tourPlanVerificationAttemptRef.current = null;
    };
    // One read per eligible clean basis/resume, not per render or failure.
    // Both callers use the same live-ref checks above; manual preview supersedes this read.
  }, [guidance?.tracking, tourVerificationScope?.walkthroughId, tourVerificationScope?.epoch,
    canStartPlayFromSavedPlan, documentId, worldId, savedBasis, savedPlanDirty, markdown, title, tourVerificationKey]);
  const sceneEncounterContext=useMemo(()=>documentId && navigationSceneId ? {
    worldId,documentId,sceneId:navigationSceneId,
    sceneTitle:navigationSceneTitle,
    canCreate:canStartPlayFromSavedPlan,
    objectRevision:savedBasis.status==="verified"?savedBasis.revision:null,
    contentSha256:savedBasis.status==="verified"?savedBasis.contentSha256:null,
    verifiedPlan:currentTourPlan?.pin??null,
  }:null,[worldId,documentId,navigationSceneId,navigationSceneTitle,canStartPlayFromSavedPlan,savedBasis,currentTourPlan]);
  useCombatProjection("plan",activePublication!==null,sceneEncounterContext);
  const cardScopeKey = `${navigationIdentity}:${cardsViewActive}:${navigationSceneId}`;
  const citationViewIdentity = `${editorIdentity}:${cardScopeKey}:${sourceEditing}`;
  const [citationInspection, setCitationInspection] = useState<{
    identity: string; refId: string; label: string; trigger: HTMLButtonElement;
  } | null>(null);
  useLayoutEffect(() => { setCitationInspection(null); }, [citationViewIdentity]);
  if (cardScopeEpoch.current.key !== cardScopeKey) cardScopeEpoch.current = { key: cardScopeKey, generation: cardScopeEpoch.current.generation + 1 };
  const focusedRange = !composing && cardsViewActive && editor ? planCardRange(editor.state.doc, navigationSceneId) : null;
  const focusedCardEditable = Boolean(focusedRange);
  // An autosave may finish between Send and the request for the same selection.
  // Keep this read capability separate from the document-wide edit bridge.
  const draftAccount = useDraftAccount(editor);
  const canDiscussCard = focusedCardEditable && !recoveryConflict && !fidelityBlocked && !createUncertain;
  const cardDraft = useMemo(() => {
    if (!canDiscussCard || !draftAccount || !editor || !documentId || !navigationSceneId) return;
    const current = () => editorRef.current === editor && isCurrentEditTarget(true)
      && !editor.isDestroyed && editor.isEditable && !editor.view.composing;
    return {
      account:draftAccount, worldId, documentId, current,
      read:() => current() ? readFocusedCardDraft(editor, navigationSceneId) : null,
      watchExcerpt:(invalidate:()=>void) => watchEditorExcerpt(editor, invalidate),
    };
  }, [canDiscussCard, draftAccount, editor, worldId, documentId, navigationSceneId, isCurrentEditTarget]);
  useLayoutEffect(() => {
    if (!composing && editor && !editor.isDestroyed) {
      setPlanCardScope(editor, { active: cardsViewActive, sceneId: navigationSceneId });
      if (cardsViewActive && focusFollowedScene.current && focusFollowedScene.current === navigationSceneId) {
        focusFollowedScene.current = null;
        editor.view.focus();
      }
    }
    setCardEditNotice(null);
  }, [editor, cardsViewActive, composing, navigationSceneId, navigationIdentity]);

  const rememberPlanScene = (sceneId: string | null) => {
    if (!documentId) return;
    writePlanScenePosition(worldId, documentId, sceneId);
    const url = new URL(window.location.href);
    if (url.searchParams.get("documentId") === documentId && url.searchParams.has("card")) {
      url.searchParams.delete("card");
      window.history.replaceState(window.history.state, "", url);
    }
  };

  const navigatePlanScene = (sceneId: string | null) => {
    if (!isCurrentEditTarget(true) || (sceneId !== null && !navigationScenes.some(scene => scene.id === sceneId))) return;
    if (sceneId !== navigationSceneId) planViewEpochRef.current += 1;
    setSceneNavigation({ identity: navigationIdentity, sceneId });
    rememberPlanScene(sceneId);
    setSceneNavigationNotice(null);
    const target = sceneId ? { kind: "scene" as const, id: sceneId } : null;
    selectPlayableTarget(target && selectableTargetKeys.has(worldPlanCardTargetKey(target)) ? target : null);
    if (!cardsViewActive && sceneId) setDocumentSceneJump({ identity: editorIdentity, sceneId });
  };
  followCardScene.current = id => {
    if (!isCurrentEditTarget(true) || id === navigationSceneId || !navigationScenes.some(scene => scene.id === id)) return;
    focusFollowedScene.current = id;
    navigatePlanScene(id);
  };
  const [sceneButtonForm, setSceneButtonForm] = useState<{ scope: typeof cardScopeEpoch.current; doc: Editor["state"]["doc"]; option?: { id: string; label: string } } | null>(null);
  useLayoutEffect(() => { setSceneButtonForm(null); }, [cardScopeKey]);
  editCardSceneButton.current = (id, label) => {
    if (focusedCardEditable && editor?.isEditable && isCurrentEditTarget() && !structureProtectionRef.current
      && !fidelityBlocked && !authoringHoldRef.current) {
      setSceneButtonForm({ scope: cardScopeEpoch.current, doc: editor.state.doc, option: { id, label } });
    }
  };

  const openPlanScenePreparation = (sceneId: string, preparation?: "review" | "choice" | "source") => {
    if (!isCurrentEditTarget(true) || !navigationScenes.some(scene => scene.id === sceneId)) return false;
    setSourceEditing(false);
    navigatePlanScene(sceneId);
    if (preparation === "choice") setChoiceFormSceneId(sceneId);
    else setDocumentSceneJump({ identity: editorIdentity, sceneId, preparation });
    return true;
  };

  const [outlineMenu, setOutlineMenu] = useState<{ id: string; x: number; y: number; doc: Editor["state"]["doc"] } | null>(null);
  const [renameId, setRenameId] = useState<string | null>(null);
  const renameItem = navigationNodes.find(node => node.id === renameId);
  useLayoutEffect(() => {
    setOutlineMenu(null);
    setRenameId(null);
    setChoiceFormSceneId(null);
  }, [editorMount]);
  const canEditOutline = focusedCardEditable && editor?.isEditable && !structureProtectionRef.current
    && !authoringHoldRef.current && !fidelityBlocked;
  const editOutline = (action: (active: Editor) => void) => {
    if (!canEditOutline || !editor || editor !== editorRef.current || !isCurrentEditTarget()
      || structureProtectionRef.current || authoringHoldRef.current || sourceEditingRef.current) return;
    try {
      const issues = getLiveFidelityWarnings(editor.getJSON());
      if (issues.length) throw new Error(markdownFidelityWarningText(issues));
      withPlanStructureEditing(editor, () => action(editor));
      setStartPlayError(null);
    } catch (cause) {
      setStartPlayError(cause instanceof Error ? cause.message : "Could not edit this outline.");
    }
  };
  const startRename = (id: string) => {
    if (!canEditOutline) return;
    if (navigationScenes.some(item => item.id === id)) navigatePlanScene(id);
    setRenameId(id);
  };
  const rawTitle = focusedRange && editor?.state.doc.nodeAt(focusedRange.heading)?.textContent;
  const titleEditor = renameItem && <input key={renameItem.id} className="plan-inline-title"
    aria-label="Card title" defaultValue={renameItem.title} maxLength={120} autoFocus
    onFocus={event => event.target.select()}
    onKeyDown={event => {
      if (event.nativeEvent.isComposing) return;
      if (event.key === "Escape") {
        event.preventDefault();
        event.currentTarget.value = renameItem.title;
        event.currentTarget.blur();
      } else if (event.key === "Enter") {
        event.preventDefault();
        event.currentTarget.blur();
      }
    }}
    onBlur={event => {
      const name = event.currentTarget.value.trim();
      if (!name || name === renameItem.title) { setRenameId(null); return; }
      // Like typing, a title edit can finish while the previous generation autosaves.
      if (!editor || editor !== editorRef.current || !isCurrentEditTarget(true)
        || sourceEditingRef.current || recoveryConflict || fidelityBlocked || createUncertain
        || authoringHoldRef.current || (pendingWriteRef.current && !savingRef.current)) {
        setCardEditNotice("Resolve the save issue before renaming this card.");
        return;
      }
      try {
        if (renameItem.kind === "scene") {
          if (renameItem.id !== navigationSceneId || !renameFocusedPlanCard(editor, renameItem.id, name)) {
            throw new Error("Could not rename this card.");
          }
        } else {
          withPlanStructureEditing(editor, () => renameOutlineItem(editor, renameItem.id, name));
        }
        setRenameId(null);
        setCardEditNotice(null);
      } catch (cause) {
        setCardEditNotice(cause instanceof Error ? cause.message : "Could not rename this card.");
      }
    }} />;
  const [deletion, setDeletion] = useState<{ id: string; doc: Editor["state"]["doc"] } | null>(null);
  const deleting = deletion && editor?.state.doc === deletion.doc && canEditOutline
    ? navigationNodes.find(item => item.id === deletion.id) : null;
  const requestDeletion = (id: string) => {
    if (editor && canEditOutline) setDeletion({ id, doc: editor.state.doc });
  };
  useEffect(() => {
    if (deletion && !deleting) setDeletion(null);
  }, [deletion, deleting]);
  const selectAfterEdit = (inserted: string) => {
    focusFollowedScene.current = inserted;
    setSceneNavigation({ identity: navigationIdentity, sceneId: inserted });
    rememberPlanScene(inserted);
    setDocumentSceneJump({ identity: editorIdentity, sceneId: inserted });
    setOutlinePreview(null);
    setRenameId(null);
  };
  const insertCard = (id: string, placement: OutlineAction) => editOutline(active => {
    selectAfterEdit(addOutlineCard(active, id, placement));
  });
  const sceneActionsFor = (id: string) => [
    { label: "Add Card", run: () => insertCard(id, "after") },
    { label: "Insert Card Before", run: () => insertCard(id, "before") },
    { label: "Add Parent Card", run: () => insertCard(id, "beat") },
    { label: "Add Choice", run: () => openPlanScenePreparation(id, "choice") },
    { label: "Rename Card", run: () => startRename(id) },
    { label: "Delete Card", run: () => requestDeletion(id) },
  ];
  useEffect(() => {
    if (!canEditOutline || outlineMenu?.doc !== editor?.state.doc) setOutlineMenu(null);
  }, [canEditOutline, editor, editorDocument, outlineMenu]);
  const menuItem = navigationNodes.find(node => node.id === outlineMenu?.id);
  const outlineActions = menuItem?.kind === "beat" ? [
    { label: "Rename Card", run: () => startRename(menuItem.id) },
    { label: "Add Parent Card", run: () => navigationSceneId && insertCard(navigationSceneId, "beat") },
    { label: "Delete Parent Card", run: () => requestDeletion(menuItem.id) },
  ] : menuItem ? sceneActionsFor(menuItem.id) : [];
  useEffect(() => {
    if (status !== "ready" || currentCardProjection.status !== "ready") return;
    if (sceneNavigationNotice && (sceneNavigationNotice.identity !== navigationIdentity
        || navigationScenes.some(scene => scene.id === sceneNavigationNotice.sceneId))) {
      setSceneNavigationNotice(null);
    }
    if (sceneNavigation?.identity !== navigationIdentity || !sceneNavigation.sceneId
      || navigationScenes.some(scene => scene.id === sceneNavigation.sceneId)) return;
    setSceneNavigation({ identity: navigationIdentity, sceneId: null });
    if (documentId) writePlanScenePosition(worldId, documentId, null);
    setSceneNavigationNotice({ identity: navigationIdentity, sceneId: sceneNavigation.sceneId });
  }, [status, currentCardProjection, navigationScenes, navigationIdentity, sceneNavigation, sceneNavigationNotice, worldId, documentId]);
  useLayoutEffect(() => {
    if (!documentSceneJump || sourceEditing || !editor
      || documentSceneJump.identity !== editorIdentity || !isCurrentEditTarget(true)) return;
    const heading = Array.from(editor.view.dom.querySelectorAll('[data-dmb-playable-kind="scene"]'))
      .find(element => element.getAttribute("data-dmb-playable-id") === documentSceneJump.sceneId);
    heading?.scrollIntoView?.({ block: "start" });
    if (documentSceneJump.preparation === "review") toolboxLauncherRef.current?.focus();
    if (documentSceneJump.preparation === "source") {
      toolboxLauncherRef.current?.focus();
      setPaneOpen(true);
    }
    setDocumentSceneJump(null);
  }, [documentSceneJump, cardsViewActive, sourceEditing, editor, editorIdentity, isCurrentEditTarget, setPaneOpen]);
  const savedCardProjection = useMemo(() => {
    if (savedBasis.status !== "verified" || !documentId) return null;
    // Without markers there can be no saved scene targets, even if the draft has gained some.
    if (!serverMarkdownRef.current.includes(PLAYABLE_ELEMENT_MARKER_PREFIX)) return null;
    const imported = markdownToTiptapDoc(serverMarkdownRef.current);
    return buildWorldPlanCardProjectionModel({
      document: imported.doc,
      markdown: serverMarkdownRef.current,
      sourceWarnings: markdownFidelityWarnings(imported.diagnostics, imported.doc),
    });
  }, [documentId, savedBasis]);
  function cardTargetLabel(target: WorldPlanCardTarget | null): string | undefined {
    if (!target || currentCardProjection.status !== "ready") return undefined;
    const pending = [...currentCardProjection.roots];
    while (pending.length) {
      const node = pending.pop()!;
      if (node.kind === target.kind && node.id === target.id) return node.title;
      pending.push(...node.children);
    }
    return undefined;
  }
  const editableTargetKeys = useMemo(() => {
    if (savedBasis.status !== "verified") return new Set<string>();
    return worldPlanCardTargetKeys(currentCardProjection);
  }, [currentCardProjection, savedBasis]);
  const savedTargetKeys = useMemo(() => savedCardProjection
    ? worldPlanCardTargetKeys(savedCardProjection) : null, [savedCardProjection]);
  const cueSourceRevision = savedBasis.status === "verified" && navigationSceneId !== null
    && savedTargetKeys?.has(worldPlanCardTargetKey({kind: "scene", id: navigationSceneId})) ? savedBasis.revision : null;
  const keepSavingCueScene = saving && savingCueSceneRef.current === cardScopeKey;
  const selectableTargetKeys = useMemo(() => savedTargetKeys
    ? new Set([...editableTargetKeys].filter(key => savedTargetKeys.has(key)))
    : new Set<string>(), [editableTargetKeys, savedTargetKeys]);
  const selectedTargetBasisMatches = Boolean(selectedPlayableTarget
    && selectedPlayableTarget.worldId === worldId
    && selectedPlayableTarget.documentId === documentId
    && savedBasis.status === "verified"
    && selectedPlayableTarget.revision === savedBasis.revision
    && selectedPlayableTarget.contentSha256 === savedBasis.contentSha256);
  const selectedPlayableTargetStale = Boolean(selectedPlayableTarget
    && (!selectedTargetBasisMatches
      || selectedPlayableTarget.stale
      || !selectableTargetKeys.has(worldPlanCardTargetKey(selectedPlayableTarget.target))));
  const selectedEditTargetBasisMatches = Boolean(selectedPlayableEditTarget
    && selectedPlayableEditTarget.worldId === worldId
    && selectedPlayableEditTarget.documentId === documentId
    && savedBasis.status === "verified"
    && selectedPlayableEditTarget.revision === savedBasis.revision
    && selectedPlayableEditTarget.contentSha256 === savedBasis.contentSha256);
  const selectedPlayableEditTargetStale = Boolean(selectedPlayableEditTarget
    && (!selectedEditTargetBasisMatches
      || selectedPlayableEditTarget.stale
      || !editableTargetKeys.has(worldPlanCardTargetKey(selectedPlayableEditTarget.target))));
  playableEditTargetStaleRef.current = selectedPlayableEditTargetStale;

  useEffect(() => {
    if (!selectedPlayableTarget) return;
    if (selectedPlayableTarget.worldId !== worldId || selectedPlayableTarget.documentId !== documentId) {
      setSelectedPlayableTarget(null);
      return;
    }
    if (savedBasis.status === "verified"
      && (selectedPlayableTarget.revision !== savedBasis.revision
        || selectedPlayableTarget.contentSha256 !== savedBasis.contentSha256)) {
      if (!selectedPlayableTarget.stale) setSelectedPlayableTarget({ ...selectedPlayableTarget, stale: true });
      return;
    }
    if ((!selectedTargetBasisMatches || !selectableTargetKeys.has(worldPlanCardTargetKey(selectedPlayableTarget.target)))
      && !selectedPlayableTarget.stale) {
      setSelectedPlayableTarget({ ...selectedPlayableTarget, stale: true });
    }
  }, [documentId, savedBasis, selectableTargetKeys, selectedPlayableTarget, selectedTargetBasisMatches, worldId]);

  useEffect(() => {
    if (!selectedPlayableEditTarget) return;
    if (selectedPlayableEditTarget.worldId !== worldId || selectedPlayableEditTarget.documentId !== documentId) {
      setSelectedPlayableEditTarget(null);
      selectedPlayableEditTargetRef.current = null;
      playableEditTargetGenerationRef.current += 1;
      setPlayableEditTargetGeneration(playableEditTargetGenerationRef.current);
      return;
    }
    if (savedBasis.status === "verified"
      && (selectedPlayableEditTarget.revision !== savedBasis.revision
        || selectedPlayableEditTarget.contentSha256 !== savedBasis.contentSha256)) {
      setSelectedPlayableEditTarget(null);
      selectedPlayableEditTargetRef.current = null;
      playableEditTargetGenerationRef.current += 1;
      setPlayableEditTargetGeneration(playableEditTargetGenerationRef.current);
      return;
    }
    if ((!selectedEditTargetBasisMatches
      || !editableTargetKeys.has(worldPlanCardTargetKey(selectedPlayableEditTarget.target)))
      && !selectedPlayableEditTarget.stale) {
      setSelectedPlayableEditTarget({ ...selectedPlayableEditTarget, stale: true });
    }
  }, [documentId, editableTargetKeys, savedBasis, selectedEditTargetBasisMatches, selectedPlayableEditTarget, worldId]);

  const selectPlayableTarget = useCallback((target: WorldPlanCardTarget | null) => {
    if (target === null) {
      setSelectedPlayableTarget(null);
      return;
    }
    if (savedBasis.status !== "verified" || !documentId
      || !selectableTargetKeys.has(worldPlanCardTargetKey(target))) return;
    setSelectedPlayableTarget({
      target,
      worldId,
      documentId,
      revision: savedBasis.revision,
      contentSha256: savedBasis.contentSha256,
      stale: false,
    });
  }, [documentId, savedBasis, selectableTargetKeys, worldId]);

  useLayoutEffect(() => {
    const restoreSceneId = cardsViewActive ? navigationSceneId : rememberedSceneId;
    if (status !== "ready" || currentCardProjection.status !== "ready" || !documentId
      || !restoreSceneId || !navigationScenes.some(scene => scene.id === restoreSceneId)
      || (sceneNavigation?.identity === navigationIdentity
        && (cardsViewActive ? sceneNavigation.sceneId === restoreSceneId : true))) return;
    setSceneNavigation({ identity: navigationIdentity, sceneId: restoreSceneId });
    const target = { kind: "scene" as const, id: restoreSceneId };
    selectPlayableTarget(selectableTargetKeys.has(worldPlanCardTargetKey(target)) ? target : null);
    if (!cardsViewActive) setDocumentSceneJump({ identity: editorIdentity, sceneId: restoreSceneId });
  }, [status, currentCardProjection, documentId, navigationIdentity, rememberedSceneId,
    sceneNavigation, cardsViewActive, editorIdentity, selectableTargetKeys, selectPlayableTarget, navigationSceneId]);

  const selectPlayableEditTarget = useCallback((target: WorldPlanCardTarget) => {
    if (savedBasis.status !== "verified" || !documentId
      || !editableTargetKeys.has(worldPlanCardTargetKey(target))) return;
    const generation = playableEditTargetGenerationRef.current + 1;
    playableEditTargetGenerationRef.current = generation;
    setPlayableEditTargetGeneration(generation);
    const selected = {
      target,
      worldId,
      documentId,
      revision: savedBasis.revision,
      contentSha256: savedBasis.contentSha256,
      generation,
      stale: false,
    };
    selectedPlayableEditTargetRef.current = selected;
    playableEditTargetStaleRef.current = false;
    setSelectedPlayableEditTarget(selected);
  }, [documentId, editableTargetKeys, savedBasis, worldId]);

  const clearPlayableEditTarget = useCallback(() => {
    playableEditTargetGenerationRef.current += 1;
    setPlayableEditTargetGeneration(playableEditTargetGenerationRef.current);
    selectedPlayableEditTargetRef.current = null;
    playableEditTargetStaleRef.current = false;
    setSelectedPlayableEditTarget(null);
  }, []);

  authoringMoveCaptureRef.current=async(position,identity)=>{
    const state=worldEditStateGetterRef.current(),editor=state.editor;
    if(!state.canEdit||!editor||editor.isDestroyed||!Number.isSafeInteger(position)||position<0||position>editor.state.doc.content.size)
      throw new Error('Choose a valid position in the editable Plan.');
    if(!planCardSelectionAllowed(editor, position))throw new Error('Choose a position within the current card. The suggestion’s current placement is retained.');
    clearPlayableEditTarget();selectedPlayableTargetRef.current=null;setSelectedPlayableTarget(null);
    if(!editor.commands.setTextSelection(position))throw new Error('The Plan could not select that placement.');
    return captureWorldPlanAuthoringTarget(worldEditStateGetterRef.current(),()=>worldEditStateGetterRef.current(),identity);
  };

  const planTrashCacheBasis = documentId && revisionRef.current !== null ? {
    document_id:documentId, revision:revisionRef.current, title:serverTitleRef.current,
    markdown:serverMarkdownRef.current, edit_generation:editGenerationRef.current,
  } : null;
  const mediaIdentity = `${worldId}:${documentId ?? localDraftId}`;
  const imagesReady = Boolean(documentId) && status === "ready" && !fidelityBlocked && !recoveryConflict;
  const imageStudio = useSurfaceImageStudio(mediaIdentity, imagesReady);
  useToolboxImages(imagesSlot, imagesReady, () => {
    if (imageStudio.session) closeToolbox();
    else if (imageStudio.open("", "library")) {
      setSourceEditing(false);
      closeToolbox();
    }
  });
  const tourSelection=useRef<symbol|null>(null),tourInspection=useRef<symbol|null>(null);
  const navigationPlan=!savedPlanDirty&&savedBasis.status==='verified'&&tourVerifiedPlan?.documentId===documentId&&tourVerifiedPlan.worldId===worldId&&tourVerifiedPlan.objectRevision===savedBasis.revision&&tourVerifiedPlan.pin.contentSha256===savedBasis.contentSha256?guidedPlanPin(worldId,tourVerifiedPlan.documentId,tourVerifiedPlan.pin):null;
  useStatblockWorkbenchProjection("plan",navigationPlan);
  useTourNavigationGuard({worldId,reason:(impact,reservation)=>{
    if(startingPlay&&reservation!==tourInspection.current)return 'Wait for the saved Plan preview to finish opening.';
    if(imageStudio.session)return 'Finish or close Image Studio before navigating away from its work.';
    if(impact!=='departure')return null;
    if(savedPlanDirty||savingRef.current||pendingWriteRef.current||createUncertain||recoveryConflict||fidelityBlocked)return 'Finish saving or resolve the retained Plan work before navigating.';
    if(status!=='ready'&&reservation!==tourSelection.current)return 'Wait for Plan selection to finish.';
    return null;
  }});
  useTourNavigationOwner({worldId,surface:'plan',objectId:documentId,targets:navigationPlan?[navigationPlan]:[],select:async(pin,request)=>{
    if(!request.isCurrent())return;tourSelection.current=request.reservation;
    try{await openPlan(pin.objectId,false,request.isCurrent,pin);}finally{if(tourSelection.current===request.reservation)tourSelection.current=null;}
  },inspections:[
    ...(['plan','play'] as const).map(step=>({id:'plan-preview',label:'Open saved Plan preview',step,target:navigationPlan,impact:'projection' as const,ownedReservation:tourInspection.current??undefined,unavailable:!canStartPlayFromSavedPlan?'Save and verify a clean Plan first.':undefined,perform:async(request:import('../guidedTour/Navigation').InspectionRequest)=>{if(!request.isCurrent())return;tourInspection.current=request.reservation;try{await startPlayFromSavedPlan(request.isCurrent, false);}finally{if(tourInspection.current===request.reservation)tourInspection.current=null;}}})),
    ...(['encounter','mechanics','adoption'] as const).map(step=>({id:'plan-encounter',label:'Open scene encounter controls',step,target:navigationPlan,impact:'projection' as const,unavailable:!sceneEncounterContext?'Select the intended scene in a saved Plan.':undefined,perform:async(request:import('../guidedTour/Navigation').InspectionRequest)=>{if(request.scope.sceneId&&request.scope.sceneId!==navigationSceneId)throw new Error('Select the scene recorded by this step before opening its encounter.');if(request.isCurrent()&&!await openSceneEncounterTool('combat'))throw new Error('The scene encounter controls are not available.');}})),
    {id:'plan-mechanics',label:'Open Statblocks',step:'mechanics',target:navigationPlan,impact:'projection',unavailable:!navigationPlan?'Select and verify the saved Plan first.':undefined,perform:async request=>{if(request.isCurrent()&&!await openSceneEncounterTool('statblock-workbench'))throw new Error('Statblocks is not available.');}},
    {id:'plan-generation',label:'Open Statblocks',step:'generation',target:navigationPlan,impact:'projection',unavailable:!navigationPlan?'Select and verify the saved Plan first.':undefined,perform:async request=>{if(request.isCurrent()&&!await openSceneEncounterTool('statblock-workbench'))throw new Error('Statblocks is not available.');}},
    {id:'plan-images',label:'Open Image Studio',step:'image',target:navigationPlan,impact:'projection',perform:request=>{if(request.isCurrent()&&!imageStudio.open())throw new Error('Image Studio is not available.');}},
  ]});
  const mediaState = useRef<((position?: number) => DocumentMediaState | null) | null>(null);
  mediaState.current = position => editor && !editor.isDestroyed ? { editor, identity: mediaIdentity,
    version: `${revisionRef.current}:${editGenerationRef.current}:${editorIdentity}:${cardScopeEpoch.current.generation}`,
    canEdit: Boolean(documentId) && !composing && !sourceEditing && (!cardsViewActive || focusedCardEditable) && planCardSelectionAllowed(editor, position) && !fidelityBlocked && !recoveryConflict
      && pendingWriteRef.current === null && isCurrentEditTarget(),
  } : null;
  const mediaBridge = useMemo(() => createDocumentMediaBridge(position => mediaState.current?.(position) ?? null), [mediaIdentity]);

  const focusTitle = (() => {
    if (!selectedPlayableTarget || savedCardProjection?.status !== "ready") return null;
    const find = (nodes: WorldPlanCardNode[]): string | null => {
      for (const node of nodes) {
        if (node.id === selectedPlayableTarget.target.id && node.kind === selectedPlayableTarget.target.kind) return node.title;
        const child = find(node.children); if (child) return child;
      }
      return null;
    };
    return find(savedCardProjection.roots);
  })();
  const citationScope = cardScopeEpoch.current;
  const sceneCitationTarget = navigationSceneId && editor?.isEditable && !composing && !sourceEditing
    && !structureProtectionRef.current && playableStructure.status === "ready"
    && playableStructure.index.scenes.some(scene => scene.sceneId === navigationSceneId)
    ? {
      identity: cardScopeKey,
      label: navigationSceneTitle,
      attach: (refId: string, label: string) => {
        const active = editorRef.current;
        if (cardScopeEpoch.current !== citationScope || !active || active !== editor || !isCurrentEditTarget()
          || structureProtectionRef.current || authoringHoldRef.current !== null || sourceEditingRef.current) {
          throw new Error("Reopen the intended editable Plan scene before adding a passage.");
        }
        const issues = getLiveFidelityWarnings(active.getJSON());
        if (issues.length) throw new Error(markdownFidelityWarningText(issues));
        return attachSavedSceneCitation(active, navigationSceneId, refId, label);
      },
    } : undefined;
  return (
    <WorldPlanGraphReferenceActivationProvider worldId={worldId} ownerKey={editorIdentity} editor={editor} enabled={status==='ready'}>
    <TourImageProvider worldId={worldId} documentId={documentId} blockedReason={!documentId || status !== "ready" || fidelityBlocked || recoveryConflict ? "Open a ready Plan and resolve its recovery or fidelity block before using Image Studio." : null} verified={currentTourPlan?{pin:planPin(worldId,currentTourPlan.documentId,currentTourPlan.pin),assetIds:currentTourPlan.assetIds}:null}>
      <PlanTourObservation label={title} verified={currentTourPlan} error={startPlayError} saved={tourPlanSave} registryRevision={savedBasis.status==="verified"?savedBasis.revision:null}/>
      <WorldPlanSurfaceContext
        worldId={worldId}
        documentId={documentId}
        localDraftId={localDraftId}
        records={records}
        inventoryStatus={inventoryStatus}
        onOpenInventory={() => {
          if (!inventoryRequested.current) void loadPlanInventory().catch(() => undefined);
        }}
        onRetryInventory={() => { void loadPlanInventory().catch(() => undefined); }}
        rejected={canRecover}
        disabled={saving || (status !== "ready" && !canRecover)}
        onSelect={(nextId) => { void requestPlanSwitch(nextId); }}
        onNewPlan={() => { void requestPlanSwitch(null); }}
        toolbar={<div className="world-plan-context-toolbar" data-plan-toolbar-identity={editorIdentity} role="group" aria-label="Adventure controls">
        {status === "ready" && <AdventureToolboxAction buttonRef={toolboxLauncherRef}
          guidedControl={documentId && !fidelityBlocked && !recoveryConflict ? "image" : undefined} />}
        {status === "error" && <WorkspaceToolbox><RulesToolbox requireManagedWorld /></WorkspaceToolbox>}
          {cardsViewActive && focusedCardEditable && <CardSceneNavigation noun="card"
            scenes={navigationScenes} sceneId={navigationSceneId} onSelect={navigatePlanScene} />}
          {status === "ready" && <PlanDocumentNavbarControls
            titleInput={titleInput} title={title} titleDisabled={fidelityBlocked} saving={saving}
            saveDisabled={!canSavePlan}
            onTitleChange={documentActions.onTitleChange}
            saved={durableSaveState === "saved"} savedAt={lastSavedAt} retry={canRetrySave}
            onSave={canRetrySave
              ? () => { setAutoSavePaused(false); void saveRef.current(); } : documentActions.onSave} />}
          <span className={durableSaveState === "saved" ? "sr-only" : "world-plan-context-toolbar__save"}>
            {status === "error" ? <span role="status">Couldn’t load Adventure</span> : <DurableSaveStatus state={durableSaveState} savedAt={lastSavedAt} compact
              focusable={durableSaveState !== "saved"} />}
          </span>
          {(offerPlayPreparation || navigationScenes.length > 0) && documentId && worldId && (
            <SurfaceContextPopover title={offerPlayPreparation ? "Build from outline" : "Edit cards and choices"} className="surface-context-popover--wide"
              open={outlinePreview?.documentId === documentId && outlinePreview.worldId === worldId}
              onOpenChange={open => { if (!open) setOutlinePreview(null); }}
              trigger={<SurfaceNavbarIconButton icon="outline" className="plan-compact-action" showLabel label={offerPlayPreparation ? "Build from outline" : "Edit cards and choices"}
                aria-haspopup="dialog" aria-expanded={outlinePreview?.documentId === documentId && outlinePreview.worldId === worldId}
                aria-describedby={offerPlayPreparation && playPreparationNeedsEditor ? "world-plan-prepare-play-reason" : undefined}
                disabled={!editor || (offerPlayPreparation && playPreparationNeedsEditor) || structureProtectionRef.current}
                onClick={() => {
                  if (outlinePreview?.documentId === documentId && outlinePreview.worldId === worldId) {
                    setOutlinePreview(null);
                  } else if (editor && isCurrentEditTarget(true)) {
                    const titles = offerPlayPreparation ? previewPlanOutline(editor.state) : [];
                    setOutlinePreview({ documentId, worldId, state: editor.state, titles, routes: suggestOutlineRoutes(titles) });
                  }
                }} />}>
              {outlinePreview && offerPlayPreparation && (
                <>
                  <p>Review the suggested routes. Connect a final card only if you want it to lead to another card.</p>
                  <ol aria-label="Proposed cards">
                    {outlinePreview.titles.map((title, index) => (
                      <li key={index}>
                        <details>
                          <summary>{title}</summary>
                          <fieldset>
                            <legend>Connect this card to</legend>
                            {outlinePreview.titles.map((destination, target) => target === index ? null : (
                              <label key={target}>
                                <input type="checkbox" checked={outlinePreview.routes[index].includes(target)}
                                  onChange={event => {
                                    const checked = event.currentTarget.checked;
                                    setOutlinePreview(current => current && ({
                                      ...current,
                                      routes: current.routes.map((route, source) => source !== index ? route
                                        : checked ? [...route, target] : route.filter(id => id !== target)),
                                    }));
                                  }} />
                                {destination}
                              </label>
                            ))}
                          </fieldset>
                        </details>
                      </li>
                    ))}
                  </ol>
                  <button type="button" onClick={() => {
                    const active = editorRef.current;
                    if (!active || !isCurrentEditTarget(true) || structureProtectionRef.current) return;
                    try {
                      prepareUnstructuredPlanForPlay(active, outlinePreview.state, outlinePreview.routes);
                      setOutlinePreview(null);
                      setStartPlayError(null);
                      setMessage("Cards created from the outline.");
                    } catch (cause) {
                      setStartPlayError(cause instanceof Error ? cause.message : "Could not build cards from this outline.");
                      setOutlinePreview(null);
                    }
                  }}>Build cards from outline</button>
                </>
              )}
              {outlinePreview && !offerPlayPreparation && (
                <>
                  <p>Card order is the suggested order at the table. Connected routes are listed under each card.</p>
                  <ol aria-label="Plan cards">
                    {sceneEntries.map(({ id: sceneId, title: sceneTitle, paths }) => {
                      return (
                        <li key={sceneId}>
                          <button type="button" onClick={() => {
                            if (!isCurrentEditTarget(true)) return;
                            setOutlinePreview(null);
                            setSourceEditing(false);
                            navigatePlanScene(sceneId);
                          }}>{sceneTitle}</button>
                          <button type="button" aria-label={`Add a choice to ${sceneTitle}`}
                            disabled={composing || !editor?.isEditable || structureProtectionRef.current || fidelityBlocked}
                            onClick={() => {
                              if (openPlanScenePreparation(sceneId, "choice")) setOutlinePreview(null);
                            }}>Add a choice</button>
                          {!sourceEditing && <details>
                            <summary>Insert a card before {sceneTitle}</summary>
                            <form onSubmit={event => {
                              event.preventDefault();
                              const active = editorRef.current;
                              if (!active || !isCurrentEditTarget() || structureProtectionRef.current
                                || authoringHoldRef.current || sourceEditingRef.current || fidelityBlocked) return;
                              const title = String(new FormData(event.currentTarget).get("title") ?? "");
                              try {
                                const inserted = withPlanStructureEditing(active, () => insertSceneBeforeOutlineCard(active, sceneId, title));
                                setSceneNavigation({ identity: navigationIdentity, sceneId: inserted });
                                rememberPlanScene(inserted);
                                setDocumentSceneJump({ identity: editorIdentity, sceneId: inserted });
                                setOutlinePreview(null);
                                setStartPlayError(null);
                                setMessage("Card inserted before the selected card.");
                              } catch (cause) {
                                setOutlinePreview(null);
                                setStartPlayError(cause instanceof Error ? cause.message : "Could not insert this card.");
                              }
                            }}>
                              <label>New card title <input name="title" required maxLength={120} /></label>
                              <button type="submit" disabled={composing || !editor?.isEditable
                                || structureProtectionRef.current || fidelityBlocked}>Insert card</button>
                            </form>
                          </details>}
                          {paths.length > 0 && <ul aria-label="Connected routes">
                            {paths.map(path => (
                              <li key={JSON.stringify([path.optionId, path.targetId])}>{path.sceneTitle}</li>
                            ))}
                          </ul>}
                        </li>
                      );
                    })}
                  </ol>
                </>
              )}
            </SurfaceContextPopover>
          )}
          <WorkspaceTrashControl showTrash={false} worldId={worldId}
            current={documentId && revisionRef.current ? {kind:"document", id:documentId, title, surface:"plan", revision:revisionRef.current} : null}
            blocked={durableSaveState !== "saved" || startingPlay || pendingWriteRef.current !== null}
            onTrashed={() => {
              if (planTrashCacheBasis) clearTrashedPlanRecovery(worldId, planTrashCacheBasis, draftScope);
              window.location.assign(adventureHref("prep", new URLSearchParams({world:worldId})));
            }}
            />
          <AdventureTransport>
          {resumeRunHref && status === "ready" && !offerPlayPreparation
            ? <SurfaceNavbarIconButton ref={adventureNavigation?.focusTransport} icon="play" label="Resume play" className="world-plan-context-toolbar__start"
                disabled={savedPlanDirty} onClick={() => {
                  adventureNavigation?.requestTransportFocus("play");
                  navigatePrimaryAppHref(resumeRunHref);
                }} />
            : <SurfaceContextPopover title="Start Play" className="surface-context-popover--wide" open={sessionStart?.plan.document_id===documentId&&sessionStart?.plan.world_id===worldId} onOpenChange={open=>{if(!open)setSessionStart(null);}} align="end" trigger={<SurfaceNavbarIconButton ref={adventureNavigation?.focusTransport} icon="play"
            label={startingPlay ? "Verifying saved Plan…" : "Start Play"}
            className="world-plan-context-toolbar__start" data-testid="world-plan-start-play"
            data-guided-control={offerPlayPreparation ? undefined : "start-play"}
            aria-describedby={!offerPlayPreparation && status === "ready" && !canStartPlayFromSavedPlan && !startingPlay && documentId ? "world-plan-start-play-reason" : undefined}
            title={offerPlayPreparation ? "Build cards from the outline before starting Play."
              : canStartPlayFromSavedPlan ? "Start Play from this saved Plan" : "Save and reopen a clean, committed Plan before starting Play."}
            disabled={offerPlayPreparation || !canStartPlayFromSavedPlan || Boolean(sessionStart)}
            onClick={() => { void startPlayFromSavedPlan(); }} />}>
            {sessionStart?.plan.document_id === documentId && sessionStart.plan.world_id === worldId && <DeferredSessionStart verifiedWorldId={sessionStart.plan.world_id} initialPlanId={sessionStart.plan.document_id} verifiedPlan={sessionStart.plan} direct={sessionStart.direct} reuseExistingRun={!guidance?.tracking} onStarted={runId=>{
              adventureNavigation?.requestTransportFocus("play");
              const params=new URLSearchParams({world:sessionStart.plan.world_id,run:runId});window.history.pushState({},'',adventureHref("run", params));window.dispatchEvent(new PopStateEvent('popstate'));
            }}/>}
          </SurfaceContextPopover>}
          <SurfaceNavbarIconButton icon="reset" label="Reset to opening card" disabled={!navigationScenes.length}
            onClick={() => navigatePlanScene(navigationScenes[0]?.id ?? null)} />
          </AdventureTransport>
          {offerPlayPreparation && playPreparationNeedsEditor && (
            <span id="world-plan-prepare-play-reason" className="sr-only">Return to the editor to prepare the whole Plan.</span>
          )}
          {status === "ready" && documentId && !offerPlayPreparation && !canStartPlayFromSavedPlan && !startingPlay ? (
            <span id="world-plan-start-play-reason" className="sr-only" data-testid="world-plan-start-play-disabled">
              Save and reopen a clean, committed Plan before starting Play.
            </span>
          ) : null}
        </div>}
      />
      {sourcesSlot && createPortal(
        <section aria-label={sceneEncounterContext ? `Sources for ${navigationSceneTitle}` : "Plan sources"}>
          {sceneEncounterContext && askSlot && <button type="button" className="surface-context-action" onClick={() => {
            const target = { kind: "scene" as const, id: sceneEncounterContext.sceneId };
            selectPlayableTarget(selectableTargetKeys.has(worldPlanCardTargetKey(target)) ? target : null);
            closeToolbox();
            setPaneOpen(true);
          }}>Ask Buddy for sources</button>}
          {sceneCitationTarget && !guestBuildActive() && <PlanSavedSourcePicker key={cardScopeKey}
            worldId={worldId} target={sceneCitationTarget} />}
          {(!sceneEncounterContext || (!askSlot && (!sceneCitationTarget || guestBuildActive()))) &&
            <p>Open an editable card to add source passages.</p>}
        </section>, sourcesSlot)}
      {imagesSlot && createPortal(
        <section aria-label="Plan images">
          {!documentId && <p>Save the Plan to add images.</p>}
          {(fidelityBlocked || recoveryConflict) && <p>Resolve the Plan’s editing issue before adding images.</p>}
          {imageStudio.session && <p>Image Studio is already open.</p>}
        </section>, imagesSlot)}
      {imageStudio.session ? <DocumentImageStudio key={mediaIdentity} initialPrompt={imageStudio.session.prompt} initialView={imageStudio.session.view} position={imageStudio.session.position} bridge={mediaBridge} targetLabel="Plan" onClose={imageStudio.close} /> : null}
      {documentId&&status==='ready'&&<ConnectedPageReviewControl key={JSON.stringify([worldId,documentId])} surface="plan" worldId={worldId} documentId={documentId}/>}
      <PlanConversationDockAdapter contextLabel={focusTitle ? `${focusTitle} · Full saved Plan` : `${worldName} · Full saved Plan`} reader={(
      <main
        className="app-status world-owned-plan"
        data-testid="world-owned-plan"
        data-plan-surface-identity={editorIdentity}
        aria-labelledby="world-owned-plan-title"
      >
        <h1 id="world-owned-plan-title" className="sr-only">
          {documentId ? title || "Untitled Adventure" : "New Adventure"}
        </h1>
        {cardHint && !handedOffSceneId && currentCardProjection.status === "ready"
          ? <p role="status">The linked card is unavailable in this draft.{cardsViewActive && navigationSceneId
            ? ` Showing ${navigationSceneTitle}.` : ""}</p>
          : sceneNavigationNotice?.identity === navigationIdentity && currentCardProjection.status === "ready"
          && !navigationScenes.some(scene => scene.id === sceneNavigationNotice.sceneId)
          ? <p role="status">The previous card is no longer in this draft.{cardsViewActive && navigationSceneId
            ? ` Showing ${navigationSceneTitle}.` : ""}</p> : null}
        {startPlayError ? <p role="alert" data-testid="world-plan-start-play-error">{startPlayError}</p> : null}
        {sceneCueTarget?.kind === "roll-table" && <PreparedRollTableForm onCancel={closeSceneCueInsert}
          onInsert={draft => completeSceneCueInsert((active, basis) => insertPreparedRollTable(active, basis, draft))} />}
        {sceneCueTarget?.kind === "statblock" && <SavedSceneStatblockPicker key={worldId} worldId={worldId}
          onCancel={closeSceneCueInsert}
          onInsert={(label, target) => completeSceneCueInsert((active, basis) =>
            insertSavedSceneStatblock(active, basis, worldId, label, target))} />}
        {sceneCueTarget?.kind === "world-reference" && <SceneWorldReferencePicker key={editorIdentity} worldId={worldId}
          onCancel={closeSceneCueInsert}
          onInsert={(pin, nodeId, label) => completeSceneCueInsert((active, basis) =>
            insertSceneWorldReference(active, basis, worldId, pin, nodeId, label))} />}
        {forkRequest && documentId && documentId === initialDocumentId ? <KeepSessionForkPanel
          key={`${worldId}:${documentId}:${forkRequest.runId}:${forkRequest.forkId}`}
          worldId={worldId} documentId={documentId} runId={forkRequest.runId} forkId={forkRequest.forkId} scenes={navigationScenes}
          disabledReason={sourceEditing ? "Return to the editor to add this fork."
            : !editor || status !== "ready" || structureProtectionRef.current ? "Wait for the Plan to be ready to edit." : null}
          onKeep={fork=>{
            const active = editorRef.current;
            if (!active || !isCurrentEditTarget() || structureProtectionRef.current || authoringHoldRef.current
              || sourceEditingRef.current) throw new Error("Open the intended editable Plan first.");
            const issues=getLiveFidelityWarnings(active.getJSON());
            if (issues.length) throw new Error(markdownFidelityWarningText(issues));
            return withPlanStructureEditing(active, () => keepPlayedFork(active, fork));
          }} /> : null}
        {documentId && canAddOpeningScene ? (
          <section aria-label="Add opening card">
            <p>Add a card to use card notes and other Play tools with these notes.</p>
            <button type="button" disabled={!editor || sourceEditing || composing || cardsViewActive || structureProtectionRef.current}
              onClick={() => {
                const active = editorRef.current;
                if (!active || !isCurrentEditTarget(true) || structureProtectionRef.current) return;
                try {
                  addOpeningSceneToSingleBeat(active, active.state);
                  setStartPlayError(null);
                  setMessage("Opening card added. When saving finishes, start a new session to use it.");
                } catch (cause) {
                  setStartPlayError(cause instanceof Error ? cause.message : "Could not add an opening Scene.");
                }
              }}>Add opening card</button>
            {(sourceEditing || composing || cardsViewActive) && <p>Return to the editor to prepare the whole Plan.</p>}
          </section>
        ) : null}
        {createUncertain ? (
          <section role="alert">
            <p>Buddy could not verify this first save. Open a saved Plan to restore the text, or discard the recovered draft.</p>
            <button type="button" onClick={() => void refreshSavedPlans()} disabled={saving || status !== "ready"}>Refresh Saved Adventures</button>
            <button type="button" onClick={discardUncertainDraft} disabled={saving || status !== "ready"}>Discard recovered draft</button>
          </section>
        ) : null}
        {uncertainCreateDraft && !createUncertain ? (
          <section role="status" aria-label="Recovered Plan draft">
            <p>An unsaved draft from an uncertain Plan creation is preserved separately. It has not been assumed to belong to the selected Plan.</p>
            {documentId ? <button type="button" onClick={restoreUncertainDraftIntoSelectedPlan} disabled={saving || status !== "ready" || composing || !!visualDraft}>Restore recovered draft into this Plan</button> : null}
            <button type="button" onClick={discardUncertainDraft} disabled={saving || status !== "ready"}>Discard recovered draft</button>
          </section>
        ) : null}
        {recoveryConflict ? (
          <section role="alert">
            <p>The server Plan changed while a local draft was pending. Your local text is preserved, but cannot overwrite the newer server version silently.</p>
            <button type="button" onClick={useServerVersion}>Use saved Plan version</button>
          </section>
        ) : null}
        {visualDraft && status === "ready" && (volatileDraft
          ? <p role="alert">Browser storage is unavailable. Keep this tab open and copy your text before leaving.</p>
          : !visualDraft.unfinishedBreak && <p role="status">
              Your draft is on this device. World autosave will resume when the formatting is supported. {visualDraft.issue}{" "}
              <button type="button" className="plan-outline-mode" onClick={() => {
                if (editor && editorRef.current === editor && isCurrentEditTarget(true)) updateVisualDraft(editor.getJSON(), editor);
              }}>Retry conversion</button>
            </p>)}
        {fidelityWarnings.length ? (
          <section role="alert" aria-label="Markdown preservation warning">
            <p>This Plan contains Markdown the editor cannot safely preserve. Visual editing and autosave are paused to protect the saved text. Use Repair Markdown to resolve these constructs; the original and local recovery copy remain unchanged.</p>
            <ul>{fidelityWarnings.map((warning, index) => <li key={`${index}:${warning}`}>{warning}</li>)}</ul>
          </section>
        ) : null}

        {(fidelityBlocked || sourceEditing) && status === "ready" && !composing && !cardsViewActive && (
          <button type="button" onClick={() => {
            setSourceEditing(!sourceEditing);
            if (!sourceEditing) setEditorGeneration(value => value + 1);
          }}>{sourceEditing ? "Finish Markdown repair" : "Repair Markdown"}</button>
        )}
        {planEditorControls && <MarkdownEditorToolbar model={planEditorControls} aria-label="Adventure document controls" />}
        {status === "loading" ? <p role="status">Loading World Plan…</p> : null}
        <div className="plan-cards-workspace" hidden={status !== "ready"}
          data-plan-view={cardsViewActive ? "cards" : sourceEditing ? "source" : "document"}>
          {status === "ready" ? <PlanCardDeck key={editorMount} flowMemoryKey={documentId ? `adventure-flow:${worldId}:${documentId}` : undefined} visible={true} entries={sceneEntries}
            sceneId={navigationSceneId} onSelect={navigatePlanScene}
            outline={focusedCardEditable && navigationSceneId ? {
              disabled: !canEditOutline,
              onAdd: () => insertCard(navigationSceneId, "after"),
              onRename: startRename,
              editingGroup: renameItem?.kind === "beat" ? { id: renameItem.id, input: titleEditor } : undefined,
              onMenu: (event, id) => {
                if (!canEditOutline || !editor) return;
                event.preventDefault();
                setOutlineMenu({ id, doc: editor.state.doc, x: Math.max(4, Math.min(event.clientX, window.innerWidth - 220)),
                  y: Math.max(4, Math.min(event.clientY, window.innerHeight - 240)) });
              },
            } : undefined}
            onOpenFlowScene={sceneId => {
              if (!isCurrentEditTarget(true)) return;
              setSourceEditing(false);
              navigatePlanScene(sceneId);
            }}
            onInsertOnPath={!sourceEditing && editor && !structureProtectionRef.current
              ? (optionId, targetId, title) => {
                const active = editorRef.current;
                if (!active || !isCurrentEditTarget() || structureProtectionRef.current || authoringHoldRef.current
                  || sourceEditingRef.current) throw new Error("Open the intended editable Plan Document first.");
                const issues = getLiveFidelityWarnings(active.getJSON());
                if (issues.length) throw new Error(markdownFidelityWarningText(issues));
                const sceneId = withPlanStructureEditing(active, () => insertSceneOnPlanPath(active, optionId, targetId, title));
                setSceneNavigation({ identity: navigationIdentity, sceneId });
                rememberPlanScene(sceneId);
                setDocumentSceneJump({ identity: editorIdentity, sceneId });
              } : undefined} /> : null}
        <div
          className="world-plan-document-view"
          data-testid="world-plan-document-view"
          role={cardsViewActive && focusedCardEditable ? "region" : undefined}
          aria-label={cardsViewActive && focusedCardEditable ? "Focused card" : undefined}
          hidden={cardsViewActive && !focusedCardEditable}
          aria-hidden={cardsViewActive && !focusedCardEditable}
        >
          {sourceEditing && !composing ? <PlanMarkdownSource value={splitLeadingYamlFrontmatter(markdown).markdown} disabled={status !== "ready"}
            onChange={body => {
              const next = preserveLeadingYamlFrontmatter(markdownRef.current, body);
              if (presentationRef.current || !isCurrentEditTarget(true) || next === markdownRef.current) return;
              markdownRef.current = next;
              const generation = ++editGenerationRef.current;
              const pendingRecovery = (pendingWriteRef.current !== null || authoringHoldRef.current !== null) && !savingRef.current;
              setAutoSavePaused(pendingRecovery);
              setMarkdown(next);
              persistEditorDraft(titleRef.current, next, generation);
              setEditorGeneration(value => value + 1);
              if (!pendingRecovery) setError(null);
              setMessage(null);
            }} /> : null}
          <div className={status === "ready" && !sourceEditing ? "world-plan-context-layout has-scene-context" : "world-plan-context-layout"}>
          <div className="world-plan-visual-editor" hidden={sourceEditing && !cardsViewActive}>
          <div className="plan-card-tools">
          {!markdown && !layout && !composing && !sourceEditing && (
            <button type="button" className="plan-outline-mode" disabled={structureProtectionRef.current}
              onClick={() => {
                if (!isCurrentEditTarget() || markdownRef.current || authoringHoldRef.current) return;
                setOutlineMount(starter ? `${worldId}:${editorGeneration + 1}` : null);
                setEditorGeneration(value => value + 1);
              }}>{starter ? "Import outline" : "Start with a card"}</button>
          )}
        {focusedCardEditable && navigationSceneId && !sourceEditing && !composing && playableStructure.status === "ready"
          && playableStructure.index.scenes.some(scene => scene.sceneId === navigationSceneId) && (
          <section className="plan-scene-encounter-entry" aria-label={`Prepare ${navigationSceneTitle}`}>
            {sceneEncounterContext && !guestBuildActive() && <CardCombatLink context={sceneEncounterContext}/>}
            <SceneChoiceForm key={editorMount + navigationSceneId} onClose={() => setChoiceFormSceneId(null)} scenes={navigationScenes}
              openRequested={choiceFormSceneId === navigationSceneId}
              disabled={!editor?.isEditable || saving || structureProtectionRef.current || fidelityBlocked}
              onSave={(label, outcomes) => {
                const active = editorRef.current;
                if (!active || active !== editor || !isCurrentEditTarget() || structureProtectionRef.current
                  || authoringHoldRef.current || sourceEditingRef.current) throw new Error("Open the intended editable Plan Document first.");
                const issues = getLiveFidelityWarnings(active.getJSON());
                if (issues.length) throw new Error(markdownFidelityWarningText(issues));
                withPlanStructureEditing(active, () => addConnectedSceneChoice(active, active.state, navigationSceneId, label, outcomes));
                setMessage("Choice added. Follow either outcome in Flow outline.");
              }} />
          </section>
        )}
          </div>
          {canComposeLayout ? (
            <button type="button" disabled={saving || recoveryConflict || autoSavePaused}
              onClick={() => { setComposing(true); }}>Compose layout</button>
          ) : null}
          {composing && !cardsViewActive && !sourceEditing ? (
            <>
              {!presentation && !serverPresentationRef.current && !savedPlanDirty ? (
                <button type="button" disabled={saving || !!visualDraft} onClick={() => { setComposing(false); }}>Exit layout editing</button>
              ) : null}
              <PageComposerTools editor={editor}
                disabledReason={status !== "ready" || saving || recoveryConflict || fidelityBlocked
                  ? "Recover the Plan before editing its layout." : null} />
            </>
          ) : null}
          {deleting && deletion && createPortal(
            <dialog className="plan-delete-card" aria-label="Delete card"
              ref={node => { if (node && !node.open) node.showModal?.(); }}
              onCancel={() => setDeletion(null)}>
              <strong>Delete “{deleting.title}”?</strong>
              <p>{deleting.kind === "beat" ? "This removes this parent and all its cards and choices." : "This removes the card and its choices."}
                {(deleting.kind === "beat" ? navigationScenes.every(item => item.parentId === deleting.id)
                  : !navigationScenes.some(item => item.id !== deleting.id && item.parentId === deleting.parentId))
                  && " A blank card will take its place."}</p>
              <button type="button" autoFocus onClick={() => setDeletion(null)}>Cancel</button>
              <button type="button" onClick={() => {
                setDeletion(null);
                editOutline(active => {
                  if (active.state.doc !== deletion.doc) throw new Error("The adventure changed. Try again.");
                  selectAfterEdit(deleteOutlineCard(active, deleting.id, navigationSceneId));
                });
              }}>Delete card</button>
            </dialog>, document.body)}
          {outlineMenu && canEditOutline && editor && editor.state.doc === outlineMenu.doc && createPortal(
            <div className="editor-block-context-menu" role="menu" aria-label="Outline actions"
              style={{ left: outlineMenu.x, top: outlineMenu.y, maxHeight: window.innerHeight - outlineMenu.y - 4 }}
              onBlur={event => { if (!event.currentTarget.contains(event.relatedTarget)) setOutlineMenu(null); }}
              onKeyDown={event => {
                if (event.key === "Escape") { setOutlineMenu(null); editor.view.focus(); }
                if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                  event.preventDefault();
                  const items = Array.from(event.currentTarget.querySelectorAll("button"));
                  const index = items.indexOf(event.target as HTMLButtonElement);
                  items[(index + (event.key === "ArrowDown" ? 1 : -1) + items.length) % items.length]?.focus();
                }
              }}>
              {outlineActions.map(({label, run}, index) => <button key={label} type="button" role="menuitem"
                autoFocus={index === 0} onClick={() => { setOutlineMenu(null); run(); }}>{label}</button>)}
            </div>, document.body)}
          {sceneButtonForm && focusedCardEditable && navigationSceneId && (
            <form key={sceneButtonForm.option?.id ?? "add"} className="plan-card-path-insert" aria-label={sceneButtonForm.option ? "Edit card link label" : "Add card link"} onSubmit={event => {
              event.preventDefault();
              const active = editorRef.current;
              if (!active || !isCurrentEditTarget() || structureProtectionRef.current || authoringHoldRef.current
                || sceneButtonForm.scope !== cardScopeEpoch.current || !active.state.doc.eq(sceneButtonForm.doc)) {
                setSceneButtonForm(null);
                setCardEditNotice("The card changed. Right-click it again to add a button.");
                return;
              }
              const fields = new FormData(event.currentTarget);
              try {
                const label = String(fields.get("label") ?? "");
                if (sceneButtonForm.option) renameCardSceneButton(active, navigationSceneId, sceneButtonForm.option.id, label);
                else addCardSceneButton(active, navigationSceneId, label, String(fields.get("destination") ?? ""));
                setSceneButtonForm(null);
                setCardEditNotice(null);
                active.commands.focus();
              } catch (error) {
                setCardEditNotice(error instanceof Error ? error.message : "Could not add the card link.");
              }
            }}>
              <label>Button label <input autoFocus name="label" defaultValue={sceneButtonForm.option?.label ?? ""} required maxLength={120} /></label>
              {!sceneButtonForm.option && <label>Destination card <select name="destination" defaultValue="" required>
                <option value="" disabled>Choose a card</option>
                {navigationScenes.filter(scene => scene.id !== navigationSceneId).map(scene => (
                  <option key={scene.id} value={scene.id}>{scene.title}</option>
                ))}
              </select></label>}
              <button type="submit">{sceneButtonForm.option ? "Save label" : "Add button"}</button>
              <button type="button" onClick={() => { setSceneButtonForm(null); editor?.commands.focus(); }}>Cancel</button>
            </form>
          )}
          {citationInspection?.identity === citationViewIdentity && !sourceEditing && (
            <SavedTextCitation key={citationInspection.refId} worldId={worldId}
              refId={citationInspection.refId} label={citationInspection.label} onClose={() => {
                setCitationInspection(null);
                if (citationInspection.trigger.isConnected) citationInspection.trigger.focus();
              }} />
          )}
          <PlanSurfaceCanvasFrame
            className="world-owned-plan__canvas"
            beforeEditor={renameItem && renameItem.id === navigationSceneId ? titleEditor
              : focusedCardEditable && navigationSceneId && rawTitle && cardDisplayName("scene", rawTitle) !== rawTitle
                ? <button type="button" className="plan-placeholder-title" onClick={() => startRename(navigationSceneId)}>{navigationSceneTitle}</button>
                : null}
            onPaperMouseDown={event => {
              if (event.button !== 0 || event.shiftKey || event.ctrlKey || event.metaKey || event.altKey
                || !focusedCardEditable || !editor || !navigationSceneId || !isCurrentEditTarget(true)
                || editor !== editorRef.current || recoveryConflict || fidelityBlocked || authoringHoldRef.current) return;
              if (focusCardTail(editor, navigationSceneId, event.target, event.clientY)) {
                event.preventDefault();
                event.stopPropagation();
              }
            }}
            onEditorClick={event => {
              if (navigationSceneId && event.target instanceof Element && event.target.closest(".plan-card-title")) startRename(navigationSceneId);
            }}
            cardLayout
            testId="world-owned-plan-editor"
            identityLabel={cardsViewActive ? "" : documentId ? "Adventure editor" : "Unsaved Adventure draft"}
            themeId="mireward-runbook"
          >
            <EditablePlanCitationContext.Provider value={reference => {
              if (isCurrentEditTarget(true) && !sourceEditingRef.current) {
                setCitationInspection({ identity: citationViewIdentity, ...reference });
              }
            }}>
            <MarkdownEditorCore
              editorBlockContextMenu
              sceneActions={canEditOutline && navigationSceneId ? {
                scope: cardScopeKey, actions: sceneActionsFor(navigationSceneId),
              } : undefined}
              addContextSceneButton={focusedCardEditable && playableStructure.status === "ready" && navigationScenes.length > 1
                && !structureProtectionRef.current && !fidelityBlocked && !authoringHoldRef.current ? position => {
                  if (editor && isCurrentEditTarget() && planCardSelectionAllowed(editor, position)) {
                    setSceneButtonForm({ scope: cardScopeEpoch.current, doc: editor.state.doc });
                  }
                } : undefined}
              openContextImage={documentId && status === "ready" && !fidelityBlocked && !recoveryConflict && !imageStudio.session
                ? (view, position) => { imageStudio.open("", view, position); } : undefined}
              content={visualDraft?.doc ?? editorContent}
              documentKey={editorMount}
              editable={status === "ready" && !fidelityBlocked && (!composing || (!saving && !recoveryConflict))}
              extensions={documentEditingExtensions}
              onEditorChange={setCurrentEditor}
              dataTestId="world-owned-plan-markdown-editor"
              onUpdate={(json: JSONContent, updatedEditor: Editor, meta) => {
                if (!meta.programmatic && !switchingDocumentRef.current && status === "ready" && updatedEditor === editorRef.current && isCurrentEditTarget(true)) {
                  updateVisualDraft(json, updatedEditor, focusedCardEditable);
                }
              }}
            >
              {(editor) => <EditorContent editor={editor} aria-label="Markdown plan" />}
            </MarkdownEditorCore>
            </EditablePlanCitationContext.Provider>
          </PlanSurfaceCanvasFrame>
          </div>
          <div id={contextRailId} className="world-plan-context-rail">
          {status === "ready" && !sourceEditing && <RailResizeHandle label="Resize Adventure context" owner=".world-plan-context-layout"
            property="--context-width" edge="left" min={176} />}
          {status === "ready" && !sourceEditing && <PlanContextPanel title="Adventure context" worldId={worldId}
            content={planContextEntries(cardProjectionDocument.content ?? [])}
            onRemove={editor?.isEditable ? reference => {
              const active = editorRef.current;
              if (!active || !isCurrentEditTarget() || structureProtectionRef.current || fidelityBlocked
                || authoringHoldRef.current) return;
              try {
                updatePlanContextReference(active, reference, "remove");
                setCardEditNotice(null);
              } catch (cause) {
                setCardEditNotice(cause instanceof Error ? cause.message : "Could not remove the World reference.");
              }
            } : undefined}
            controls={editor?.isEditable && (!cardsViewActive || focusedCardEditable) ? <WorldContextPicker key={editorIdentity} worldId={worldId} collapsible
              onAdd={(pin, nodeId, label, role) => {
                const active = editorRef.current;
                if (!active || !isCurrentEditTarget() || structureProtectionRef.current || fidelityBlocked
                  || authoringHoldRef.current || pin.managed_world_id !== worldId
                  || pin.scope_mode !== "world" || pin.campaign_id !== null) {
                  throw new Error("Choose an object from the open Plan’s World.");
                }
                updatePlanContextReference(active, { nodeId, label, role }, "add");
                setCardEditNotice(null);
              }} /> : undefined} />}
          {focusedCardEditable && navigationScenes.filter(scene => scene.id === navigationSceneId).map(scene => (
            <PlanContextPanel key={scene.id} title="Card context" content={scene.bodyContent} worldId={worldId} onRemove={editor?.isEditable ? reference => {
              const active = editorRef.current;
              if (!active || !isCurrentEditTarget() || structureProtectionRef.current || fidelityBlocked
                || authoringHoldRef.current) return;
              try {
                removeSceneContextReference(active, scene.id, reference);
                setCardEditNotice(null);
              } catch (cause) {
                setCardEditNotice(cause instanceof Error ? cause.message : "Could not remove the World reference.");
              }
            } : undefined} controls={editor?.isEditable && documentId ? (
              <WorldContextPicker worldId={worldId} collapsible onAdd={(pin, nodeId, label, role) => {
                const active = editorRef.current;
                if (!active || !isCurrentEditTarget() || structureProtectionRef.current || fidelityBlocked
                  || authoringHoldRef.current) throw new Error("Reopen the editable Plan before adding a reference.");
                addSceneContextReference(active, scene.id, worldId, pin, nodeId, label, role);
              }} />
            ) : undefined} />
          ))}
          {status === "ready" && !sourceEditing && worldId && documentId && navigationSceneId &&
            (cueSourceRevision !== null || keepSavingCueScene) &&
            <SceneLooseEndPins worldId={worldId} surface="prep" workId={documentId} sceneId={navigationSceneId}
              sourceRevision={saving ? null : cueSourceRevision} />}
          </div>
          </div>
        </div>
        <div className="plan-cards-workspace__reader" hidden={!cardsViewActive || focusedCardEditable}>
          {documentId && cardsViewActive && !focusedCardEditable ? <ActivatingWorldPlanCards
            key={editorIdentity}
            sceneId={navigationSceneId}
            worldId={worldId}
            documentId={documentId}
            document={cardProjectionDocument}
            markdown={markdown}
            sourceWarnings={fidelityWarnings}
            basis={savedBasis}
            isDirty={cardProjectionDirty}
            editableTargetKeys={editableTargetKeys}
            selectedEditTarget={selectedPlayableEditTarget?.target ?? null}
            onSelectEditTarget={selectPlayableEditTarget}
            selectionStale={selectedPlayableTargetStale}
          /> : null}
          </div>
        </div>
        {cardEditNotice ? <p role="status">{cardEditNotice}</p> : null}
        {refreshNotice && <p role="status">{refreshNotice}</p>}
        {message ? <p role="status">{message}</p> : null}
        {error ? <p role="alert">{error}</p> : null}
        {status === "error" ? <button type="button" onClick={retryPlanLoad}>Retry Plan load</button> : null}
      </main>
      )}>
      {(presentationHosts) => <WorldPlanConversationRegistration
        localPlanDraftKey={localPlanDraftKey}
        readWorkingTarget={readWorkingTarget}
        cardDraft={cardDraft}
        presentationHosts={presentationHosts}
        sceneCitationTarget={sceneCitationTarget}
        worldId={worldId}
        worldName={worldName}
        documentId={documentId}
        surfaceInstanceId={surfaceIdentity.instanceKey}
        revision={revisionRef.current}
        editBridge={documentId ? worldPlanEditBridge : null}
        draftGeneration={editGenerationRef.current}
        selectionGeneration={selectionGeneration}
        snapshotPin={savedBasis.status === "verified" ? savedBasis.pin : undefined}
        visibleScene={canDiscussCard && navigationSceneId ? navigationSceneId : undefined}
        currentGeneration={() => editGenerationRef.current}
        displayedSavedScene={cardsViewActive && focusedCardEditable && navigationSceneId && !savedPlanDirty
          && selectableTargetKeys.has(worldPlanCardTargetKey({kind:"scene",id:navigationSceneId}))
          ? navigationSceneId : undefined}
        savedDirty={savedPlanDirty}
        pageReady={status === "ready"}
        saveInFlight={saving || pendingWriteRef.current !== null}
        imagePromptHost={{
          unavailableReason: imageStudio.session ? "Close the current Image Studio before opening another prompt."
            : !documentId || status !== "ready" || fidelityBlocked || recoveryConflict ? "Reopen a ready Plan to use this image prompt." : null,
          open: (prompt) => {
            if (!imageStudio.open(prompt)) return false;
            setSourceEditing(false);
            return true;
          },
        }}
        sectionScopeKey={cardScopeKey}
        playableTarget={selectedPlayableTarget?.target ?? null}
        playableTargetBasis={selectedPlayableTarget ? {
          revision: selectedPlayableTarget.revision,
          contentSha256: selectedPlayableTarget.contentSha256,
        } : null}
        playableTargetStale={selectedPlayableTargetStale}
        onClearPlayableTarget={() => setSelectedPlayableTarget(null)}
        playableEditTarget={selectedPlayableEditTarget ? {
          ...selectedPlayableEditTarget.target,
          generation: selectedPlayableEditTarget.generation,
        } : null}
        playableEditTargetGeneration={playableEditTargetGeneration}
        playableEditTargetStale={selectedPlayableEditTargetStale}
        playableEditTargetDirty={cardProjectionDirty}
        editorSelectionActive={Boolean(editor && !editor.state.selection.empty)}
        playableTargetLabel={cardTargetLabel(selectedPlayableTarget?.target ?? null)}
        playableEditTargetLabel={cardTargetLabel(selectedPlayableEditTarget?.target ?? null)}
        onSavePlan={() => {
          const current = worldEditStateGetterRef.current();
          if (current.documentId === documentId && current.worldId === worldId
            && (titleRef.current !== serverTitleRef.current || markdownRef.current !== serverMarkdownRef.current
              || presentationFingerprint(presentationRef.current) !== presentationFingerprint(serverPresentationRef.current))) documentActions.onSave();
        }}
        savePlanEnabled={savedPlanDirty && canSavePlan}
        onClearPlayableEditTarget={clearPlayableEditTarget}
      />}
      </PlanConversationDockAdapter>
    </TourImageProvider>
    </WorldPlanGraphReferenceActivationProvider>
  );
}
