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

it.each([
  ["incompatible", "conflict", "Conflicting accounts"],
  ["unresolved", "uncertain", "Possible conflict"],
  ["compatible", "uncertain", "Compatible accounts"],
] as const)("attributes %s accounts to their own exact passages", async (relation, status, label) => {
  const early = {campaign_id: "coast", session: 1, document_id: "archive", work_revision_id: "older",
    revision_n: 1, title: "Guard ledger", line: 3, excerpt: "The recorded bell was silent."};
  const later = {...early, session: 2, document_id: "letters", work_revision_id: "later", title: "Wharf diary",
    line: 7, excerpt: "At the stated hour, the recorded bell rang."};
  vi.mocked(latestHistoryScan).mockResolvedValueOnce({
    scan_id: "scan", question: "", created_at: "2026-12-26T00:00:00Z",
    scope: {campaigns: [], excluded_final_recaps: 0, boundary: null},
    progress: {read: 2, total: 2, reused: 0, next_source: null, preview: null},
    findings: [{
      title: "The bell at noon", status,
      explanation: "The two accounts disagree about the same bell and hour.",
      evidence: [early], later_evidence: [later],
      comparison: {
        relation, first: {claim: "The guard reported silence.", evidence: [early]},
        second: {claim: "The diarist reported ringing.", evidence: [later]},
      },
    }],
  });
  render(<HistoryDiscovery worldId="demo" active />);
  const accounts = await screen.findByRole("region", {name: "Compared accounts"});
  expect(screen.getByText(label)).toBeInTheDocument();
  expect(accounts).toHaveTextContent("The guard reported silence.");
  expect(accounts).toHaveTextContent("The diarist reported ringing.");
  const first = screen.getByText("First account · 1").closest("details");
  const second = screen.getByText("Second account · 1").closest("details");
  expect(first).toHaveTextContent("Guard ledger · Saved revision 1 · Line 3");
  expect(first).toHaveTextContent(early.excerpt);
  expect(second).toHaveTextContent("Wharf diary · Saved revision 1 · Line 7");
  expect(second).toHaveTextContent(later.excerpt);
});
