import { act, fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { HistoryDiscovery } from "./HistoryDiscovery";
import { advanceHistoryScan, latestHistoryScan, type HistoryScan } from "./historyScopeApi";

vi.mock("./historyScopeApi", () => ({ advanceHistoryScan: vi.fn(), latestHistoryScan: vi.fn() }));

it("clears retained evidence while access is checked again and after withdrawal", async () => {
  const excerpt = "The porter promised to return.";
  const retained: HistoryScan = {
    scan_id: "scan", question: "", created_at: "2026-12-26T00:00:00Z",
    scope: { campaigns: [], excluded_final_recaps: 0, boundary: null },
    progress: { read: 1, total: 1, reused: 0, next_source: null, preview: null },
    findings: [{
      title: "The promise", status: "open", explanation: "The recap records a promise.",
      evidence: [{ campaign_id: "demo", session: 1, document_id: "recap", work_revision_id: "rev",
        revision_n: 1, title: "Wharf", line: 1, excerpt }],
      later_evidence: [],
    }],
  };
  let deny = (_cause: Error) => {};
  vi.mocked(latestHistoryScan).mockResolvedValueOnce(retained).mockImplementationOnce(() =>
    new Promise((_resolve, reject) => { deny = reject; }));

  const view = render(<HistoryDiscovery worldId="demo" active />);
  expect(await screen.findByText(excerpt)).toBeInTheDocument();
  view.rerender(<HistoryDiscovery worldId="demo" active={false} />);
  view.rerender(<HistoryDiscovery worldId="demo" active />);
  expect(screen.queryByText(excerpt)).toBeNull();
  await act(async () => deny(new Error("A recap is no longer available.")));
  expect(await screen.findByRole("alert")).toHaveTextContent("A recap is no longer available.");
  expect(screen.queryByText(excerpt)).toBeNull();
});

it("clears the cutoff quotation and provisional evidence after a denied step", async () => {
  const excerpt = "The porter promised to return.";
  const source = { campaign_id: "demo", session: 1, document_id: "recap", work_revision_id: "rev",
    revision_n: 1, title: "Wharf" };
  vi.mocked(latestHistoryScan).mockResolvedValueOnce({
    scan_id: "scan", question: "", created_at: "2026-12-26T00:00:00Z",
    scope: { campaigns: [], excluded_final_recaps: 0, boundary: {...source, through: "The bell rang."} },
    progress: {read: 1, total: 1, reused: 0, next_source: null, preview: {
      statement: "The recap records a promise.", evidence: [{...source, line: 1, excerpt}],
    }},
    findings: null,
  });
  vi.mocked(advanceHistoryScan).mockRejectedValueOnce(new Error("A recap is no longer available."));
  const onScanFailed = vi.fn();
  render(<HistoryDiscovery worldId="demo" active onScanFailed={onScanFailed} />);
  expect(await screen.findByText("The bell rang.")).toBeInTheDocument();
  expect(screen.getByText(excerpt)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Resume scan" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("A recap is no longer available.");
  expect(screen.queryByText("The bell rang.")).toBeNull();
  expect(screen.queryByText(excerpt)).toBeNull();
  expect(onScanFailed).toHaveBeenCalledOnce();
});
