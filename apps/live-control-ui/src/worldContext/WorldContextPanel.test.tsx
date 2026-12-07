import { fireEvent, render, screen, within } from "@testing-library/react";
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

it("reads the matching committed page in place and returns to the same card", async () => {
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
      kind: "worldbuilding_source", status: "active",
    } as Awaited<ReturnType<typeof getCommittedPageSnapshot>>["record"];
    vi.mocked(listWorkspacePageInventory).mockResolvedValue({
      schema_version: "dmb_workspace_document_registry_v1",
      records: [record],
      campaign_tags: null,
      next_before_updated_at: null,
      next_before_document_id: null,
    });
    vi.mocked(getCommittedPageSnapshot).mockResolvedValue({
      schema_version: "dmb_workspace_document_snapshot_v1",
      record,
      committed_markdown: "## Inventory\n\nSaved prism.\n\n![Warehouse map](dmb-media:11111111-1111-4111-8111-111111111111)",
      markdown: "Unsaved workshop notes.",
      content_sha256: "a".repeat(64),
      file_fingerprint: "present",
      file_exists: true,
      loaded_revision: 1,
    });
    const openGraph = vi.fn();
    render(<main aria-label="Current scene: Exchange">
      <WorldContextPanel title="Scene context" worldId="edge" openMatchingPages onOpen={openGraph}
        references={[{ label: record.title, nodeId: "exchange-node", role: "Location", explicit: true }]} />
    </main>);
    const scene = screen.getByRole("main");
    const readPage = await within(scene).findByRole("button", { name: /Read matching Build page/ });
    fireEvent.click(readPage);
    const dialog = await screen.findByRole("dialog", { name: record.title });
    expect(await within(dialog).findByText("Saved prism.")).toBeVisible();
    expect(within(dialog).getByRole("img", { name: "Warehouse map" })).toBeVisible();
    expect(within(dialog).queryByText("Unsaved workshop notes.")).not.toBeInTheDocument();
    expect(getCommittedPageSnapshot).toHaveBeenCalledWith(record.document_id);
    expect(openGraph).not.toHaveBeenCalled();
    fireEvent.click(within(dialog).getByRole("button", { name: "Close Build page" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByRole("main")).toBe(scene);
    expect(readPage).toHaveFocus();
  } finally {
    for (const name of Object.keys(methods)) {
      if (Object.hasOwn(original, name)) Object.defineProperty(dialogPrototype, name, original[name]);
      else Reflect.deleteProperty(dialogPrototype, name);
    }
  }
});
