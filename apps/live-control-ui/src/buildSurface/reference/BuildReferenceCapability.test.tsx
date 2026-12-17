import { PAGE_COMPOSER_EXTENSIONS } from '../../tiptap/pageComposer/PageRow';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from "@testing-library/user-event";
import { Editor } from '@tiptap/core';
import { EditorContent } from '@tiptap/react';
import { DEFAULT_MARKDOWN_EDITOR_EXTENSIONS } from '../../tiptap/MarkdownEditorCore';
import { afterEach, beforeAll, beforeEach, expect, it, vi } from 'vitest';
import { AgentInteractionProvider, useAgentInteraction } from '../../agentInteraction/AgentInteractionProvider';
import * as api from '../../api/liveApi';
import type { NativeGraphObjectIndex } from '../../api/nativeGraphInspection';
import type { MarkdownCanvasSessionValue } from '../../markdownCanvas/MarkdownCanvasSession';
import type { SurfaceInteractionPublication } from '../../surfaceInteraction/types';
import { exportMarkdownWithAdapter, importMarkdownWithAdapter } from '../../tiptap/MarkdownDocumentAdapter';
import { useGraphNodeChipRuntime, __resetGraphNodeChipRuntimeForTests } from '../../graphReference/GraphNodeChipRuntime';
import { BuildReferenceCapability } from './BuildReferenceCapability';
import type { BuildReferenceContextBinding } from './buildBuildSurfaceInteractionPublication';
import { BuildReferenceSearchProjection } from './BuildReferenceSearchProjection';
import { BUILD_REFERENCE_CONTEXT_BINDING_ID } from './buildReferenceIds';
let selection: {
    kind: "legacy" | "loading" | "managed";
    worldId?: string;
} = { kind: "legacy" };
let current: MarkdownCanvasSessionValue;
let publication: SurfaceInteractionPublication | null;
let runtime: ReturnType<typeof useGraphNodeChipRuntime>;
const editors: Editor[] = [];
vi.mock('../../markdownCanvas/MarkdownCanvasSession', () => ({ useOptionalMarkdownCanvasSession: () => current }));
vi.mock('../../selectedWorld/SelectedWorldContext', () => ({ useSelectedWorldAdmission: () => selection }));
vi.mock('../../rulesLookup/rulesLookupProjection', async (original) => ({ ...await original<typeof import('../../rulesLookup/rulesLookupProjection')>(), useRulesLookupProjection: () => undefined }));
vi.mock('../../statblocks/statblockWorkbenchProjection', async (original) => ({ ...await original<typeof import('../../statblocks/statblockWorkbenchProjection')>(), useStatblockWorkbenchProjection: () => undefined }));
vi.mock('../../api/liveApi', async (original) => ({ ...await original<typeof import('../../api/liveApi')>(), getNativeGraphObjects: vi.fn(), inspectCurrentWorldEntity: vi.fn(), inspectNativeGraph: vi.fn(), listWorldMechanicsAssociations: vi.fn().mockResolvedValue([]), postManagedWorldGraphProjection: vi.fn(), postWorldGraphProjection: vi.fn() }));
const pin = { managed_world_id: 'w', native_world_id: 'native-w', binding_version: 3, revision_id: 'rev-native', scope_mode: 'world' as const, campaign_id: null };
const catalog: NativeGraphObjectIndex = { schema: 'dmb_native_graph_objects_v1', scope: pin, identity:{ space_id: 'native-w', revision_id: 'rev-native' },objects:[{id:'ent:fellinor',names:[]}],connections:0,completeness:{ status: 'complete', reason: null } };
const selected: Awaited<ReturnType<typeof api.inspectCurrentWorldEntity>> = {
    schema: 'dmb_native_graph_entity_v1', scope: pin, entity: {
        identity: { ...catalog.identity, entity_id: 'ent:fellinor' }, found: true,
        assertions: [], evidence: [], completeness: {status: 'complete', reason: null},
    },
};
function makeEditor(content: unknown = { type: 'doc', content: [{ type: 'paragraph' }] }) {
    const editor = new Editor({ extensions: [...DEFAULT_MARKDOWN_EDITOR_EXTENSIONS, ...PAGE_COMPOSER_EXTENSIONS], content: content as never });
    editors.push(editor);
    return editor;
}
function session(documentId = 'doc-a', worldId: string | null = 'w', editor = makeEditor()) {
    return { documentId, phase: 'ready_clean', record: { document_id: documentId, world_id: worldId, campaign_id: null }, editor, saveDisabled: false, statusLabel: 'Ready', saveMarkdown: vi.fn() } as unknown as MarkdownCanvasSessionValue;
}
function Probe() { publication = useAgentInteraction().surfaceInteractionPublication; runtime = useGraphNodeChipRuntime(); return null; }
function Harness() { return <AgentInteractionProvider><BuildReferenceCapability documentId={current.documentId}><EditorContent editor={current.editor}/><Probe /></BuildReferenceCapability></AgentInteractionProvider>; }
function binding() { return publication!.projectionBindings.find(b => b.id === BUILD_REFERENCE_CONTEXT_BINDING_ID)!.value as BuildReferenceContextBinding; }
beforeAll(() => { HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', ''); }; HTMLDialogElement.prototype.close = function () { this.removeAttribute('open'); }; });
beforeEach(() => { vi.clearAllMocks(); selection = { kind: "legacy" }; current = session(); publication = null; vi.mocked(api.getNativeGraphObjects).mockResolvedValue(catalog);vi.mocked(api.inspectCurrentWorldEntity).mockResolvedValue(selected); vi.mocked(api.inspectNativeGraph).mockResolvedValue({ schema: 'dmb_native_graph_entity_v1', scope: pin, entity: { found: true, assertions: [], evidence: [], completeness: { status: 'complete', reason: null } } }); });
afterEach(() => { cleanup(); for (const editor of editors.splice(0))
    editor.destroy(); __resetGraphNodeChipRuntimeForTests(); });
it('keeps null-campaign World pages and tools available without eagerly loading either Graph', async () => {
    render(<Harness />);
    await waitFor(() => expect(binding().worldId).toBe('w'));
    expect(binding().editorInsertDisabled).toBe(false);
    expect(api.getNativeGraphObjects).not.toHaveBeenCalled();
    expect(api.inspectCurrentWorldEntity).not.toHaveBeenCalled();
    expect(api.postWorldGraphProjection).not.toHaveBeenCalled();
    expect(api.postManagedWorldGraphProjection).not.toHaveBeenCalled();
});
it('inserts an existing reference, roundtrips Markdown and opens the same native entity through the actual NodeView', async () => {
    const view = render(<Harness />);
    const editor = current.editor!;
    act(() => binding().insertChip(pin, 'ent:fellinor', 'Fellinor'));
    const markdown = exportMarkdownWithAdapter(editor.getJSON());
    expect(markdown).toContain('#dmb-ref:graph-node:ent:fellinor');
    fireEvent.click(await screen.findByRole('button', { name: 'Fellinor', exact: true }));
    expect(await screen.findByRole('dialog', { name: 'Object · ent:fellinor' })).toBeInTheDocument();
    // Markdown chips persist the node ID and resolve in the current World.
    expect(api.inspectCurrentWorldEntity).toHaveBeenCalledWith('w', 'ent:fellinor', expect.any(AbortSignal));
    expect(api.inspectNativeGraph).not.toHaveBeenCalled();
    vi.mocked(api.inspectCurrentWorldEntity).mockClear();
    expect(api.postManagedWorldGraphProjection).not.toHaveBeenCalled();
    view.unmount();
    current = session('doc-a', 'w', makeEditor(importMarkdownWithAdapter(markdown).doc));
    render(<Harness />);
    fireEvent.click(await screen.findByRole('button', { name: 'Fellinor', exact: true }));
    expect(await screen.findByRole('dialog', { name: 'Object · ent:fellinor' })).toBeInTheDocument();
    expect(api.inspectCurrentWorldEntity).toHaveBeenCalledWith('w', 'ent:fellinor', expect.any(AbortSignal));
    expect(api.inspectNativeGraph).not.toHaveBeenCalled();
});
it("removes a composed row when its last block is a removed Document Context reference", async () => {
    const ref = { type: "paragraph", content: [
      { type: "text", text: "Location: " },
      { type: "runbookReference", attrs: { kind: "ref", refType: "graph-node", refId: "ent:edge", label: "Edge" } },
    ] };
    const neighbor = { type: "paragraph", content: [{ type: "text", text: "Keep this paragraph." }] };
    current = session("doc-a", "w", makeEditor({ type: "doc", content: [
      { type: "pageRow", content: [{ type: "pageSlot", content: [ref] }, { type: "pageSlot" }] },
      neighbor,
    ] }));
    render(<Harness />);
    const context = within(screen.getByRole("complementary", { name: "Document context" }));
    const remove = context.getByRole("button", { name: "Remove Edge from location" });
    await userEvent.setup().click(remove);
    expect(context.queryByRole("button", { name: "Remove Edge from location" })).not.toBeInTheDocument();
    expect(screen.getByText("Keep this paragraph.")).toBeVisible();
    expect(context.queryByRole("alert")).not.toBeInTheDocument();
    expect(current.editor!.getJSON().content?.map(node => node.type)).toEqual(["paragraph"]);
    expect(exportMarkdownWithAdapter(current.editor!.getJSON()).trim()).toBe("Keep this paragraph.");
});

it("adds, opens, reloads, and removes a Document Context reference", async () => {
    const first = render(<Harness />);
    const context = within(screen.getByRole("complementary", { name: "Document context" }));
    const add = context.getByRole("button", { name: "Add World reference" });
    expect(context.queryByRole("searchbox")).not.toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Document context" }).closest(".build-document-context-rail"))
        .toBeInTheDocument();
    fireEvent.click(add);
    const search = context.getByRole("searchbox", { name: "Find an object" });
    expect(search).toBeVisible();
    fireEvent.change(context.getByLabelText("Show under"), { target: { value: "Relevant" } });
    fireEvent.click(await context.findByRole("button", { name: "Add ent:fellinor" }));
    expect(context.queryByRole("alert")).not.toBeInTheDocument();
    expect(add).toHaveFocus();
    let open = await context.findByRole("button", { name: /Open .* in the World viewer/ });
    fireEvent.click(open);
    expect(await screen.findByRole("dialog", { name: "Object · ent:fellinor" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Close object preview" }));
    await waitFor(() => expect(open).toHaveFocus());
    const markdown = exportMarkdownWithAdapter(current.editor!.getJSON());
    expect(markdown).toContain("#dmb-ref:graph-node:ent:fellinor");
    first.unmount();
    current = session("doc-a", "w", makeEditor(importMarkdownWithAdapter(markdown).doc));
    render(<Harness />);
    const reopened = within(screen.getByRole("complementary", { name: "Document context" }));
    open = await reopened.findByRole("button", { name: /Open .* in the World viewer/ });
    expect(open).toBeVisible();
    fireEvent.click(reopened.getByRole("button", { name: /Remove .* from relevant/ }));
    expect(exportMarkdownWithAdapter(current.editor!.getJSON())).not.toContain("ent:fellinor");
});

it('refuses stale insertion callbacks after document replacement, even when World is unchanged', () => {
    const view = render(<Harness />);
    const old = binding(), oldEditor = current.editor!;
    current = session('doc-b');
    view.rerender(<Harness />);
    act(() => old.insertChip(pin, 'ent:fellinor', 'Wrong page'));
    expect(oldEditor.getText()).toBe('');
    expect(current.editor!.getText()).toBe('');
});
it('does not insert a cross-World pin or route another editor through the portal fallback', async () => {
    render(<Harness />);
    act(() => binding().insertChip({ ...pin, managed_world_id: 'other' }, 'ent:fellinor', 'Wrong World'));
    expect(current.editor!.getText()).toBe('');
    act(() => runtime.onSelectEditorNode?.('ent:fellinor', makeEditor()));
    expect(api.getNativeGraphObjects).not.toHaveBeenCalled();
    expect(api.inspectCurrentWorldEntity).not.toHaveBeenCalled();
});
it('discards a delayed object read after document replacement', async () => {
    let resolve!: (value: typeof selected) => void;
    vi.mocked(api.inspectCurrentWorldEntity).mockReturnValueOnce(new Promise(r => { resolve = r; }));
    const view = render(<Harness />);
    act(() => runtime.onSelectEditorNode?.('ent:fellinor', current.editor!));
    expect(screen.getByText('Opening object…')).toBeInTheDocument();
    current = session('doc-b', 'other');
    view.rerender(<Harness />);
    await act(async () => { resolve(selected); });
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(api.inspectNativeGraph).not.toHaveBeenCalled();
});
it('reports unavailable links accurately and supports explicit retry without mutation', async () => {
    vi.mocked(api.inspectCurrentWorldEntity).mockRejectedValueOnce(new Error('Read unavailable'));
    render(<Harness />);
    act(() => runtime.onSelectEditorNode?.('ent:fellinor', current.editor!));
    expect(await screen.findByRole('alert')).toHaveTextContent('Read unavailable');
    fireEvent.click(screen.getByRole('button', { name: 'Retry object' }));
    expect(await screen.findByRole('dialog')).toBeInTheDocument();
    expect(current.editor!.getText()).toBe('');
});
it('disables insertion in conflict and invalidates retained callbacks on unmount', () => {
    const view = render(<Harness />), retained = binding();
    current = { ...current, phase: 'conflict' };
    view.rerender(<Harness />);
    act(() => retained.insertChip(pin, 'ent:fellinor', 'Conflict'));
    expect(current.editor!.getText()).toBe('');
    view.unmount();
    act(() => retained.insertChip(pin, 'ent:fellinor', 'Unmounted'));
    expect(current.editor!.getText()).toBe('');
});
it('search projection adopts native inspection and labels insertion rather than context selection', async () => {
    render(<Harness />);
    const context = binding();
    render(<BuildReferenceSearchProjection bindings={{ [BUILD_REFERENCE_CONTEXT_BINDING_ID]: context }}/>);
    fireEvent.click(await screen.findByRole('button', { name: 'Insert link to ent:fellinor' }));
    expect(exportMarkdownWithAdapter(current.editor!.getJSON())).toContain('#dmb-ref:graph-node:ent:fellinor');
    expect(api.getNativeGraphObjects).toHaveBeenCalledWith({ managed_world_id: 'w', scope_mode: 'world', campaign_id: null }, expect.any(AbortSignal));
    expect(screen.queryByText('Use as context')).not.toBeInTheDocument();
});
it('blocks retained selection while a different World is being admitted', () => {
    const view = render(<Harness />), retained = binding();
    selection = { kind: 'loading' };
    view.rerender(<Harness />);
    act(() => retained.insertChip(pin, 'ent:fellinor', 'Pending World'));
    expect(current.editor!.getText()).toBe('');
    selection = { kind: 'managed', worldId: 'other' };
    view.rerender(<Harness />);
    expect(publication!.tools.find(t => t.id === 'build-find-existing-object')?.availability.status).toBe('disabled');
});
it.each([{revision_id: 'another-revision'}, {entity_id: 'ent:other'}, {space_id: 'other'}])('rejects a mismatched object identity %j', async mismatch => {
    vi.mocked(api.inspectCurrentWorldEntity).mockResolvedValue({ ...selected, entity: { ...selected.entity, identity: { ...selected.entity.identity, ...mismatch } } });
    render(<Harness />);
    act(() => runtime.onSelectEditorNode?.('ent:fellinor', current.editor!));
    expect(await screen.findByRole('alert')).toHaveTextContent('did not match this World');
    expect(api.inspectNativeGraph).not.toHaveBeenCalled();
});
it('opens existing dmb-node links without changing their persisted identity', async () => {
    current = session('doc-a', 'w', makeEditor(importMarkdownWithAdapter('[Fellinor](dmb-node:ent:fellinor)').doc));
    render(<Harness />);
    fireEvent.click(await screen.findByRole('button', { name: 'Fellinor', exact: true }));
    expect(await screen.findByRole('dialog')).toBeInTheDocument();
    expect(exportMarkdownWithAdapter(current.editor!.getJSON())).toContain('dmb-node:ent:fellinor');
});

function layoutSession() {
    const content = { type: 'doc', content: ['First', 'Second', 'Third'].map(text => ({ type: 'paragraph', content: [{ type: 'text', text }] })) };
    return { ...session('doc-a', null, makeEditor(content)), pageComposerEnabled: true };
}
it('creates and undoes a row from the document layout control without a managed World', () => {
    current = layoutSession();
    render(<Harness />);
    fireEvent.click(screen.getByText('Page layout', { selector: 'summary' }));
    const button = screen.getByRole('button', { name: 'Two-column row' });
    expect(button).toBeEnabled();
    fireEvent.click(button);
    expect(current.editor!.state.doc.firstChild?.type.name).toBe('pageRow');
    expect(button).toBeDisabled();
    act(() => { current.editor!.commands.undo(); });
    expect(current.editor!.state.doc.firstChild?.type.name).toBe('paragraph');
});
it('refreshes direct layout availability without document writes and hides it in conflict', () => {
    current = layoutSession();
    current.editor!.setEditable(false, false);
    const view = render(<Harness />);
    fireEvent.click(screen.getByText('Page layout', { selector: 'summary' }));
    const button = screen.getByRole('button', { name: 'Two-column row' });
    const before = current.editor!.getJSON(), transaction = vi.fn();
    current.editor!.on('transaction', transaction);
    expect(button).toBeDisabled();
    act(() => current.editor!.setEditable(true, false));
    expect(button).toBeEnabled();
    act(() => current.editor!.setEditable(false, false));
    expect(button).toBeDisabled();
    expect(transaction).not.toHaveBeenCalled();
    expect(current.editor!.getJSON()).toEqual(before);
    current = { ...current, phase: 'conflict' };
    view.rerender(<Harness />);
    expect(screen.queryByText('Page layout', { selector: 'summary' })).not.toBeInTheDocument();
});
it('skips ordinary prose and reuses unchanged Document Context blocks while typing', async () => {
    const editor = current.editor!;
    editor.commands.setContent({ type: 'doc', content: [
        ...Array.from({ length: 100 }, () => ({ type: 'paragraph', content: [{ type: 'text', text: 'Prose' }] })),
        { type: 'paragraph', content: [
            { type: 'text', text: 'Location: ' },
            { type: 'runbookReference', attrs: { refType: 'graph-node', refId: 'ent:edge', label: 'Edge' } },
        ] },
        { type: 'paragraph', content: [
            { type: 'runbookReference', attrs: { refType: 'citation', refId: 'source-id', label: 'Account' } },
        ] },
        { type: "paragraph", content: [
            { type: "mediaImage", attrs: { assetId: "map-id", alt: "Valley map" } },
        ] },
    ] });
    const prose = Array.from({ length: 100 }, (_, i) => vi.spyOn(editor.state.doc.child(i), 'toJSON'));
    const location = vi.spyOn(editor.state.doc.child(100), 'toJSON');
    render(<Harness />);
    await act(async () => { editor.commands.insertContentAt(2, 'x'); });
    expect(screen.getByRole('button', { name: 'Remove Edge from location' })).toBeVisible();
    expect(screen.getByText('Source passages')).toBeVisible();
    expect(screen.getByText("Maps")).toBeVisible();
    expect(prose.reduce((count, spy) => count + spy.mock.calls.length, 0)).toBe(0);
    expect(location).toHaveBeenCalledTimes(1);
});

it('reuses document context across cursor moves and refreshes on content changes', async () => {
    const editor = current.editor!;
    editor.commands.setContent('<p>Keep this paragraph.</p>');
    const view = render(<Harness />);
    const serialize = vi.spyOn(editor.state.doc, 'toJSON');
    for (let pos = 2; pos <= 11; pos++) {
        act(() => { editor.commands.setTextSelection(pos); });
    }
    expect(serialize).not.toHaveBeenCalled();
    await act(async () => {
        editor.commands.setContent({ type: 'doc', content: [{ type: 'paragraph', content: [
            { type: 'text', text: 'Location: ' },
            { type: 'runbookReference', attrs: { kind: 'ref', refType: 'graph-node', refId: 'ent:edge', label: 'Edge' } },
        ] }] }, { emitUpdate: false });
    });
    const remove = { name: 'Remove Edge from location' };
    expect(screen.getByRole('button', remove)).toBeVisible();
    selection = { kind: 'managed', worldId: 'other' };
    view.rerender(<Harness />);
    expect(screen.queryByRole('complementary', { name: 'Document context' })).toBeNull();
});

it("allows a matched draft to tag without granting saved tools and withdraws on a World switch", async () => {
    selection = {kind:"managed", worldId:"w"};
    const editor = makeEditor();
    const view = (editable: boolean) => <AgentInteractionProvider>
        <BuildReferenceCapability documentId={null} draft={{worldId:"w", editor, editable}}>
            <EditorContent editor={editor}/><Probe />
        </BuildReferenceCapability>
    </AgentInteractionProvider>;
    const mounted = render(view(true));
    await waitFor(() => expect(publication?.projectionBindings).toEqual([]));
    expect(api.getNativeGraphObjects).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", {name:"Add World reference"}));
    fireEvent.click(await screen.findByRole("button", {name:"Add ent:fellinor"}));
    expect(exportMarkdownWithAdapter(editor.getJSON())).toContain("#dmb-ref:graph-node:ent:fellinor");
    mounted.rerender(view(false));
    expect(screen.queryByRole("button", {name:"Add World reference"})).toBeNull();
    expect(await screen.findByRole("button", {name:/Open .* in the World viewer/})).toBeVisible();
    selection = {kind:"managed", worldId:"other"};
    mounted.rerender(view(true));
    expect(screen.queryByRole("complementary", {name:"Document context"})).toBeNull();
});
