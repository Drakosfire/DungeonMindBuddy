import {expect, it, vi} from "vitest";
import {readDocumentReceipts} from "./documentReceipts";
import {authenticatedApiFetch} from "./liveTransport";
vi.mock("./liveTransport", () => ({authenticatedApiFetch: vi.fn()}));

it("accepts only the requested corpus operation without a legacy artifact", async () => {
  const common = {revision: 1, content_sha256: "a".repeat(64), state: "completed"};
  const current = {...common, session: 2, source: "requested", operation_id: "op", run_id: "op",
    profile: "buddy-corpus-v1.1:gpt-6.1-terra", source_artifact_id: null, campaign_id: "voyage",
    updated_at: new Date().toISOString(), support: "unknown", publication: "no_change",
    extraction: "reviewable", counts: {created:0,changed:0,unchanged:0,held:0,rejected:0,unknown:0}};
  const data = {...common, document_id: "doc", world_id: "world", history: [], blockers: [], current};
  vi.mocked(authenticatedApiFetch).mockImplementation(async () => ({
    response: Response.json(data)
  } as Awaited<ReturnType<typeof authenticatedApiFetch>>));
  const read = () => readDocumentReceipts("world","doc",new AbortController().signal);
  await expect(read()).resolves.toEqual(data);
  current.operation_id = "other";
  await expect(read()).rejects.toThrow("Unconfirmed receipt");
  const alias = {...current, publication_origin_run_id: current.run_id};
  Object.assign(data, {current: alias});
  await expect(read()).resolves.toEqual(data);
  current.operation_id = current.run_id;
  Object.assign(data, {current, history: [alias]});
  await expect(read()).resolves.toEqual(data);
  alias.publication_origin_run_id = "unrelated";
  await expect(read()).rejects.toThrow("Unconfirmed receipt");
});
