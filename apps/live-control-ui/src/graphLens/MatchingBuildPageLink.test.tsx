import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { listWorkspacePageInventory } from "../api/liveApi";
import { MatchingBuildPageLink } from "./MatchingBuildPageLink";

vi.mock("../api/liveApi", () => ({ listWorkspacePageInventory: vi.fn() }));

it.each([
  { titles: ["Other page", "Edge"], expectedId: "1" },
  { titles: ["Edge", " edge "], expectedId: null },
])("offers only an unambiguous saved page for $titles", async ({ titles, expectedId }) => {
  vi.mocked(listWorkspacePageInventory).mockReset().mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v1",
    records: titles.map((title, index) => ({
      title, document_id: String(index), world_id: "elderwyld", kind: "worldbuilding_source", status: "active",
      content_status: "committed",
    })),
  } as Awaited<ReturnType<typeof listWorkspacePageInventory>>);
  render(<MatchingBuildPageLink label="Edge" worldId="elderwyld" />);
  await waitFor(() => expect(listWorkspacePageInventory).toHaveBeenCalledWith({
    worldId: "elderwyld", status: "active",
  }, undefined, expect.any(AbortSignal)));
  if (expectedId) {
    expect(await screen.findByRole("link", { name: "Open matching page · Edge" }))
      .toHaveAttribute("href", "/build?world=elderwyld&documentId=" + expectedId);
  } else {
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  }
});

it("withholds the link when another matching page appears later in the inventory", async () => {
  const firstPage = {
    schema_version: "dmb_workspace_document_registry_v1",
    records: [{ title: "Edge", document_id: "1", world_id: "elderwyld", kind: "worldbuilding_source",
      status: "active", content_status: "committed" }],
    next_before_updated_at: "2026-12-06T00:00:00Z",
    next_before_document_id: "1",
  } as Awaited<ReturnType<typeof listWorkspacePageInventory>>;
  const inventory = vi.mocked(listWorkspacePageInventory);
  inventory.mockReset().mockResolvedValueOnce(firstPage).mockResolvedValueOnce({
    ...firstPage,
    records: [{ ...firstPage.records[0], document_id: "2" }],
    next_before_updated_at: null,
    next_before_document_id: null,
  });

  await act(async () => { render(<MatchingBuildPageLink label="Edge" worldId="elderwyld" />); });
  expect(inventory).toHaveBeenNthCalledWith(2, { worldId: "elderwyld", status: "active" },
    { updatedAt: firstPage.next_before_updated_at, documentId: "1" }, expect.any(AbortSignal));
  expect(screen.queryByRole("link")).not.toBeInTheDocument();
});

it("dismisses the preview when its matching page is already open", async () => {
  const originalHref = window.location.href;
  window.history.replaceState({}, "", "/build?world=elderwyld&documentId=1&campaign=elderwyld");
  try {
    vi.mocked(listWorkspacePageInventory).mockReset().mockResolvedValue({
      schema_version: "dmb_workspace_document_registry_v1",
      records: [{ title: "Edge", document_id: "1", world_id: "elderwyld", kind: "worldbuilding_source",
        status: "active", content_status: "committed" }],
    } as Awaited<ReturnType<typeof listWorkspacePageInventory>>);
    const onOpen = vi.fn();
    render(<MatchingBuildPageLink label="Edge" worldId="elderwyld" onOpen={onOpen} />);
    fireEvent.click(await screen.findByRole("link"));
    expect(onOpen).toHaveBeenCalledOnce();
    expect(window.location.search).toContain("campaign=elderwyld");
  } finally {
    window.history.replaceState({}, "", originalHref);
  }
});
