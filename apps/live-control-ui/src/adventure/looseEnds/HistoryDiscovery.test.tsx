import { act, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";

import { HistoryDiscovery } from "./HistoryDiscovery";
import { latestHistoryScan, type HistoryScan } from "./historyScopeApi";

vi.mock("./historyScopeApi", () => ({ latestHistoryScan: vi.fn() }));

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
