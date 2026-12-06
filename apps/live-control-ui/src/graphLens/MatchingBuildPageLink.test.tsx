import { render, screen, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { listWorkspaceDocuments } from "../api/liveApi";
import { MatchingBuildPageLink } from "./MatchingBuildPageLink";

vi.mock("../api/liveApi", () => ({ listWorkspaceDocuments: vi.fn() }));

it.each([
  { titles: ["Other page", "Edge"], expectedId: "1" },
  { titles: ["Edge", " edge "], expectedId: null },
])("offers only an unambiguous saved page for $titles", async ({ titles, expectedId }) => {
  vi.mocked(listWorkspaceDocuments).mockResolvedValue({
    schema_version: "dmb_workspace_document_registry_v1",
    records: titles.map((title, index) => ({
      title, document_id: String(index), world_id: "elderwyld", kind: "worldbuilding_source", status: "active",
    })),
  } as Awaited<ReturnType<typeof listWorkspaceDocuments>>);
  render(<MatchingBuildPageLink label="Edge" worldId="elderwyld" />);
  await waitFor(() => expect(listWorkspaceDocuments).toHaveBeenCalledWith({
    world_id: "elderwyld", kind: "worldbuilding_source", status: "active",
  }));
  if (expectedId) {
    expect(await screen.findByRole("link", { name: "Open matching page · Edge" }))
      .toHaveAttribute("href", "/build?world=elderwyld&documentId=" + expectedId);
  } else {
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
  }
});
