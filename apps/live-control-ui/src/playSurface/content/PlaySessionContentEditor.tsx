import { useToolboxImages } from "../../media/useToolboxImages";
import { WorldContextPicker } from "../../worldContext/WorldContextPicker";
import { addPlayWorldContext } from "./addPlayWorldContext";
import { createPlaySceneEditBridge } from "../agentEdit/playSceneEditBridge";
import { editorExcerpt, watchEditorExcerpt, useDraftAccount } from "../../agentInteraction/workingTarget";
import { usePublishPlaySceneEditBridge } from "../../agentInteraction/WorldAgentConversation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { Editor, JSONContent } from "@tiptap/core";
import { useAgentInteraction } from "../../agentInteraction/useAgentInteraction";
import { createPortal } from "react-dom";
import { playInlineSceneBody } from "./playInlineSceneBody";
import { markdownToTiptapDoc } from "../../tiptap/markdown/markdownToTiptap";
import { tiptapJsonToSemanticMarkdown } from "../../tiptap/markdown/calloutMarkdown";
import { markdownDraftIssues } from "../../tiptap/markdown/semanticMarkdownSafety";
import { SurfaceContextStatus } from "../../surfaceInteraction/contextHost";
import { buildSurfaceInteractionIdentity } from "../../surfaceInteraction/surfaceIdentity";
import { PlaySurfaceContext } from "../components/PlaySurfaceContext";
import { usePlayRunContentController } from "./usePlayRunContentController";
import type { PlayRunContent } from "../playRunContentTypes";
import "./playSessionContentEditor.css";

import { ComponentLoadBoundary, deferredComponent } from "../../ui/deferredComponent";
import { PlaySessionVisualEditor } from "./PlaySessionVisualEditor";

const PlaySessionImageStudio = deferredComponent(() => import("./PlaySessionImageStudio").then(module => ({ default: module.PlaySessionImageStudio })), "Image Studio");

export function PlaySessionContentEditor({
  content,
  currentSceneId,
  displayedSceneId,
  bodyTarget,
  planContextTarget = null,
  sceneContextTarget = null,
  imagesSlot,
  onAcceptedContent,
  onUnsubmittedChange,
  runRevision,
  canPropose = false,
  externalMutationBlocked = false,
}: {
  content: PlayRunContent;
  runRevision?: number;
  canPropose?: boolean;
  externalMutationBlocked?: boolean;
  currentSceneId: string | null;
  displayedSceneId: string | null;
  bodyTarget: HTMLDivElement | null;
  planContextTarget?: HTMLDivElement | null;
  sceneContextTarget?: HTMLDivElement | null;
  imagesSlot: HTMLDivElement | null;
  onAcceptedContent: (content: PlayRunContent) => void;
  onUnsubmittedChange: (hasUnsubmitted: boolean) => void;
}) {
  const controller = usePlayRunContentController(content, onAcceptedContent, onUnsubmittedChange);
  const [editorEpoch, setEditorEpoch] = useState(0);
  const [visualEditor, setVisualEditor] = useState<Editor | null>(null);
  // Validation and the following render inspect the same full draft. Cache one exact source per displayed scene.
  const readSlice = useMemo(() => {
    let last: { source: string; slice: ReturnType<typeof playInlineSceneBody> } | undefined;
    return (source: string) => {
      if (!displayedSceneId) return null;
      if (last?.source !== source) last = { source, slice: playInlineSceneBody(source, displayedSceneId) };
      return last.slice;
    };
  }, [displayedSceneId]);
  const slice = readSlice(controller.state.draftMarkdown);
  const imported = useMemo(() => slice ? markdownToTiptapDoc(slice.markdown) : null, [slice]);
  const identityKey = `${content.world_id}:${content.run_id}:${content.origin.playable_work_revision_id}:${content.origin.playable_content_sha256}`;
  const sceneEditorState = useRef({ content: controller.state.accepted, runRevision: runRevision ?? content.observed_run_revision,
    sceneId: currentSceneId, clean: !controller.hasUnsubmittedContent, allowed: canPropose && !externalMutationBlocked,
    draftMarkdown: controller.state.draftMarkdown, applyReviewed: controller.applyReviewed, remount: () => setEditorEpoch(value => value + 1) });
  sceneEditorState.current = { content: controller.state.accepted, runRevision: runRevision ?? content.observed_run_revision,
    sceneId: currentSceneId, clean: !controller.hasUnsubmittedContent, allowed: canPropose && !externalMutationBlocked,
    draftMarkdown: controller.state.draftMarkdown, applyReviewed: controller.applyReviewed, remount: () => setEditorEpoch(value => value + 1) };
  const sceneEditBridge = useMemo(() => createPlaySceneEditBridge(() => sceneEditorState.current), [identityKey]);

  const updateFromVisual = useCallback((json: JSONContent, editor: Editor, meta: { programmatic: boolean }) => {
    if (meta.programmatic || !slice || !displayedSceneId || editor !== visualEditor) return;
    try {
      const diagnostics = markdownDraftIssues(json);
      const body = tiptapJsonToSemanticMarkdown(json).trim();
      const original = controller.state.draftMarkdown;
      const markdown = original.slice(0, slice.start) + (body ? "\n\n" + body : "") + "\n\n" + original.slice(slice.end);
      const updatedSlice = readSlice(markdown);
      if (!updatedSlice || updatedSlice.start !== slice.start || updatedSlice.markdown !== body) {
        throw new Error("Keep document-level headings and scene structure outside the scene text.");
      }
      controller.changeDraft(markdown, diagnostics);
    } catch (error) {
      controller.changeDraft(controller.state.draftMarkdown, [error instanceof Error ? error.message : "Could not save this scene edit."]);
    }
  }, [slice, readSlice, displayedSceneId, visualEditor, controller.changeDraft, controller.state.draftMarkdown]);

  const mediaIdentity = `${identityKey}:${displayedSceneId ?? "none"}`;
  const [mediaTarget, setMediaTarget] = useState<string | null>(null);
  const { close: closeToolbox } = useAgentInteraction();
  useEffect(() => { setMediaTarget(null); }, [mediaIdentity]);
  const mediaVersion = `${controller.state.accepted.edition_revision_id ?? "pinned"}:${controller.state.draftGeneration}:${controller.state.editorRevision}:${runRevision ?? content.observed_run_revision}`;
  const canRender = bodyTarget && bodyTarget.dataset.sceneId === displayedSceneId && imported
    && !imported.diagnostics.some(item => item.level === "warning");
  const clickPosition = useRef<{ left: number; top: number } | null>(null);
  const [activeBody, setActiveBody] = useState<HTMLDivElement | null>(null);
  const editEnabled = Boolean(canRender && !externalMutationBlocked && controller.state.saveState !== "recovering");
  useEffect(() => {
    if (!editEnabled || !bodyTarget) return;
    const reader = bodyTarget.nextElementSibling;
    if (!(reader instanceof HTMLElement)) return;
    reader.tabIndex = 0;
    reader.setAttribute("aria-label", "Scene body. Press Enter to edit.");
    const activate = (event: MouseEvent | KeyboardEvent) => {
      if (event.target instanceof Element && event.target.closest("a, button, input, select, summary, [role=button]")) return;
      if (event instanceof KeyboardEvent && event.key !== "Enter") return;
      clickPosition.current = event instanceof MouseEvent && event.detail > 0
        ? { left: event.clientX, top: event.clientY } : null;
      setActiveBody(bodyTarget);
    };
    const exit = (event: KeyboardEvent) => {
      if (event.key !== "Escape" || event.defaultPrevented) return;
      setActiveBody(null);
      setMediaTarget(null);
      requestAnimationFrame(() => reader.focus());
    };
    reader.addEventListener("click", activate);
    reader.addEventListener("keydown", activate);
    bodyTarget.addEventListener("keydown", exit);
    return () => {
      reader.removeAttribute("tabindex");
      reader.removeAttribute("aria-label");
      reader.removeEventListener("click", activate);
      reader.removeEventListener("keydown", activate);
      bodyTarget.removeEventListener("keydown", exit);
    };
  }, [bodyTarget, editEnabled]);
  const editing = activeBody === bodyTarget && bodyTarget !== null;
  // Never capture the full Run or invoke the edit bridge for a discussion.
  // The Run controller outlives inline editors. Its recovery journal has no
  // account identity, so only offer work after a clean baseline on this mount.
  const [runDraft] = useState(() => ({}));
  const account = useDraftAccount(runDraft);
  const cleanBasis = useRef(!controller.hasUnsubmittedContent);
  useEffect(() => {
    if (!controller.hasUnsubmittedContent) cleanBasis.current = true;
  }, [controller.hasUnsubmittedContent]);
  const sceneDraft = useMemo(() => {
    if (!account || !cleanBasis.current || !editing || !editEnabled || !displayedSceneId || !visualEditor || visualEditor.isDestroyed
        || !controller.hasUnsubmittedContent || controller.state.serializationIssues.length) return;
    return {account, worldId:content.world_id, runId:content.run_id, revision:runRevision ?? content.observed_run_revision, sceneId:displayedSceneId,
      watchExcerpt:(invalidate:()=>void) => watchEditorExcerpt(visualEditor,invalidate),
      read:() => visualEditor.isDestroyed || !visualEditor.isEditable ? null : editorExcerpt(visualEditor,"")};
  }, [account, editing, editEnabled, visualEditor, displayedSceneId, runRevision, content.observed_run_revision, controller.hasUnsubmittedContent,
      controller.state.serializationIssues.length, content.world_id, content.run_id]);
  usePublishPlaySceneEditBridge(sceneEditBridge, sceneDraft);
  useEffect(() => {
    if (!visualEditor || !editing || mediaTarget !== null) return;
    const frame = requestAnimationFrame(() => {
      if (visualEditor.isDestroyed) return;
      const position = clickPosition.current;
      clickPosition.current = null;
      visualEditor.commands.focus((position && typeof document.elementFromPoint === "function" && visualEditor.view.posAtCoords(position)?.pos) || "start");
    });
    return () => cancelAnimationFrame(frame);
  }, [visualEditor, editing, mediaTarget]);
  const mediaCanEdit = Boolean(canRender && !externalMutationBlocked && ["saved", "dirty"].includes(controller.state.saveState));
  useToolboxImages(imagesSlot, mediaCanEdit, () => {
    setActiveBody(bodyTarget);
    setMediaTarget(mediaIdentity);
    closeToolbox();
  });

  const discardDraftForLatest = () => {
    controller.useLatestDiscardingDraft();
  };

  const savedLabel = controller.state.saveState === "saved"
    ? `Saved ${controller.state.savedAt ? new Date(controller.state.savedAt).toLocaleTimeString() : ""}`.trim()
    : controller.state.saveState === "dirty" ? "Unsaved changes · saving automatically"
      : controller.state.saveState === "saving" ? "Saving session copy…"
        : controller.state.saveState === "recovering" ? "Checking saved session…"
          : controller.state.saveState === "unknown" ? "Save outcome needs checking"
            : controller.state.saveState === "conflict" ? "Another saved version needs review"
              : controller.state.saveState === "invalid" ? "Fix this edit before it can save"
                : controller.state.saveState === "rejected" ? "This edit was rejected"
                : "Recovery storage needs attention";

  const { world_id, run_id, origin } = content;
  const { playable_artifact_id, playable_revision, playable_work_revision_id, playable_content_sha256 } = origin;
  const saved = controller.state.saveState === "saved";
  const saveStatus = useMemo(() => {
    const identity = buildSurfaceInteractionIdentity({
      surfaceId: "play",
      instanceParts: ["play", world_id, run_id, playable_artifact_id, String(playable_revision),
        playable_work_revision_id, playable_content_sha256],
    });
    return (
      <PlaySurfaceContext id="play-editor-context" order={30} identity={identity}>
        <SurfaceContextStatus data-testid="play-canvas-save-status" tone={saved ? "neutral" : "warning"}>
          <span tabIndex={0} title={savedLabel}>{saved ? "Saved" : savedLabel}</span>
        </SurfaceContextStatus>
      </PlaySurfaceContext>
    );
  }, [world_id, run_id, playable_artifact_id, playable_revision, playable_work_revision_id,
    playable_content_sha256, saved, savedLabel]);

  const contextPicker = (sceneId?: string) => (
    <WorldContextPicker worldId={content.world_id} collapsible onAdd={(pin, nodeId, label, role) => {
      if (pin.managed_world_id !== content.world_id || pin.scope_mode !== "world" || pin.campaign_id !== null) {
        throw new Error("Choose an object from this session’s World.");
      }
      if (externalMutationBlocked || !["saved", "dirty"].includes(controller.state.saveState)
        || controller.state.serializationIssues.length) {
        throw new Error("Resolve the pending session change before adding context.");
      }
      const markdown = addPlayWorldContext(controller.state.draftMarkdown, { nodeId, label, role }, sceneId);
      controller.changeDraft(markdown);
    }} />
  );

  return (
    <>
    {saveStatus}
    {planContextTarget && createPortal(contextPicker(), planContextTarget)}
    {sceneContextTarget && displayedSceneId && sceneContextTarget.dataset.sceneId === displayedSceneId &&
      createPortal(contextPicker(displayedSceneId), sceneContextTarget, displayedSceneId)}
    {imagesSlot && createPortal(
      <section aria-label="Play images">
        {!mediaCanEdit && <p>Open an editable scene and resolve any pending save or roll to add images.</p>}
      </section>, imagesSlot)}
    {mediaTarget === mediaIdentity && visualEditor ? (
        <PlaySessionImageStudio key={mediaIdentity} editor={visualEditor} identity={mediaIdentity} version={mediaVersion}
          canEdit={mediaCanEdit} onClose={() => setMediaTarget(null)} />
    ) : null}
    {bodyTarget && bodyTarget.dataset.sceneId === displayedSceneId && !canRender &&
      createPortal(<p className="play-inline-scene-notice">Edit the source document to change this card’s structure or content.</p>, bodyTarget)}
    {canRender && editing && createPortal(
      <ComponentLoadBoundary key={`${mediaIdentity}:${editorEpoch}`} label="scene editor" retry={() => setEditorEpoch(value => value + 1)}>
        <PlaySessionVisualEditor
          content={imported.doc}
          editable={!externalMutationBlocked && controller.state.saveState !== "recovering"}
          documentKey={`${mediaIdentity}:${controller.state.editorRevision}:${editorEpoch}`}
          onUpdate={updateFromVisual} onEditorChange={setVisualEditor} />
      </ComponentLoadBoundary>, bodyTarget)}
    <section className="play-session-content" data-save-state={controller.state.saveState} aria-label="Play session copy">

      {controller.state.message ? <p className="play-session-content__message" role={controller.state.saveState === "invalid" || controller.state.saveState === "rejected" || controller.state.saveState === "storage-error" ? "alert" : "status"}>{controller.state.message}</p> : null}
      {controller.state.serializationIssues.length ? (
        <ul className="play-session-content__issues" aria-label="Markdown save issues">
          {controller.state.serializationIssues.map((issue, index) => <li key={`${issue}:${index}`}>{issue}</li>)}
        </ul>
      ) : null}

      {controller.state.saveState === "unknown" ? <button type="button" onClick={controller.retryRecovery}>Check this save</button> : null}
      {controller.state.saveState === "conflict" ? <button type="button" onClick={controller.reviewLatest}>Load latest for review</button> : null}
      {controller.state.latestRemote ? (
        <section className="play-session-content__review" aria-label="Session copy conflict review">
          <h2>Review the latest saved version</h2>
          <p>Your draft and the current saved copy are shown before you choose what to continue.</p>
          <details><summary>Your draft</summary><pre>{controller.state.draftMarkdown}</pre></details>
          <details><summary>Latest saved copy · revision {controller.state.latestRemote.edition_revision}</summary><pre>{controller.state.latestRemote.markdown}</pre></details>
          <div className="play-session-content__actions">
            <button type="button" onClick={discardDraftForLatest}>Use latest and discard my draft</button>
            <button type="button" onClick={controller.keepDraftOnLatest}>I reviewed it · keep my draft on latest</button>
          </div>
        </section>
      ) : null}

      {controller.state.saveState === "invalid" || controller.state.saveState === "rejected"
        ? <button type="button" onClick={() => { controller.resetDraftFromAccepted(); setEditorEpoch(value => value + 1); }}>Discard draft</button>
        : null}
    </section>
    </>
  );
}
