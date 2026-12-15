import type { Editor } from "@tiptap/core";
import { createHash } from "node:crypto";
import { DocumentReferenceProvider } from "../documentReference/DocumentReferenceProvider";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { getCommittedPageSnapshot, listWorkspacePageInventory, NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT, prepareTiptapMarkdownWrite, commitTiptapMarkdownWrite, getWorldOwnedPlanSnapshot, commitWorldOwnedPlanMarkdownWrite } from "../api/liveApi";
import { WorldContextPanel } from "./WorldContextPanel";

let documentEditor: Editor | null = null;
let mapUrl: string | null = null;
vi.mock("../tiptap/MarkdownEditorCore", async original => {
  const { MarkdownEditorCore } = await original<typeof import("../tiptap/MarkdownEditorCore")>();
  return { MarkdownEditorCore: (props: Parameters<typeof MarkdownEditorCore>[0]) =>
    <MarkdownEditorCore {...props} onEditorChange={editor => {
      documentEditor = editor;
      props.onEditorChange?.(editor);
    }} /> };
});
vi.mock("../api/liveApi", async original => ({
  ...await original<typeof import("../api/liveApi")>(),
  listWorkspacePageInventory: vi.fn(),
  getCommittedPageSnapshot: vi.fn(),
  prepareTiptapMarkdownWrite: vi.fn(),
  commitTiptapMarkdownWrite: vi.fn(),
  getWorldOwnedPlanSnapshot: vi.fn(),
  commitWorldOwnedPlanMarkdownWrite: vi.fn(),
}));
vi.mock("../media/useSavedMediaImage", () => ({
  useSavedMediaImage: () => ({ url: mapUrl, status: "Loading image…" }),
}));

it.each([false, true])("reads only an unambiguous committed page without fetching inventory again (duplicate: %s)", async duplicate => {
  const dialogPrototype = HTMLDialogElement.prototype;
  const methods = {
    showModal(this: HTMLDialogElement) { this.setAttribute("open", ""); },
    close(this: HTMLDialogElement) {
      if (!this.open) return;
      this.removeAttribute("open");
      this.dispatchEvent(new Event("close"));
    },
  };
  const original = Object.getOwnPropertyDescriptors(dialogPrototype);
  for (const [name, value] of Object.entries(methods)) {
    Object.defineProperty(dialogPrototype, name, { configurable: true, value });
  }
  try {
    const record = {
      document_id: "11111111-1111-4111-8111-111111111112", revision: 1, title: "Tower Salvage Exchange", world_id: "edge",
      kind: "worldbuilding_source", status: "active", content_status: "committed", campaign_id: null, target_session: null,
    } as Awaited<ReturnType<typeof getCommittedPageSnapshot>>["record"];
    const inventory = {
      schema_version: "dmb_workspace_document_registry_v1" as const,
      records: [record, { ...record, document_id: "exchange-other", content_status: duplicate ? "committed" : "draft" }],
      campaign_tags: null,
      next_before_updated_at: null,
      next_before_document_id: null,
    } satisfies Awaited<ReturnType<typeof listWorkspacePageInventory>>;
    vi.clearAllMocks();
    mapUrl = null;
    vi.mocked(listWorkspacePageInventory).mockResolvedValue(inventory);
    const markdown = "## Entrance\n\n## Inventory\n\nSaved prism.\n\n![Warehouse map](dmb-media:11111111-1111-4111-8111-111111111111)\n\n## Warehouse";
    vi.mocked(getCommittedPageSnapshot).mockResolvedValue({
      schema_version: "dmb_workspace_document_snapshot_v1",
      record,
      committed_markdown: markdown,
      markdown,
      content_sha256: createHash("sha256").update(markdown).digest("hex"),
      file_fingerprint: "present",
      file_exists: true,
      loaded_revision: 1,
    });
    const openGraph = vi.fn();
    const sceneView = (sceneId: string) => <DocumentReferenceProvider worldId="edge" sourceIdentity={sceneId} editorAccount="test-owner"><main aria-label="Current scene">
      <WorldContextPanel title="Scene context" worldId="edge" matchingPageScope={sceneId} onOpen={openGraph}
        references={[{ label: record.title, nodeId: "exchange-node", role: "Location", explicit: true }]} />
    </main></DocumentReferenceProvider>;
    const { rerender } = render(sceneView("exchange-scene"));
    const scene = screen.getByRole("main");
    if (duplicate) {
      await act(async () => {});
      expect(within(scene).queryByRole("link", { name: /Read matching Build page/ })).not.toBeInTheDocument();
      expect(getCommittedPageSnapshot).not.toHaveBeenCalled();
      return;
    }
    const readPage = await within(scene).findByRole("link", { name: /Read matching Build page/ });
    fireEvent.click(readPage);
    const dialog = await screen.findByRole("dialog", { name: record.title });
    expect(listWorkspacePageInventory).toHaveBeenCalledTimes(1);
    {
      expect(await within(dialog).findByText("Saved prism.")).toBeVisible();
      const inspect = within(dialog).getByRole("button", { name: "Inspect image: Warehouse map" });
      expect(inspect).toBeDisabled();
      mapUrl = "https://example.test/warehouse-map.png";
      rerender(sceneView("exchange-scene"));
      expect(within(dialog).getByRole("img", { name: "Warehouse map" })).toBeVisible();
      expect(inspect).toBeEnabled();
      const pane = within(dialog).getByRole("region", { name: "Document reference" });
      pane.scrollTop = 94;
      fireEvent.click(inspect);
      expect(within(dialog).getByRole("button", { name: /Back to document/ })).toBeVisible();
      fireEvent.click(within(dialog).getByRole("button", { name: "Zoom in" }));
      expect(within(dialog).getByRole("status", { name: "Image zoom" })).toHaveTextContent("150%");
      const viewport = within(dialog).getByRole("region", { name: /Inspect image: Warehouse map/ });
      fireEvent.keyDown(viewport, { key: "ArrowRight" });
      expect(viewport.scrollLeft).toBe(80);
      fireEvent.click(within(dialog).getByRole("button", { name: "Reset view" }));
      expect(within(dialog).getByRole("status", { name: "Image zoom" })).toHaveTextContent("100%");
      fireEvent.click(within(dialog).getByRole("button", { name: /Back to document/ }));
      expect(inspect).toHaveFocus();
      expect(pane.scrollTop).toBe(94);
      fireEvent.click(inspect);
      fireEvent.error(within(dialog).getByRole("img", { name: "Warehouse map" }));
      expect(within(dialog).getByRole("alert")).toHaveTextContent("This image is unavailable.");
      fireEvent.click(within(dialog).getByRole("button", { name: "Return to document" }));
      expect(inspect).toHaveFocus();
      expect(within(dialog).getByText("Saved prism.")).toBeVisible();
      expect(pane.scrollTop).toBe(94);
      const url = window.location.href;
      fireEvent.click(within(dialog).getByText(/On this page/));
      fireEvent.click(within(dialog).getByRole("link", { name: "Inventory" }));
      expect(within(dialog).getByRole("heading", { name: "Inventory" })).toHaveFocus();
      expect(window.location.href).toBe(url);
    }
    expect(within(dialog).queryByText("Unsaved workshop notes.")).not.toBeInTheDocument();
    expect(getCommittedPageSnapshot).toHaveBeenCalledWith(record.document_id);
    expect(openGraph).not.toHaveBeenCalled();
    fireEvent.click(within(dialog).getByRole("button", { name: "Inspect image: Warehouse map" }));
    vi.mocked(getCommittedPageSnapshot).mockRejectedValueOnce(new Error("Access ended"));
    fireEvent(window, new Event(NATIVE_GRAPH_ACCESS_TOKEN_CHANGED_EVENT));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("Access ended");
    expect(within(dialog).queryByRole("img")).not.toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Close reference" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("main")).toBe(scene);
    expect(readPage).toHaveFocus();
    {
      fireEvent.click(readPage);
      const savedDialog = await screen.findByRole("dialog", { name: record.title });
      fireEvent.click(within(savedDialog).getByRole("button", { name: "Edit page" }));
      await within(savedDialog).findByLabelText("Saved page body");
      const instance = await waitFor(() => {
        const mounted = documentEditor;
        if (!mounted) throw new Error("Editor has not mounted.");
        return mounted;
      });
      act(() => { instance.commands.insertContent("Recovered directions. "); });
      fireEvent.click(within(savedDialog).getByRole("button", { name: "Close reference" }));
      expect(within(savedDialog).getByText(/Use the editor’s return action/)).toBeVisible();
      fireEvent.click(within(savedDialog).getByRole("button", { name: "Keep draft and return" }));
      const editAgain = await within(savedDialog).findByRole("button", { name: "Edit page" });
      expect(editAgain).toHaveFocus();
      fireEvent.click(editAgain);
      expect(await within(savedDialog).findByLabelText("Saved page body")).toHaveTextContent("Recovered directions.");
      vi.mocked(prepareTiptapMarkdownWrite).mockResolvedValue({
        schema_version: "dmb_tiptap_markdown_write_prepare_v1", document_id: record.document_id, title: record.title,
        registry_revision: 1, target_relpath: "", target_display_path: "", file_exists: false,
        writer_ok: true, writer_confirm_token: "confirmed", warnings: [], diagnostics: [],
      });
      const receipt: Awaited<ReturnType<typeof commitTiptapMarkdownWrite>> = {
        schema_version: "dmb_tiptap_markdown_write_commit_v1", document_id: record.document_id, title: record.title,
        target_relpath: "", target_display_path: "", registry_revision: 2, committed_revision: 2,
        committed_record: { ...record, revision: 2 }, normalized_content_sha256: "b".repeat(64),
        writer_ok: true, file_fingerprint: "postgres", diagnostics: [],
      };
      let finishSave!: () => void;
      const pendingSave = new Promise<typeof receipt>(resolve => {
        finishSave = () => resolve(receipt);
      });
      vi.mocked(commitTiptapMarkdownWrite).mockReturnValueOnce(pendingSave);
      vi.mocked(getCommittedPageSnapshot).mockRejectedValueOnce(new Error("Saved page readback timed out."));
      await waitFor(() => expect(within(savedDialog).getByRole("button", { name: "Save page" })).toBeEnabled());
      fireEvent.click(within(savedDialog).getByRole("button", { name: "Save page" }));
      await waitFor(() => expect(commitTiptapMarkdownWrite).toHaveBeenCalledOnce());
      fireEvent.click(within(savedDialog).getByRole("button", { name: "Close reference" }));
      expect(within(savedDialog).getByLabelText("Saved page body")).toHaveTextContent("Recovered directions.");
      await act(async () => finishSave());
      expect(await within(savedDialog).findByRole("alert")).toHaveTextContent("Saved page readback timed out.");
      expect(commitTiptapMarkdownWrite).toHaveBeenCalledWith(expect.objectContaining({
        document_id: record.document_id, expected_revision: 1, markdown: expect.stringContaining("Recovered directions."),
      }));
      const returnButton = within(savedDialog).getByRole("button", { name: "Return to document" });
      expect(returnButton).toBeEnabled();
      fireEvent.click(returnButton);
      expect(await within(savedDialog).findByRole("button", { name: "Edit page" })).toHaveFocus();

      await act(async () => { rerender(sceneView("bath-house")); });
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    }
  } finally {
    for (const name of Object.keys(methods)) {
      if (Object.hasOwn(original, name)) Object.defineProperty(dialogPrototype, name, original[name]);
      else Reflect.deleteProperty(dialogPrototype, name);
    }
  }
});

it("saves ordinary Plan typing through the document window without submitting a Build layout", async () => {
  const id = "11111111-1111-4111-8111-111111111114";
  const markdown = "Safe directions.";
  const digest = createHash("sha256").update(markdown).digest("hex");
  const worldId = "edge";
  const record = {
    schema_version: "dmb_world_owned_plan_record_v2", scope_mode: "world", document_id: id,
    title: "Warehouse Plan", world_id: worldId, campaign_id: null, target_session: null,
    kind: "plan", target_relpath: null, status: "active", content_status: "committed",
    revision: 1, created_at: "", updated_at: "",
  } as const;
  const snapshot = {
    schema_version: "dmb_workspace_document_snapshot_v2", record, markdown,
    content_sha256: digest, file_fingerprint: "postgres", file_exists: false, loaded_revision: 1,
  } as const;
  vi.mocked(getWorldOwnedPlanSnapshot).mockResolvedValue(snapshot);
  vi.mocked(prepareTiptapMarkdownWrite).mockResolvedValue({
    schema_version: "dmb_tiptap_markdown_write_prepare_v2", scope_mode: "world", world_id: worldId,
    document_id: id, title: record.title, target_relpath: "", target_display_path: "", registry_revision: 1,
    file_exists: false, writer_ok: true, writer_confirm_token: "plan-token", diagnostics: [], warnings: [],
  });
  vi.mocked(commitWorldOwnedPlanMarkdownWrite).mockImplementation(async request => {
    const nextDigest = createHash("sha256").update(request.markdown).digest("hex");
    const savedRecord = { ...record, revision: 2 };
    vi.mocked(getWorldOwnedPlanSnapshot).mockResolvedValue({
      ...snapshot, record: savedRecord, markdown: request.markdown, content_sha256: nextDigest, loaded_revision: 2,
    });
    return {
      schema_version: "dmb_tiptap_markdown_write_commit_v2", scope_mode: "world", world_id: worldId,
      document_id: id, title: record.title, target_relpath: "", target_display_path: "", registry_revision: 2,
      committed_revision: 2, committed_record: savedRecord, normalized_content_sha256: nextDigest,
      writer_ok: true, file_fingerprint: "postgres", diagnostics: [],
    };
  });
  render(<DocumentReferenceProvider worldId={worldId} sourceIdentity="play" editorAccount="plan-test-owner"
    load={async () => ({ title: record.title, markdown, digest, revisionLabel: "Saved Adventure" })}>
    <a data-document-reference href={`/adventure?world=${worldId}&documentId=${id}`}>Read Plan</a>
  </DocumentReferenceProvider>);
  fireEvent.click(screen.getByRole("link", { name: "Read Plan" }));
  fireEvent.click(await screen.findByRole("button", { name: "Edit Adventure" }));
  await screen.findByLabelText("Saved Adventure body");
  const mounted = await waitFor(() => {
    if (!documentEditor) throw new Error("Plan editor is loading");
    return documentEditor;
  });
  mounted.setOptions({ editorProps: { ...mounted.options.editorProps, handleScrollToSelection: () => true } });
  act(() => { mounted.chain().insertContent("Updated ").setTextSelection(mounted.state.doc.content.size - 1).splitBlock().run(); });
  const save = screen.getByRole("button", { name: "Save Adventure" });
  await waitFor(() => expect(save).toBeEnabled());
  fireEvent.click(save);
  await waitFor(() => expect(commitWorldOwnedPlanMarkdownWrite).toHaveBeenCalledTimes(1));
  const [prepared] = vi.mocked(prepareTiptapMarkdownWrite).mock.lastCall!;
  const [committed] = vi.mocked(commitWorldOwnedPlanMarkdownWrite).mock.lastCall!;
  expect(prepared).toMatchObject({ expected_revision: 1, world_id: worldId, read_only_prepare: true });
  expect(committed.markdown).toContain("Updated ");
  expect(committed).not.toHaveProperty("page_presentation");
  await waitFor(() => expect(screen.getByRole("button", { name: "Return to document" })).toBeEnabled());
});
