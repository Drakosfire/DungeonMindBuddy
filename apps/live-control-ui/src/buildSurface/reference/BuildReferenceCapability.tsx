import { WorldContextRailToggle } from "../../worldContext/WorldContextRailToggle";
import { RailResizeHandle } from "../../shared/RailResizeHandle";
import { useOptionalSurfaceContext, useSurfaceContextContribution, type SurfaceContextContribution } from "../../surfaceInteraction/contextHost";
import { WorldContextPanel } from "../../worldContext/WorldContextPanel";
import { WorldContextPicker } from "../../worldContext/WorldContextPicker";
import { worldContextReferences } from "../../worldContext/worldContextReferences";
import { addDocumentWorldReference, removeDocumentWorldReference } from "../../worldContext/documentWorldContext";
import { LAYOUT_EDITABILITY_EVENT } from '../../tiptap/pageComposer/contextualLayout';
import { pageComposerActions } from '../../tiptap/pageComposer/PageRow';
import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { Node as ProseMirrorNode } from '@tiptap/pm/model';
import type { Editor, JSONContent } from '@tiptap/core';
import { useAgentInteraction } from '../../agentInteraction/AgentInteractionProvider';
import { usePublishSurfaceInteraction } from '../../agentInteraction/usePublishSurfaceInteraction';
import type { InspectionPin } from '../../api/nativeGraphInspection';
import {readCurrentNativeObjectReference} from '../../graphLens/readCurrentNativeObjectReference';
import type { AuthoredGraphReferenceV1 } from '../../api/types';
import { GraphNodeChipRuntimeProvider } from '../../graphReference/GraphNodeChipRuntime';
import { insertMarkdownReference } from '../../graphReference/insertMarkdownReference';
import { NativeGraphObjectPreview } from '../../graphLens/NativeGraphObjectPreview';
import { useOptionalMarkdownCanvasSession } from '../../markdownCanvas/MarkdownCanvasSession';
import { useSelectedWorldAdmission } from '../../selectedWorld/SelectedWorldContext';
import { useRulesLookupProjection } from '../../rulesLookup/rulesLookupProjection';
import { useStatblockWorkbenchProjection } from '../../statblocks/statblockWorkbenchProjection';
import { isEditorInteractive } from '../../workspaceDocument/workspaceDocumentAuthoringMachine';
import { buildBuildSurfaceInteractionPublication, type BuildReferenceContextBinding } from './buildBuildSurfaceInteractionPublication';
import { BUILD_REFERENCE_CONTEXT_BINDING_ID, BUILD_REFERENCE_SEARCH_PROJECTION_ID } from './buildReferenceIds';
import { BuildReferenceSearchProjection } from './BuildReferenceSearchProjection';
// ProseMirror shares immutable blocks across edits. Keep whole matching blocks so
// role labels, nested layout and map captions retain their authored context.
const contextBlocks = new WeakMap<ProseMirrorNode, JSONContent | null>();

function hasContext(node: ProseMirrorNode): boolean {
    if (node.type.name === 'runbookReference' || node.type.name === 'mediaImage') return true;
    for (let i = 0; i < node.childCount; i++) {
        if (hasContext(node.child(i))) return true;
    }
    return false;
}

function documentContextContent(doc: ProseMirrorNode | null) {
    const content: JSONContent[] = [];
    doc?.forEach(block => {
        let value = contextBlocks.get(block);
        if (value === undefined) {
            value = hasContext(block) ? block.toJSON() as JSONContent : null;
            contextBlocks.set(block, value);
        }
        if (value) content.push(value);
    });
    return content;
}

function ContextToolbar({ contribution }: { contribution: SurfaceContextContribution }) {
    useSurfaceContextContribution(contribution);
    return null;
}

const unavailablePhases = new Set(['unloaded', 'loading', 'load_error', 'conflict']);
export interface BuildReferenceCapabilityProps {
    documentId: string | null;
    children?: ReactNode;
}
/** The admitted document owns World identity. Campaign labels are not Graph scopes. */
export function BuildReferenceCapability({ documentId, children }: BuildReferenceCapabilityProps) {
    const session = useOptionalMarkdownCanvasSession();
    const selection = useSelectedWorldAdmission();
    const { registerProjectionCatalog } = useAgentInteraction();
    const acceptedDocument = useMemo(() => {
        if (!documentId || session?.documentId !== documentId || !session.record || session.record.document_id !== documentId || unavailablePhases.has(session.phase))
            return null;
        return { documentId, worldId: session.record.world_id?.trim() || null };
    }, [documentId, session?.documentId, session?.record?.document_id, session?.record?.world_id, session?.phase]);
    const worldId = acceptedDocument?.worldId
        && selection.kind !== 'loading' && selection.kind !== 'error'
        && (selection.kind !== 'managed' || selection.worldId === acceptedDocument.worldId)
        ? acceptedDocument.worldId : null;
    const owner = useMemo(() => ({ documentId: acceptedDocument?.documentId ?? null, worldId, editor: session?.editor ?? null }), [acceptedDocument?.documentId, worldId, session?.editor]);
    const live = useRef<typeof owner | null>(null);
    const request = useRef<AbortController | null>(null);
    const contextTrigger = useRef<HTMLElement | null>(null);
    const [contextError, setContextError] = useState<string | null>(null);
    const [preview, setPreview] = useState<AuthoredGraphReferenceV1 | null>(null);
    const [opening, setOpening] = useState<{
        nodeId: string;
        error: string | null;
    } | null>(null);
    useLayoutEffect(() => {
        live.current = owner;
        setPreview(null);
        setOpening(null);
        setContextError(null);
        contextTrigger.current = null;
        return () => { live.current = null; request.current?.abort(); };
    }, [owner]);
    const insertionAllowed = Boolean(owner.editor && !owner.editor.isDestroyed && session && isEditorInteractive(session.phase) && worldId);
    const liveInsertionAllowed = useRef(false);
    useLayoutEffect(() => { liveInsertionAllowed.current = insertionAllowed; return () => { liveInsertionAllowed.current = false; }; }, [insertionAllowed]);
    const insertChip = useCallback((pin: InspectionPin, nodeId: string, label: string) => {
        if (live.current !== owner || !liveInsertionAllowed.current || !owner.editor || owner.editor.isDestroyed || pin.managed_world_id !== owner.worldId || pin.scope_mode !== 'world' || pin.campaign_id !== null)
            return;
        insertMarkdownReference(owner.editor, { kind: 'ref', refType: 'graph-node', refId: nodeId, label });
    }, [owner]);
    const openNode = useCallback(async (nodeId: string, sourceEditor?: Editor) => {
        // TipTap portals may use the module fallback runtime. Never use that fallback
        // to resolve another editor's link under this document's World authority.
        if (live.current !== owner || !owner.worldId || !owner.documentId || !sourceEditor || sourceEditor !== owner.editor || sourceEditor.isDestroyed)
            return;
        request.current?.abort();
        const abort = new AbortController();
        request.current = abort;
        setPreview(null);
        setOpening({ nodeId, error: null });
        try {
            const reference = await readCurrentNativeObjectReference(owner.worldId, nodeId, abort.signal);
            if (abort.signal.aborted || live.current !== owner)
                return;
            setOpening(null);
            setPreview(reference);
        }
        catch (error) {
            if (!abort.signal.aborted && live.current === owner)
                setOpening({ nodeId, error: error instanceof Error ? error.message : 'This object could not be opened.' });
        }
    }, [owner]);
    const referenceContext = useMemo<BuildReferenceContextBinding | null>(() => worldId && acceptedDocument ? {
        schema: 'dmb_build_reference_context_v3', documentId: acceptedDocument.documentId, worldId, insertChip, editorInsertDisabled: !insertionAllowed,
    } : null, [worldId, acceptedDocument, insertChip, insertionAllowed]);
    const [layoutRevision, refreshLayout] = useState(0);
    useEffect(() => {
        const editor = session?.editor;
        if (!editor || editor.isDestroyed) return;
        const update = () => refreshLayout(value => value + 1);
        const editorDOM = editor.view.dom;
        editorDOM.addEventListener(LAYOUT_EDITABILITY_EVENT, update);
        editor.on('transaction', update); editor.on('update', update); editor.on('destroy', update);
        return () => { editorDOM.removeEventListener(LAYOUT_EDITABILITY_EVENT, update); editor.off('transaction', update); editor.off('update', update); editor.off('destroy', update); };
    }, [session?.editor]);
    const layoutAllowed = Boolean(acceptedDocument && session?.pageComposerEnabled && !session.pageComposerDisabledReason
        && isEditorInteractive(session.phase) && session.editor?.isEditable && !session.editor.isDestroyed);
    const liveLayoutAllowed = useRef(false);
    useLayoutEffect(() => { liveLayoutAllowed.current = layoutAllowed; return () => { liveLayoutAllowed.current = false; }; }, [layoutAllowed]);
    const layoutActions = useMemo(() => {
        const editor = owner.editor;
        if (!session?.pageComposerEnabled || !editor || editor.isDestroyed) return [];
        return pageComposerActions(editor).map(action => ({ ...action, enabled: layoutAllowed && action.enabled, invoke: () => {
            if (live.current !== owner || !liveLayoutAllowed.current || editor.isDestroyed || !editor.isEditable) return;
            // Recheck the live selection before applying a layout command.
            const currentAction = pageComposerActions(editor).find(candidate => candidate.id === action.id);
            if (currentAction?.enabled) currentAction.invoke();
        } }));
    }, [owner, session?.pageComposerEnabled, layoutAllowed, layoutRevision]);
    const publication = useMemo(() => buildBuildSurfaceInteractionPublication({ documentId, acceptedDocument, referenceContext }), [documentId, acceptedDocument, referenceContext]);
    usePublishSurfaceInteraction(publication);
    useRulesLookupProjection('build', true);
    useStatblockWorkbenchProjection('build');
    useEffect(() => registerProjectionCatalog({ projectionId: BUILD_REFERENCE_SEARCH_PROJECTION_ID, surfaceId: 'build', kind: 'tool', preferredSize: 'wide', requiredBindingIds: [BUILD_REFERENCE_CONTEXT_BINDING_ID], render: ({ bindings }) => <BuildReferenceSearchProjection bindings={bindings}/> }), [registerProjectionCatalog]);
    const runtime = useMemo(() => ({ nodeViews: {}, activeNodeId: preview?.node_id ?? null, onSelectNode: () => undefined, onSelectEditorNode: (nodeId: string, editor: Editor) => { void openNode(nodeId, editor); }, exactGraphScope: null }), [preview?.node_id, openNode]);
    const contextDoc = worldId && owner.editor && !owner.editor.isDestroyed ? owner.editor.state.doc : null;
    const contextContent = useMemo(() => documentContextContent(contextDoc), [contextDoc]);
    const contextReferences = useMemo(() => worldContextReferences(contextContent), [contextContent]);
    const closeContextObject = () => {
        request.current?.abort();
        setOpening(null);
        setPreview(null);
        const trigger = contextTrigger.current;
        contextTrigger.current = null;
        requestAnimationFrame(() => {
            if (live.current === owner && trigger?.isConnected) trigger.focus();
        });
    };
    const contextRailId = useId();
    const [contextExpanded, setContextExpanded] = useState(true);
    const showContext = Boolean(worldId && acceptedDocument && owner.editor);
    const contextToolbar = useMemo(() => showContext ? <WorldContextRailToggle expanded={contextExpanded}
        controls={contextRailId} onToggle={() => setContextExpanded(value => !value)} /> : null,
    [showContext, contextExpanded, contextRailId]);
    const hasContextToolbar = Boolean(useOptionalSurfaceContext());
    const canEditContext = insertionAllowed && owner.editor?.isEditable;
    if (!documentId && !children) return null;
    return <GraphNodeChipRuntimeProvider value={runtime}>
  {hasContextToolbar && showContext && <ContextToolbar contribution={{
    id: "build-document-context", order: 20, surfaceIdentity: publication.identity, content: contextToolbar,
  }} />}
  <div className="build-document-context-layout">
  <div className="build-document-context-main">
  {acceptedDocument && layoutActions.length > 0 && <details>
    <summary>Page layout</summary>
    <div role="group" aria-label="Create page layout">
      {layoutActions.map(action => <button key={action.id} type="button" disabled={!action.enabled}
        onClick={action.invoke}>{action.label}</button>)}
    </div>
  </details>}
  {children ?? null}
  </div>
  {worldId && acceptedDocument && owner.editor && <div id={contextRailId} className="build-document-context-rail" hidden={!contextExpanded}>
    <RailResizeHandle label="Resize Document context" owner=".build-document-context-layout"
      property="--context-width" edge="left" min={176} />
    <WorldContextPanel title="Document context"
    references={contextReferences} content={contextContent} worldId={worldId} onOpen={(nodeId, trigger) => {
        contextTrigger.current = trigger;
        void openNode(nodeId, owner.editor ?? undefined);
    }}
    onRemove={canEditContext ? reference => {
        if (live.current !== owner || !liveInsertionAllowed.current || !owner.editor) return;
        try {
            removeDocumentWorldReference(owner.editor, reference);
            setContextError(null);
        } catch (cause) {
            setContextError(cause instanceof Error ? cause.message : "Could not remove this reference.");
        }
    } : undefined}
    controls={canEditContext ? <WorldContextPicker key={documentId} worldId={worldId} collapsible onAdd={(pin, nodeId, label, role) => {
        if (live.current !== owner || !liveInsertionAllowed.current || !owner.editor) {
            throw new Error("Reopen the intended editable document.");
        }
        addDocumentWorldReference(owner.editor, worldId, pin, nodeId, label, role);
        setContextError(null);
    }} /> : undefined}>
    {contextError && <p role="alert">{contextError}</p>}
  </WorldContextPanel></div>}
  </div>
  {preview ? <NativeGraphObjectPreview reference={preview} onClose={closeContextObject} />
    : opening ? <NativeGraphObjectPreview pending={{
        label: contextTrigger.current?.textContent?.trim() || "World object",
        error: opening.error,
        retry: () => { void openNode(opening.nodeId, owner.editor ?? undefined); },
      }} onClose={closeContextObject} /> : null}
 </GraphNodeChipRuntimeProvider>;
}
