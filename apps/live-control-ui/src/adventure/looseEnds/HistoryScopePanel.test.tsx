import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";

import { HistoryScopePanel } from "./HistoryScopePanel";
import { latestHistoryScan, listRecapReferences, reviewHistoryScope } from "./historyScopeApi";

vi.mock("./historyScopeApi", () => ({
  listRecapReferences: vi.fn(),
  latestHistoryScan: vi.fn().mockResolvedValue(null),
  reviewHistoryScope: vi.fn(),
}));

beforeEach(() => { vi.clearAllMocks(); });

it("preserves an explicit passage cutoff as the GM reorders campaigns", async () => {
  const old = { campaign_id: "old", session: 1, document_id: "old-doc", work_revision_id: "old-rev",
    revision_n: 1, title: "Old recap" };
  const current = { campaign_id: "new", session: 1, document_id: "new-doc", work_revision_id: "new-rev",
    revision_n: 1, title: "New recap" };
  const through = "The summons arrived.";
  const later = "Later verdict beyond the requested passage.";
  vi.mocked(listRecapReferences).mockResolvedValue([old, current]);
  const reviews = vi.mocked(reviewHistoryScope).mockImplementation(async (_world, scope) => ({
    excluded_final_recaps: 0,
    review_digest: "a".repeat(64),
    campaigns: [{ campaign: scope.campaigns[1], gaps: [], unsequenced_sessions: [],
      recaps: [{ ...current, included_text: scope.cutoff ? through : through + " " + later, clipped: !!scope.cutoff }] }],
  }));
  render(<HistoryScopePanel active worldId="demo" />);
  fireEvent.click(await screen.findByRole("button", {name: /Add new/}));
  fireEvent.change(screen.getByRole("combobox", {name: "End at"}), {target: {value: "new-rev"}});
  fireEvent.change(screen.getByRole("textbox", {name: "Last exact passage to include"}), {target: {value: through}});
  fireEvent.click(screen.getByRole("button", {name: "Move new earlier"}));
  fireEvent.click(screen.getByRole("button", {name: "Review coverage"}));
  expect(await screen.findByRole("alert")).toHaveTextContent("select the final passage again");
  expect(reviews).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", {name: "Move new later"}));
  expect(screen.getByRole("textbox", {name: "Last exact passage to include"})).toHaveValue(through);
  fireEvent.click(screen.getByRole("button", {name: "Review coverage"}));
  expect(await screen.findByText(through, {exact: true})).toBeInTheDocument();
  expect(screen.queryByText(new RegExp(later))).toBeNull();
  expect(reviews).toHaveBeenCalledWith("demo", expect.objectContaining({
    cutoff: { document_id: "new-doc", work_revision_id: "new-rev", through },
  }), expect.any(AbortSignal));
});

it("can review a campaign with no saved recap rows", async () => {
  vi.mocked(listRecapReferences).mockResolvedValue([]);
  const reviews = vi.mocked(reviewHistoryScope).mockImplementation(async (_world, scope) => ({
    excluded_final_recaps: 0,
    review_digest: "a".repeat(64),
    campaigns: scope.campaigns.map(campaign => ({
      campaign,
      gaps: [{first_session: campaign.first_session, last_session: campaign.last_session}],
      unsequenced_sessions: [],
      recaps: [],
    })),
  }));
  render(<HistoryScopePanel active worldId="demo" />);
  fireEvent.change(await screen.findByRole("combobox", {name: "Campaign ID"}), {target: {value: "unrecorded"}});
  fireEvent.change(screen.getByRole("spinbutton", {name: "Last session"}), {target: {value: "4"}});
  fireEvent.click(screen.getByRole("button", {name: "Review coverage"}));
  expect(await screen.findByText("Missing saved recaps · Sessions 1–4")).toBeInTheDocument();
  expect(reviews).toHaveBeenCalledWith("demo", {
    campaigns: [{campaign_id: "unrecorded", first_session: 1, last_session: 4}], cutoff: null,
  }, expect.any(AbortSignal));
});

it("drops a previous coverage excerpt before checking access on re-entry", async () => {
  const source = { campaign_id: "demo", session: 1, document_id: "recap", work_revision_id: "rev",
    revision_n: 1, title: "Wharf" };
  const excerpt = "The porter set the parcel aside. The bell rang.";
  const through = "The bell rang.";
  vi.mocked(listRecapReferences).mockResolvedValueOnce([source]).mockResolvedValueOnce([]);
  vi.mocked(latestHistoryScan).mockResolvedValueOnce(null).mockRejectedValueOnce(new Error("Recap withdrawn."));
  vi.mocked(reviewHistoryScope).mockResolvedValue({
    review_digest: "a".repeat(64), excluded_final_recaps: 0,
    campaigns: [{campaign: {campaign_id: "demo", first_session: 1, last_session: 1}, gaps: [],
      unsequenced_sessions: [], recaps: [{...source, included_text: excerpt, clipped: true}]}],
  });
  const view = render(<HistoryScopePanel worldId="demo" active />);
  fireEvent.change(await screen.findByRole("combobox", {name: "End at"}), {target: {value: "rev"}});
  fireEvent.change(screen.getByRole("textbox", {name: "Last exact passage to include"}), {target: {value: through}});
  fireEvent.click(screen.getByRole("button", {name: "Review coverage"}));
  expect(await screen.findByText(excerpt)).toBeInTheDocument();
  view.rerender(<HistoryScopePanel worldId="demo" active={false} />);
  view.rerender(<HistoryScopePanel worldId="demo" active />);
  expect(screen.queryByText(excerpt)).toBeNull();
  expect(await screen.findByRole("alert")).toHaveTextContent("Recap withdrawn.");
  expect(screen.queryByText(excerpt)).toBeNull();
  expect(screen.getByRole("combobox", {name: "Campaign ID"})).toHaveValue("demo");
});
