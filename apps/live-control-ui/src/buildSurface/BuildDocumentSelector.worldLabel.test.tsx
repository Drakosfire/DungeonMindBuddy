import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { WorkspaceDocumentRecord } from "../api/types";
import { BuildDocumentSelector } from "./BuildDocumentSelector";
import * as guestSession from "../guestWorld/guestBuildSession";

vi.mock("../selectedWorld/SelectedWorldContext", () => ({
  useSelectedWorld: () => ({ kind: "managed", worldId: "world-a", name: "Amber Reach" }),
}));

function page(id: string, campaignId: string): WorkspaceDocumentRecord {
  return {
    schema_version: "dmb_workspace_document_record_v1", document_id: id, title: "The Lantern",
    campaign_id: campaignId, target_session: null, kind: "worldbuilding_source",
    target_relpath: `out/workspace/worldbuilding/${id}.md`, status: "active", content_status: "draft",
    revision: 1, created_at: "2026-07-22T00:00:00Z", updated_at: "2026-07-22T00:00:00Z",
    source_domain: "worldbuilding", document_class: "lore", authority_state: "draft", visibility_state: "internal",
  };
}

describe("Build document World labels", () => {
  it.each([[false, false], [false, true], [true, false], [true, true]])("names the selected World (orphan=%s, guest=%s)", (orphan, guest) => {
    const guestState = vi.spyOn(guestSession, "guestBuildActive").mockReturnValue(guest);
    const item = page("page-a", "world-a");
    render(<BuildDocumentSelector documents={orphan ? [] : [item]} listStatus="ready" activeDocumentId="page-a"
      activeRecord={item} preferredCampaignId={null} switching={false} onSelect={vi.fn()} />);
    fireEvent.click(screen.getByTestId("build-document-select"));
    const dialog = screen.getByRole("dialog", { name: "Switch Build document" });
    expect(within(dialog).getByText("Pages · Amber Reach")).toBeInTheDocument();
    expect(within(dialog).queryByText("Pages · world-a")).not.toBeInTheDocument();
    guestState.mockRestore();
  });

  it("does not mislabel another World as the selected World", () => {
    const item = page("page-b", "world-b");
    render(<BuildDocumentSelector documents={[item]} listStatus="ready" activeDocumentId="page-b"
      activeRecord={item} preferredCampaignId={null} switching={false} onSelect={vi.fn()} />);
    fireEvent.click(screen.getByTestId("build-document-select"));
    const dialog = screen.getByRole("dialog", { name: "Switch Build document" });
    expect(within(dialog).queryByText("Pages · Amber Reach")).not.toBeInTheDocument();
    expect(within(dialog).getByText("Pages · world-b")).toBeInTheDocument();
  });
});
