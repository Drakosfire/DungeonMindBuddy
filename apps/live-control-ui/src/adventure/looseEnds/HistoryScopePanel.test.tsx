import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";

import { HistoryScopePanel } from "./HistoryScopePanel";
import { advanceHistoryScan, latestHistoryScan, listRecapReferences, readHistoryScan, reviewHistoryScope, startHistoryScan } from "./historyScopeApi";

vi.mock("./historyScopeApi", () => ({
  listRecapReferences: vi.fn(),
  latestHistoryScan: vi.fn().mockResolvedValue(null),
  reviewHistoryScope: vi.fn(),
  startHistoryScan: vi.fn(),
  advanceHistoryScan: vi.fn(),
  readHistoryScan: vi.fn(),
}));

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(latestHistoryScan).mockResolvedValue(null);
});

it("checks saved scans before offering a one-click scan for the campaign with unread recaps", async () => {
  const scanned = { campaign_id: "coast", session: 1, document_id: "earlier", work_revision_id: "rev-1",
    revision_n: 1, title: "First voyage", scanned: true };
  const unread = { ...scanned, session: 2, document_id: "latest", work_revision_id: "rev-2",
    title: "Second voyage", scanned: false };
  const other = { ...scanned, campaign_id: "river", document_id: "another", work_revision_id: "rev-3" };
  vi.mocked(listRecapReferences).mockResolvedValueOnce([scanned, unread, other])
    .mockResolvedValueOnce([scanned, {...unread, scanned: true}, other]);
  const campaign = {campaign_id: "coast", first_session: 1, last_session: 2};
  const scope = {campaigns: [campaign], cutoff: null};
  const digest = "a".repeat(64);
  vi.mocked(reviewHistoryScope).mockResolvedValue({review_digest: digest, excluded_final_recaps: 0, campaigns: []});
  const scan = {
    scan_id: "scan", question: "", created_at: "2026-12-26T00:00:00Z", findings: null,
    scope: {campaigns: [{campaign, gaps: [], unsequenced_sessions: []}], boundary: null, excluded_final_recaps: 0},
    progress: {read: 1, total: 2, reused: 1, next_source: unread, preview: null},
  };
  vi.mocked(startHistoryScan).mockResolvedValue(scan);
  vi.mocked(advanceHistoryScan).mockResolvedValue({...scan, findings: [],
    progress: {...scan.progress, read: 2, next_source: null}});
  render(<HistoryScopePanel worldId="demo" active />);
  const coast = within(await screen.findByRole("region", {name: "coast recaps"}));
  const river = within(screen.getByRole("region", {name: "river recaps"}));
  expect(coast.getByText("1 of 2 scanned")).toBeVisible();
  expect(river.queryByRole("button", {name: /Scan recaps/})).not.toBeInTheDocument();
  expect(reviewHistoryScope).not.toHaveBeenCalled();
  expect(startHistoryScan).not.toHaveBeenCalled();
  fireEvent.click(coast.getByRole("button", {name: "Scan recaps for coast"}));
  expect(await coast.findByText("2 of 2 scanned")).toBeVisible();
  expect(coast.queryByRole("button", {name: /Scan recaps/})).not.toBeInTheDocument();
  expect(reviewHistoryScope).toHaveBeenCalledWith("demo", scope, expect.any(AbortSignal));
  expect(startHistoryScan).toHaveBeenCalledWith("demo", expect.any(String), scope, digest, "", expect.any(AbortSignal));
  expect(advanceHistoryScan).toHaveBeenCalledOnce();
  expect(screen.getByRole("heading", {name: "Scan results"})).toBeVisible();
});

it("reopens findings and resumes an earlier campaign even when every recap was scanned", async () => {
  const coast = {campaign_id: "coast", session: 1, document_id: "voyage", work_revision_id: "rev-1",
    revision_n: 1, title: "First voyage", scanned: true, saved_scan: {scan_id: "coast-scan", complete: false}};
  const river = { ...coast, campaign_id: "river", document_id: "barge", work_revision_id: "rev-2",
    title: "Barge trip", saved_scan: {scan_id: "river-scan", complete: true} };
  vi.mocked(listRecapReferences).mockResolvedValue([coast, river]);
  const scan = {
    scan_id: "river-scan", question: "", created_at: "2026-12-26T00:00:00Z", findings: [],
    scope: {campaigns: [], boundary: null, excluded_final_recaps: 0},
    progress: {read: 1, total: 1, reused: 0, next_source: null, preview: null},
  };
  vi.mocked(readHistoryScan).mockResolvedValueOnce(scan).mockResolvedValueOnce({ ...scan,
    scan_id: "coast-scan", findings: null });
  vi.mocked(advanceHistoryScan).mockResolvedValue({...scan, scan_id: "coast-scan"});
  render(<HistoryScopePanel worldId="demo" active />);
  fireEvent.click(await screen.findByRole("button", {name: "View findings for river"}));
  expect(await screen.findByRole("heading", {name: "Scan results"})).toBeVisible();
  expect(advanceHistoryScan).not.toHaveBeenCalled();
  fireEvent.click(await screen.findByRole("button", {name: "Resume scan for coast"}));
  expect(await screen.findByRole("heading", {name: "Scan results"})).toBeVisible();
  expect(readHistoryScan).toHaveBeenCalledWith("demo", "coast-scan", expect.any(AbortSignal));
  expect(advanceHistoryScan).toHaveBeenCalledWith("demo", "coast-scan", expect.any(AbortSignal), expect.any(Function));
  expect(startHistoryScan).not.toHaveBeenCalled();
});

it("clears recap titles and scan status after a denied catalog refresh", async () => {
  vi.mocked(listRecapReferences).mockResolvedValueOnce([{campaign_id: "coast", session: 1,
    document_id: "voyage", work_revision_id: "rev-1", revision_n: 1, title: "Private voyage", scanned: true,
    saved_scan: {scan_id: "coast-scan", complete: false}}]).mockRejectedValueOnce(new Error("Catalog denied."));
  const scan = {scan_id: "coast-scan", question: "", created_at: "2026-12-26T00:00:00Z", findings: null,
    scope: {campaigns: [], boundary: null, excluded_final_recaps: 0},
    progress: {read: 1, total: 1, reused: 0, next_source: null, preview: null}};
  vi.mocked(readHistoryScan).mockResolvedValue(scan);
  vi.mocked(advanceHistoryScan).mockResolvedValue({...scan, findings: [{
    title: "Private findings", status: "open", explanation: "A promise remained open.",
    evidence: [], later_evidence: [],
  }]});
  render(<HistoryScopePanel worldId="demo" active />);
  fireEvent.click(await screen.findByText("Saved recaps", {exact: true}));
  const campaign = within(screen.getByRole("region", {name: "coast recaps"}));
  expect(campaign.getByText(/Private voyage/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", {name: "Resume scan for coast"}));
  expect(await screen.findByText("Catalog denied.")).toBeVisible();
  expect(screen.queryByText(/Private voyage/)).not.toBeInTheDocument();
  expect(screen.queryByText("1 of 1 scanned")).not.toBeInTheDocument();
  expect(screen.queryByText("Private findings")).not.toBeInTheDocument();
});

it("preserves an explicit passage cutoff as the GM reorders campaigns", async () => {
  const old = { campaign_id: "old", session: 1, document_id: "old-doc", work_revision_id: "old-rev",
    revision_n: 1, title: "Old recap", scanned: false };
  const current = { campaign_id: "new", session: 1, document_id: "new-doc", work_revision_id: "new-rev",
    revision_n: 1, title: "New recap", scanned: false };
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
  fireEvent.click(await screen.findByText("Advanced scan", {exact: true}));
  fireEvent.click(await screen.findByRole("button", {name: /Add new/}));
  fireEvent.change(screen.getByRole("combobox", {name: "End at"}), {target: {value: "new-rev"}});
  fireEvent.change(screen.getByRole("textbox", {name: "Last exact passage to include"}), {target: {value: through}});
  fireEvent.click(screen.getByRole("button", {name: "Move new earlier"}));
  fireEvent.click(screen.getByRole("button", {name: "Review selected recaps"}));
  expect(await screen.findByRole("alert")).toHaveTextContent("select the final passage again");
  expect(reviews).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", {name: "Move new later"}));
  expect(screen.getByRole("textbox", {name: "Last exact passage to include"})).toHaveValue(through);
  fireEvent.click(screen.getByRole("button", {name: "Review selected recaps"}));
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
  fireEvent.click(await screen.findByText("Advanced scan", {exact: true}));
  fireEvent.change(await screen.findByRole("combobox", {name: "Campaign ID"}), {target: {value: "unrecorded"}});
  fireEvent.change(screen.getByRole("spinbutton", {name: "Last session"}), {target: {value: "4"}});
  fireEvent.click(screen.getByRole("button", {name: "Review selected recaps"}));
  expect(await screen.findByText("Missing saved recaps · Sessions 1–4")).toBeInTheDocument();
  expect(reviews).toHaveBeenCalledWith("demo", {
    campaigns: [{campaign_id: "unrecorded", first_session: 1, last_session: 4}], cutoff: null,
  }, expect.any(AbortSignal));
});

it("drops a previous coverage excerpt before checking access on re-entry", async () => {
  const source = { campaign_id: "demo", session: 1, document_id: "recap", work_revision_id: "rev",
    revision_n: 1, title: "Wharf", scanned: false };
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
  fireEvent.click(await screen.findByText("Advanced scan", {exact: true}));
  fireEvent.change(await screen.findByRole("combobox", {name: "End at"}), {target: {value: "rev"}});
  fireEvent.change(screen.getByRole("textbox", {name: "Last exact passage to include"}), {target: {value: through}});
  fireEvent.click(screen.getByRole("button", {name: "Review selected recaps"}));
  expect(await screen.findByText(excerpt)).toBeInTheDocument();
  view.rerender(<HistoryScopePanel worldId="demo" active={false} />);
  view.rerender(<HistoryScopePanel worldId="demo" active />);
  expect(screen.queryByText(excerpt)).toBeNull();
  expect(await screen.findByRole("alert")).toHaveTextContent("Recap withdrawn.");
  expect(screen.queryByText(excerpt)).toBeNull();
  fireEvent.click(await screen.findByText("Advanced scan", {exact: true}));
  expect(screen.getByRole("combobox", {name: "Campaign ID"})).toHaveValue("demo");
});
