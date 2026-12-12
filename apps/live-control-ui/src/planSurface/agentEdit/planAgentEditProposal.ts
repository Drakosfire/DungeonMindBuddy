import {exportPlanCardMarkdown, planCardRange, planCardScopeKey, planCardSelectionAllowed} from "../planCardEditing";
import {planRootBoundaryPosition} from './planPlacementCatalog';
import { isTableCaptionAt } from '../../tiptap/markdown/tableCaption';
import type {PlanAuthoringCapture, PlanOriginalAuthoringCapture, PlanPlacementCatalog, PlanReviewApplication, PlanAuthoringReview} from "../../api/planAuthoringReviewApi";
import type { PlanComposedSnapshot, PlanSlotBoundaryCapture, PlanSlotParagraph } from "../../api/planAuthoringReviewApi";
import { presentationFingerprint, projectPresentation, type PagePresentation } from "../../tiptap/pageComposer/presentation";
import { PAGE_COMPOSER_EXTENSIONS } from "../../tiptap/pageComposer/PageRow";
import { Editor, type JSONContent } from "@tiptap/core";
import { TextSelection } from "@tiptap/pm/state";
import { Fragment } from "@tiptap/pm/model";
import { closeHistory } from "@tiptap/pm/history";
import type { MarkdownSourceLineTarget } from "../../markdownReader/MarkdownDocumentReader";

import type {
  PlanDocumentEditProposalRequest,
  PlanDocumentEditProposalResponse,
  WorldPlanDocumentEditProposalRequest,
  WorldPlanDocumentEditProposalResponse,
  WorldPlanSelectionAnchorV1,
} from "../../api/types";
import { CALLOUT_KINDS, tiptapJsonToSemanticMarkdown } from "../../tiptap/markdown/calloutMarkdown";
import { markdownToTiptapDoc } from "../../tiptap/markdown/markdownToTiptap";
import { semanticMarkdownSerializationDiagnostics } from "../../tiptap/markdown/semanticMarkdownSafety";
import { preserveLeadingYamlFrontmatter, splitLeadingYamlFrontmatter, stripLeadingYamlFrontmatter } from "../../tiptap/markdown/stripLeadingYamlFrontmatter";
import {
  formatPlayableElementMarker,
  validatePlayableHeadingAttrs,
  validatePlayableOptionItemAttrs,
} from "../../tiptap/playable/playableElementIdentity";
import { DEFAULT_MARKDOWN_EDITOR_EXTENSIONS } from "../../tiptap/MarkdownEditorCore";
import { planSectionTargetForSelection, planSectionTargets, type PlanSectionTarget } from "./planSectionTarget";
import {
  playableBodyProtectedStructureMatches,
  resolvePlayableBodyTarget,
  samePlayableBodyTarget,
  type CapturedPlayableBodyRange,
  type PlayableBodyTarget,
} from "./planPlayableBodyTarget";

export interface PlanEditEditorState {
  editor: Editor | null;
  documentId: string;
  worldId: string | null;
  session: number;
  baseRevision: number | null;
  baseContentSha256: string | null;
  sourceMarkdown: string;
  canEdit: boolean;
}

export interface CapturedPlanEditTarget {
  editor: Editor;
  request: Omit<PlanDocumentEditProposalRequest, "instruction" | "conversation_history">;
  from: number;
  to: number;
  editorJson: string;
  selectionJson: string;
  wholeBulletItem?: {
    listFrom: number;
    listTo: number;
    precedingItems: JSONContent[];
    followingItems: JSONContent[];
  };
}

export interface AdmittedPlanEditProposal {
  response: PlanDocumentEditProposalResponse;
  content: JSONContent[];
  canonicalMarkdown: string;
}

export interface PlanEditBridge {
  capture: () => Promise<CapturedPlanEditTarget>;
  apply: (captured: CapturedPlanEditTarget, admitted: AdmittedPlanEditProposal) => Promise<void>;
}

export interface WorldPlanEditEditorState {
  editor: Editor | null;
  documentId: string | null;
  worldId: string | null;
  baseRevision: number | null;
  baseContentSha256: string | null;
  sourceMarkdown: string;
  draftGeneration: number;
  selectionGeneration: number;
  playableTarget?: PlayableBodyTarget | null;
  playableTargetGeneration?: number;
  playableTargetStale?: boolean;
  currentSceneTarget?: PlayableBodyTarget | null;
  currentSceneTargetStale?: boolean;
  playableTargetSource?: "manual" | "scene" | "selection";
  playableTargetLabel?: string;
  currentSceneTargetLabel?: string;
  canEdit: boolean;
  composedAuthoring?: {saved: PagePresentation; draft: PagePresentation};
}

export interface CapturedWorldPlanEditTarget {
  editor: Editor;
  request: Omit<WorldPlanDocumentEditProposalRequest, "idempotency_key" | "instruction" | "conversation_history" | "target_kind"> & {
    target_kind: WorldPlanDocumentEditProposalRequest['target_kind'] | 'insert_at_boundary' | 'insert_at_slot_boundary';
  };
  from: number;
  to: number;
  editorJson: string;
  selectionJson: string;
  draftGeneration: number;
  selectionGeneration: number;
  playableTargetGeneration?: number;
  playableTargetSource?: "manual" | "scene" | "selection";
  playableTargetLabel?: string;
  playableBodyTarget?: CapturedPlayableBodyRange;
  rootBoundary?: number;
  slotCapture?: PlanSlotBoundaryCapture;
  wholeBulletItem?: CapturedPlanEditTarget["wholeBulletItem"];
  sectionTarget?: CapturedWorldPlanSectionTarget;
}

export interface WorldPlanProtectedStructureEntry {
  kind: "playable-marker" | "graph-reference" | "horizontal-rule";
  identity: string;
  headingPath: Array<{ level: number; ordinal: number }>;
}

export interface CapturedWorldPlanSectionTarget {
  id: string;
  heading: string;
  level: number;
  rootNodeStart: number;
  rootNodeEnd: number;
  applyFrom: number;
  applyTo: number;
  applyRootStartIndex: number;
  applyRootEndIndex: number;
  protectedInventory: WorldPlanProtectedStructureEntry[];
  fullDocumentInventory: WorldPlanProtectedStructureEntry[];
  roundTripPrefix: JSONContent[];
  roundTripSuffix: JSONContent[];
}

type PlanEditApplicationIdentity=Pick<WorldPlanDocumentEditProposalResponse,"document_id"|"world_id"|"draft_sha256"|"action_id">;
export interface AdmittedWorldPlanEditProposal<Response extends PlanEditApplicationIdentity=WorldPlanDocumentEditProposalResponse> {
  response: Response;
  content: JSONContent[];
  canonicalMarkdown: string;
}

export interface WorldPlanEditAgentBinding {
  mounted: boolean;
  verifiedWorldId: string | null;
  activeThreadId: string | null;
  scope: {
    campaignId: string;
    surfaceId: string | null;
    sessionNumber: number | null;
    documentId: string | null;
  } | null;
}

export interface ExpectedWorldPlanEditAgentBinding {
  worldId: string;
  documentId: string;
  threadId: string;
  namespace: string;
}

export interface PlanAuthoringIdentity {idempotencyKey:string;conversationId:string;pointerRevision:number}
export interface CapturedPlanAuthoringTarget {capture:PlanAuthoringCapture;target:CapturedWorldPlanEditTarget}
export interface WorldPlanEditBridge {
  freezeComposedAuthoring?: () => Promise<((identity: PlanAuthoringIdentity) => PlanComposedSnapshot) | null>;
  inspectComposedAuthoring?: (capture: PlanSlotBoundaryCapture, applicationId?: string) => CapturedPlanAuthoringTarget;
  captureAuthoring?: (identity:PlanAuthoringIdentity,applicationId?:string)=>Promise<CapturedPlanAuthoringTarget>;
  sealAuthoring?: (target:CapturedWorldPlanEditTarget,identity:PlanAuthoringIdentity)=>Promise<PlanAuthoringCapture>;
  capturePlacementCatalog?: (target:CapturedWorldPlanEditTarget,capture:PlanOriginalAuthoringCapture)=>Promise<PlanPlacementCatalog>;
  captureAuthoringAt?: (position:number,identity:PlanAuthoringIdentity)=>Promise<CapturedPlanAuthoringTarget>;
  restoreAuthoring?: (capture:PlanAuthoringCapture,identity:PlanAuthoringIdentity)=>Promise<CapturedPlanAuthoringTarget>;
  prepareAuthoring?: (target:CapturedWorldPlanEditTarget,markdown:string,actionId:string,
    expected:ExpectedWorldPlanEditAgentBinding,binding:()=>WorldPlanEditAgentBinding)=>Promise<PreparedPlanAuthoringApplication>;
  saveAuthoring?: (target:CapturedWorldPlanEditTarget,prepared:PreparedPlanAuthoringApplication,
    application:PlanReviewApplication,expected:ExpectedWorldPlanEditAgentBinding,binding:()=>WorldPlanEditAgentBinding,
    commit:()=>Promise<PlanAuthoringReview>)=>Promise<PlanAuthoringReview>;
  acknowledgeAuthoring?: (application:PlanReviewApplication)=>Promise<void>;
  matchesAuthoringAfter?: (application:PlanReviewApplication)=>Promise<boolean>;
  reconcileAuthoring?: (actionId:string,applicationId:string)=>Promise<void>;
  authoringTitle?: ()=>string;
  capture: () => Promise<CapturedWorldPlanEditTarget>;
  restoreSelection: (anchor: WorldPlanSelectionAnchorV1, draftSha256: string, selectedTextSha256: string,
    expectedBasis: Pick<WorldPlanEditEditorState, "worldId" | "documentId" | "baseRevision" | "baseContentSha256">,
    isOriginCurrent: () => boolean) => Promise<CapturedWorldPlanEditTarget>;
  preview?: (captured: CapturedWorldPlanEditTarget, admitted: AdmittedWorldPlanEditProposal) => WorldPlanEditContextualPreview;
  apply: (
    captured: CapturedWorldPlanEditTarget,
    admitted: AdmittedWorldPlanEditProposal,
    expectedAgentBinding: ExpectedWorldPlanEditAgentBinding,
    getAgentBinding: () => WorldPlanEditAgentBinding,
  ) => Promise<void>;
}

export class PlanEditGuardError extends Error {}

async function sha256(value: string): Promise<string> {
  const bytes = new TextEncoder().encode(value);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

function currentEditor(input: PlanEditEditorState): Editor {
  if (!input.canEdit || !input.editor || input.editor.isDestroyed) {
    throw new PlanEditGuardError("Unlock the mounted Plan editor before composing an edit.");
  }
  if (!input.worldId || !input.documentId || input.baseRevision == null || !input.baseContentSha256) {
    throw new PlanEditGuardError("Load an exact managed-World Plan before composing an edit.");
  }
  return input.editor;
}

function currentWorldEditor(input: WorldPlanEditEditorState): Editor {
  if (!input.canEdit || !input.editor || input.editor.isDestroyed) {
    throw new PlanEditGuardError("Unlock the mounted World Plan editor before composing an edit.");
  }
  if (!input.worldId || !input.documentId || input.baseRevision == null || !input.baseContentSha256) {
    throw new PlanEditGuardError("Load an exact saved World Plan before composing an edit.");
  }
  return input.editor;
}

function sameWorldPlanEditorBinding(
  captured: WorldPlanEditEditorState,
  current: WorldPlanEditEditorState,
): boolean {
  return currentWorldEditor(current) === captured.editor
    && current.documentId === captured.documentId
    && current.worldId === captured.worldId
    && current.baseRevision === captured.baseRevision
    && current.baseContentSha256 === captured.baseContentSha256
    && current.sourceMarkdown === captured.sourceMarkdown
    && current.draftGeneration === captured.draftGeneration
    && current.selectionGeneration === captured.selectionGeneration
    && current.playableTargetSource === captured.playableTargetSource
    && (current.playableTarget?.kind ?? null) === (captured.playableTarget?.kind ?? null)
    && (current.playableTarget?.id ?? null) === (captured.playableTarget?.id ?? null)
    && (current.playableTargetGeneration ?? 0) === (captured.playableTargetGeneration ?? 0)
    && (current.playableTargetStale ?? false) === (captured.playableTargetStale ?? false);
}

function effectiveWorldPlanEditState(state: WorldPlanEditEditorState): WorldPlanEditEditorState {
  const editor = currentWorldEditor(state);
  if (!editor.state.selection.empty) {
    return { ...state, playableTarget: null, playableTargetStale: false, playableTargetSource: "selection" };
  }
  if (state.playableTarget) return { ...state, playableTargetSource: state.playableTargetSource ?? "manual" };
  if (state.currentSceneTarget) {
    return { ...state, playableTarget: state.currentSceneTarget,
      playableTargetStale: state.currentSceneTargetStale, playableTargetSource: "scene",
      playableTargetLabel: state.currentSceneTargetLabel };
  }
  return state;
}

function assertWorldPlanAgentBinding(
  actual: WorldPlanEditAgentBinding,
  expected: ExpectedWorldPlanEditAgentBinding,
): void {
  if (!actual.mounted
    || actual.verifiedWorldId !== expected.worldId
    || actual.activeThreadId !== expected.threadId
    || !actual.scope
    || actual.scope.campaignId !== expected.namespace
    || actual.scope.surfaceId !== "plan"
    || actual.scope.sessionNumber !== null
    || actual.scope.documentId !== expected.documentId) {
    throw new PlanEditGuardError("World Plan Agent thread or scope changed. Compose again in the current Plan.");
  }
}

function wholeBulletItemSelection(editor: Editor, from: number, to: number, selectedText: string):
  CapturedPlanEditTarget["wholeBulletItem"] {
  if (from === to) return undefined;
  const end = editor.state.doc.resolve(to);
  for (let depth = end.depth; depth >= 2; depth -= 1) {
    if (end.node(depth).type.name !== "listItem" || end.node(depth - 1).type.name !== "bulletList") continue;
    // Browser text selection can include only the separator before an item
    // plus its text. It is still the same whole-item target; preserving the
    // old list shell would leave a blank bullet after block replacement.
    if (end.node(depth).textContent.trim() !== selectedText.trim()) return undefined;
    const listDepth = depth - 1;
    const list = end.node(listDepth);
    const selectedIndex = end.index(listDepth);
    const items = list.content.content;
    return {
      listFrom: end.before(listDepth),
      listTo: end.after(listDepth),
      precedingItems: items.slice(0, selectedIndex).map((item) => item.toJSON()),
      followingItems: items.slice(selectedIndex + 1).map((item) => item.toJSON()),
    };
  }
  return undefined;
}

export async function capturePlanEditTarget(input: PlanEditEditorState): Promise<CapturedPlanEditTarget> {
  const editor = currentEditor(input);
  const { from, to } = editor.state.selection;
  const selectedText = editor.state.doc.textBetween(from, to, "\n");
  const targetKind = from === to ? "insert_at_caret" : "replace_selection";
  if (targetKind === "replace_selection" && !selectedText.trim()) {
    throw new PlanEditGuardError("Select text or place a caret in the Plan editor.");
  }
  const json = editor.getJSON();
  const editorJson = JSON.stringify(json);
  const selectionJson = JSON.stringify(editor.state.selection.toJSON());
  const wholeBulletItem = wholeBulletItemSelection(editor, from, to, selectedText);
  if (markdownToTiptapDoc(input.sourceMarkdown).diagnostics.some((diagnostic) => diagnostic.level === "warning")) {
    throw new PlanEditGuardError("This Plan source cannot round-trip safely; resolve its Markdown warnings first.");
  }
  if (semanticMarkdownSerializationDiagnostics(json).length) {
    throw new PlanEditGuardError("This Plan draft contains content that cannot round-trip safely as Markdown.");
  }
  const draftMarkdown = preserveLeadingYamlFrontmatter(
    input.sourceMarkdown,
    tiptapJsonToSemanticMarkdown(json),
  );
  if (draftMarkdown.length > 80_000 || selectedText.length > 8_000) {
    throw new PlanEditGuardError("The selected Plan material is too large for one proposal.");
  }
  const draftSha256 = await sha256(draftMarkdown);
  // Hashing yields to local edits and navigation. Never combine a pre-hash
  // body with a post-hash selection, or return an already-stale target.
  if (
    editor.isDestroyed
    || JSON.stringify(editor.getJSON()) !== editorJson
    || JSON.stringify(editor.state.selection.toJSON()) !== selectionJson
  ) {
    throw new PlanEditGuardError("Plan or selection changed while capturing the target. Capture again.");
  }
  return {
    editor,
    request: {
      document_id: input.documentId,
      world_id: input.worldId!,
      session: input.session,
      base_revision: input.baseRevision!,
      base_content_sha256: input.baseContentSha256!,
      draft_markdown: draftMarkdown,
      draft_sha256: draftSha256,
      target_kind: targetKind,
      selected_text: selectedText,
    },
    from,
    to,
    editorJson,
    selectionJson,
    wholeBulletItem,
  };
}

function typedPlayableMarker(node: JSONContent): string | null {
  if (node.type === "heading") {
    const validated = validatePlayableHeadingAttrs(node.attrs);
    return validated.status === "canonical" && validated.identity.version === "v2"
      ? formatPlayableElementMarker(validated.identity)
      : null;
  }
  if (node.type === "listItem") {
    const validated = validatePlayableOptionItemAttrs(node.attrs);
    return validated.status === "canonical"
      ? formatPlayableElementMarker(validated.identity)
      : null;
  }
  return null;
}

function worldPlanProtectedStructureInventory(
  rootContent: readonly JSONContent[],
): WorldPlanProtectedStructureEntry[] {
  const inventory: WorldPlanProtectedStructureEntry[] = [];
  let headingOrdinal = 0;
  let headingPath: Array<{ level: number; ordinal: number }> = [];

  const visit = (
    node: JSONContent,
    ownerPath: Array<{ level: number; ordinal: number }>,
  ) => {
    if (node.type === "horizontalRule") {
      inventory.push({ kind: "horizontal-rule", identity: "---", headingPath: ownerPath });
    }
    if (node.type === "graphNodeReference") {
      inventory.push({
        kind: "graph-reference",
        identity: JSON.stringify({
          nodeId: node.attrs?.nodeId ?? null,
          label: node.attrs?.label ?? null,
        }),
        headingPath: ownerPath,
      });
    }
    if (node.type === "listItem") {
      const marker = typedPlayableMarker(node);
      if (marker) inventory.push({ kind: "playable-marker", identity: marker, headingPath: ownerPath });
    }
    for (const child of node.content ?? []) visit(child, ownerPath);
  };

  for (const node of rootContent) {
    if (node.type === "heading") {
      const level = Number(node.attrs?.level);
      if (Number.isInteger(level) && level >= 1 && level <= 6) {
        while (headingPath.length && headingPath[headingPath.length - 1]!.level >= level) {
          headingPath = headingPath.slice(0, -1);
        }
        headingOrdinal += 1;
        headingPath = [...headingPath, { level, ordinal: headingOrdinal }];
      }
      const marker = typedPlayableMarker(node);
      if (marker) {
        inventory.push({
          kind: "playable-marker",
          identity: marker,
          headingPath: headingPath.map((entry) => ({ ...entry })),
        });
      }
    }
    visit(node, headingPath.map((entry) => ({ ...entry })));
  }
  return inventory;
}

function rootNodesOverlappingSelection(
  editor: Editor,
  from: number,
  to: number,
  target: NonNullable<ReturnType<typeof planSectionTargetForSelection>>,
): {
  rootContent: JSONContent[];
  applyFrom: number;
  applyTo: number;
  applyRootStartIndex: number;
  applyRootEndIndex: number;
} {
  const nodes: JSONContent[] = [];
  let applyFrom: number | null = null;
  let applyTo: number | null = null;
  let applyRootStartIndex: number | null = null;
  let applyRootEndIndex: number | null = null;
  editor.state.doc.forEach((node, position, rootIndex) => {
    if (position + node.nodeSize <= from || position >= to) return;
    if (rootIndex < target.rootNodeStart || rootIndex >= target.rootNodeEnd) {
      throw new PlanEditGuardError("The selected Plan section no longer matches its root heading bounds.");
    }
    nodes.push(node.toJSON() as JSONContent);
    applyFrom ??= position;
    applyTo = position + node.nodeSize;
    applyRootStartIndex ??= rootIndex;
    applyRootEndIndex = rootIndex + 1;
  });
  if (!nodes.length || nodes[0]?.type !== "heading") {
    throw new PlanEditGuardError("The selected Plan section cannot be captured as a complete heading range.");
  }
  if (applyFrom === null || applyTo === null || applyRootStartIndex === null || applyRootEndIndex === null) {
    throw new PlanEditGuardError("The selected Plan section cannot be captured as a complete root range.");
  }
  return { rootContent: nodes, applyFrom, applyTo, applyRootStartIndex, applyRootEndIndex };
}

function canonicalSectionMarkdownFromDraft(draftMarkdown: string, rootContent: JSONContent[]): string {
  const sectionMarkdown = tiptapJsonToSemanticMarkdown({ type: "doc", content: rootContent });
  const body = stripLeadingYamlFrontmatter(draftMarkdown).markdown;
  const first = body.indexOf(sectionMarkdown);
  if (first < 0 || body.indexOf(sectionMarkdown, first + 1) >= 0) {
    throw new PlanEditGuardError("This heading section has no unique exact location in the canonical Plan draft.");
  }
  return sectionMarkdown;
}

type WorldPlanSemanticNodeProjection = {
  type?: string;
  text?: string;
  attrs?: unknown;
  marks?: Array<{ type?: string; attrs?: unknown }>;
  content?: WorldPlanSemanticNodeProjection[];
};

function stableSemanticValue(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(stableSemanticValue);
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).sort(([left], [right]) => left.localeCompare(right))
        .map(([key, item]) => [key, stableSemanticValue(item)]),
    );
  }
  return value;
}

function worldPlanSemanticContentProjection(nodes: JSONContent[] | undefined): WorldPlanSemanticNodeProjection[] {
  const projection: WorldPlanSemanticNodeProjection[] = [];
  for (const node of nodes ?? []) {
    const marks = node.marks?.map((mark) => ({
      type: mark.type,
      ...(mark.attrs && Object.keys(mark.attrs).length ? { attrs: stableSemanticValue(mark.attrs) } : {}),
    }));
    const semanticAttrs = node.attrs
      ? Object.fromEntries(Object.entries(node.attrs).filter(([, value]) => value !== null && value !== undefined))
      : undefined;
    const attrs = semanticAttrs && Object.keys(semanticAttrs).length ? stableSemanticValue(semanticAttrs) : undefined;
    const current: WorldPlanSemanticNodeProjection = {
      type: node.type,
      ...(node.text !== undefined
        ? { text: marks?.some((mark) => mark.type === "code") ? node.text : node.text.replace(/\s+/g, " ") }
        : {}),
      ...(attrs !== undefined ? { attrs } : {}),
      ...(marks?.length ? { marks } : {}),
      ...(node.content?.length ? { content: worldPlanSemanticContentProjection(node.content) } : {}),
    };
    const prior = projection[projection.length - 1];
    if (node.type === "text"
      && prior?.type === "text"
      && JSON.stringify(prior.attrs) === JSON.stringify(current.attrs)
      && JSON.stringify(prior.marks) === JSON.stringify(current.marks)) {
      prior.text = `${prior.text ?? ""}${current.text ?? ""}`;
    } else {
      projection.push(current);
    }
  }
  return projection;
}

function sameWorldPlanSemanticContent(left: JSONContent[] | undefined, right: JSONContent[] | undefined): boolean {
  return JSON.stringify(worldPlanSemanticContentProjection(left))
    === JSON.stringify(worldPlanSemanticContentProjection(right));
}

export function worldPlanSectionRoundTripUnavailableReason(rootContent: JSONContent[]): string | null {
  if (!rootContent.length) return "This heading section is empty and cannot be used for a proposal.";
  const markdown = tiptapJsonToSemanticMarkdown({ type: "doc", content: rootContent });
  const reimported = markdownToTiptapDoc(markdown);
  if (reimported.diagnostics.some((diagnostic) => diagnostic.level === "warning")
    || semanticMarkdownSerializationDiagnostics(reimported.doc).length) {
    return "This heading section cannot be represented safely in Markdown, so it is unavailable for Agent proposals.";
  }
  if (!sameWorldPlanSemanticContent(rootContent, reimported.doc.content)) {
    return "This heading section changes editor structure during Markdown round-trip, so it is unavailable for Agent proposals.";
  }
  return null;
}

/** Only offer whole sections the current editor can replace without crossing a card boundary. */
export function editablePlanSections(editor: Editor) {
  const scope = planCardScopeKey.getState(editor.state);
  const targets = planSectionTargets(editor);
  if (!scope?.active) return {targets, scoped: false};
  const range = planCardRange(editor.state.doc, scope.sceneId);
  return {
    targets: range ? targets.filter(target => target.from >= range.from && target.to <= range.to) : [],
    scoped: true,
  };
}

export function worldPlanSectionUnavailableReason(
  editor: Editor,
  target: PlanSectionTarget,
): string | null {
  try {
    const section = rootNodesOverlappingSelection(editor, target.from, target.to, target);
    return worldPlanSectionRoundTripUnavailableReason(section.rootContent);
  } catch (reason) {
    return reason instanceof Error
      ? reason.message
      : "This heading section cannot be captured safely for an Agent proposal.";
  }
}

export async function captureWorldPlanEditTarget(
  input: WorldPlanEditEditorState,
  getCurrent: () => WorldPlanEditEditorState = () => input,
): Promise<CapturedWorldPlanEditTarget> {
  input = effectiveWorldPlanEditState(input);
  const getRawCurrent = getCurrent;
  getCurrent = () => effectiveWorldPlanEditState(getRawCurrent());
  const editor = currentWorldEditor(input);
  const { from, to } = editor.state.selection;
  const editorSelectedText = editor.state.doc.textBetween(from, to, "\n");
  const playableTarget = input.playableTarget ?? null;
  const targetKind = playableTarget ? "replace_playable_body" : from === to ? "insert_at_caret" : "replace_selection";
  if (playableTarget && input.playableTargetStale) {
    throw new PlanEditGuardError("The selected card is stale or no longer unique in this draft. Select it again before composing.");
  }
  if (!playableTarget && targetKind === "replace_selection" && !editorSelectedText.trim()) {
    throw new PlanEditGuardError("Select text or place a caret in the Plan editor.");
  }
  const json = editor.getJSON();
  const editorJson = JSON.stringify(json);
  const selectionJson = JSON.stringify(editor.state.selection.toJSON());
  const wholeBulletItem = wholeBulletItemSelection(editor, from, to, editorSelectedText);
  const playableBodyTarget = playableTarget ? await resolvePlayableBodyTarget(editor, playableTarget) : undefined;
  if (markdownToTiptapDoc(input.sourceMarkdown).diagnostics.some((diagnostic) => diagnostic.level === "warning")) {
    throw new PlanEditGuardError("This Plan source cannot round-trip safely; resolve its Markdown warnings first.");
  }
  if (semanticMarkdownSerializationDiagnostics(json).length) {
    throw new PlanEditGuardError("This Plan draft contains content that cannot round-trip safely as Markdown.");
  }
  const draftMarkdown = preserveLeadingYamlFrontmatter(
    input.sourceMarkdown,
    tiptapJsonToSemanticMarkdown(json),
  );
  const matchedSection = !playableTarget && targetKind === "replace_selection"
    ? planSectionTargetForSelection(editor, from, to)
    : null;
  let selectedText = playableTarget ? "" : editorSelectedText;
  let sectionTarget: CapturedWorldPlanSectionTarget | undefined;
  if (matchedSection) {
    if (!planCardSelectionAllowed(editor)) {
      throw new PlanEditGuardError("Select a section inside the current scene before requesting an edit.");
    }
    const sectionSlice = rootNodesOverlappingSelection(editor, from, to, matchedSection);
    const sectionRootContent = sectionSlice.rootContent;
    selectedText = canonicalSectionMarkdownFromDraft(draftMarkdown, sectionRootContent);
    const unavailableReason = worldPlanSectionRoundTripUnavailableReason(sectionRootContent);
    if (unavailableReason) throw new PlanEditGuardError(unavailableReason);
    const baseline = markdownToTiptapDoc(draftMarkdown);
    const baselineRootContent = baseline.doc.content ?? [];
    const editorRootContent = json.content ?? [];
    if (
      baseline.diagnostics.some((diagnostic) => diagnostic.level === "warning")
      || baselineRootContent.length !== editorRootContent.length
      || baselineRootContent.some((node, index) => node.type !== editorRootContent[index]?.type)
    ) {
      throw new PlanEditGuardError("This heading section cannot be bounded safely in the canonical Plan draft.");
    }
    sectionTarget = {
      id: matchedSection.id,
      heading: matchedSection.heading,
      level: matchedSection.level,
      rootNodeStart: matchedSection.rootNodeStart,
      rootNodeEnd: matchedSection.rootNodeEnd,
      applyFrom: sectionSlice.applyFrom,
      applyTo: sectionSlice.applyTo,
      applyRootStartIndex: sectionSlice.applyRootStartIndex,
      applyRootEndIndex: sectionSlice.applyRootEndIndex,
      protectedInventory: worldPlanProtectedStructureInventory(sectionRootContent),
      fullDocumentInventory: worldPlanProtectedStructureInventory(json.content ?? []),
      roundTripPrefix: baselineRootContent.slice(0, sectionSlice.applyRootStartIndex),
      roundTripSuffix: baselineRootContent.slice(sectionSlice.applyRootEndIndex),
    };
  }
  const draftSha256 = await sha256(draftMarkdown);
  const selectionAnchor: WorldPlanSelectionAnchorV1 | undefined = targetKind === "replace_selection"
    ? {
      schema_version: "dmb_plan_selection_anchor_v1",
      editor_format: "world-plan-tiptap-json-v1",
      editor_json_sha256: await sha256(editorJson),
      anchor: editor.state.selection.anchor,
      head: editor.state.selection.head,
      from,
      to,
      section: sectionTarget
        ? { id: sectionTarget.id, apply_from: sectionTarget.applyFrom, apply_to: sectionTarget.applyTo }
        : null,
    }
    : undefined;
  const live = getCurrent();
  if (!sameWorldPlanEditorBinding(input, live)
    || JSON.stringify(editor.getJSON()) !== editorJson
    || JSON.stringify(editor.state.selection.toJSON()) !== selectionJson) {
    throw new PlanEditGuardError("World Plan or selection changed while capturing the target. Capture again.");
  }
  return {
    editor,
    request: {
      document_id: input.documentId!,
      world_id: input.worldId!,
      base_revision: input.baseRevision!,
      base_content_sha256: input.baseContentSha256!,
      draft_markdown: draftMarkdown,
      draft_sha256: draftSha256,
      target_kind: targetKind,
      selected_text: selectedText,
      ...(selectionAnchor ? { selection_anchor: selectionAnchor } : {}),
      ...(playableBodyTarget ? {
        playable_target: { ...playableBodyTarget.target },
        body_serialization_version: playableBodyTarget.bodySerializationVersion,
        target_body_markdown: playableBodyTarget.targetBodyMarkdown,
        target_body_sha256: playableBodyTarget.targetBodySha256,
      } : {}),
    },
    from: playableBodyTarget?.from ?? from,
    to: playableBodyTarget?.to ?? to,
    editorJson,
    selectionJson,
    draftGeneration: input.draftGeneration,
    selectionGeneration: input.selectionGeneration,
    playableTargetGeneration: input.playableTargetGeneration ?? 0,
    playableTargetSource: input.playableTargetSource,
    playableTargetLabel: input.playableTargetLabel,
    wholeBulletItem,
    sectionTarget,
    playableBodyTarget,
  };
}

/** Full live target for the ordinary Agent turn, without old endpoint caps. */
export async function captureWorldPlanAuthoringTarget(
  input:WorldPlanEditEditorState,getCurrent:()=>WorldPlanEditEditorState,identity:PlanAuthoringIdentity,
):Promise<CapturedPlanAuthoringTarget> {
  if(!identity.conversationId||!identity.idempotencyKey||!Number.isSafeInteger(identity.pointerRevision)||identity.pointerRevision<1)
    throw new PlanEditGuardError("Open the current World conversation before capturing a Plan request.");
  const target=await captureWorldPlanEditTarget(input,getCurrent);
  const capture=await sealWorldPlanAuthoringTarget(target,identity);
  const current=effectiveWorldPlanEditState(getCurrent());
  if(!sameWorldPlanEditorBinding(effectiveWorldPlanEditState(input),current)
    ||JSON.stringify(target.editor.getJSON())!==target.editorJson
    ||JSON.stringify(target.editor.state.selection.toJSON())!==target.selectionJson)
    throw new PlanEditGuardError("The Plan changed during capture. The request was not sent.");
  return {capture,target};
}

export async function freezeComposedPlanAuthoring(
  input: WorldPlanEditEditorState,
  getCurrent: () => WorldPlanEditEditorState,
): Promise<(identity: PlanAuthoringIdentity) => PlanComposedSnapshot> {
  const editor = currentWorldEditor(input);
  const layout = input.composedAuthoring;
  if (!layout || !input.worldId || !input.documentId || input.baseRevision == null || !input.baseContentSha256)
    throw new PlanEditGuardError("Open a saved composed Plan before capturing a slot.");
  const document = editor.getJSON();
  const editorJson = JSON.stringify(document);
  const selection = editor.state.selection;
  if (!(selection instanceof TextSelection))
    throw new PlanEditGuardError("Place a text caret or select text in the Plan before sending.");
  const selectionJson = JSON.stringify(selection.toJSON());
  const draft = input.sourceMarkdown;
  const committedLayoutHash = presentationFingerprint(layout.saved)!;
  const draftLayoutHash = presentationFingerprint(layout.draft)!;
  const projection = projectPresentation(document, draft, document);
  if (projection.markdown !== draft || presentationFingerprint(projection.presentation) !== draftLayoutHash)
    throw new PlanEditGuardError("The current editor differs from its composed Plan layout.");
  let selectedParagraph: PlanSlotParagraph | null = null;
  const witness = editor.state.doc.textBetween(selection.from, selection.to, '\n', '\n');
  if (!selection.empty) {
    if (!witness.trim())
      throw new PlanEditGuardError("Choose nonempty text in a paragraph or place a caret before sending.");
    const {$from, $to} = selection;
    if ($from.sameParent($to) && $from.depth === 3 && $from.parent.type.name === 'paragraph') {
      const [row, slot, paragraph] = [0, 1, 2].map(depth => $from.index(depth));
      const layoutRow = layout.draft.items[row];
      const layoutSlot = layoutRow?.kind === 'row' ? layoutRow.slots[slot] : undefined;
      const block = layoutSlot?.blocks[paragraph];
      if (layoutRow?.kind === 'row' && layoutSlot && block?.kind === 'block'
        && editor.state.doc.child(row).type.name === 'pageRow' && $from.node(2).type.name === 'pageSlot'
        && $from.parent.attrs.pageBlockId === block.id) {
        selectedParagraph = {row_index: row, row_id: layoutRow.id, slot_index: slot,
          slot_id: layoutSlot.id, child_index: paragraph, block_id: block.id};
      }
    }
  }
  const [editorHash, selectionHash, draftHash] = await Promise.all([sha256(editorJson), sha256(selectionJson), sha256(draft)]);
  return identity => {
    const current = getCurrent();
    if (!sameWorldPlanEditorBinding(input, current) || JSON.stringify(editor.getJSON()) !== editorJson
      || JSON.stringify(editor.state.selection.toJSON()) !== selectionJson
      || presentationFingerprint(current.composedAuthoring?.saved) !== committedLayoutHash
      || presentationFingerprint(current.composedAuthoring?.draft) !== draftLayoutHash)
      throw new PlanEditGuardError("The Plan changed during capture. The request was not sent.");
    return {
      schema: 'dmb_plan_authoring_composed_snapshot_v1', target_kind: 'offer_slot_placement',
      idempotency_key: identity.idempotencyKey, conversation_id: identity.conversationId,
      expected_pointer_revision: identity.pointerRevision,
      world_id: input.worldId!, document_id: input.documentId!, base_revision: input.baseRevision!,
      base_content_sha256: input.baseContentSha256!, draft_markdown: draft, draft_sha256: draftHash,
      editor_json: editorJson, editor_sha256: editorHash, selection_json: selectionJson, selection_sha256: selectionHash,
      from: selection.from, to: selection.to, draft_generation: input.draftGeneration,
      selection_generation: input.selectionGeneration, selected_text: '', playable_target: null,
      base_page_presentation_sha256: committedLayoutHash, draft_page_presentation: layout.draft,
      draft_page_presentation_sha256: draftLayoutHash, selected_paragraph: selectedParagraph, selection_witness_text: witness,
    };
  };
}

/** Add the real conversation identity to an already frozen Send-time target. */
export async function sealWorldPlanAuthoringTarget(target:CapturedWorldPlanEditTarget,identity:PlanAuthoringIdentity):Promise<PlanAuthoringCapture>{
  if(!identity.conversationId||!identity.idempotencyKey||!Number.isSafeInteger(identity.pointerRevision)||identity.pointerRevision<1)
    throw new PlanEditGuardError('Open the current World conversation before sealing a Plan request.');
  const [editorHash,selectionHash]=await Promise.all([sha256(target.editorJson),sha256(target.selectionJson)]);
  const body=target.playableBodyTarget;
  const originalSelection=JSON.parse(target.selectionJson);
  const capture:PlanOriginalAuthoringCapture={
    schema:'dmb_plan_authoring_capture_v1',idempotency_key:identity.idempotencyKey,
    conversation_id:identity.conversationId,expected_pointer_revision:identity.pointerRevision,
    world_id:target.request.world_id,document_id:target.request.document_id,
    base_revision:target.request.base_revision,base_content_sha256:target.request.base_content_sha256,
    draft_markdown:target.request.draft_markdown,draft_sha256:target.request.draft_sha256,
    editor_json:target.editorJson,editor_sha256:editorHash,selection_json:target.selectionJson,selection_sha256:selectionHash,
    from:target.rootBoundary!==undefined?originalSelection.anchor:target.from,to:target.rootBoundary!==undefined?originalSelection.head:target.to,draft_generation:target.draftGeneration,selection_generation:target.selectionGeneration,
    target_kind:target.request.target_kind==='insert_at_boundary'||target.request.target_kind==='insert_at_slot_boundary'
      ?'insert_at_caret':target.request.target_kind,selected_text:target.request.selected_text,
    playable_target:body?{...body.target,marker_grammar_version:body.markerGrammarVersion,
      body_scope:body.bodyScope,range_semantics_version:body.rangeSemanticsVersion,
      body_serialization_version:body.bodySerializationVersion,
      body_markdown:body.targetBodyMarkdown,body_sha256:body.targetBodySha256}:null,
  };
  return target.rootBoundary!==undefined?{...capture,schema:'dmb_plan_authoring_boundary_capture_v1',
    target_kind:'insert_at_boundary',root_boundary:target.rootBoundary,from:target.from,to:target.to}:capture;
}

export interface PreparedPlanAuthoringApplication {
  admitted:AdmittedWorldPlanEditProposal<PlanEditApplicationIdentity>;afterEditorJson:string;afterEditorSha256:string;
  afterMarkdown:string;afterDraftSha256:string;
  composed?: {layout: PagePresentation; fingerprint: string};
}

function slotInsertionPosition(editor: Editor, capture: PlanSlotBoundaryCapture): number {
  const address = capture.slot_address;
  const document = editor.state.doc;
  const row = document.maybeChild(address.row_index);
  const slot = row?.maybeChild(address.slot_index);
  const paragraph = slot?.maybeChild(address.child_index);
  if (row?.type.name !== 'pageRow' || row.attrs.id !== address.row_id
    || slot?.type.name !== 'pageSlot' || slot.attrs.id !== address.slot_id
    || paragraph?.type.name !== 'paragraph' || paragraph.attrs.pageBlockId !== address.block_id)
    throw new PlanEditGuardError("The saved slot no longer identifies the captured paragraph.");
  let position = 2;
  document.forEach((_node, offset, index) => { if (index === address.row_index) position += offset; });
  row.forEach((_node, offset, index) => { if (index === address.slot_index) position += offset; });
  slot.forEach((_node, offset, index) => { if (index === address.child_index) position += offset; });
  return address.relation === 'after' ? position + paragraph.nodeSize : position;
}

export function inspectComposedAuthoringTarget(
  capture: PlanSlotBoundaryCapture,
  input: WorldPlanEditEditorState,
): CapturedPlanAuthoringTarget {
  const editor = currentWorldEditor(input);
  if (input.worldId !== capture.world_id || input.documentId !== capture.document_id
    || input.baseRevision !== capture.base_revision || input.baseContentSha256 !== capture.base_content_sha256
    || input.sourceMarkdown !== capture.draft_markdown || JSON.stringify(editor.getJSON()) !== capture.editor_json
    || presentationFingerprint(input.composedAuthoring?.saved) !== capture.base_page_presentation_sha256
    || presentationFingerprint(input.composedAuthoring?.draft) !== capture.draft_page_presentation_sha256)
    throw new PlanEditGuardError("The Plan or its layout changed. Send a new request to choose a placement.");
  const position = slotInsertionPosition(editor, capture);
  return {
    capture,
    target: {
      editor, editorJson: capture.editor_json, selectionJson: JSON.stringify(editor.state.selection.toJSON()),
      draftGeneration: input.draftGeneration, selectionGeneration: input.selectionGeneration,
      from: position, to: position, slotCapture: capture,
      request: {
        world_id: capture.world_id, document_id: capture.document_id, base_revision: capture.base_revision,
        base_content_sha256: capture.base_content_sha256, draft_markdown: capture.draft_markdown,
        draft_sha256: capture.draft_sha256, target_kind: 'insert_at_slot_boundary', selected_text: '',
      },
    },
  };
}

function composedInsertion(editor: Editor, capture: PlanSlotBoundaryCapture, content: JSONContent[]) {
  const position = slotInsertionPosition(editor, capture);
  const nodes = Fragment.fromArray(content.map(node => editor.schema.nodeFromJSON(node)));
  const parent = editor.state.doc.resolve(position).parent;
  if (parent.type.name !== 'pageSlot')
    throw new PlanEditGuardError("The proposed insertion is outside the captured slot.");
  return editor.state.tr.insert(position, nodes);
}

function composedMarkup(capture: PlanSlotBoundaryCapture, fragment: string): string {
  const {row_index, slot_index, child_index, relation} = capture.slot_address;
  const row = capture.draft_page_presentation.items[row_index];
  const block = row?.kind === 'row' ? row.slots[slot_index]?.blocks[child_index] : undefined;
  if (block?.kind !== 'block')
    throw new PlanEditGuardError("The captured paragraph no longer identifies an exact source block.");
  const encoder = new TextEncoder();
  const source = encoder.encode(capture.draft_markdown);
  const decoder = new TextDecoder('utf-8', {fatal: true, ignoreBOM: true});
  const offset = relation === 'before' ? block.byte_start : block.byte_end;
  const prefix = decoder.decode(source.subarray(0, offset));
  const suffix = decoder.decode(source.subarray(offset));
  if (!suffix && !prefix.endsWith('\n'))
    throw new PlanEditGuardError("The last paragraph needs a saved trailing newline before inserting after it.");
  const frontmatter = splitLeadingYamlFrontmatter(capture.draft_markdown).frontmatter;
  const separator = prefix === frontmatter || prefix.endsWith('\n\n') ? '' : '\n';
  return prefix + separator + fragment.replace(/\n+$/, '') + (suffix ? '\n\n' : '\n') + suffix;
}

export function applyComposedPlanAuthoring(
  target: CapturedWorldPlanEditTarget, prepared: PreparedPlanAuthoringApplication,
  current: WorldPlanEditEditorState,
  expected: ExpectedWorldPlanEditAgentBinding, binding: WorldPlanEditAgentBinding,
): void {
  if (!target.slotCapture || !prepared.composed)
    throw new PlanEditGuardError("The prepared change has no composed slot.");
  const live = inspectComposedAuthoringTarget(target.slotCapture, current).target;
  if (live.editor !== target.editor || live.draftGeneration !== target.draftGeneration
    || live.selectionGeneration !== target.selectionGeneration || live.selectionJson !== target.selectionJson)
    throw new PlanEditGuardError("The editor or selection changed during suggestion review.");
  assertWorldPlanAgentBinding(binding, expected);
  const transaction = composedInsertion(live.editor, target.slotCapture, prepared.admitted.content);
  if (JSON.stringify(transaction.doc.toJSON()) !== prepared.afterEditorJson)
    throw new PlanEditGuardError("The insertion differs from the prepared composed Plan.");
  live.editor.view.dispatch(closeHistory(transaction));
}

/** Selection restoration is deliberate; never restore document bytes to apply. */
export async function restorePlanAuthoringTarget(capture:PlanAuthoringCapture,
  input:WorldPlanEditEditorState,getCurrent:()=>WorldPlanEditEditorState,identity:PlanAuthoringIdentity,
):Promise<CapturedPlanAuthoringTarget> {
  if (capture.schema === 'dmb_plan_authoring_slot_boundary_capture_v1')
    return inspectComposedAuthoringTarget(capture, getCurrent());
  const current=effectiveWorldPlanEditState(input),editor=currentWorldEditor(current);
  if(current.worldId!==capture.world_id||current.documentId!==capture.document_id
    ||current.baseRevision!==capture.base_revision||current.baseContentSha256!==capture.base_content_sha256
    ||JSON.stringify(editor.getJSON())!==capture.editor_json)
    throw new PlanEditGuardError('The page changed. Inspect the current page and choose a new placement.');
  if(capture.schema==='dmb_plan_authoring_boundary_capture_v1'){
    const position=planRootBoundaryPosition(editor,capture.root_boundary);
    if(capture.from!==position||capture.to!==position||capture.target_kind!=='insert_at_boundary')
      throw new PlanEditGuardError('The captured boundary differs from this page. Choose a new placement.');
    const selection=JSON.parse(capture.selection_json);
    const {root_boundary:rootBoundary,...shared}=capture;
    const original:PlanOriginalAuthoringCapture={...shared,schema:'dmb_plan_authoring_capture_v1',
      target_kind:'insert_at_caret',from:selection.anchor,to:selection.head};
    const fresh=await restorePlanAuthoringTarget(original,input,getCurrent,identity);
    const target:CapturedWorldPlanEditTarget={...fresh.target,from:position,to:position,rootBoundary,
      request:{...fresh.target.request,target_kind:'insert_at_boundary'}};
    return {target,capture:await sealWorldPlanAuthoringTarget(target,identity)};
  }
  editor.view.dispatch(editor.state.tr.setSelection(TextSelection.fromJSON(editor.state.doc,JSON.parse(capture.selection_json))));
  const fresh=await captureWorldPlanAuthoringTarget(getCurrent(),getCurrent,identity);
  if(fresh.capture.draft_sha256!==capture.draft_sha256||fresh.capture.from!==capture.from||fresh.capture.to!==capture.to
    ||fresh.capture.target_kind!==capture.target_kind||fresh.capture.selected_text!==capture.selected_text
    ||JSON.stringify(fresh.capture.playable_target)!==JSON.stringify(capture.playable_target))
    throw new PlanEditGuardError('The captured target no longer identifies this page location. Choose a new placement.');
  return fresh;
}

/** Reuse the real apply preflight on an isolated editor, before sealing any Save. */
export async function preparePlanAuthoringApplication(target:CapturedWorldPlanEditTarget,markdown:string,actionId:string,
  getCurrent:()=>WorldPlanEditEditorState,expected:ExpectedWorldPlanEditAgentBinding,binding:()=>WorldPlanEditAgentBinding,
):Promise<PreparedPlanAuthoringApplication> {
  const fragment=target.playableBodyTarget?validateFragment(markdown,undefined,true,target.playableBodyTarget.protectedReferences)
    :validateFragment(markdown,target.sectionTarget?.protectedInventory);
  const admitted:AdmittedWorldPlanEditProposal<PlanEditApplicationIdentity>={...fragment,response:{document_id:target.request.document_id,
    world_id:target.request.world_id,draft_sha256:target.request.draft_sha256,action_id:actionId}};
  if (target.slotCapture) {
    const capture = target.slotCapture;
    const before = getCurrent();
    inspectComposedAuthoringTarget(capture, before);
    assertWorldPlanAgentBinding(binding(), expected);
    if (!fragment.content.length || fragment.content.some(node => node.type !== 'paragraph' ||
      node.content?.some(child => child.type !== 'text' && child.type !== 'hardBreak')))
      throw new PlanEditGuardError("A composed Plan suggestion can add only prose paragraphs to its slot.");
    admitted.content = fragment.content.map(node => ({...node, attrs: {...node.attrs, pageBlockId: crypto.randomUUID()}}));
    const editor = new Editor({extensions: [...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, ...PAGE_COMPOSER_EXTENSIONS],
      content: JSON.parse(capture.editor_json)});
    try {
      const after = composedInsertion(editor, capture, admitted.content).doc.toJSON();
      const afterEditorJson = JSON.stringify(after);
      const afterMarkdown = composedMarkup(capture, fragment.canonicalMarkdown);
      const afterLayout = projectPresentation(after, afterMarkdown, after).presentation;
      const fingerprint = presentationFingerprint(afterLayout);
      if (!afterLayout || !fingerprint)
        throw new PlanEditGuardError("The new source could not retain its composed layout.");
      const [afterEditorSha256, afterDraftSha256] = await Promise.all([sha256(afterEditorJson), sha256(afterMarkdown)]);
      if (!sameWorldPlanEditorBinding(before, getCurrent()))
        throw new PlanEditGuardError("The Plan or selection changed during preparation.");
      assertWorldPlanAgentBinding(binding(), expected);
      return {admitted, afterEditorJson, afterEditorSha256, afterMarkdown, afterDraftSha256,
        composed: {layout: afterLayout, fingerprint}};
    } finally {editor.destroy();}
  }
  const live=effectiveWorldPlanEditState(getCurrent());
  const initial={...live,playableTarget:live.playableTarget ? {...live.playableTarget} : live.playableTarget};
  const mounted=currentWorldEditor(initial);
  const scope=planCardScopeKey.getState(mounted.state);
  const cardScope=scope ? {...scope} : undefined;
  const assertCurrent=()=>{
    const latest=effectiveWorldPlanEditState(getCurrent());
    if(mounted!==target.editor || !sameWorldPlanEditorBinding(initial,latest)
      ||JSON.stringify(mounted.getJSON())!==target.editorJson
      ||JSON.stringify(mounted.state.selection.toJSON())!==target.selectionJson
      ||JSON.stringify(planCardScopeKey.getState(mounted.state))!==JSON.stringify(cardScope))
      throw new PlanEditGuardError('The Plan source, editor or scene view changed during preparation. Nothing was inserted.');
    assertWorldPlanAgentBinding(binding(),expected);
  };
  assertCurrent();
  const editor=new Editor({extensions:DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,content:JSON.parse(target.editorJson)});
  try {
    editor.view.dispatch(editor.state.tr.setSelection(TextSelection.fromJSON(editor.state.doc,JSON.parse(target.selectionJson))));
    const state={...initial,editor};
    await applyWorldPlanEditProposal({captured:{...target,editor},admitted,getCurrent:()=>state,
      expectedAgentBinding:expected,getAgentBinding:binding});
    const afterEditorJson=JSON.stringify(editor.getJSON());
    const canonical=tiptapJsonToSemanticMarkdown(editor.getJSON());
    const afterMarkdown=cardScope?.active
      ?exportPlanCardMarkdown(editor,initial.sourceMarkdown,canonical,cardScope).markdown
      :preserveLeadingYamlFrontmatter(target.request.draft_markdown,canonical);
    const [afterEditorSha256,afterDraftSha256]=await Promise.all([sha256(afterEditorJson),sha256(afterMarkdown)]);
    assertCurrent();
    return {admitted,afterEditorJson,afterEditorSha256,afterMarkdown,afterDraftSha256};
  } finally {editor.destroy();}
}

function exactSelectionAnchor(anchor: WorldPlanSelectionAnchorV1): boolean {
  if (!anchor || typeof anchor !== "object"
    || Object.keys(anchor).sort().join(",") !== "anchor,editor_format,editor_json_sha256,from,head,schema_version,section,to"
    || anchor.schema_version !== "dmb_plan_selection_anchor_v1"
    || anchor.editor_format !== "world-plan-tiptap-json-v1"
    || !/^[0-9a-f]{64}$/.test(anchor.editor_json_sha256)
    || ![anchor.anchor, anchor.head, anchor.from, anchor.to].every((value) =>
      Number.isInteger(value) && value >= 0 && value <= 1_000_000)
    || anchor.anchor === anchor.head
    || anchor.from !== Math.min(anchor.anchor, anchor.head)
    || anchor.to !== Math.max(anchor.anchor, anchor.head)) return false;
  const section = anchor.section;
  if (section !== null && (!section || typeof section !== "object"
    || Object.keys(section).sort().join(",") !== "apply_from,apply_to,id"
    || !/^heading:(0|[1-9][0-9]{0,6}):[1-6]$/.test(section.id)
    || ![section.apply_from, section.apply_to].every((value) =>
      Number.isInteger(value) && value >= 0 && value <= 1_000_000)
    || Number(section.id.split(":")[1]) !== section.apply_from
    || !(section.apply_from <= anchor.from && anchor.to <= section.apply_to))) return false;
  const canonical = JSON.stringify(anchor, (_key, value) => value && typeof value === "object" && !Array.isArray(value)
    ? Object.fromEntries(Object.entries(value).sort(([left], [right]) => left.localeCompare(right)))
    : value);
  return new TextEncoder().encode(canonical).length <= 512;
}

/** Restore only a proven saved range, then use the normal mounted-editor capture path. */
export async function restoreWorldPlanSelection(
  anchor: WorldPlanSelectionAnchorV1,
  draftSha256: string,
  selectedTextSha256: string,
  expectedBasis: Pick<WorldPlanEditEditorState, "worldId" | "documentId" | "baseRevision" | "baseContentSha256">,
  isOriginCurrent: () => boolean,
  getCurrent: () => WorldPlanEditEditorState,
): Promise<CapturedWorldPlanEditTarget> {
  const input = getCurrent();
  const editor = currentWorldEditor(input);
  const editorJson = JSON.stringify(editor.getJSON());
  const selectionJson = JSON.stringify(editor.state.selection.toJSON());
  if (!isOriginCurrent() || input.worldId !== expectedBasis.worldId || input.documentId !== expectedBasis.documentId
    || input.baseRevision !== expectedBasis.baseRevision
    || input.baseContentSha256 !== expectedBasis.baseContentSha256
    || !exactSelectionAnchor(anchor) || anchor.to > editor.state.doc.content.size
    || await sha256(editorJson) !== anchor.editor_json_sha256) {
    throw new PlanEditGuardError("The saved selection no longer matches this Plan. Start a fresh edit.");
  }
  const json = JSON.parse(editorJson) as JSONContent;
  const draftMarkdown = preserveLeadingYamlFrontmatter(input.sourceMarkdown, tiptapJsonToSemanticMarkdown(json));
  if (await sha256(draftMarkdown) !== draftSha256) {
    throw new PlanEditGuardError("The Plan draft changed. Start a fresh edit.");
  }
  const section = planSectionTargetForSelection(editor, anchor.from, anchor.to);
  const sectionSlice = section ? rootNodesOverlappingSelection(editor, anchor.from, anchor.to, section) : null;
  if ((section === null) !== (anchor.section === null)
    || (section && anchor.section && (section.id !== anchor.section.id
      || sectionSlice?.applyFrom !== anchor.section.apply_from
      || sectionSlice?.applyTo !== anchor.section.apply_to))) {
    throw new PlanEditGuardError("The saved Plan section changed. Start a fresh edit.");
  }
  const selectedText = sectionSlice
    ? canonicalSectionMarkdownFromDraft(draftMarkdown, sectionSlice.rootContent)
    : editor.state.doc.textBetween(anchor.from, anchor.to, "\n");
  if (await sha256(selectedText) !== selectedTextSha256) {
    throw new PlanEditGuardError("The saved selected text changed. Start a fresh edit.");
  }
  let selection: TextSelection;
  try {
    selection = TextSelection.create(editor.state.doc, anchor.anchor, anchor.head);
  } catch {
    throw new PlanEditGuardError("The saved selection is outside this Plan. Start a fresh edit.");
  }
  if (selection.anchor !== anchor.anchor || selection.head !== anchor.head
    || !isOriginCurrent()
    || !sameWorldPlanEditorBinding(input, getCurrent())
    || JSON.stringify(editor.getJSON()) !== editorJson
    || JSON.stringify(editor.state.selection.toJSON()) !== selectionJson) {
    throw new PlanEditGuardError("The Plan changed while restoring the selection. Start a fresh edit.");
  }
  editor.view.dispatch(editor.state.tr.setSelection(selection));
  const captured = await captureWorldPlanEditTarget(getCurrent(), getCurrent);
  if (JSON.stringify(captured.request.selection_anchor) !== JSON.stringify(anchor)
    || captured.request.draft_sha256 !== draftSha256
    || await sha256(captured.request.selected_text) !== selectedTextSha256) {
    throw new PlanEditGuardError("The saved selection could not be recaptured. Start a fresh edit.");
  }
  return captured;
}

function insertionForTarget(
  captured: Pick<CapturedPlanEditTarget, "editor" | "from" | "to" | "wholeBulletItem">,
  content: JSONContent[],
): {
  range: { from: number; to: number };
  content: JSONContent[];
} {
  const item = captured.wholeBulletItem;
  if (!item) {
    const start = captured.editor.state.doc.resolve(captured.from);
    const end = captured.editor.state.doc.resolve(captured.to);
    if (start.sameParent(end) && start.parent.type.name === "paragraph" && captured.from !== captured.to) {
      const replacement = content.length === 1 ? content[0] : undefined;
      const existingCallout = start.depth > 0 ? start.node(start.depth - 1) : null;
      // A matching reviewed wrapper repeats the existing callout identity.
      // Only its paragraph replaces the selected body, never the outer node.
      const repeatsExistingWrapper = replacement?.type === "callout"
        && replacement.content?.length === 1
        && existingCallout?.type.name === "callout"
        && replacement.attrs?.kind === existingCallout.attrs.kind
        && replacement.attrs?.label === existingCallout.attrs.label
        && start.parentOffset === 0
        && end.parentOffset === end.parent.content.size;
      const paragraph = repeatsExistingWrapper ? replacement.content?.[0] : replacement;
      if (paragraph?.type === "paragraph") {
        return {
          range: { from: captured.from, to: captured.to },
          content: paragraph.content ?? [],
        };
      }
    }
    if (captured.from === captured.to && start.parent.type.name === "paragraph") {
      // Inserting block content splits the current paragraph. Whitespace that
      // sat at the caret becomes leading/trailing whitespace on the new edge
      // paragraphs, which Markdown import normalizes away. Consume only that
      // adjacent whitespace so the simulated and mounted results are already
      // canonical before the loss-prevention round-trip check.
      const trailingWhitespace = start.nodeBefore?.isText
        ? start.nodeBefore.text?.match(/\s+$/u)?.[0] ?? ""
        : "";
      const leadingWhitespace = start.nodeAfter?.isText
        ? start.nodeAfter.text?.match(/^\s+/u)?.[0] ?? ""
        : "";
      return {
        range: {
          from: captured.from - trailingWhitespace.length,
          to: captured.to + leadingWhitespace.length,
        },
        content,
      };
    }
    return { range: { from: captured.from, to: captured.to }, content };
  }
  const preceding = item.precedingItems.length
    ? [{ type: "bulletList", content: item.precedingItems }]
    : [];
  const following = item.followingItems.length
    ? [{ type: "bulletList", content: item.followingItems }]
    : [];
  return {
    range: { from: item.listFrom, to: item.listTo },
    content: [...preceding, ...content, ...following],
  };
}

function validateFragment(
  markdown: string,
  sectionInventory?: WorldPlanProtectedStructureEntry[],
  playableBodyMode = false,
  expectedProtectedReferences?: string[],
): { content: JSONContent[]; canonicalMarkdown: string } {
  if (!markdown.trim() || markdown.length > 12_000) {
    throw new PlanEditGuardError("Agent returned an empty or oversized edit.");
  }
  const sectionMode = sectionInventory !== undefined;
  const startsWithFrontmatter = /^---[ \t]*\r?\n[\s\S]*?\r?\n(?:---|\.\.\.)[ \t]*(?:\r?\n|$)/.test(markdown.trimStart());
  const graphLinkFreeText = markdown.replace(/\[[^\]]*\]\(dmb-node:[^)]+\)/g, "");
  const referenceFreeText = sectionMode ? graphLinkFreeText : markdown;
  const comments = Array.from(markdown.matchAll(/<!--[\s\S]*?-->/g), (match) => match[0]);
  const expectedMarkers = sectionMode
    ? sectionInventory.filter((entry) => entry.kind === "playable-marker").map((entry) => entry.identity)
    : [];
  const expectedGraphReferenceCount = expectedProtectedReferences?.filter((reference) =>
    JSON.parse(reference).type === "graphNodeReference").length ?? 0;
  const graphLinks = Array.from(markdown.matchAll(/\[[^\]]*\]\(dmb-node:[^)]+\)/gi));
  if (
    (!sectionMode && !playableBodyMode && /^---\s*$/m.test(markdown))
    || (playableBodyMode && startsWithFrontmatter)
    || (playableBodyMode && /<!--\s*dmb-playable-element:/i.test(markdown))
    || /<\/?[A-Za-z][^>]*>/.test(markdown)
    || (sectionMode
      ? /(?:graphNodeReference|\bnode:[a-z0-9_-]+)/i.test(referenceFreeText)
        || JSON.stringify(comments) !== JSON.stringify(expectedMarkers)
      : (playableBodyMode
        ? /(?:graphNodeReference|\bnode:[a-z0-9_-]+)/i.test(graphLinkFreeText)
          || graphLinks.length !== expectedGraphReferenceCount
        : /(?:dmb-node:|graphNodeReference|\bnode:[a-z0-9_-]+)/i.test(markdown)))
    || Array.from(markdown.matchAll(/(?:^|\n)\s*>\s*\[!([^\]]+)\]/gi), ([, marker]) =>
      marker.toLowerCase()).some((marker) =>
      marker !== "decision-consequence" && !CALLOUT_KINDS.some((kind) => kind === marker))
  ) {
    throw new PlanEditGuardError("Agent proposed unsupported markup, a path, or a graph identity.");
  }
  const parsed = markdownToTiptapDoc(markdown);
  const importWarning = parsed.diagnostics.find((diagnostic) => diagnostic.level === "warning");
  if (importWarning) {
    throw new PlanEditGuardError(`Agent proposed Markdown the Plan editor cannot import safely: ${importWarning.message}`);
  }
  if (semanticMarkdownSerializationDiagnostics(parsed.doc).length) {
    throw new PlanEditGuardError("Agent proposed a component the Plan editor cannot serialize safely.");
  }
  if (playableBodyMode && (parsed.doc.content ?? []).some((node, index, content) =>
    node.type === "heading" && Number(node.attrs?.level) <= 2 && !isTableCaptionAt(content, index))) {
    throw new PlanEditGuardError("Agent proposal introduced a root Plan boundary heading into the card body.");
  }
  if (playableBodyMode && expectedProtectedReferences !== undefined) {
    const actualReferences = playableBodyProtectedReferences(parsed.doc.content ?? []);
    if (JSON.stringify(actualReferences) !== JSON.stringify(expectedProtectedReferences)) {
      throw new PlanEditGuardError("Agent proposal changed a protected card-body link or reference.");
    }
  }
  if (sectionMode) {
    const replacementInventory = worldPlanProtectedStructureInventory(parsed.doc.content ?? []);
    if (JSON.stringify(replacementInventory) !== JSON.stringify(sectionInventory)) {
      const index = sectionInventory.findIndex((entry, entryIndex) => JSON.stringify(entry) !== JSON.stringify(replacementInventory[entryIndex]));
      throw new PlanEditGuardError(`Agent proposal changed protected section identities at ${index}; expected ${JSON.stringify(sectionInventory[index])}, received ${JSON.stringify(replacementInventory[index])}; counts ${sectionInventory.length}/${replacementInventory.length}.`);
    }
  }
  const canonicalMarkdown = tiptapJsonToSemanticMarkdown(parsed.doc);
  const reparsed = markdownToTiptapDoc(canonicalMarkdown);
  if (
    reparsed.diagnostics.some((diagnostic) => diagnostic.level === "warning")
    || (!sectionMode && JSON.stringify(reparsed.doc) !== JSON.stringify(parsed.doc))
    || (sectionMode && !sameWorldPlanSemanticContent(parsed.doc.content, reparsed.doc.content))
  ) {
    throw new PlanEditGuardError("Agent proposal does not round-trip through Plan Markdown.");
  }
  return { content: parsed.doc.content ?? [], canonicalMarkdown };
}

function playableBodyProtectedReferences(nodes: JSONContent[]): string[] {
  const references: string[] = [];
  const visit = (node: JSONContent) => {
    if (node.type === "graphNodeReference") {
      references.push(JSON.stringify({
        type: node.type,
        nodeId: node.attrs?.nodeId ?? null,
        label: node.attrs?.label ?? null,
      }));
    } else if (node.type === "runbookReference") {
      references.push(JSON.stringify({
        type: node.type,
        kind: node.attrs?.kind ?? null,
        refType: node.attrs?.refType ?? null,
        refId: node.attrs?.refId ?? null,
        label: node.attrs?.label ?? null,
      }));
    }
    for (const child of node.content ?? []) visit(child);
  };
  for (const node of nodes) visit(node);
  return references;
}

export async function admitPlanEditProposal(
  captured: CapturedPlanEditTarget,
  response: PlanDocumentEditProposalResponse,
): Promise<AdmittedPlanEditProposal> {
  const request = captured.request;
  if (
    response.schema_version !== "dmb_plan_document_edit_proposal_v1"
    || response.document_id !== request.document_id
    || response.world_id !== request.world_id
    || response.session !== request.session
    || response.base_revision !== request.base_revision
    || response.base_content_sha256 !== request.base_content_sha256
    || response.draft_sha256 !== request.draft_sha256
    || response.target_kind !== request.target_kind
    || response.selected_text_sha256 !== await sha256(request.selected_text)
  ) {
    throw new PlanEditGuardError("Agent proposal does not match the captured Plan target.");
  }
  const fragment = validateFragment(response.replacement_markdown);
  return { response, ...fragment };
}

export async function admitWorldPlanEditProposal(
  captured: CapturedWorldPlanEditTarget,
  response: WorldPlanDocumentEditProposalResponse,
  expectedIdempotencyKey?: string,
): Promise<AdmittedWorldPlanEditProposal> {
  const request = captured.request;
  if (request.target_kind === "replace_playable_body") {
    const target = request.playable_target;
    const bodyTarget = captured.playableBodyTarget;
    if (!target || !bodyTarget || !expectedIdempotencyKey
      || response.schema_version !== "dmb_world_plan_document_edit_proposal_v2"
      || response.idempotency_key !== expectedIdempotencyKey
      || response.target_kind !== "replace_playable_body"
      || response.playable_target?.kind !== target.kind
      || response.playable_target?.id !== target.id
      || response.marker_grammar_version !== bodyTarget.markerGrammarVersion
      || response.body_scope !== bodyTarget.bodyScope
      || response.range_semantics_version !== bodyTarget.rangeSemanticsVersion
      || response.body_serialization_version !== bodyTarget.bodySerializationVersion
      || response.target_body_sha256 !== bodyTarget.targetBodySha256
      || response.selected_text_sha256 !== null
      || response.document_id !== request.document_id
      || response.world_id !== request.world_id
      || response.base_revision !== request.base_revision
      || response.base_content_sha256 !== request.base_content_sha256
      || response.draft_sha256 !== request.draft_sha256
      || typeof response.action_id !== "string" || !response.action_id.trim()) {
      throw new PlanEditGuardError("Agent proposal does not match the captured World Plan card target and request.");
    }
    const fragment = validateFragment(
      response.replacement_markdown,
      undefined,
      true,
      bodyTarget.protectedReferences,
    );
    return { response, ...fragment };
  }
  if (
    response.schema_version !== "dmb_world_plan_document_edit_proposal_v1"
    || typeof response.action_id !== "string"
    || !response.action_id.trim()
    || response.document_id !== request.document_id
    || response.world_id !== request.world_id
    || response.base_revision !== request.base_revision
    || response.base_content_sha256 !== request.base_content_sha256
    || response.draft_sha256 !== request.draft_sha256
    || response.target_kind !== request.target_kind
    || response.selected_text_sha256 !== await sha256(request.selected_text)
  ) {
    throw new PlanEditGuardError("Agent proposal does not match the captured World Plan target.");
  }
  const fragment = validateFragment(response.replacement_markdown, captured.sectionTarget?.protectedInventory);
  return { response, ...fragment };
}

export async function applyPlanEditProposal(args: {
  captured: CapturedPlanEditTarget;
  admitted: AdmittedPlanEditProposal;
  current: PlanEditEditorState;
  getCurrent?: () => PlanEditEditorState;
}): Promise<void> {
  const { captured, admitted } = args;
  const editor = currentEditor(args.current);
  const now = await capturePlanEditTarget(args.current);
  const live = args.getCurrent?.() ?? args.current;
  if (
    currentEditor(live) !== editor
    || editor !== captured.editor
    || live.documentId !== captured.request.document_id
    || live.worldId !== captured.request.world_id
    || live.session !== captured.request.session
    || live.baseRevision !== captured.request.base_revision
    || live.baseContentSha256 !== captured.request.base_content_sha256
    || live.sourceMarkdown !== args.current.sourceMarkdown
    || now.request.document_id !== captured.request.document_id
    || now.request.world_id !== captured.request.world_id
    || now.request.session !== captured.request.session
    || now.request.base_revision !== captured.request.base_revision
    || now.request.base_content_sha256 !== captured.request.base_content_sha256
    || now.request.draft_sha256 !== captured.request.draft_sha256
    || now.from !== captured.from
    || now.to !== captured.to
    || now.editorJson !== captured.editorJson
    || now.selectionJson !== captured.selectionJson
    || admitted.response.draft_sha256 !== captured.request.draft_sha256
  ) {
    throw new PlanEditGuardError("Plan or selection changed after the Agent proposal. Compose again.");
  }
  // Check the full resulting document, not only the fragment. Inserting a
  // component inside an existing list or pane can change its parent grammar.
  const simulated = new Editor({
    extensions: DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,
    content: editor.getJSON(),
  });
  const insertion = insertionForTarget(captured, admitted.content);
  try {
    if (!simulated.commands.insertContentAt(insertion.range, insertion.content)) {
      throw new PlanEditGuardError("Agent proposal cannot be inserted at this Plan target.");
    }
    const result = simulated.getJSON();
    if (semanticMarkdownSerializationDiagnostics(result).length) {
      throw new PlanEditGuardError("Agent proposal would make the Plan unsafe to save as Markdown.");
    }
    const serialized = tiptapJsonToSemanticMarkdown(result);
    const reimported = markdownToTiptapDoc(serialized);
    if (
      reimported.diagnostics.some((diagnostic) => diagnostic.level === "warning")
      || tiptapJsonToSemanticMarkdown(reimported.doc) !== serialized
    ) {
      throw new PlanEditGuardError("Agent proposal would not round-trip in this Plan location.");
    }
  } finally {
    simulated.destroy();
  }
  // No await separates this final live-state guard from the single mutation.
  if (
    currentEditor(args.getCurrent?.() ?? live) !== editor
    || JSON.stringify(editor.getJSON()) !== captured.editorJson
    || JSON.stringify(editor.state.selection.toJSON()) !== captured.selectionJson
  ) {
    throw new PlanEditGuardError("Plan or selection changed after the Agent proposal. Compose again.");
  }
  if (!editor.commands.insertContentAt(insertion.range, insertion.content)) {
    throw new PlanEditGuardError("The mounted Plan editor could not apply this proposal.");
  }
}

function worldPlanEditInsertion(captured: CapturedWorldPlanEditTarget, content: JSONContent[]) {
  if(captured.rootBoundary!==undefined){
    const position=planRootBoundaryPosition(captured.editor,captured.rootBoundary);
    if(captured.request.target_kind!=='insert_at_boundary'||position!==captured.from||position!==captured.to)
      throw new PlanEditGuardError('The structural insertion differs from its captured page boundary.');
    return {range:{from:position,to:position},content};
  }
  return captured.playableBodyTarget
    ? { range: { from: captured.playableBodyTarget.from, to: captured.playableBodyTarget.to }, content }
    : captured.sectionTarget
      ? { range: { from: captured.sectionTarget.applyFrom, to: captured.sectionTarget.applyTo }, content }
      : insertionForTarget(captured, content);
}

export interface WorldPlanEditContextualPreview {
  before: { markdown: string; sourceLineTarget?: MarkdownSourceLineTarget; placementLabel?: string };
  after: { markdown: string; sourceLineTarget?: MarkdownSourceLineTarget; placementLabel?: string };
}

export function previewWorldPlanEditProposal(
  captured: CapturedWorldPlanEditTarget,
  admitted: AdmittedWorldPlanEditProposal,
): WorldPlanEditContextualPreview {
  const original = JSON.parse(captured.editorJson) as JSONContent;
  const frozen = new Editor({ extensions: DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, content: original });
  try {
    const frozenCapture = { ...captured, editor: frozen };
    const insertion = worldPlanEditInsertion(frozenCapture, admitted.content);
    let rootIndex = 0;
    frozen.state.doc.forEach((_node, position, index) => {
      if (position <= insertion.range.from) rootIndex = index;
    });
    const prefix = preserveLeadingYamlFrontmatter(captured.request.draft_markdown,
      tiptapJsonToSemanticMarkdown({ type: "doc", content: (original.content ?? []).slice(0, rootIndex) }));
    const before = preserveLeadingYamlFrontmatter(captured.request.draft_markdown, tiptapJsonToSemanticMarkdown(original));
    const firstContent = before.slice(prefix.length).search(/\S/);
    const startLine = before.startsWith(prefix)
      ? before.slice(0, prefix.length + Math.max(firstContent, 0)).split("\n").length : undefined;
    if (!frozen.commands.insertContentAt(insertion.range, insertion.content)) {
      throw new PlanEditGuardError("Agent proposal cannot be previewed at this captured World Plan target.");
    }
    const after = preserveLeadingYamlFrontmatter(captured.request.draft_markdown, tiptapJsonToSemanticMarkdown(frozen.getJSON()));
    const placementLabel = captured.playableBodyTarget
      ? `Replace ${captured.playableTargetLabel || captured.playableBodyTarget.target.id} body`
      : captured.rootBoundary!==undefined ? "Insert at captured page boundary" : captured.request.target_kind === "insert_at_caret" ? "Insert at captured caret" : "Replace captured selection";
    const targetKey = `plan-edit-preview:${captured.request.document_id}:${captured.request.draft_sha256}:${captured.from}:${captured.to}:${admitted.response.action_id}`;
    return { before: { markdown: before, placementLabel,
      ...(startLine ? { sourceLineTarget: { startLine, endLine: startLine, targetKey: `${targetKey}:before` } } : {}) },
      after: { markdown: after, placementLabel,
        ...(startLine ? { sourceLineTarget: { startLine, endLine: startLine, targetKey: `${targetKey}:after` } } : {}) } };
  } finally {
    frozen.destroy();
  }
}

export async function applyWorldPlanEditProposal(args: {
  captured: CapturedWorldPlanEditTarget;
  admitted: AdmittedWorldPlanEditProposal<PlanEditApplicationIdentity>;
  getCurrent: () => WorldPlanEditEditorState;
  expectedAgentBinding: ExpectedWorldPlanEditAgentBinding;
  getAgentBinding: () => WorldPlanEditAgentBinding;
}): Promise<void> {
  const getRawCurrent = args.getCurrent;
  args = { ...args, getCurrent: () => effectiveWorldPlanEditState(getRawCurrent()) };
  const { captured, admitted } = args;
  const initial = args.getCurrent();
  const editor = currentWorldEditor(initial);
  if (editor !== captured.editor) {
    throw new PlanEditGuardError("World Plan changed after the Agent proposal. Compose again.");
  }
  const now = await captureWorldPlanEditTarget(initial, args.getCurrent);
  const live = args.getCurrent();
  if (
    currentWorldEditor(live) !== editor
    || live.documentId !== captured.request.document_id
    || live.worldId !== captured.request.world_id
    || live.baseRevision !== captured.request.base_revision
    || live.baseContentSha256 !== captured.request.base_content_sha256
    || live.sourceMarkdown !== initial.sourceMarkdown
    || live.draftGeneration !== captured.draftGeneration
    || live.selectionGeneration !== captured.selectionGeneration
    || now.request.document_id !== captured.request.document_id
    || now.request.world_id !== captured.request.world_id
    || now.request.base_revision !== captured.request.base_revision
    || now.request.base_content_sha256 !== captured.request.base_content_sha256
    || now.request.draft_sha256 !== captured.request.draft_sha256
    || (captured.rootBoundary===undefined&&(now.from !== captured.from||now.to !== captured.to))
    || now.editorJson !== captured.editorJson
    || now.selectionJson !== captured.selectionJson
    || now.playableTargetSource !== captured.playableTargetSource
    || (captured.playableBodyTarget !== undefined
      && (!now.playableBodyTarget || !samePlayableBodyTarget(captured.playableBodyTarget, now.playableBodyTarget)))
    || (captured.playableBodyTarget !== undefined
      && now.playableTargetGeneration !== captured.playableTargetGeneration)
    || admitted.response.document_id !== captured.request.document_id
    || admitted.response.world_id !== captured.request.world_id
    || admitted.response.draft_sha256 !== captured.request.draft_sha256
  ) {
    throw new PlanEditGuardError("World Plan or selection changed after the Agent proposal. Compose again.");
  }
  if (captured.sectionTarget) {
    const reviewed = markdownToTiptapDoc(admitted.canonicalMarkdown);
    if (reviewed.diagnostics.some((diagnostic) => diagnostic.level === "warning")
      || !sameWorldPlanSemanticContent(admitted.content, reviewed.doc.content)) {
      throw new PlanEditGuardError("The reviewed World Plan edit changed after it was prepared. Compose again.");
    }
  }
  const simulated = new Editor({
    extensions: DEFAULT_MARKDOWN_EDITOR_EXTENSIONS,
    content: editor.getJSON(),
  });
  const insertion = worldPlanEditInsertion(captured, admitted.content);
  try {
    if (!simulated.commands.insertContentAt(insertion.range, insertion.content)) {
      throw new PlanEditGuardError("Agent proposal cannot be inserted at this World Plan target.");
    }
    const result = simulated.getJSON();
    const resultRootContent = result.content ?? [];
    if(captured.rootBoundary!==undefined){
      const original=(JSON.parse(captured.editorJson) as JSONContent).content??[];
      const index=captured.rootBoundary;
      if(resultRootContent.length!==original.length+admitted.content.length
        ||JSON.stringify(resultRootContent.slice(0,index))!==JSON.stringify(original.slice(0,index))
        ||JSON.stringify(resultRootContent.slice(index+admitted.content.length))!==JSON.stringify(original.slice(index)))
        throw new PlanEditGuardError('Boundary insertion would change existing page content.');
    }
    if (captured.playableBodyTarget) {
      const originalDocument = JSON.parse(captured.editorJson) as JSONContent;
      if (!playableBodyProtectedStructureMatches(originalDocument, result, captured.playableBodyTarget)) {
        throw new PlanEditGuardError("Agent proposal changed card identity, option edges, sibling content, or another protected Plan structure.");
      }
    }
    if (captured.sectionTarget) {
      const { applyRootEndIndex, applyRootStartIndex } = captured.sectionTarget;
      const originalRootContent = (JSON.parse(captured.editorJson) as JSONContent).content ?? [];
      const originalPrefix = originalRootContent.slice(0, applyRootStartIndex);
      const originalSuffix = originalRootContent.slice(applyRootEndIndex);
      const resultSuffixStart = resultRootContent.length - originalSuffix.length;
      if (
        resultRootContent.length !== originalPrefix.length + admitted.content.length + originalSuffix.length
        || JSON.stringify(resultRootContent.slice(0, originalPrefix.length)) !== JSON.stringify(originalPrefix)
        || resultSuffixStart < originalPrefix.length
        || JSON.stringify(resultRootContent.slice(resultSuffixStart)) !== JSON.stringify(originalSuffix)
      ) {
        throw new PlanEditGuardError("Agent proposal would change Plan content outside the selected heading section.");
      }
      const resultInventory = worldPlanProtectedStructureInventory(result.content ?? []);
      const expectedInventory = captured.sectionTarget.fullDocumentInventory;
      if (JSON.stringify(resultInventory) !== JSON.stringify(expectedInventory)) {
        const index = expectedInventory.findIndex((entry, entryIndex) => JSON.stringify(entry) !== JSON.stringify(resultInventory[entryIndex]));
        throw new PlanEditGuardError(`Agent proposal would change protected Plan identities (${expectedInventory.length}/${resultInventory.length}, at ${index}: ${JSON.stringify(expectedInventory[index])} <> ${JSON.stringify(resultInventory[index])}).`);
      }
    }
    if (semanticMarkdownSerializationDiagnostics(result).length) {
      throw new PlanEditGuardError("Agent proposal would make the Plan unsafe to save as Markdown.");
    }
    const serialized = tiptapJsonToSemanticMarkdown(result);
    const reimported = markdownToTiptapDoc(serialized);
    const reserialized = tiptapJsonToSemanticMarkdown(reimported.doc);
    if (captured.playableBodyTarget) {
      const originalDocument = JSON.parse(captured.editorJson) as JSONContent;
      const roundTripEditor = new Editor({ extensions: DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, content: reimported.doc });
      try {
        roundTripEditor.state.doc.check();
        if (!playableBodyProtectedStructureMatches(originalDocument, roundTripEditor.getJSON(), captured.playableBodyTarget)) {
          throw new PlanEditGuardError("Agent proposal would change protected card or sibling structure after Markdown reload.");
        }
        const roundTripTarget = await resolvePlayableBodyTarget(roundTripEditor, captured.playableBodyTarget.target);
        if (roundTripTarget.targetBodyMarkdown !== admitted.canonicalMarkdown) {
          throw new PlanEditGuardError("The reviewed card body changed during Markdown reload.");
        }
      } finally {
        roundTripEditor.destroy();
      }
    }
    if (captured.sectionTarget) {
      const { applyRootStartIndex, fullDocumentInventory, roundTripPrefix, roundTripSuffix } = captured.sectionTarget;
      const reimportedRootContent = reimported.doc.content ?? [];
      const suffixStart = reimportedRootContent.length - roundTripSuffix.length;
      const reimportedInventory = worldPlanProtectedStructureInventory(reimportedRootContent);
      if (
        reimportedInventory.length !== fullDocumentInventory.length
        || JSON.stringify(reimportedInventory) !== JSON.stringify(fullDocumentInventory)
        || suffixStart < applyRootStartIndex
        || JSON.stringify(reimportedRootContent.slice(0, applyRootStartIndex)) !== JSON.stringify(roundTripPrefix)
        || JSON.stringify(reimportedRootContent.slice(suffixStart)) !== JSON.stringify(roundTripSuffix)
      ) {
        throw new PlanEditGuardError("Agent proposal would change content outside the selected heading section after Markdown reload.");
      }
      if (!sameWorldPlanSemanticContent(admitted.content, reimportedRootContent.slice(applyRootStartIndex, suffixStart))) {
        throw new PlanEditGuardError("Agent proposal would change content inside the selected heading section after Markdown reload.");
      }
    }
    if (
      reimported.diagnostics.some((diagnostic) => diagnostic.level === "warning")
      || (!captured.sectionTarget && reserialized !== serialized)
    ) {
      throw new PlanEditGuardError("Agent proposal would not round-trip safely in this Plan location.");
    }
  } finally {
    simulated.destroy();
  }

  const finalState = args.getCurrent();
  if (
    currentWorldEditor(finalState) !== editor
    || finalState.documentId !== captured.request.document_id
    || finalState.worldId !== captured.request.world_id
    || finalState.baseRevision !== captured.request.base_revision
    || finalState.baseContentSha256 !== captured.request.base_content_sha256
    || finalState.draftGeneration !== captured.draftGeneration
    || finalState.selectionGeneration !== captured.selectionGeneration
    || finalState.playableTargetSource !== captured.playableTargetSource
    || finalState.playableTargetStale === true
    || (finalState.playableTargetGeneration ?? 0) !== (captured.playableTargetGeneration ?? 0)
    || (finalState.playableTarget?.kind ?? null) !== (captured.playableBodyTarget?.target.kind ?? null)
    || (finalState.playableTarget?.id ?? null) !== (captured.playableBodyTarget?.target.id ?? null)
    || JSON.stringify(editor.getJSON()) !== captured.editorJson
    || JSON.stringify(editor.state.selection.toJSON()) !== captured.selectionJson
  ) {
    throw new PlanEditGuardError("World Plan or selection changed after the Agent proposal. Compose again.");
  }
  // This getter reads the current provider scope/thread. Never fall back to the
  // captured binding when the provider reports null or a different scope.
  assertWorldPlanAgentBinding(args.getAgentBinding(), args.expectedAgentBinding);
  if (!editor.commands.insertContentAt(insertion.range, insertion.content)) {
    throw new PlanEditGuardError("The mounted World Plan editor could not apply this proposal.");
  }
}
