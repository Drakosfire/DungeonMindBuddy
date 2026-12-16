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
    worldId: "elderwyld", status: "active", titleQuery: "edge",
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
  expect(inventory).toHaveBeenNthCalledWith(2, { worldId: "elderwyld", status: "active", titleQuery: "edge" },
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

it("stops on a second exact match and ignores partial titles and foreign records", async () => {
  const row = { title: "Edge", document_id: "1", world_id: "w", kind: "worldbuilding_source",
    status: "active", content_status: "committed" };
  const batch = {
    schema_version: "dmb_workspace_document_registry_v1",
    records: [row, {...row, title:"Edge Hall"}, {...row, world_id:"other"}, {...row, content_status:"draft"}],
    next_before_updated_at: "2026-12-06T00:00:00Z", next_before_document_id: "1",
  } as Awaited<ReturnType<typeof listWorkspacePageInventory>>;
  const inventory = vi.mocked(listWorkspacePageInventory).mockReset().mockResolvedValueOnce(batch)
    .mockResolvedValueOnce({...batch, records:[{...batch.records[0]!, title:" EDGE ", document_id:"2"}],
      next_before_document_id:"2"});
  await act(async () => { render(<MatchingBuildPageLink label="Edge" worldId="w" />); });
  expect(inventory).toHaveBeenCalledTimes(2);
  expect(screen.queryByRole("link")).toBeNull();
});

it("does not resurrect a stale match when returning to a label after a failed lookup", async () => {
  const inventory = vi.mocked(listWorkspacePageInventory).mockReset().mockResolvedValueOnce({
    schema_version:"dmb_workspace_document_registry_v1",
    records:[{ title:"Edge", document_id:"1", world_id:"w", kind:"worldbuilding_source",
      status:"active", content_status:"committed" }],
  } as Awaited<ReturnType<typeof listWorkspacePageInventory>>).mockRejectedValue(new Error("Unavailable"));
  const view = render(<MatchingBuildPageLink label="Edge" worldId="w" />);
  await screen.findByRole("link");
  await act(async () => view.rerender(<MatchingBuildPageLink label="Other" worldId="w" />));
  await act(async () => view.rerender(<MatchingBuildPageLink label="Edge" worldId="w" />));
  expect(inventory).toHaveBeenCalledTimes(3);
  expect(screen.queryByRole("link")).toBeNull();
});

it.each([
  ["Old Mill", "old m"],
  ["Été", "t"],
  ["東京", undefined],
  ["K", undefined],
  ["A".repeat(125), "a".repeat(120)],
] as const)("bounds the candidate filter and still checks the exact title for %s", async (label, titleQuery) => {
  const row = { title: label, document_id: "1", world_id: "w", kind: "worldbuilding_source",
    status: "active", content_status: "committed" };
  const inventory = vi.mocked(listWorkspacePageInventory).mockReset().mockResolvedValueOnce({
    schema_version: "dmb_workspace_document_registry_v1",
    records: [row, {...row, title:label+" Hall", document_id:"2"}],
  } as Awaited<ReturnType<typeof listWorkspacePageInventory>>);
  render(<MatchingBuildPageLink label={label} worldId="w" />);
  expect(await screen.findByRole("link")).toHaveAttribute("href","/build?world=w&documentId=1");
  expect(inventory).toHaveBeenCalledWith({worldId:"w", status:"active", titleQuery}, undefined, expect.any(AbortSignal));
});

it("does not report a unique match from an incomplete inventory cursor", async () => {
  vi.mocked(listWorkspacePageInventory).mockReset().mockResolvedValueOnce({
    schema_version: "dmb_workspace_document_registry_v1",
    records: [{ title:"Edge", document_id:"1", world_id:"w", kind:"worldbuilding_source",
      status:"active", content_status:"committed" }],
    next_before_updated_at: "2026-12-06T00:00:00Z", next_before_document_id: null,
  } as Awaited<ReturnType<typeof listWorkspacePageInventory>>);
  await act(async () => { render(<MatchingBuildPageLink label="Edge" worldId="w" />); });
  expect(screen.queryByRole("link")).toBeNull();
});
