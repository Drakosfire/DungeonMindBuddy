import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { listWorkspacePageInventory, listWorldContainers } from "../api/liveApi";
import { registerWorldChangeGuard } from "../selectedWorld/worldChangeGuard";
import { WorkspaceDocumentButton } from "./DocumentButton";

vi.mock("../api/liveApi", async original => ({
  ...await original<typeof import("../api/liveApi")>(),
  listWorkspacePageInventory: vi.fn(), listWorldContainers: vi.fn(),
}));

it("opens the World catalog only on demand and respects departure guards", async () => {
  window.history.replaceState({}, "", "/build?world=edge&pdfReview=test");
  const inventory = vi.mocked(listWorkspacePageInventory);
  inventory.mockResolvedValueOnce({records: [{document_id:"map",title:"Warehouse"}],
    next_before_updated_at:"yesterday", next_before_document_id:"map"} as never)
    .mockResolvedValue({records:[{document_id:"gate",title:"Gate"}]} as never);
  render(<WorkspaceDocumentButton worldId="edge" />);
  expect(inventory).not.toHaveBeenCalled();
  fireEvent.keyDown(window, {code:"KeyO",altKey:true,shiftKey:true});
  expect(await screen.findByRole("button", {name:"Warehouse"}, {timeout:5000})).toBeVisible();
  expect(screen.queryByRole("button", {name:/Delete|Trash/})).toBeNull();
  expect(screen.getByRole("searchbox")).toHaveFocus();
  fireEvent.click(screen.getByRole("button", {name:"Load more pages"}));
  const gate = await screen.findByRole("button", {name:"Gate"});
  expect(inventory).toHaveBeenLastCalledWith({worldId:"edge"}, {updatedAt:"yesterday",documentId:"map"}, expect.any(AbortSignal));
  const release = registerWorldChangeGuard(() => false);
  const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
  try {
    fireEvent.click(gate);
    expect(window.location.search).toBe("?world=edge&pdfReview=test");
    expect(screen.getByRole("dialog")).toBeVisible();
  } finally { release(); confirm.mockRestore(); }
  fireEvent.click(gate);
  expect(window.location.pathname + window.location.search).toBe("/build?world=edge&documentId=gate");
});

it("chooses a World before listing pages and restores focus without navigating", async () => {
  vi.mocked(listWorldContainers).mockResolvedValue({records:[{world_id:"east",name:"East"}]} as never);
  vi.mocked(listWorkspacePageInventory).mockResolvedValue({records:[]} as never);
  const location = window.location.href;
  render(<WorkspaceDocumentButton worldId={null} />);
  const button = screen.getByRole("button", {name:"Open document"});
  fireEvent.click(button);
  fireEvent.click(await screen.findByText("East"));
  await waitFor(() => expect(listWorkspacePageInventory).toHaveBeenLastCalledWith({worldId:"east"}, undefined, expect.any(AbortSignal)));
  fireEvent.click(screen.getByRole("button", {name:"Close document picker"}));
  expect(button).toHaveFocus();
  expect(window.location.href).toBe(location);
});
