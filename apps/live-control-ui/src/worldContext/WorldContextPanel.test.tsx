import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { getCommittedPageSnapshot, listWorkspacePageInventory } from "../api/liveApi";
import { WorldContextPanel } from "./WorldContextPanel";

vi.mock("../api/liveApi", async original => ({
  ...await original<typeof import("../api/liveApi")>(),
  listWorkspacePageInventory: vi.fn(),
  getCommittedPageSnapshot: vi.fn(),
}));
vi.mock("../media/useSavedMediaImage", () => ({
  useSavedMediaImage: () => ({ url: "https://example.test/warehouse-map.png" }),
}));

it.each([false, true])("reads only an unambiguous committed page after reopening the match check (duplicate: %s)", async duplicate => {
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
      document_id: "exchange-page", title: "Tower Salvage Exchange", world_id: "edge",
      kind: "worldbuilding_source", status: "active", content_status: "committed",
    } as Awaited<ReturnType<typeof getCommittedPageSnapshot>>["record"];
    const inventory = {
      schema_version: "dmb_workspace_document_registry_v1" as const,
      records: [record, { ...record, document_id: "exchange-draft", content_status: "draft" }],
      campaign_tags: null,
      next_before_updated_at: null,
      next_before_document_id: null,
    } satisfies Awaited<ReturnType<typeof listWorkspacePageInventory>>;
    vi.mocked(listWorkspacePageInventory).mockResolvedValue(inventory);
    vi.mocked(getCommittedPageSnapshot).mockResolvedValue({
      schema_version: "dmb_workspace_document_snapshot_v1",
      record,
      committed_markdown: "## Entrance\n\n## Inventory\n\nSaved prism.\n\n![Warehouse map](dmb-media:11111111-1111-4111-8111-111111111111)\n\n## Warehouse",
      markdown: "Unsaved workshop notes.",
      content_sha256: "a".repeat(64),
      file_fingerprint: "present",
      file_exists: true,
      loaded_revision: 1,
    });
    const openGraph = vi.fn();
    const sceneView = (sceneId: string) => <main aria-label="Current scene">
      <WorldContextPanel title="Scene context" worldId="edge" matchingPageScope={sceneId} onOpen={openGraph}
        references={[{ label: record.title, nodeId: "exchange-node", role: "Location", explicit: true }]} />
    </main>;
    const { rerender } = render(sceneView("exchange-scene"));
    const scene = screen.getByRole("main");
    const readPage = await within(scene).findByRole("button", { name: /Read matching Build page/ });
    if (duplicate) {
      vi.mocked(listWorkspacePageInventory).mockResolvedValueOnce({ ...inventory,
        records: [record, { ...record, document_id: "duplicate-exchange" }],
      });
    }
    fireEvent.click(readPage);
    const dialog = await screen.findByRole("dialog", { name: record.title });
    if (duplicate) {
      expect(await within(dialog).findByRole("alert")).toHaveTextContent("could not be opened");
      expect(within(dialog).queryByText("Saved prism.")).not.toBeInTheDocument();
    } else {
      expect(await within(dialog).findByText("Saved prism.")).toBeVisible();
      expect(within(dialog).getByRole("img", { name: "Warehouse map" })).toBeVisible();
      const url = window.location.href;
      fireEvent.click(within(dialog).getByText(/On this page/));
      fireEvent.click(within(dialog).getByRole("link", { name: "Inventory" }));
      expect(within(dialog).getByRole("heading", { name: "Inventory" })).toHaveFocus();
      expect(window.location.href).toBe(url);
    }
    expect(within(dialog).queryByText("Unsaved workshop notes.")).not.toBeInTheDocument();
    expect(getCommittedPageSnapshot).toHaveBeenCalledWith(record.document_id);
    expect(openGraph).not.toHaveBeenCalled();
    fireEvent.click(within(dialog).getByRole("button", { name: "Close Build page" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("main")).toBe(scene);
    expect(readPage).toHaveFocus();
    if (!duplicate) {
      fireEvent.click(readPage);
      expect(await screen.findByRole("dialog")).toBeVisible();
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
